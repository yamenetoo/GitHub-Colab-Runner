# Security and cost controls

- Only enable for trusted repository code on main. Do not enable secret-bearing
  jobs on pull_request_target, arbitrary dispatch refs, forks, or untrusted commits.
- Keep the colab environment restricted to main, protect the branch, and review
  changes to .github/workflows and scripts. Use a private repo during initial setup.
- A user ADC JSON is extremely sensitive; it can hold a refresh token with
  broad Google scopes. It is not a narrowly scoped GitHub token. Use a dedicated
  research account, disclose it to no one, avoid printing it, and revoke/rotate
  it if compromised. Only put it in the protected GitHub environment secret.
- The workflow writes the ADC to a temporary file with restrictive permissions,
  removes the secret from the environment, and deletes the file in an EXIT trap.
  GitHub-hosted runners are ephemeral, but this design cannot guard against
  malicious code in a trusted branch or compromised dependencies.
- For production prefer Google Cloud service identities and Workload Identity
  Federation with Colab Enterprise's execution API. Do not assume service
  account credentials work with consumer Colab.
- Only git archive of experiment/ is sent to Colab. Do not commit credentials,
  sensitive datasets or other secrets anywhere in that directory. The experiment
  runs with whatever access the allocated Colab runtime provides, not with the
  ADC JSON intentionally uploaded.
- GitHub Actions artifact access follows repository permissions. Do not put
  confidential outputs into a public repo's artifacts.
- Explicit opt-in COLAB_ENABLED=true, serial jobs and bounded execution time
  reduce accidental compute spending. A canceled or stranded runtime can still
  consume compute units; check Colab when cleanup is unconfirmed.
- GPU choices are requested, not guaranteed. A missing GPU fails the remote
  payload rather than silently reporting successful CPU work.
- No UI scraping, multi-account quota evasion, artificial liveness or proxying.
