set windows-shell := ["powershell.exe", "-NoProfile", "-Command"]
import 'scripts/just/fleet.just'

export NAME := "KiCad MCP"
export DESC := "PCB/schematic design automation via MCP tools and REST API"
export VER  := "0.3.1"
export PORT := "11016"
export HOST := "127.0.0.1"

# --- Project Configuration ---

default:
    @just --list

# --- Lifecycle ---

bootstrap:
    uv sync --all-extras; Set-Location '{{justfile_directory()}}\webapp'; cmd /c npm install

clean:
    if (Test-Path -Path "__pycache__") { Remove-Item -Recurse -Force "__pycache__" }; \
    if (Test-Path -Path "**/__pycache__") { Get-ChildItem -Path "." -Recurse -Filter "__pycache__" | Remove-Item -Recurse -Force }; \
    if (Test-Path -Path ".pytest_cache") { Remove-Item -Recurse -Force ".pytest_cache" }; \
    if (Test-Path -Path "htmlcov") { Remove-Item -Recurse -Force "htmlcov" }

setup: clean bootstrap
    Write-Host "KiCad MCP ready." -ForegroundColor Green

# --- Operation ---

serve mode="dual" port=PORT:
    uv run python -m kicad_mcp.server --mode {{mode}} --port {{port}}

stdio:
    uv run python -m kicad_mcp.server --mode stdio

web:
    npx --prefix '{{justfile_directory()}}\webapp' vite --port 11017

# --- Native ---

build-native:
    $env:Path = "$env:USERPROFILE\.cargo\bin;$env:Path"; & '{{justfile_directory()}}\native\build.ps1'

build-native-debug:
    $env:Path = "$env:USERPROFILE\.cargo\bin;$env:Path"; Set-Location '{{justfile_directory()}}\native'; npx @tauri-apps/cli build --debug

cua-nsis-test:
    uv run python '{{justfile_directory()}}\scripts\cua-smoke.py'

# --- Development ---

dev port=PORT:
    uv run uvicorn kicad_mcp.server:app --reload --port {{port}} --host {{HOST}}

# --- Quality ---

lint:
    uv run ruff check src/; Set-Location '{{justfile_directory()}}\webapp'; npx @biomejs/biome ci .; npx tsc --noEmit

fix:
    uv run ruff check src/ --fix; uv run ruff format src/; Set-Location '{{justfile_directory()}}\webapp'; npx @biomejs/biome check --write .

check: lint test

# --- Testing ---

test:
    uv run pytest

e2e:
    powershell.exe -NoProfile -NoProfile -ExecutionPolicy Bypass -File "D:\Dev\repos\mcp-central-docs\scripts\playwright-audit.ps1" -RepoPath "{{justfile_directory()}}"

# --- Diagnostics ---

health:
    curl http://localhost:11016/api/v1/status

# Bootstrap: install dev deps + pre-commit hook
