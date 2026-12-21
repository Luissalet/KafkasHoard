import React, { useEffect, useRef } from "react";
import { useApp } from "../context.js";
import { rel } from "../format.js";
import { Icon16 } from "./kit.jsx";

export const SECTIONS = [
  { path: "", also: ["documentos", "revision", "plazos", "series"], key: "nav_papers", icon: "documento" },
  { path: "expedientes", key: "nav_dossiers", icon: "carpeta" },
  { path: "taller", key: "nav_workshop", icon: "herramienta" },
  { path: "leyes", key: "nav_law", icon: "ley" },
];
const isHere = (s, page) => s.path === page || (s.also || []).includes(page);

function TopBar({ title }) {
  const { t, route, openPalette, undoStack, undoLast, theme, setTheme, pane, setPane, dash } = useApp();
  const last = undoStack[undoStack.length - 1];
  return (
    <header className="h-barra h-arriba">
      <button type="button" className="h-btn h-btn-0 h-btn-i k-solo-m" aria-label={pane ? t("back") : t("open_sections")}
        onClick={() => setPane(pane ? "" : "lateral")}><Icon16 n={pane ? "atras" : "lista"} /></button>
      <a className="k-marca" href="#/"><i className="h-canal" /><b>Kafka</b></a>
      <nav className="k-sitio" aria-label={t("sections")}>
        {SECTIONS.map((s) => (
          <a key={s.path} href={`#/${s.path}`} aria-current={isHere(s, route.page) ? "page" : undefined}>{t(s.key)}</a>
        ))}
      </nav>
      <b className="k-solo-m h-crece k-corta">{title}</b>
      <button type="button" className="h-btn k-hacer" onClick={() => openPalette()}>
        <Icon16 n="buscar" /><span className="h-crece k-corta">{t("search_or_do")}</span><kbd className="h-tecl">Ctrl K</kbd>
      </button>
      <div className="k-fin">
        <button type="button" className="h-btn h-btn-0 h-btn-i k-solo-m" onClick={() => openPalette()} aria-label={t("search_or_do")}><Icon16 n="buscar" /></button>
        <button type="button" className="h-btn h-btn-0 h-btn-i" disabled={!last} onClick={undoLast} style={{ boxShadow: "none" }}
          aria-label={t("undo")} title={last ? `${t("undo")}: ${last.label}, Ctrl Z` : t("undo")}><Icon16 n="deshacer" /></button>
        <button type="button" className="h-btn h-btn-0 h-btn-i" onClick={() => setTheme(theme === "light" ? "dark" : "light")}
          aria-label={t("theme_toggle")} title={t("theme_toggle")}><Icon16 n="tema" /></button>
        <a className="h-btn h-btn-0 h-btn-i" href="#/ajustes" aria-current={route.page === "ajustes" ? "page" : undefined}
          aria-label={t("nav_settings")} title={t("nav_settings")}><Icon16 n="ajustes" /></a>
      </div>
      {dash?.counts?.overdue > 0 && <span className="k-sr" role="status">{t("badge_n", { n: dash.counts.overdue })}</span>}
    </header>
  );
}

function Working({ scheduler }) {
  const { t, uploading } = useApp();
  const lanes = Object.values(scheduler?.lanes || {});
  const current = lanes.map((l) => l.current).find(Boolean);
  const queue = lanes.reduce((n, l) => n + (l.queue || 0), 0);
  if (uploading) return <span>{t("reading_files")}</span>;
  if (!scheduler) return null;
  if (scheduler.enabled && scheduler.running && scheduler.paused) return <a href="#/ajustes?s=general">{t("sched_paused")}</a>;
  if (current) return <span>{t(`job_${current.kind || current}`) === `job_${current.kind || current}` ? t("sched_busy") : t(`job_${current.kind || current}`)}{queue ? `, ${t("sched_queue", { n: queue })}` : ""}</span>;
  return <span className="k-t3">{scheduler.enabled && scheduler.running ? t("nothing_running") : t("sched_off")}</span>;
}

