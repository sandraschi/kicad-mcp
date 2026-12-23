# Development

## Requirements

Python 3.12+, [uv](https://docs.astral.sh/uv/), Node.js with npm, [just](https://github.com/casey/just) and KiCad 10.x.
Building the installer also needs Rust.

## Run from source

```powershell
just bootstrap   # install dependencies
just serve       # start server on port 11016
just web         # dashboard on http://localhost:11017
```

`start.ps1` starts both. Configuration and the editing backends: [INSTALL.md](../INSTALL.md).

The server listens on 127.0.0.1. Pass `--host 0.0.0.0` to `python -m kicad_mcp.server` to reach it from another PC;
there is no login, so only do that on a network you trust.

## Checks

```powershell
just test        # pytest
just lint        # ruff, biome, tsc
```

The tests need no KiCad.

## Layout

- `src/kicad_mcp/server.py`: FastAPI and FastMCP app, KiCad detection, `main()`
- `src/kicad_mcp/kicad_files.py`: reads boards, schematics and the installed libraries
- `src/kicad_mcp/tools/`: MCP tools
- `webapp/`: React dashboard
- `native/`: Tauri desktop app. It starts the packaged backend on port 11280; the port is set in
  `native/src/backend.rs`, `webapp/src/lib/api.ts` and `native/tauri.conf.json`

## Build

```powershell
native/build.ps1          # installer, tests the packaged backend over HTTP and stdio
scripts/mcpb-pack.ps1     # Claude Desktop bundle (needs mcp-central-docs next to this repo)
scripts/cua-smoke.py      # installs, clicks through and uninstalls the installer; takes over the screen
```
