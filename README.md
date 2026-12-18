# GitHub-Colab-Runner

**Push your research code to GitHub. Run it on Google Colab without opening a notebook for every run.**

[العربية — دليل التجهيز والتشغيل](docs/README.ar.md) · [Security notes](docs/SECURITY.md)

> Version 1.0.0 — locally tested controller and remote-payload code. Live Colab
> authentication, accelerator provisioning and GitHub Actions execution must
> still be verified using your own authorized account. No credentials are included.

## Quick navigation

- [What you need](#what-you-need)
- [Step-by-step setup on Windows](#one-time-setup)
- [Run the first experiment](#4-test-cpu-before-requesting-a-gpu)
- [Run from PowerShell without opening Colab](#run-from-the-terminal)
- [Automatic execution after git push](#5-automatic-execution-from-the-laptop)
- [Run your own research](#adapt-to-your-project)
- [Worked examples](#worked-examples)
- [Get the results](#results)
- [Troubleshooting](#troubleshooting)
- [Arabic guide — الشرح بالعربية](docs/README.ar.md)

## What you need

| Requirement | Where it runs | Required? |
|---|---|---|
| Git | Your laptop | Yes, for editing and pushing code |
| [GitHub account](https://github.com/) | GitHub | Yes, with access to this repository |
| [Google account with access to Colab](https://colab.research.google.com/) | Google | Yes |
| [Google Cloud CLI (gcloud)](https://cloud.google.com/sdk/docs/install) | Your laptop | Yes for the one-time ADC login described below |
| [GitHub CLI (gh)](https://cli.github.com/) | Your laptop | Recommended; can alternatively use the GitHub website |
| Python 3.12 | Your laptop | Optional; only needed for local validation |
| NVIDIA CUDA or a local GPU | Your laptop | **No**; the actual experiment runs on the allocated Colab VM |
| Google Colab CLI | GitHub Actions runner | Installed automatically by the workflow |

You do **not** have to install Colab CLI on Windows, keep your laptop powered on,
install CUDA on your laptop, or open a Colab notebook while the cloud job is running.
The first Google authorization still requires your consent, and Colab may require
initial acceptance of its terms. A valid Google login by itself does not guarantee
CPU or GPU allocation, unlimited runtime, or a zero-cost job.

### Choose your workflow

| Goal | Action |
|---|---|
| Run exactly the example already in the repository | Enable and manually dispatch the workflow |
| Run your own Python script once | Commit your script/config on main; use automatic run or manual dispatch |
| Run after each research-code update | Keep COLAB_ENABLED=true and push changes under experiment/ or colab-runner.json |
| Run CPU first | Dispatch with accelerator=cpu |
| Run a GPU test | Dispatch with accelerator=T4 or another eligible GPU |
| Stop new automated experiments | Set COLAB_ENABLED=false |

> **Public repository warning:** source, workflow files and certain run outputs can
> be visible to others. For personal credentials, unpublished research, or private
> results, use a dedicated research account and preferably your own private copy.
> Do not enable Colab until you have restricted who can edit main and the workflow.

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

### 1. Get the project on your Windows laptop

Install Git from [git-scm.com](https://git-scm.com/download/win), Google Cloud CLI
from its [official installation guide](https://cloud.google.com/sdk/docs/install)
and optionally GitHub CLI from [cli.github.com](https://cli.github.com/).
Close and reopen PowerShell after installation.

Check the commands:

~~~powershell
git --version
gcloud --version
gh --version
~~~

If you choose the web-only GitHub method, gh is optional. If PowerShell says an
executable is not recognized, reinstall from the official source or add its
installation directory to PATH, then open a fresh terminal. Do not disable
Windows security controls. If a PowerShell script wrapper is blocked, the
official Windows gcloud.cmd wrapper can be used when installed.

**For the published project, clone it; do not initialize it again:**

~~~powershell
cd $HOME
git clone https://github.com/yamenetoo/GitHub-Colab-Runner.git
cd GitHub-Colab-Runner
git remote -v
git status
~~~

For another project, create your own empty repository or fork, use its URL
instead, and configure Google authorization separately. Secrets are not included
when you clone or fork a repository. If starting from a ZIP in a new empty
repository, use git init -b main, add and commit the files, set your own origin,
and push -u origin main. The already-published repository needs only git clone.

Confirm that the hidden .github directory and both workflow files exist:

~~~powershell
Get-ChildItem -Force
Get-ChildItem .github/workflows
~~~

If using GitHub CLI, log into GitHub from your laptop:

~~~powershell
gh auth login --hostname github.com --web --git-protocol https
gh auth status
gh auth setup-git
~~~

Use your own account, never someone else's credentials. The GitHub CLI login is
different from the Google login below.

### 2. Authorize your own Google account

Use the official user Application Default Credentials (ADC) authentication flow.
For this consumer Colab CLI integration the documented scopes are:

~~~powershell
gcloud auth application-default login --scopes=openid,https://www.googleapis.com/auth/cloud-platform,https://www.googleapis.com/auth/userinfo.email,https://www.googleapis.com/auth/colaboratory
~~~

This command opens Google's consent flow. Select your research Google account,
review the requested permissions, and complete consent only if you accept them.
If Google or an organization administrator refuses the scopes or runtime assignment,
do not bypass it. You may need to accept Colab's terms or have an eligible account
and a positive compute-unit balance. Reauthorization can also be necessary after
revocation or expiry.

The default location of the ADC JSON is:

| OS | Path |
|---|---|
| Windows | %APPDATA%\gcloud\application_default_credentials.json |
| Linux / macOS | ~/.config/gcloud/application_default_credentials.json |

On Windows, verify only that the file exists, **without printing its contents**:

~~~powershell
$adc = Join-Path $env:APPDATA 'gcloud\application_default_credentials.json'
Test-Path -LiteralPath $adc
~~~

Expected output: True. If you have configured a different Cloud SDK directory,
check that directory instead.

**Important security warning:** This ADC JSON can hold a renewable OAuth refresh
token and client credentials. It can allow applications to access Google APIs
within the granted scopes, which include broad cloud-platform access. This is
not a simple restricted Colab API key. Use a dedicated research account where
feasible. Never upload the JSON as a repository file, add it to Git, send it in
a chat or issue, or display it in a terminal/screenshot. Anyone who can modify
secret-bearing workflow code on main may be able to access the credential.
Google's [ADC security guidance](https://docs.cloud.google.com/docs/security/bps-for-protecting-developer-credentials)
and the [official Colab CLI authentication documentation](https://github.com/googlecolab/google-colab-cli/blob/main/skills/colab-operator/SKILL.md)
explain the security model. Prefer Colab Enterprise with supported identity
federation for long-lived production automation.

### 3. Configure GitHub environment and enable the workflow

For this repository, use the following links (use your own corresponding settings
if you fork it):

1. Open [Settings → Environments](https://github.com/yamenetoo/GitHub-Colab-Runner/settings/environments).
2. Select **New environment**. The name must be exactly **colab**.
3. Restrict its deployment branches to main; protect main and review changes
   to .github/workflows and scripts. Required reviewers add security but would
   intentionally require an approval before every job.
4. Add an **environment secret** named **COLAB_ADC_JSON** in the colab
   environment. Its value is your authorized ADC JSON. The CLI method below
   avoids having to display or manually copy the JSON.
5. Under [Settings → Secrets and variables → Actions → Variables](https://github.com/yamenetoo/GitHub-Colab-Runner/settings/variables/actions),
   create the **repository variable** **COLAB_ENABLED**. Keep it false until
   you agree to start using Colab resources. Do not put an ADC credential in a
   repository variable: variables are not a place for sensitive data.

From PowerShell inside the cloned repository, after creating the protected environment:

~~~powershell
$adc = Join-Path $env:APPDATA 'gcloud\application_default_credentials.json'
if (-not (Test-Path -LiteralPath $adc)) { throw "Google ADC file not found" }
Get-Content -Raw -LiteralPath $adc | gh secret set COLAB_ADC_JSON --env colab
gh secret list --env colab
gh variable set COLAB_ENABLED --body false
gh variable list
~~~

The secret list should show its **name**, never the secret value. The separate
variable should be false while verifying configuration. Once ready, enable the
workflow (this permits future manual and push-triggered jobs and possible
compute-unit spending):

~~~powershell
gh variable set COLAB_ENABLED --body true
~~~

If using the GitHub website instead of gh, enter the same secret name and value
only in GitHub's protected environment secret form and the same repository
variable in the Variables tab. This is a one-time account configuration, not
something to repeat for each experiment. GitHub stores Actions secrets separately
from your source. The workflow writes the JSON to a restrictive temporary file,
uses GOOGLE_APPLICATION_CREDENTIALS and deletes that file on normal step exit;
it does not intentionally transfer those credentials to Colab.

### 4. Test CPU before requesting a GPU

Start with the included small regression smoke experiment, without editing
anything. The default configuration requests T4, so choose the CPU override
for your first cloud test.

1. Open [GitHub Actions](https://github.com/yamenetoo/GitHub-Colab-Runner/actions).
2. Select **Run research on Google Colab** (not Offline tests).
3. Click **Run workflow**.
4. Select branch **main** and accelerator **cpu**.
5. Click the green **Run workflow** button.
6. Open the new run and expand the **Execute on Colab** step. The steps should
   show validation, installation, allocation, upload, training, download and
   shutdown. The smoke script emits progress lines such as:

~~~text
[  1/40]    2.5% | MSE=...
[ 20/40]   50.0% | MSE=...
[ 40/40]  100.0% | MSE=...
GCR_JOB_STATUS=success
~~~

These are example log lines, not measurements from a verified live run.
The actual loss and timing depend on the execution. On success, download
colab-results-... under **Artifacts** at the bottom of the run. Confirm
manifest.json status is success, runner-status.json indicates stopped, and
results.zip contains metrics.csv and summary.json.

This CPU run still allocates a Colab runtime and is not guaranteed to be free.
After a successful CPU test you can repeat with T4 or another eligible GPU.
A green Offline tests workflow alone does not establish access to Colab.

### Run from the terminal

After one-time setup you can run experiments without opening the Actions UI or
the Colab website. From the repository directory:

~~~powershell
gh workflow run colab.yml --ref main -f accelerator=cpu
gh run list --workflow colab.yml --limit 5
~~~

Read the newly created run ID from the list. Replace 123456789 below with the
actual ID of the intended run (not a commit SHA):

~~~powershell
$runId = 123456789
gh run watch $runId --exit-status
gh run view $runId
gh run download $runId --dir ".\downloads\$runId"
~~~

The watch is optional. GitHub and Colab continue to run independently of your
terminal after dispatch. The downloaded artifact includes an inner results.zip
when recovery succeeded. Extract it locally to inspect metrics, logs, images
and model files. If attempting to download before the run finishes, wait until
the artifact is uploaded; canceled jobs may have no files.

Request a GPU explicitly:

~~~powershell
gh workflow run colab.yml --ref main -f accelerator=T4
~~~

Or use the GPU/device selected in colab-runner.json:

~~~powershell
gh workflow run colab.yml --ref main -f accelerator=config
~~~

The override is only for that particular manual dispatch; it does not edit your
JSON configuration.

### 5. Automatic execution from the laptop

Edit the research code in VS Code, save, commit and push to main:

~~~powershell
git status
git add experiment colab-runner.json
git commit -m "Run next experiment"
git push origin main
~~~

A push to main that changes experiment/ or colab-runner.json is enough to
trigger the Colab workflow if COLAB_ENABLED is true. Changes to README alone
do not launch Colab, but Offline tests may still execute. Pushes to other branches
do not automatically run this secret-bearing Colab workflow.

**There is no need to manually dispatch the same commit again** unless you want
another experiment. Jobs use a single GitHub concurrency group; a running job is
not automatically canceled by a later push, but GitHub may replace a waiting job
with a newer queued job. Do not rely on every rapid push becoming a separate
experiment. When you need complete per-run control, submit the next run only
after the previous one finishes while the desired commit is on main.

To stop new jobs:

~~~powershell
gh variable set COLAB_ENABLED --body false
~~~

This does not terminate an already running VM. To cancel an unwanted GitHub run,
use its **Cancel workflow** control or gh run cancel RUN_ID. Check the Colab
runtime dashboard if cleanup cannot be confirmed.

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

### Configuration field reference

All file paths are relative to the experiment/ directory (not the repository
root). The launcher validates the config and committed source before starting.

| Field | Type | Example | Notes |
|---|---|---|---|
| accelerator | string | T4 | cpu, T4, L4, A100, H100, G4; availability varies |
| entrypoint | string | train.py | Existing Python script inside experiment/ |
| arguments | array of strings | ["--steps","80"] | Keep each flag/value as its own string; no shell interpolation |
| requirements | string or null | requirements.txt | Optional requirements file in experiment/ |
| timeout_minutes | integer | 60 | 1–240; dependency install + execution budget |

Do not add unsupported JSON keys, use absolute paths, pass a notebook as the
entrypoint, or reference uncommitted files. The runner sends the Git HEAD
snapshot of experiment/ (50 MiB max for both compressed and expanded source),
not your unsaved or untracked local files. The remote platform is Linux;
Windows paths, local C: drives, and local desktop files do not exist there.

## Worked examples

### A. Run the included demo on CPU

For a persistent configuration change (and a new automatic run when enabled),
replace colab-runner.json with:

~~~json
{
  "accelerator": "cpu",
  "entrypoint": "train.py",
  "arguments": ["--steps", "40", "--seed", "42"],
  "requirements": null,
  "timeout_minutes": 10
}
~~~

Do not change the configuration if you only want a one-time CPU test; use
the manual override described earlier. The built-in training script writes a
two-column metrics.csv (step, mse), plus summary.json containing device, seed,
step count, final loss, weight and bias.

### B. Run your own Monte Carlo simulation

Create experiment/simulation.py:

~~~python
import argparse
import csv
import os
import random
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--reps", type=int, default=1000)
p.add_argument("--seed", type=int, default=42)
args = p.parse_args()
if args.reps <= 0:
    p.error("--reps must be positive")

rng = random.Random(args.seed)
out = Path(os.environ.get("GCR_OUTPUT_DIR", "results"))
out.mkdir(parents=True, exist_ok=True)

with (out / "simulation.csv").open("w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file)
    writer.writerow(["replicate", "sample_mean"])
    for i in range(1, args.reps + 1):
        estimate = sum(rng.gauss(0, 1) for _ in range(100)) / 100
        writer.writerow([i, estimate])
        if i % max(1, args.reps // 10) == 0 or i == args.reps:
            file.flush()
            print(f"{100*i/args.reps:.1f}% complete", flush=True)
~~~

Set colab-runner.json:

~~~json
{
  "accelerator": "cpu",
  "entrypoint": "simulation.py",
  "arguments": ["--reps", "1000", "--seed", "42"],
  "requirements": null,
  "timeout_minutes": 15
}
~~~

Commit the script and configuration, then push once. The result archive should
contain simulation.csv. This is a documentation example, not a reported
scientific result. The seed supports reproducibility.

### C. Run a GPU availability check before a large ANN experiment

Create experiment/gpu_check.py:

~~~python
import json
import os
from pathlib import Path
import torch

if not torch.cuda.is_available():
    raise RuntimeError("CUDA is not available")

x = torch.randn(512, 512, device="cuda")
y = x @ x.T
torch.cuda.synchronize()

out = Path(os.environ.get("GCR_OUTPUT_DIR", "results"))
out.mkdir(parents=True, exist_ok=True)
report = {
    "gpu": torch.cuda.get_device_name(0),
    "torch": torch.__version__,
    "cuda": torch.version.cuda,
    "shape": list(y.shape),
    "value": y[0, 0].item(),
}
(out / "gpu-check.json").write_text(json.dumps(report, indent=2))
print(report, flush=True)
~~~

~~~json
{
  "accelerator": "T4",
  "entrypoint": "gpu_check.py",
  "arguments": [],
  "requirements": null,
  "timeout_minutes": 10
}
~~~

This assumes a compatible PyTorch installation on the allocated Colab runtime.
If unavailable, set an appropriate requirements file for that runtime and test
the versions before running an expensive experiment. The requested GPU may be
unavailable; the runner refuses a silent CPU fallback when an NVIDIA GPU was
requested.

### D. Adapt a ResNet, U-Net, or other existing PyTorch research project

Copy only the modules you need into experiment/ (for example):

~~~text
experiment/
  train.py
  models/
    __init__.py
    resnet.py
  data_utils.py
  requirements.txt
~~~

Use your training script's actual command-line arguments. The following
configuration is illustrative and assumes your script defines these arguments:

~~~json
{
  "accelerator": "L4",
  "entrypoint": "train.py",
  "arguments": ["--epochs", "5", "--batch-size", "32", "--seed", "42"],
  "requirements": "requirements.txt",
  "timeout_minutes": 120
}
~~~

Use dependencies compatible with the selected runtime, for instance the
scientific Python libraries your experiment imports. Pin validated versions
for reproducible publication runs. Do not blindly reinstall PyTorch or CUDA;
incompatible wheels can break the allocated runtime. If you need external
datasets or pretrained weights, obtain them using permitted access inside your
training code rather than committing large files. ADC is not intentionally
copied into the Colab VM; separate private dataset authentication is not
implemented by this project.

Inside your own training script, save every required result inside GCR_OUTPUT_DIR.
For example (assuming model is your trained PyTorch model):

~~~python
torch.save(model.state_dict(), out / "checkpoint.pt")
~~~

If using matplotlib, save an existing figure rather than calling an interactive
show:

~~~python
fig.savefig(out / "loss.png", dpi=150, bbox_inches="tight")
~~~

Create out first using the example earlier. Add evaluation metrics as CSV or JSON,
record seeds, hardware and library versions, use small checkpoints, and write
logs with flush=True or tqdm. These examples show integration patterns, not new
implemented model architectures or guaranteed benchmark performance.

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

## Troubleshooting

| Symptom | What to check |
|---|---|
| Actions job is skipped | Confirm repository variable COLAB_ENABLED is exactly true and the branch is main; rerun manually after configuration |
| "Set COLAB_ADC_JSON in the protected colab environment" | Environment must be named colab and contain the Actions secret COLAB_ADC_JSON; use gh secret list --env colab, never print the value |
| gcloud is not recognized | Install the official Google Cloud CLI, reopen PowerShell, check PATH |
| ADC file missing | Complete the official gcloud auth application-default login with the documented scopes; check the correct config path |
| HTTP 401/403, invalid_grant or insufficient scopes | Check eligible account, account consent, required scopes and credential expiry; reauthorize and replace the environment secret if needed; do not bypass restrictions |
| GPU allocation rejected or quota exhausted | Try cpu, request an eligible device later, or use an appropriately funded/authorized compute service; no guaranteed free GPUs |
| Requested GPU is not visible | Inspect manifest GPU field and Actions log; do not claim CPU results are GPU results |
| Python module not found | Add dependency to experiment/requirements.txt; set requirements to that relative file path |
| Entrypoint/requirements not found in snapshot | Check spelling and case, then git add and commit the files before push |
| Source archive exceeds 50 MiB | Move large inputs to permitted external storage; keep the committed code and small fixtures only |
| Script fails on Colab but runs on Windows | Fix Windows-only paths, case-sensitive imports and OS-specific dependencies |
| Deadline exceeded | Inspect training.log, reduce workload or safely increase timeout_minutes (maximum 240); transfers have separate limits |
| Results are missing | Write outputs to GCR_OUTPUT_DIR, inspect failures before download, check archive size and artifact upload status |
| Runner reports an unconfirmed cleanup | Check Colab sessions and stop a remaining runtime; verify compute-unit usage |
| A later job remains queued or was canceled | The shared concurrency group can replace a pending job; wait for the intended run to complete |
| Local output directory already exists | Choose a fresh --output directory to avoid mixing results, or safely archive the existing result first |

### Understand run status

- **Offline tests:** verifies controller logic and local remote-payload code;
  does not authenticate to Google or consume Colab GPU resources.
- **Run research on Google Colab:** the real remote experiment when enabled.
- **Skipped:** authentication/enablement/branch conditions prevented execution;
  this is not evidence that Colab works.
- **Success:** confirm both the workflow conclusion and the returned manifest
  match the intended commit/run ID. Inspect cleanup as well as result files.
- **Failed:** review the first failed step and any partial result archive.
- **Canceled:** output recovery and cleanup are best effort; confirm shutdown.

### Disable, rotate, or revoke Google authorization

Set COLAB_ENABLED=false before rotating the credential or changing security
configuration. Verify any existing job is finished or canceled and confirm its
Colab session is stopped. Re-run the authorized ADC login when necessary and
replace the environment secret with the new file without displaying it.
To remove access deliberately, use Google's official
[gcloud auth application-default revoke](https://cloud.google.com/sdk/gcloud/reference/auth/application-default/revoke)
command and delete the environment secret using the GitHub UI. This revokes the
local ADC credential and can affect other applications using it; confirm the
credential belongs to the intended account before doing so. Never paste
credentials into logs to debug a failed authentication.

## Reproducible research checklist

- [ ] Commit recorded (returned manifest contains the Git SHA and run ID).
- [ ] Input dataset source and version recorded; no confidential inputs in public Git.
- [ ] Seed, hyperparameters and validated dependency versions recorded.
- [ ] GPU requested distinguished from GPU actually reported.
- [ ] Full training/evaluation metrics and figures written to GCR_OUTPUT_DIR.
- [ ] Completed run manifest, runner status and result archive downloaded.
- [ ] Cleanup checked, output and model checkpoints archived in suitable storage.

## FAQ

**Can my laptop be turned off?** Yes, after the push or workflow dispatch is
accepted, the cloud job does not depend on your laptop. Colab or GitHub may
still impose session, queue, usage and job-duration limits.

**Can I run free GPU jobs forever?** No. Compute allocation and limits depend
on Google and the account; do not use automation to circumvent quotas or usage
rules. The project is opt-in and does not issue automatic retries for failed
allocation.

**Is GitHub Actions itself the GPU?** No. GitHub hosts the controller; Google
allocates the requested runtime. The laptop does not drive the computation.

**Can it run notebooks directly?** This version accepts a .py entrypoint and
committed supporting files only. Convert/review your notebook as Python before
committing it. Native .ipynb orchestration, Kaggle execution, scheduled workflows,
automatic checkpoint resume, notifications and result commits are not features
of this version.

**Can I run several models at once?** One workflow invocation runs one configured
script; the repository uses a shared concurrency group. Your script may implement
multiple experiments internally within the configured time and resource limits.

**Can I use a standard Colab notebook without GitHub?** Yes, but that is a
different workflow; this project is designed for authorized command-line
automation through GitHub Actions.

## References

- [GitHub Actions concurrency](https://docs.github.com/en/actions/concepts/workflows-and-actions/concurrency)
- [GitHub CLI: dispatch workflow](https://cli.github.com/manual/gh_workflow_run)
- [GitHub CLI: download run artifacts](https://cli.github.com/manual/gh_run_download)
- [GitHub CLI: set an encrypted secret](https://cli.github.com/manual/gh_secret_set)
- [Google Cloud ADC credentials](https://docs.cloud.google.com/docs/authentication/application-default-credentials)
- [Official Google Colab CLI](https://github.com/googlecolab/google-colab-cli)
- [Colab CLI 0.8.1](https://pypi.org/project/google-colab-cli/0.8.1/)
- [Colab FAQ and usage restrictions](https://research.google.com/colaboratory/faq.html)
- [GitHub Actions workflow triggers](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)
- [Colab Enterprise execution jobs](https://docs.cloud.google.com/colab/docs/schedule-notebook-run)
