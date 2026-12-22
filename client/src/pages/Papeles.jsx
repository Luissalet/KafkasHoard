import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api.js";
import { comparisonHref } from "../comparison-route.js";
import { deadlineProofHref, dossierProofHref } from "../deadline-proof-route.js";
import { useApp } from "../context.js";
import { dayLabel, isoDate, money, plainTitle, rel } from "../format.js";
import { deadlineItems, docItems, useActions } from "../components/actions.js";
import { SnippetText } from "../components/cards.jsx";
import { ArrivalNotice, ItemError } from "../components/FamilyArrival.jsx";
import Frame from "../components/Frame.jsx";
import { onScreen } from "../components/Gestures.jsx";
import Inspector from "../components/Inspector.jsx";
import { Icon16, Menu, MenuButton } from "../components/kit.jsx";
import { rememberMatch } from "../components/PageFinder.jsx";
import Paper from "../components/Paper.jsx";
import PapersSide, { deadlinesHref, docsHref } from "../components/PapersSide.jsx";
import { Busy, Days, ErrorBox, useBusy, useLoad } from "../components/ui.jsx";
import { longList } from "../../../kafka_hoard/hoard_link/ui/fast.js";

const LongList = longList(React);
const MAILS = { key: "mails", type: "head" };

const PAGE = 100;
const PICKED = "kafka-document-selection";
const MAX_PICKED = 12;
const fold = (s) => String(s || "").normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
const phone = () => window.matchMedia("(max-width: 760px)").matches;
let lastList = "#/";      // where «back» goes from an open paper

function storedPicked() {
  try { const saved = JSON.parse(sessionStorage.getItem(PICKED) || "[]"); return Array.isArray(saved) ? saved : []; } catch { return []; }
}
function useDebounced(value, ms = 200) {
  const [v, setV] = useState(value);
  useEffect(() => { const id = setTimeout(() => setV(value), ms); return () => clearTimeout(id); }, [value, ms]);
  return v;
}

const deadlineRow = (d) => ({
  key: `d:${d.id}`, type: "deadline", id: d.id, docId: d.doc_id || d.document?.id || "", uri: `hoard://kafka/deadline/${d.id}`, title: plainTitle(d.title), who: d.document?.issuer || "",
  paper: d.document?.title || "", kind: d.kind_label, amount: d.amount, currency: d.document?.currency || "EUR", date: d.date, raw: d,
});
const docRow = (d, hit, i) => ({
  key: hit ? `p:${d.id}:${hit.page}:${i}` : `p:${d.id}`, type: "doc", id: d.id, docId: d.id, uri: `hoard://kafka/document/${d.id}`, title: plainTitle(d.title), who: d.issuer || "", kind: d.kind_label,
  amount: d.amount, currency: d.currency || "EUR", date: d.issue_date || d.period_to || "", next: d.next_deadline?.date || "", state: d.state, pct: d.pct, raw: d, snippet: hit || null,
});
const mailRow = (m) => ({ key: `m:${m.message_id}`, type: "mail", id: m.message_id, title: m.subject || "", who: m.from_name || m.from_address, date: "", ts: m.ts, raw: m });

// Which list the address asks for.
function readView({ page, param, query }) {
  if (page === "documentos" || page === "series") {
    const state = query.get("state") || "";
    const filters = { q: query.get("q") || "", kind: query.get("kind") || "", year: query.get("year") || "", state, tag: query.get("tag") || "" };
    if (page === "series") return { list: "series", series: param, side: "docs", filters };
    if (param) return { list: "open", open: param, side: "", filters };
    return { list: "docs", side: state === "archived" ? "archived" : "docs", filters, offset: Math.max(0, Number.parseInt(query.get("desdeDocs"), 10) || 0) };
  }
  if (page === "revision") return { list: "review", side: "review", filters: { q: "" } };
  const focus = page === "plazos" ? param : query.get("deadline");
  const search = query.has("buscarPlazos");
  const ver = query.get("ver") || "";
  const filter = query.get("estadoPlazos") || "all";
  return { list: "deadlines", focus, search, ver, side: search ? ({ open: "pending", overdue: "vencidos", done: "cerrados" }[filter] || "") : ver || (focus ? "" : "pending"),
    filters: { q: query.get("qPlazos") || "", filter } };
}

