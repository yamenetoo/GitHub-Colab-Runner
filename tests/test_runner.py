import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from scripts import runner, remote_job

ROOT = Path(__file__).resolve().parents[1]


class ConfigTests(unittest.TestCase):
    def config(self, changes):
        raw = json.loads((ROOT / "colab-runner.json").read_text())
        raw.update(changes)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "config.json"
            p.write_text(json.dumps(raw))
            return runner.load_config(p)

    def test_valid(self):
        self.assertEqual(self.config({})["accelerator"], "T4")

    def test_cpu(self):
        self.assertEqual(self.config({"accelerator": "cpu"})["accelerator"], "cpu")

    def test_unsupported(self):
        with self.assertRaises(ValueError):
            self.config({"accelerator": "imaginary"})

    def test_escape(self):
        with self.assertRaises(ValueError):
            self.config({"entrypoint": "../scripts/runner.py"})

    def test_argument_types(self):
        with self.assertRaises(ValueError):
            self.config({"arguments": ["--steps", 42]})

    def test_timeout(self):
        with self.assertRaises(ValueError):
            self.config({"timeout_minutes": 0})

    def test_requirements_escape(self):
        with self.assertRaises(ValueError):
            self.config({"requirements": "/etc/passwd"})


class RemoteTests(unittest.TestCase):
    def test_reject_zip_escape(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with zipfile.ZipFile(root / "bad.zip", "w") as archive:
                archive.writestr("../escaped", "bad")
            with self.assertRaises(ValueError):
                remote_job.unpack_source(root / "bad.zip", root / "safe")
            self.assertFalse((root / "escaped").exists())

    def test_reject_symlink(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            info = zipfile.ZipInfo("experiment/evil")
            info.create_system = 3
            info.external_attr = (0o120777 << 16)
            with zipfile.ZipFile(root / "bad.zip", "w") as archive:
                archive.writestr(info, "/etc/passwd")
            with self.assertRaises(ValueError):
                remote_job.unpack_source(root / "bad.zip", root / "safe")

    def run_remote(self, bad=False):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with zipfile.ZipFile(root / "source.zip", "w") as archive:
                archive.write(ROOT / "experiment/train.py", "experiment/train.py")
            cfg = dict(accelerator="cpu", commit="abc", run_id="run", entrypoint="train.py",
                       arguments=["--steps", "0" if bad else "8"], requirements=None, timeout_minutes=1)
            if bad:
                with self.assertRaises(RuntimeError):
                    remote_job.execute(root, cfg)
            else:
                remote_job.execute(root, cfg)
            with zipfile.ZipFile(root / "results.zip") as archive:
                manifest = json.loads(archive.read("manifest.json"))
                self.assertEqual(manifest["commit"], "abc")
                self.assertEqual(manifest["status"], "failed" if bad else "success")
                self.assertIn("training.log", archive.namelist())
                if not bad:
                    self.assertIn("metrics.csv", archive.namelist())
                    metrics = archive.read("metrics.csv").decode().splitlines()
                    self.assertEqual(len(metrics), 9)

    def test_success_package(self):
        self.run_remote()

    def test_failure_package(self):
        self.run_remote(bad=True)


class ControllerTests(unittest.TestCase):
    def test_command_sequence_and_cleanup(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            root = base / "repo"
            root.mkdir()
            (root / "experiment").mkdir()
            (root / "experiment/train.py").write_text("print('hello')")
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            subprocess.run(["git", "-C", str(root), "add", "experiment"], check=True)
            subprocess.run(["git", "-C", str(root), "-c", "user.name=Test", "-c",
                            "user.email=test@example.invalid", "commit", "-qm", "test"], check=True)
            commit = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
            cfg = dict(accelerator="cpu", entrypoint="train.py", arguments=[], requirements=None, timeout_minutes=1)
            commands = []

            def fake(_cli, _state, *args, **kwargs):
                commands.append(args[0])
                if args[0] == "download":
                    with zipfile.ZipFile(args[-1], "w") as f:
                        f.writestr("manifest.json", json.dumps({
                            "commit": commit, "run_id": "test-1", "status": "success",
                        }))
                return 0
            with patch.dict(os.environ, {"GITHUB_RUN_ID": "test", "GITHUB_RUN_ATTEMPT": "1"}):
                with patch.object(runner, "cli_command", side_effect=fake):
                    status = runner.run_job(root, cfg, base / "out")
            self.assertEqual(commands, ["new", "exec", "upload", "exec", "download", "stop"])
            self.assertEqual(status["status"], "success")

            def fail(_cli, _state, *args, **kwargs):
                commands.append(args[0])
                if args[0] == "upload":
                    raise RuntimeError("simulated failure")
                if args[0] == "download":
                    raise RuntimeError("no results")
                return 0
            commands.clear()
            with patch.object(runner, "cli_command", side_effect=fail):
                with self.assertRaises(RuntimeError):
                    runner.run_job(root, cfg, base / "out-error")
            self.assertEqual(commands[-1], "stop")
            self.assertEqual(json.loads((base / "out-error/runner-status.json").read_text())["status"], "failed")

    def test_manifest_validation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with zipfile.ZipFile(root / "archive.zip", "w") as f:
                f.writestr("manifest.json", json.dumps({"commit":"wrong","run_id":"run","status":"success"}))
            with self.assertRaises(RuntimeError):
                runner.read_manifest(root / "archive.zip", root, {"commit":"right","run_id":"run"})


if __name__ == "__main__":
    unittest.main()
