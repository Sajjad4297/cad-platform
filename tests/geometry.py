import sys
sys.path.insert(0, "/app")
from geometry import compute


def drawing(entities):
    return dict(schema="cad.v1", units={"code": 0}, entities=entities, blocks={})


def insert(name):
    return dict(type="INSERT", layer="0", name=name, insert=[0, 0, 0])


line = dict(type="LINE", layer="0", start=[1, 0, 0], end=[3, 0, 0])
doc = drawing([dict(insert("OUTER"), layer="Walls", rotation=90, insert=[5, 1, 0])])
doc["blocks"] = {
    "outer": dict(base_point=[0, 0, 0], entities=[dict(insert("inner"), xscale=2)]),
    "inner": dict(base_point=[1, 0, 0], entities=[line, insert("outer")]),
}
out = compute(doc)
assert out["units"] == "drawing_unit"
assert out["linework"][0]["coordinates"] == [(5, 1), (5, 5)]
assert out["linework"][0]["layer"] == "Walls"
assert out["diagnostics"]["skipped"]["unresolved_or_cyclic_insert"] == 1
cross = dict(line, start=[2, -1, 0], end=[2, 1, 0])
assert len(compute(drawing([line, cross]))["edges"]["coordinates"]) == 4
assert not compute(drawing([]))["faces"]
print("Geometry checks passed")
