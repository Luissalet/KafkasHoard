import { useEffect, useRef } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { dayLabel } from "../format.js";
import { useActions } from "./actions.js";
import { ICON_PATHS } from "./kit.jsx";

// What the open page can do with the things it shows: pages put a function here, Ctrl K reads it.
export const onScreen = { itemsFor: () => [], pick: null };

const go = (hash) => { window.location.hash = hash; };
const row = (it, extra = {}) => ({ id: it.label, title: it.label, icon: ICON_PATHS[it.icon], keywords: it.words || "", keys: it.keys, danger: it.danger, run: it.run, ...extra });

export function globalItems({ t, a, dialog, lang, setLang, theme, setTheme, undoStack, undoLast, pickFiles }) {
  const last = undoStack[undoStack.length - 1];
  return [
    { label: t("add_paper"), icon: "subir", words: "subir archivar pdf foto upload file", run: pickFiles },
    { label: t("add_deadline"), icon: "plazo", words: "recordatorio aviso fecha reminder date", run: () => dialog({ kind: "deadline" }) },
    { label: t("add_paste"), icon: "copiar", words: "texto pegar paste text", run: () => dialog({ kind: "paste" }) },
    { label: t("add_calendar"), icon: "plazo", words: "ics calendario tareas calendar tasks", run: () => dialog({ kind: "calendar" }) },
    { label: t("add_minutes"), icon: "documento", words: "acta reunion minutes meeting", run: () => dialog({ kind: "minutes" }) },
    { label: t("add_atlas"), icon: "carpeta", words: "atlas original archivo file", run: () => dialog({ kind: "atlas" }) },
    { label: t("mail_look"), icon: "correo", words: "mail gmail leer read", run: a.scanMail },
    { label: t("scan_folders"), icon: "carpeta", words: "carpetas vigiladas folders", run: a.scanFolders },
    { label: t("nav_papers"), icon: "documento", words: "plazos pendientes deadlines", run: () => go("#/") },
    { label: t("letters"), icon: "lapiz", words: "carta escrito alegaciones baja recurso letter", run: () => go("#/escritos") },
    { label: t("nav_dossiers"), icon: "carpeta", words: "expediente dossier", run: () => go("#/expedientes") },
    { label: t("nav_workshop"), icon: "herramienta", words: "pdf unir separar firmar merge split sign taller", run: () => go("#/taller") },
    { label: t("nav_law"), icon: "ley", words: "ley articulo boe law article", run: () => go("#/leyes") },
    { label: t("fam_search"), icon: "buscar", words: "familia memoria family memory", run: () => go("#/documentos?familia=1") },
    { label: t("deliveries"), icon: "enviar", words: "entregas historial deliveries", run: () => go("#/documentos?entregas=1") },
    { label: t("nav_settings"), icon: "ajustes", words: "configuracion settings preferences", run: () => go("#/ajustes") },
    last && { label: `${t("undo")}: ${last.label}`, icon: "deshacer", words: "atras undo back", run: undoLast },
    { label: t("theme_toggle"), icon: "tema", words: "oscuro claro dark light", run: () => setTheme(theme === "light" ? "dark" : "light") },
    { label: t("language"), icon: "sigue", words: "idioma language ingles english español spanish", run: () => setLang(lang === "es" ? "en" : "es") },
  ].filter(Boolean);
}

// Space, Ctrl K, the tray and dragging come from the family; here Kafka tells them what it can do.
export default function Gestures() {
  const app = useApp();
  const a = useActions();
  const { t, lang, upload } = app;
  const files = useRef(null);
  const now = useRef({});
  now.current = { ...app, a, pickFiles: () => files.current?.click() };
  useEffect(() => {
    const g = window.hoardGestures ||= {};
    g.ctrlK = true;
    g.actions = (things) => [
      ...(things.length ? onScreen.itemsFor(things).filter(Boolean).map((it) => row(it)) : []),
      ...globalItems(now.current).map((it) => row(it, things.length ? { quiet: true, weight: -3 } : { weight: 2 })),
    ];
    g.open = (thing) => {
      const place = { document: "documentos", deadline: "plazos", dossier: "expedientes", series: "series", letter: "escritos" }[thing.kind];
      if (thing.app !== "kafka" || !place) return false;
      go(`#/${place}/${encodeURIComponent(thing.id)}`);
      return true;
    };
    let drop = null;
    const ready = () => {
      drop?.();
      drop = window.hoardGestures?.provide?.("kafka-papers", async (text) => {
        if (text.trim().length < 2) return [];
        const { t: say, lang: tongue } = now.current;
        const found = await api.call("doc_search", { query: text.trim(), limit: 12 });
        const seen = new Set();
        return found.results.filter((r) => !seen.has(r.doc_id) && seen.add(r.doc_id)).slice(0, 7).map((r) => ({
          id: `paper:${r.doc_id}`, group: say("nav_papers"), title: r.title, icon: "document", always: true, weight: 6,
          detail: r.issuer || "", after: r.issue_date ? dayLabel(r.issue_date, tongue, { weekday: false, year: true }) : "",
          run: () => go(`#/documentos/${r.doc_id}${r.page ? `?p=${r.page}` : ""}`),
        }));
      });
    };
    ready();
    const look = (event) => onScreen.pick?.(event.detail?.uri);
    document.addEventListener("hoard-gestures", ready);
    document.addEventListener("hoard-look", look);
    const picker = () => files.current?.click();
    window.addEventListener("kafka:add", picker);
    return () => { drop?.(); document.removeEventListener("hoard-gestures", ready); document.removeEventListener("hoard-look", look); window.removeEventListener("kafka:add", picker); };
  }, []);
  const pick = (event) => { const chosen = Array.from(event.target.files || []); event.target.value = ""; if (chosen.length) upload(chosen); };
  return <input ref={files} type="file" multiple hidden lang={lang} aria-label={t("add_paper")} accept=".pdf,.png,.jpg,.jpeg,.webp,.heic,.tif,.tiff,.eml,.txt,.html,.htm,.docx,.pptx,.md" onChange={pick} />;
}

