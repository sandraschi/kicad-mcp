# kicad-mcp - MCP Server Capabilities

## Server Overview

kicad-mcp inspects KiCad boards and schematics, runs KiCad's design and electrical rule checks, exports manufacturing
files through `kicad-cli`, and searches the footprint and symbol libraries of the installed KiCad.

Files are read from the uploads folder and written to the outputs folder; `kicad_status` returns both paths. Absolute
paths are accepted too. Board editing (`pcb_place_component`, `pcb_add_track`, `pcb_add_via`, `pcb_set_board_outline`)
needs a running editing backend: check `crud_backend` in `kicad_status`. If it is `none`, only reading, checking and
exporting work.

Not implemented: AI board audit, and manufacturer, stock, price or datasheet data for parts. Say so; do not invent them.

## Tools

- **pcb_load**: Load a .kicad_pcb file for inspection and manipulation.
- **pcb_info**: Get comprehensive board metadata: layers, dimensions, component/net/track counts.
- **pcb_list_components**: List all components with reference, value, footprint, layer, and position.
- **pcb_list_nets**: List all nets with pad connections.
- **pcb_list_tracks**: List all tracks and vias with layer, width, and coordinates.
- **pcb_get_component**: Get detailed info for a single component including pad positions and nets.
- **pcb_drc**: Run Design Rule Check and return violations.
- **pcb_export_step**: Export the PCB as a STEP 3D model for enclosure design in freecad-mcp.
- **pcb_export_gerber**: Export Gerber manufacturing files (layers, drill, BOM, POS).
- **pcb_export_pos**: Export pick-and-place (component position) file for assembly.
- **pcb_export_dxf**: Export the PCB as DXF for mechanical CAD import.
- **pcb_export_svg**: Export PCB layers as SVG for documentation.
- **pcb_export_pdf**: Export the PCB as a PDF document.
- **pcb_export_vrml**: Export the PCB as VRML 3D model.
- **pcb_export_glb**: Export the PCB as GLB (binary glTF) 3D model for web visualization.
- **pcb_export_ipc2581**: Export the PCB in IPC-2581 format for fabrication.
- **pcb_export_odbpp**: Export the PCB in ODB++ fabrication format (KiCad 9.0+).
- **pcb_place_component**: Place a component footprint on the PCB.
- **pcb_add_track**: Add a track segment to the PCB.
- **pcb_add_via**: Add a through via to the PCB.
- **pcb_save**: Save the current board to a .kicad_pcb file.
- **pcb_set_board_outline**: Set the PCB board outline (Edge.Cuts) from a list of points.
- **sch_load**: Load a .kicad_sch schematic file.
- **sch_info**: Get schematic metadata: sheets, symbols, wires and labels over the whole hierarchy.
- **sch_erc**: Run Electrical Rules Check and return violations.
- **sch_add_wire**: Add a wire segment to a schematic.
- **sch_add_label**: Add a local, global, or hierarchical label to a schematic.
- **sch_add_component**: Place a symbol instance from KiCad's bundled libraries onto a schematic.
- **sch_annotate**: Assign sequential reference designators to un-annotated symbols (e.g. 'R?' -> 'R7').
- **sch_export_netlist**: Export the schematic netlist for PCB layout or external tools.
- **sch_export_python_bom**: Export BOM from schematic using KiCad's built-in BOM generator.
- **sch_export_pdf**: Export the schematic as a PDF document.
- **sch_export_svg**: Export the schematic as SVG for documentation.
- **sch_export_dxf**: Export the schematic as DXF for mechanical CAD import.
- **bom_generate**: Generate a Bill of Materials from a KiCad project file.
- **lib_list_footprints**: List installed footprints, or the library names if neither library nor search is given.
- **lib_list_symbols**: List installed schematic symbols, or the library names if neither library nor search is given.
- **lib_find_footprint**: Search the names of all installed footprints. Every word of the query must match.
- **lib_find_symbol**: Search the names of all installed schematic symbols. Every word of the query must match.
- **fp_export_svg**: Export a footprint as SVG.
- **sym_export_svg**: Export a schematic symbol as SVG (the first unit, if it has several).
- **marketplace_search**: Search for KiCad PCB/schematic projects and reference designs across sources.
- **marketplace_categories**: List available categories/topics for browsing a marketplace source.
- **marketplace_download**: Download a KiCad project or component from a marketplace source.
- **parts_search**: Search for component parts across SnapEDA, KiCad's built-in libraries, and online repos.
- **parts_missing**: Check a PCB for components that lack footprints, symbols, or 3D models.
- **boards_search**: Search GitHub for simple KiCad board projects (breakouts, hats, shields,
- **boards_download**: Download KiCad project files from a GitHub repo into the uploads directory.
- **kicad_status**: Check KiCad availability, version, and bridge status.
- **kicad_supported_commands**: List kicad-cli supported subcommands and their descriptions.
- **fab_export_api_v1_fab_export_post**: Zip the Gerbers of a board. Export them first: pcb_export_gerber with output_dir_name="<board>_gerber"
- **fab_order_api_v1_fab_order_post**: Save an order record on this PC. Nothing is sent to the manufacturer.
- **fab_list_orders_api_v1_fab_orders_get**: List fabrication order history.
- **fab_get_order_api_v1_fab_orders**: Fab Get Order
- **review_create_api_v1_review_create_post**: Review Create
- **review_list_api_v1_review_list_get**: Review List
- **review_get_api_v1_review**: Review Get
- **review_annotate_api_v1_review**: Review Annotate
- **review_ai_audit_api_v1_review**: Not implemented. Use pcb_drc for a real design rule check.

## Configuration

- `KICAD_CLI_PATH`: `kicad-cli` of the stable KiCad; found automatically if not set
- `KICAD_IPC_CLI_PATH`: `kicad-cli` of a KiCad 11 nightly, for headless editing
- `KICAD_MCP_CRUD_BACKEND`: `auto`, `ipc`, `tcp` or `none`
- `KICAD_MCP_WORK_DIR`: folder for uploads and outputs (default `%TEMP%\kicad_mcp_work`)
- `KICAD_MCP_FOOTPRINT_DIR`, `KICAD_MCP_SYMBOL_DIR`: other library folders

## Data Sources

- KiCad project files and the libraries of the installed KiCad
- GitHub, Kitspace and SnapEDA for the marketplace, parts and board searches
