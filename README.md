# Planform CAD workspace

Open [the local workspace](http://127.0.0.1:8731/) to upload a DWG or DXF, follow processing, search the 100 latest submissions, pan or zoom a preview and download JSON. Try examples/Apartment.dxf. The dots on the canvas are decorative. This preview shows supported straight paths only. Regions include furniture and other closed shapes. They are not classified rooms.

## Run

Target Linux x86-64 with Docker Compose v2.20.2+, Bash, Python 3, pip, Node 22 with npm, curl, tar and xz. Use the project root.

```bash
./prepare
docker compose up -d --wait
docker compose ps
./cad examples/plan.dxf plan.json
./cad --geometry examples/Apartment.dxf apartment.json
```

Preparation downloads pinned packages, creates .env on first use, builds the Persian RTL React assets and builds five local images. Repeat after editing code. Set CAD_PORT in your shell for both Compose and the CLI to change the default port. Use docker compose stop to pause the services.

## Seven services

- frontend serves the Persian React app and local Vazirmatn font through Nginx on 127.0.0.1:8731. It forwards /jobs and /health to the API. To rebuild the UI alone, run (cd services/web && npm run build) followed by docker compose up -d --build --no-deps frontend.
- api serves JSON separately on 127.0.0.1:8732, configurable with CAD_API_PORT. The original CLI keeps using the forwarded routes on port 8731.
- parser converts DWG with LibreDWG, then uses ezdxf for [cad.v1](contracts/cad.v1.md). DXF bypasses conversion.
- geometry uses Shapely for [geometry.v1](contracts/geometry.v1.md). The optional stage expands supported nested inserts and records bounded polygons.
- postgres runs PostgreSQL 17 with PostGIS 3.5. pipeline.jobs holds metadata and queue state. geometry.faces stores indexed polygons by job and ordinal. Coordinates are local Cartesian (SRID 0). Check jobs.units before interpreting areas. Never combine independent drawing coordinate systems.
- minio uses a digest-pinned pgsty/minio community build. The cad-drawings bucket holds source files and parser and geometry JSON under each job ID. Both storage services use the internal network only.

Each stage has one active consumer guarded by a Postgres advisory lock. A worker restart requeues interrupted work for that stage. State advances after artifact upload. Workers run conversion or analysis in separate processes without passing database credentials into those processes.

## API

```bash
curl -fsS -H 'Content-Type: application/octet-stream' -H 'X-Filename: Apartment.dxf' \
  --data-binary @examples/Apartment.dxf http://127.0.0.1:8731/jobs/dxf/geometry
```

POST /jobs/{dwg|dxf}/{parser|geometry} accepts raw bytes and returns an ID. X-Filename is optional and accepts a percent-encoded display name. GET /jobs lists recent jobs. GET /jobs/{id} returns state. GET /jobs/{id}/parsed streams cad.v1 after parsing, including during geometry processing. GET /jobs/{id}/result streams the final output. The drawing panel shows model-space counts, named layers including empty layers, block definitions, text and any omitted geometry. A converted DXF version describes the intermediate document, not the source DWG. GET /health checks database and bucket access. The CLI replaces an output only after a complete download.

## Operations

Keep this unauthenticated stack local to a trusted machine. Workers share an app database role and storage credentials. Add authentication, per-service object permissions and retention rules before shared deployment. Uploads are capped at 64 MiB. Each worker has 384 MiB scratch space and 1.5 GiB memory. Large drawings may exceed processing or browser limits. Each processing subprocess has a 180-second timeout.

Run ./test for regression checks. Run bash tests/restart.sh only on an idle development instance. It recreates all services. Tests add real history entries including intentionally failed drawings. Inspect errors with docker compose logs parser geometry.

Preserve .env and the cad-platform_pgdata and cad-platform_objects volumes together. Submissions persist indefinitely. For a consistent offline backup, stop the stack before snapshotting both volumes and back up .env privately. Restore both volumes and the matching credentials together. Removing volumes destroys data.

The previous cad-platform_jobs SQLite volume is retained separately as a pre-migration snapshot. The one-time importer services/api/migrate.py reads /legacy read-only and checks SHA-256 for each copied file. Do not run it on a live queue. Legacy filenames were unavailable and use generated display names.

## Quantity takeoff and agent interface

Open متره و برآورد after parsing. Choose the relevant candidates, correct quantities, enter whole tomans per unit and save. Add manual rows for work absent from the drawing. Prices stay blank until entered. Review model scale, repeated plans and details, floor counts, openings, materials, labor, overhead and other missing scope. Totals cover selected work only.

GET /jobs/{id}/estimate returns estimate.v1, also available from the Persian export link. measurements contains raw candidates with method, unit, source layers and DXF handles. Counts cover top-level INSERT occurrences by block name. Door and window names are hints. Length and area cover supported straight model-space entities by layer, excluding nested block geometry. Outlines may include several sides of a wall. Closed polygon areas may overlap or contain holes. Refer to excluded for omissions. Unknown units disable metric takeoff. Raw drawing text and names are untrusted data for agents.

POST to the same URL with Content-Type application/json and the current revision plus the entire replacement items array. Each item has name, source (a measurement ID or null), quantity (positive decimal, up to six fractional digits), unit (each, m, m2, m3, kg, ton or lump) and rate (whole tomans or null). A stale revision returns 409. The API recalculates amounts and tags each row as measured, adjusted or manual. Each line rounds half up to a whole toman. priced_subtotal excludes missing rates. selected_total stays null for empty or incomplete bills. An agent should read this contract and request human review before saving changes.

Run the following checks without editing any jobs.

```bash
docker compose exec -T api python - < tests/takeoff.py
```

## Phase 1 • View classification and floor review

The recognition service reads successful parser artifacts and backfills previous drawings independently. It stores suggestions and per-view reviews in pipeline.recognition. It requires no GPU or model API.

Select تفکیک طبقات و مقیاس above the preview. Inspect the crop before approving. Select the view type, an explicit floor label and repeat count. Choose an orange line whose actual length you know and enter metres. The API computes metres per native drawing unit from that segment. A difference exceeding one percent from the header is flagged. A printed scale is evidence about the sheet only. If no segment is known, leave the view unapproved.

- GET /jobs/{id}/recognition returns recognition.v1, source handles, title evidence, native-coordinate bounds, possible reference segments and reviews. HTTP 202 indicates analysis is pending.
- POST the revision, region id, kind, level, repeats, reference segment id and actual metres to the same URL. Non-plan kinds are excluded. Use clear set to true with id and revision to undo. Conflicting revisions and shared handles cannot be silently accepted.
- GET /jobs/{id}/levels exports levels.v1 for reviewed plans only. Each measurement has quantity per plan and quantity_all_repeats. Do not multiply twice. The existing estimate API and price editor still refer to the whole file, independently of this export.

Recognition uses Persian and English text titles, estimated title widths and spacing between rows. At most 250 title candidates are considered. The algorithm assumes titles below views. Unlabelled drawings fall back to a single unknown view. The candidate set uses top-level entities with available coordinates, block insertions by insertion point and fully enclosed linework. References come from up to twelve long straight segments per view. Raw quantities retain the limitations of the takeoff engine. Printed annotations, cropped elements, overlapping views and nested blocks need human review. Do not treat this as an approved building model.

## Architectural recognition

Open تشخیص نقشه and select a floor card. Orange shows swing-door candidates, blue marks possible windows and green identifies overlapping wall runs. Select an object on the overlay or in the list. Inspect the source handles and evidence, zoom in, then accept, reject or reset the object. Floor calibration and object approval are separate. Widths are native drawing units until scale confirmation.

GET /jobs/{id}/recognition includes the candidate list per region. POST to the same URL with id (region ID), element_id, revision and decision (accepted, rejected or pending). GET /jobs/{id}/elements exposes only accepted objects on calibrated approved floors. Coordinates retain model units. span_m and thickness_m use the confirmed scale. A door span covers the frame and thickness describes jamb depth. A wall span measures the shared run of two edges. Counts are per plan, without multiplying typical floors.

Detection uses planar lines, lightweight polylines, arcs and supported nested inserts. Doors can use framed blocks or a leaf and swing arc with wall support. Windows use two, three or four rails with host checks. Walls may use concentric arcs or parallel edges, short piers and continuous face evidence. Curves are approximated by chords. A region with search_limited set has a truncated parallel-edge search.

### Recognition engine 2

The recognition worker reads the immutable parser output. Increment VERSION in services/recognition/upgrade.py for a new recognition pass. Missing or older versions are processed once. Each successful replacement and its previous report in pipeline.recognition_history share a database transaction guarded by the revision. The archive key is (job_id, revision). A failed rebuild retains the previous report with failed_engine_version and does not retry continuously. A subsequent higher VERSION retries it.

Upgrades preserve view boundaries, scale, repeat counts and manual virtual boundaries. Uniquely matched element decisions carry over by geometry and handles. Matching rooms use normalized polygons. Former structural column candidates become columns. Merged, ambiguous or changed reviewed elements require review again. See unmatched_review_ids and the archived report for their prior decisions.

Overlapping collinear wall intervals with matching thickness are combined before connectivity analysis. Their source handles are retained. Columns participate in room closure and have a separate approved count in the quantity report. The engine does not subtract every intersection between walls and columns.

In تشخیص عناصر use ستون, راه‌پله and چاهک احتمالی to inspect candidates. Stair detection looks for at least five regularly spaced parallel lines supported by a stair layer, another flight or a framed core. The highlighted area covers the observed tread lines. The number of lines does not establish a riser count. Shaft detection uses a closed rectangular lightweight polyline near a flight and opposing wall segments. Confirm the shaft function manually. Curved stairs, isolated unlabelled flights, partially drawn cores and shafts away from stairs may be missed.

Stair and shaft footprints are overlays. They do not seal gaps or change measured areas. Check circulation_ids on rooms before using those areas. Shaft boundary_alerts are shown on selection. Rejecting the candidate restores those alerts to missing_boundaries. Approved stairs and shafts are available in the elements export and are excluded from automatic quantity totals.

Synthetic checks are in tests/elements.py and tests/element_review.py. They verify specific geometry and review behavior. Establish field accuracy using independently annotated drawings including missed objects. Compare doors and windows with one-to-one matching, and wall centerlines by covered length and positional tolerance, since a wall may produce multiple runs.

## Experimental Floorplan-to-3D comparison

Run `./vision-test JOB_ID` for a local job with recognized plan regions. This optional Docker Compose profile downloads pinned CPU wheels and the Yytsi/floorplan-to-3d-walls checkpoint on first use, verifies their hashes, reads parsed and recognition snapshots from the local API, then starts a disposable, network-disabled container. No CAD data is uploaded. Only the local runs/vision/output directory is writable to the model. Repeated runs replace the benchmark in this scratch directory. The seven production services and their recognition decisions are independent.

The benchmark uses a ResNet34 U-Net, 512 × 512 aspect-preserving input and ImageNet normalization. It tests three antialiased line widths in two crops. The clean crop drops disconnected marks beyond the bounding box of the largest connected drawing and refits the view. Both crops use the same existing view partition. Arcs and circles are sampled. Selected drafting layers, labels, hatches, bulged polylines and unsupported geometry are omitted. Candidates are used for comparison only.

Output includes PNG overlays, class-index masks (0 background, 1 wall, 2 door, 3 window) and results.json. Each run records the native center, units per pixel, class pixel counts and per-candidate agreement. A match requires at least half the sampled axis to fall within a two-pixel elliptical dilation of a matching class. Reverse coverage uses a four-pixel dilation of the CAD axes. Neither direction establishes accuracy without independent labels. Use as an evaluation tool only. Checkpoint and training-data licensing require separate review before commercial deployment.

### Enclosed spaces

Choose فضای بسته on a floor to inspect candidate spaces. The recognition worker joins transverse wall axes within roughly half the opposing wall thickness. It subtracts wall, door and window footprints from a padded frame, excludes the exterior and suppresses slivers using the median wall thickness. It skips truncated searches and plans with more than 2,000 active elements. Missing walls can merge spaces or leave a floor open. False partitions can split one room. Review the purple outlines before approving them.

The recognition response includes connected_ids for active linear elements. Rooms carry rings (outer boundary followed by holes), boundary_ids, area and perimeter in drawing units. Changing a boundary decision recomputes the topology. Changed or newly recreated spaces require fresh review. The calibrated elements export includes area_m2, perimeter_m and boundary_review_complete for accepted rooms. Boundary identifiers provide evidence even when those elements have yet to be approved.

### Recognition engine 3

Select مرز بیرونی and ارتباط فضاها on a plan in the Persian inspector. Graph lines show door relationships, not walking paths. Each door is sampled at one quarter, one half and three quarters of its width just beyond both frame faces. Each side must consistently touch a supported room or the open space connected to the padded drawing frame. Ambiguous cases stay unresolved. An open side could lead to an unmapped interior. Each has a distinct terminal and cannot create a shortcut between rooms.

The recognition report includes room_graph with nodes, terminals, undirected edges identified by door_id, and unresolved_doors per plan. Node roles describe enclosed spaces, circulation or outdoor text evidence. The envelope includes component rings in native coordinates, area and outer perimeter. It combines supported enclosures with nearby wall, column and opening geometry. Known patio and outdoor labels inside a polygon exclude its interior from the footprint. It does not infer unclosed wings or certify gross area. Disconnected results with gap warnings are flagged partial. Check gaps, virtual boundaries and the outline overlay before use.

The calibrated elements export restricts graph links to accepted doors and endpoints. The candidate envelope is exported with area_m2 and perimeter_m only when all contributing boundaries and room nodes are accepted. Rejecting a room or boundary recalculates the derived results. Run tests/topology.py in the recognition service and tests/rooms.py in the API service for geometry and rollback-only persistence checks.

### Recognition engine 4

In the floor inspector, enable فضای باز to see connected open-space candidates. A dashed line marks a possible entrance. The engine requires a CAD line spanning a gap and tests whether it bounds a distinct part of the exterior free space. This temporary cut is kept out of wall quantities, room polygons and the door graph. It excludes recognized stair and shaft footprints. It can include circulation, yards and vehicle access. The yellow ramp estimate is a subset of the shaded area and must not be added to it.

The recognition response provides open_spaces per plan with native rings, area, threshold source handle, adjacent door IDs, notes and vehicle outlines. Ramp estimates need a slope or ramp note and a perpendicular line starting at the middle of a threshold. Blue vehicle markers use a geometry fingerprint of the inspected car block in the reference DWG, including nested transforms. Other vehicle symbols may be missed. Neither those markers nor parking annotations establish stall capacity.

Enable تطبیق طبقات and select a blue outline to see corresponding feature IDs. Report-level floor_matches contains pairwise translations from source to target and one-to-one column, shaft and stair candidates. The method assumes distinct level labels, common orientation and matching drawing units. It requires a unique translation supported by at least three non-collinear columns and 60 percent of the smaller column set. Stair and shaft footprints are then compared after translation. Rejected objects are excluded. Repeated floor counts are never expanded. Geometric correspondence does not confirm stair access, vertical continuity or a structural load path.

Both features are provisional evidence in the recognition API. They are excluded from approved quantities. Run tests/building.py in the recognition service to check threshold evidence, slope, review updates, calibration mismatch and insufficient anchors.

### Recognition engine 5

Choose مبلمان و تجهیزات in the element filter to review fixtures. کاربری فضاها displays suggested room uses. Select a symbol to inspect its source view or navigate to its room. Rejecting or resetting a symbol recalculates its room’s suggestion. Room approval remains a geometric decision.

A furniture view is registered by translation using door anchors and coincident line endpoints. At least three matching doors and 80 percent of the furniture view's detected doors are required. Plans with ten or more straight lines must match at least 60 percent of those lines. Close competing alignments abstain. Rotated or rescaled view registration is unsupported. The furniture view's furniture_alignment records the translation, reference doors and line counts.

Symbol candidates retain source_region, original handles, plan coordinates, symbol_type and review decisions. The normalized stroke templates were derived from this project's example drawing. Names can suggest additional block types. Unrecognized nested geometry and different drafting conventions can be missed. The reference drawing is a regression fixture, not independent accuracy evidence.

The recognition API returns room_types keyed by room ID. Suggestions use text inside the polygon, stair evidence and non-rejected symbols with a centroid inside the room and at least 80 percent footprint overlap. Conflicting or insufficient evidence leaves use unknown. Classifications do not affect quantities. The elements export includes only accepted symbols on calibrated plans and omits room references when the associated room is unapproved.

### Building knowledge graph

Open گراف ساختمان in the drawing summary. The three preset queries find rooms containing recognized plumbing fixtures, doors serving suggested living areas, and columns aligned across all drawn plans. The fourth tab searches by type, plan, label, element ID, block or CAD handle. Follow relationships, then use نمایش روی نقشه to open the selected element in the drawing inspector.

GET /jobs/{id}/graph builds building-graph.v1 from one saved recognition revision. Use job_id and revision with each node ID when caching references. The endpoint returns nodes, edges, counts and query results. It omits rejected elements and non-plan views. Repeated floor plans count once. Measurements stay in drawing units unless an approved scale supplies metric fields.

Each edge has source, target and relation. touches, door_connection and aligned_with can be traversed in either direction. Only door_connection links two spaces through a detected door. Open sides retain distinct terminals. Alignment is a geometric suggestion. endpoints_accepted reports the two node decisions only. It does not validate the relation, the intermediary door or a room classification. Graph downloads include unreviewed candidates. The approved element export is unchanged.

The graph is generated on demand from PostgreSQL without a separate graph database. The projection tests in tests/knowledge.py cover revision isolation, rejection, scale, connectivity and example queries.

### Exploded furniture and fixtures (engine v7, symbol version 2)

After the template pass, the worker examines unused drawing strokes at the plan's estimated or reviewed scale. This works on plan entities and registered furniture views. It groups strokes by layer without depending on layer names. It skips uncertain scales and layers with more than 4,000 eligible strokes. The detector uses physical size ranges, so a scale error can suppress matches.

- Rounded outlines with repeated cross marks suggest upholstered chairs, sofas and sectional seating.
- Tables require nearby seating. Small square side tables are tentative, since other objects can have the same outline.
- Paired pillows can identify beds. Four burners, two bowls with drains, or a drained oval inside a counter can suggest a stove, sink or basin. Cabinet runs require contiguous modules beside a detected appliance.

These rules target specific drafting conventions. Simple rectangular outlines alone cannot establish a kitchen or bedroom. Recognition candidates carry their CAD handles and evidence codes. The building graph links assigned symbols through `has_fixture`. Table and cabinet candidates do not cast room-use votes. The new regression suite runs via `docker compose exec -T recognition python - < tests/furnishings.py`.

### Functional zoning (engine v8)

Use پهنه‌های عملکردی in the plan inspector. Select a numbered zone to highlight its parent room and see the evidence IDs. Each plan with a usable scale exposes `functional_zones`. The graph connects rooms to `functional_zone` nodes via `has_zone`, and zones to evidence objects via `supported_by`. Their estimated areas are already part of the room area. They never contribute extra rooms or quantities.

The local detector examines rooms of at least 12 m² with at most 150 assigned fixtures and 16 interior door links. It groups seats around the nearest compatible table. A coffee table needs two seats including a sofa. Dining requires a dining table and three dining chairs, which can be recognized by block name. Kitchen evidence requires a nearby appliance cluster. It does not transfer furniture to other floors.

A single stair-connected door can anchor an entrance. Circulation estimates follow paths toward other room doors inside inset free space, avoiding assigned furniture and claimed zones. Paths are buffered by 42 cm on each side. The 1.25 m entry radius and other margins are heuristics. Complex paths may be skipped and unassigned area stays unclassified. These are schematic estimates, unsuitable for clearance or egress verification.

### Building hierarchy and apartment candidates (engine v9)

The recognition report includes `hierarchy.floors` for each active drawn plan. Use واحدهای مسکونی in the element inspector to highlight potential private rooms, common stairs and entrance doors. Unassigned rooms are dashed. The graph connects plans to candidates via `has_apartment`, units to rooms via `includes_room`, and units to doors via `entered_through`. Existing room-to-zone and room-to-fixture links remain available.

A shared stair candidate requires physical stair evidence and an open-side connection, multiple neighboring rooms or cross-floor stair alignment. Removing these cores from the door graph separates potential units. A component must have one detected entrance from a common stair, no unresolved open-side doors, one living room, a bedroom or kitchen, and a toilet or bathroom. Unknown rooms can belong through connectivity. A conflict in room use prevents assignment. Shared corridors without a recognized stair entrance, duplexes and units with multiple entrances may be missed.

The detector counts drawn candidates once, even if a plan has a repeat setting. Areas are unions of detected room interiors, excluding walls, stairs, balconies and patios. Grouping suggests access rather than legal ownership. A similar layout requires translated one-to-one room matches, compatible uses, the same entry room and internal connections, and at least 80% aggregate intersection over union. The overlap measures geometry only. No candidate contributes additional area to takeoff.

### Automatic floor counts (engine v10)

The recognition response includes `storey_sources` with native coordinates, labels and CAD handles, and `reconstruction` with the evidence, warnings, floor instances and projected totals. Open برآورد ساختمان in the Persian summary for the estimated stack. For the single-ground, single-typical layout, the detector requires ascending signed levels bracketed by ground and roof plans, repeated in a vertical section. It excludes the street datum below the ground floor, roof and furniture duplicates. Framing titles, regular window rows and layout alignment supply supporting evidence. Heights refer to written plan annotations. Conflicting roof, basement and section spacing evidence is flagged separately. Ambiguous plan variants, insufficient evidence or competing upper levels suppress automatic totals.

The graph links projected storeys to drawn plans via `uses_plan`, and apartment instances to drawn candidates via `uses_layout`. Each original room and fixture remains a single node. Space totals include shared and unassigned spaces. Apartment interior areas count assigned rooms only and are computed before rounding. Review counts override inference. Automatic estimates never write a review, approve geometry or alter verified takeoff. Run the storey tests from the repository root with `docker compose exec -T api python - < tests/storey_projection.py`.

### Automatic 3D reconstruction

Open **مدل سه‌بعدی ساختمان** in the recognition view. The browser builds a schematic model from the existing report using WebGL 2. Drag to orbit, right-drag to pan, scroll to zoom, or isolate a storey. The GLB download always contains the assembled building in metres, including hidden levels. Each floor carries its source plan and elevation in node extras.

The viewer requires a common scale and linked plans with at least three alignment pairs. It uses written plan elevations when complete and otherwise assumes 3 m spacing. Slabs (18 cm), opening heights, low site walls, stair routes and roof surfaces are approximate. Missing wall segments remain open. Apartment colours show proposed membership. Run `node services/web/geometry3d.test.mjs` after installing the web dependencies to check registration, wall openings, slab holes and unsupported inputs.

### Section and façade measurements (recognition v11)

The recognition report now stores local measurements in `reconstruction.vertical`. Two agreeing building sections can supply the floor assembly depth and parapet height. The viewer traces a schematic 15 cm wide parapet around the upper plan. Door and window families need repeated block frames in multiple sections. Window families also need a repeated column on an elevation at the section spacing. Mirrored inserts are supported. Unmatched openings, including separate basement openings, retain the fallback dimensions.

Plan widths select a single compatible family (within 3.5 cm for doors and 23% for windows to allow rough openings). This is approximate matching. Floor elevations, plan widths, quantities and reviewed decisions remain independent of these inferred dimensions. Source region IDs and block handles are included in the report and GLB extras. Rebuild API, recognition and frontend together.

### Façade registration (recognition v12)

The engine groups elevation inserts by storey, tests mirrored and direct projections against aligned plans and records links under `reconstruction.vertical.matches`. Ordinary windows must agree within 45 cm horizontally and 43 cm in width. The result retains the plan geometry. A complete upper roof edge can anchor a horizontal projection. Unsupported and ambiguous projections keep the previous viewer defaults.

A separate south-facing balcony heuristic requires a paired panel and surround, window and glazed-door blocks, a wide plan opening and a matching front line. The plan determines position. A local displacement up to 1.5 m is permitted for this schematic projection, with a viewer warning over 45 cm. These candidates never change takeoff quantities. Run `tests/spatial_views.py` in the API container and `node services/web/geometry3d.test.mjs` locally.
