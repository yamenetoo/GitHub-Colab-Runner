"""GitHub -> Google Colab orchestration using the official Colab CLI."""
import argparse
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
DEVICES = ("cpu", "T4", "L4", "A100", "H100", "G4")
MAX_SOURCE = 50 * 1024 * 1024


def relative_file(value, field, root):
    if not isinstance(value, str) or not value:
        raise ValueError(f"{field} must be a nonempty relative path")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or "\\" in value or value.startswith("-"):
        raise ValueError(f"Invalid {field}: {value!r}")
    actual = root / "experiment" / value
    if not actual.is_file() or not actual.resolve().is_relative_to((root / "experiment").resolve()):
        raise ValueError(f"{field} not found in experiment/: {value!r}")
    return value


def load_config(path, root=ROOT, device_override=None):
    raw = json.loads(path.read_text(encoding="utf-8"))
    fields = {"accelerator", "entrypoint", "arguments", "requirements", "timeout_minutes"}
    if not isinstance(raw, dict) or set(raw) - fields:
        raise ValueError("Config must be an object with supported fields only")
    device = device_override or raw.get("accelerator", "cpu")
    if device not in DEVICES:
        raise ValueError(f"Unsupported accelerator: {device}")
    entry = relative_file(raw.get("entrypoint", "train.py"), "entrypoint", root)
    if not entry.endswith(".py"):
        raise ValueError("Entrypoint must be a Python file")
    args = raw.get("arguments", [])
    if not isinstance(args, list) or not all(isinstance(s, str) and "\x00" not in s for s in args):
        raise ValueError("Arguments must be a list of strings")
    req = raw.get("requirements")
    if req is not None:
        req = relative_file(req, "requirements", root)
    timeout = raw.get("timeout_minutes", 30)
    if type(timeout) is not int or not 1 <= timeout <= 240:
        raise ValueError("timeout_minutes must be an integer in [1, 240]")
    return dict(accelerator=device, entrypoint=entry, arguments=args,
                requirements=req, timeout_minutes=timeout)


def git_archive(root, destination):
    subprocess.run(["git", "archive", "--format=zip", "-o", str(destination),
                    "HEAD", "experiment"], cwd=root, check=True)
    if destination.stat().st_size > MAX_SOURCE:
        raise ValueError("Source archive exceeds 50 MiB; use external dataset storage.")
    with zipfile.ZipFile(destination) as bundle:
        if sum(item.file_size for item in bundle.infolist()) > MAX_SOURCE:
            raise ValueError("Uncompressed source exceeds 50 MiB")


def cli_command(cli, configfile, *args, timeout=180, check=True):
    cmd = [cli, "--auth=adc", "--config", str(configfile), *map(str, args)]
    print("+", " ".join(cmd), flush=True)
    return subprocess.run(cmd, check=check, timeout=timeout).returncode


def read_manifest(bundle, dest, expected):
    with zipfile.ZipFile(bundle) as archive:
        info = archive.getinfo("manifest.json")
        if info.file_size > 64 * 1024:
            raise ValueError("Remote manifest exceeds limit")
        manifest = json.loads(archive.read(info))
    (dest / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    if manifest.get("commit") != expected["commit"] or manifest.get("run_id") != expected["run_id"]:
        raise RuntimeError("Returned manifest does not match this run")
    return manifest


def run_job(root, config, dest, cli="colab"):
    root, dest = root.resolve(), dest.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    if any((dest / file).exists() for file in ("results.zip", "manifest.json", "runner-status.json")):
        raise ValueError("Use a fresh output directory to avoid stale results")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    run_id = os.environ.get("GITHUB_RUN_ID", "local") + "-" + os.environ.get("GITHUB_RUN_ATTEMPT", "1")
    if not re.fullmatch(r"[a-zA-Z0-9-]{1,60}", run_id):
        raise ValueError("Invalid run ID")
    session = f"gcr-{run_id}"
    remote_base = "/content/gcr-" + run_id
    config = dict(config, commit=commit, run_id=run_id)
    status = {"session": session, "commit": commit, "run_id": run_id,
              "status": "failed", "cleanup": "not-started"}
    result_error = None
    with tempfile.TemporaryDirectory(prefix="gcr-") as temp:
        temp = Path(temp)
        archive = temp / "source.zip"
        state = temp / "sessions.json"
        payload = temp / "remote.py"
        git_archive(root, archive)
        with zipfile.ZipFile(archive) as source:
            names = set(source.namelist())
            for path in (config["entrypoint"], config["requirements"]):
                if path and "experiment/" + path not in names:
                    raise ValueError(f"{path} is not present in the committed source snapshot")
        payload.write_text((ROOT / "scripts" / "remote_job.py").read_text(encoding="utf-8")
                           + "\nexecute(Path(" + repr(remote_base) + "), "
                           + repr(config) + ")\n", encoding="utf-8")
        flags = [] if config["accelerator"] == "cpu" else ["--gpu", config["accelerator"]]
        provision_attempted = False
        provisioned = False
        try:
            provision_attempted = True
            cli_command(cli, state, "new", "-s", session, *flags, timeout=180)
            provisioned = True
            # Explicitly create the destination directory via the remote kernel.
            setup = temp / "setup.py"
            setup.write_text("from pathlib import Path\nPath(" + repr(remote_base)
                             + ").mkdir(parents=True, exist_ok=False)\n", encoding="utf-8")
            cli_command(cli, state, "exec", "-s", session, "-f", setup)
            cli_command(cli, state, "upload", "-s", session, archive, remote_base + "/source.zip")
            cli_command(cli, state, "exec", "-s", session, "-f", payload,
                        timeout=config["timeout_minutes"] * 60 + 180)
        except BaseException as exc:
            result_error = exc
        finally:
            if provisioned:
                try:
                    cli_command(cli, state, "download", "-s", session,
                                remote_base + "/results.zip", dest / "results.zip", timeout=300)
                    manifest = read_manifest(dest / "results.zip", dest, config)
                    if manifest.get("status") != "success" and result_error is None:
                        result_error = RuntimeError("Remote experiment failed; check manifest.")
                except BaseException as exc:
                    if result_error is None:
                        result_error = exc
                    print(f"Result recovery failed: {exc}", file=sys.stderr)
            if provision_attempted:
                try:
                    cli_command(cli, state, "stop", "-s", session, timeout=120)
                    status["cleanup"] = "stopped"
                except BaseException as exc:
                    status["cleanup"] = "unconfirmed"
                    print(f"WARNING: runtime shutdown not confirmed: {exc}", file=sys.stderr)
                    if result_error is None:
                        result_error = exc
            status["status"] = "success" if result_error is None else "failed"
            if result_error:
                status["error_type"] = type(result_error).__name__
            (dest / "runner-status.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
    if result_error:
        raise result_error
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "colab-runner.json")
    parser.add_argument("--accelerator", choices=DEVICES)
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts")
    parser.add_argument("--dry-run", action="store_true", help="Validate without allocating a runtime")
    args = parser.parse_args()
    config = load_config(args.config, device_override=args.accelerator)
    if args.dry_run:
        print(json.dumps(config, indent=2))
        return 0
    def interrupt(signum, _frame):
        raise KeyboardInterrupt(f"Interrupted by signal {signum}")
    signal.signal(signal.SIGTERM, interrupt)
    try:
        run_job(ROOT, config, args.output)
        return 0
    except (Exception, KeyboardInterrupt) as exc:
        print(f"Runner failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