function useRows(view, text) {
  const { dash, version } = useApp();
  const { list, filters, ver, search, series, offset } = view;
  const searching = list === "docs" && text.length >= 2;
  const remote = useLoad(async () => {
    if (list === "docs") {
      const { kind, year, state, tag } = filters;
      if (searching) {
        const r = await api.call("doc_search", { query: text, kind, year, state, limit: 40 });
        return { rows: r.results.map((x, i) => docRow({ ...x, id: x.doc_id, kind_label: undefined, kindId: x.kind }, { snippet: x.snippet, page: x.page, query: text }, i)), list };
      }
      const r = await api.call("docs_list", { kind, year, state, tag, offset, limit: PAGE });
      return { rows: r.documents.map((d) => docRow(d)), next: r.next_offset, previous: r.previous_offset, list };
    }
    if (list === "review") {
      const [docs, mails] = await Promise.all([api.call("docs_list", { state: "review", limit: PAGE }), api.call("mail_list", { kind: "maybe", state: "new", limit: 50 })]);
      return { rows: [...docs.documents.map((d) => docRow(d)), ...mails.mails.map(mailRow)], list };
    }
    if (list === "series") {
      const s = (await api.call("price_history", { series: series || "." })).series[0];
      return { rows: s.history.map((h) => docRow({ id: h.doc_id, title: h.title, issuer: s.issuer, amount: h.amount, currency: h.currency, issue_date: h.date, pct: h.pct, state: "ok" })), label: s.label, series: s, list };
    }
    if (list === "deadlines" && (search || ver === "cerrados")) {
      const r = await api.call("deadlines_list", search ? { text: filters.q, filter: filters.filter } : { filter: "done" });
      return { rows: r.deadlines.map(deadlineRow), list };
    }
    return { rows: null, list };
  }, [list, searching ? text : "", filters.kind, filters.year, filters.state, filters.tag, search && filters.q, filters.filter, ver, series, offset, version]);
  const local = useMemo(() => {
    if (list !== "deadlines" || search || ver === "cerrados") return null;
    if (!dash) return null;
    const pick = { vencidos: dash.overdue, semana: dash.week, mes: dash.month, despues: dash.later }[ver];
    return (pick || [...dash.overdue, ...dash.week, ...dash.month, ...dash.later]).map(deadlineRow);
  }, [dash, list, search, ver]);
  const mine = remote.data?.list === list ? remote.data : null;
  const rows = local || mine?.rows || null;
  return { rows, error: remote.error, reload: remote.reload, loading: remote.loading || !rows, next: mine?.next, previous: mine?.previous, label: mine?.label, searching };
}

function News() {
  const { t, dash, refreshDash } = useApp();
  const [busy, run] = useBusy();
  const news = dash?.news || [];
  if (!news.length) return null;
  const seen = () => run("seen", async () => { await api.visit(); await refreshDash(); });
  return (
    <div className="h-aviso" role="status">
      <span className="h-crece k-corta" title={news[0].title}>{news.length === 1 ? news[0].title : t("news_title", { n: news.length })}</span>
      {news.length > 1 ? <MenuButton className="h-btn h-btn-0 h-btn-s" label={t("see")} items={news.slice(0, 12).map((n) => ({ label: n.title, icon: "reloj", run: () => { if (n.doc_id) window.location.hash = `#/documentos/${n.doc_id}`; } }))}>{t("see")}</MenuButton>
        : news[0].doc_id && <a className="h-btn h-btn-0 h-btn-s" href={`#/documentos/${news[0].doc_id}`}>{t("see")}</a>}
      <Busy className="h-btn h-btn-0 h-btn-s" busy={busy.seen} onClick={seen}>{t("mark_seen")}</Busy>
    </div>
  );
}