function StatusBar({ status }) {
  const { t, lang, setLang, dash, health } = useApp();
  const mail = dash?.mail;
  return (
    <footer className="h-estado h-barra h-abajo">
      {status && <span aria-live="polite">{status}</span>}
      <Working scheduler={dash?.scheduler} />
      <span className="h-crece" />
      {health?.offline && <span>{t("offline_on")}</span>}
      {mail?.last_error ? <a href="#/ajustes?s=mail" title={mail.last_error}>{t("mail_failing")}</a>
        : mail?.last_scan_ts ? <a href="#/ajustes?s=mail">{t("mail_read_at", { when: rel(mail.last_scan_ts, lang) })}</a> : null}
      <button type="button" onClick={() => setLang(lang === "es" ? "en" : "es")}>{t("language")}</button>
    </footer>
  );
}

// The window of the app: bar, side panel, content, inspector and status. A page fills the parts it uses.
export default function Frame({ title, side, tools, notice, inspector, inspectorLabel, status, children, className = "", flat = false }) {
  const { t, route, pane, setPane, dash, dashError, refreshDash } = useApp();
  const here = useRef(route);
  useEffect(() => {
    if (here.current !== route) { here.current = route; if (pane === "lateral") setPane(""); }
  }, [route, pane, setPane]);
  // The assistant's button stands beside the inspector, never on its buttons.
  useEffect(() => {
    const root = document.documentElement;
    const place = () => {
      const narrow = window.innerWidth <= 760;
      const panel = narrow ? 0 : document.querySelector(".k-app > .h-inspector")?.offsetWidth || 0;
      root.style.setProperty("--hoard-copilot-right", `${panel + 12}px`);
      const below = narrow ? document.querySelector(".k-taller:not([data-ve=lateral]) > .h-inspector")?.offsetHeight || 0 : 0;
      root.style.setProperty("--hoard-copilot-bottom", narrow ? `${below + 64}px` : "38px");
    };
    place();
    window.addEventListener("resize", place);
    return () => window.removeEventListener("resize", place);
  });
  const missing = [!side && "lateral", !inspector && "inspector"].filter(Boolean).join(" ");
  return (
    <div className={`h-app k-app ${className}`} data-sin={missing} data-ve={pane || undefined}>
      <TopBar title={title} />
      {side && (
        <aside className="h-lateral h-panel" aria-label={t("filters")}>

          {side}
        </aside>
      )}
      <main id="main" className="h-centro" tabIndex={-1}>
        {tools && <div className="h-herr">{tools}</div>}
        {dashError && <div className="h-aviso k-aviso-x" role="alert"><span className="h-crece">{t(dash ? "stale" : "unreachable")}. {dashError.message}</span><button type="button" className="h-btn h-btn-0 h-btn-s" onClick={refreshDash}>{t("retry")}</button></div>}
        {notice}
        {flat ? children : <div className="h-rueda">{children}</div>}
      </main>
      {inspector && <aside className="h-inspector h-panel" aria-label={inspectorLabel || t("detail")}>{inspector}</aside>}
      <StatusBar status={status} />
      <nav className="k-abajo" aria-label={t("sections")}>
        {SECTIONS.map((s) => <a key={s.path} href={`#/${s.path}`} aria-current={isHere(s, route.page) ? "page" : undefined}><Icon16 n={s.icon} size={18} />{t(s.key)}</a>)}
      </nav>
    </div>
  );
}

export function SideGroup({ title, children, action }) {
  return <div className="k-grupo" role="group" aria-label={title}>{title && <h3>{title}{action}</h3>}{children}</div>;
}

export function SideRow({ href, onClick, here, n, icon, children, alert, ...rest }) {
  const inner = <>{icon && <Icon16 n={icon} />}<span className="h-crece">{children}</span>{n !== undefined && n !== null && <small className={alert && n ? "k-alerta" : ""}>{n}</small>}</>;
  return href ? <a className="h-fila" href={href} aria-current={here || undefined} {...rest}>{inner}</a>
    : <button type="button" className="h-fila" aria-pressed={!!here} onClick={onClick} {...rest}>{inner}</button>;
}
