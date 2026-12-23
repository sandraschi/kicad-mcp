"""Read-only inspection of KiCad files: boards, schematics and the installed libraries.

kicad-cli has no `info`, `list-footprints`, `list-symbols` or board BOM command (checked against
KiCad 10.0.3), so this data comes from the files themselves. No CRUD backend is needed.
"""

from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path

from kicad_mcp.sch_sexpr import find_child, find_children, parse, unquote

# ── Helpers ──────────────────────────────────────────────────────────────────


def _load(path: str) -> list:
    return parse(Path(path).read_text(encoding="utf-8"))


def _value(node: list, head: str, default: str = "") -> str:
    child = find_child(node, head)
    return unquote(child[1]) if child and len(child) > 1 and isinstance(child[1], str) else default


def _xy(node: list, head: str) -> dict[str, float]:
    child = find_child(node, head)
    return {"x": float(child[1]), "y": float(child[2])} if child and len(child) > 2 else {"x": 0.0, "y": 0.0}


def _properties(node: list) -> dict[str, str]:
    return {unquote(p[1]): unquote(p[2]) for p in find_children(node, "property") if len(p) > 2}


# ── Boards ───────────────────────────────────────────────────────────────────


def _net_table(tree: list) -> dict[str, str]:
    """Net code -> name. Boards from KiCad 10 on refer to nets by name and have no table."""
    return {n[1]: unquote(n[2]) for n in find_children(tree, "net") if len(n) > 2}


def _net_name(node: list, table: dict[str, str]) -> str:
    net = find_child(node, "net")
    if not net or len(net) < 2:
        return ""
    return unquote(net[2]) if len(net) > 2 else table.get(net[1], unquote(net[1]))


def _component(footprint: list) -> dict:
    props = _properties(footprint)
    at = find_child(footprint, "at") or []
    library, _, name = unquote(footprint[1]).rpartition(":")
    return {
        "reference": props.get("Reference", ""),
        "value": props.get("Value", ""),
        "footprint": name,
        "library": library,
        "layer": _value(footprint, "layer"),
        "position_mm": _xy(footprint, "at"),
        "rotation_deg": float(at[3]) if len(at) > 3 else 0.0,
    }


def board_layers(path: str) -> list[str]:
    """Names of all layers enabled on the board."""
    layers = find_child(_load(path), "layers") or []
    return [unquote(entry[1]) for entry in layers[1:] if isinstance(entry, list) and len(entry) > 1]


def board_info(path: str) -> dict:
    """Layer, component, net and track counts, thickness and outline size."""
    tree = _load(path)
    layers = find_child(tree, "layers") or []
    names = [unquote(entry[1]) for entry in layers[1:] if isinstance(entry, list) and len(entry) > 1]
    copper = [n for n in names if n.endswith(".Cu")]
    general = find_child(tree, "general") or []
    xs: list[float] = []
    ys: list[float] = []
    for kind in ("gr_line", "gr_arc", "gr_rect", "gr_poly", "gr_circle", "gr_curve"):
        for shape in find_children(tree, kind):
            if _value(shape, "layer") != "Edge.Cuts":
                continue
            points = [p for head in ("start", "mid", "end") for p in find_children(shape, head)]
            for pts in find_children(shape, "pts"):
                points += find_children(pts, "xy")
            if kind == "gr_circle":
                center, end = _xy(shape, "center"), _xy(shape, "end")
                radius = ((end["x"] - center["x"]) ** 2 + (end["y"] - center["y"]) ** 2) ** 0.5
                xs += [center["x"] - radius, center["x"] + radius]
                ys += [center["y"] - radius, center["y"] + radius]
                continue
            xs += [float(p[1]) for p in points]
            ys += [float(p[2]) for p in points]
    return {
        "filename": os.path.basename(path),
        "layer_count": len(copper),
        "copper_layers": copper,
        "component_count": len(find_children(tree, "footprint")),
        "net_count": len(_collect_nets(tree)),
        "track_count": len(find_children(tree, "segment")) + len(find_children(tree, "arc")),
        "via_count": len(find_children(tree, "via")),
        "zone_count": len(find_children(tree, "zone")),
        "thickness_mm": float(_value(general, "thickness", "0") or 0),
        "outline_mm": {"width": round(max(xs) - min(xs), 3), "height": round(max(ys) - min(ys), 3)} if xs else None,
        "backend": "file",
    }


def board_components(path: str) -> list[dict]:
    return [_component(fp) for fp in find_children(_load(path), "footprint")]


def board_component(path: str, reference: str) -> dict | None:
    """One component with its pads, or None if the reference is not on the board."""
    tree = _load(path)
    table = _net_table(tree)
    for footprint in find_children(tree, "footprint"):
        if _properties(footprint).get("Reference") != reference:
            continue
        pads = [
            {
                "number": unquote(pad[1]),
                "type": unquote(pad[2]) if len(pad) > 2 and isinstance(pad[2], str) else "",
                # Relative to the footprint's own origin and rotation, as stored in the file.
                "offset_mm": _xy(pad, "at"),
                "net": _net_name(pad, table),
            }
            for pad in find_children(footprint, "pad")
        ]
        return {**_component(footprint), "pads": pads}
    return None


