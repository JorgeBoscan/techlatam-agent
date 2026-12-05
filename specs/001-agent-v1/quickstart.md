# Quickstart / validation: TechLatam Agent v1

## Offline (what CI runs)
```bash
uv sync --locked
make fmt lint test     # unit + flow tests on the fake MCP server and replayed model responses
make eval              # every scenario × every recorded provider/model; writes eval-results/*.json
make results && git diff --exit-code README.md   # table matches the committed results
```
Expected: all green, no network (tests patch the socket layer to fail on any connect).

## Live smoke (manual, maintainer's keys)
```bash
export TECHLATAM_TOKEN=…  ANTHROPIC_API_KEY=…
cat > config.toml <<'TOML'
[server]
url = "http://localhost:8081/mcp"
[model]
provider = "anthropic"
name = "claude-sonnet-5-5"
TOML
uv run techlatam-agent --config config.toml check          # lists 5 tools, model OK
uv run techlatam-agent --config config.toml profile cv.pdf # diff, answer n → nothing sent
uv run techlatam-agent --config config.toml review         # reports/<date>.md, usage line
# write "save" under one job and "discard too junior" under another, then:
uv run techlatam-agent --config config.toml triage reports/<date>.md   # lists 2 changes, y → applied
uv run techlatam-agent --config config.toml --provider ollama --model qwen3:4b review  # cost 0
make eval-live PROVIDER=anthropic MODEL=claude-sonnet-5-5   # re-records fixtures and results
```
Scenario checks map to spec US1–US6 acceptance scenarios; see [contracts/cli.md](contracts/cli.md).
