import React, { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useApp } from "../context.js";

// 16-unit strokes shared by the whole window.
export const ICON_PATHS = {
  documento: "M4 2h5.5L12 4.5V14H4zM9.5 2v2.5H12M6 8h4M6 10.5h4", carpeta: "M2 4h4l1.5 1.5H14v7.5H2z", herramienta: "M9.6 4.2a3 3 0 0 0 3.6 3.6l.6 2.2-5.4 3.6a1.9 1.9 0 0 1-2.7-2.7l3.6-5.4zM9.6 4.200l2-2 2.200 2.200-.6 3.400",
  ley: "M8 2.500v11M5 13.500h6M3 4.500h10M4.500 4.500l-2 4.500a2 2 0 0 0 4 0zM11.500 4.500l-2 4.500a2 2 0 0 0 4 0z", ajustes: "M2.500 4.500h6M11.500 4.500h2M2.500 11.500h2M7.500 11.500h6M10 3v3M6 10v3",
  lista: "M2.500 4h11M2.500 8h11M2.500 12h11", buscar: "M7 2.500a4.500 4.500 0 1 0 0 9 4.500 4.500 0 0 0 0-9M10.300 10.300l3.200 3.200", tema: "M8 2.500a5.500 5.500 0 1 0 0 11zM8 2.500a5.500 5.500 0 0 1 0 11",
  deshacer: "M5.500 3 2.500 6l3 3M2.800 6H9a4 4 0 0 1 0 8H6", mas: "M8 3v10M3 8h10", x: "M4 4l8 8M12 4l-8 8", atras: "M10 3.500 5.500 8l4.500 4.500", sigue: "M6 3.500 10.500 8 6 12.500", abajo: "M3.500 6 8 10.500 12.500 6",
  puntos: "M3.500 8h.1M8 8h.1M12.500 8h.1", ok: "M3.500 8.500l3 3 6-7", papelera: "M3 4.500h10M6 4.500V3h4v1.500M4.500 4.500l.6 9h5.800l.6-9", ojo: "M1.500 8S4 3.800 8 3.800 14.500 8 14.500 8 12 12.200 8 12.200 1.500 8 1.500 8zM8 6.200a1.800 1.800 0 1 0 0 3.600 1.800 1.800 0 0 0 0-3.600",
  reloj: "M8 2.500a5.500 5.500 0 1 0 0 11 5.500 5.500 0 0 0 0-11M8 5v3.200l2.200 1.300", correo: "M2.500 4h11v8.500h-11zM2.500 4.500 8 9l5.500-4.500", plazo: "M2.500 3.500h11v10h-11zM2.500 6.500h11M5.500 2v2.500M10.500 2v2.500", archivo: "M2.500 3h11v3h-11zM3.500 6v7.500h9V6M6.500 9h3",
  fuera: "M9 3h4v4M13 3 7.500 8.500M11 9.500V13H3V5h3.500", lapiz: "M10.500 2.500l3 3-7.500 7.500H3v-3z", copiar: "M5.500 5.500h8v8h-8zM10.500 5.500v-3h-8v8h3", girar: "M13 8a5 5 0 1 1-1.500-3.500M13 2.500v2.700h-2.700", mira: "M8 1.500v3M8 11.500v3M1.500 8h3M11.500 8h3M8 5.500a2.500 2.500 0 1 0 0 5 2.500 2.500 0 0 0 0-5",
  enlace: "M6.800 9.200a2.600 2.600 0 0 0 3.700 0l2-2a2.600 2.600 0 0 0-3.700-3.700l-.8.8M9.200 6.800a2.600 2.600 0 0 0-3.700 0l-2 2a2.600 2.600 0 0 0 3.700 3.700l.8-.8", enviar: "M2.500 8 13.500 3l-3.500 10.500-2.500-4z", comparar: "M2.500 3h4.500v10H2.500zM9 3h4.500v10H9zM4 6h1.500M10.500 6H12M4 8.500h1.500M10.500 8.500H12", subir: "M8 11V3M4.500 6 8 2.500 11.500 6M3 13.500h10",
};
export function Icon16({ n, size = 16, className = "" }) {
  return <svg className={`k-ic ${className}`} width={size} height={size} viewBox="0 0 16 16" aria-hidden="true"><path d={ICON_PATHS[n] || ICON_PATHS.documento} /></svg>;
}

