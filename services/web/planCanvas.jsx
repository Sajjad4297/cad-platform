import React, { useLayoutEffect, useRef, useState } from "react";
import { Maximize, Minus, Plus, ZoomIn } from "lucide-react";
import "./planCanvas.css";

const limit = (v, min, max) => Math.max(min, Math.min(v, max));
const MAX = 64;
const percent = new Intl.NumberFormat("fa-IR", {
  style: "percent",
  maximumFractionDigits: 0,
});

// Convert the selected object's CAD bounds to SVG coordinates, including door swings.
function selectionBox(obj) {
  if (!obj) return null;
  const pts = obj.point
    ? [obj.point]
    : obj.bounds
      ? [obj.bounds.slice(0, 2), obj.bounds.slice(2)]
      : [obj.start, obj.end, ...(obj.swings || []).flat()];
  const xs = pts.map((p) => p[0]),
    ys = pts.map((p) => -p[1]);
  const x = Math.min(...xs),
    y = Math.min(...ys);
  const w = Math.max(...xs) - x,
    h = Math.max(...ys) - y;
  const pad = Math.max(w, h, obj.thickness || 0) * 0.32;
  return { x: x + w / 2, y: y + h / 2, w: w + 2 * pad, h: h + 2 * pad };
}

function gesture(points) {
  const [a, b] = points.values();
  if (!b) return { ...a, span: 0 };
  return {
    x: (a.x + b.x) / 2,
    y: (a.y + b.y) / 2,
    span: Math.hypot(a.x - b.x, a.y - b.y),
  };
}

export function PlanCanvas({ title, frame, target, children }) {
  const svg = useRef(null);
  const pointers = useRef(new Map());
  const moved = useRef(false);
  const [size, resize] = useState({ width: 1, height: 1 });
  // null follows the complete drawing, "selection" follows the inspector.
  const [camera, setCamera] = useState(null);
  const [left, top, w, h] = frame;
  const { width, height } = size;
  const units = Math.max(w / width, h / height);
  const home = { x: left + w / 2, y: top + h / 2, z: 1 };
  const box = selectionBox(target);
  const selected = box && {
    x: box.x,
    y: box.y,
    z: limit(units / Math.max(box.w / width, box.h / height), 1, MAX),
  };
  const resolve = (value) =>
    value === "selection" ? selected || home : value || home;
  const view = resolve(camera);
  const vw = (units * width) / view.z,
    vh = (units * height) / view.z;

  useLayoutEffect(() => {
    const observer = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect;
      if (width && height) resize({ width, height });
    });
    observer.observe(svg.current);
    return () => observer.disconnect();
  }, []);

  // Keep the CAD coordinate under the old pointer at the new pointer, even
  // when pinch and translation happen in the same event.
  function transform(ratio, from, to = from) {
    setCamera((previous) => {
      const v = resolve(previous);
      const z = limit(v.z * ratio, 1, MAX);
      if (z === 1) return null;
      const x = v.x + units * (from.x / v.z - to.x / z);
      const y = v.y + units * (from.y / v.z - to.y / z);
      const dx = Math.max(w / 2, (width * units * (1 - 1 / z)) / 2);
      const dy = Math.max(h / 2, (height * units * (1 - 1 / z)) / 2);
      return {
        x: limit(x, home.x - dx, home.x + dx),
        y: limit(y, home.y - dy, home.y + dy),
        z,
      };
    });
  }
  function position(e) {
    const rect = svg.current.getBoundingClientRect();
    return {
      x: e.clientX - rect.left - rect.width / 2,
      y: e.clientY - rect.top - rect.height / 2,
    };
  }
  useLayoutEffect(() => {
    const node = svg.current;
    function wheel(e) {
      if (!e.deltaY) return;
      e.preventDefault();
      const pixels =
        e.deltaY * (e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? height : 1);
      transform(
        Math.exp(limit(-pixels * (e.ctrlKey ? 0.009 : 0.0025), -0.7, 0.7)),
        position(e),
      );
    }
    node.addEventListener("wheel", wheel, { passive: false });
    return () => node.removeEventListener("wheel", wheel);
  });

  function down(e) {
    if (e.button !== 0 || pointers.current.size >= 2) return;
    if (!pointers.current.size) moved.current = false;
    pointers.current.set(e.pointerId, position(e));
    // Capture on the original target so ordinary clicks still select objects.
    e.target.setPointerCapture(e.pointerId);
    if (pointers.current.size === 2) moved.current = true;
  }
  function move(e) {
    const points = pointers.current;
    if (!points.has(e.pointerId)) return;
    const p = position(e),
      before = gesture(points);
    if (!moved.current && Math.hypot(p.x - before.x, p.y - before.y) < 4)
      return;
    moved.current = true;
    points.set(e.pointerId, p);
    const after = gesture(points);
    transform(
      before.span && after.span ? after.span / before.span : 1,
      before,
      after,
    );
  }
  function end(e) {
    pointers.current.delete(e.pointerId);
  }
  const center = { x: 0, y: 0 };
  function key(e) {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const arrows = {
      ArrowLeft: [75, 0],
      ArrowRight: [-75, 0],
      ArrowUp: [0, 75],
      ArrowDown: [0, -75],
    };
    if (e.key === "0" || e.key === "Home") setCamera(null);
    else if (e.key === "+" || e.key === "=") transform(1.5, center);
    else if (e.key === "-") transform(1 / 1.5, center);
    else if (Object.hasOwn(arrows, e.key)) {
      const [x, y] = arrows[e.key];
      transform(1, center, { x, y });
    } else return;
    e.preventDefault();
  }
  return (
    <>
      <div className="regionName planHeader">
        <bdi>{title || "کل نقشه"}</bdi>
        <div className="planTools" role="group" aria-label="بزرگ‌نمایی نقشه">
          <button
            disabled={!box}
            aria-pressed={camera === "selection"}
            onClick={() =>
              setCamera(camera === "selection" ? null : "selection")
            }
          >
            <ZoomIn size={16} />
            نمای نزدیک
          </button>
          <button
            aria-label="نمای کامل"
            title="نمای کامل (۰)"
            onClick={() => setCamera(null)}
          >
            <Maximize size={17} />
          </button>
          <div dir="ltr" className="planSteps">
            <button
              aria-label="کوچک‌نمایی"
              disabled={view.z <= 1}
              onClick={() => transform(1 / 1.5, center)}
            >
              <Minus size={18} />
            </button>
            <span>{percent.format(view.z)}</span>
            <button
              aria-label="بزرگ‌نمایی"
              disabled={view.z >= MAX}
              onClick={() => transform(1.5, center)}
            >
              <Plus size={18} />
            </button>
          </div>
        </div>
      </div>
      <div className="crop planCrop">
        <svg
          ref={svg}
          tabIndex={0}
          aria-label="نقشهٔ عناصر"
          onKeyDown={key}
          viewBox={[view.x - vw / 2, view.y - vh / 2, vw, vh].join(" ")}
          onPointerDown={down}
          onPointerMove={move}
          onPointerUp={end}
          onLostPointerCapture={end}
          onPointerCancel={end}
          onClickCapture={(e) => {
            if (moved.current && e.detail) e.stopPropagation();
          }}
          onDoubleClick={(e) => {
            if (!moved.current) transform(2, position(e));
          }}
        >
          {children}
        </svg>
      </div>
    </>
  );
}
