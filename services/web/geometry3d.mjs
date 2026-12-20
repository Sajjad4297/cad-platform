import * as T from "three";
import clip from "polygon-clipping";
import { GLTFExporter } from "three/addons/exporters/GLTFExporter.js";

const palette = {
  concrete: 0xb0babb,
  wall: 0xf1ebdf,
  column: 0xc1c9c9,
  frame: 0x324855,
  glass: 0x669eae,
  wood: 0xc48453,
  entry: 0x874529,
  metal: 0xe3ab62,
  hall: 0xdeddd6,
  patio: 0xb0bdae,
  step: 0xc49a71,
  court: 0xc1c9ca,
  roof: 0xe3e4dd,
  unit: 0xe2c69f,
};
const round = (n) => Math.round(n * 1000) / 1000;
const distance = (a, b) => Math.hypot(b[0] - a[0], b[1] - a[1]);
const mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
const valid = (e) => e.decision !== "rejected" && !e.virtual;

function levels(report) {
  const plans = report.regions.filter(
    (r) =>
      (r.review?.kind || r.kind) === "plan" &&
      r.review?.include !== false &&
      r.elements?.some((e) => e.kind === "wall" && valid(e)),
  );
  const instances = report.reconstruction?.instances;
  const stack = instances?.length
    ? instances
    : plans.length === 1
      ? [
          {
            plan_id: plans[0].id,
            role: plans[0].level,
            index: 1,
            id: plans[0].id,
          },
        ]
      : [];
  if (!stack.length || stack.length > 60)
    throw Error("برای ساخت مدل، ترازها و تعداد طبقات را بررسی کنید.");
  const written = stack.every((i) => Number.isFinite(i.plan_level_m));
  const sorted = written
    ? [...stack].sort((a, b) => a.plan_level_m - b.plan_level_m)
    : stack;
  const base = plans.find((p) => p.id === sorted[0].plan_id);
  if (!base) throw Error("پلان مبنا پیدا نشد.");
  const offsets = new Map([[base.id, [0, 0]]]);
  // An alignment translates source coordinates into target space. Invert
  // it when putting the target back into the base floor's coordinate system.
  for (let n = 0; n < plans.length; n++) {
    for (const {
      source,
      target,
      translation: [dx, dy],
      pairs,
    } of report.floor_matches || []) {
      if (pairs.length < 3) continue;
      for (const [a, b, sign] of [
        [source, target, -1],
        [target, source, 1],
      ]) {
        if (!offsets.has(a) || offsets.has(b)) continue;
        const [x, y] = offsets.get(a);
        offsets.set(b, [x + sign * dx, y + sign * dy]);
      }
    }
  }
  const origin = mid(base.bounds.slice(0, 2), base.bounds.slice(2));
  const roof = report.reconstruction?.evidence?.find(
    (e) =>
      e.kind === "plan_levels" &&
      report.regions.some((r) => r.kind === "roof" && r.id === e.region_id),
  )?.levels_m;
  return sorted.map((i, k) => {
    const r = plans.find((p) => p.id === i.plan_id),
      s = r?.scale_estimate?.metres_per_unit;
    if (
      !Number.isFinite(s) ||
      s <= 0 ||
      !offsets.has(i.plan_id) ||
      s !== base.scale_estimate?.metres_per_unit
    )
      throw Error("مقیاس یا تطبیق هندسی طبقات کافی نیست.");
    const [dx, dy] = offsets.get(r.id);
    const point = ([x, y]) => [
      round((x + dx - origin[0]) * s),
      round((y + dy - origin[1]) * s),
    ];
    const y = written ? i.plan_level_m : k * 3;
    const next =
      sorted[k + 1]?.plan_level_m ?? (roof?.length === 1 ? roof[0] : null);
    const rise = written && next != null ? round(next - y) : 3;
    if (rise < 2.15 || rise > 7)
      throw Error("ارتفاع طبقات خارج از محدودهٔ مدل است.");
    const name =
      { basement: "زیرزمین", ground: "همکف", typical: "طبقه " + i.index }[
        i.role
      ] ||
      r.title ||
      i.id;
    return { r, s, i, name, point, y, rise, assumed: !written || next == null };
  });
}

