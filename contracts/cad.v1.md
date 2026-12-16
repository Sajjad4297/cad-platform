## Reading cad.v1

- **source_format** identifies the original input. **dxf_version** describes the intermediate DXF. Handles belong to that DXF and may change during conversion.
- **units** follows DXF $INSUNITS. Never assume millimeters when unspecified. Entity coordinates retain native DXF conventions, including object coordinate systems where applicable.
- **entities** and **counts** cover model space. **layers** includes declared and referenced names. Paper space is excluded.
- **blocks** maps names to base points and local entities. INSERT references include transforms and attributes. A downstream geometry worker must resolve nested inserts, scaling, rotation, extrusion and inherited layers. External drawings are not loaded.
- Lightweight polyline vertices are [x, y, bulge]. Classic polyline vertices are [x, y, z, bulge]. Bulge describes the curved segment to the next vertex. ARC angles are degrees and ELLIPSE parameters are radians.
- **omitted_geometry_counts** includes model space and block definitions. Unsupported entities retain type, handle and layer. Conversion may lose information before parsing. Keep original files for future editing. This export does not guarantee visual fidelity or recover semantic rooms, walls or doors.

The smoke tests use a hand-authored DXF and two Line.dwg fixtures from the GNU LibreDWG archive. They also check that malformed inputs leave an existing output intact.
