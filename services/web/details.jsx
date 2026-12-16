import React from "react";
import { ListTree, Layers, Blocks, FileText, Info } from "lucide-react";
export const num = (n) =>
  n.toLocaleString("fa-IR", { maximumFractionDigits: 2 });
export const size = (n) =>
  n < 1024
    ? num(n) + " بایت"
    : n < 1048576
      ? num(n / 1024) + " کیلوبایت"
      : num(n / 1048576) + " مگابایت";
export const status = (s) =>
  ({
    complete: "آماده",
    failed: "ناموفق",
    parser: "در صف خواندن",
    parser_running: "در حال خواندن",
    geometry: "در صف تحلیل",
    geometry_running: "در حال تحلیل",
  })[s];
const units = [
  "نامشخص",
  "اینچ",
  "فوت",
  "مایل",
  "میلی‌متر",
  "سانتی‌متر",
  "متر",
  "کیلومتر",
  "میکرواینچ",
  "میل",
  "یارد",
  "آنگستروم",
  "نانومتر",
  "میکرومتر",
  "دسی‌متر",
  "دکامتر",
  "هکتومتر",
  "گیگامتر",
  "واحد نجومی",
  "سال نوری",
  "پارسک",
  "فوت نقشه‌برداری آمریکا",
  "اینچ نقشه‌برداری آمریکا",
  "یارد نقشه‌برداری آمریکا",
  "مایل نقشه‌برداری آمریکا",
];
const labels = {
  LINE: "خط",
  CIRCLE: "دایره",
  ARC: "کمان",
  LWPOLYLINE: "چندخطی سبک",
  POLYLINE: "چندخطی",
  INSERT: "درج بلوک",
  TEXT: "متن",
  MTEXT: "متن چندخطی",
  POINT: "نقطه",
  ELLIPSE: "بیضی",
  HATCH: "هاشور",
  DIMENSION: "اندازه‌گذاری",
  SPLINE: "منحنی",
};
function Item({ name, value }) {
  return (
    <div className="pair">
      <span>{name}</span>
      <bdi>{value}</bdi>
    </div>
  );
}
function Group({ icon: Icon, title, children }) {
  return (
    <div className="group">
      <strong>
        <Icon size={16} />
        {title}
      </strong>
      {children}
    </div>
  );
}
export default function Details({ job, cad, geo, error }) {
  const layers = new Map(),
    texts = [];
  for (const e of cad?.entities || []) {
    layers.set(e.layer, (layers.get(e.layer) || 0) + 1);
    if (e.text?.trim()) texts.push(e.text);
  }
  const blocks = Object.keys(cad?.blocks || {});
  const omitted = Object.entries(cad?.omitted_geometry_counts || {});
  return (
    <section className="details" aria-label="اطلاعات نقشه">
      <h2>
        <Info size={18} />
        اطلاعات نقشه
      </h2>
      <div className="detailbody">
        <Item name="نوع فایل" value={job.format.toUpperCase()} />
        <Item name="حجم فایل" value={size(job.bytes)} />
        <Item
          name="تاریخ بارگذاری"
          value={new Date(job.created).toLocaleDateString("fa-IR")}
        />
        <Item name="وضعیت" value={status(job.state)} />
        {error && <p role="alert">{error}</p>}
        {cad && (
          <>
            <Item
              name={job.format === "dwg" ? "نسخهٔ DXF تبدیل‌شده" : "نسخهٔ DXF"}
              value={cad.dxf_version}
            />
            <Item
              name="واحد نقشه"
              value={units[cad.units.code] || cad.units.name}
            />
            <Item name="تعداد بلوک‌ها" value={num(blocks.length)} />
            <Group
              icon={ListTree}
              title={"عناصر نقشه (" + num(cad.entities.length) + ")"}
            >
              {Object.entries(cad.counts).map(([k, n]) => (
                <Item
                  key={k}
                  name={
                    <>
                      {labels[k]} <bdi className="kind">{k}</bdi>
                    </>
                  }
                  value={num(n)}
                />
              ))}
            </Group>
            {geo?.faces && (
              <Group icon={Blocks} title="تحلیل هندسی">
                <Item name="مسیرها" value={num(geo.linework.length)} />
                <Item name="ناحیه‌های بسته" value={num(geo.faces.length)} />
                {geo.faces.length > 0 && (
                  <Item
                    name="مساحت بزرگ‌ترین ناحیه"
                    value={
                      num(geo.faces.reduce((a, f) => Math.max(a, f.area), 0)) +
                      (geo.units === "m" ? " متر مربع" : " واحد مربع")
                    }
                  />
                )}
              </Group>
            )}
            <Group
              icon={Layers}
              title={"لایه‌ها (" + num(cad.layers.length) + ")"}
            >
              {cad.layers.map((l) => (
                <Item
                  key={l}
                  name={<bdi>{l}</bdi>}
                  value={num(layers.get(l) || 0)}
                />
              ))}
            </Group>
            {texts.length > 0 && (
              <Group icon={FileText} title="متن‌های نقشه">
                {texts.map((v, i) => (
                  <div dir="auto" className="label" key={i}>
                    {v}
                  </div>
                ))}
              </Group>
            )}
            {blocks.length > 0 && (
              <Group icon={Blocks} title="نام بلوک‌ها">
                {blocks.map((v) => (
                  <div className="label" dir="auto" key={v}>
                    {v}
                  </div>
                ))}
              </Group>
            )}
            {omitted.length > 0 && (
              <Group icon={Info} title="هندسه‌های استخراج‌نشده">
                {omitted.map(([k, n]) => (
                  <Item key={k} name={k} value={num(n)} />
                ))}
              </Group>
            )}
          </>
        )}
      </div>
    </section>
  );
}
