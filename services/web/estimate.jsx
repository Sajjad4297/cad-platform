import React, { useEffect, useState } from "react";
import {
  Calculator,
  Download,
  Plus,
  Trash2,
  X,
  ArrowRight,
} from "lucide-react";
import { num, status } from "./details";
import "./estimate.css";

const unitNames = {
  each: "عدد",
  m: "متر",
  m2: "متر مربع",
  m3: "متر مکعب",
  kg: "کیلوگرم",
  ton: "تن",
  lump: "مقطوع",
};
const names = {
  column: "ستون تأییدشده",
  wall: "دیوار تأییدشده",
  room_area: "مساحت فضای تأییدشده",
  room_perimeter: "محیط فضای تأییدشده",
  door: "درب احتمالی",
  window: "پنجره احتمالی",
  block: "بلوک",
  length: "طول خطوط",
  area: "مساحت مسیرهای بسته",
};
const digits = (s) =>
  s
    .replace(/[۰-۹]/g, (d) => "۰۱۲۳۴۵۶۷۸۹".indexOf(d))
    .replace(/[٠-٩]/g, (d) => "٠١٢٣٤٥٦٧٨٩".indexOf(d))
    .replace(/[,٬]/g, "")
    .replace(/٫/g, ".");
const fmt = (v) =>
  Number(v).toLocaleString("fa-IR", { maximumFractionDigits: 6 });
const describe = (m) => names[m.candidate] + " · " + m.name;
function amount(r) {
  if (
    !/^\d{1,12}(\.\d{1,6})?$/.test(r.quantity) ||
    !/^\d{1,12}$/.test(r.rate ?? "") ||
    Number(r.quantity) <= 0
  )
    return null;
  const [a, b = ""] = String(r.quantity).split(".");
  return (BigInt(a + b.padEnd(6, "0")) * BigInt(r.rate) + 500000n) / 1000000n;
}

