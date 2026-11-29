# SETUP.md — development machine for `techlatam-agent`

Instructions for a coding agent (Claude Code) to prepare this machine for working on TechLatam Agent. A human can follow them too. If the machine is already set up for the `techlatam` repo, most of this is done; only sections 4, 5 and 6 add anything new.

## How to run this

> Read this file and set up my machine for developing this repository. Follow every section in order, skip anything already installed at a suitable version, and finish with the verification checklist.

## Rules for the agent

- **Detect the OS first** (macOS, Linux, or Windows). On Windows, work inside **WSL 2 (Ubuntu)**; if WSL isn't installed, stop and tell the maintainer how to install it (`wsl --install` in an administrator PowerShell, then reboot).
- **Use the OS's normal package manager:** Homebrew on macOS; `apt` on Ubuntu/WSL.
- **Ask before** any `sudo` command, before changing shell startup files, and before installing anything not listed here.
- **Never** create accounts, enter or store API keys, or accept paid plans. Model API keys are set by the maintainer as environment variables, never in files in this repo.
- **Don't modify the repository.**
- End with a short report: what you installed, the versions, anything skipped and why, and anything that needs the maintainer.

## 1. Base tools

Git, GitHub CLI (`gh`), make, jq, curl. Check each with `--version`. Ask the maintainer to run `gh auth login` if needed.

## 2. Go

- The version in `go.mod` (`toolchain` line); before `go.mod` exists, latest stable. Make sure `$(go env GOPATH)/bin` is on `PATH`.
- Pinned Go tools (`gotestsum` and others) are declared in `go.mod` with `tool` directives and run with `go tool <name>`.
- Install globally: golangci-lint **v2** (`golangci-lint --version` shows 2.x), `gopls` (`go install golang.org/x/tools/gopls@latest`), `govulncheck` (`go install golang.org/x/vuln/cmd/govulncheck@latest`).

## 3. Scanners

gitleaks and OSV-Scanner (Homebrew or release binaries; `go install github.com/google/osv-scanner/v2/cmd/osv-scanner@latest` also works).

## 4. Spec-driven workflow: GitHub Spec Kit

- Install `uv` if missing (official installer or Homebrew).
- Install the **current Spec Kit release, pinned to that exact version**. Check the github/spec-kit releases page for the latest tag and its documented install command (at the time of writing, the CLI is installed with `uv tool install specify-cli --from git+https://github.com/github/spec-kit.git@<tag>`). Record the tag in the report.
- Check: `specify --help`.
- **Don't run `specify init`**; the maintainer runs it once for the repository.

## 5. Models for local runs and evals

- **Ollama (optional, free local models):** install from its official site or Homebrew, start it, and pull one small model the maintainer chooses (ask which). Check: `ollama list`.
- **Cloud model keys:** don't set them. Tell the maintainer which environment variables the agent reads (for example `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`) so they can add them to their shell or keychain themselves. Live evals (`make eval-live`) are only run manually.

## 6. Browser for prefill (A10)

- The prefill feature drives a visible **Chrome or Chromium**. Check that one is installed (`google-chrome --version` or `chromium --version`; on macOS, check for Google Chrome in `/Applications`). On WSL, prefill needs a Linux Chrome inside WSL with WSLg, or it runs on macOS/Linux only; report which applies.
- Not needed until A10 is built.

## 7. Claude Code tooling

1. **Claude Code:** check `claude --version`; install or update if missing.
2. **Code intelligence:** in Claude Code, `/plugin` → install the official Go code-intelligence plugin, if available.
3. **RTK:** install following its README (github.com/rtk-ai/rtk); check `rtk --version`. This repo's hook decides which commands use it, so **don't run RTK's own global hook installer**.
4. `chmod +x .claude/hooks/*.sh`.

## 8. Verification checklist

Report each as ✅ (with version) or ❌ (with reason):

- [ ] OS detected; WSL 2 if on Windows
- [ ] git, gh, make, jq
- [ ] Go (matches `go.mod` if present), golangci-lint 2.x, gopls, govulncheck
- [ ] gitleaks, osv-scanner
- [ ] uv, Spec Kit (exact tag recorded)
- [ ] Ollama and a local model (optional)
- [ ] Chrome or Chromium (for A10, later)
- [ ] Claude Code, Go code-intelligence plugin, RTK
- [ ] `.claude/hooks/*.sh` executable
- [ ] `make lint` and `make test` (only once the Makefile exists)

**Needs the maintainer:** `gh auth login`, model API keys, the Ollama model choice, anything that needed `sudo`, and any ❌ above.
