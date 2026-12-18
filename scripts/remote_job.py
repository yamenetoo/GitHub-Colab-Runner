"""Remote payload: standard library only until optional requirements are installed."""
import json
import os
import platform
import signal
import stat
import subprocess
import sys
import threading
import time
import traceback
import zipfile
from pathlib import Path, PurePosixPath


def unpack_source(archive, target):
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as source:
        for member in source.infolist():
            name = PurePosixPath(member.filename)
            if name.is_absolute() or ".." in name.parts or "\\" in member.filename:
                raise ValueError(f"Unsafe archive member: {member.filename}")
            if stat.S_ISLNK(member.external_attr >> 16):
                raise ValueError("Source symlinks are unsupported")
        source.extractall(target)


def run_logged(args, cwd, env, logfile, timeout):
    """Stream process output to notebook and durable log; kill the process group on timeout."""
    with open(logfile, "a", encoding="utf-8", buffering=1) as log:
        proc = subprocess.Popen(
            args, cwd=cwd, env=env, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, errors="replace", bufsize=1,
            start_new_session=(os.name == "posix"),
        )
        def drain():
            assert proc.stdout is not None
            try:
                for line in proc.stdout:
                    log.write(line)
                    print(line, end="", flush=True)
            finally:
                proc.stdout.close()

        thread = threading.Thread(target=drain, daemon=True)
        thread.start()
        try:
            code = proc.wait(timeout=max(1, timeout))
        except BaseException:
            if os.name == "posix":
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            else:
                proc.kill()
            proc.wait()
            raise
        finally:
            thread.join(timeout=10)
        if code:
            raise subprocess.CalledProcessError(code, args)


def package_results(output, destination):
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(output.rglob("*")):
            if path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(output.resolve()):
                bundle.write(path, path.relative_to(output).as_posix())


def execute(base, config):
    base = Path(base)
    output = base / "outputs"
    output.mkdir(parents=True, exist_ok=True)
    workspace = base / "source"
    manifest = {
        "status": "failed", "accelerator_requested": config["accelerator"],
        "commit": config["commit"], "python": sys.version.split()[0],
        "platform": platform.platform(), "started_unix": time.time(),
        "run_id": config["run_id"],
    }
    start = time.monotonic()
    try:
        try:
            gpu = subprocess.run(
                ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                capture_output=True, text=True, timeout=15, check=True,
            ).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            gpu = None
        manifest["gpu"] = gpu
        if config["accelerator"] not in ("cpu",) and not gpu:
            raise RuntimeError("Requested NVIDIA GPU is not visible; refusing silent CPU fallback.")
        unpack_source(base / "source.zip", workspace)
        project = workspace / "experiment"
        env = dict(os.environ, GCR_OUTPUT_DIR=str(output), PYTHONUNBUFFERED="1",
                   GCR_REQUESTED_ACCELERATOR=config["accelerator"])
        # Remote runtime credentials are not intentionally passed from GitHub.
        deadline = start + config["timeout_minutes"] * 60
        logfile = output / "training.log"
        if config["requirements"]:
            run_logged([sys.executable, "-m", "pip", "install", "-r", config["requirements"]],
                       project, env, logfile, deadline - time.monotonic())
        if deadline <= time.monotonic():
            raise TimeoutError("Dependency installation exceeded training time budget")
        run_logged([sys.executable, "-u", config["entrypoint"], *config["arguments"]],
                   project, env, logfile, deadline - time.monotonic())
        manifest["status"] = "success"
    except BaseException as exc:
        manifest["error"] = f"{type(exc).__name__}: {exc}"
        traceback.print_exc()
    finally:
        manifest["duration_seconds"] = round(time.monotonic() - start, 3)
        (output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        package_results(output, base / "results.zip")
        print("GCR_JOB_STATUS=" + manifest["status"], flush=True)
    if manifest["status"] != "success":
        raise RuntimeError("Remote experiment failed; inspect manifest.json and training.log.")
