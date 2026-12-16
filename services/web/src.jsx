import Recognition from "./recognition";
import Estimate from "./estimate";
import React, { useEffect, useState, useRef, useMemo } from "react";
import { createRoot } from "react-dom/client";
import {
  Layers,
  Upload,
  Search,
  FileBox,
  Download,
  Plus,
  Minus,
  Maximize,
  Box,
  ChevronLeft,
  X,
  FileUp,
  CheckCircle2,
  AlertCircle,
  LoaderCircle,
  ScanLine,
} from "lucide-react";
import "./style.css";

import "@fontsource-variable/vazirmatn";
import Details, { size, status, num } from "./details";
function Preview({ job }) {
  const [doc, set] = useState(null),
    [err, fail] = useState(""),
    [zoom, Z] = useState(1),
    [pan, P] = useState([0, 0]);
  const drag = useRef(null);
  const [extra, Extra] = useState(false);
  const [cad, setCad] = useState(null),
    [detailError, setDetailError] = useState("");
  const parsed =
    ["geometry", "geometry_running", "complete"].includes(job.state) ||
    job.error === "geometry failed";
  useEffect(() => {
    if (!parsed) return;
    const ctrl = new AbortController();
    fetch("/jobs/" + job.id + "/parsed", { signal: ctrl.signal })
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then((result) => {
        setCad(result);
        if (job.target === "parser") set(result);
      })
      .catch(() => {
        if (!ctrl.signal.aborted) {
          setDetailError("دریافت اطلاعات نقشه ممکن نشد.");
          if (job.target === "parser") fail("پیش‌نمایش در دسترس نیست.");
        }
      });
    return () => ctrl.abort();
  }, [parsed]);
  useEffect(() => {
    if (job.target === "parser" || job.state !== "complete") return;
    const ctrl = new AbortController();
    fetch("/jobs/" + job.id + "/result", { signal: ctrl.signal })
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then(set)
      .catch(() => {
        if (!ctrl.signal.aborted) fail("دریافت پیش‌نمایش ممکن نشد.");
      });
    return () => ctrl.abort();
  }, [job.state]);
  const model = useMemo(() => {
    if (!doc) return null;
    const lines =
      doc.linework ||
      doc.entities.flatMap((e) => {
        if (e.type === "LINE") return [{ ...e, coordinates: [e.start, e.end] }];
        if (
          ["LWPOLYLINE", "POLYLINE"].includes(e.type) &&
          e.vertices.length &&
          !e.vertices.some((p) => p.at(-1))
        )
          return [
            {
              ...e,
              coordinates: e.closed
                ? [...e.vertices, e.vertices[0]]
                : e.vertices,
            },
          ];
        return [];
      });
    let x = Infinity,
      y = Infinity,
      r = -Infinity,
      t = -Infinity;
    for (const l of lines)
      for (const [a, b] of l.coordinates) {
        x = Math.min(x, a);
        y = Math.min(y, b);
        r = Math.max(r, a);
        t = Math.max(t, b);
      }
    const scale = Math.max(r - x, t - y, 1e-8);
    return {
      lines,
      cx: (x + r) / 2,
      cy: (y + t) / 2,
      w: r - x + scale * 0.24,
      h: t - y + scale * 0.24,
    };
  }, [doc]);
  const zoomBy = (n) => Z((v) => Math.min(12, Math.max(0.25, v * n)));
  const ready = model?.lines.length > 0;
  const message = job.error
    ? "پردازش ناموفق بود. نقشه را بررسی و دوباره بارگذاری کنید."
    : err ||
      (!doc
        ? job.state === "complete"
          ? "در حال دریافت پیش‌نمایش…"
          : status(job.state) + "…"
        : "این نقشه مسیر مستقیم قابل نمایش ندارد.");
  return (
    <>
      <section className="viewer">
        <header>
          <div className="title">
            <FileBox size={21} />
            <b>
              <bdi>{job.filename}</bdi>
            </b>
          </div>
          {job.state === "complete" && (
            <a
              download={job.filename + ".json"}
              href={"/jobs/" + job.id + "/result"}
            >
              <Download size={16} />
              دریافت JSON
            </a>
          )}
        </header>

        <div className="canvas">
          {ready ? (
            <>
              <svg
                className="plan"
                viewBox={[-model.w / 2, -model.h / 2, model.w, model.h].join(
                  " ",
                )}
                onPointerDown={(e) => {
                  e.currentTarget.setPointerCapture(e.pointerId);
                  drag.current = [e.clientX, e.clientY, ...pan];
                }}
                onPointerMove={(e) => {
                  if (!drag.current) return;
                  let [x, y, a, b] = drag.current,
                    k = e.currentTarget.getScreenCTM().a;
                  P([a + (e.clientX - x) / k, b + (e.clientY - y) / k]);
                }}
                onLostPointerCapture={() => (drag.current = null)}
              >
                <g
                  transform={
                    "translate(" +
                    pan.join(" ") +
                    ") scale(" +
                    zoom +
                    " " +
                    -zoom +
                    ") translate(" +
                    -model.cx +
                    " " +
                    -model.cy +
                    ")"
                  }
                  fill="none"
                  strokeLinejoin="round"
                  strokeLinecap="round"
                >
                  {model.lines.map(({ coordinates, layer }, i) => (
                    <polyline
                      key={i}
                      vectorEffect="non-scaling-stroke"
                      stroke={
                        /furn|fixture/i.test(layer) ? "#588b82" : "#153e39"
                      }
                      strokeWidth={/wall/i.test(layer) ? 2.2 : 1.35}
                      points={coordinates
                        .map((p) => p[0] + "," + p[1])
                        .join(" ")}
                    />
                  ))}
                </g>
              </svg>
              <span className="viewlabel">
                <ScanLine size={15} />
                نمای دوبعدی
              </span>
              <div className="zoom">
                <button title="کوچک‌نمایی" onClick={() => zoomBy(0.8)}>
                  <Minus />
                </button>
                {num(Math.round(zoom * 100))}٪
                <button title="بزرگ‌نمایی" onClick={() => zoomBy(1.25)}>
                  <Plus />
                </button>
                <button
                  title="نمایش کامل نقشه"
                  onClick={() => {
                    P([0, 0]);
                    Z(1);
                  }}
                >
                  <Maximize />
                </button>
              </div>
            </>
          ) : (
            <div className="message">{message}</div>
          )}
        </div>
        <footer>
          <span>
            <Box />
            {job.format.toUpperCase()}
          </span>
          <span>
            <Layers />
            {cad ? num(cad.layers.length) : "—"} لایه
          </span>
          <span>{model ? num(model.lines.length) : "—"} مسیر</span>
          {doc?.faces && <span>{num(doc.faces.length)} ناحیه</span>}
        </footer>
      </section>
      <section className="details sideTools">
        <div className="featureTabs">
          <button
            className={!extra ? "tabActive" : ""}
            onClick={() => Extra(false)}
          >
            تشخیص نقشه
          </button>
          <button
            className={extra ? "tabActive" : ""}
            onClick={() => Extra(true)}
          >
            سایر ابزارها
          </button>
        </div>
        {!extra ? (
          <Recognition job={job} parsed={parsed} doc={doc} model={model} />
        ) : (
          <Estimate job={job} parsed={parsed}>
            <Details job={job} cad={cad} geo={doc} error={detailError} />
          </Estimate>
        )}
      </section>
    </>
  );
}

