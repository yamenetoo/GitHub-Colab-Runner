# GitHub-Colab-Runner

**Push your research code to GitHub. Run it on Google Colab without opening a notebook for every run.**

[العربية — دليل التجهيز والتشغيل](docs/README.ar.md) · [Security notes](docs/SECURITY.md)

> Version 1.0.0 — locally tested controller and remote-payload code. Live Colab
> authentication, accelerator provisioning and GitHub Actions execution must
> still be verified using your own authorized account. No credentials are included.

## Architecture

```mermaid
flowchart LR
    A[Laptop: git push] --> B[GitHub Actions]
    B --> C[Official Colab CLI]
    C --> D[CPU / NVIDIA GPU runtime]
    D --> E[Python experiment]
    E --> F[Archive results and manifest]
    F --> G[GitHub Actions artifacts]
    C --> H[Stop runtime]
```

- Automatic runs after changes to `experiment/` or `colab-runner.json` on main.
- Manual run with a CPU or GPU choice through the Actions tab.
- Google Colab CLI version 0.8.1; Python 3.12 controller on an Ubuntu runner.
- Only committed experiment source is archived and transferred, not the Git
  metadata, GitHub token, or local application credentials.
- No notebook browser automation or reverse tunnel.
- Optional remote requirements installation, line-by-line experiment logs,
  time budget, commit/run ID manifest, and artifact download.
- Failure-aware packaging and best-effort session cleanup.
- Offline tests without Google credentials, GPUs, or compute units.

## One-time setup

### 1. Create your repository

Create an empty repository named `GitHub-Colab-Runner` on GitHub (private
recommended during setup). Extract the release ZIP, open its project folder
in PowerShell, and run:

```powershell
git init -b main
git add .
git commit -m "Initialize GitHub-Colab-Runner"
git remote add origin https://github.com/YOUR_USERNAME/GitHub-Colab-Runner.git
git push -u origin main
```

You need Git and a configured GitHub login. Replace YOUR_USERNAME with your login.
Never copy authentication JSON into the repository. This initial push does not
allocate Colab compute: the workflow requires a separate opt-in variable.

### 2. Authorize your own Google account

Install the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install) on
your own computer and use its official user ADC flow. You might need to accept
Colab terms at least once, enable an eligible account, or have a positive
compute-unit balance. If Google refuses the scopes or runtime assignment,
do not bypass it.

Use the command as one line in PowerShell, Linux or macOS:

```shell
gcloud auth application-default login --scopes=openid,https://www.googleapis.com/auth/cloud-platform,https://www.googleapis.com/auth/userinfo.email,https://www.googleapis.com/auth/colaboratory
```

