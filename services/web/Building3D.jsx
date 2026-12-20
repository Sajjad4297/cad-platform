import React, { useEffect, useRef, useState } from "react";
import * as T from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import {
  Box,
  Download,
  X,
  RotateCcw,
  Plus,
  Minus,
  Layers,
  Scan,
} from "lucide-react";
import {
  makeBuilding,
  disposeBuilding,
  exportBuilding,
} from "./geometry3d.mjs";
import "./building3d.css";

const number = (n) => n.toLocaleString("fa-IR", { maximumFractionDigits: 2 });
const accents = [0x40bba3, 0x77a5e2, 0xe89c58, 0xab86df, 0xd77e87];
function openScene(canvas, b) {
  const renderer = new T.WebGLRenderer({
    canvas,
    antialias: true,
    alpha: true,
    preserveDrawingBuffer: true,
  });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFSoftShadowMap;
  const scene = new T.Scene(),
    camera = new T.OrthographicCamera(-1, 1, 1, -1, 0.01, 600);
  const controls = new OrbitControls(camera, canvas);
  controls.maxPolarAngle = Math.PI * 0.495;
  controls.screenSpacePanning = true;
  controls.zoomToCursor = true;
  const sun = new T.DirectionalLight(0xfff1db, 2.15);
  sun.position.set(-18, 33, 17);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, {
    left: -30,
    right: 30,
    top: 40,
    bottom: -32,
    far: 110,
  });
  sun.shadow.camera.updateProjectionMatrix();
  sun.shadow.normalBias = 0.024;
  sun.shadow.bias = -0.00015;
  const fill = new T.DirectionalLight(0xc4e2ff, 0.7);
  fill.position.set(10, 9, -15);
  scene.add(
    new T.HemisphereLight(0xf5faff, 0xc2c1c2, 1.55),
    sun,
    fill,
    b.model,
  );
  const ground = new T.Mesh(
    new T.PlaneGeometry(220, 220),
    new T.ShadowMaterial({ opacity: 0.14 }),
  );
  ground.rotation.x = -Math.PI / 2;
  ground.receiveShadow = true;
  const grid = new T.GridHelper(100, 100, 0xa2b5b8, 0xa2b5b8);
  grid.material.transparent = true;
  grid.material.opacity = 0.22;
  scene.add(ground, grid);
  const colors = accents.map((color) => new T.MeshStandardMaterial({ color }));
  let bounds,
    dir = new T.Vector3(-1, 0.87, 1.05),
    frame = 0,
    dirty = true,
    disposed = false;
  const render = () => {
    frame = 0;
    if (disposed || !bounds) return;
    renderer.shadowMap.autoUpdate = false;
    renderer.shadowMap.needsUpdate = dirty;
    renderer.render(scene, camera);
    dirty = false;
  };
  function request() {
    if (!frame) frame = requestAnimationFrame(render);
  }
  controls.addEventListener("change", request);
  controls.addEventListener("end", () => {
    dir = camera.position.clone().sub(controls.target).normalize();
  });
  function fit(direction = dir) {
    dir = direction.clone().normalize();
    const center = bounds.getCenter(new T.Vector3());
    controls.target.copy(center);
    camera.position.copy(center).addScaledVector(dir, 100);
    camera.lookAt(center);
    camera.updateMatrixWorld();
    const size = bounds
      .clone()
      .applyMatrix4(camera.matrixWorldInverse)
      .getSize(new T.Vector3());
    camera.zoom =
      Math.min(
        (camera.right - camera.left) / size.x,
        (camera.top - camera.bottom) / size.y,
      ) * 0.9;
    controls.minZoom = camera.zoom * 0.35;
    controls.maxZoom = camera.zoom * 16;
    camera.updateProjectionMatrix();
    controls.update();
    request();
  }
  function resize() {
    const w = canvas.clientWidth,
      h = canvas.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    Object.assign(camera, {
      left: -w / 2,
      right: w / 2,
      top: h / 2,
      bottom: -h / 2,
    });
    if (bounds) fit(camera.position.clone().sub(controls.target));
  }
  const observer = new ResizeObserver(resize);
  observer.observe(canvas);
  resize();
  function show({ floor, gap, roof, highlight, walls, columns }) {
    const focus = Number(floor);
    bounds = new T.Box3();
    b.floors.forEach((f, index) => {
      f.group.visible = focus < 0 || focus === index;
      f.group.position.y = f.y + (focus < 0 ? index * gap : 0);
      for (const [key, group] of Object.entries(f.parts)) {
        group.visible =
          key === "roof"
            ? roof && focus < 0
            : key === "columns"
              ? columns
              : ["walls", "lintels", "doors", "windows"].includes(key)
                ? walls
                : true;
      }
      f.parts.rooms?.children.forEach((o) => {
        if (o.userData.apartment)
          o.material = highlight
            ? colors[
                (index +
                  f.units.findIndex((u) => u.id === o.userData.apartment)) %
                  colors.length
              ]
            : b.mats.unit;
      });
      f.group.updateMatrixWorld(true);
      if (f.group.visible)
        for (const g of Object.values(f.parts))
          if (g.visible) bounds.expandByObject(g);
    });
    if (bounds.isEmpty()) bounds.setFromObject(b.model);
    ground.position.y = grid.position.y = bounds.min.y - 0.04;
    dirty = true;
    fit(dir);
  }
  return {
    show,
    fit: () => fit(new T.Vector3(-1, 0.87, 1.05)),
    top: () => fit(new T.Vector3(0, 1, 0.00001)),
    zoom(factor) {
      camera.zoom = T.MathUtils.clamp(
        camera.zoom * factor,
        controls.minZoom,
        controls.maxZoom,
      );
      camera.updateProjectionMatrix();
      request();
    },
    close() {
      disposed = true;
      cancelAnimationFrame(frame);
      observer.disconnect();
      controls.dispose();
      for (const o of [ground, grid]) {
        o.material.dispose();
        o.geometry.dispose();
      }
      colors.forEach((m) => m.dispose());
      sun.shadow.dispose();
      renderer.dispose();
    },
  };
}

