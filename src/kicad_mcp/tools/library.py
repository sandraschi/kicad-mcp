"""
Library MCP tools for KiCad.

Footprint and symbol search, listing and SVG export. Listing and search read the libraries of the
installed KiCad (kicad-cli has no command for that); SVG export uses kicad-cli.

Registered via register_library_tools(mcp, **deps) - called from server.py.
"""

import asyncio
import logging
import os
import shutil
import tempfile
from pathlib import Path
from typing import Annotated

from pydantic import Field

from kicad_mcp.kicad_files import footprint_index, library_dirs, search_index, symbol_index
from kicad_mcp.tools._annotations import MUTATING as _MUTATING
from kicad_mcp.tools._annotations import READ_ONLY as _READ_ONLY

logger = logging.getLogger("kicad-mcp.library")


def register_library_tools(
    mcp,
    state: dict,
    run_kicad_cli,
    output_dir: str,
):
    """Register all Library MCP tools on the FastMCP instance."""

    def _root(kind: str) -> Path | None:
        footprints, symbols = library_dirs(state.get("kicad_cli_path"))
        return footprints if kind == "footprint" else symbols

    async def _index(kind: str) -> list[tuple[str, str]] | None:
        root = _root(kind)
        if root is None:
            return None
        return await asyncio.to_thread(footprint_index if kind == "footprint" else symbol_index, root)

    def _no_libraries(kind: str) -> dict:
        return {
            "success": False,
            "message": f"No KiCad {kind} libraries found. Install KiCad, or set KICAD_MCP_{kind.upper()}_DIR.",
            "data": None,
        }

    async def _list(kind: str, library: str, search: str, limit: int) -> dict:
        index = await _index(kind)
        if index is None:
            return _no_libraries(kind)
        if not library and not search:
            names = sorted({lib for lib, _ in index})
            return {"success": True, "data": {"libraries": names, "count": len(names)}}
        hits = search_index(index, search, library)
        names = [f"{h['library']}:{h['name']}" for h in hits[:limit]]
        return {"success": True, "data": {f"{kind}s": names, "count": len(names), "total": len(hits)}}

    async def _find(kind: str, query: str, limit: int) -> dict:
        index = await _index(kind)
        if index is None:
            return _no_libraries(kind)
        hits = search_index(index, query)
        return {"success": True, "data": {"results": hits[:limit], "count": len(hits[:limit]), "total": len(hits)}}

    async def _export_svg(kind: str, name: str, library: str, output_name: str) -> dict:
        def fail(message: str) -> dict:
            return {"success": False, "message": message, "output": output_name, "data": None}

        index = await _index(kind)
        if index is None:
            return _no_libraries(kind)
        if ":" in name:
            library, name = name.split(":", 1)
        found = [h for h in search_index(index, "", library) if h["name"] == name]
        if not found:
            return fail(f"No {kind} '{name}' in {library or 'any installed library'}. Use lib_find_{kind} to search.")
        if len(found) > 1:
            return fail(f"'{name}' is in several libraries: {', '.join(h['library'] for h in found)}. Pass library.")
        root = _root(kind)
        assert root is not None
        if kind == "footprint":
            args = ["fp", "export", "svg", str(root / f"{found[0]['library']}.pretty"), "--footprint", name]
        else:
            args = ["sym", "export", "svg", str(root / f"{found[0]['library']}.kicad_sym"), "--symbol", name]
        output_path = os.path.join(output_dir, output_name)
        # kicad-cli takes a folder and picks the file names itself (one file per symbol unit).
        with tempfile.TemporaryDirectory(dir=output_dir) as tmp:
            result = await run_kicad_cli([*args, "--output", tmp])
            files = sorted(Path(tmp).glob("*.svg"))
            if not result["success"] or not files:
                return fail(result.get("stderr") or f"{kind.capitalize()} SVG export failed")
            shutil.move(files[0], output_path)
        return {
            "success": True,
            "output": output_name,
            "data": {"path": output_path, "size_kb": os.path.getsize(output_path) / 1024, "units": len(files)},
        }

    # ── lib_list_footprints ─────────────────────────────────────────────

    @mcp.tool(annotations=_READ_ONLY, version="0.2.0")
    async def lib_list_footprints(
        library: Annotated[
            str,
            Field(
                description="Footprint library name (e.g. 'Capacitor_SMD', 'Resistor_SMD'). Empty = list all libraries."
            ),
        ] = "",
        search: Annotated[str, Field(description="Filter footprints by name; every word must match.")] = "",
        limit: Annotated[int, Field(description="Max results.", ge=1, le=200)] = 50,
    ) -> dict:
        """List installed footprints, or the library names if neither library nor search is given.

        ## Return Format
        {"success": bool, "data": {"footprints": ["library:name", ...], "count": int, "total": int}}
        {"success": bool, "data": {"libraries": [str, ...], "count": int}}

        ## Examples
        await lib_list_footprints(library="Capacitor_SMD")
        await lib_list_footprints(search="0805", limit=20)
        """
        return await _list("footprint", library, search, limit)

    # ── lib_list_symbols ────────────────────────────────────────────────

    @mcp.tool(annotations=_READ_ONLY, version="0.2.0")
    async def lib_list_symbols(
        library: Annotated[str, Field(description="Symbol library name. Empty = list all libraries.")] = "",
        search: Annotated[str, Field(description="Filter symbols by name; every word must match.")] = "",
        limit: Annotated[int, Field(description="Max results.", ge=1, le=200)] = 50,
    ) -> dict:
        """List installed schematic symbols, or the library names if neither library nor search is given.

        ## Return Format
        {"success": bool, "data": {"symbols": ["library:name", ...], "count": int, "total": int}}
        {"success": bool, "data": {"libraries": [str, ...], "count": int}}

        ## Examples
        await lib_list_symbols(library="Device")
        await lib_list_symbols(search="STM32", limit=30)
        """
        return await _list("symbol", library, search, limit)

    # ── lib_find_footprint ──────────────────────────────────────────────

    @mcp.tool(annotations=_READ_ONLY, version="0.2.0")
    async def lib_find_footprint(
        query: Annotated[str, Field(description="Footprint search query (e.g. 'SOIC-8', '0805', 'USB_C').")],
        limit: Annotated[int, Field(description="Max results.", ge=1, le=100)] = 20,
    ) -> dict:
        """Search the names of all installed footprints. Every word of the query must match.

        ## Return Format
        {"success": bool, "data": {"results": [{"name": str, "library": str}, ...], "count": int, "total": int}}

        ## Examples
        await lib_find_footprint(query="SOIC-8")
        await lib_find_footprint(query="USB_C receptacle")
        """
        return await _find("footprint", query, limit)

    # ── lib_find_symbol ─────────────────────────────────────────────────

    @mcp.tool(annotations=_READ_ONLY, version="0.2.0")
    async def lib_find_symbol(
        query: Annotated[str, Field(description="Symbol search query (e.g. 'STM32F103', 'LM358', 'NE555').")],
        limit: Annotated[int, Field(description="Max results.", ge=1, le=100)] = 20,
    ) -> dict:
        """Search the names of all installed schematic symbols. Every word of the query must match.

        ## Return Format
        {"success": bool, "data": {"results": [{"name": str, "library": str}, ...], "count": int, "total": int}}

        ## Examples
        await lib_find_symbol(query="STM32F103C8")
        """
        return await _find("symbol", query, limit)

    # ── fp_export_svg ───────────────────────────────────────────────────

    @mcp.tool(annotations=_MUTATING, version="0.2.0")
    async def fp_export_svg(
        footprint: Annotated[
            str, Field(description="Footprint name (e.g. 'R_0603_1608Metric'). Use library:name or just name.")
        ],
        library: Annotated[
            str, Field(description="Library nickname (e.g. 'Resistor_SMD'). Optional if the name is unique.")
        ] = "",
        output_name: Annotated[str, Field(description="Output SVG filename.")] = "footprint.svg",
    ) -> dict:
        """Export a footprint as SVG.

        ## Return Format
        {"success": bool, "output": str, "data": {"path": str, "size_kb": float, "units": int}}

        ## Examples
        await fp_export_svg(footprint="R_0603_1608Metric", library="Resistor_SMD")
        """
        return await _export_svg("footprint", footprint, library, output_name)

    # ── sym_export_svg ──────────────────────────────────────────────────

    @mcp.tool(annotations=_MUTATING, version="0.2.0")
    async def sym_export_svg(
        symbol: Annotated[str, Field(description="Symbol name (e.g. 'LM358'). Use library:name or just name.")],
        library: Annotated[
            str, Field(description="Library nickname (e.g. 'Device'). Optional if the name is unique.")
        ] = "",
        output_name: Annotated[str, Field(description="Output SVG filename.")] = "symbol.svg",
    ) -> dict:
        """Export a schematic symbol as SVG (the first unit, if it has several).

        ## Return Format
        {"success": bool, "output": str, "data": {"path": str, "size_kb": float, "units": int}}

        ## Examples
        await sym_export_svg(symbol="LM358", library="Amplifier_Operational")
        """
        return await _export_svg("symbol", symbol, library, output_name)

    return {
        "lib_list_footprints": lib_list_footprints,
        "lib_list_symbols": lib_list_symbols,
        "lib_find_footprint": lib_find_footprint,
        "lib_find_symbol": lib_find_symbol,
        "fp_export_svg": fp_export_svg,
        "sym_export_svg": sym_export_svg,
    }
