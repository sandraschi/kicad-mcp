"""Board, schematic and library readers, on small files (no KiCad needed)."""

import asyncio

import pytest

from kicad_mcp import kicad_files

BOARD = """(kicad_pcb (version 20241229) (generator "pcbnew")
  (general (thickness 1.6))
  (layers (0 "F.Cu" signal) (2 "B.Cu" signal) (25 "Edge.Cuts" user))
  (net 0 "") (net 1 "GND") (net 2 "VCC")
  (footprint "Resistor_SMD:R_0603" (layer "F.Cu") (at 10 20 90)
    (property "Reference" "R1") (property "Value" "10k")
    (pad "1" smd roundrect (at -0.8 0) (net 1 "GND"))
    (pad "2" smd roundrect (at 0.8 0) (net 2 "VCC")))
  (gr_rect (start 0 0) (end 50 30) (layer "Edge.Cuts"))
  (gr_line (start 0 0) (end 500 30) (layer "F.SilkS"))
  (segment (start 1 2) (end 3 4) (width 0.25) (layer "F.Cu") (net 1))
  (via (at 5 6) (size 0.8) (drill 0.4) (layers "F.Cu" "B.Cu") (net 2)))
"""

ROOT_SCH = """(kicad_sch (version 20250114)
  (symbol (lib_id "Device:R") (property "Reference" "R1"))
  (symbol (lib_id "Amp:LM358") (property "Reference" "U1"))
  (symbol (lib_id "Amp:LM358") (property "Reference" "U1"))
  (symbol (lib_id "power:GND") (property "Reference" "#PWR01"))
  (wire (pts (xy 0 0) (xy 1 1)))
  (sheet (property "Sheetname" "a") (property "Sheetfile" "sub.kicad_sch"))
  (sheet (property "Sheetname" "b") (property "Sheetfile" "gone.kicad_sch")))
"""
SUB_SCH = '(kicad_sch (version 20250114) (symbol (property "Reference" "C1")) (label "X"))'


@pytest.fixture
def board(tmp_path):
    path = tmp_path / "b.kicad_pcb"
    path.write_text(BOARD, encoding="utf-8")
    return str(path)


def test_board_info(board):
    info = kicad_files.board_info(board)
    assert info["copper_layers"] == ["F.Cu", "B.Cu"]
    assert (info["component_count"], info["net_count"], info["track_count"], info["via_count"]) == (1, 2, 1, 1)
    assert info["outline_mm"] == {"width": 50.0, "height": 30.0}  # silkscreen line ignored


def test_board_components_and_pads(board):
    part = kicad_files.board_component(board, "R1")
    assert part is not None
    assert (part["value"], part["library"], part["footprint"]) == ("10k", "Resistor_SMD", "R_0603")
    assert part["position_mm"] == {"x": 10.0, "y": 20.0}
    assert part["rotation_deg"] == 90.0
    assert [p["net"] for p in part["pads"]] == ["GND", "VCC"]
    assert kicad_files.board_component(board, "R99") is None


def test_board_nets_and_tracks(board):
    assert kicad_files.board_nets(board) == [
        {"name": "GND", "pad_count": 1, "pads": ["R1.1"]},
        {"name": "VCC", "pad_count": 1, "pads": ["R1.2"]},
    ]
    track, via = kicad_files.board_tracks(board)
    assert (track["type"], track["net"], track["width_mm"]) == ("TRACK", "GND", 0.25)
    assert (via["type"], via["net"], via["layer"]) == ("VIA", "VCC", "F.Cu-B.Cu")


def test_nets_by_name_only(tmp_path):
    """KiCad 10 boards have no net table; items name their net directly."""
    path = tmp_path / "ten.kicad_pcb"
    text = BOARD.replace('(net 0 "") (net 1 "GND") (net 2 "VCC")', "")
    text = text.replace('(net 1 "GND")', '(net "GND")').replace('(net 2 "VCC")', '(net "VCC")')
    path.write_text(text.replace("(net 1)", '(net "GND")').replace("(net 2)", '(net "VCC")'), encoding="utf-8")
    assert [n["name"] for n in kicad_files.board_nets(str(path))] == ["GND", "VCC"]
    assert kicad_files.board_tracks(str(path))[0]["net"] == "GND"


def test_schematic_info_follows_sheets(tmp_path):
    (tmp_path / "root.kicad_sch").write_text(ROOT_SCH, encoding="utf-8")
    (tmp_path / "sub.kicad_sch").write_text(SUB_SCH, encoding="utf-8")
    info = kicad_files.schematic_info(str(tmp_path / "root.kicad_sch"))
    assert (info["sheets"], info["symbols"], info["power_symbols"]) == (2, 3, 1)  # U1 has two units
    assert (info["wires"], info["labels"]) == (1, 1)
    assert info["missing_sheets"] == ["gone.kicad_sch"]


@pytest.fixture
def libraries(tmp_path, monkeypatch):
    (tmp_path / "fp" / "Package_SO.pretty").mkdir(parents=True)
    for name in ("SOIC-8_3.9x4.9mm", "SOIC-16_3.9x9.9mm"):
        (tmp_path / "fp" / "Package_SO.pretty" / f"{name}.kicad_mod").write_text("", encoding="utf-8")
    (tmp_path / "sym").mkdir()
    (tmp_path / "sym" / "Device.kicad_sym").write_text(
        '(kicad_symbol_lib\n\t(symbol "R"\n\t\t(symbol "R_0_1"\n\t\t)\n\t)\n\t(symbol "C"\n\t)\n)\n', encoding="utf-8"
    )
    monkeypatch.setenv("KICAD_MCP_FOOTPRINT_DIR", str(tmp_path / "fp"))
    monkeypatch.setenv("KICAD_MCP_SYMBOL_DIR", str(tmp_path / "sym"))


def _run(name, **kwargs):
    from kicad_mcp.server import _all_tools

    return asyncio.run(_all_tools[name](**kwargs))


def test_library_search(libraries):
    found = _run("lib_find_footprint", query="soic 8_")
    assert found["data"]["results"] == [{"name": "SOIC-8_3.9x4.9mm", "library": "Package_SO"}]
    assert _run("lib_list_footprints")["data"]["libraries"] == ["Package_SO"]
    # Units inside a symbol (R_0_1) are not symbols of their own.
    assert _run("lib_list_symbols", library="Device")["data"]["symbols"] == ["Device:R", "Device:C"]


def test_library_missing_is_an_error(monkeypatch, tmp_path):
    monkeypatch.setenv("KICAD_MCP_FOOTPRINT_DIR", str(tmp_path / "none"))
    assert _run("lib_list_footprints")["success"] is False
