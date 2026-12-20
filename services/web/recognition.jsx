import { Building3D } from "./Building3D";
import { PlanCanvas } from "./planCanvas";
import { Graph } from "./graph";
import { Inspect, Counts, ScalePreview } from "./elements";
import React, { useEffect, useMemo, useState } from "react";
import { Scan, CheckCircle2, X, Download } from "lucide-react";
import { num } from "./details";
import "./recognition.css";
const types = {
  plan: "پلان طبقه",
  roof: "پلان بام",
  furniture: "مبلمان",
  site: "سایت پلان",
  section: "برش",
  elevation: "نما",
  structure: "سازه",
  detail: "جزئیات",
  unknown: "نامشخص",
};
const floors = {
  basement: "زیرزمین",
  ground: "همکف",
  typical: "طبقه تیپ",
  roof: "بام",
};
const digits = (s) =>
  s
    .replace(/[۰-۹]/g, (c) => "۰۱۲۳۴۵۶۷۸۹".indexOf(c))
    .replace(/[٠-٩]/g, (c) => "٠١٢٣٤٥٦٧٨٩".indexOf(c))
    .replace(/٫/g, ".");
export function Shape({
  region,
  model,
  factor,
  reference,
  children,
  interactive,
  target,
}) {
  const [x, y, r, t] = region.bounds;
  const w = Math.max(r - x, 0.001),
    h = Math.max(t - y, 0.001),
    pad = Math.max(w, h) * 0.04;
  const content = useMemo(() => {
    const handles = new Set(region.handles);
    const paths = {};
    for (const l of model?.lines || []) {
      if (!handles.has(l.handles?.[0] || l.handle)) continue;
      const k = /wall/i.test(l.layer) ? "walls" : "lines";
      paths[k] =
        (paths[k] || "") +
        "M" +
        l.coordinates.map(([a, b]) => a / factor + "," + -b / factor).join("L");
    }
    return Object.entries(paths).map(([k, d]) => (
      <path
        key={k}
        d={d}
        stroke="#214943"
        vectorEffect="non-scaling-stroke"
        strokeWidth={k === "walls" ? 2 : 1.1}
        fill="none"
      />
    ));
  }, [region, model, factor]);
  const frame = [x - pad, -t - pad, w + 2 * pad, h + 2 * pad];
  const drawing = (
    <>
      <rect
        x={x}
        y={-t}
        width={w}
        height={h}
        fill="#ffffffbb"
        stroke="#8bb9ad"
        strokeDasharray="4 4"
        vectorEffect="non-scaling-stroke"
      />
      {content}
      {children}
      {reference && (
        <line
          x1={reference.start[0]}
          y1={-reference.start[1]}
          x2={reference.end[0]}
          y2={-reference.end[1]}
          stroke="#e65c26"
          strokeWidth="4"
          strokeLinecap="round"
          vectorEffect="non-scaling-stroke"
        />
      )}
    </>
  );
  if (interactive)
    return (
      <PlanCanvas frame={frame} title={region.title} target={target}>
        {drawing}
      </PlanCanvas>
    );
  return (
    <div className="crop">
      <svg viewBox={frame.join(" ")}>{drawing}</svg>
      {!content.length && !children && (
        <small>مسیر مستقیمی برای نمایش یافت نشد.</small>
      )}
    </div>
  );
}
function Storeys({ data }) {
  const stack = data.reconstruction;
  if (!stack) return null;
  const t = stack.totals;
  if (!t)
    return stack.status === "conflict" ? (
      <p>شواهد تعداد طبقات متناقض است.</p>
    ) : null;
  const names = {
    section_spacing_mismatch:
      "فاصلهٔ خطوط مقطع با اختلاف ترازهای نوشته‌شده سازگار نیست.",
    roof_level_mismatch: "تراز بام در پلان و مقطع متفاوت است.",
    basement_level_mismatch: "تراز زیرزمین در پلان و مقطع متفاوت است.",
    review_overrides_count: "تعداد ثبت‌شده جایگزین برآورد شده است.",
    conflicting_floor_counts: "شواهد تعداد طبقات متناقض است.",
  };
  return (
    <details
      className="storeySummary"
      style={{
        padding: "10px",
        borderRadius: 8,
        background: "#e8f5f0",
        marginBlock: 8,
      }}
    >
      <summary style={{ cursor: "pointer", fontWeight: 700 }}>
        برآورد ساختمان · {num(t.storeys)} طبقه · {num(t.apartment_candidates)}{" "}
        واحد
      </summary>
      <p>
        با احتساب تکرار پلان‌ها · {num(t.spaces)} فضا، شامل{" "}
        {num(t.apartment_spaces)} فضا در واحدها
      </p>
      {t.estimated_apartment_area_m2 != null && (
        <p>
          جمع تقریبی مساحت داخلی واحدها · {num(t.estimated_apartment_area_m2)}{" "}
          متر مربع
        </p>
      )}
      {stack.instances.map((s) => (
        <div key={s.id} className="storeyRow">
          {floors[s.role] ||
            data.regions.find((r) => r.id === s.plan_id)?.title}{" "}
          {s.role === "typical" && num(s.index)}
          {s.plan_level_m != null && (
            <>
              {" "}
              · <bdi dir="ltr">{num(s.plan_level_m)}</bdi> متر
            </>
          )}
        </div>
      ))}
      {stack.warnings.map((w) => (
        <p key={w} style={{ color: "#884203" }}>
          {names[w] || w}
        </p>
      ))}
      <small>
        ترازها از پلان خوانده شده‌اند. مقادیر تخمینی در مترهٔ تأییدشده اعمال
        نمی‌شوند.
      </small>
    </details>
  );
}
function Review({ region, model, doc, report, save, busy, error }) {
  const suggested = report.reconstruction?.counts?.[region.id];
  const old = region.review;
  const [kind, K] = useState(old?.kind || region.kind),
    [level, L] = useState(
      old?.level || floors[region.level] || region.level || "",
    ),
    [repeat, R] = useState(old?.repeats ?? suggested ?? ""),
    [refId, F] = useState(old?.reference || region.references[0]?.id),
    [meters, M] = useState(old?.metres ?? "");
  const ref = region.references.find((a) => a.id === refId);
  const factor = report.declared_metres_per_unit;
  const plan = kind === "plan";
  const mismatch =
    meters > 0 &&
    factor &&
    ref &&
    Math.abs(meters / (factor * ref.length) - 1) > 0.01;
  const ok =
    !plan ||
    (level.trim() &&
      Number.isInteger(+repeat) &&
      repeat >= 1 &&
      repeat <= 500 &&
      meters > 0 &&
      ref);
  return (
    <>
      <div className="regionView">
        <div className="regionName">
          <bdi>{region.title || "کل نقشه"}</bdi>
          <small>{num(region.handles.length)} عنصر · محدودهٔ پیشنهادی</small>
        </div>
        <Shape
          region={region}
          model={model}
          factor={doc?.units === "m" ? factor || 1 : 1}
          reference={plan ? ref : null}
        />
        <div className="markers">
          {Object.entries(region.blocks)
            .sort((a, b) => b[1] - a[1])
            .map(([name, n]) => (
              <bdi key={name}>
                {name} × {num(n)}
              </bdi>
            ))}
        </div>
        <small>
          محدوده از موقعیت عنوان‌ها تخمین زده شده است. اگر بخشی از پلان جا
          افتاده یا نمای دیگری داخل آن است، تأیید نکنید.
        </small>
      </div>
      <div className="calibrate">
        <strong>بررسی محدوده</strong>
        <label>
          نوع نقشه
          <select value={kind} onChange={(e) => K(e.target.value)}>
            {Object.entries(types).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </label>
        {plan ? (
          <>
            <label>
              نام طبقه
              <input
                value={level}
                maxLength={100}
                onChange={(e) => L(e.target.value)}
              />
            </label>
            <label>
              تعداد طبقات با این پلان
              <input
                inputMode="numeric"
                placeholder="مثلاً ۱"
                value={repeat}
                onChange={(e) => R(digits(e.target.value))}
              />
            </label>
            <hr />
            {suggested && !old && (
              <small>تعداد پیشنهادی از روی نقشه · {num(suggested)}</small>
            )}
            <strong>کنترل مقیاس</strong>
            <ScalePreview region={region} />
            <small>
              مقیاس چاپی <bdi>{region.plot_scale || "نامشخص"}</bdi> · کد واحد
              فایل <bdi>{report.drawing_units.code}</bdi>
            </small>
            {ref ? (
              <>
                <label>
                  خط مرجع نارنجی
                  <select
                    value={refId}
                    onChange={(e) => {
                      F(e.target.value);
                      M("");
                    }}
                  >
                    {region.references.map((a, i) => (
                      <option key={a.id} value={a.id}>
                        {num(i + 1)} · {num(a.length)} واحد نقشه
                      </option>
                    ))}
                  </select>
                </label>
                <small>
                  طبق واحد فایل ·{" "}
                  {factor ? num(ref.length * factor) + " متر" : "نامشخص"}
                </small>
                <label>
                  طول واقعی خط (متر)
                  <input
                    inputMode="decimal"
                    placeholder="از روی اندازهٔ معتبر"
                    value={meters}
                    onChange={(e) => M(digits(e.target.value))}
                  />
                </label>
                {meters > 0 && (
                  <small className={mismatch ? "warning" : ""}>
                    {mismatch ? "با واحد فایل سازگار نیست. " : ""}هر واحد نقشه
                    برابر با{" "}
                    {(+meters / ref.length).toLocaleString("fa-IR", {
                      maximumSignificantDigits: 6,
                    })}{" "}
                    متر است.
                  </small>
                )}
              </>
            ) : (
              <p>خط مرجع مستقیم برای کنترل مقیاس موجود نیست.</p>
            )}
          </>
        ) : (
          <p>این نما از خروجی طبقات حذف می‌شود.</p>
        )}
        {error && (
          <small role="alert" className="warning">
            {error}
          </small>
        )}
        <button
          className="primary"
          disabled={!ok || busy}
          onClick={() =>
            save({
              id: region.id,
              kind,
              level,
              repeats: +repeat,
              reference: refId,
              metres: +meters,
            })
          }
        >
          {plan ? "تأیید محدوده و مقیاس" : "ثبت نوع نما"}
        </button>
        {old && (
          <button
            disabled={busy}
            onClick={() => save({ id: region.id, clear: true })}
          >
            لغو تأیید این محدوده
          </button>
        )}
      </div>
    </>
  );
}
export default function Recognition({ job, parsed, model, doc }) {
  const [data, D] = useState(null),
    [showModel, setModel] = useState(false),
    [graphOpen, setGraphOpen] = useState(false),
    [focus, setFocus] = useState(null),
    [inspect, InspectMode] = useState(true),
    [open, O] = useState(false),
    [selected, S] = useState(""),
    [busy, B] = useState(false),
    [error, E] = useState("");
  const base = "/jobs/" + job.id;
  useEffect(() => {
    if (!parsed) return;
    let timer,
      live = true;
    async function poll() {
      try {
        const r = await fetch(base + "/recognition"),
          a = await r.json();
        if (!live) return;
        if (r.status === 202 && a.state === "pending") {
          timer = setTimeout(poll, 1800);
          return;
        }
        if (!r.ok || a.state !== "ready" || a.element_state === "failed")
          throw Error();
        D(a);
      } catch {
        if (live) E("دریافت اطلاعات ممکن نشد. صفحه را تازه کنید.");
      }
    }
    poll();
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [parsed]);
  if (!parsed)
    return <p>{job.error ? "پردازش ناموفق بود" : "در حال خواندن نقشه…"}</p>;
  if (!data) return <small>{error || "در حال تفکیک نماها…"}</small>;
  const region = data.regions.find((a) => a.id === selected) || data.regions[0];
  const plans = data.regions.filter(
    (a) => (a.review?.kind || a.kind) === "plan",
  ).length;
  const reviewed = data.regions.filter((a) => a.review?.include).length;
  async function save(body) {
    B(true);
    E("");
    try {
      const r = await fetch(base + "/recognition", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...body, revision: data.revision }),
      });
      if (!r.ok)
        throw Error(
          r.status === 409
            ? "داده تغییر کرده است. صفحه را تازه کنید."
            : "طول، تعداد و هم‌پوشانی عناصر با طبقات تأییدشده را بررسی کنید.",
        );
      D(await r.json());
    } catch (e) {
      E(e.message);
    } finally {
      B(false);
    }
  }
  return (
    <>
      <div className="recognitionSummary">
        <h2>
          <Scan size={18} />
          تشخیص عناصر
        </h2>
        <div className="detailbody">
          <p>
            موتور نسخهٔ {num(data.engine_version || 1)} · {num(plans)} پلان
            پیشنهادی · {num(reviewed)} تأییدشده
          </p>
          {data.hierarchy && (
            <p className="unitSummary">
              {num(data.hierarchy.apartment_candidates)} واحد پیشنهادی در
              پلان‌های ترسیم‌شده · بدون احتساب تکرار طبقات
            </p>
          )}
          <Storeys data={data} />
          {data.failed_engine_version && (
            <p role="alert">به‌روزرسانی ناموفق بود. نتیجهٔ قبلی حفظ شده است.</p>
          )}
          {data.regions.some((r) => r.unmatched_review_ids?.length > 0) && (
            <p role="alert">
              بعضی از عناصر تغییر کرده‌اند. تصمیم‌های قبلی بایگانی شده‌اند و
              نیاز به بررسی مجدد دارند.
            </p>
          )}
          <button
            className="primary"
            onClick={() => {
              InspectMode(false);
              O(true);
            }}
          >
            تفکیک طبقات و مقیاس
          </button>
          <button className="primary" onClick={() => setModel(true)}>
            مدل سه‌بعدی ساختمان
          </button>
          <button className="primary" onClick={() => setGraphOpen(true)}>
            گراف ساختمان
          </button>
          {data.regions
            .filter((r) => r.elements)
            .map((r) => (
              <button
                className="viewCard"
                key={r.id}
                onClick={() => {
                  InspectMode(true);
                  S(r.id);
                  O(true);
                }}
              >
                <bdi>{r.title || "کل نقشه"}</bdi>
                <Counts items={r.elements} />
                <small>
                  {num(
                    r.elements.filter((o) => o.decision === "accepted").length,
                  )}{" "}
                  تأیید شده · بررسی روی نقشه
                </small>
              </button>
            ))}
          <p>
            اعداد پیشنهادی‌اند. فقط عناصر تأییدشده در طبقات دارای مقیاس معتبر
            صادر می‌شوند.
          </p>
          <a
            download={job.filename + ".elements.json"}
            href={base + "/elements"}
          >
            <Download size={15} />
            خروجی عناصر تأییدشده
          </a>
        </div>
      </div>
      {showModel && <Building3D data={data} close={() => setModel(false)} />}
      {graphOpen && (
        <Graph
          base={base}
          revision={data.revision}
          close={() => setGraphOpen(false)}
          inspect={(n) => {
            setGraphOpen(false);
            setFocus(n.id);
            S(n.plan_id);
            InspectMode(true);
            O(true);
          }}
        />
      )}
      {open && (
        <div className="overlay phaseMask">
          <section className="review" role="dialog" aria-label="تفکیک طبقات">
            <header>
              <button
                className={inspect ? "tabActive" : ""}
                onClick={() => InspectMode(true)}
              >
                عناصر
              </button>
              <button
                className={!inspect ? "tabActive" : ""}
                onClick={() => InspectMode(false)}
              >
                طبقه و مقیاس
              </button>
              <a
                download={job.filename + ".levels.json"}
                href={base + "/levels"}
              >
                <Download size={15} />
                خروجی طبقات ({num(reviewed)})
              </a>
              <button
                aria-label="بستن"
                disabled={busy}
                onClick={() => {
                  setFocus(null);
                  O(false);
                }}
              >
                <X size={19} />
              </button>
            </header>
            <div className="reviewGrid">
              <div className="viewList">
                <strong>نماهای نقشه ({num(data.regions.length)})</strong>
                {data.regions.map((r, i) => (
                  <button
                    key={r.id}
                    disabled={busy}
                    className={region.id === r.id ? "picked" : ""}
                    onClick={() => {
                      setFocus(null);
                      S(r.id);
                      E("");
                    }}
                  >
                    <b>
                      {num(i + 1)} · {types[r.review?.kind || r.kind]}{" "}
                      {r.review && <CheckCircle2 size={14} />}
                    </b>
                    <bdi>{r.title || "بدون عنوان"}</bdi>
                  </button>
                ))}
              </div>
              {inspect && region.elements ? (
                <Inspect
                  initialChoice={focus}
                  key={region.id}
                  region={region}
                  model={model}
                  doc={doc}
                  report={data}
                  save={save}
                  busy={busy}
                  error={error}
                />
              ) : (
                <Review
                  key={region.id + "-" + data.revision}
                  region={region}
                  doc={doc}
                  model={model}
                  report={data}
                  save={save}
                  busy={busy}
                  error={error}
                />
              )}
            </div>
          </section>
        </div>
      )}
    </>
  );
}