This is a one-time browser-consent step, not an instruction to open a notebook
for each execution. Reauthorization can also be necessary after revocation or
expiry. See the [official CLI authentication documentation](https://github.com/googlecolab/google-colab-cli/blob/main/skills/colab-operator/SKILL.md).

**Sensitive credential:** the ADC JSON can contain a renewable user OAuth
refresh token. Use a dedicated research Google account where feasible, protect
the repository and environment, do not log the credential, do not share it
with anyone, and revoke it when no longer needed. For a strongly isolated
production system, prefer Colab Enterprise with Google Cloud's supported
identity federation and notebook execution API rather than retaining user ADC.

### 3. Configure GitHub environment and enable the workflow

1. Open repository **Settings → Environments → New environment**.
2. Name it `colab`. Restrict deployment branches to `main`; use branch
   protection and control who can edit workflows. Optional required reviewers
   improve safety but introduce a manual approval step.
3. In the environment's secrets, add **COLAB_ADC_JSON**. Its value is the
   contents of the ADC JSON on your computer. Keep it private.
4. Under **Settings → Secrets and variables → Actions → Variables**, add
   a **repository variable** called **COLAB_ENABLED**, value `true`.
5. Do not enable automatic runs until you accept potential compute costs.

ADC path on Windows: `%APPDATA%\gcloud\application_default_credentials.json`.
On Linux/macOS: `~/.config/gcloud/application_default_credentials.json`.
If using a custom Cloud SDK config directory, check that directory instead.

If GitHub's CLI is already authenticated, you can insert the secret directly
without displaying the file:

```powershell
Get-Content -Raw "$env:APPDATA\gcloud\application_default_credentials.json" | gh secret set COLAB_ADC_JSON --env colab
gh variable set COLAB_ENABLED --body true
```

These commands should be run from the cloned/configured GitHub repository
after creating the protected environment. Do not paste the credential into chat,
issues, logs, source files, command-line arguments, or screenshots.

### 4. Test CPU before requesting a GPU

Open **Actions → Run research on Google Colab → Run workflow**, select
`cpu`, branch `main`. This asks Colab for a CPU runtime; it does not
guarantee that a free runtime is available. If successful, repeat with T4
or another eligible GPU. Download the run's **colab-results-...** artifact.

A run that was skipped because COLAB_ENABLED was not configured has not
executed anything. If the run failed, inspect the Actions log and manifest.

### 5. Automatic execution from the laptop

Edit files under `experiment/`. Then:

```shell
git add experiment colab-runner.json
git commit -m "Run next experiment"
git push
```

A push to main changing these paths starts the workflow. Changes to documents
alone do not. Jobs are serialized to reduce overlapping compute use. A manual
workflow dispatch can also be used from GitHub Actions.
Set COLAB_ENABLED to `false` to prevent new jobs. This does not cancel an
already running VM.

## Adapt to your project

Put all Python modules and small input data inside `experiment/`. Do not
commit credentials, private data, large datasets, or weights. The controller
limits the source archive to 50 MiB both compressed and expanded. Put large
datasets in permitted storage and fetch them using your own approved access.

Edit `colab-runner.json`:

```json
{
  "accelerator": "T4",
  "entrypoint": "train.py",
  "arguments": ["--steps", "40", "--seed", "42"],
  "requirements": null,
  "timeout_minutes": 30
}
```

Device choices: cpu, T4, L4, A100, H100 and G4 (availability is not guaranteed).
Set requirements to a relative path such as `requirements.txt` inside
`experiment/` when installing dependencies. Arguments are passed as a list,
not interpolated into a shell. The script runs with `experiment/` as its
working directory. Use the environment variable GCR_OUTPUT_DIR for every
file that must return to GitHub:

```python
import os
from pathlib import Path
out = Path(os.environ.get("GCR_OUTPUT_DIR", "results"))
out.mkdir(parents=True, exist_ok=True)
(out / "summary.txt").write_text("Experiment complete", encoding="utf-8")
```

The example is a tiny deterministic-data linear regression with CSV loss
history and a GPU PyTorch branch when an NVIDIA device is requested; it is
a smoke test, not a scientific benchmark. It uses preinstalled Colab PyTorch
for the GPU branch; install suitable requirements if needed.

## Results

```text
artifacts/
  runner-status.json   local controller/cleanup status
  manifest.json        remote status, commit, duration and GPU
  results.zip          training.log, manifest.json, metrics.csv, summary.json
```

Your own experiment can place figures, model checkpoints, reports and other
files in GCR_OUTPUT_DIR. Large artifacts may exceed Colab transfer or GitHub
artifact limits; keep them small and use durable external storage as needed.
The default artifact retention is 14 days. Results are not auto-committed
to GitHub (avoids repository growth, credential exposure and push loops).

The controller treats missing or mismatching manifests as errors instead of
claiming success. On remote error it attempts to retrieve partial outputs.
The deadline includes optional dependency installation and execution; transfers
have separate timeouts. Abrupt cancellation, connectivity loss, runtime
expiry, or allocation races can prevent result retrieval or shutdown. Check
the Colab dashboard if cleanup is `unconfirmed`, stop stranded runtimes,
and check compute usage. This implementation deliberately does not attempt to
evade resource limits or keep a Colab VM alive artificially.

## Offline validation

The controller is standard-library Python. Git and Python 3.12 are sufficient:

```shell
python scripts/runner.py --dry-run
python -m unittest discover -s tests -v
python experiment/train.py --steps 10 --seed 42
```

Offline tests simulate Colab commands and actually execute the remote payload
locally using CPU. They do not prove Google authentication, GPU allocation,
or successful execution against the hosted Colab API. The cloud workflow
requires explicit one-time user configuration.

## References

- [Official Google Colab CLI](https://github.com/googlecolab/google-colab-cli)
- [Colab CLI 0.8.1](https://pypi.org/project/google-colab-cli/0.8.1/)
- [Colab FAQ and usage restrictions](https://research.google.com/colaboratory/faq.html)
- [GitHub Actions workflow triggers](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)
- [Colab Enterprise execution jobs](https://docs.cloud.google.com/colab/docs/schedule-notebook-run)
