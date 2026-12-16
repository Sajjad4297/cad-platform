# geometry.v1

The geometry worker reads one cad.v1 object and produces a 2D model-space analysis.

- source_units records the original declaration. units is m for recognized scales and drawing_unit otherwise. Area is in squared output units. precision_grid is the coordinate rounding step in output units.
- linework contains transformed paths with effective layer and a handle path from outer insert to source entity. Only straight LINE and planar straight POLYLINE or LWPOLYLINE paths on Z=0 are used.
- edges contains local Cartesian MultiLineString coordinates split at intersections. These are not geographic coordinates.
- faces contains bounded polygons with area and perimeter, including any hole boundaries. These are candidate regions. All layers contribute, including furniture or annotations drawn with lines. No room classification or gap repair is performed.
- diagnostics counts skipped entities, cuts, dangling edges and invalid rings. Check these before trusting areas. Curves, tilted geometry, arrays and unresolved insertions can leave boundaries incomplete. Nested single inserts support translation, rotation, base points, scaling and layer 0 inheritance.

Block expansion is limited to 32 levels and 100,000 visited entities. Preserve the parsed source separately for annotations and skipped geometry.