export default function Estimate({ job, parsed, children }) {
  const [data, set] = useState(null),
    [edit, show] = useState(false),
    [items, change] = useState([]),
    [error, fail] = useState(""),
    [busy, wait] = useState(false),
    [technical, toggle] = useState(false),
    [search, filter] = useState("");
  const url = "/jobs/" + job.id + "/estimate";
  useEffect(() => {
    if (!parsed) return;
    const c = new AbortController();
    fetch(url, { signal: c.signal })
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then(set)
      .catch(() => {
        if (!c.signal.aborted) fail("دریافت متره ممکن نشد. صفحه را تازه کنید.");
      });
    return () => c.abort();
  }, [parsed]);
  if (technical)
    return (
      <div className="technical">
        <button onClick={() => toggle(false)}>
          <ArrowRight size={16} />
          بازگشت به متره
        </button>
        {children}
      </div>
    );
  if (!data)
    return (
      <section className="details">
        <h2>متره و برآورد</h2>
        <p>
          {error ||
            (job.error
              ? "پردازش پرونده ناموفق بود."
              : parsed
                ? "در حال آماده‌سازی متره…"
                : status(job.state))}
        </p>
      </section>
    );
  const sources = [...(data.verified_measurements || []), ...data.measurements];
  const opts = sources.filter((m) =>
    [m.name, names[m.candidate], ...m.layers]
      .join(" ")
      .toLowerCase()
      .includes(search.toLowerCase()),
  );
  const totals = items.map(amount),
    missing = totals.filter((a) => a === null).length,
    sum = totals.reduce((a, b) => a + (b ?? 0n), 0n);
  function start(m) {
    change(data.items.map((r) => ({ ...r, rate: r.rate ?? "" })));
    show(true);
    fail("");
    filter("");
    if (m) add(m);
  }
  function add(m) {
    change((prev) => [
      ...prev,
      {
        source: m?.id ?? null,
        name: m ? describe(m) : "",
        quantity: m ? String(m.quantity) : "1",
        unit: m?.unit || "each",
        rate: "",
      },
    ]);
  }
  function patch(i, k, v) {
    change(items.map((r, j) => (j === i ? { ...r, [k]: v } : r)));
  }
  async function save() {
    wait(true);
    fail("");
    try {
      const r = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ revision: data.revision, items }),
      });
      if (!r.ok)
        throw Error(
          r.status === 409
            ? "نسخه جدیدتری ذخیره شده است. صفحه را تازه کنید."
            : "شرح، مقدار مثبت و قیمت صحیح هر ردیف را بررسی کنید. قیمت می‌تواند خالی باشد.",
        );
      set(await r.json());
      show(false);
    } catch (e) {
      fail(e.message);
    } finally {
      wait(false);
    }
  }
  function sourceList(list, select) {
    return list.map((m) => (
      <button
        className="measure"
        key={m.id}
        onClick={() => select(m)}
        disabled={(edit ? items : data.items).some((i) => i.source === m.id)}
      >
        <span>
          <b>{names[m.candidate]}</b>
          <bdi>{m.name}</bdi>
        </span>
        <strong>
          {fmt(m.quantity)} {unitNames[m.unit]}
        </strong>
        <Plus size={15} />
      </button>
    ));
  }
  return (
    <section className="details estimate">
      <h2>
        <Calculator size={18} />
        متره و برآورد
      </h2>
      <div className="detailbody">
        <div className="summary">
          <small>جمع اقلام قیمت‌گذاری‌شده</small>
          <strong>
            {data.items.length > data.unpriced_count
              ? num(data.priced_subtotal) + " تومان"
              : "هنوز قیمتی ثبت نشده"}
          </strong>
          <span>
            {num(data.items.length)} ردیف انتخابی · {num(data.unpriced_count)}{" "}
            بدون قیمت
          </span>
        </div>
        <button className="primary" onClick={() => start()}>
          ویرایش متره و قیمت‌ها
        </button>
        {data.items.map((r, i) => (
          <div className="pair" key={i}>
            <span>{r.name}</span>
            <bdi>
              {fmt(r.quantity)} {unitNames[r.unit]}
            </bdi>
          </div>
        ))}
        <h3>مقادیر کل فایل (همهٔ نماها)</h3>
        <p>قبل از قیمت‌گذاری، مقیاس و تکرار جزئیات در نماها را بررسی کنید.</p>
        {sourceList(sources.slice(0, 6), start)}
        <button className="more" onClick={() => start()}>
          همهٔ مقادیر ({num(sources.length)})
        </button>
        <a download={job.filename + ".estimate.json"} href={url}>
          <Download size={15} />
          دادهٔ متره برای عامل هوشمند
        </a>
        <button className="more" onClick={() => toggle(true)}>
          مشخصات فنی فایل
        </button>
      </div>
      {edit && (
        <div className="overlay billShade">
          <section role="dialog" aria-label="ویرایش متره" className="bill">
            <header>
              <b>
                متره و برآورد هزینه · <bdi>{job.filename}</bdi>
              </b>
              <button
                disabled={busy}
                aria-label="بستن"
                onClick={() => {
                  if (
                    JSON.stringify(items) !==
                      JSON.stringify(
                        data.items.map((r) => ({ ...r, rate: r.rate ?? "" })),
                      ) &&
                    !confirm("تغییرات ذخیره نشده کنار گذاشته شوند؟")
                  )
                    return;
                  show(false);
                }}
              >
                <X size={19} />
              </button>
            </header>
            <div className="billGrid">
              <div className="choices">
                <h3>برداشت از نقشه</h3>
                <input
                  aria-label="جست‌وجوی مقادیر"
                  placeholder="نام بلوک، لایه یا نوع متره"
                  value={search}
                  onChange={(e) => filter(e.target.value)}
                />
                <p>
                  تعداد درج بلوک با تعداد واقعی اجرا ممکن است متفاوت باشد. طول
                  شامل دورخط‌هاست و مساحت‌ها بدون کسر هم‌پوشانی جمع شده‌اند.
                </p>
                {!data.metres_per_unit && (
                  <p role="alert">
                    واحد نقشه نامشخص است. طول و مساحت را دستی وارد کنید.
                  </p>
                )}
                {sourceList(opts, add)}
                {!opts.length && <p>مقداری پیدا نشد.</p>}
              </div>
              <div className="billMain">
                <div className="billTop">
                  <h3>اقلام انتخابی ({num(items.length)})</h3>
                  <button onClick={() => add()}>
                    <Plus size={16} />
                    ردیف دستی
                  </button>
                </div>
                {!items.length && (
                  <div className="empty">
                    یک مقدار از نقشه انتخاب کنید یا برای مصالح، دستمزد و سایر
                    هزینه‌ها ردیف دستی بسازید.
                  </div>
                )}
                {items.map((r, i) => {
                  const m = sources.find((a) => a.id === r.source);
                  return (
                    <div className="billRow" key={i}>
                      <label>
                        شرح کار
                        <input
                          aria-label="شرح کار"
                          value={r.name}
                          maxLength={160}
                          onChange={(e) => patch(i, "name", e.target.value)}
                        />
                      </label>
                      <label>
                        مقدار
                        <input
                          aria-label="مقدار"
                          inputMode="decimal"
                          value={r.quantity}
                          onChange={(e) =>
                            patch(i, "quantity", digits(e.target.value))
                          }
                        />
                      </label>
                      <label>
                        واحد
                        <select
                          value={r.unit}
                          onChange={(e) => patch(i, "unit", e.target.value)}
                        >
                          {Object.entries(unitNames).map(([k, v]) => (
                            <option key={k} value={k}>
                              {v}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label>
                        بهای واحد (تومان)
                        <input
                          aria-label="بهای واحد"
                          inputMode="numeric"
                          placeholder="بدون قیمت"
                          value={r.rate}
                          onChange={(e) =>
                            patch(i, "rate", digits(e.target.value))
                          }
                        />
                      </label>
                      <button
                        aria-label="حذف ردیف"
                        onClick={() => change(items.filter((_, j) => j !== i))}
                      >
                        <Trash2 size={16} />
                      </button>
                      <small>
                        {m
                          ? "مبنای نقشه · " +
                            describe(m) +
                            " · " +
                            fmt(m.quantity) +
                            " " +
                            unitNames[m.unit]
                          : "ورود دستی"}
                      </small>
                      <strong>
                        {totals[i] === null
                          ? "بدون قیمت"
                          : totals[i].toLocaleString("fa-IR") + " تومان"}
                      </strong>
                    </div>
                  );
                })}
              </div>
            </div>
            <div className="billBottom">
              <div>
                <b>
                  جمع ردیف‌های قیمت‌دار · {sum.toLocaleString("fa-IR")} تومان
                </b>
                <small>
                  {num(missing)} ردیف بدون قیمت · این مبلغ فقط شامل اقلام
                  انتخابی قیمت‌دار است.
                </small>
                {error && <p role="alert">{error}</p>}
              </div>
              <button className="primary" disabled={busy} onClick={save}>
                {busy ? "در حال ذخیره…" : "ذخیره برآورد"}
              </button>
            </div>
          </section>
        </div>
      )}
    </section>
  );
}
