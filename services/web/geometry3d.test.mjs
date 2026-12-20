import assert from "node:assert/strict";
import { makeBuilding, disposeBuilding } from "./geometry3d.mjs";

function plan(id, x) {
  const line = (kind, a, b) => ({
    kind,
    id: kind,
    start: [x + a, 0],
    end: [x + b, 0],
    thickness: 20,
  });
  const rings = [
    [
      [x, 0],
      [x + 600, 0],
      [x + 600, 400],
      [x, 400],
      [x, 0],
    ],
  ];
  return {
    id,
    kind: "plan",
    bounds: [x, 0, x + 600, 400],
    scale_estimate: { metres_per_unit: 0.01 },
    envelope: { components: [{ rings }] },
    elements: [
      line("wall", 0, 600),
      line("door", 100, 200),
      line("window", 300, 500),
      { ...line("wall", 0, 100), decision: "rejected" },
      { kind: "room", id: "room", rings },
      {
        kind: "shaft",
        id: "void",
        rings: [
          [
            [x + 100, 100],
            [x + 200, 100],
            [x + 200, 200],
            [x + 100, 200],
            [x + 100, 100],
          ],
        ],
      },
    ],
  };
}
const data = {
  regions: [plan("a", 0), plan("b", 900)],
  floor_matches: [
    { source: "b", target: "a", translation: [-900, 0], pairs: [1, 2, 3] },
  ],
  reconstruction: {
    instances: [
      { id: "upper", plan_id: "b", plan_level_m: 3.2 },
      { id: "lower", plan_id: "a", plan_level_m: 0 },
    ],
  },
  hierarchy: {
    floors: [{ plan_id: "a", apartments: [{ id: "apt", room_ids: ["room"] }] }],
  },
};
const { model, floors, mats } = makeBuilding(data);
assert.deepEqual(
  floors.map((f) => f.group.position.y),
  [0, 3.2],
);
assert.equal(floors[0].parts.rooms.children[0].userData.apartment, "apt");
assert.equal(floors[1].parts.roof.children.length, 1);
for (const { parts, stats } of floors) {
  assert.equal(stats.walls, 1);
  assert.equal(stats.doors, 1);
  assert.equal(stats.windows, 1);
  const wall = parts.walls.children.filter((o) => o.userData.source === "wall");
  assert.deepEqual(
    wall.map((o) => [o.position.x, o.scale.x]),
    [
      [-2.5, 1],
      [-0.5, 1],
      [2.5, 1],
    ],
  );
  assert.equal(
    parts.slabs.children[0].geometry.parameters.shapes.holes.length,
    1,
  );
}
disposeBuilding(model, mats);
const projected = structuredClone(data);
projected.reconstruction.vertical = {
  matches: [
    {
      kind: "balcony",
      instance: "upper",
      element: "window",
      front: [
        [1200, -100],
        [1400, -100],
      ],
      height_m: 0.8,
      door_ratio: 0.45,
      door_right: true,
    },
  ],
};
const withBay = makeBuilding(projected);
assert.equal(withBay.floors[0].stats.balconies, 0);
assert.equal(withBay.floors[1].stats.balconies, 1);
assert.equal(withBay.floors[1].parts.slabs.children.length, 2);
assert.equal(
  withBay.floors[1].parts.walls.children.filter((m) => m.userData.balcony)
    .length,
  1,
);
disposeBuilding(withBay.model, withBay.mats);
const enriched = structuredClone(data);
enriched.reconstruction.vertical = {
  slab_m: 0.3,
  parapet_m: 0.8,
  profiles: [
    {
      block: "W180",
      kind: "window",
      width_m: 1.8,
      height_m: 1.6,
      sill_m: 0.9,
      rail_m: 1,
    },
    { block: "DN80", kind: "door", width_m: 0.8, height_m: 2.05, sill_m: 0 },
  ],
};
const updated = makeBuilding(enriched);
const top = updated.floors[1];
assert.equal(top.stats.matchedWindows, 1);
assert.equal(top.stats.matchedDoors, 0);
assert.equal(top.parts.slabs.children[0].position.y, -0.3);
assert.equal(top.parts.roof.children.length, 5);
const header = top.parts.windows.children.find(
  (o) => o.userData.inferredProfile === "W180",
);
assert.equal(header.userData.head, 2.5);
assert.equal(header.userData.sill, 0.9);
disposeBuilding(updated.model, updated.mats);
enriched.reconstruction.vertical.profiles.push({
  ...enriched.reconstruction.vertical.profiles[0],
  block: "another",
});
const ambiguous = makeBuilding(enriched);
assert.equal(ambiguous.floors[0].stats.matchedWindows, 0);
disposeBuilding(ambiguous.model, ambiguous.mats);
assert.throws(() => makeBuilding({ ...data, floor_matches: [] }), /تطبیق/);
data.regions[1].scale_estimate = null;
assert.throws(() => makeBuilding(data), /مقیاس/);
