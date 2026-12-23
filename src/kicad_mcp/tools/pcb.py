"""
PCB (Printed Circuit Board) MCP tools for KiCad pcbnew.

Provides board loading, inspection, component/net/track listing,
DRC checking, and manufacturing export (STEP, Gerber).

Registered via register_pcb_tools(mcp, **deps) - called from server.py.
"""

import asyncio
import json
import logging
import os
from typing import Annotated, Any

from pydantic import Field

from kicad_mcp import kicad_files
from kicad_mcp.tools._annotations import MUTATING as _MUTATING
from kicad_mcp.tools._annotations import READ_ONLY as _READ_ONLY

logger = logging.getLogger("kicad-mcp.pcb")

# What "common" means in the layer arguments; kicad-cli wants an explicit list.
_COMMON_LAYERS = "F.Cu,B.Cu,F.SilkS,B.SilkS,Edge.Cuts"


def register_pcb_tools(
    mcp,
    state: dict,
    bridge_send,
    crud_send,
    run_kicad_cli,
    work_dir: str,
    output_dir: str,
    upload_dir: str,
):
    """Register all PCB MCP tools on the FastMCP instance."""

    def _has_crud() -> bool:
        return state.get("crud_backend") in {"ipc", "tcp"}

    async def _from_file(file_name: str, reader, *args) -> tuple[Any, dict | None]:
        """Run a kicad_files reader on a board. Returns (result, None) or (None, error response)."""
        name = file_name or state.get("pcb_loaded") or ""
        if not name:
            return None, {"success": False, "message": "No board loaded", "data": None}
        path = os.path.join(upload_dir, name) if not os.path.isabs(name) else name
        if not os.path.isfile(path):
            return None, {"success": False, "message": f"File not found: {name}", "data": None}
        try:
            return await asyncio.to_thread(reader, path, *args), None
        except (ValueError, IndexError, UnicodeDecodeError) as e:
            return None, {"success": False, "message": f"Could not read {name}: {e}", "data": None}

    async def _layer_args(path: str, layers: str) -> list[str]:
        """--layers for a single-file plot. KiCad 10 requires both flags."""
        if not layers or layers == "common":
            layers = _COMMON_LAYERS
        elif layers == "all":
            layers = ",".join(await asyncio.to_thread(kicad_files.board_layers, path))
        return ["--mode-single", "--layers", layers]

    # ── pcb_load ────────────────────────────────────────────────────────

    @mcp.tool(annotations=_READ_ONLY, version="0.1.0")
    async def pcb_load(
        file_name: Annotated[
            str, Field(description="KiCad PCB filename in the uploads directory (e.g. 'my_board.kicad_pcb').")
        ],
    ) -> dict:
        """Load a .kicad_pcb file for inspection and manipulation.

        ## Return Format
        {"success": bool, "message": str, "data": {"path": str, "loaded": bool}}

        ## Examples
        await pcb_load(file_name="esp32_board.kicad_pcb")
        """
        path = os.path.join(upload_dir, file_name)
        if not os.path.isfile(path):
            return {"success": False, "message": f"File not found: {file_name}", "data": None}

        if _has_crud():
            resp = await crud_send("pcb_load", {"path": path})
            if resp.get("success"):
                state["pcb_loaded"] = path
                return {"success": True, "message": f"Loaded {file_name}", "data": resp.get("data")}
            if not resp.get("fallback"):
                return {"success": False, "message": resp.get("error", "pcb_load failed"), "data": None}

        state["pcb_loaded"] = path
        return {
            "success": True,
            "message": f"Loaded {file_name} (bridge unavailable; kicad-cli mode)",
            "data": {"path": path},
        }

    # ── pcb_info ────────────────────────────────────────────────────────

    @mcp.tool(annotations=_READ_ONLY, version="0.1.0")
    async def pcb_info(
        file_name: Annotated[str, Field(description="KiCad PCB filename (uses last loaded if empty).")] = "",
    ) -> dict:
        """Get comprehensive board metadata: layers, dimensions, component/net/track counts.

        ## Return Format
        {"success": bool, "data": {"layer_count": int, "component_count": int, "net_count": int, ...}}

        ## Examples
        await pcb_info(file_name="esp32_board.kicad_pcb")
        await pcb_info()  # uses last loaded board
        """
        if not file_name:
            file_name = state.get("pcb_loaded", "")
            if not file_name:
                return {"success": False, "message": "No board loaded", "data": None}

        if _has_crud():
            resp = await crud_send("pcb_info", {})
            if resp.get("success"):
                return resp

        data, error = await _from_file(file_name, kicad_files.board_info)
        return error or {"success": True, "data": data}

    # ── pcb_list_components ─────────────────────────────────────────────

    @mcp.tool(annotations=_READ_ONLY, version="0.1.0")
    async def pcb_list_components(
        file_name: Annotated[str, Field(description="KiCad PCB filename (uses last loaded if empty).")] = "",
    ) -> dict:
        """List all components with reference, value, footprint, layer, and position.

        ## Return Format
        {"success": bool, "data": {"components": [{"reference": str, "value": str, ...}], "count": int}}

        ## Examples
        await pcb_list_components()
        """
        if _has_crud():
            resp = await crud_send("pcb_list_components", {})
            if resp.get("success"):
                return resp

        if not file_name:
            file_name = state.get("pcb_loaded", "")
        if not file_name:
            return {"success": False, "message": "No board loaded", "data": None}

        data, error = await _from_file(file_name, kicad_files.board_components)
        return error or {"success": True, "data": {"components": data, "count": len(data)}}

    # ── pcb_list_nets ─────────────────────────────────────────────────

    @mcp.tool(annotations=_READ_ONLY, version="0.1.0")
    async def pcb_list_nets(
        file_name: Annotated[str, Field(description="KiCad PCB filename (uses last loaded if empty).")] = "",
    ) -> dict:
        """List all nets with pad connections.

        ## Return Format
        {"success": bool, "data": {"nets": [{"name": str, "code": int, "pad_count": int, "pads": [...]}], "count": int}}

        ## Examples
        await pcb_list_nets()
        """
        if _has_crud():
            resp = await crud_send("pcb_list_nets", {})
            if resp.get("success"):
                return resp
        data, error = await _from_file(file_name, kicad_files.board_nets)
        return error or {"success": True, "data": {"nets": data, "count": len(data)}}

    # ── pcb_list_tracks ───────────────────────────────────────────────

    @mcp.tool(annotations=_READ_ONLY, version="0.1.0")
    async def pcb_list_tracks(
        file_name: Annotated[str, Field(description="KiCad PCB filename (uses last loaded if empty).")] = "",
    ) -> dict:
        """List all tracks and vias with layer, width, and coordinates.

        ## Return Format
        {"success": bool, "data": {"tracks": [...], "count": int}}

        ## Examples
        await pcb_list_tracks()
        """
        if _has_crud():
            resp = await crud_send("pcb_list_tracks", {})
            if resp.get("success"):
                return resp
        data, error = await _from_file(file_name, kicad_files.board_tracks)
        return error or {"success": True, "data": {"tracks": data, "count": len(data)}}

    # ── pcb_get_component ─────────────────────────────────────────────

    @mcp.tool(annotations=_READ_ONLY, version="0.1.0")
    async def pcb_get_component(
        reference: Annotated[str, Field(description="Component reference designator (e.g. 'R1', 'U3').")],
        file_name: Annotated[str, Field(description="KiCad PCB filename (uses last loaded if empty).")] = "",
    ) -> dict:
        """Get detailed info for a single component including pad positions and nets.

        ## Return Format
        {"success": bool, "data": {"reference": str, "value": str, "pads": [...], ...}}

        ## Examples
        await pcb_get_component(reference="U1")
        """
        if _has_crud():
            resp = await crud_send("pcb_get_component", {"reference": reference})
            if resp.get("success"):
                return resp
        data, error = await _from_file(file_name, kicad_files.board_component, reference)
        if error:
            return error
        if data is None:
            return {"success": False, "message": f"No component {reference} on the board", "data": None}
        return {"success": True, "data": data}

    # ── pcb_drc ────────────────────────────────────────────────────────

    @mcp.tool(annotations=_READ_ONLY, version="0.1.0")
    async def pcb_drc(
        file_name: Annotated[str, Field(description="KiCad PCB filename.")],
        severity: Annotated[str, Field(description="Minimum severity to report: error, warning, or all.")] = "warning",
    ) -> dict:
        """Run Design Rule Check and return violations.

        ## Return Format
        {"success": bool, "data": {"violations": [...], "count": int}}

        ## Examples
        await pcb_drc(file_name="my_board.kicad_pcb")
        await pcb_drc(file_name="my_board.kicad_pcb", severity="error")
        """
        path = os.path.join(upload_dir, file_name) if not os.path.isabs(file_name) else file_name

        if _has_crud():
            resp = await crud_send("pcb_drc", {})
            if resp.get("success"):
                return resp
            if not resp.get("fallback"):
                return resp

        # kicad-cli fallback. Real flags are --severity-error/--severity-warning/
        # --severity-all (not a single --severity VALUE), and --format json is
        # required or kicad-cli writes a human-readable text report instead --
        # confirmed against the installed kicad-cli's own --help and a real run,
        # since the previous invocation has always failed with
        # "Unknown argument: --severity" on this CLI version.
        severity_flags = {
            "error": ["--severity-error"],
            "warning": ["--severity-error", "--severity-warning"],
            "all": ["--severity-all"],
        }.get(severity, ["--severity-error", "--severity-warning"])
        result = await run_kicad_cli(
            [
                "pcb",
                "drc",
                path,
                *severity_flags,
                "--format",
                "json",
                "--output",
                os.path.join(output_dir, "drc_report.json"),
            ]
        )
        if result["success"]:
            drc_path = os.path.join(output_dir, "drc_report.json")
            if os.path.isfile(drc_path):
                with open(drc_path) as f:
                    drc_data = json.load(f)
                violations = drc_data.get("violations", [])
                return {"success": True, "data": {"violations": violations, "count": len(violations)}}
            return {"success": True, "data": {"raw": result["stdout"]}}
        return {"success": False, "message": result.get("stderr", "DRC failed"), "data": None}

    # ── pcb_export_step ─────────────────────────────────────────────────

    @mcp.tool(annotations=_MUTATING, version="0.1.0")
    async def pcb_export_step(
        file_name: Annotated[str, Field(description="KiCad PCB filename.")],
        output_name: Annotated[str, Field(description="Output STEP filename (e.g. 'board.step').")] = "board.step",
    ) -> dict:
        """Export the PCB as a STEP 3D model for enclosure design in freecad-mcp.

        ## Return Format
        {"success": bool, "output": str, "data": {"path": str, "size_kb": float}}

        ## Examples
        await pcb_export_step(file_name="esp32.kicad_pcb", output_name="esp32_3d.step")
        """
        path = os.path.join(upload_dir, file_name) if not os.path.isabs(file_name) else file_name
        output_path = os.path.join(output_dir, output_name)

        if _has_crud():
            resp = await crud_send("pcb_export_step", {"path": output_path})
            if resp.get("success"):
                size_kb = os.path.getsize(output_path) / 1024 if os.path.isfile(output_path) else 0
                return {"success": True, "output": output_name, "data": {"path": output_path, "size_kb": size_kb}}
            if not resp.get("fallback"):
                return resp

        # kicad-cli fallback
        result = await run_kicad_cli(["pcb", "export", "step", path, "--output", output_path, "--subst-models"])
        if result["success"] and os.path.isfile(output_path):
            size_kb = os.path.getsize(output_path) / 1024
            return {"success": True, "output": output_name, "data": {"path": output_path, "size_kb": size_kb}}
        return {
            "success": False,
            "message": result.get("stderr", "STEP export failed"),
            "output": output_name,
            "data": None,
        }

    # ── pcb_export_gerber ──────────────────────────────────────────────

    @mcp.tool(annotations=_MUTATING, version="0.1.0")
    async def pcb_export_gerber(
        file_name: Annotated[str, Field(description="KiCad PCB filename.")],
        output_dir_name: Annotated[str, Field(description="Subdirectory name in outputs for Gerber files.")] = "gerber",
    ) -> dict:
        """Export Gerber manufacturing files (layers, drill, BOM, POS).

        ## Return Format
        {"success": bool, "output": str, "data": {"dir": str, "files": [str, ...]}}

        ## Examples
        await pcb_export_gerber(file_name="esp32.kicad_pcb")
        """
        path = os.path.join(upload_dir, file_name) if not os.path.isabs(file_name) else file_name
        gerber_dir = os.path.join(output_dir, output_dir_name)
        os.makedirs(gerber_dir, exist_ok=True)

        result = await run_kicad_cli(["pcb", "export", "gerbers", path, "--output", gerber_dir])
        if not result["success"]:
            return {
                "success": False,
                "message": result.get("stderr", "Gerber export failed"),
                "output": output_dir_name,
                "data": None,
            }

        # Also export drill files
        await run_kicad_cli(["pcb", "export", "drill", path, "--output", gerber_dir])

        files = sorted(os.listdir(gerber_dir)) if os.path.isdir(gerber_dir) else []
        return {"success": True, "output": output_dir_name, "data": {"dir": gerber_dir, "files": files}}

    # ── pcb_export_pos ─────────────────────────────────────────────────

    @mcp.tool(annotations=_MUTATING, version="0.1.0")
    async def pcb_export_pos(
        file_name: Annotated[str, Field(description="KiCad PCB filename.")],
        side: Annotated[str, Field(description="Component side: top, bottom, or both.")] = "both",
        output_format: Annotated[str, Field(description="Output format: csv, ascii, or gerber.")] = "csv",
        output_name: Annotated[str, Field(description="Output filename.")] = "positions.csv",
    ) -> dict:
        """Export pick-and-place (component position) file for assembly.

        ## Return Format
        {"success": bool, "output": str, "data": {"path": str, "size_kb": float}}

        ## Examples
        await pcb_export_pos(file_name="esp32.kicad_pcb", side="top", output_format="csv")
        """
        path = os.path.join(upload_dir, file_name) if not os.path.isabs(file_name) else file_name
        output_path = os.path.join(output_dir, output_name)
        result = await run_kicad_cli(
            ["pcb", "export", "pos", path, "--side", side, "--format", output_format, "--output", output_path]
        )
        if result["success"] and os.path.isfile(output_path):
            return {
                "success": True,
                "output": output_name,
                "data": {"path": output_path, "size_kb": os.path.getsize(output_path) / 1024},
            }
        return {
            "success": False,
            "message": result.get("stderr", "POS export failed"),
            "output": output_name,
            "data": None,
        }

    # ── pcb_export_dxf ────────────────────────────────────────────────

    @mcp.tool(annotations=_MUTATING, version="0.1.0")
    async def pcb_export_dxf(
        file_name: Annotated[str, Field(description="KiCad PCB filename.")],
        output_name: Annotated[str, Field(description="Output DXF filename.")] = "board.dxf",
        layers: Annotated[
            str,
            Field(
                description="Comma-separated layer list. Use 'all' for all layers, 'common' for Copper/Edge.Cuts/Silkscreen."
            ),
        ] = "common",
    ) -> dict:
        """Export the PCB as DXF for mechanical CAD import.

        ## Return Format
        {"success": bool, "output": str, "data": {"path": str, "size_kb": float}}

        ## Examples
        await pcb_export_dxf(file_name="esp32.kicad_pcb")
        await pcb_export_dxf(file_name="esp32.kicad_pcb", layers="F.Cu,B.Cu,Edge.Cuts")
        """
        path = os.path.join(upload_dir, file_name) if not os.path.isabs(file_name) else file_name
        output_path = os.path.join(output_dir, output_name)
        args = ["pcb", "export", "dxf", path, "--output", output_path]
        args.extend([*await _layer_args(path, layers), "--output-units", "mm"])
        result = await run_kicad_cli(args)
        if result["success"] and os.path.isfile(output_path):
            return {
                "success": True,
                "output": output_name,
                "data": {"path": output_path, "size_kb": os.path.getsize(output_path) / 1024},
            }
        return {
            "success": False,
            "message": result.get("stderr", "DXF export failed"),
            "output": output_name,
            "data": None,
        }

    # ── pcb_export_svg ────────────────────────────────────────────────

    @mcp.tool(annotations=_MUTATING, version="0.1.0")
    async def pcb_export_svg(
        file_name: Annotated[str, Field(description="KiCad PCB filename.")],
        output_name: Annotated[str, Field(description="Output SVG filename.")] = "board.svg",
        layers: Annotated[
            str,
            Field(description="Comma-separated layers, 'common' (copper, silkscreen, outline) or 'all'."),
        ] = "common",
    ) -> dict:
        """Export PCB layers as SVG for documentation.

        ## Return Format
        {"success": bool, "output": str, "data": {"path": str, "size_kb": float}}

        ## Examples
        await pcb_export_svg(file_name="esp32.kicad_pcb", layers="F.Cu,F.Silkscreen")
        """
        path = os.path.join(upload_dir, file_name) if not os.path.isabs(file_name) else file_name
        output_path = os.path.join(output_dir, output_name)
        args = ["pcb", "export", "svg", path, "--output", output_path]
        # Only the board area, without the drawing sheet.
        args.extend([*await _layer_args(path, layers), "--page-size-mode", "2", "--exclude-drawing-sheet"])
        result = await run_kicad_cli(args)
        if result["success"] and os.path.isfile(output_path):
            return {
                "success": True,
                "output": output_name,
                "data": {"path": output_path, "size_kb": os.path.getsize(output_path) / 1024},
            }
        return {
            "success": False,
            "message": result.get("stderr", "SVG export failed"),
            "output": output_name,
            "data": None,
        }

    # ── pcb_export_pdf ────────────────────────────────────────────────

    @mcp.tool(annotations=_MUTATING, version="0.1.0")
    async def pcb_export_pdf(
        file_name: Annotated[str, Field(description="KiCad PCB filename.")],
        output_name: Annotated[str, Field(description="Output PDF filename.")] = "board.pdf",
        layers: Annotated[
            str,
            Field(description="Comma-separated layers, 'common' (copper, silkscreen, outline) or 'all'."),
        ] = "common",
    ) -> dict:
        """Export the PCB as a PDF document.

        ## Return Format
        {"success": bool, "output": str, "data": {"path": str, "size_kb": float}}

        ## Examples
        await pcb_export_pdf(file_name="esp32.kicad_pcb")
        """
        path = os.path.join(upload_dir, file_name) if not os.path.isabs(file_name) else file_name
        output_path = os.path.join(output_dir, output_name)
        result = await run_kicad_cli(
            ["pcb", "export", "pdf", path, "--output", output_path, *await _layer_args(path, layers)]
        )
        if result["success"] and os.path.isfile(output_path):
            return {
                "success": True,
                "output": output_name,
                "data": {"path": output_path, "size_kb": os.path.getsize(output_path) / 1024},
            }
        return {
            "success": False,
            "message": result.get("stderr", "PDF export failed"),
            "output": output_name,
            "data": None,
        }

    # ── pcb_export_vrml ───────────────────────────────────────────────

    @mcp.tool(annotations=_MUTATING, version="0.1.0")
    async def pcb_export_vrml(
        file_name: Annotated[str, Field(description="KiCad PCB filename.")],
        output_name: Annotated[str, Field(description="Output VRML filename.")] = "board.wrl",
    ) -> dict:
        """Export the PCB as VRML 3D model.

        ## Return Format
        {"success": bool, "output": str, "data": {"path": str, "size_kb": float}}

        ## Examples
        await pcb_export_vrml(file_name="esp32.kicad_pcb")
        """
        path = os.path.join(upload_dir, file_name) if not os.path.isabs(file_name) else file_name
        output_path = os.path.join(output_dir, output_name)
        result = await run_kicad_cli(["pcb", "export", "vrml", path, "--output", output_path])
        if result["success"] and os.path.isfile(output_path):
            return {
                "success": True,
                "output": output_name,
                "data": {"path": output_path, "size_kb": os.path.getsize(output_path) / 1024},
            }
        return {
            "success": False,
            "message": result.get("stderr", "VRML export failed"),
            "output": output_name,
            "data": None,
        }

    # ── pcb_export_glb ────────────────────────────────────────────────

    @mcp.tool(annotations=_MUTATING, version="0.1.0")
    async def pcb_export_glb(
        file_name: Annotated[str, Field(description="KiCad PCB filename.")],
        output_name: Annotated[str, Field(description="Output GLB filename.")] = "board.glb",
    ) -> dict:
        """Export the PCB as GLB (binary glTF) 3D model for web visualization.

        ## Return Format
        {"success": bool, "output": str, "data": {"path": str, "size_kb": float}}

        ## Examples
        await pcb_export_glb(file_name="esp32.kicad_pcb")
        """
        path = os.path.join(upload_dir, file_name) if not os.path.isabs(file_name) else file_name
        output_path = os.path.join(output_dir, output_name)
        result = await run_kicad_cli(["pcb", "export", "glb", path, "--output", output_path])
        if result["success"] and os.path.isfile(output_path):
            return {
                "success": True,
                "output": output_name,
                "data": {"path": output_path, "size_kb": os.path.getsize(output_path) / 1024},
            }
        return {
            "success": False,
            "message": result.get("stderr", "GLB export failed"),
            "output": output_name,
            "data": None,
        }

    # ── pcb_export_ipc2581 ────────────────────────────────────────────

    @mcp.tool(annotations=_MUTATING, version="0.1.0")
    async def pcb_export_ipc2581(
        file_name: Annotated[str, Field(description="KiCad PCB filename.")],
        output_name: Annotated[str, Field(description="Output IPC-2581 XML filename.")] = "board.ipc2581",
        version: Annotated[str, Field(description="IPC-2581 revision: b or c.")] = "c",
    ) -> dict:
        """Export the PCB in IPC-2581 format for fabrication.

        ## Return Format
        {"success": bool, "output": str, "data": {"path": str, "size_kb": float}}

        ## Examples
        await pcb_export_ipc2581(file_name="esp32.kicad_pcb")
        """
        path = os.path.join(upload_dir, file_name) if not os.path.isabs(file_name) else file_name
        output_path = os.path.join(output_dir, output_name)
        result = await run_kicad_cli(
            ["pcb", "export", "ipc2581", path, "--output", output_path, "--version", version.upper()]
        )
        if result["success"] and os.path.isfile(output_path):
            return {
                "success": True,
                "output": output_name,
                "data": {"path": output_path, "size_kb": os.path.getsize(output_path) / 1024},
            }
        return {
            "success": False,
            "message": result.get("stderr", "IPC-2581 export failed"),
            "output": output_name,
            "data": None,
        }

    # ── pcb_export_odbpp ──────────────────────────────────────────────

    @mcp.tool(annotations=_MUTATING, version="0.1.0")
    async def pcb_export_odbpp(
        file_name: Annotated[str, Field(description="KiCad PCB filename.")],
        output_name: Annotated[str, Field(description="Output ODB++ directory or zip name.")] = "board_odb",
        compress: Annotated[str, Field(description="Compression: none, zip, or tgz.")] = "none",
    ) -> dict:
        """Export the PCB in ODB++ fabrication format (KiCad 9.0+).

        ## Return Format
        {"success": bool, "output": str, "data": {"path": str, "size_kb": float}}

        ## Examples
        await pcb_export_odbpp(file_name="esp32.kicad_pcb")
        await pcb_export_odbpp(file_name="esp32.kicad_pcb", compress="zip")
        """
        path = os.path.join(upload_dir, file_name) if not os.path.isabs(file_name) else file_name
        output_path = os.path.join(output_dir, output_name)
        args = ["pcb", "export", "odb", path, "--output", output_path]
        if compress != "none":
            args.extend(["--compress", compress])
        result = await run_kicad_cli(args)
        if result["success"]:
            if os.path.isfile(output_path):
                return {
                    "success": True,
                    "output": output_name,
                    "data": {"path": output_path, "size_kb": os.path.getsize(output_path) / 1024},
                }
            if os.path.isdir(output_path):
                files = sorted(os.listdir(output_path))
                return {
                    "success": True,
                    "output": output_name,
                    "data": {"dir": output_path, "files": files, "count": len(files)},
                }
            return {"success": True, "data": {"raw": result.get("stdout", "")}}
        return {
            "success": False,
            "message": result.get("stderr", "ODB++ export failed"),
            "output": output_name,
            "data": None,
        }

    # ── pcb_place_component ─────────────────────────────────────────────

    @mcp.tool(annotations=_MUTATING, version="0.1.0")
    async def pcb_place_component(
        library: Annotated[
            str, Field(description="Footprint library nickname (e.g. 'Resistor_SMD', 'Capacitor_SMD').")
        ],
        footprint: Annotated[str, Field(description="Footprint name (e.g. 'R_US_0603', 'C_0805').")],
        reference: Annotated[str, Field(description="Reference designator (e.g. 'R1', 'U2').")],
        value: Annotated[str, Field(description="Component value (e.g. '10k', '100nF').")] = "?",
        x_mm: Annotated[float, Field(description="X position in mm.", ge=-10000, le=10000)] = 0,
        y_mm: Annotated[float, Field(description="Y position in mm.", ge=-10000, le=10000)] = 0,
        rotation_deg: Annotated[float, Field(description="Rotation in degrees.", ge=0, le=360)] = 0,
        layer: Annotated[str, Field(description="Layer: F.Cu or B.Cu.")] = "F.Cu",
    ) -> dict:
        """Place a component footprint on the PCB.

        Loads a footprint from a KiCad library and places it at the given position.
        Requires IPC headless or TCP bridge (KiCad GUI with kc_bridge.py).

        ## Return Format
        {"success": bool, "data": {"reference": str, "footprint": str}}

        ## Examples
        await pcb_place_component(library="Resistor_SMD", footprint="R_US_0603", reference="R1", value="10k", x_mm=50, y_mm=30)
        """
        resp = await crud_send(
            "pcb_place_component",
            {
                "library": library,
                "footprint": footprint,
                "reference": reference,
                "value": value,
                "position_mm": {"x": x_mm, "y": y_mm},
                "rotation_deg": rotation_deg,
                "layer": layer,
            },
        )
        return resp

    # ── pcb_add_track ──────────────────────────────────────────────────

    @mcp.tool(annotations=_MUTATING, version="0.1.0")
    async def pcb_add_track(
        start_x_mm: Annotated[float, Field(description="Track start X in mm.")] = 0,
        start_y_mm: Annotated[float, Field(description="Track start Y in mm.")] = 0,
        end_x_mm: Annotated[float, Field(description="Track end X in mm.")] = 10,
        end_y_mm: Annotated[float, Field(description="Track end Y in mm.")] = 10,
        layer: Annotated[str, Field(description="Layer name: F.Cu, B.Cu, etc.")] = "F.Cu",
        width_mm: Annotated[float, Field(description="Track width in mm.", gt=0)] = 0.25,
        net_name: Annotated[str, Field(description="Net name to assign (optional).")] = "",
    ) -> dict:
        """Add a track segment to the PCB.

        Creates a copper track between two points on the specified layer.
        Requires IPC headless or TCP bridge.

        ## Return Format
        {"success": bool, "data": {"type": str, "length_mm": float}}

        ## Examples
        await pcb_add_track(start_x_mm=50, start_y_mm=30, end_x_mm=60, end_y_mm=30, width_mm=0.25)
        """
        resp = await crud_send(
            "pcb_add_track",
            {
                "start_mm": {"x": start_x_mm, "y": start_y_mm},
                "end_mm": {"x": end_x_mm, "y": end_y_mm},
                "layer": layer,
                "width_mm": width_mm,
                "net_name": net_name,
            },
        )
        return resp

    # ── pcb_add_via ────────────────────────────────────────────────────

    @mcp.tool(annotations=_MUTATING, version="0.1.0")
    async def pcb_add_via(
        x_mm: Annotated[float, Field(description="Via X position in mm.")] = 0,
        y_mm: Annotated[float, Field(description="Via Y position in mm.")] = 0,
        diameter_mm: Annotated[float, Field(description="Via pad diameter in mm.", gt=0)] = 0.6,
        drill_mm: Annotated[float, Field(description="Via drill hole diameter in mm.", gt=0)] = 0.3,
        net_name: Annotated[str, Field(description="Net name to assign (optional).")] = "",
    ) -> dict:
        """Add a through via to the PCB.

        Creates a plated through-hole via at the given position.
        Requires IPC headless or TCP bridge.

        ## Return Format
        {"success": bool, "data": {"x_mm": float, "y_mm": float, "diameter_mm": float}}

        ## Examples
        await pcb_add_via(x_mm=55, y_mm=30, diameter_mm=0.6, drill_mm=0.3)
        """
        resp = await crud_send(
            "pcb_add_via",
            {
                "position_mm": {"x": x_mm, "y": y_mm},
                "diameter_mm": diameter_mm,
                "drill_mm": drill_mm,
                "net_name": net_name,
            },
        )
        return resp

    # ── pcb_save ───────────────────────────────────────────────────────

    @mcp.tool(annotations=_MUTATING, version="0.1.0")
    async def pcb_save(
        file_name: Annotated[
            str, Field(description="Output .kicad_pcb filename. Defaults to overwriting the loaded file.")
        ] = "",
    ) -> dict:
        """Save the current board to a .kicad_pcb file.

        Persists all in-memory changes (placed components, tracks, vias, board outline).
        Requires IPC headless or TCP bridge.

        ## Return Format
        {"success": bool, "data": {"path": str, "saved": bool}}

        ## Examples
        await pcb_save()
        await pcb_save(file_name="my_board_v2.kicad_pcb")
        """
        path = os.path.join(upload_dir, file_name) if file_name else ""
        resp = await crud_send("pcb_save", {"path": path})
        return resp

    # ── pcb_set_board_outline ─────────────────────────────────────────

    @mcp.tool(annotations=_MUTATING, version="0.1.0")
    async def pcb_set_board_outline(
        points: Annotated[
            list, Field(description="List of {x, y} dicts defining the board edge polygon (min 3 points, in mm).")
        ],
    ) -> dict:
        """Set the PCB board outline (Edge.Cuts) from a list of points.

        Creates a closed polygon on the Edge.Cuts layer defining the board shape.
        Requires IPC headless or TCP bridge.

        ## Return Format
        {"success": bool, "data": {"vertices": int}}

        ## Examples
        await pcb_set_board_outline(points=[{"x": 0, "y": 0}, {"x": 100, "y": 0}, {"x": 100, "y": 80}, {"x": 0, "y": 80}])
        """
        resp = await crud_send("pcb_set_board_outline", {"points": points})
        return resp

    # ── Return tool dict ───────────────────────────────────────────────

    return {
        "pcb_load": pcb_load,
        "pcb_info": pcb_info,
        "pcb_list_components": pcb_list_components,
        "pcb_list_nets": pcb_list_nets,
        "pcb_list_tracks": pcb_list_tracks,
        "pcb_get_component": pcb_get_component,
        "pcb_drc": pcb_drc,
        "pcb_export_step": pcb_export_step,
        "pcb_export_gerber": pcb_export_gerber,
        "pcb_export_pos": pcb_export_pos,
        "pcb_export_dxf": pcb_export_dxf,
        "pcb_export_svg": pcb_export_svg,
        "pcb_export_pdf": pcb_export_pdf,
        "pcb_export_vrml": pcb_export_vrml,
        "pcb_export_glb": pcb_export_glb,
        "pcb_export_ipc2581": pcb_export_ipc2581,
        "pcb_export_odbpp": pcb_export_odbpp,
        "pcb_place_component": pcb_place_component,
        "pcb_add_track": pcb_add_track,
        "pcb_add_via": pcb_add_via,
        "pcb_save": pcb_save,
        "pcb_set_board_outline": pcb_set_board_outline,
    }
