import React, { useState } from "react";
import { num } from "./details";
import { Shape } from "./recognition";
import { Check, X, Undo2 } from "lucide-react";
export const info = {
  symbol: ["مبلمان و تجهیزات", "#a22655"],
  stair: ["راه‌پله", "#ac2371"],
  shaft: ["چاهک احتمالی", "#884718"],
  column: ["ستون", "#293955"],
  room: ["فضای بسته", "#7839b4"],
  door: ["در", "#bb5900"],
  window: ["پنجره", "#1363d5"],
  wall: ["قطعه دیوار", "#008578"],
};
export const zonesFa = {
  seating: "نشیمن",
  entrance: "ورودی",
  circulation: "مسیر رفت‌وآمد",
  kitchen: "آشپزخانه",
  dining: "ناهارخوری",
};
const zoneColors = {
  seating: "#007d73",
  entrance: "#b44711",
  circulation: "#5754bc",
  kitchen: "#a23364",
  dining: "#205481",
};
export const symbolNames = {
  dining_table: "میز ناهارخوری",
  dining_chair: "صندلی ناهارخوری",
  cabinet_run: "ردیف کابینت",
  coffee_table: "میز جلو مبلی",
  side_table: "میز کنار مبل",
  bed: "تخت",
  toilet: "توالت",
  basin: "روشویی",
  shower: "دوش",
  bathtub: "وان",
  armchair: "مبل تک‌نفره",
  sofa: "کاناپه",
  sink: "سینک",
  stove: "اجاق",
  fridge: "یخچال",
};
export function ScalePreview({ region }) {
  const s = region.scale_estimate;
  if (!s || s.method === "review") return null;
  if (!s.metres_per_unit)
    return (
      <small>
        {s.method === "conflict"
          ? "شواهد مقیاس متناقض است"
          : "شواهد کافی برای مقیاس خودکار نیست"}
      </small>
    );
  return (
    <small className="scalePreview">
      مقیاس تخمینی · هر واحد {num(s.metres_per_unit * 1000)} میلی‌متر · امتیاز
      شواهد {num(s.score)} از ۱۰۰
      <br />
      {num(s.doors)} در · {num(s.walls)} دیوار · {num(s.dimensions)}{" "}
      اندازه‌گذاری
      {s.header_conflict && (
        <strong className="warning"> · با واحد فایل متفاوت است</strong>
      )}
    </small>
  );
}
export const uses = {
  vestibule: "فضای تقسیم",
  bedroom: "اتاق خواب",
  toilet: "سرویس بهداشتی",
  bathroom: "حمام",
  living: "نشیمن",
  stairs: "راه‌پله",
  kitchen: "آشپزخانه",
  patio: "پاسیو",
  balcony: "تراس",
  storage: "انباری",
  unknown: "کاربری نامشخص",
};
const evidence = {
  tufted_seat: "تکرار دوخت روی نشیمن و لبه‌های منحنی",
  sectional_seat: "چیدمان چندبخشی نشیمن با گوشهٔ منحنی",
  between_seats: "صفحهٔ مستطیلی میان نشیمن‌های روبه‌رو",
  beside_seat: "صفحهٔ کوچک مربعی کنار مبل · احتمالی",
  burner_array: "چهار شعلهٔ دایره‌ای روی صفحه",
  double_bowl: "دو لگن با خروجی آب مجزا",
  oval_drain: "کاسهٔ بیضی با خروجی آب",
  paired_pillows: "دو بالش کنار هم در بالای تخت",
  appliance_run: "ردیف یونیت‌های هم‌راستا کنار سینک یا اجاق",
  aligned_drawing: "انتقال از پلان مبلمان با تطبیق درها و خطوط نقشه",
  stroke_template: "تطبیق هندسهٔ بلوک با نمونهٔ شناخته‌شده",
  group_template: "تطبیق مجموعهٔ خطوط و قوس‌ها با نمونهٔ شناخته‌شده",
  symbol_name: "نام بلوک، نیازمند بررسی هندسه",
  merged_overlap: "هم‌پوشانی قطعات هم‌محور حذف شده است",
  framed_core: "مستطیل محصور بین دو دیوارهٔ روبه‌رو",
  near_flights: "در مجاورت ردیف پله‌ها",
  regular_treads: "خطوط موازی هم‌اندازه با فاصلهٔ منظم",
  circulation: "این فضا شامل راه‌پله یا چاهک احتمالی است",
  closed_faces: "مرز بسته بر اساس لبهٔ داخلی دیوارها",
  opening_boundary: "در یا پنجره بخشی از مرز فضاست",
  paired_jambs: "دو چارچوب هم‌اندازه",
  radial_leaf: "انطباق لنگه با شعاع بازشو",
  swing_fits_opening: "انطباق مجموع شعاع‌ها با دهانه",
  wall_contact: "اتصال به راستای دیوار",
  three_rails: "سه خط هم‌طول با فاصله یکسان",
  wall_both_sides: "امتداد دیوار در هر دو سمت",
  parallel_overlap: "دو لبهٔ موازی با هم‌پوشانی",
  jamb_depth_pattern: "ضخامت سازگار با عمق چارچوب‌ها",
  wall_layer: "نام لایهٔ دیوار",
  structural_column: "ستون سازه‌ای در امتداد دیوار",
  anchored_pier: "پایهٔ کوتاه دیوار",
  continuous_face_bridge: "اتصال وجه پیوستهٔ دیوار",
  cross_layer_pair: "دو لبهٔ دیوار در لایه‌های متفاوت",
  concentric_arcs: "دو کمان هم‌مرکز (دیوار منحنی)",
  loose_swing_arc: "کمان بازشو خارج از بلوک",
  four_rails: "چهار خط هم‌طول (پنجره دوجداره)",
  two_rails: "دو خط پنجره در لایهٔ پنجره",
  window_layer: "نام لایهٔ پنجره",
  text_label: "برچسب متنی داخل فضا",
  virtual_boundary: "مرز فرضی بسته شده توسط کاربر",
};
const state = {
  accepted: "تأیید شده",
  rejected: "رد شده",
  pending: "نیازمند بررسی",
};
export function Counts({ items }) {
  return (
    <div className="countBar">
      {Object.entries(info).map(([key, [name, color]]) => (
        <span key={key} style={{ color }}>
          {num(items.filter((o) => o.kind === key).length)} {name}
        </span>
      ))}
    </div>
  );
}
export function Inspect({
  initialChoice,
  region,
  model,
  doc,
  report,
  save,
  busy,
  error,
}) {
  const [choice, C] = useState(initialChoice || null),
    [filter, F] = useState(""),
    [showUnits, setUnits] = useState(false),
    [zoning, setZoning] = useState(false),
    [zoneId, setZoneId] = useState(null),
    [furnish, setFurnish] = useState(false),
    [outline, setOutline] = useState(false),
    [open, setOpen] = useState(false),
    [levels, setLevels] = useState(false),
    [links, setLinks] = useState(false),
    [gapIdx, G] = useState(null);
  const floor = report.hierarchy?.floors.find((f) => f.plan_id === region.id);
  const apartments = floor?.apartments || [];
  const unitColor = (i) => ["#087669", "#3657ba", "#af3966", "#6741a1"][i % 4];
  const unitIndex = (id) =>
    apartments.findIndex(
      (u) => u.room_ids.includes(id) || u.entry_door_id === id,
    );
  const functionalZones = region.functional_zones || [];
  const currentZone = functionalZones.find((z) => z.id === zoneId);
  const all = region.elements || [];
  const gaps = region.missing_boundaries || [];
  const items = all.filter((o) => !filter || o.kind === filter);
  const obj =
    gapIdx === null ? items.find((o) => o.id === choice) || items[0] : null;
  const activeGap = gapIdx !== null ? gaps[gapIdx] : null;
  const scale =
    region.review?.metres_per_unit ?? region.scale_estimate?.metres_per_unit;
  const units = (v) =>
    scale ? num(v * scale) + " متر" : num(v) + " واحد نقشه";
  const select = (o) => {
    G(null);
    C(o.id);
  };
  const factor = doc?.units === "m" ? report.declared_metres_per_unit || 1 : 1;
  const types = region.room_types || {};
  const furniture = report.regions.find(
    (r) => r.furniture_alignment?.target === region.id,
  );
  const symbols = all.filter((o) => o.kind === "symbol");
  const label = (o) =>
    o.kind === "symbol"
      ? symbolNames[o.symbol_type]
      : o.kind === "room"
        ? o.label ||
          (types[o.id]?.use &&
            types[o.id].use !== "unknown" &&
            uses[types[o.id].use]) ||
          "فضای " + num(all.filter((e) => e.kind === "room").indexOf(o) + 1)
        : o.block || o.id;
  const zones = region.open_spaces || [];
  const paired = (report.floor_matches || []).filter(
    (m) => m.source === region.id || m.target === region.id,
  );
  const matches = paired.flatMap((m) =>
    m.pairs.map((pair) => ({
      id: pair[m.source === region.id ? "source" : "target"],
      other: pair[m.source === region.id ? "target" : "source"],
      plan: m.source === region.id ? m.target : m.source,
    })),
  );
  const matched = new Set(matches.map((p) => p.id));
  const draw = (rings) =>
    rings
      .map((r) => "M" + r.map(([x, y]) => x + "," + -y).join("L") + "Z")
      .join(" ");
  const graph = region.room_graph;
  const shell = region.envelope;
  const nodes = new Map(graph?.nodes.map((n) => [n.id, n]));
  const lookup = new Map(all.map((e) => [e.id, e]));
  const related =
    graph?.edges.filter((e) =>
      [e.source, e.target, e.door_id].includes(obj?.id),
    ) || [];
  const roomName = (id) => (lookup.has(id) ? label(lookup.get(id)) : "سمت باز");
  const jump = (id) => {
    F("");
    select(lookup.get(id));
  };
  return (
    <>
      <div className="regionView">
        <Shape
          region={region}
          model={model}
          factor={factor}
          interactive
          target={activeGap || obj}
        >
          {[...items.filter((o) => o !== obj), ...(obj ? [obj] : [])].map(
            (o) => {
              const color =
                o.decision === "rejected" ? "#8d9298" : info[o.kind][1];
              if (o.kind === "symbol")
                return (
                  <g
                    key={o.id}
                    className="candidate symbolMark"
                    onClick={() => select(o)}
                    style={{ cursor: "pointer" }}
                  >
                    <title>
                      {label(o)} · {o.id}
                    </title>
                    <path
                      d={draw(o.rings)}
                      stroke={color}
                      strokeWidth={o === obj ? 2 : 1}
                      fill={color}
                      fillOpacity={o === obj ? 0.2 : 0.06}
                      vectorEffect="non-scaling-stroke"
                    />
                    <path
                      d={o.paths
                        .map(
                          (path) =>
                            "M" + path.map(([x, y]) => x + "," + -y).join("L"),
                        )
                        .join(" ")}
                      fill="none"
                      stroke={color}
                      strokeWidth="1"
                      vectorEffect="non-scaling-stroke"
                    />
                  </g>
                );
              if (o.rings)
                return (
                  <path
                    className="candidate"
                    key={o.id}
                    d={o.rings
                      .map(
                        (r) =>
                          "M" + r.map(([x, y]) => x + "," + -y).join("L") + "Z",
                      )
                      .join(" ")}
                    fillRule="evenodd"
                    fill={color}
                    fillOpacity={
                      o.kind === "column" ? 0.75 : o === obj ? 0.32 : 0.12
                    }
                    stroke={color}
                    strokeWidth={o === obj ? 3 : 1}
                    strokeDasharray={
                      o.decision === "rejected" ? "3 3" : undefined
                    }
                    vectorEffect="non-scaling-stroke"
                    onClick={() => select(o)}
                  >
                    <title>
                      {info[o.kind][0]} · {label(o)}
                    </title>
                  </path>
                );
              const path =
                "M" +
                o.start[0] +
                "," +
                -o.start[1] +
                "L" +
                o.end[0] +
                "," +
                -o.end[1];
              return (
                <g
                  key={o.id}
                  className="candidate"
                  onClick={() => select(o)}
                  stroke={color}
                  opacity={o === obj ? 1 : 0.7}
                >
                  <title>{info[o.kind][0] + " " + o.id}</title>
                  {o.swings?.map((pts, i) => (
                    <polygon
                      key={i}
                      points={pts.map(([x, y]) => x + "," + -y).join(" ")}
                      fill={color}
                      fillOpacity=".18"
                      strokeWidth={1.5}
                      vectorEffect="non-scaling-stroke"
                    />
                  ))}
                  {o === obj && (
                    <path
                      d={path}
                      stroke="#25263b"
                      strokeWidth="9"
                      strokeLinecap="round"
                      vectorEffect="non-scaling-stroke"
                    />
                  )}
                  <path
                    d={path}
                    strokeWidth={o === obj ? 5 : 3}
                    strokeDasharray={
                      o.decision === "rejected" ? "3 3" : undefined
                    }
                    strokeLinecap="round"
                    vectorEffect="non-scaling-stroke"
                  />
                  <path
                    d={path}
                    stroke="transparent"
                    strokeWidth="10"
                    vectorEffect="non-scaling-stroke"
                  />
                </g>
              );
            },
          )}
          {obj?.boundary_alerts?.map((g, i) => (
            <line
              key={"core-" + i}
              x1={g.start[0]}
              y1={-g.start[1]}
              x2={g.end[0]}
              y2={-g.end[1]}
              stroke="#b3261e"
              strokeDasharray="3 3"
              strokeWidth="2"
              vectorEffect="non-scaling-stroke"
            />
          ))}
          {gaps.map((g, i) =>
            g.kind === "gap" ? (
              <line
                key={"gap-" + i}
                className="candidate"
                x1={g.start[0]}
                y1={-g.start[1]}
                x2={g.end[0]}
                y2={-g.end[1]}
                stroke="#d93025"
                strokeWidth={gapIdx === i ? 6 : 3}
                strokeDasharray="6 4"
                strokeLinecap="round"
                vectorEffect="non-scaling-stroke"
                onClick={() => G(i)}
              >
                <title>{"شکاف مرزی " + units(g.span)}</title>
              </line>
            ) : (
              <circle
                key={"open-" + i}
                cx={g.point[0]}
                cy={-g.point[1]}
                r={scale ? 0.12 / scale : 6}
                fill="#d93025"
                fillOpacity="0.65"
                onClick={() => G(i)}
              >
                <title>انتهای باز دیوار</title>
              </circle>
            ),
          )}
          {outline &&
            shell?.components.map((part, index) => (
              <path
                key={"shell" + index}
                className="shellPath"
                pointerEvents="none"
                d={part.rings
                  .map(
                    (r) =>
                      "M" + r.map(([x, y]) => x + "," + -y).join("L") + "Z",
                  )
                  .join(" ")}
                fill="#007467"
                fillOpacity=".07"
                fillRule="evenodd"
                stroke="#004f4a"
                strokeWidth="3"
                strokeDasharray={shell.state === "partial" ? "8 4" : undefined}
                vectorEffect="non-scaling-stroke"
              />
            ))}
          {links &&
            graph?.edges.map((e) => {
              const pts = [nodes.get(e.source).point, e.point];
              if (nodes.has(e.target)) pts.push(nodes.get(e.target).point);
              return (
                <polyline
                  className="graphLink"
                  key={e.door_id}
                  points={pts.map(([x, y]) => x + "," + -y).join(" ")}
                  stroke={e.kind === "open_side" ? "#b45309" : "#1643b7"}
                  fill="none"
                  strokeWidth={related.includes(e) ? 4 : 2}
                  strokeDasharray={e.kind === "open_side" ? "4 3" : undefined}
                  style={{ cursor: "pointer" }}
                  vectorEffect="non-scaling-stroke"
                  onClick={() => jump(e.door_id)}
                >
                  <title>
                    {roomName(e.source) + " ↔ " + roomName(e.target)}
                  </title>
                </polyline>
              );
            })}
          {links &&
            graph?.nodes.map((n) => (
              <circle
                key={n.id}
                cx={n.point[0]}
                cy={-n.point[1]}
                r={
                  Math.max(
                    region.bounds[2] - region.bounds[0],
                    region.bounds[3] - region.bounds[1],
                  ) * 0.004
                }
                stroke="white"
                strokeWidth="1.5"
                vectorEffect="non-scaling-stroke"
                fill={n.role === "outdoor" ? "#007467" : "#1643b7"}
                style={{ cursor: "pointer" }}
                onClick={() => jump(n.id)}
              >
                <title>{roomName(n.id)}</title>
              </circle>
            ))}
          {open &&
            zones.map((zone) => (
              <g className="openZone" key={zone.id} pointerEvents="none">
                <path
                  d={draw(zone.rings)}
                  fillRule="evenodd"
                  fill="#009787"
                  fillOpacity=".17"
                  stroke="#006e67"
                  strokeWidth="2"
                  vectorEffect="non-scaling-stroke"
                />
                {zone.ramp && (
                  <path
                    d={draw(zone.ramp.rings)}
                    fillRule="evenodd"
                    fill="#ffb426"
                    fillOpacity=".47"
                    stroke="#985100"
                    strokeWidth="2"
                    vectorEffect="non-scaling-stroke"
                  />
                )}
                {zone.cars.map((c) => (
                  <path
                    key={c.handle}
                    d={draw([c.ring])}
                    fill="#2055ae"
                    fillOpacity=".42"
                    stroke="#11388a"
                    strokeWidth="2"
                    vectorEffect="non-scaling-stroke"
                  />
                ))}
                <path
                  d={draw([zone.threshold])}
                  fill="none"
                  stroke="#b72a56"
                  strokeWidth="5"
                  strokeDasharray="6 3"
                  vectorEffect="non-scaling-stroke"
                />
              </g>
            ))}
          {levels &&
            [...matched].map((id) => (
              <path
                key={id}
                className="floorMatch"
                d={draw(lookup.get(id).rings)}
                fill="#2165cf"
                fillOpacity=".28"
                stroke="#003886"
                strokeWidth={obj?.id === id ? 4 : 2}
                vectorEffect="non-scaling-stroke"
                style={{ cursor: "pointer" }}
                onClick={() => jump(id)}
              >
                <title>
                  {info[lookup.get(id).kind][0]} · {id}
                </title>
              </path>
            ))}
          {showUnits && floor && (
            <g pointerEvents="none">
              {all
                .filter((o) => o.kind === "room" && o.decision !== "rejected")
                .map((o) => {
                  const i = unitIndex(o.id);
                  const common = floor.common_room_ids.includes(o.id);
                  const color =
                    i >= 0 ? unitColor(i) : common ? "#bc6306" : "#708090";
                  return (
                    <path
                      className="unitRoom"
                      key={o.id}
                      d={draw(o.rings)}
                      fill={color}
                      fillOpacity={i >= 0 || common ? 0.29 : 0.06}
                      fillRule="evenodd"
                      stroke={color}
                      vectorEffect="non-scaling-stroke"
                      strokeWidth={2}
                      strokeDasharray={i < 0 && !common ? "4 3" : undefined}
                    />
                  );
                })}
              {apartments.map((u, i) => {
                const door = lookup.get(u.entry_door_id);
                return (
                  <line
                    className="unitEntrance"
                    key={u.id}
                    x1={door.start[0]}
                    y1={-door.start[1]}
                    x2={door.end[0]}
                    y2={-door.end[1]}
                    stroke="#d12642"
                    strokeLinecap="round"
                    strokeWidth={7}
                    vectorEffect="non-scaling-stroke"
                  />
                );
              })}
            </g>
          )}
          {zoning &&
            functionalZones.map((z, i) => (
              <g key={z.id} className="functionalZone" pointerEvents="none">
                <path
                  d={draw(z.rings)}
                  fillRule="evenodd"
                  fill={zoneColors[z.use]}
                  fillOpacity={currentZone === z ? 0.46 : 0.21}
                  stroke={zoneColors[z.use]}
                  vectorEffect="non-scaling-stroke"
                  strokeWidth={currentZone === z ? 3 : 1.5}
                />
                <text
                  x={z.point[0]}
                  y={-z.point[1]}
                  fontSize={
                    Math.max(
                      region.bounds[2] - region.bounds[0],
                      region.bounds[3] - region.bounds[1],
                    ) * 0.008
                  }
                  textAnchor="middle"
                  dominantBaseline="middle"
                  fill={zoneColors[z.use]}
                  stroke="white"
                  strokeWidth="5"
                  style={{ paintOrder: "stroke", fontWeight: 800 }}
                >
                  {num(i + 1)}
                </text>
              </g>
            ))}
          {furnish &&
            graph?.nodes.map((n) => (
              <text
                className="roomUse"
                key={n.id}
                x={n.point[0]}
                y={-n.point[1]}
                textAnchor="middle"
                fontSize={
                  Math.max(
                    region.bounds[2] - region.bounds[0],
                    region.bounds[3] - region.bounds[1],
                  ) * 0.007
                }
                fill="#372350"
                stroke="white"
                strokeWidth="4"
                style={{ paintOrder: "stroke", cursor: "pointer" }}
                onClick={() => jump(n.id)}
              >
                {types[n.id]?.use === "unknown" ? "؟" : uses[types[n.id]?.use]}
              </text>
            ))}
        </Shape>
        {graph && (
          <div className="countBar">
            {floor && (
              <label>
                <input
                  type="checkbox"
                  checked={showUnits}
                  onChange={(e) => setUnits(e.target.checked)}
                />{" "}
                واحدهای مسکونی
              </label>
            )}
            {functionalZones.length > 0 && (
              <label>
                <input
                  type="checkbox"
                  checked={zoning}
                  onChange={(e) => {
                    setZoning(e.target.checked);
                    setZoneId(null);
                  }}
                />{" "}
                پهنه‌های عملکردی
              </label>
            )}
            <label>
              <input
                type="checkbox"
                checked={furnish}
                onChange={(e) => setFurnish(e.target.checked)}
              />{" "}
              کاربری فضاها
            </label>
            <label>
              <input
                type="checkbox"
                checked={open}
                onChange={(e) => setOpen(e.target.checked)}
              />{" "}
              فضای باز
            </label>
            <label>
              <input
                type="checkbox"
                checked={levels}
                onChange={(e) => setLevels(e.target.checked)}
              />{" "}
              تطبیق طبقات
            </label>
            <label>
              <input
                type="checkbox"
                checked={outline}
                onChange={(e) => setOutline(e.target.checked)}
              />{" "}
              مرز بیرونی
            </label>
            <label>
              <input
                type="checkbox"
                checked={links}
                onChange={(e) => setLinks(e.target.checked)}
              />{" "}
              ارتباط فضاها
            </label>
          </div>
        )}
        {open && !zones.length && (
          <small>شواهد کافی برای تشخیص فضای باز وجود ندارد.</small>
        )}
        {open &&
          zones.map((z) => (
            <small key={z.id}>
              {z.kind === "parking_candidate"
                ? "محدودهٔ باز با شواهد پارکینگ"
                : "فضای باز با کاربری نامشخص"}{" "}
              ·{" "}
              {scale
                ? num(z.area * scale ** 2) + " متر مربع"
                : num(z.area) + " واحد مربع نقشه"}{" "}
              · {num(z.door_ids.length)} در مجاور
              {z.cars.length > 0 && (
                <> · {num(z.cars.length)} نماد خودرو (آبی)</>
              )}
              {z.ramp && (
                <>
                  {" "}
                  · رمپ احتمالی (زرد) <bdi>{z.ramp.note.text}</bdi>
                </>
              )}
              <br />
              مرز ورودی احتمالی با خط‌چین مشخص شده است. مساحت پیشنهادی در متراژ
              اتاق‌ها لحاظ نمی‌شود.
            </small>
          ))}
        {levels && (
          <small>
            {num(matched.size)} عنصر متناظر در {num(paired.length)} پلان دیگر ·
            برای مشاهدهٔ شناسه‌ها روی شکل آبی کلیک کنید. تطبیق هندسی به معنی
            ارتباط قطعی بین طبقات نیست.
          </small>
        )}
        {links && graph && (
          <small>
            {num(graph.edges.filter((e) => e.kind === "between_rooms").length)}{" "}
            ارتباط از طریق در · {num(graph.terminals.length)} در رو به محدودهٔ
            باز · {num(graph.unresolved_doors.length)} نامشخص
            <br />
            خط‌ها فقط ارتباط را نشان می‌دهند. خط‌چین نارنجی به معنی خروج قطعی از
            ساختمان نیست.
          </small>
        )}
        {outline && shell && (
          <small>
            {shell.state === "insufficient" ? (
              "شواهد کافی برای تشخیص مرز وجود ندارد."
            ) : (
              <>
                {shell.state === "partial" ? "مرز ناقص" : "مرز پیشنهادی"} ·{" "}
                {num(shell.components.length)} بخش · مساحت{" "}
                {scale
                  ? num(shell.area * scale ** 2) + " متر مربع"
                  : num(shell.area) + " واحد مربع نقشه"}{" "}
                · محیط بیرونی {units(shell.perimeter)}
                {shell.has_gaps && " · شکاف‌های پلان نیاز به بررسی دارند."}
              </>
            )}
          </small>
        )}
        {furnish && (
          <small>
            {num(
              Object.values(types).filter((t) => t.use !== "unknown").length,
            )}{" "}
            کاربری پیشنهادی ·{" "}
            {num(symbols.filter((o) => o.decision !== "rejected").length)} نماد
            {furniture && (
              <>
                {" "}
                · تطبیق با <bdi>{furniture.title}</bdi> بر اساس{" "}
                {num(furniture.furniture_alignment.doors)} در و{" "}
                {num(furniture.furniture_alignment.matched_lines)} خط
              </>
            )}
          </small>
        )}
        {zoning && functionalZones.length > 0 && (
          <>
            <div className="countBar zoneLegend">
              {functionalZones.map((z, i) => (
                <button
                  key={z.id}
                  aria-pressed={z === currentZone}
                  style={{
                    color: zoneColors[z.use],
                    borderBottom: "2px solid currentColor",
                  }}
                  onClick={() => {
                    setZoneId(z === currentZone ? null : z.id);
                    jump(z.room_id);
                  }}
                >
                  {num(i + 1)} · {zonesFa[z.use]} · {num(z.estimated_area_m2)}{" "}
                  متر مربع
                </button>
              ))}
            </div>
            <small>
              پهنه‌ها تخمینی و بخشی از مساحت اتاق هستند. بخش‌های بدون شواهد کافی
              رنگ نشده‌اند.
            </small>
            {currentZone && (
              <small className="zoneEvidence">
                {
                  {
                    stair_door: "درِ متصل به راه‌پله",
                    door_routes: "مسیر پیشنهادی میان درها",
                    table_and_seats: "چیدمان میز و صندلی یا مبل",
                    appliance_cluster: "تجمع تجهیزات آشپزخانه",
                  }[currentZone.evidence]
                }{" "}
                · <bdi>{currentZone.source_ids.join(", ")}</bdi>
              </small>
            )}
          </>
        )}
        {showUnits && floor && (
          <div className="unitLegend">
            <small>
              <b style={{ color: "#bc6306" }}>
                مشاعات احتمالی · {num(floor.common_room_ids.length)}
              </b>{" "}
              · بدون تخصیص · {num(floor.unassigned_room_ids.length)} فضا
            </small>
            {!apartments.length && (
              <small> · شواهد کافی برای تشخیص واحد وجود ندارد.</small>
            )}
            {apartments.map((u, i) => {
              const links = report.hierarchy.layout_matches.filter(
                (m) => m.source === u.id || m.target === u.id,
              );
              return (
                <div key={u.id} className="countBar">
                  <button
                    style={{ color: unitColor(i) }}
                    onClick={() => jump(u.entry_room_id)}
                  >
                    واحد پیشنهادی {num(i + 1)} · {num(u.room_ids.length)} فضا
                    {u.estimated_area_m2 != null &&
                      " · جمع مساحت تخمینی " +
                        num(u.estimated_area_m2) +
                        " متر مربع"}
                  </button>
                  <button
                    style={{ color: "#b12642" }}
                    onClick={() => jump(u.entry_door_id)}
                  >
                    ورودی <bdi>{u.entry_door_id}</bdi>
                  </button>
                  {links.length > 0 && (
                    <small>
                      هم‌پوشانی با پلان مشابه ·{" "}
                      {links.map((m) => num(m.overlap * 100) + "٪").join("، ")}
                    </small>
                  )}
                </div>
              );
            })}
          </div>
        )}
        <Counts items={all} />
        {all.some((o) => o.boundary_alerts?.length) && (
          <small>
            {num(all.reduce((n, o) => n + (o.boundary_alerts?.length || 0), 0))}{" "}
            شکاف داخل محدودهٔ چاهک جداگانه ثبت شده است. برای مشاهده، چاهک را
            انتخاب کنید.
          </small>
        )}
        {gaps.length > 0 && (
          <small style={{ color: "#b3261e" }}>
            {num(gaps.filter((g) => g.kind === "gap").length)} شکاف مرزی و{" "}
            {num(gaps.filter((g) => g.kind === "open_end").length)} انتهای باز
            شناسایی شد (خط‌چین قرمز). روی شکاف کلیک کنید تا مرز فرضی ببندید.
          </small>
        )}
        <small>
          رنگ‌ها پیشنهادهای هندسی‌اند. روی هر مورد کلیک کنید تا شواهد آن را
          ببینید. هم‌پوشانی دیوارهای هم‌محور با ضخامت یکسان فقط یک بار محاسبه
          می‌شود.
        </small>
      </div>
      <div className="calibrate inspect">
        <strong>بررسی عناصر</strong>
        <ScalePreview region={region} />
        <select
          aria-label="نوع عنصر"
          value={filter}
          onChange={(e) => {
            F(e.target.value);
            C(null);
          }}
        >
          <option value="">همهٔ عناصر</option>
          {Object.entries(info).map(([k, [name]]) => (
            <option key={k} value={k}>
              {name}
            </option>
          ))}
        </select>
        {activeGap ? (
          <>
            <div className="objectName">
              <b style={{ color: "#d93025" }}>
                {activeGap.kind === "gap" ? "شکاف مرزی" : "انتهای باز دیوار"}
              </b>
              <button onClick={() => G(null)}>بازگشت</button>
            </div>
            {activeGap.kind === "gap" && (
              <>
                <div className="pair">
                  <span>فاصلهٔ شکاف</span>
                  {units(activeGap.span)}
                </div>
                <small>
                  عناصر دو سر شکاف <bdi>{activeGap.element_ids.join(", ")}</bdi>
                </small>
                <div className="decisions">
                  <button
                    disabled={busy}
                    onClick={() => {
                      save({ id: region.id, close_gap: gapIdx });
                      G(null);
                    }}
                  >
                    <Check size={15} />
                    بستن مرز فرضی
                  </button>
                </div>
              </>
            )}
            {error && <p role="alert">{error}</p>}
          </>
        ) : obj ? (
          <>
            <div className="objectName">
              <b style={{ color: info[obj.kind][1] }}>
                {["room", "symbol"].includes(obj.kind)
                  ? label(obj)
                  : info[obj.kind][0]}{" "}
                <bdi>{obj.kind === "room" ? "" : obj.block || obj.id}</bdi>
              </b>
              <small>{state[obj.decision]}</small>
              {unitIndex(obj.id) >= 0 && (
                <small>
                  واحد پیشنهادی {num(unitIndex(obj.id) + 1)}{" "}
                  {obj.kind === "door" && " · ورودی"}
                </small>
              )}
              {floor?.common_room_ids.includes(obj.id) && (
                <small>راه‌پلهٔ مشترک احتمالی</small>
              )}
              {obj.confidence && !obj.virtual && (
                <small>
                  امتیاز شواهد هندسی · {num(obj.confidence.score)} از ۱۰۰
                </small>
              )}
            </div>
            {obj.kind === "symbol" && (
              <>
                <small>
                  نمای منبع{" "}
                  <bdi>
                    {
                      report.regions.find((v) => v.id === obj.source_region)
                        ?.title
                    }
                  </bdi>
                </small>
                {obj.room_id && (
                  <button onClick={() => jump(obj.room_id)}>
                    مشاهدهٔ فضا · {roomName(obj.room_id)}
                  </button>
                )}
              </>
            )}
            {types[obj.id] && (
              <div className="roomClassification">
                <strong>کاربری پیشنهادی · {uses[types[obj.id].use]}</strong>
                {types[obj.id].score > 0 && (
                  <small>
                    امتیاز شواهد کاربری · {num(types[obj.id].score)} از ۱۰۰
                  </small>
                )}
                {types[obj.id].context && (
                  <small>
                    {
                      {
                        floor: "شباهت هندسه و بازشوها با طبقهٔ دیگر",
                        parking:
                          "احتمال ضعیف · اتاق‌های بدون پنجره کنار پارکینگ",
                        adjacency: "ارتباط مستقیم با چند اتاق",
                        disagreement: "اختلاف کاربری بین طبقات",
                      }[types[obj.id].context.method]
                    }
                  </small>
                )}
                {types[obj.id].status === "conflict" && (
                  <small>شواهد متناقض است</small>
                )}
                {types[obj.id].text_handles.length > 0 && (
                  <small>برچسب متنی نقشه</small>
                )}
                {types[obj.id].stair_ids.length > 0 && (
                  <small>هم‌پوشانی با پله</small>
                )}
                <div className="countBar">
                  {types[obj.id].symbol_ids.map((id) => (
                    <button key={id} onClick={() => jump(id)}>
                      {label(lookup.get(id))}
                    </button>
                  ))}
                </div>
              </div>
            )}
            {nodes.has(obj.id) && (
              <small>
                {
                  {
                    enclosed: "فضای محصور",
                    outdoor: "فضای باز بر اساس برچسب نقشه",
                    circulation: "فضای رفت‌وآمد",
                  }[nodes.get(obj.id).role]
                }
              </small>
            )}
            {related.length > 0 && (
              <div className="objectList">
                {related.map((e) => (
                  <button
                    key={e.door_id}
                    onClick={() =>
                      jump(obj.kind === "room" ? e.door_id : e.source)
                    }
                  >
                    {roomName(e.source)} ↔ {roomName(e.target)} ·{" "}
                    <bdi>{e.door_id}</bdi>
                  </button>
                ))}
              </div>
            )}
            {obj.kind === "door" &&
              graph?.unresolved_doors.includes(obj.id) && (
                <small>ارتباط دو طرف در نامشخص است.</small>
              )}
            {levels &&
              matches
                .filter((m) => m.id === obj.id)
                .map((m) => (
                  <small key={m.other}>
                    تطبیق با{" "}
                    <bdi>
                      {report.regions.find((r) => r.id === m.plan)?.title} ·{" "}
                      {m.other}
                    </bdi>
                  </small>
                ))}
            {obj.kind === "stair" && (
              <small>
                تعداد بازوهای شناسایی‌شده {num(obj.flight_count)} · خطوط کف پله{" "}
                {num(obj.tread_lines)}
              </small>
            )}
            {obj.kind === "shaft" && (
              <small>
                نوع چاهک تأیید نشده است. با رد این مورد، شکاف‌های آن به فهرست
                اصلی برمی‌گردند.
              </small>
            )}
            {obj.kind === "room" ? (
              <>
                <div className="pair">
                  <span>مساحت تقریبی</span>
                  {scale
                    ? num(obj.area * scale * scale) + " متر مربع"
                    : num(obj.area) + " واحد مربع نقشه"}
                </div>
                <div className="pair">
                  <span>محیط</span>
                  {units(obj.perimeter)}
                </div>
                <small className="warning">
                  فضای بسته لزوماً یک اتاق نیست. مرزها و بازشوها را بررسی کنید.
                </small>
                <small>
                  عناصر مرزی <bdi>{obj.boundary_ids.join(", ")}</bdi>
                </small>
              </>
            ) : (
              <>
                <div className="pair">
                  <span>
                    {obj.kind === "wall"
                      ? "طول دیوار"
                      : obj.rings
                        ? "طول محدوده"
                        : "عرض هندسی"}
                  </span>
                  {units(obj.span)}
                </div>
                <div className="pair">
                  <span>
                    {obj.kind === "door"
                      ? "عمق چارچوب"
                      : obj.rings
                        ? "عرض محدوده"
                        : "ضخامت"}
                  </span>
                  {units(obj.thickness)}
                </div>
                {obj.connected_ids && (
                  <small>
                    عناصر متصل <bdi>{obj.connected_ids.join(", ") || "—"}</bdi>
                  </small>
                )}
              </>
            )}
            {!scale && (
              <small className="warning">مقیاس این پلان تأیید نشده است.</small>
            )}
            <ul>
              {obj.matches && (
                <li>
                  نماد هم‌شکل در این نقشه با احتساب این مورد «
                  {num(obj.matches.in_drawing)}»
                  <br />
                  بررسی‌ها در همهٔ نقشه‌ها — {num(
                    obj.matches.accepted,
                  )} تأیید، {num(obj.matches.rejected)} رد
                  {obj.matches.accepted > 0 && obj.matches.rejected > 0 && (
                    <strong> — نظرها متفاوت است</strong>
                  )}
                </li>
              )}
              {obj.evidence.map((k) => (
                <li key={k}>{evidence[k] || k}</li>
              ))}
            </ul>
            <small>
              شناسه‌های نقشه <bdi>{obj.handles.join(", ")}</bdi>
            </small>
            <div className="decisions">
              {["accepted", "rejected", "pending"].map((d) => (
                <button
                  key={d}
                  disabled={busy || obj.decision === d}
                  onClick={() =>
                    save({ id: region.id, element_id: obj.id, decision: d })
                  }
                >
                  {d === "accepted" ? (
                    <>
                      <Check size={15} />
                      تأیید
                    </>
                  ) : d === "rejected" ? (
                    <>
                      <X size={15} />
                      رد
                    </>
                  ) : (
                    <Undo2 size={16} aria-label="بازنشانی" />
                  )}
                </button>
              ))}
            </div>
            {error && <p role="alert">{error}</p>}
            <div className="objectList">
              {items.map((o) => (
                <button
                  className={obj === o ? "picked" : ""}
                  key={o.id}
                  onClick={() => select(o)}
                >
                  <bdi>{o.kind === "room" ? label(o) : o.id}</bdi>
                  {o.kind === "room"
                    ? ""
                    : o.kind === "symbol"
                      ? label(o)
                      : info[o.kind][0]}{" "}
                  {o.decision === "accepted"
                    ? "✓"
                    : o.decision === "rejected"
                      ? "×"
                      : ""}
                </button>
              ))}
            </div>
          </>
        ) : (
          <p>
            {filter === "room" && region.room_state !== "ready"
              ? {
                  limited: "حجم پلان از حد پردازش بیشتر است.",
                  not_plan: "این نما به عنوان پلان ثبت نشده است.",
                }[region.room_state] || "تحلیل فضا کامل نشد."
              : "شواهد کافی برای این نوع عنصر پیدا نشد."}
          </p>
        )}
      </div>
    </>
  );
}