function App() {
  const [jobs, J] = useState([]),
    [id, I] = useState(""),
    [q, Q] = useState(""),
    [online, O] = useState(null),
    [open, M] = useState(false),
    [busy, B] = useState(false),
    [err, E] = useState(""),
    [file, F] = useState(null),
    [target, T] = useState("geometry");
  const input = useRef();
  async function refresh() {
    try {
      const r = await fetch("/jobs");
      if (!r.ok) throw Error();
      const data = await r.json();
      J((previous) =>
        JSON.stringify(previous) === JSON.stringify(data.jobs)
          ? previous
          : data.jobs,
      );
      O(true);
    } catch {
      O(false);
    }
  }
  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 3000);
    return () => clearInterval(timer);
  }, []);
  const selected =
    jobs.find((j) => j.id === id) ||
    jobs.find((j) => j.state === "complete" && j.target === "geometry") ||
    jobs[0];
  async function submit() {
    let ext = file.name.split(".").pop().toLowerCase();
    if (!["dwg", "dxf"].includes(ext) || !file.size || file.size > 67108864)
      return E("یک فایل DWG یا DXF با حجم حداکثر ۶۴ مگابایت انتخاب کنید.");
    B(true);
    try {
      const r = await fetch("/jobs/" + ext + "/" + target, {
        method: "POST",
        body: file,
        headers: {
          "Content-Type": "application/octet-stream",
          "X-Filename": encodeURIComponent(file.name),
        },
      });
      if (!r.ok) throw Error();
      const data = await r.json();
      await refresh();
      I(data.id);
      Q("");
      M(false);
    } catch {
      E("بارگذاری ناموفق بود. اتصال را بررسی و دوباره تلاش کنید.");
    } finally {
      B(false);
    }
  }
  const filtered = jobs.filter((j) =>
    j.filename.toLowerCase().includes(q.toLowerCase()),
  );
  return (
    <>
      <nav>
        <div className="brand">
          <span>
            <Layers size={22} />
          </span>
          پلان‌فرم
        </div>
        <span className="divider" />
        نقشه‌ها
        <div className={"online " + (online ? "" : "offline")}>
          <i />
          {online === null ? "در حال اتصال" : online ? "متصل" : "قطع ارتباط"}
        </div>
      </nav>
      <main>
        <div className="heading">
          <h1>مدیریت نقشه‌ها</h1>
          <button
            className="primary"
            onClick={() => {
              M(true);
              F(null);
              E("");
            }}
          >
            <Upload size={17} />
            بارگذاری نقشه
          </button>
        </div>
        <div className="grid">
          <aside>
            <div className="library">
              <b>نقشه‌ها</b>
              <span>{num(jobs.length)}</span>
            </div>
            <label className="search">
              <Search size={16} />
              <input
                type="search"
                value={q}
                onChange={(e) => Q(e.target.value)}
                placeholder="جست‌وجوی نقشه"
              />
            </label>
            <div className="rows">
              {filtered.map((j) => (
                <button
                  key={j.id}
                  className={"row " + (selected?.id === j.id ? "active" : "")}
                  onClick={() => I(j.id)}
                >
                  <span className="icon">
                    <FileBox size={21} />
                  </span>
                  <span className="info">
                    <b>
                      <bdi>{j.filename}</bdi>
                    </b>
                    <small>
                      {j.state === "complete" ? (
                        <CheckCircle2 size={13} />
                      ) : j.state === "failed" ? (
                        <AlertCircle color="#bf5a39" size={13} />
                      ) : (
                        <LoaderCircle size={13} />
                      )}
                      {status(j.state)} · {size(j.bytes)}
                    </small>
                  </span>
                  {selected?.id === j.id && <ChevronLeft size={16} />}
                </button>
              ))}
              {!filtered.length && (
                <p>
                  {q ? "نقشه‌ای پیدا نشد" : "هنوز نقشه‌ای بارگذاری نشده است"}
                </p>
              )}
            </div>
          </aside>
          {selected ? (
            <Preview job={selected} key={selected.id} />
          ) : (
            <section className="canvas">
              برای مشاهدهٔ پیش‌نمایش، نقشه‌ای بارگذاری کنید.
            </section>
          )}
        </div>
        <p className="note">
          پیش‌نمایش فقط مسیرهای مستقیم را نشان می‌دهد. ناحیه‌های بسته ممکن است
          شامل مبلمان و جزئیات دیگر باشند.
        </p>
      </main>
      {open && (
        <div className="overlay">
          <section className="dialog" role="dialog" aria-label="بارگذاری نقشه">
            <header>
              <b>بارگذاری نقشه</b>
              <button
                disabled={busy}
                aria-label="بستن"
                onClick={() => M(false)}
              >
                <X size={18} />
              </button>
            </header>
            <input
              hidden
              type="file"
              ref={input}
              accept=".dxf,.dwg"
              onChange={(e) => {
                F(e.target.files[0]);
                E("");
              }}
            />
            <button
              className="drop"
              onClick={() => input.current.click()}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                F(e.dataTransfer.files[0]);
                E("");
              }}
            >
              <FileUp />
              <b>
                {file?.name ||
                  "فایل را اینجا رها کنید یا برای انتخاب کلیک کنید"}
              </b>
              DWG یا DXF تا ۶۴ مگابایت
            </button>
            <select
              aria-label="نوع پردازش"
              value={target}
              onChange={(e) => T(e.target.value)}
            >
              <option value="geometry">خواندن نقشه و تحلیل هندسی</option>
              <option value="parser">فقط خواندن عناصر نقشه</option>
            </select>
            {err && <p role="alert">{err}</p>}
            <button
              className="primary"
              onClick={submit}
              disabled={busy || !file}
            >
              {busy ? "در حال بارگذاری…" : "شروع پردازش"}
            </button>
          </section>
        </div>
      )}
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