const focusable = "button:not([disabled]),[href],input:not([disabled]),select,textarea,[tabindex]:not([tabindex='-1'])";
// Focus goes in when a layer opens, stays inside, and returns to where it was.
export function useLayer(ref, onClose, { first = focusable, trap = true } = {}) {
  const close = useRef(onClose);
  close.current = onClose;
  useEffect(() => {
    const before = document.activeElement;
    const node = ref.current;
    (node?.querySelector("[data-first]") || node?.querySelector(first))?.focus({ preventScroll: true });
    const onKey = (event) => {
      if (event.key === "Escape") { event.preventDefault(); event.stopPropagation(); close.current(); return; }
      if (event.key !== "Tab" || !trap || !node) return;
      const all = [...node.querySelectorAll(focusable)].filter((el) => el.offsetParent !== null);
      if (!all.length) return;
      const edge = event.shiftKey ? all[0] : all[all.length - 1];
      if (document.activeElement === edge || !node.contains(document.activeElement)) { event.preventDefault(); (event.shiftKey ? all[all.length - 1] : all[0]).focus(); }
    };
    document.addEventListener("keydown", onKey, true);
    return () => { document.removeEventListener("keydown", onKey, true); if (before?.isConnected) before.focus({ preventScroll: true }); };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
}

export const layer = (node) => createPortal(<div className="h k-capa">{node}</div>, document.body);

// items: [{ label, icon, keys, danger, disabled, run }] with null for a rule.
export function Menu({ at, items, onClose, label }) {
  const ref = useRef(null);
  const [pos, setPos] = useState(at);
  useLayer(ref, onClose, { first: "[role=menuitem]:not([disabled])" });
  useLayoutEffect(() => {
    const r = ref.current.getBoundingClientRect();
    setPos({ x: Math.max(6, Math.min(at.x - (at.right ? r.width : 0), innerWidth - r.width - 6)), y: at.y + r.height > innerHeight - 6 ? Math.max(6, (at.top ?? at.y) - r.height) : at.y });
  }, [at]);
  useEffect(() => {
    const out = (e) => { if (!ref.current?.contains(e.target)) onClose(); };
    document.addEventListener("pointerdown", out, true);
    return () => document.removeEventListener("pointerdown", out, true);
  }, [onClose]);
  const onKey = (e) => {
    if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
    e.preventDefault();
    const all = [...ref.current.querySelectorAll("[role=menuitem]:not([disabled])")];
    all[(all.indexOf(document.activeElement) + (e.key === "ArrowDown" ? 1 : -1) + all.length) % all.length]?.focus();
  };
  return layer(
    <div ref={ref} className="h-menu h-suelto" role="menu" aria-label={label} style={{ left: pos.x, top: pos.y }} onKeyDown={onKey}>
      {items.filter((it, i, a) => it || (i && i < a.length - 1 && a[i - 1])).map((it, i) => it ? (
        <button key={i} type="button" role="menuitem" className={`h-fila ${it.danger ? "k-peligro" : ""}`} disabled={it.disabled} onClick={() => { onClose(); it.run(); }}>
          {it.icon && <Icon16 n={it.icon} />}<span className="h-crece">{it.label}</span>{it.keys && <small>{it.keys}</small>}
        </button>
      ) : <hr key={i} />)}
    </div>,
  );
}

export function MenuButton({ items, label, icon = "puntos", className = "h-btn h-btn-0 h-btn-i", children }) {
  const [at, setAt] = useState(null);
  return (
    <>
      <button type="button" className={className} aria-haspopup="menu" aria-expanded={!!at} aria-label={children ? undefined : label} title={children ? undefined : label}
        onClick={(e) => { const r = e.currentTarget.getBoundingClientRect(); setAt({ x: r.right, y: r.bottom + 4, top: r.top - 4, right: true }); }}>{children || <Icon16 n={icon} />}</button>
      {at && <Menu at={at} items={typeof items === "function" ? items() : items} label={label} onClose={() => setAt(null)} />}
    </>
  );
}

const fold = (s) => String(s || "").normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
// groups: [{ title, items: [{ label, hint, icon, run }] }]; find(text) -> more items while typing.
export function Palette({ groups, find, onClose, placeholder, subject }) {
  const { t } = useApp();
  const ref = useRef(null);
  const [q, setQ] = useState("");
  const [at, setAt] = useState(0);
  const [found, setFound] = useState([]);
  useLayer(ref, onClose, { first: "input" });
  useEffect(() => {
    if (!find || q.trim().length < 2) { setFound([]); return undefined; }
    let alive = true;
    const timer = setTimeout(async () => { try { const r = await find(q.trim()); if (alive) setFound(r); } catch { if (alive) setFound([]); } }, 160);
    return () => { alive = false; clearTimeout(timer); };
  }, [q, find]);
  const shown = useMemo(() => {
    const words = fold(q).split(/\s+/).filter(Boolean);
    const out = groups.map((g) => ({ ...g, items: g.items.filter((it) => words.every((w) => fold(`${it.label} ${it.words || ""}`).includes(w))) }));
    if (found.length) out.splice(q ? 0 : out.length, 0, { title: t("nav_papers"), items: found });
    return out.filter((g) => g.items.length).map((g) => (q ? g : { ...g, items: g.items.slice(0, g.max || 99) }));
  }, [groups, q, found, t]);
  const flat = shown.flatMap((g) => g.items);
  useEffect(() => setAt(0), [q, found]);
  useEffect(() => { ref.current?.querySelector("[aria-selected=true]")?.scrollIntoView({ block: "nearest" }); }, [at]);
  const go = (it) => { if (!it || it.disabled) return; onClose(); it.run(); };
  const onKey = (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); setAt((i) => (i + (e.key === "ArrowDown" ? 1 : -1) + flat.length) % Math.max(1, flat.length)); }
    if (e.key === "Enter") { e.preventDefault(); go(flat[at]); }
  };
  let n = -1;
  return layer(
    <>
      <div className="h-velo" onPointerDown={onClose} />
      <div ref={ref} className="h-paleta h-suelto" role="dialog" aria-modal="true" aria-label={t("search_or_do")} onKeyDown={onKey}>
        {subject && <div className="k-pal-s">{subject}</div>}
        <input data-first value={q} onChange={(e) => setQ(e.target.value)} placeholder={placeholder || t("search_or_do")} aria-label={t("search_or_do")} role="combobox" aria-expanded="true" aria-controls="k-pal" autoComplete="off" spellCheck={false} />
        <div id="k-pal" className="k-pal-l" role="listbox">
          {shown.map((g) => <div key={g.title} role="group" aria-label={g.title}><h4>{g.title}</h4>{g.items.map((it) => { n += 1; const i = n; return (
            <button key={i} type="button" role="option" tabIndex={-1} aria-selected={i === at} disabled={it.disabled} className={`h-fila ${it.danger ? "k-peligro" : ""}`} onPointerMove={() => setAt(i)} onClick={() => go(it)}>
              {it.icon && <Icon16 n={it.icon} />}<span className="h-crece">{it.label}</span>{it.hint && <small>{it.hint}</small>}
            </button>); })}</div>)}
          {!flat.length && <div className="h-vacio"><b>{t("palette_none", { q })}</b></div>}
        </div>
      </div>
    </>,
  );
}