// Subtract collinear apertures even if a CAD wall crosses an opening.
function solidRuns(a, b, width, openings) {
  const length = distance(a, b);
  if (length < 0.005) return [];
  const ux = (b[0] - a[0]) / length,
    uy = (b[1] - a[1]) / length;
  const project = ([x, y]) => (x - a[0]) * ux + (y - a[1]) * uy;
  let spans = [[0, length]];
  for (const [p, q] of openings) {
    if (
      [p, q].some(
        ([x, y]) => Math.abs((x - a[0]) * uy - (y - a[1]) * ux) > width * 0.55,
      )
    )
      continue;
    const [lo, hi] = [project(p), project(q)].sort((x, y) => x - y);
    if (hi - lo < 0.98 * distance(p, q)) continue;
    spans = spans
      .flatMap(([x, y]) => [
        [x, Math.min(y, lo)],
        [Math.max(x, hi), y],
      ])
      .filter(([x, y]) => y - x > 0.004);
  }
  return spans.map((span) => span.map((t) => [a[0] + ux * t, a[1] + uy * t]));
}

export function makeBuilding(report) {
  const stack = levels(report);
  const vertical = report.reconstruction?.vertical;
  const thickness = vertical?.slab_m ?? 0.18;
  const parapet = vertical?.parapet_m;
  const model = new T.Group();
  model.name = "Planform";
  model.userData = {
    engine: report.engine_version,
    units: "m",
    status: "schematic",
    warnings: report.reconstruction?.warnings || [],
    vertical,
    assumptions:
      "Fallbacks: 0.18m slabs, 2.1m doors and 0.85m sills. Opening profile assignments, roof perimeter and flights are schematic.",
  };
  const cube = new T.BoxGeometry();
  cube.deleteAttribute("uv");
  const mats = Object.fromEntries(
    Object.entries(palette).map(([key, color]) => {
      const m = new T.MeshStandardMaterial({
        name: key,
        color,
        roughness: key === "glass" ? 0.24 : 0.77,
        metalness: key === "frame" ? 0.35 : 0,
      });
      if (key === "glass")
        Object.assign(m, {
          transparent: true,
          opacity: 0.56,
          depthWrite: false,
        });
      return [key, m];
    }),
  );
  const floors = [];
  for (const [
    index,
    { r, s, i, name, point, y, rise, assumed },
  ] of stack.entries()) {
    const floor = new T.Group();
    floor.position.y = y;
    floor.name = i.id;
    floor.userData = { plan: r.id, level: y, rise, assumed };
    model.add(floor);
    const stats = {
      walls: 0,
      windows: 0,
      doors: 0,
      columns: 0,
      linked: 0,
      balconies: 0,
      unresolved:
        vertical?.unresolved?.filter((u) => u.instance === i.id).length ?? 0,
      matchedWindows: 0,
      matchedDoors: 0,
      flights: 0,
      units: 0,
      omittedSiteWalls: 0,
    };
    const parts = {};
    const elements = r.elements.filter(valid);
    const byKind = (kind) => elements.filter((e) => e.kind === kind);
    const units =
      report.hierarchy?.floors.find((f) => f.plan_id === r.id)?.apartments ||
      [];
    const rings = (raw) => raw.map((ring) => ring.map(point));
    const clear = rise - thickness;
    let source;
    function mesh(geometry, key, category) {
      if (!parts[category]) {
        const group = new T.Group();
        group.name = category;
        parts[category] = group;
        floor.add(group);
      }
      const o = new T.Mesh(geometry, mats[key]);
      o.name = (source || i.id) + "-" + key;
      o.userData = { source: source || i.id };
      o.castShadow = key !== "glass";
      o.receiveShadow = true;
      parts[category].add(o);
      return o;
    }
    function bar(a, b, w, base, height, key, category) {
      const len = distance(a, b);
      if (len < 0.002 || height < 0.001 || w < 0.001) return;
      const o = mesh(cube, key, category);
      const [x, z] = mid(a, b);
      o.position.set(x, base + height / 2, -z);
      o.rotation.y = Math.atan2(b[1] - a[1], b[0] - a[0]);
      o.scale.set(len, height, w);
      return o;
    }
    function slab(polys, base, depth, key, category, unit) {
      for (const [outer, ...holes] of polys) {
        const path = (ring) =>
          ring.slice(0, -1).map(([x, z]) => new T.Vector2(x, z));
        if (outer.length < 4) continue;
        const shape = new T.Shape(path(outer));
        shape.holes = holes
          .filter((h) => h.length > 3)
          .map((h) => new T.Path(path(h)));
        const geom = new T.ExtrudeGeometry(shape, {
          depth,
          bevelEnabled: false,
        });
        geom.deleteAttribute("uv");
        geom.rotateX(-Math.PI / 2);
        const o = mesh(geom, key, category);
        o.position.y = base;
        if (unit) o.userData.apartment = unit.id;
      }
    }
    const flights = byKind("stair").flatMap((e) =>
      e.rings.map((ring) => [ring.map(point)]),
    );
    const voids = [...flights, ...byKind("shaft").map((e) => rings(e.rings))];
    const cut = (poly) =>
      voids.length ? clip.difference(poly, ...voids) : [poly];
    const rooms = byKind("room");
    const shell = (r.envelope?.components || []).map((c) => rings(c.rings));
    const yard = (r.open_spaces || []).filter((z) => z.kind === "open_space");
    const boundaries = new Set([
      ...(r.envelope?.boundary_ids || []),
      ...rooms.flatMap((o) => o.boundary_ids || []),
    ]);
    for (const poly of shell)
      slab(cut(poly), -thickness, thickness, "concrete", "slabs");
    for (const z of r.open_spaces || []) {
      if (z.kind === "open_space" && !["ground", "basement"].includes(i.role))
        continue;
      source = z.id;
      slab(
        cut(rings(z.rings)),
        -thickness - 0.005,
        thickness,
        "court",
        "slabs",
      );
    }
    for (const room of rooms) {
      source = room.id;
      const unit = units.find((a) => a.room_ids.includes(room.id));
      const key = unit
        ? "unit"
        : r.room_types?.[room.id]?.use === "patio"
          ? "patio"
          : "hall";
      slab(
        cut(rings(room.rings)),
        shell.length ? 0 : -thickness,
        shell.length ? 0.018 : thickness + 0.018,
        key,
        "rooms",
        unit,
      );
    }
    stats.units = units.length;
    const apertures = [...byKind("door"), ...byKind("window")];
    const openings = apertures.map((o) => [point(o.start), point(o.end)]);
    for (const e of byKind("wall")) {
      source = e.id;
      // Unassigned interior walls must survive even on sites with a courtyard.
      const centre = mid(e.start, e.end);
      const site =
        shell.length &&
        !boundaries.has(e.id) &&
        yard.some((z) =>
          z.rings[0].some((a, j, ring) => {
            const b = ring[(j + 1) % ring.length];
            const dx = b[0] - a[0],
              dy = b[1] - a[1];
            const t = Math.max(
              0,
              Math.min(
                1,
                ((centre[0] - a[0]) * dx + (centre[1] - a[1]) * dy) /
                  (dx * dx + dy * dy || 1),
              ),
            );
            return (
              distance(centre, [a[0] + dx * t, a[1] + dy * t]) <=
              e.thickness * 0.8
            );
          }),
        );
      if (site && i.role === "typical") {
        stats.omittedSiteWalls++;
        continue;
      }
      const width = e.thickness * s;
      const runs = solidRuns(point(e.start), point(e.end), width, openings);
      if (runs.length) stats.walls++;
      for (const [a, b] of runs)
        bar(a, b, width, 0, site ? 1.05 : clear, "wall", "walls");
    }
    for (const e of byKind("column")) {
      source = e.id;
      slab([rings(e.rings)], 0, clear, "column", "columns");
      stats.columns++;
    }
    const links = new Map(
      (vertical?.matches ?? [])
        .filter((m) => m.instance === i.id)
        .map((m) => [m.element, m]),
    );
    for (const [j, e] of apertures.entries()) {
      source = e.id;
      const [a, b] = openings[j],
        len = distance(a, b),
        w = e.thickness * s;
      if (len < 0.18) continue;
      const at = (f) => [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f];
      const door = e.kind === "door";
      const link = links.get(e.id);
      if (link?.kind === "balcony" && !door && clear >= 2.5) {
        // Keep the plan jambs and front line fixed despite drawing offsets.
        const [left, right] = link.front.map(point);
        const [west, east] = a[0] < b[0] ? [a, b] : [b, a];
        const start = link.door_right ? west : east,
          end = link.door_right ? east : west;
        const along = (t) => [
          start[0] + (end[0] - start[0]) * t,
          start[1] + (end[1] - start[1]) * t,
        ];
        const split = 1 - link.door_ratio,
          join = along(split);
        const head = 2.5,
          sill = 0.9;
        const slabRing = [left, right, east, west, left];
        if (i.role !== "ground")
          slab([[slabRing]], -thickness, thickness, "concrete", "slabs");
        const guard = bar(left, right, 0.12, 0, link.height_m, "wall", "walls");
        Object.assign(guard.userData, { balcony: link });
        bar(left, right, 0.155, link.height_m, 0.035, "frame", "walls");
        for (const [p, q] of [
          [left, west],
          [right, east],
        ])
          bar(p, q, 0.1, 0, link.height_m, "wall", "walls");
        bar(a, b, w, head, clear - head, "wall", "lintels");
        bar(start, join, w, 0, sill, "wall", "walls");
        bar(start, join, 0.03, sill, head - sill, "glass", "windows");
        bar(join, end, 0.03, 0.04, head - 0.04, "glass", "windows");
        bar(start, join, 0.12, sill, 0.05, "frame", "windows");
        bar(join, end, 0.12, 0, 0.05, "frame", "windows");
        for (const t of [0.0, split / 2, split, 1]) {
          const low = t < split ? sill : 0;
          bar(
            along(t - 0.027 / len),
            along(t + 0.027 / len),
            0.11,
            low,
            head - low,
            "frame",
            "windows",
          );
        }
        for (const h of [1.9, head - 0.05])
          bar(a, b, 0.12, h, 0.05, "frame", "windows");
        stats.balconies++;
        stats.windows++;
        continue;
      }
      // Plan openings include rough jambs. Match only unambiguous families.
      const profiles = (vertical?.profiles || []).filter(
        (p) =>
          p.kind === e.kind &&
          (!link?.block || p.block === link.block) &&
          Math.abs(p.width_m - len) <= (door ? 0.035 : p.width_m * 0.23) &&
          i.role !== "basement" &&
          p.sill_m + p.height_m <= clear + 0.001,
      );
      const profile = profiles.length === 1 ? profiles[0] : null;
      const sill = door ? 0 : (profile?.sill_m ?? 0.85);
      const head = profile
        ? sill + profile.height_m
        : Math.min(door ? 2.1 : 2.25, clear - 0.06);
      if (profile) stats[door ? "matchedDoors" : "matchedWindows"]++;
      const category = door ? "doors" : "windows";
      stats[category]++;
      bar(a, b, w, head, clear - head, "wall", "lintels");
      if (!door) bar(a, b, w, 0, sill, "wall", "walls");
      const n = door ? 1 : Math.max(1, Math.ceil(len / 1.05));
      for (let k = 0; k <= n; k++) {
        const f = Math.max(0.025 / len, Math.min(1 - 0.025 / len, k / n));
        bar(
          at(f - 0.024 / len),
          at(f + 0.024 / len),
          door ? w + 0.014 : 0.095,
          sill,
          head - sill,
          "frame",
          category,
        );
      }
      const header = bar(
        a,
        b,
        door ? w + 0.014 : 0.1,
        head - 0.05,
        0.05,
        "frame",
        category,
      );
      if (profile)
        Object.assign(header.userData, {
          inferredProfile: profile.block,
          sill,
          head,
        });
      if (link?.kind === "window" && profile) {
        header.userData.facade = link;
        stats.linked++;
      }
      if (profile?.rail_m)
        bar(a, b, 0.1, sill + profile.rail_m - 0.03, 0.06, "frame", category);
      if (door) {
        const entrance = units.some((u) => u.entry_door_id === e.id);
        bar(
          at(0.05 / len),
          at(1 - 0.05 / len),
          0.045,
          0.025,
          head - 0.08,
          entrance ? "entry" : "wood",
          category,
        );
        bar(at(0.78), at(0.92), 0.105, 0.98, 0.028, "metal", category);
      } else {
        bar(a, b, w + 0.09, sill - 0.02, 0.055, "frame", category);
        bar(a, b, 0.026, sill + 0.035, head - sill - 0.085, "glass", category);
      }
    }
    for (const e of byKind("stair")) {
      source = e.id;
      const runs = e.rings.map((ring) => {
        let [a, b, c, d] = ring.map(point);
        if (distance(a, b) < distance(b, c)) [a, b, c, d] = [b, c, d, a];
        return { ends: [mid(a, d), mid(b, c)], width: distance(a, d) };
      });
      // Use opposite sides of the core for the first and return flights.
      // Where there is a transverse flight, orient it between their ends.
      if (runs.length === 3) [runs[1], runs[2]] = [runs[2], runs[1]];
      if (runs.length > 1) {
        const first = runs[0].ends;
        const ref = runs.length === 3 ? mid(...runs[1].ends) : point(e.start);
        if (distance(first[0], ref) < distance(first[1], ref)) first.reverse();
      }
      let prev;
      runs.forEach(({ ends, width }, k) => {
        if (prev && distance(prev, ends[1]) < distance(prev, ends[0]))
          ends.reverse();
        const [a, b] = ends,
          steps = Math.max(
            2,
            Math.round((e.tread_lines || rise / 0.18) / runs.length),
          );
        const at = (t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
        const dh = rise / runs.length;
        for (let j = 0; j < steps; j++)
          bar(
            at(j / steps),
            at((j + 1) / steps),
            width,
            k * dh + (j * dh) / steps - 0.055,
            dh / steps + 0.055,
            "step",
            "stairs",
          );
        if (prev) bar(prev, a, width, k * dh - 0.14, 0.14, "step", "stairs");
        prev = b;
        stats.flights++;
      });
    }
    if (index === stack.length - 1) {
      source = null;
      for (const poly of shell) {
        slab(cut(poly), clear, thickness, "roof", "roof");
        if (parapet) {
          const ring = poly[0];
          for (let j = 1; j < ring.length; j++) {
            bar(ring[j - 1], ring[j], 0.15, rise, parapet, "wall", "roof");
          }
        }
      }
    }
    floors.push({ group: floor, parts, name, y, rise, stats, units, assumed });
  }
  return { model, floors, mats };
}

export async function exportBuilding(model) {
  return new GLTFExporter().parseAsync(model, {
    binary: true,
    onlyVisible: true,
    trs: true,
  });
}

export function disposeBuilding(model, mats) {
  const shapes = new Set();
  model.traverse((o) => {
    if (o.geometry) shapes.add(o.geometry);
  });
  shapes.forEach((geo) => geo.dispose());
  Object.values(mats).forEach((m) => m.dispose());
}