function Batch({ docs, setPicked }) {
  const { t, lang, dialog } = useApp();
  const a = useActions();
  const [busy, run] = useBusy();
  const ids = docs.map((d) => d.id);
  const sum = docs.reduce((n, d) => n + (Number(d.amount) || 0), 0);
  const act = (key, fn) => run(key, fn);
  return (
    <>
      <div className="k-insp-cab"><h2>{t("papers_n", { n: docs.length })}</h2>{sum > 0 && <span className="num">{money(sum, "EUR", lang)}</span>}<button type="button" className="h-btn h-btn-0 h-btn-i" aria-label={t("unselect")} title={t("unselect")} onClick={() => setPicked([])}><Icon16 n="x" /></button></div>
      <div className="h-rueda"><div className="k-insp">
        <div>{docs.map((d) => <div key={d.id} className="k-con-menu"><a className="h-fila no-underline" href={`#/documentos/${d.id}`}><span className="h-crece">{plainTitle(d.title)}</span></a><button type="button" className="h-btn h-btn-0 h-btn-i" aria-label={`${t("remove")} ${d.title}`} onClick={() => setPicked((p) => p.filter((x) => x.id !== d.id))}><Icon16 n="x" size={14} /></button></div>)}</div>
        <div className="k-parte space-y-1">
          <a className="h-fila no-underline" href={`#/taller?op=merge&docs=${ids.map(encodeURIComponent).join(",")}`}><Icon16 n="herramienta" /><span className="h-crece">{t("merge_pdf")}</span></a>
          {docs.length === 2 && <a className="h-fila no-underline" href={comparisonHref(ids[0], ids[1], { back: window.location.hash.split("?")[1] })}><Icon16 n="comparar" /><span className="h-crece">{t("compare_two")}</span></a>}
          <button type="button" className="h-fila" onClick={() => dialog({ kind: "dossier", docs })}><Icon16 n="carpeta" /><span className="h-crece">{t("to_dossier")}</span></button>
          <button type="button" className="h-fila" onClick={() => dialog({ kind: "project", docs })}><Icon16 n="enviar" /><span className="h-crece">{t("to_project")}</span></button>
          <button type="button" className="h-fila" disabled={busy.p} onClick={() => act("p", () => a.publish(docs))}><Icon16 n="enlace" /><span className="h-crece">{t("publish_memory")}</span></button>
        </div>
      </div></div>
      <div className="k-pie">
        <button type="button" className="h-btn h-btn-x" onClick={async () => { if (await a.removeDocs(docs)) setPicked([]); }}>{t("delete")}</button><span className="h-crece" />
        <Busy className="h-btn" busy={busy.a} onClick={() => act("a", async () => { await a.setState(docs, "archived"); setPicked([]); })}>{t("archive")}</Busy>
      </div>
    </>
  );
}

function MailPanel({ mail }) {
  const { t, lang } = useApp();
  const a = useActions();
  const [busy, run] = useBusy();
  return (
    <>
      <div className="k-insp-cab"><h2>{mail.subject || t("no_subject")}</h2></div>
      <div className="h-rueda"><div className="k-insp">
        <div className="h-dato"><span>{t("f_from")}</span><span className="wrap-anywhere">{mail.from_name ? `${mail.from_name}, ${mail.from_address}` : mail.from_address}</span></div>
        <div className="h-dato"><span>{t("date")}</span><span>{rel(mail.ts, lang)}</span></div>
        {mail.attachments?.length > 0 && <div className="h-dato k-alto"><span>{t("attachments")}</span><span className="wrap-anywhere">{mail.attachments.map((x) => x.name || x.filename || x).join(", ")}</span></div>}
        {mail.reasons?.length > 0 && <div className="h-dato k-alto"><span>{t("why_doubt")}</span><span className="wrap-anywhere">{mail.reasons.join(", ")}</span></div>}
        {mail.snippet && <p className="k-porque k-parte">{mail.snippet}</p>}
      </div></div>
      <div className="k-pie"><span className="h-crece" />
        <Busy className="h-btn" busy={busy.i} onClick={() => run("i", () => a.ignoreMail(mail))}>{t("ignore")}</Busy>
        <Busy className="h-btn h-btn-1" busy={busy.a} onClick={() => run("a", () => a.acceptMail(mail))}>{t("file_it")}</Busy>
      </div>
    </>
  );
}

function Empty({ view, text, clear }) {
  const { t, dash } = useApp();
  const inbox = dash?.folders?.find((f) => f.inbox)?.path;
  if (text) return <div className="h-vacio"><b>{t("no_matches", { q: text })}</b><button type="button" className="h-btn" onClick={clear}>{t("clear_search")}</button></div>;
  if (dash && !dash.counts.documents && !dash.counts.deadlines_open) return (
    <div className="h-vacio"><b>{t("welcome_title")}</b>{inbox && <span>{t("welcome_inbox")} <span className="k-mono">{inbox}</span></span>}
      <button type="button" className="h-btn" onClick={() => window.dispatchEvent(new Event("kafka:add"))}>{t("choose_files")}</button></div>
  );
  return <div className="h-vacio"><b>{t(view.list === "review" ? "review_docs_empty" : view.list === "deadlines" ? "nothing_pending" : "no_documents")}</b>{view.list === "docs" && view.side !== "archived" && <a className="h-btn" href="#/documentos">{t("see_all")}</a>}</div>;
}

