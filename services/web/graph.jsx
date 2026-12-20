import React, { useState, useEffect } from "react";
import { Download, X, Network, MapPin } from "lucide-react";
import { num } from "./details";
import { info, symbolNames, uses, zonesFa } from "./elements";
import "./graph.css";

const kinds = {
  storey: "طبقهٔ بازسازی‌شده",
  apartment_instance: "واحد برآوردی",
  apartment_candidate: "واحد مسکونی پیشنهادی",
  functional_zone: "پهنهٔ عملکردی",
  building: "ساختمان",
  plan: "پلان",
  open_side: "سمت باز",
  open_space: "فضای باز",
  ramp: "رمپ احتمالی",
  vehicle_symbol: "نماد خودرو",
};
const relations = {
  has_storey: "طبقات ساختمان",
  uses_plan: "پلان مبنا",
  projects_apartment: "واحد برآوردی طبقه",
  uses_layout: "الگوی واحد",
  has_apartment: "واحدهای مسکونی",
  includes_room: "فضاهای واحد",
  entered_through: "در ورودی واحد",
  common_circulation: "مشاعات احتمالی",
  similar_layout: "واحد با چیدمان مشابه",
  has_zone: "پهنه‌های فضا",
  supported_by: "شواهد پهنه",
  has_plan: "پلان ساختمان",
  contains: "عضویت",
  bounded_by: "مرز فضا",
  overlaps: "هم‌پوشانی",
  hosted_by: "اتصال به دیوار",
  touches: "تماس هندسی",
  has_fixture: "تجهیزات فضا",
  opens_to: "بازشوی در",
  door_connection: "ارتباط از طریق در",
  borders: "مجاور فضای باز",
  aligned_with: "هم‌راستا در طبقهٔ دیگر",
};
const titles = [
  "فضاهای دارای تجهیزات بهداشتی",
  "درهای متصل به نشیمن",
  "ستون‌های هم‌راستا در همهٔ پلان‌ها",
  "همهٔ عناصر",
];
const typeName = (k) => info[k]?.[0] || kinds[k] || k;
const name = (n) =>
  (n.kind === "storey" &&
    n.plan_level_m != null &&
    "تراز " + num(n.plan_level_m) + " متر") ||
  (n.kind === "functional_zone" && zonesFa[n.use]) ||
  symbolNames[n.symbol_type] ||
  uses[n.use] ||
  n.label ||
  n.title ||
  typeName(n.kind);

export function Graph({ base, revision, close, inspect }) {
  const [graph, set] = useState(null),
    [failed, fail] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    fetch(base + "/graph", { signal: controller.signal })
      .then((r) => {
        if (r.status !== 200) throw Error();
        return r.json();
      })
      .then((g) => {
        if (g.revision !== revision || g.state !== "ready") throw Error();
        set(g);
      })
      .catch(() => {
        if (!controller.signal.aborted) fail(true);
      });
    const escape = (e) => {
      if (e.key === "Escape") close();
    };
    window.addEventListener("keydown", escape);
    return () => {
      controller.abort();
      window.removeEventListener("keydown", escape);
    };
  }, [base, revision, close]);
  return (
    <div className="overlay phaseMask">
      <section className="review kg" role="dialog" aria-label="گراف ساختمان">
        <header>
          <Network size={22} />
          <strong>گراف ساختمان</strong>
          <a href={base + "/graph"} download="building-graph.json">
            <Download size={16} /> دریافت JSON
          </a>
          <button onClick={close} aria-label="بستن گراف">
            <X size={20} />
          </button>
        </header>
        {failed ? (
          <p role="alert">
            دریافت گراف ممکن نشد یا نسخهٔ نقشه تغییر کرده است. صفحه را تازه
            کنید.
          </p>
        ) : graph ? (
          <Explore graph={graph} inspect={inspect} />
        ) : (
          <p>در حال دریافت گراف…</p>
        )}
      </section>
    </div>
  );
}

