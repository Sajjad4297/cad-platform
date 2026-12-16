import React, { useState } from "react";
import { num } from "./details";
import { Shape } from "./recognition";
import { Check, X, Undo2, ZoomIn, Maximize } from "lucide-react";
const info = {
  room: ["فضای بسته", "#7839b4"],
  door: ["در", "#bb5900"],
  window: ["پنجره", "#1363d5"],
  wall: ["قطعه دیوار", "#008578"],
};
const evidence = {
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
export function Inspect({ region, model, doc, report, save, busy, error }) {
  const [choice, C] = useState(null),
    [zoom, Z] = useState(false),
    [filter, F] = useState(""),
    [gapIdx, G] = useState(null);
  const all = region.elements || [];
  const gaps = region.missing_boundaries || [];
  const items = all.filter((o) => !filter || o.kind === filter);
  const obj = gapIdx === null ? items.find((o) => o.id === choice) || items[0] : null;
  const activeGap = gapIdx !== null ? gaps[gapIdx] : null;
  const scale = region.review?.metres_per_unit;
  const units = (v) =>
    scale ? num(v * scale) + " متر" : num(v) + " واحد نقشه";
  const select = (o) => {
    G(null);
    C(o.id);
  };
  const factor = doc?.units === "m" ? report.declared_metres_per_unit || 1 : 1;
  const focus = zoom && obj ? obj : null;
  const label = (o) =>
    o.kind === "room"
      ? o.label || "فضای " + num(all.filter((e) => e.kind === "room").indexOf(o) + 1)
      : o.block || o.id;
  const closeup =
    focus?.bounds ||
    (focus && [
      Math.min(focus.start[0], focus.end[0]) - focus.span * 0.65,
      Math.min(focus.start[1], focus.end[1]) - focus.span * 0.65,
      Math.max(focus.start[0], focus.end[0]) + focus.span * 0.65,
      Math.max(focus.start[1], focus.end[1]) + focus.span * 0.65,
    ]);
  return (
    <>
      <div className="regionView">
        <div className="regionName">
          <bdi>{region.title || "کل نقشه"}</bdi>
          <button onClick={() => Z(!zoom)}>
            {zoom ? <Maximize size={16} /> : <ZoomIn size={16} />}
            {zoom ? "نمای کامل" : "نمای نزدیک"}
          </button>
        </div>
        <Shape region={region} model={model} factor={factor} bounds={closeup}>
          {[...items.filter((o) => o !== obj), ...(obj ? [obj] : [])].map(
            (o) => {
              const color =
                o.decision === "rejected" ? "#8d9298" : info[o.kind][1];
              if (o.kind === "room")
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
                    fillOpacity={o === obj ? 0.27 : 0.09}
                    stroke={color}
                    strokeWidth={o === obj ? 3 : 1}
                    strokeDasharray={
                      o.decision === "rejected" ? "3 3" : undefined
                    }
                    vectorEffect="non-scaling-stroke"
                    onClick={() => select(o)}
                  >
                    <title>{label(o)}</title>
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
        </Shape>
        <Counts items={all} />
        {gaps.length > 0 && (
          <small style={{ color: "#b3261e" }}>
            {num(gaps.filter((g) => g.kind === "gap").length)} شکاف مرزی و{" "}
            {num(gaps.filter((g) => g.kind === "open_end").length)} انتهای باز
            شناسایی شد (خط‌چین قرمز). روی شکاف کلیک کنید تا مرز فرضی ببندید.
          </small>
        )}
        <small>
          رنگ‌ها پیشنهادهای هندسی‌اند. روی هر مورد کلیک کنید تا شواهد آن را
          ببینید. خطوط دیوار فقط بخش‌های هم‌پوشان‌اند.
        </small>
      </div>
      <div className="calibrate inspect">
        <strong>بررسی عناصر</strong>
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
                {obj.kind === "room" ? label(obj) : info[obj.kind][0]}{" "}
                <bdi>{obj.kind === "room" ? "" : obj.block || obj.id}</bdi>
              </b>
              <small>{state[obj.decision]}</small>
            </div>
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
                    {obj.kind === "wall" ? "طول هم‌پوشانی" : "عرض هندسی"}
                  </span>
                  {units(obj.span)}
                </div>
                <div className="pair">
                  <span>{obj.kind === "door" ? "عمق چارچوب" : "ضخامت"}</span>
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
                  {o.kind === "room" ? "" : info[o.kind][0]}{" "}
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
