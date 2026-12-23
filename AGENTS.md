# kicad-mcp Agent Context

Fleet MCP server for KiCad PCB/schematic automation. **v0.3.1**, hybrid install support.

## Hybrid KiCad (read first)

| Lane | Env | KiCad |
|------|-----|-------|
| Export / DRC / ERC | `KICAD_CLI_PATH` | 10.0.x stable |
| Headless CRUD | `KICAD_IPC_CLI_PATH` + `--extra ipc` | 11 nightly + kicad-python |

Docs: `docs/NIGHTLY_HEADLESS.md` · Fleet: `mcp-central-docs/projects/kicad-mcp/HYBRID_INSTALL.md`

Probe: `uv run python -m kicad_mcp.scripts.probe_ipc_headless`

Status tool: `kicad_status` → check `crud_backend` (`ipc` | `tcp` | `none`).

## Key modules

| Path | Role |
|------|------|
| `src/kicad_mcp/kicad_install.py` | CLI discovery, stable vs IPC resolution |
| `src/kicad_mcp/ipc_backend.py` | Headless kipy session |
| `src/kicad_mcp/crud_router.py` | IPC vs TCP dispatch |
| `src/kicad_mcp/kicad_files.py` | Reads boards, schematics and the installed libraries |
| `src/kicad_mcp/tools/pcb.py` | PCB MCP tools |
| `src/kicad_mcp/kc_bridge.py` | Legacy TCP bridge (KiCad GUI) |

## Quick Ref

```powershell
uv sync --extra ipc
uv run pytest tests/ -q
uv run python -m kicad_mcp.scripts.probe_ipc_headless
just serve
```

## Agent rules

- Use **copies** of `.kicad_pcb` in `%TEMP%\kicad_mcp_work\uploads\` for CRUD experiments.
- Do not save production boards with 11 nightly without backup (format may exceed 10.0.3).
- DRC and manufacturing exports: always stable `KICAD_CLI_PATH`, not IPC.
- If `crud_backend` is `none`, CRUD tools fail — run probe or install nightly.

See `justfile` for bootstrap, serve, lint, test, e2e.


## Fleet rules: line endings and branches

- Line endings are LF only (UTF-8, no BOM); only `.bat` and `.cmd` keep CRLF. The repo's
  `.gitattributes` (`* text=auto eol=lf`) and `.editorconfig` enforce this; do not remove or
  loosen them. If a tool wrote CRLF, convert your own files back to LF before committing, and
  never commit a whole-file line-ending diff.
- One trunk: work on the default branch. Do not leave `agent/*`, feature or WIP branches behind.
  If a risky change needs isolation, use a short-lived branch or worktree, rebase it onto the
  trunk, merge it and delete it before you finish.
- Before pushing, `git fetch` and rebase onto the remote trunk. Never force-push the trunk.
- Full rules: `mcp-central-docs/templates/agent_kit/AGENTS.md` and
  `mcp-central-docs/standards/GIT_AND_GITHUB.md`.