export function Building3D({ data, close }) {
  const canvas = useRef(null),
    scene = useRef(null);
  const [building, ready] = useState(null),
    [error, fail] = useState(""),
    [busy, saving] = useState(false);
  const [settings, change] = useState({
    floor: -1,
    gap: 0,
    roof: true,
    highlight: false,
    walls: true,
    columns: true,
  });
  const update = (patch) => change((old) => ({ ...old, ...patch }));
  useEffect(() => {
    let b;
    try {
      b = makeBuilding(data);
      ready(b);
      scene.current = openScene(canvas.current, b);
    } catch (e) {
      fail(
        b
          ? "نمایش سه‌بعدی به WebGL 2 نیاز دارد. می‌توانید فایل مدل را دریافت کنید."
          : e.message,
      );
    }
    const key = (e) => {
      if (e.key === "Escape") close();
    };
    window.addEventListener("keydown", key);
    return () => {
      window.removeEventListener("keydown", key);
      scene.current?.close();
      if (b) disposeBuilding(b.model, b.mats);
    };
  }, [data]);
  useEffect(() => {
    if (building) scene.current?.show(settings);
  }, [building, settings]);
  async function save() {
    saving(true);
    let full;
    try {
      full = makeBuilding(data);
      const bytes = await exportBuilding(full.model);
      const url = URL.createObjectURL(
        new Blob([bytes], { type: "model/gltf-binary" }),
      );
      const link = document.createElement("a");
      link.href = url;
      link.download = "Planform-building.glb";
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 30000);
    } catch (e) {
      fail("ساخت فایل ناموفق بود. " + e.message);
    } finally {
      if (full) disposeBuilding(full.model, full.mats);
      saving(false);
    }
  }
  const floors = building?.floors || [];
  const visible = floors.filter(
    (f, i) => settings.floor < 0 || settings.floor === i,
  );
  const vertical = data.reconstruction?.vertical;
  const balconyOffset = (vertical?.matches ?? []).reduce(
    (max, m) =>
      m.kind === "balcony" ? Math.max(max, Math.abs(m.offset_m)) : max,
    0,
  );
  const count = (k) => number(visible.reduce((s, f) => s + f.stats[k], 0));
  return (
    <div className="modelMask" dir="rtl">
      <section
        role="dialog"
        aria-modal="true"
        aria-label="مدل سه‌بعدی ساختمان"
        className="modelPanel"
      >
        <div className="modelHead">
          <strong>
            <Box size={22} />
            مدل سه‌بعدی ساختمان
          </strong>
          <button
            className="saveGLB"
            disabled={!building || busy}
            onClick={save}
          >
            <Download size={16} />
            {busy ? "در حال ساخت…" : "دریافت GLB کامل"}
          </button>
          {close && (
            <button onClick={close} aria-label="بستن مدل">
              <X size={19} />
            </button>
          )}
        </div>
        <div className="modelViewport">
          <canvas ref={canvas} aria-label="نمای قابل چرخش ساختمان" />
          {error && <p role="alert">{error}</p>}
          <div className="modelTools">
            <button
              title="نمای اولیه"
              aria-label="نمای اولیه"
              onClick={() => scene.current?.fit()}
            >
              <RotateCcw size={17} />
            </button>
            <button
              title="نمای بالا"
              aria-label="نمای بالا"
              onClick={() => scene.current?.top()}
            >
              <Scan size={18} />
            </button>
            <button
              aria-label="بزرگ‌نمایی"
              onClick={() => scene.current?.zoom(1.35)}
            >
              <Plus size={17} />
            </button>
            <button
              aria-label="کوچک‌نمایی"
              onClick={() => scene.current?.zoom(0.74)}
            >
              <Minus size={17} />
            </button>
          </div>
          <span className="modelHint">
            چرخش با کشیدن · جابه‌جایی با کلیک راست · زوم با چرخ ماوس یا دو انگشت
          </span>
        </div>
        <div className="modelOpts">
          <strong>
            <Layers size={17} /> نمایش طبقات
          </strong>
          <select
            aria-label="انتخاب طبقه"
            value={settings.floor}
            onChange={(e) => update({ floor: +e.target.value })}
          >
            <option value={-1}>
              کل ساختمان · {number(floors.length)} طبقه
            </option>
            {floors.map((f, i) => (
              <option key={i} value={i}>
                {f.name} · {number(f.y)} متر
              </option>
            ))}
          </select>
          <label>
            فاصلهٔ نمای انفجاری <b>{number(settings.gap)} متر</b>
          </label>
          <input
            type="range"
            min="0"
            max="5"
            step=".5"
            aria-label="فاصلهٔ نمای انفجاری"
            disabled={settings.floor >= 0}
            value={settings.gap}
            onChange={(e) => update({ gap: +e.target.value })}
          />
          {Object.entries({
            roof: "سقف بام",
            walls: "دیوارها و بازشوها",
            columns: "ستون‌ها",
            highlight: "رنگ‌بندی واحدها",
          }).map(([key, label]) => (
            <label key={key}>
              <input
                type="checkbox"
                disabled={key === "roof" && settings.floor >= 0}
                checked={
                  settings[key] && (key !== "roof" || settings.floor < 0)
                }
                onChange={(e) => update({ [key]: e.target.checked })}
              />
              {label}
            </label>
          ))}
          <div className="modelStats">
            <span>{count("doors")} در</span>
            <span>{count("windows")} پنجره</span>
            <span>{count("columns")} ستون</span>
            <span>{count("units")} واحد پیشنهادی</span>
          </div>
          {vertical && (
            <small>
              {number(vertical.sections.length)} مقطع و{" "}
              {number(vertical.facades.length)} نما
              {vertical.slab_m && (
                <> · ضخامت سقف {number(vertical.slab_m * 100)} سانتی‌متر</>
              )}
              {vertical.parapet_m && (
                <> · جان‌پناه {number(vertical.parapet_m * 100)} سانتی‌متر</>
              )}
              <br />
              تطبیق تقریبی با تیپ بازشوها‌ · {count("matchedWindows")} پنجره و{" "}
              {count("matchedDoors")} در
              {vertical.registrations?.length > 0 && (
                <>
                  <br />
                  تطبیق مکانی · {count("linked")} پنجره و {count("balconies")}{" "}
                  بالکن پیشنهادی
                  <br />
                  {count("unresolved")} بازشوی نما بدون تطبیق
                  <br />
                  موقعیت بالکن از پلان و ارتفاع لبه از نما برآورد شده است.
                  {balconyOffset > 0.45 && (
                    <>
                      <br />
                      اختلاف افقی بالکن در پلان و نما تا {number(
                        balconyOffset,
                      )}{" "}
                      متر است.
                    </>
                  )}
                </>
              )}
            </small>
          )}
          <small>
            مدل شماتیک است. ابعاد بازشوهای بدون تطبیق، مسیر پله و شکل بام
            تخمینی‌اند. خروجی GLB شامل همهٔ طبقات در تراز اصلی است.
          </small>
          {floors.some((f) => f.assumed) && (
            <small>برای ترازهای نامشخص ارتفاع ۳ متر فرض شده است.</small>
          )}
          {data.reconstruction?.warnings?.length > 0 && (
            <small>
              اختلاف تراز در نقشه‌ها وجود دارد. ترازهای نوشته‌شده در پلان مبنا
              هستند.
            </small>
          )}
        </div>
      </section>
    </div>
  );
}