def _collect_nets(tree: list) -> dict[str, list[str]]:
    """Net name -> pads ("R1.2") connected to it."""
    table = _net_table(tree)
    nets: dict[str, list[str]] = {name: [] for name in table.values() if name}
    for footprint in find_children(tree, "footprint"):
        reference = _properties(footprint).get("Reference", "")
        for pad in find_children(footprint, "pad"):
            name = _net_name(pad, table)
            if name:
                nets.setdefault(name, []).append(f"{reference}.{unquote(pad[1])}")
    for kind in ("segment", "arc", "via", "zone"):
        for item in find_children(tree, kind):
            name = _net_name(item, table)
            if name:
                nets.setdefault(name, [])
    return nets


def board_nets(path: str) -> list[dict]:
    return [
        {"name": name, "pad_count": len(pads), "pads": pads}
        for name, pads in sorted(_collect_nets(_load(path)).items())
    ]


def board_tracks(path: str) -> list[dict]:
    tree = _load(path)
    table = _net_table(tree)
    out = [
        {
            "type": "TRACK" if kind == "segment" else "ARC",
            "layer": _value(item, "layer"),
            "width_mm": float(_value(item, "width", "0")),
            "start_mm": _xy(item, "start"),
            "end_mm": _xy(item, "end"),
            "net": _net_name(item, table),
        }
        for kind in ("segment", "arc")
        for item in find_children(tree, kind)
    ]
    for via in find_children(tree, "via"):
        at = _xy(via, "at")
        size = float(_value(via, "size", "0"))
        layers = [unquote(x) for x in (find_child(via, "layers") or [])[1:]]
        out.append(
            {
                "type": "VIA",
                "layer": "-".join(layers),
                "width_mm": size,
                "diameter_mm": size,
                "drill_mm": float(_value(via, "drill", "0")),
                "start_mm": at,
                "end_mm": at,
                "net": _net_name(via, table),
            }
        )
    return out


# ── Schematics ───────────────────────────────────────────────────────────────


def schematic_info(path: str) -> dict:
    """Sheet and symbol counts over the whole hierarchy (a sheet used twice counts twice)."""
    totals = {"sheets": 0, "symbols": 0, "power_symbols": 0, "wires": 0, "labels": 0}
    missing: list[str] = []

    def visit(file: Path, above: tuple[Path, ...]) -> None:
        if not file.is_file() or file in above:
            missing.append(file.name)
            return
        tree = _load(str(file))
        totals["sheets"] += 1
        units: set[str] = set()
        for symbol in find_children(tree, "symbol"):
            reference = _properties(symbol).get("Reference", "")
            if reference.startswith("#"):
                totals["power_symbols"] += 1
            elif reference.endswith("?") or reference not in units:
                units.add(reference)  # further units of the same part are not new parts
                totals["symbols"] += 1
        totals["wires"] += len(find_children(tree, "wire"))
        for head in ("label", "global_label", "hierarchical_label"):
            totals["labels"] += len(find_children(tree, head))
        for sheet in find_children(tree, "sheet"):
            props = _properties(sheet)
            name = props.get("Sheetfile") or props.get("Sheet file")
            if name:
                visit((file.parent / name).resolve(), (*above, file))

    visit(Path(path).resolve(), ())
    return {"filename": os.path.basename(path), **totals, "missing_sheets": missing, "backend": "file"}


# ── Installed libraries ──────────────────────────────────────────────────────

_SYMBOL = re.compile(r'^(?:\t| {2})\(symbol\s+"((?:[^"\\]|\\.)+)"', re.MULTILINE)


def library_dirs(cli_path: str | None) -> tuple[Path | None, Path | None]:
    """(footprints, symbols) folders of the KiCad install that kicad-cli belongs to."""

    def pick(kind: str, folder: str) -> Path | None:
        override = os.environ.get(f"KICAD_MCP_{kind}_DIR")
        if override:
            return Path(override) if Path(override).is_dir() else None
        if not cli_path:
            return None
        base = Path(cli_path).parent.parent
        for candidate in (base / "share" / "kicad" / folder, base / "SharedSupport" / folder):
            if candidate.is_dir():
                return candidate
        return Path("/usr/share/kicad") / folder if Path("/usr/share/kicad", folder).is_dir() else None

    return pick("FOOTPRINT", "footprints"), pick("SYMBOL", "symbols")


@lru_cache(maxsize=4)
def footprint_index(root: Path) -> list[tuple[str, str]]:
    """(library, footprint) for every installed footprint."""
    return [(lib.stem, mod.stem) for lib in sorted(root.glob("*.pretty")) for mod in sorted(lib.glob("*.kicad_mod"))]


@lru_cache(maxsize=4)
def symbol_index(root: Path) -> list[tuple[str, str]]:
    """(library, symbol) for every installed symbol."""
    return [
        (lib.stem, unquote(f'"{name}"'))
        for lib in sorted(root.glob("*.kicad_sym"))
        for name in _SYMBOL.findall(lib.read_text(encoding="utf-8"))
    ]


def search_index(index: list[tuple[str, str]], query: str = "", library: str = "") -> list[dict[str, str]]:
    """Entries of `library` (all if empty) whose "library:name" contains every word of `query`."""
    words = query.lower().split()
    return [
        {"name": name, "library": lib}
        for lib, name in index
        if (not library or lib.lower() == library.lower()) and all(w in f"{lib}:{name}".lower() for w in words)
    ]
