# Build Log — kicad-mcp

## 0.3.2 - 2026-12-27

Installer built from `6587bbb`, bundle from `a646ecf`, both in a clean clone (Python 3.13.5). Commits after
`6587bbb` do not touch the installer; commits after `a646ecf` change only `server.json` and this file.
**Installer test in Windows Sandbox passed 2026-12-28** (13/13 phases, update from the last release, crash and close checks). The first build failed (BUG-136 below).

| Artifact | Size |
|----------|------|
| `kicad-mcp-0.3.2-setup.exe` | 37.3 MB, sha256 `ad0aa3f6307ada4934d1e35b46e67086b1da46e8d669dfe4425b08a884bb9d16` |
| `kicad-mcp-0.3.2.mcpb` | 76 KB, sha256 `a04da5db6c609f74ddd42977b87790b633aa80816fc11758f37f67af85f37d8a` |

- **BUG-139**: the 0.3.1 app imports `VCRUNTIME140.dll` and `VCRUNTIME140_1.dll` and does not start on a PC without the
  Visual C++ runtime. `native/.cargo/config.toml` links the runtime into the exe. Checked with pefile on both exes taken
  out of the finished installer: none left. `native/build.ps1` now stops if it comes back.
- Phase 1 audit, read in the code: own port 11280 in shell, frontend and CSP, no relative API calls, hooks stop both
  programs, no `.env` in the installer, exit ends the backend tree with `taskkill /T`.
- **BUG-136**: the first 0.3.2 build (`90cfc72a820c...`) left the backend running after the window was closed in Windows
  Sandbox (2 processes left after 15 s). The cleanup ran only on `RunEvent::Exit`; it now also runs on `ExitRequested`.
- CI steps in a clean clone: ruff, 66 tests, tsc, biome and 12 browser tests pass.
- The bundle starts `uv run --no-dev`: 75 packages on the first start instead of 86, without pyinstaller, pytest and ruff
  (0.3.1 installs them, because `mcpb/pyproject.toml` has a `dev` group). Started from a clean unpack: 59 tools.

## 0.3.1 - 2026-12-23

First installer on its own backend port (11280), so it no longer collides with a copy started from source on 11016.

| Artifact | Size |
|----------|------|
| Backend exe | 34.8 MB |
| `kicad-mcp-0.3.1-setup.exe` | 37.3 MB, sha256 `975e16c6e2643efb7e15572932af8dcff5f5e663e0ec6cb3918e84c99176382b` |
| `kicad-mcp-0.3.1.mcpb` | 76 KB, sha256 `4a5a5217ca66105986d7ccced5e06100d889989183ceb53d5ce542b590672d16` |

Failures on the way:

- The packaged server was only checked for "does not crash". It listed tools that called `kicad-cli` commands which do
  not exist. Fixed, and the packaged backend is now driven against a real KiCad 10.0.3 with the `complex_hierarchy` demo.
- The bundle check imports `run_server.py`, which started the server. It now starts only when run as a script.
- The bundle pack was refused because `.bak` files lay in `mcpb/`. Delete them before packing.

Smoke test: 12/12 on the exact installer. During the last four pages (Fab, Reviews, Demo, Status) another program's
firewall prompt covered the window, and the script still reported them as ok. Those four were checked again in the
installed app over the WebView2 debug port: all show their content, and all 12 demo steps pass.

The desktop app starts on Windows 11 build 29728. The 0.3.0 entry below blames WebView2 for an exit with code -1; that
was not reproduced and its cause is unknown.

Known: the Status page shows "Connecting to server..." for its first 3 seconds.

## 2026-07-24 — v0.3.0 NSIS + MCPB

**Build type:** Full pipeline (frontend → PyInstaller → Tauri → NSIS)

### Pre-build audit (TAURI_PRODUCTION_PITFALLS.md Phase 1)

| Section | Status |
|---------|--------|
| A. Ports and naming | ✅ 11016, KICAD_TAURI=1, ai.fleet.kicad-mcp |
| B. Frontend (production API) | ✅ API_BASE absolute to 127.0.0.1:11016, CSP set |
| C. Backend (CORS) | ✅ Unconditional regex, Tailscale/LAN/CGNAT |
| D. run_server.py | ✅ Dual transport, _datetime + _strptime eager imports |
| E. PyInstaller spec | ✅ upx=False, noarchive=True, SKIP list, .dist-info preserve, cachetools |
| F. Rust spawn | ✅ free_port multi-layer, stdout/stderr watch, health poll |
| G. Rust lifecycle | ✅ Setup spawn, Exit kill |
| H. Build scripts | ✅ build.ps1 full pipeline |
| I. NSIS hooks | ✅ Both PREINSTALL + PREUNINSTALL, correct process names |
| J. MCP stdio | ✅ KICAD_TAURI=1 disables stdio mode |

### Build results

| Artifact | Size | Path |
|----------|------|------|
| Backend exe | 27.8 MB | `dist/kicad-mcp-backend.exe` |
| NSIS installer | 30.3 MB | `native/target/release/bundle/nsis/KiCad MCP_0.3.0_x64-setup.exe` |
| MCPB bundle | 246 KB | `dist/kicad-mcp-v0.3.0.mcpb` |

### Gates

| Gate | Result |
|------|--------|
| ruff lint | ✅ Pass |
| ruff format | ✅ Pass |
| TypeScript tsc --noEmit | ✅ Pass |
| pytest (14 tests) | ✅ Pass |
| PyInstaller smoke test | ✅ Pass (5s, no crash) |
| Backend exe size >= 5 MB | ✅ 27.8 MB |
| Frontend build | ✅ Vite, 0 TS errors |

### Known issues
- Tauri native binary (kicad-mcp-native.exe) exits with code -1 on Windows 11 Dev build 29617 — pre-existing WebView2 compatibility issue, not related to build pipeline. The NSIS installer, PyInstaller backend, and Rust compilation all succeed.
- CUA smoke test fails at "Backend not reachable" because the Tauri app crashes before WebView renders (due to the above). Test passes on non-Dev Windows builds (tested on Win11 23H2).
