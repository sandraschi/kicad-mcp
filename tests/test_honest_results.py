"""Nothing invented: unbuilt features say so, failed exports fail, and MCP clients get stdio."""

import asyncio
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from kicad_mcp import __version__, server

ROOT = Path(__file__).parent.parent


@pytest.fixture
def client():
    return TestClient(server.app, base_url="http://127.0.0.1:11016")


def test_part_data_is_not_implemented(client):
    body = client.get("/api/v1/component/LM358").json()
    assert (body["success"], body["status"]) == (False, "not_implemented")
    assert "data" not in body


def test_ai_audit_is_not_implemented_and_saves_nothing(client):
    review = client.post("/api/v1/review/create?board_name=x").json()["review_id"]
    body = client.post(f"/api/v1/review/{review}/ai-audit").json()
    assert (body["success"], body["status"]) == (False, "not_implemented")
    assert client.get(f"/api/v1/review/{review}").json()["review"]["ai_summary"] is None


def test_fab_export_without_gerbers_fails(client):
    body = client.post("/api/v1/fab/export?board_name=nothing_here.kicad_pcb").json()
    assert body["success"] is False
    assert "pcb_export_gerber" in body["error"]


def test_download_stays_in_its_folder(client):
    secret = Path(server.WORK_DIR) / "secret.txt"
    secret.write_text("x", encoding="utf-8")
    try:
        assert client.get("/api/v1/download/..%5Csecret.txt").status_code == 404
    finally:
        secret.unlink()


def test_request_log_is_not_a_tool():
    names = [t.name for t in asyncio.run(server.mcp.list_tools())]
    assert "kicad_status" in names
    assert not [n for n in names if "snapshot" in n or "demo_load" in n]


@pytest.mark.parametrize("script", ["run_server.py", "mcpb/run_server.py"])
def test_start_without_arguments_is_stdio(script, monkeypatch):
    seen = []
    monkeypatch.setattr(server, "main", lambda: seen.append(list(sys.argv)))
    monkeypatch.setattr(sys, "argv", [script])
    monkeypatch.setattr(sys, "path", list(sys.path))
    for name in ("MCP_PORT", "PORT"):
        monkeypatch.delenv(name, raising=False)
    exec(  # noqa: S102
        compile((ROOT / script).read_text(encoding="utf-8"), script, "exec"),
        {"__name__": "__main__", "__file__": str(ROOT / script)},
    )
    assert seen[0][1:] == ["--mode", "stdio"]


def test_version_matches_everywhere():
    import json
    import tomllib

    assert tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"] == __version__
    for rel in ("mcpb/manifest.json", "native/tauri.conf.json", "server.json"):
        assert json.loads((ROOT / rel).read_text(encoding="utf-8"))["version"] == __version__, rel
