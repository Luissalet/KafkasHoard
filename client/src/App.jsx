import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, errorText } from "./api.js";
import { installAppDock } from "./app-dock.js";
import { initialLang, makeT, saveLang } from "./i18n.js";
import { AppContext } from "./context.js";
import { setRefreshHandler } from "./copilot-context.js";
import { currentTheme, saveTheme } from "./theme.js";
import Dialogs from "./components/Dialogs.jsx";
import Gestures from "./components/Gestures.jsx";
import { ConfirmDialog } from "./components/ui.jsx";
import Papeles from "./pages/Papeles.jsx";
import Familia, { isFamilyRoute } from "./pages/Familia.jsx";
import Escritos from "./pages/Escritos.jsx";
import Expedientes from "./pages/Expedientes.jsx";
import Taller from "./pages/Taller.jsx";
import Leyes from "./pages/Leyes.jsx";
import Ajustes from "./pages/Ajustes.jsx";

export { useApp } from "./context.js";

const PAGES = { escritos: Escritos, expedientes: Expedientes, taller: Taller, leyes: Leyes, ajustes: Ajustes };
const VIEWS = ["plazos", "documentos", "escritos", "expedientes", "revision", "taller", "leyes", "ajustes"];

function useHashRoute() {
  const read = () => {
    const [path, query = ""] = window.location.hash.replace(/^#\/?/, "").split("?");
    const parts = path.split("/").filter(Boolean).map((part) => {
      try { return decodeURIComponent(part); } catch { return ""; }
    });
    if (parts.length > 1 && (!parts[1] || /[\/\\]/.test(parts[1]) || /^\.{1,2}$/.test(parts[1]))) parts[1] = ".";
    return { page: parts[0] || "", param: parts[1] || null, query: new URLSearchParams(query) };
  };
  const [route, setRoute] = useState(read);
  useEffect(() => {
    const onChange = () => { setRoute(read()); };
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return route;
}

function Toast({ toast, onClose, onUndo }) {
  const { t } = { t: toast?.t };
  useEffect(() => {
    if (!toast) return undefined;
    const timer = setTimeout(onClose, toast.kind === "error" ? 9000 : 5000);
    return () => clearTimeout(timer);
  }, [toast, onClose]);
  if (!toast) return null;
  return (
    <div className={`k-toasts h-toast h-suelto ${toast.kind === "error" ? "k-toast-x" : ""}`} role={toast.kind === "error" ? "alert" : "status"}>
      <span className="wrap-anywhere">{toast.message}</span>
      {toast.undo && <button type="button" className="h-btn h-btn-0 h-btn-s" onClick={onUndo}>{t("undo")}</button>}
      <button type="button" className="h-btn h-btn-0 h-btn-s" onClick={onClose}>{t("close")}</button>
    </div>
  );
}

const typing = (node) => node instanceof Element && !!node.closest("input, textarea, select, [contenteditable=true]");

export default function App() {
  const route = useHashRoute();
  const [lang, setLang] = useState(initialLang);
  const t = useMemo(() => makeT(lang), [lang]);
  const [theme, setThemeState] = useState(currentTheme);
  const [health, setHealth] = useState(null);
  const [dash, setDash] = useState(null);
  const [dashError, setDashError] = useState(null);
  const [toast, setToast] = useState(null);
  const [confirmReq, setConfirmReq] = useState(null);
  const [request, dialog] = useState(null);
  const [version, setVersion] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [pane, setPane] = useState("");
  const [undoStack, setUndoStack] = useState([]);
  const confirmResolve = useRef(null);
  useEffect(() => setPane(""), [route]);      // another place: its content first
  const dragDepth = useRef(0);

  useEffect(() => { document.documentElement.lang = lang; }, [lang]);
  useEffect(() => {
    const n = dash?.counts?.unseen_notifications || 0;
    document.title = n ? `(${n}) Kafka's Hoard` : "Kafka's Hoard";
  }, [dash]);

  const refreshDash = useCallback(async () => {
    try {
      setDash(await api.dashboard());
      setDashError(null);
    } catch (e) {
      setDashError(e);
    }
  }, []);
  // Something changed (a document, a deadline, a setting): reload the dashboard and every page that listens to `version`.
  const changed = useCallback(() => { setVersion((v) => v + 1); refreshDash(); }, [refreshDash]);

  // Refresh every 60 s while the tab is visible, and when it becomes visible again.
  useEffect(() => {
    refreshDash();
    api.health().then(setHealth).catch(() => {});
    const timer = setInterval(() => { if (!document.hidden) refreshDash(); }, 60000);
    const onVisible = () => { if (!document.hidden) refreshDash(); };
    document.addEventListener("visibilitychange", onVisible);
    return () => { clearInterval(timer); document.removeEventListener("visibilitychange", onVisible); };
  }, [refreshDash]);

  // The assistant finished a turn: reload the dashboard and whatever page is open (forms being edited keep their fields).
  useEffect(() => setRefreshHandler(changed), [changed]);
  useEffect(() => installAppDock({ api, changed, pages: VIEWS }), [changed]);

  const notify = useCallback((message, kind = "ok") => setToast({ message, kind, t }), [t]);
  const toastError = useCallback((error) => setToast({ message: errorText(error), kind: "error", t }), [t]);
  // Done, with its way back: the notice offers it for five seconds, the bar and Ctrl Z keep it.
  const done = useCallback((label, undo) => {
    setUndoStack((stack) => [...stack.slice(-19), { label, undo }]);
    setToast({ message: label, kind: "ok", undo: true, t });
  }, [t]);
  const undoing = useRef(false);
  const undoLast = useCallback(async () => {
    const last = undoStack[undoStack.length - 1];
    if (!last || undoing.current) return;
    undoing.current = true;
    try {
      await last.undo();
      setUndoStack((stack) => stack.filter((x) => x !== last));
      setToast({ message: t("undone"), kind: "ok", t });
    } catch (error) { toastError(error); } finally { undoing.current = false; }
  }, [undoStack, t, toastError]);
  useEffect(() => {
    const onKey = (event) => {
      if (!(event.ctrlKey || event.metaKey) || event.shiftKey || event.key.toLowerCase() !== "z" || typing(event.target)) return;
      event.preventDefault();
      undoLast();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [undoLast]);

  const confirm = useCallback((question) => new Promise((resolve) => {
    confirmResolve.current = resolve;
    setConfirmReq(question);
  }), []);
  const closeConfirm = useCallback((answer) => {
    setConfirmReq(null);
    if (confirmResolve.current) confirmResolve.current(answer);
    confirmResolve.current = null;
  }, []);
  const setTheme = useCallback((next) => { saveTheme(next); setThemeState(next); }, []);
  const openPalette = useCallback(() => window.hoardGestures?.palette?.(), []);

  const changeLang = useCallback((next) => {
    saveLang(next);
    setLang(next);
    api.call("settings_set", { values: { "ui.language": next } }).then(() => changed()).catch(() => {});
  }, [changed]);

  const upload = useCallback(async (files) => {
    if (!files?.length) return null;
    setUploading(true);
    try {
      const r = await api.upload(files);
      const failed = (r.results || []).filter((x) => !x.ok);
      const parts = [];
      if (r.created) parts.push(t("upload_created", { n: r.created }));
      if (r.duplicates) parts.push(t("upload_duplicates", { n: r.duplicates }));
      if (failed.length) parts.push(t("upload_failed", { n: failed.length, why: failed[0].error || "" }));
      notify(parts.join(". ") || t("upload_nothing"), failed.length && !r.created ? "error" : "ok");
      changed();
      const first = (r.results || []).find((x) => x.ok && x.created && x.documents?.length);
      if (first && files.length === 1 && first.documents.length === 1) window.location.hash = `#/documentos/${first.documents[0].id}`;
      return r;
    } catch (e) {
      toastError(e);
      return null;
    } finally {
      setUploading(false);
    }
  }, [t, changed, notify, toastError]);

  // Dropping files anywhere on the window files them.
  useEffect(() => {
    // The workshop has its own drop zone (data-own-drop): files dropped there are not filed in Kafka.
    const hasFiles = (e) => Array.from(e.dataTransfer?.types || []).includes("Files");
    const own = (e) => e.target instanceof Element && !!e.target.closest("[data-own-drop]");
    const enter = (e) => { if (!hasFiles(e)) return; e.preventDefault(); dragDepth.current += 1; setDragging(!own(e)); };
    const over = (e) => { if (hasFiles(e)) e.preventDefault(); };
    const leave = (e) => { if (!hasFiles(e)) return; dragDepth.current = Math.max(0, dragDepth.current - 1); if (!dragDepth.current) setDragging(false); };
    const drop = (e) => {
      if (!hasFiles(e)) return;
      e.preventDefault();
      dragDepth.current = 0;
      setDragging(false);
      if (own(e)) return;
      upload(Array.from(e.dataTransfer.files));
    };
    window.addEventListener("dragenter", enter);
    window.addEventListener("dragover", over);
    window.addEventListener("dragleave", leave);
    window.addEventListener("drop", drop);
    return () => {
      window.removeEventListener("dragenter", enter);
      window.removeEventListener("dragover", over);
      window.removeEventListener("dragleave", leave);
      window.removeEventListener("drop", drop);
    };
  }, [upload]);

  const value = useMemo(() => ({
    t, lang, setLang: changeLang, health, dash, dashError, refreshDash, changed, version, notify, toastError, confirm, upload, uploading, route,
    done, undoStack, undoLast, dialog, theme, setTheme, pane, setPane, openPalette,
  }), [t, lang, changeLang, health, dash, dashError, refreshDash, changed, version, notify, toastError, confirm, upload, uploading, route,
    done, undoStack, undoLast, theme, setTheme, pane, openPalette]);

  const Page = PAGES[route.page] || (isFamilyRoute(route) ? Familia : Papeles);
  return (
    <AppContext.Provider value={value}>
      <button type="button" className="h-btn k-saltar" onClick={() => document.getElementById("main")?.focus()}>{t("skip")}</button>
      <Page param={route.param} query={route.query} />
      {dragging && <div className="k-soltar" aria-hidden="true"><div className="h-suelto">{t("drop_overlay")}</div></div>}
      <Gestures />
      <Dialogs request={request} onClose={() => dialog(null)} />
      <Toast toast={toast} onClose={() => setToast(null)} onUndo={undoLast} />
      <ConfirmDialog request={confirmReq} onClose={closeConfirm} />
    </AppContext.Provider>
  );
}
