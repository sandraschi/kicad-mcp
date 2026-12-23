"""
BOM (Bill of Materials) MCP tools for KiCad.

Generates structured BOMs in CSV and JSON formats from KiCad PCB/schematic files.
Supports grouping, sorting, and supplier field extraction.

Registered via register_bom_tools(mcp, **deps) - called from server.py.
"""

import asyncio
import csv
import json
import logging
import os
from collections import defaultdict
from typing import Annotated

from pydantic import Field

from kicad_mcp import kicad_files
from kicad_mcp.tools._annotations import MUTATING as _MUTATING

logger = logging.getLogger("kicad-mcp.bom")


def register_bom_tools(
    mcp,
    state: dict,
    run_kicad_cli,
    upload_dir: str,
    output_dir: str,
):
    """Register all BOM MCP tools on the FastMCP instance."""

    # ── bom_generate ────────────────────────────────────────────────────

    @mcp.tool(annotations=_MUTATING, version="0.1.0")
    async def bom_generate(
        file_name: Annotated[str, Field(description="KiCad PCB or schematic filename.")],
        output_format: Annotated[str, Field(description="Output format: csv, json, or grouped_json.")] = "csv",
        group_by: Annotated[str, Field(description="Grouping field: value, footprint, or none.")] = "value",
    ) -> dict:
        """Generate a Bill of Materials from a KiCad project file.

        Uses kicad-cli to export the BOM, then restructures it by the
        requested grouping. Returns component count, unique values,
        and the structured BOM data.

        ## Return Format
        {"success": bool, "data": {"total_components": int, "unique_values": int, ...}}

        ## Examples
        await bom_generate(file_name="esp32_board.kicad_pcb", output_format="grouped_json")
        await bom_generate(file_name="amplifier.kicad_sch", output_format="csv")
        """
        path = os.path.join(upload_dir, file_name) if not os.path.isabs(file_name) else file_name
        if not os.path.isfile(path):
            return {"success": False, "message": f"File not found: {file_name}", "data": None}

        # One row per component: reference, value, footprint.
        if file_name.endswith(".kicad_pcb"):
            try:
                parts = await asyncio.to_thread(kicad_files.board_components, path)
            except (ValueError, IndexError, UnicodeDecodeError) as e:
                return {"success": False, "message": f"Could not read {file_name}: {e}", "data": None}
            rows = [
                {
                    "reference": p["reference"],
                    "value": p["value"],
                    "footprint": f"{p['library']}:{p['footprint']}" if p["library"] else p["footprint"],
                }
                for p in parts
            ]
        else:
            bom_csv = os.path.join(output_dir, "bom_temp.csv")
            fields = "Reference,Value,Footprint"
            labels = fields.lower()
            result = await run_kicad_cli(
                ["sch", "export", "bom", path, "--fields", fields, "--labels", labels, "--output", bom_csv]
            )
            if not result["success"] or not os.path.isfile(bom_csv):
                return {"success": False, "message": result.get("stderr") or "BOM export failed", "data": None}
            with open(bom_csv, newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))

        total = len(rows)
        if group_by in ("value", "footprint"):
            grouped = defaultdict(list)
            for row in rows:
                grouped[row[group_by]].append(row["reference"])
            bom = [{group_by: k, "references": v, "quantity": len(v)} for k, v in sorted(grouped.items())]
        else:
            bom = rows
        unique_values = len({row["value"] for row in rows})

        if output_format == "json":
            json_path = os.path.join(output_dir, "bom_output.json")
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(bom, f, indent=2)
            return {
                "success": True,
                "data": {"total_components": total, "unique_values": unique_values, "bom_path": json_path},
            }
        elif output_format == "grouped_json":
            return {"success": True, "data": {"total_components": total, "unique_values": unique_values, "bom": bom}}
        else:
            csv_path = os.path.join(output_dir, "bom_output.csv")
            columns = (
                [group_by, "references", "quantity"]
                if group_by in ("value", "footprint")
                else ["reference", "value", "footprint"]
            )
            with open(csv_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=columns)
                writer.writeheader()
                writer.writerows(
                    {**row, "references": " ".join(row["references"])} if "references" in row else row for row in bom
                )
            return {
                "success": True,
                "data": {"total_components": total, "unique_values": unique_values, "bom_path": csv_path},
            }

    return {"bom_generate": bom_generate}
