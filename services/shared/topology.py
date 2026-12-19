"""Plan-local envelope and undirected door graph, in native drawing coordinates."""
import re
from shapely import LineString, Point, Polygon, STRtree, union_all, get_parts

OUTDOOR = re.compile(r"\b(?:patio|terrace|balcony|courtyard|yard|حیاط|پاسیو|بالکن|تراس)\b", re.I)


def rings(poly):
    return [list(r.coords) for r in [poly.exterior, *poly.interiors]]


def topology(region, items, solids, outside, grid):
    rooms = [e for e in region["elements"] if e["kind"]=="room" and e["decision"]!="rejected"]
    polys = [Polygon(e["rings"][0],e["rings"][1:]) for e in rooms]
    index = STRtree(polys)
    nodes, edges, unresolved = [], [], []
    interior = []
    supported = set()
    by_id = {e["id"]:e for e in items}
    for room,poly in zip(rooms,polys):
        # Only text actually inside the polygon can exclude it from the footprint.
        outdoor = any(OUTDOOR.search(lbl["text"]) and poly.contains(Point(lbl["point"]))
                      for lbl in region.get("labels",[]))
        role = "outdoor" if outdoor else "circulation" if room.get("circulation_ids") else "enclosed"
        nodes.append(dict(id=room["id"],role=role,point=list(poly.representative_point().coords[0])))
        if not outdoor:
            interior.append(poly)
            supported.update(room["boundary_ids"])

    def side(door,sign):
        a,b = complex(*door["start"]),complex(*door["end"])
        normal = (b-a)*1j/abs(b-a)
        hits = set()
        for ratio in (.25,.5,.75):
            z = a+(b-a)*ratio + normal*sign*(door["thickness"]*.5+grid*8)
            p = Point(z.real,z.imag)
            found = index.query(p,predicate="within")
            if len(found)==1 and door["id"] in rooms[found[0]]["boundary_ids"]:
                hits.add(rooms[found[0]]["id"])
            elif outside.contains(p):
                hits.add("open")
            else:
                return None
        return hits.pop() if len(hits)==1 else None

    for door in items:
        if door["kind"]!="door":
            continue
        a,b = side(door,-1),side(door,1)
        if not a or not b or a==b:
            unresolved.append(door["id"])
            continue
        if a=="open":
            a,b = b,a
        edges.append(dict(door_id=door["id"],source=a,target="open:"+door["id"] if b=="open" else b,
                          kind="open_side" if b=="open" else "between_rooms",
                          point=[(x+y)/2 for x,y in zip(door["start"],door["end"])]))
    terminals = [dict(id=e["target"],role="open",point=e["point"]) for e in edges if e["kind"]=="open_side"]
    region["room_graph"] = dict(nodes=nodes,terminals=terminals,edges=edges,unresolved_doors=unresolved)

    # Clip protruding walls to the vicinity of supported faces. This keeps
    # perimeter fencing and detached lines out of the building outline.
    components = []
    if interior:
        fill = union_all(interior,grid_size=grid)
        masks = {}
        pieces = [fill]
        # Complete perpendicular corner quadrants only where the two wall
        # axes meet. Do not cap free ends across an opening.
        axes = [LineString([e["start"],e["end"]]) for e in items]
        tree = STRtree(solids)
        for i,(item,solid) in enumerate(zip(items,solids)):
            if item["id"] not in supported:
                continue
            width = item["thickness"]
            if width not in masks:
                masks[width] = fill.buffer(width+grid*2,join_style="mitre")
            pieces.append(solid.intersection(masks[width]))
            if item["kind"]!="wall":
                continue
            a,b = map(lambda p: complex(*p),axes[i].coords)
            u = (b-a)/abs(b-a)
            for j in tree.query(solid,predicate="dwithin",distance=grid*2):
                if j<=i or items[j]["kind"]!="wall" or items[j]["id"] not in supported:
                    continue
                c,d = map(lambda p: complex(*p),axes[j].coords)
                v = (d-c)/abs(d-c)
                if abs((v/u).real)>1e-6:
                    continue
                center = a + u*((c-a)/u).real
                p = Point(center.real,center.imag)
                if max(solid.distance(p),solids[j].distance(p))>grid*2:
                    continue
                dx,dy = u*items[j]["thickness"]/2,v*width/2
                corner = Polygon([(z.real,z.imag) for z in
                                  (center+dx+dy,center+dx-dy,center-dx-dy,center-dx+dy)])
                if corner.distance(fill) <= grid*2:
                    pieces.append(corner)
        shape = union_all(pieces,grid_size=grid)
        for poly in get_parts(shape):
            if poly.geom_type!="Polygon" or not poly.intersects(fill):
                continue
            components.append(dict(rings=rings(poly),area=poly.area,
                                   perimeter=poly.exterior.length))
    state = "candidate" if components else "insufficient"
    if len(components)>1 and region["missing_boundaries"]:
        state="partial"
    region["envelope"] = dict(state=state,
        components=components, area=sum(c["area"] for c in components),
        perimeter=sum(c["perimeter"] for c in components),
        boundary_ids=sorted(supported),has_virtual=any(by_id[i].get("virtual") for i in supported),
        has_gaps=bool(region["missing_boundaries"]))