function Explore({ graph: g, inspect }) {
  const [mode, setMode] = useState(0),
    [choice, select] = useState(null),
    [filter, setFilter] = useState(""),
    [term, search] = useState(""),
    [plan, floor] = useState("");
  const lookup = new Map(g.nodes.map((n) => [n.id, n]));
  const lists = [
    Object.entries(g.queries.plumbing_rooms),
    Object.entries(g.queries.living_room_doors),
    g.queries.columns_across_all_plans.map(([n, ...ids]) => [n, ids]),
  ];
  const totals = [
    lists[0].length,
    new Set(lists[1].flatMap(([, ids]) => ids)).size,
    lists[2].length,
    g.nodes.length,
  ];
  const rows =
    mode === 3
      ? g.nodes
          .filter(
            (n) =>
              (!filter || filter === n.kind) &&
              (!plan || n.plan_id === plan || n.id === plan) &&
              [name(n), n.block, n.id, ...(n.handles || [])]
                .join(" ")
                .toLowerCase()
                .includes(term.trim().toLowerCase()),
          )
          .map((n) => [n.id, []])
      : lists[mode];
  const selected = choice || rows[0]?.[0];
  const n = lookup.get(selected);
  const grouped = {};
  for (const e of g.edges) {
    if (e.source !== selected && e.target !== selected) continue;
    const id = e.source === selected ? e.target : e.source;
    (grouped[e.relation] ??= []).push([id, e.door_id]);
  }
  const planName = (o) => lookup.get(o.plan_id)?.title || o.title || "";
  const reset = () => select(null);
  return (
    <>
      <nav className="kgModes">
        {titles.map((t, i) => (
          <button
            key={t}
            aria-pressed={mode === i}
            onClick={() => {
              setMode(i);
              reset();
            }}
          >
            {t} <b>{num(totals[i])}</b>
          </button>
        ))}
      </nav>
      <div className="kgBody">
        <div className="kgList">
          {mode === 3 && (
            <div className="kgSearch">
              <input
                aria-label="جستجوی گراف"
                placeholder="نام، شناسه یا هندل نقشه"
                value={term}
                onChange={(e) => {
                  search(e.target.value);
                  reset();
                }}
              />
              <select
                aria-label="طبقه"
                value={plan}
                onChange={(e) => {
                  floor(e.target.value);
                  reset();
                }}
              >
                <option value="">همهٔ پلان‌ها</option>
                {g.nodes
                  .filter((x) => x.kind === "plan")
                  .map((o) => (
                    <option key={o.id} value={o.id}>
                      {name(o)}
                    </option>
                  ))}
              </select>
              <select
                aria-label="نوع گره"
                value={filter}
                onChange={(e) => {
                  setFilter(e.target.value);
                  reset();
                }}
              >
                <option value="">همهٔ انواع</option>
                {Object.keys(g.counts.nodes).map((k) => (
                  <option key={k} value={k}>
                    {typeName(k)}
                  </option>
                ))}
              </select>
            </div>
          )}
          {!rows.length && <p>موردی با این مشخصات پیدا نشد.</p>}
          {rows.map(([id, ids]) => {
            const item = lookup.get(id);
            return (
              <button
                className="kgResult"
                key={id}
                aria-pressed={id === selected}
                onClick={() => select(id)}
              >
                <strong>
                  {name(item)} <bdi>{id === g.job_id ? "" : id}</bdi>
                </strong>
                <small>
                  {mode === 2 ? num(ids.length + 1) + " پلان" : planName(item)}
                </small>
                {ids.length > 0 && (
                  <span>
                    {mode === 2 ? (
                      <bdi>{ids.join(" · ")}</bdi>
                    ) : (
                      num(ids.length) +
                      " مورد · " +
                      ids.map((i) => name(lookup.get(i))).join("، ")
                    )}
                  </span>
                )}
              </button>
            );
          })}
        </div>
        {n && (
          <div className="kgFocus" key={n.id}>
            <div className="kgHead">
              <div>
                <small>
                  {typeName(n.kind)} · <bdi>{planName(n)}</bdi>
                </small>
                <h2>
                  {name(n)} <bdi>{n.id === g.job_id ? "" : n.id}</bdi>
                </h2>
                <small>
                  {n.decision === "accepted"
                    ? "هندسهٔ تأییدشده"
                    : n.decision === "pending"
                      ? "نیازمند بررسی"
                      : "پیشنهاد هندسی"}
                  {n.use_status === "inferred" &&
                    " · کاربری استنباطی با امتیاز " +
                      num(n.use_score) +
                      " از ۱۰۰"}
                  {n.estimated_area_m2 != null &&
                    " · مساحت تخمینی " + num(n.estimated_area_m2) + " متر مربع"}
                  {n.use_status === "suggested" ? " · کاربری پیشنهادی" : ""}
                </small>
              </div>
              {n.plan_id && info[n.kind] && (
                <button className="primary" onClick={() => inspect(n)}>
                  <MapPin size={16} /> نمایش روی نقشه
                </button>
              )}
            </div>
            {n.handles?.length > 0 && (
              <details>
                <summary>شناسه‌های منبع ({num(n.handles.length)})</summary>
                <bdi>{n.handles.join(", ")}</bdi>
              </details>
            )}
            {Object.entries(grouped)
              .sort(
                ([a], [b]) =>
                  [
                    "has_fixture",
                    "opens_to",
                    "door_connection",
                    "aligned_with",
                  ].includes(b) -
                  [
                    "has_fixture",
                    "opens_to",
                    "door_connection",
                    "aligned_with",
                  ].includes(a),
              )
              .map(([key, items]) => (
                <div key={key} className="kgBranch" data-relation={key}>
                  <strong>
                    {relations[key]} · {num(items.length)}
                  </strong>
                  <div>
                    {items.map(([id, door]) => {
                      const target = lookup.get(id);
                      return (
                        <button
                          key={id + (door || "")}
                          onClick={() => select(id)}
                        >
                          {name(target)} <bdi>{id === g.job_id ? "" : id}</bdi>
                          {door && (
                            <small>
                              در <bdi>{door}</bdi>
                            </small>
                          )}
                          {key === "aligned_with" && (
                            <small>{planName(target)}</small>
                          )}
                        </button>
                      );
                    })}
                  </div>
                </div>
              ))}
          </div>
        )}
      </div>
      <footer>
        روابط استنباطی‌اند. تأیید یک عنصر به معنی تأیید رابطه یا کاربری نیست. هر
        پلان یک بار شمرده شده است. · نسخهٔ گزارش {num(g.revision)}
      </footer>
    </>
  );
}