const COLUMNS = {
  deadlines: [["title", "deadline"], ["who", "f_from", "k-dk", "18%"], ["kind", "kind", "k-dk", "14%"], ["date", "when", "", "98px"], ["days", "", "k-dk", "92px"], ["amount", "f_amount", "h-num", "92px"]],
  docs: [["title", "paper"], ["who", "f_from", "k-dk", "18%"], ["kind", "kind", "k-dk", "13%"], ["date", "date", "", "104px"], ["next", "deadline", "k-dk", "104px"], ["amount", "f_amount", "h-num", "92px"]],
  series: [["title", "paper"], ["who", "f_from", "k-dk", "24%"], ["date", "date", "", "112px"], ["pct", "change", "h-num k-dk", "92px"], ["amount", "f_amount", "h-num", "110px"]],
};
const compare = (a, b) => (typeof a === "number" && typeof b === "number" ? a - b : String(a ?? "").localeCompare(String(b ?? ""), "es", { numeric: true }));

export default function Papeles({ param, query }) {
  const app = useApp();
  const { t, lang, route, version, uploading, notify, dialog, setPane } = app;
  const a = useActions();
  const view = useMemo(() => readView({ page: route.page, param, query }), [route]); // eslint-disable-line react-hooks/exhaustive-deps
  const [text, setText] = useState(view.filters.q);
  const typed = useDebounced(text.trim());
  const [sort, setSort] = useState(null);
  const [current, setCurrent] = useState("");
  const [picked, setPicked] = useState(storedPicked);
  const [picking, setPicking] = useState(false);
  const [menu, setMenu] = useState(null);
  const [request, setRequest] = useState(null);
  const [busy, run] = useBusy();
  const body = useRef(null);
  const long = useRef(null);
  const anchor = useRef("");
  const place = `${view.list}/${view.ver || ""}/${view.series || ""}/${JSON.stringify(view.filters)}/${view.offset || 0}`;
  useEffect(() => { setText(view.filters.q); setSort(null); setCurrent(""); }, [place]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (view.list !== "open") lastList = window.location.hash || "#/"; }, [view]);
  useEffect(() => {
    try { if (picked.length) sessionStorage.setItem(PICKED, JSON.stringify(picked)); else sessionStorage.removeItem(PICKED); } catch { /* the list works without it */ }
  }, [picked]);

  const data = useRows(view, view.list === "docs" ? typed : "");
  const rows = useMemo(() => {
    let out = data.rows || [];
    if (typed && (view.list === "deadlines" && !view.search || view.list === "review" || view.list === "series")) {
      const words = fold(typed).split(/\s+/);
      out = out.filter((r) => words.every((w) => fold(`${r.title} ${r.who} ${r.kind} ${r.paper}`).includes(w)));
    }
    out = out.map((r) => (r.kind === undefined && r.raw.kindId ? { ...r, kind: t(`kind_${r.raw.kindId}`) } : r));
    if (sort) out = [...out].sort((x, y) => { const k = sort.key === "days" ? "date" : sort.key; const empty = (v) => v === null || v === undefined || v === ""; if (empty(x[k]) || empty(y[k])) return empty(x[k]) - empty(y[k]); return compare(x[k], y[k]) * sort.dir; });
    return out;
  }, [data.rows, typed, sort, view, t]);

  // The mails to review go under a line of their own, one more row of the list.
  const lines = useMemo(() => { const at = view.list === "review" ? rows.findIndex((r) => r.type === "mail") : -1; return at < 0 ? rows : [...rows.slice(0, at), MAILS, ...rows.slice(at)]; }, [rows, view.list]);
  useEffect(() => { if (view.focus) { const at = lines.findIndex((r) => r.key === `d:${view.focus}`); if (at >= 0) long.current?.show(at); } }, [view.focus, lines]);
  const focused = view.focus ? { key: `d:${view.focus}`, type: "deadline", id: view.focus, docId: "" } : null;
  const chosen = view.list === "open" ? { key: `p:${view.open}`, type: "doc", id: view.open, docId: view.open }
    : rows.find((r) => r.key === current) || (!current && focused && (rows.find((r) => r.key === focused.key) || focused)) || rows[0] || focused || null;
  const pickedIds = new Set(picked.map((d) => d.id));
  const many = picked.length > 0 && (picking || picked.length > 1);

  // What Ctrl K and the quick look know about this page.
  const rowOf = useCallback((uri) => rows.find((r) => r.uri === uri), [rows]);
  const itemsOf = useCallback((r) => {
    if (!r || r.type === "mail") return [];
    const doc = r.type === "doc" ? r.raw : r.docId ? { id: r.docId, title: r.paper || r.title } : null;
    return [...(r.type === "deadline" ? [...deadlineItems(a, r.raw, t), null] : []), ...(doc ? docItems(a, doc, t) : []),
      ...(r.type === "deadline" ? [null, { label: t("delete_deadline"), icon: "papelera", danger: true, run: () => a.removeDeadline(r.raw) }] : [])];
  }, [a, t]);
  useEffect(() => {
    onScreen.itemsFor = (things) => (things.length === 1 ? itemsOf(rowOf(things[0].uri)) : []);
    onScreen.pick = (uri) => { const r = rowOf(uri); if (r) setCurrent(r.key); };
    return () => { onScreen.itemsFor = () => []; onScreen.pick = null; };
  }, [itemsOf, rowOf]);

  const search = (value) => {
    setText(value);
    const url = new URL(window.location.href);
    if (view.list === "docs") url.hash = docsHref({ ...view.filters, q: value });
    else if (view.search) url.hash = deadlinesHref({ text: value, filter: view.filters.filter });
    else return;
    window.history.replaceState(window.history.state, "", url);
  };
  const submitSearch = (event) => {
    event.preventDefault();
    if (view.search) window.dispatchEvent(new HashChangeEvent("hashchange"));
    body.current?.querySelector("tr[aria-selected=true]")?.focus();
  };
  const toggle = (r) => {
    if (!r.docId) return;
    setPicked((list) => {
      if (list.some((d) => d.id === r.docId)) return list.filter((d) => d.id !== r.docId);
      if (list.length >= MAX_PICKED) { notify(t("max_picked", { n: MAX_PICKED }), "error"); return list; }
      return [...list, { id: r.docId, title: r.type === "doc" ? r.title : r.paper || r.title, amount: r.amount }];
    });
  };
  const choose = (r, event) => {
    if (event?.shiftKey) {
      const from = rows.findIndex((x) => x.key === (anchor.current || chosen?.key));
      const to = rows.indexOf(r);
      const range = rows.slice(Math.min(from, to), Math.max(from, to) + 1).filter((x) => x.docId);
      const unique = [...new Map(range.map((x) => [x.docId, { id: x.docId, title: x.type === "doc" ? x.title : x.paper || x.title, amount: x.amount }])).values()];
      setPicked(unique.slice(0, MAX_PICKED));
      window.getSelection()?.removeAllRanges();
    } else if (event?.ctrlKey || event?.metaKey || picking) {
      if (!picked.length && chosen && chosen.key !== r.key && !picking) toggle(chosen);
      toggle(r);
    } else {
      setPicked([]);
      anchor.current = r.key;
      if (phone()) setPane("inspector");
    }
    setCurrent(r.key);
  };
  const open = (r) => {
    if (r.type === "mail" || !r.docId) return;
    if (r.snippet) rememberMatch(r.docId, r.snippet);
    const page = r.snippet?.page || r.raw.page;
    window.location.hash = `#/documentos/${r.docId}${page ? `?p=${page}` : ""}`;
  };
  const onKey = (event) => {
    if (event.target.closest("button, a, input")) return;
    const at = rows.findIndex((r) => r.key === chosen?.key);
    const move = { ArrowDown: at + 1, ArrowUp: at - 1, Home: 0, End: rows.length - 1, PageDown: at + 15, PageUp: at - 15 }[event.key];
    if (move !== undefined) {
      event.preventDefault();
      const r = rows[Math.max(0, Math.min(rows.length - 1, move))];
      if (!r) return;
      if (event.shiftKey) choose(r, event); else { setCurrent(r.key); if (!picking) setPicked([]); anchor.current = r.key; }
      long.current?.show(lines.indexOf(r));
      requestAnimationFrame(() => requestAnimationFrame(() => body.current?.querySelector(`tr[data-key="${CSS.escape(r.key)}"]`)?.focus()));
    } else if (event.key === "Enter" && chosen) { event.preventDefault(); open(chosen); }
    else if (event.key === "Delete" && chosen) {
      event.preventDefault();
      if (many) a.removeDocs(picked).then((ok) => ok && setPicked([]));
      else if (chosen.type === "deadline") a.removeDeadline(chosen.raw || chosen);
      else if (chosen.type === "doc") a.removeDocs([chosen]);
    } else if (event.key === "Escape" && picked.length) { setPicked([]); setPicking(false); }
  };
  const contextMenu = (event, r) => {
    if (r.type === "mail") return;
    event.preventDefault();
    setCurrent(r.key);
    setMenu({ at: { x: event.clientX, y: event.clientY }, items: itemsOf(r) });
  };

  const add = [
    { label: t("add_paper"), icon: "subir", run: () => window.dispatchEvent(new Event("kafka:add")) },
    { label: t("add_deadline"), icon: "plazo", run: () => dialog({ kind: "deadline" }) },
    { label: t("add_paste"), icon: "copiar", run: () => dialog({ kind: "paste" }) },
    null,
    { label: t("add_calendar"), icon: "plazo", run: () => dialog({ kind: "calendar" }) },
    { label: t("add_minutes"), icon: "documento", run: () => dialog({ kind: "minutes" }) },
    { label: t("add_atlas"), icon: "carpeta", run: () => dialog({ kind: "atlas" }) },
    { label: t("scan_folders"), icon: "carpeta", run: a.scanFolders },
  ];
  const filtered = view.list === "docs" ? !!(text || view.filters.kind || view.filters.year || view.filters.state || view.filters.tag) : view.search;
  const more = [
    { label: t(picking ? "pick_off" : "pick_on"), icon: "ok", run: () => { setPicking(!picking); if (picking) setPicked([]); } },
    { label: t("mail_look"), icon: "correo", run: a.scanMail },
    filtered && { label: t("save_search"), icon: "buscar", run: () => dialog({ kind: "search", area: view.list === "docs" ? "documents" : "deadlines",
      parameters: view.list === "docs" ? { ...view.filters, q: text.trim() } : { text: text.trim(), filter: view.filters.filter } }) },
    view.list === "deadlines" && text && !view.search && { label: t("search_all_deadlines"), icon: "buscar", run: () => { window.location.hash = deadlinesHref({ text: text.trim(), filter: "all" }); } },
  ].filter(Boolean);

  const years = useMemo(() => { const now = new Date().getFullYear(); return Array.from({ length: 9 }, (_, i) => String(now + 1 - i)); }, []);
  const sum = new Map();
  for (const r of rows) if (Number(r.amount)) sum.set(r.currency, (sum.get(r.currency) || 0) + Number(r.amount));
  const noun = view.list === "deadlines" ? "deadline" : "paper";
  // the longest amount on the list sets its column: a figure is never cut
  const widest = rows.reduce((most, r) => (r.type === "mail" || r.amount === null || r.amount === undefined ? most : Math.max(most, money(r.amount, r.currency, lang).length)), 0);
  const amountWidth = Math.max(phone() ? 98 : 92, Math.ceil(widest * 7.6) + 24);
  const status = view.list === "open" || !data.rows ? "" : [t(rows.length === 1 ? `${noun}_1` : `${noun}s_n`, { n: rows.length }), sum.size === 1 ? money([...sum.values()][0], [...sum.keys()][0], lang) : ""].filter(Boolean).join(", ");
  const label = view.list === "series" ? data.label || t("series_title") : view.list === "review" ? t("needs_review") : view.list === "docs" ? t(view.side === "archived" ? "v_archived" : view.filters.kind ? `kind_${view.filters.kind}` : "nav_papers") : t({ vencidos: "g_overdue", semana: "g_week", mes: "g_month", despues: "g_later", cerrados: "v_closed" }[view.ver] || "nav_deadlines");

  const doc = useLoad(() => (view.open ? api.document(view.open) : Promise.resolve(null)), [view.open, version]);
  const page = Number(query.get("p"));
  const initialPage = Number.isSafeInteger(page) && page > 0 ? page : 0;
  const family = query.has("family");
  const locate = (fact) => { setRequest(fact); if (phone() && view.list === "open") setPane(""); };

  const inspector = many ? <Batch docs={picked} setPicked={(next) => { setPicked(next); }} />
    : chosen?.type === "mail" ? <MailPanel key={chosen.key} mail={chosen.raw} />
    : chosen ? <Inspector item={chosen} version={version} opened={view.list === "open"} request={request} onLocate={locate} initialPage={initialPage || chosen.snippet?.page || 0} family={family} /> : null;
  const side = <PapersSide here={view.side} kind={view.filters.kind} tag={view.filters.tag} />;

  if (view.list === "open") {
    const d = doc.data?.document?.id === view.open || !doc.data ? doc.data?.document : null;
    const back = query.get("expedienteJustificante") ? [dossierProofHref(query.get("expedienteJustificante")), t("back_dossier")] : query.get("plazo") ? [deadlineProofHref(query.get("plazo")), t("back_deadline")] : [lastList, t("back")];
    return (
      <Frame title={d?.title} side={side} inspector={inspector} tools={<>
        <a className="h-btn h-btn-0" href={back[0]}><Icon16 n="atras" />{back[1]}</a>
        <h1 className="h-crece k-corta">{plainTitle(d?.title)}</h1>
        <button type="button" className="h-btn k-solo-m" onClick={() => setPane("inspector")}>{t("tab_data")}</button>
      </>}>
        <ArrivalNotice active={family && !!d} title={d?.title} />
        {doc.error && (!d || doc.error.code === "not_found") ? <div className="k-hoja"><ItemError error={doc.error} back="#/documentos" label={t("nav_papers")} retry={doc.reload} /></div>
          : d ? <div className="k-mesa" data-hoard-thing={`hoard://kafka/document/${d.id}`} data-hoard-type="document" data-hoard-title={d.title} data-hoard-drag="off"><Paper key={`${d.id}/${initialPage}`} doc={d} pages={doc.data.pages || []} initialPage={initialPage} family={family} request={request?.id === d.id ? request : null} /></div>
            : <div className="k-mesa" aria-busy="true"><i className="h-esq block" style={{ height: 420 }} /></div>}
      </Frame>
    );
  }

  const cols = COLUMNS[view.list === "review" ? "docs" : view.list];
  const cell = (r, key) => {
    if (key === "title") return <><span className="k-corta">{r.title || t("no_subject")}{r.state === "review" && view.list !== "review" && <> <span className="h-ins h-ins-on">{t("needs_review")}</span></>}</span>{r.snippet && <span className="k-snip"><SnippetText snippet={r.snippet.snippet} /></span>}</>;
    if (key === "date") return r.ts ? rel(r.ts, lang) : r.date ? dayLabel(r.date, lang, { weekday: view.list === "deadlines" && !phone(), year: isoDate(r.date).getFullYear() !== new Date().getFullYear() && view.list !== "deadlines" }) : "";
    if (key === "days") return <Days d={r.raw} />;
    if (key === "next") return r.next ? dayLabel(r.next, lang, { weekday: false, year: isoDate(r.next).getFullYear() !== new Date().getFullYear() }) : "";
    if (key === "amount") return r.amount === null || r.amount === undefined || r.type === "mail" ? "" : money(r.amount, r.currency, lang);
    if (key === "pct") return r.pct === null || r.pct === undefined ? "" : <span className={r.pct > 0 ? "k-urge" : ""}>{`${r.pct > 0 ? "+" : ""}${String(r.pct).replace(".", lang === "es" ? "," : ".")} %`}</span>;
    return r[key];
  };
  return (
    <Frame title={label} side={side} status={status} inspector={inspector} notice={view.list === "deadlines" && <News />} tools={<>
      <h1 className="k-sr">{label}</h1>
      <form className="h-crece" style={{ maxWidth: 280 }} role="search" onSubmit={submitSearch}>
        <input className="h-campo" type="search" data-dock-filter="q" value={text} onChange={(e) => search(e.target.value)} placeholder={t(view.list === "deadlines" ? "search_deadline" : "search_paper")} aria-label={t("search")}
          onKeyDown={(e) => { if (e.key === "ArrowDown") { e.preventDefault(); body.current?.querySelector("tr[data-key]")?.focus(); } }} />
      </form>
      {view.list === "docs" && <>
        <select className="h-sel k-no-m" style={{ width: 128 }} data-dock-filter="year" aria-label={t("year")} value={view.filters.year} onChange={(e) => { window.location.hash = docsHref({ ...view.filters, q: text, year: e.target.value }); }}>
          <option value="">{t("any_year")}</option>{years.map((y) => <option key={y} value={y}>{y}</option>)}</select>
        <input type="hidden" data-dock-filter="kind" value={view.filters.kind} readOnly /><input type="hidden" data-dock-filter="state" value={view.filters.state} readOnly />
      </>}
      <MenuButton items={more} label={t("more")} />
      <span className="h-crece k-no-m" />
      <Busy className="h-btn k-no-m" busy={busy.mail} onClick={() => run("mail", a.scanMail)}>{t(busy.mail ? "mail_looking" : "mail_look")}</Busy>
      <button type="button" className="h-btn h-btn-1 k-no-m" disabled={uploading} onClick={() => window.dispatchEvent(new Event("kafka:add"))}><Icon16 n="mas" />{t(uploading ? "reading_files" : "add_paper")}</button>
      <MenuButton className="h-btn h-btn-i k-no-m" items={add.slice(1)} label={t("add_other")} icon="abajo" />
      <span className="k-solo-m"><MenuButton className="h-btn h-btn-1 h-btn-i" items={add} label={t("add")} icon="mas" /></span>
    </>}>
      {data.error && !data.rows && <div className="k-hoja">{view.list === "series" ? <ItemError error={data.error} back="#/documentos" label={t("nav_papers")} retry={data.reload} /> : <><ErrorBox error={data.error} /><button type="button" className="h-btn" onClick={data.reload}>{t("retry")}</button></>}</div>}
      {rows.length > 0 && (
        <table className="h-tabla k-tabla" aria-label={label} aria-multiselectable="true">
          <thead><tr>
            {picking && <th className="k-cas"><span className="k-sr">{t("pick_on")}</span></th>}
            {cols.map(([key, name, cls = "", width]) => (
              <th key={key} className={cls} style={{ width: key === "amount" ? amountWidth : width && (cls.includes("k-dk") || !phone()) ? width : key === "title" ? undefined : 92 }} aria-sort={sort?.key === key ? (sort.dir > 0 ? "ascending" : "descending") : undefined}>
                {name && <button type="button" onClick={() => setSort((s) => (s?.key !== key ? { key, dir: 1 } : s.dir > 0 ? { key, dir: -1 } : null))}>{t(name)}{sort?.key === key ? (sort.dir > 0 ? " ↑" : " ↓") : ""}</button>}
              </th>
            ))}
          </tr></thead>
          <LongList as="tbody" box={body} list={long} items={lines} onKeyDown={onKey}>
            {(r) => {
              if (r === MAILS) return <tr key="mails" className="k-grupo-tr"><td colSpan={cols.length + (picking ? 1 : 0)}>{t("review_mails")}</td></tr>;
              const on = many ? pickedIds.has(r.docId) : r.key === chosen?.key;
              return (
                <tr key={r.key} data-key={r.key} aria-selected={on} tabIndex={r.key === chosen?.key ? 0 : -1} data-hoard-thing={r.type === "mail" ? undefined : r.uri} data-hoard-type={r.type === "deadline" ? "deadline" : "document"} data-hoard-title={r.title}
                  onClick={(e) => choose(r, e)} onDoubleClick={() => open(r)} onContextMenu={(e) => contextMenu(e, r)}>
                  {picking && <td className="k-cas">{r.docId && <input type="checkbox" className="h-cas" checked={pickedIds.has(r.docId)} aria-label={`${t("pick")} ${r.title}`} onChange={() => toggle(r)} onClick={(e) => e.stopPropagation()} />}</td>}
                  {cols.map(([key, , cls = ""]) => <td key={key} className={cls}>{cell(r, key)}</td>)}
                </tr>
              );
            }}
          </LongList>
        </table>
      )}
      {(data.next != null || data.previous != null) && !data.searching && (
        <nav className="k-pase" aria-label={t("nav_papers")}>
          {data.previous != null && <a className="h-btn" href={docsHref({ ...view.filters, desdeDocs: data.previous || "" })}>{t("newer")}</a>}
          {data.next != null && <a className="h-btn" href={docsHref({ ...view.filters, desdeDocs: data.next })}>{t("older")}</a>}
        </nav>
      )}
      {!data.loading && data.rows && rows.length === 0 && <Empty view={view} text={typed} clear={() => search("")} />}
      {menu && <Menu at={menu.at} items={menu.items} label={t("more")} onClose={() => setMenu(null)} />}

    </Frame>
  );
}
