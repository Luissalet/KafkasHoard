import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { plainTitle } from "../format.js";
import Frame, { SideGroup, SideRow } from "../components/Frame.jsx";
import { Icon16 } from "../components/kit.jsx";
import { Busy, Chip, ErrorBox, Field, Section, Switch, useBusy, useLoad } from "../components/ui.jsx";

// What each operation takes: `accepts` is the kind of input file, `multi` lets the list hold several, `order` lets the user reorder it.
const OPS = [
  { id: "merge", accepts: "pdf", multi: true, order: true },
  { id: "split", accepts: "pdf" },
  { id: "pages", accepts: "pdf" },
  { id: "compress", accepts: "pdf" },
  { id: "password", accepts: "pdf" },
  { id: "watermark", accepts: "pdf" },
  { id: "images_pdf", accepts: "image", multi: true, order: true, folders: true },
  { id: "office_pdf", accepts: "office" },
  { id: "pdf_images", accepts: "pdf" },
  { id: "markdown", accepts: "scan" },
  { id: "tables", accepts: "scan" },
  { id: "images_compress", accepts: "image", multi: true, folders: true },
  { id: "info", accepts: "pdf" },
];

// The workshop's side panel: what is done with pages, with the file, between formats, by reading, and the rest.
const GROUPS = [["tl_g_pages", ["merge", "split", "pages"]], ["tl_g_file", ["compress", "watermark", "password", "info"]], ["tl_g_convert", ["images_pdf", "office_pdf", "pdf_images", "images_compress"]], ["tl_g_read", ["markdown", "tables"]]];

const IMAGE_EXT = ["png", "jpg", "jpeg", "webp", "bmp", "gif", "tif", "tiff", "heic", "heif"];
const OFFICE_EXT = ["docx", "doc", "odt", "rtf"];
const COLORS = ["gris", "rojo", "azul", "negro", "verde", "naranja"];

const DEFAULTS = {
  split_mode: "pages", split_ranges: "", split_every: 2,
  pg_action: "extract", pg_pages: "", pg_degrees: 90, pg_order: "",
  preset: "ebook", target: "",
  pw_mode: "protect", pw_new: "", pw_owner: "", allow_print: true, allow_copy: true, allow_modify: true,
  wm_text: "", wm_opacity: 30, wm_angle: 45, wm_size: 60, wm_color: "gris", wm_pages: "",
  page_size: "A4", margin: 10, orientation: "auto",
  engine: "auto",
  fmt: "png", dpi: 150, quality: 90, pi_pages: "",
  md_mode: "auto", md_tables: "markdown", md_math: false, md_furniture: false, md_pages: "",
  tb_format: "xlsx", tb_mode: "auto", tb_pages: "",
  limit: "5", unit: "MB", recursive: true, lossless: false, skip_small: false,
};

function KafkaPdfEditor({ status, doc }) {
  const { t, notify } = useApp();
  const [busy, run] = useBusy();
  const [docRef, setDocRef] = useState(doc?.id || "");
  const [page, setPage] = useState("1");
  const [paragraph, setParagraph] = useState("1");
  const [replacement, setReplacement] = useState("");
  const [insertPath, setInsertPath] = useState("");
  const [insertAt, setInsertAt] = useState("2");
  const [rotatePages, setRotatePages] = useState("");
  const [degrees, setDegrees] = useState("90");
  const [catalog, setCatalog] = useState(null);
  const [filter, setFilter] = useState("");
  const [paragraphs, setParagraphs] = useState(null);
  const [revisions, setRevisions] = useState(null);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => { if (doc?.id) setDocRef(doc.id); }, [doc?.id]);

  const showError = (e) => setError(e);
  const inspect = () => run("inspect", async () => {
    try { setError(null); setParagraphs(await api.call("pdf_text_paragraphs", { doc: docRef.trim(), page: Number(page) })); }
    catch (e) { showError(e); }
  });
  const inspectCatalog = () => run("catalog", async () => {
    try { setError(null); setCatalog(await api.call("pdf_catalog", {})); }
    catch (e) { showError(e); }
  });
  const loadRevisions = () => run("revisions", async () => {
    try { setError(null); setRevisions(await api.call("pdf_artifacts", { doc: docRef.trim() })); }
    catch (e) { showError(e); }
  });
  const edit = () => run("edit", async () => {
    try {
      setError(null);
      const actions = [];
      if (replacement.trim()) actions.push({ tool: "text_edit", arguments: { page: Number(page), paragraph: Number(paragraph), text: replacement } });
      if (insertPath.trim()) actions.push({ tool: "page_insert_file", arguments: { path: insertPath.trim(), at: Math.max(1, Number(insertAt) || 1) } });
      if (rotatePages.trim()) {
        const pages = rotatePages.split(/[;,\s]+/).filter(Boolean).map(Number);
        if (pages.some((n) => !Number.isInteger(n) || n < 1)) throw new Error(t("pc_pages_invalid"));
        actions.push({ tool: "page_rotate", arguments: { pages, degrees: Number(degrees) } });
      }
      if (!docRef.trim() || !actions.length) throw new Error(t("pc_need_action"));
      const next = await api.call("pdf_workflow", { doc: docRef.trim(), actions });
      setResult(next);
      setParagraphs(null);
      setRevisions(null);
      notify(t("pc_saved"));
    } catch (e) { showError(e); }
  });
  const available = !!status?.available;
  const filtered = (catalog?.tools || []).filter((item) => !filter || `${item.name} ${item.description}`.toLowerCase().includes(filter.toLowerCase()));

  return (
    <Section id="sec-printcraft" title={t("pc_title")} count={status?.tool_count}>
      <div className="space-y-3">
        <p className="h-sub">{t("pc_intro")}</p>
        <div className="flex flex-wrap items-center gap-2">
          <Chip className={available ? "h-ins-ok" : "h-ins-on"}>{available ? `${status.engine}, ${status.tool_count} ${t("pc_tools")}` : t("pc_unavailable")}</Chip>
        </div>
        {!available && <p className="h-sub">{t("pc_setup")}</p>}
        <div className="k-campos">
          <Field label={t("pc_document")} hint={t("pc_document_hint")}><input className="h-campo k-mono" value={docRef} onChange={(e) => setDocRef(e.target.value)} placeholder="d_…" /></Field>
          <Field label={t("pc_page")}><input className="h-campo num" type="number" min="1" value={page} onChange={(e) => setPage(e.target.value)} /></Field>
          <Field label={t("pc_paragraph")}><input className="h-campo num" type="number" min="1" value={paragraph} onChange={(e) => setParagraph(e.target.value)} /></Field>
          <Field label={t("pc_replacement")} hint={t("pc_replacement_hint")}><input className="h-campo" value={replacement} onChange={(e) => setReplacement(e.target.value)} /></Field>
          <Field label={t("pc_insert_path")} hint={t("pc_insert_path_hint")}><input className="h-campo k-mono" value={insertPath} onChange={(e) => setInsertPath(e.target.value)} placeholder="C:\\...\\insert.pdf" /></Field>
          <Field label={t("pc_insert_at")}><input className="h-campo num" type="number" min="1" value={insertAt} onChange={(e) => setInsertAt(e.target.value)} /></Field>
          <Field label={t("pc_rotate_pages")} hint={t("pc_rotate_pages_hint")}><input className="h-campo" value={rotatePages} onChange={(e) => setRotatePages(e.target.value)} placeholder="1,2" /></Field>
          <Field label={t("pc_degrees")}><select className="h-sel" value={degrees} onChange={(e) => setDegrees(e.target.value)}><option value="90">90°</option><option value="180">180°</option><option value="270">270°</option></select></Field>
        </div>
        <div className="flex flex-wrap gap-2">
          <Busy type="button" className="h-btn" busy={busy.inspect} onClick={inspect} disabled={!available || !docRef.trim()}>{t("pc_inspect")}</Busy>
          <Busy type="button" className="h-btn h-btn-1" busy={busy.edit} onClick={edit} disabled={!available || !docRef.trim()}>{t("pc_run")}</Busy>
          <Busy type="button" className="h-btn" busy={busy.revisions} onClick={loadRevisions} disabled={!docRef.trim()}>{t("pc_revisions")}</Busy>
          <Busy type="button" className="h-btn" busy={busy.catalog} onClick={inspectCatalog}>{t("pc_catalog")}</Busy>
        </div>
        <ErrorBox error={error} />
        {paragraphs && <pre className="k-bloque k-junto k-mono" style={{ maxHeight: 220, overflow: "auto", whiteSpace: "pre-wrap" }}>{JSON.stringify(paragraphs, null, 2)}</pre>}
        {result?.artifacts?.map((item) => <div className="k-bloque k-junto flex flex-wrap items-center gap-2" key={item.artifact_id}>
          <Chip>{item.artifact_id}</Chip><span className="h-sub k-mono" style={{ overflowWrap: "anywhere" }}>{item.path}</span>
          <a className="h-btn" href={api.workshopFileUrl(item.path)}>{t("pc_download")}</a>
        </div>)}
        {revisions?.artifacts?.length > 0 && <ul className="space-y-2">{revisions.artifacts.map((item) => <li className="k-bloque k-junto flex flex-wrap items-center gap-2" key={item.artifact_id}>
          <Chip>{item.artifact_id}</Chip><span className="h-sub">{item.operation}, {item.created_ts ? new Date(item.created_ts * 1000).toLocaleString() : ""}</span>
          <span className="h-sub k-mono">{item.output_sha.slice(0, 16)}…</span><a className="h-btn" href={api.workshopFileUrl(item.path)}>{t("pc_download")}</a>
        </li>)}</ul>}
        {catalog && <div className="space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2"><Chip>{catalog.count} {t("pc_tools")}</Chip><Field label={t("pc_filter")}><input className="h-campo" value={filter} onChange={(e) => setFilter(e.target.value)} /></Field></div>
          <div className="max-h-80 space-y-1 overflow-auto">{filtered.map((item) => <details className="k-bloque k-junto" key={item.name}>
            <summary className="cursor-pointer font-semibold">{item.name}</summary><p className="h-sub mt-1">{item.description}</p>
            <pre className="k-mono mt-2 overflow-auto text-xs">{JSON.stringify(item.input_schema, null, 2)}</pre>
          </details>)}</div>
        </div>}
      </div>
    </Section>
  );
}

const extOf = (name) => { const m = /\.([A-Za-z0-9]+)$/.exec(name || ""); return m ? m[1].toLowerCase() : ""; };
const dirOf = (path) => (path || "").replace(/[\\/][^\\/]*$/, "");
const isDocId = (ref) => /^d_[A-Za-z0-9]+$/.test(ref);

function acceptedExt(op, status) {
  if (op.accepts === "pdf") return ["pdf"];
  if (op.accepts === "scan") return ["pdf", ...(status?.image_extensions?.length ? status.image_extensions : IMAGE_EXT)];
  if (op.accepts === "image") return status?.image_extensions?.length ? status.image_extensions : IMAGE_EXT;
  return status?.office_extensions?.length ? status.office_extensions : OFFICE_EXT;
}

// ------------------------------------------------------------------ tax return folder
function TaxPack() {
  const { t, notify } = useApp();
  const [busy, run] = useBusy();
  const [year, setYear] = useState(String(new Date().getFullYear() - 1));
  const [zip, setZip] = useState(false);
  const [out, setOut] = useState(null);
  const [error, setError] = useState(null);
  const go = (e) => {
    e.preventDefault();
    setError(null);
    run("pack", async () => {
      try {
        const r = await api.call("tax_pack", { year: Number(year), zip });
        setOut(r);
        notify(t("tx_pack_done", { n: (r.files || []).length }));
      } catch (err) { setError(err); }
    });
  };
  return (
    <form className="space-y-3" onSubmit={go} noValidate aria-label={t("tx_pack_title")}>
      <p className="h-sub">{t("tx_pack_help")}</p>
      <div className="flex flex-wrap items-end gap-3">
        <Field label={t("tx_pack_year")} className="w-32"><input className="h-campo num" type="number" min="2000" max="2100" value={year} onChange={(e) => setYear(e.target.value)} /></Field>
        <label className="inline-flex items-center gap-2 h-sub"><input type="checkbox" className="h-cas" checked={zip} onChange={(e) => setZip(e.target.checked)} />{t("tx_pack_zip")}</label>
        <Busy type="submit" className="h-btn h-btn-1" busy={busy.pack} disabled={!year}>{t("tx_pack_go")}</Busy>
      </div>
      <ErrorBox error={error} />
      {out && (
        <div className="space-y-1">
          <div className="k-mono" style={{ overflowWrap: "anywhere" }}>{out.path}</div>
          <div className="h-sub">{t("tx_pack_docs", { n: out.documents ?? 0 })}{out.zip ? `, ${out.zip}` : ""}</div>
          {out.missing?.length > 0 && <div className="h-sub">{t("tx_pack_missing")}: {out.missing.map((m) => m.label).join(", ")}</div>}
        </div>
      )}
    </form>
  );
}

// The first page of a paper, or the picture itself, small.
function FileThumb({ f }) {
  const [failed, setFailed] = useState(false);
  const src = f.kind === "doc" ? api.pageUrl(f.ref, 1) : f.kind === "upload" && IMAGE_EXT.includes(extOf(f.name)) ? api.workshopFileUrl(f.ref, true) : "";
  if (!src || failed) return <Icon16 n="documento" />;
  return <img className="k-papel" src={src} alt="" style={{ width: 34, height: 44, objectFit: "cover", objectPosition: "top" }} onError={() => setFailed(true)} />;
}

// ------------------------------------------------------------------ the file list
function FilePicker({ op, setFiles, job, setJob, status }) {
  const { t, notify, toastError } = useApp();
  const [over, setOver] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [path, setPath] = useState("");
  const input = useRef(null);
  const accepted = acceptedExt(op, status);
  const accept = accepted.map((e) => `.${e}`).join(",");

  const put = (added) => setFiles((current) => (op.multi ? [...current, ...added.filter((a) => !current.some((c) => c.ref === a.ref))] : added.slice(0, 1)));

  const addFiles = async (list) => {
    const chosen = Array.from(list || []);
    if (!chosen.length) return;
    const good = [];
    for (const file of chosen) {
      if (accepted.includes(extOf(file.name))) good.push(file);
      else notify(t("tl_wrong_type", { name: file.name, ext: extOf(file.name) ? `.${extOf(file.name)}` : "?" }), "error");
    }
    if (!good.length) return;
    setUploading(true);
    try {
      const r = await api.workshopUpload(op.multi ? good : good.slice(0, 1), job);
      setJob(r.job);
      for (const x of (r.results || []).filter((y) => !y.ok)) notify(t("tl_upload_failed", { name: x.name, why: x.error || "" }), "error");
      put((r.files || []).map((f) => ({ ref: f.path, name: f.name, kind: "upload", size_text: f.size_text, pages: f.pages, encrypted: f.encrypted, damaged: f.damaged, ranges: "" })));
    } catch (e) {
      toastError(e);
    } finally {
      setUploading(false);
    }
  };

  const addPath = () => {
    const ref = path.trim().replace(/^"|"$/g, "");
    if (!ref) return;
    put([{ ref, name: ref, kind: isDocId(ref) ? "doc" : "path", ranges: "" }]);
    setPath("");
  };

  return (
    <div className="space-y-3">
      <div
        className={`tl-drop ${over ? " tl-drop-over" : ""}`}
        data-own-drop="1"
        onDragEnter={(e) => { e.preventDefault(); setOver(true); }}
        onDragOver={(e) => { e.preventDefault(); setOver(true); }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); addFiles(e.dataTransfer.files); }}
      >
                <span className="h-crece">{t("tl_drop_hint")}</span>
        <input ref={input} type="file" hidden multiple={!!op.multi} accept={accept} onChange={(e) => { addFiles(e.target.files); e.target.value = ""; }} />
        <Busy className="h-btn" busy={uploading} onClick={() => input.current?.click()}>{uploading ? t("tl_uploading") : t("tl_choose")}</Busy>
      </div>

      <div className="flex items-center gap-2">
        <input className="h-campo" value={path} aria-label={t("tl_path")} title={t("tl_path_hint")} placeholder={op.accepts === "image" ? t("tl_path_ph_images") : t("tl_path_ph")}
          onChange={(e) => setPath(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); addPath(); } }} />
        <button type="button" className="h-btn" onClick={addPath} disabled={!path.trim()}><Icon16 n="mas" size={14} />{t("tl_add")}</button>
      </div>


    </div>
  );
}

// What goes into the operation, in its order.
function FileList({ op, files, setFiles }) {
  const { t } = useApp();
  const move = (i, d) => setFiles((list) => {
    const next = list.slice();
    const j = i + d;
    if (j < 0 || j >= next.length) return list;
    [next[i], next[j]] = [next[j], next[i]];
    return next;
  });
  const remove = (i) => setFiles((list) => list.filter((_, k) => k !== i));
  const patch = (i, values) => setFiles((list) => list.map((f, k) => (k === i ? { ...f, ...values } : f)));

  if (!files.length) return <p className="k-t3">{t(op.id === "merge" ? "tl_need_two" : "tl_need_file")}</p>;
  return (

    <ul className="space-y-1.5" aria-label={t("tl_files")}>
          {files.map((f, i) => (
            <li key={f.ref} className="k-junto tl-file">
              <div className="flex items-center gap-2">
                <FileThumb f={f} />
                <span className="h-crece k-corta" title={f.ref}>{f.name}</span>
                {f.kind === "doc" && <Chip>{t("tl_doc")}</Chip>}
                {f.size_text && <span className="h-sub num">{f.size_text}</span>}
                {f.pages ? <span className="h-sub num">{t("tl_pages_n", { n: f.pages })}</span> : null}
                {f.encrypted && <Chip className="h-ins-on">{t("tl_encrypted")}</Chip>}
                {f.damaged && <Chip className="h-ins-x">{t("tl_damaged")}</Chip>}
                {op.order && files.length > 1 && (
                  <>
                    <button type="button" className="h-btn" disabled={i === 0} onClick={() => move(i, -1)} aria-label={t("tl_move_up")} title={t("tl_move_up")}><Icon16 n="subir" size={14} /></button>
                    <button type="button" className="h-btn" disabled={i === files.length - 1} onClick={() => move(i, 1)} aria-label={t("tl_move_down")} title={t("tl_move_down")}><Icon16 n="abajo" size={14} /></button>
                  </>
                )}
                <button type="button" className="h-btn" onClick={() => remove(i)} aria-label={t("delete")} title={t("delete")}><Icon16 n="x" size={14} /></button>
              </div>
              {op.id === "merge" && (
                <input className="h-campo k-mono mt-1.5" value={f.ranges} placeholder={t("tl_file_pages")} aria-label={`${t("tl_file_pages")}: ${f.name}`} onChange={(e) => patch(i, { ranges: e.target.value })} />
              )}
            </li>
          ))}
        </ul>
  );
}

// The papers already filed that this operation can take, to pick with one click.
function Shelf({ op, files, setFiles, title }) {
  const { t, version } = useApp();
  const [text, setText] = useState("");
  const { data } = useLoad(() => api.call("docs_list", { text: text.trim(), limit: 60 }), [text, version]);
  if (op.accepts !== "pdf" && op.accepts !== "scan") return null;
  const docs = (data?.documents || []).filter((d) => d.mime === "application/pdf" || (op.accepts === "scan" && /^image\//.test(d.mime || "")));
  if (!docs.length && !text) return null;
  const pick = (d) => setFiles((list) => {
    if (list.some((f) => f.ref === d.id)) return list.filter((f) => f.ref !== d.id);
    const one = { ref: d.id, name: plainTitle(d.title), kind: "doc", ranges: "" };
    return op.multi ? [...list, one] : [one];
  });
  return (
    <section className="k-parte" aria-label={title}>
      <header><h3>{title}</h3><input className="h-campo" style={{ maxWidth: 220 }} type="search" value={text} placeholder={t("search_paper")} aria-label={t("search_paper")} onChange={(e) => setText(e.target.value)} /></header>
      <div className="k-balda">
        {docs.map((d) => (
          <button key={d.id} type="button" className="h-cosa" aria-selected={files.some((f) => f.ref === d.id)} aria-pressed={files.some((f) => f.ref === d.id)} title={plainTitle(d.title)} onClick={() => pick(d)}
            data-hoard-thing={`hoard://kafka/document/${d.id}`} data-hoard-type="document" data-hoard-title={plainTitle(d.title)}>
            <span className="k-papel block"><ShelfPage id={d.id} /></span><b>{plainTitle(d.title)}</b>
          </button>
        ))}
      </div>
    </section>
  );
}

function ShelfPage({ id }) {
  const [failed, setFailed] = useState(false);
  return failed ? <span className="k-sin-hoja"><Icon16 n="documento" size={22} /></span> : <img src={api.pageUrl(id, 1)} alt="" loading="lazy" onError={() => setFailed(true)} />;
}

// ------------------------------------------------------------------ options of each operation
function Select({ value, onChange, options, label, hint }) {
  return (
    <Field label={label} hint={hint}>
      <select className="h-sel" value={value} onChange={(e) => onChange(e.target.value)}>
        {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select>
    </Field>
  );
}

function Text({ value, onChange, label, hint, type = "text", ...rest }) {
  return (
    <Field label={label} hint={hint}>
      <input className="h-campo" type={type} value={value} onChange={(e) => onChange(e.target.value)} {...rest} />
    </Field>
  );
}

function Check({ checked, onChange, label, hint }) {
  return (
    <Field label={label} hint={hint}><Switch checked={checked} onChange={onChange} label={label} /></Field>
  );
}

function Options({ op, o, set, status }) {
  const { t } = useApp();
  switch (op.id) {
    case "split":
      return (
        <div className="k-campos">
          <Select label={t("tl_split_mode")} value={o.split_mode} onChange={(v) => set("split_mode", v)}
            options={[["pages", t("tl_split_pages")], ["ranges", t("tl_split_ranges")], ["every", t("tl_split_every")]]} />
          {o.split_mode === "ranges" && <Text label={t("tl_ranges")} hint={t("tl_ranges_hint")} className="k-mono" value={o.split_ranges} placeholder="1-3,4-6,7-" onChange={(v) => set("split_ranges", v)} />}
          {o.split_mode === "every" && <Text label={t("tl_every_n")} type="number" min="1" value={o.split_every} onChange={(v) => set("split_every", v)} />}
        </div>
      );
    case "pages":
      return (
        <div className="k-campos">
          <Select label={t("tl_action")} value={o.pg_action} onChange={(v) => set("pg_action", v)}
            options={[["extract", t("tl_act_extract")], ["delete", t("tl_act_delete")], ["rotate", t("tl_act_rotate")], ["reorder", t("tl_act_reorder")]]} />
          {o.pg_action === "rotate" && (
            <Select label={t("tl_degrees")} value={String(o.pg_degrees)} onChange={(v) => set("pg_degrees", Number(v))}
              options={[["90", t("tl_rot_90")], ["180", t("tl_rot_180")], ["270", t("tl_rot_270")]]} />
          )}
          {o.pg_action !== "reorder" && (
            <Text label={t("tl_pages")} hint={o.pg_action === "rotate" ? `${t("tl_rotate_hint")} ${t("tl_pages_hint")}` : t("tl_pages_hint")} value={o.pg_pages} placeholder="1-3,5,8-" onChange={(v) => set("pg_pages", v)} />
          )}
          {o.pg_action === "reorder" && <Text label={t("tl_order")} hint={t("tl_order_hint")} value={o.pg_order} placeholder="3,1,2,4-6" onChange={(v) => set("pg_order", v)} />}
        </div>
      );
    case "compress":
      return (
        <div className="space-y-2">
          <div className="k-campos">
            <Select label={t("tl_preset")} value={o.preset} onChange={(v) => set("preset", v)}
              options={[["screen", t("tl_preset_screen")], ["ebook", t("tl_preset_ebook")], ["printer", t("tl_preset_printer")], ["prepress", t("tl_preset_prepress")]]} />
            <Text label={t("tl_target")} hint={t("tl_target_hint")} type="number" min="0" step="0.1" value={o.target} onChange={(v) => set("target", v)} />
          </div>
          {status && <p className="h-sub">{status.ghostscript ? t("tl_engine_gs") : t("tl_engine_builtin")}</p>}
        </div>
      );
    case "password":
      return (
        <div className="space-y-3">
          <Select label={t("tl_action")} value={o.pw_mode} onChange={(v) => set("pw_mode", v)} options={[["protect", t("tl_mode_protect")], ["unprotect", t("tl_mode_unprotect")]]} />
          {o.pw_mode === "protect" ? (
            <>
              <div className="k-campos">
                <Text label={t("tl_password")} hint={t("tl_password_set_hint")} type="password" autoComplete="new-password" value={o.pw_new} onChange={(v) => set("pw_new", v)} />
                <Text label={t("tl_owner_password")} type="password" autoComplete="new-password" value={o.pw_owner} onChange={(v) => set("pw_owner", v)} />
              </div>
              <div className="space-y-1.5">
                <span className="k-et">{t("tl_allow")}</span>
                <div >
                  <Check checked={o.allow_print} onChange={(v) => set("allow_print", v)} label={t("tl_allow_print")} />
                  <Check checked={o.allow_copy} onChange={(v) => set("allow_copy", v)} label={t("tl_allow_copy")} />
                  <Check checked={o.allow_modify} onChange={(v) => set("allow_modify", v)} label={t("tl_allow_modify")} />
                </div>
              </div>
            </>
          ) : (
            <Text label={t("tl_password_current")} type="password" autoComplete="off" value={o.pw_new} onChange={(v) => set("pw_new", v)} />
          )}
        </div>
      );
    case "watermark":
      return (
        <div className="k-campos">
          <Text label={t("tl_wm_text")} className="sm:col-span-2" value={o.wm_text} placeholder="CONFIDENCIAL" maxLength={200} onChange={(v) => set("wm_text", v)} />
          <Field label={t("tl_wm_opacity", { n: o.wm_opacity })}>
            <input className="h-campo" type="range" min="2" max="100" value={o.wm_opacity} onChange={(e) => set("wm_opacity", Number(e.target.value))} />
          </Field>
          <Text label={t("tl_wm_angle")} type="number" min="-360" max="360" value={o.wm_angle} onChange={(v) => set("wm_angle", v)} />
          <Text label={t("tl_wm_size")} type="number" min="6" max="400" value={o.wm_size} onChange={(v) => set("wm_size", v)} />
          <Select label={t("tl_wm_color")} value={o.wm_color} onChange={(v) => set("wm_color", v)} options={COLORS.map((c) => [c, t(`tl_c_${c}`)])} />
          <Text label={t("tl_file_pages")} hint={t("tl_pages_hint")} value={o.wm_pages} onChange={(v) => set("wm_pages", v)} />
        </div>
      );
    case "images_pdf":
      return (
        <div className="k-campos">
          <Select label={t("tl_page_size")} value={o.page_size} onChange={(v) => set("page_size", v)} options={[["A4", t("tl_size_a4")], ["Letter", t("tl_size_letter")], ["fit", t("tl_size_fit")]]} />
          <Text label={t("tl_margin")} type="number" min="0" max="100" value={o.margin} onChange={(v) => set("margin", v)} />
          <Select label={t("tl_orientation")} value={o.orientation} onChange={(v) => set("orientation", v)} options={[["auto", t("tl_or_auto")], ["portrait", t("tl_or_portrait")], ["landscape", t("tl_or_landscape")]]} />
        </div>
      );
    case "office_pdf":
      return (
        <div className="space-y-2">
          <div className="k-campos">
            <Select label={t("tl_engine")} value={o.engine} onChange={(v) => set("engine", v)} options={[["auto", t("tl_eng_auto")], ["word", t("tl_eng_word")], ["libreoffice", t("tl_eng_lo")]]} />
          </div>
          {status && (status.word || status.libreoffice
            ? <p className="h-sub">{t("tl_office_found", { name: status.word ? t("tl_eng_word") : t("tl_eng_lo") })}</p>
            : <div className="h-aviso">{t("tl_no_office")}</div>)}
        </div>
      );
    case "pdf_images":
      return (
        <div className="k-campos">
          <Select label={t("tl_format")} value={o.fmt} onChange={(v) => set("fmt", v)} options={[["png", "PNG"], ["jpg", "JPG"]]} />
          <Text label={t("tl_dpi")} type="number" min="36" max="600" value={o.dpi} onChange={(v) => set("dpi", v)} />
          {o.fmt === "jpg" && <Text label="JPEG %" type="number" min="10" max="100" value={o.quality} onChange={(v) => set("quality", v)} />}
          <Text label={t("tl_file_pages")} hint={t("tl_pages_hint")} value={o.pi_pages} onChange={(v) => set("pi_pages", v)} />
        </div>
      );
    case "markdown":
      return (
        <div className="space-y-3">
          <div className="k-campos">
            <Select label={t("tl_read_mode")} value={o.md_mode} onChange={(v) => set("md_mode", v)} options={[["auto", t("tl_mode_auto")], ["ocr", t("tl_mode_ocr")]]} />
            <Select label={t("tl_tables_as")} value={o.md_tables} onChange={(v) => set("md_tables", v)} options={[["markdown", t("tl_tables_md")], ["html", t("tl_tables_html")]]} />
            <Text label={t("tl_file_pages")} hint={t("tl_pages_hint")} value={o.md_pages} onChange={(v) => set("md_pages", v)} />
          </div>
          <div className="space-y-2">
            <Check checked={o.md_math} onChange={(v) => set("md_math", v)} label={t("tl_math")} />
            <Check checked={o.md_furniture} onChange={(v) => set("md_furniture", v)} label={t("tl_furniture")} />
          </div>
        </div>
      );
    case "tables":
      return (
        <div className="k-campos">
          <Select label={t("tl_table_format")} value={o.tb_format} onChange={(v) => set("tb_format", v)} options={[["xlsx", t("tl_fmt_xlsx")], ["csv", t("tl_fmt_csv")]]} />
          <Select label={t("tl_read_mode")} value={o.tb_mode} onChange={(v) => set("tb_mode", v)} options={[["auto", t("tl_mode_auto")], ["ocr", t("tl_mode_ocr")]]} />
          <Text label={t("tl_file_pages")} hint={t("tl_pages_hint")} value={o.tb_pages} onChange={(v) => set("tb_pages", v)} />
        </div>
      );
    case "images_compress":
      return (
        <div className="space-y-3">
          <div className="k-campos">
            <Text label={t("tl_limit")} type="number" min="0" step="any" value={o.limit} onChange={(v) => set("limit", v)} />
            <Select label={t("tl_unit")} value={o.unit} onChange={(v) => set("unit", v)} options={[["MB", "MB"], ["KB", "KB"]]} />
          </div>
          <div className="space-y-2">
            <Check checked={o.recursive} onChange={(v) => set("recursive", v)} label={t("tl_recursive")} />
            <Check checked={o.lossless} onChange={(v) => set("lossless", v)} label={t("tl_lossless")} />
            <Check checked={o.skip_small} onChange={(v) => set("skip_small", v)} label={t("tl_skip_small")} />
          </div>
        </div>
      );
    default:
      return null;
  }
}

// ------------------------------------------------------------------ building the tool call from the form
function build(op, files, o, password, t) {
  const need = (what) => ({ error: t("tl_need_value", { what }) });
  const refs = files.map((f) => f.ref);
  if (!files.length) return { error: op.id === "merge" ? t("tl_need_two") : t("tl_need_file") };
  if (op.id === "merge" && files.length < 2) return { error: t("tl_need_two") };
  const file = refs[0];
  const base = password ? { password } : {};
  switch (op.id) {
    case "merge": {
      const ranges = files.map((f) => f.ranges.trim());
      return { tool: "pdf_merge", args: { files: refs, ...(ranges.some(Boolean) ? { ranges } : {}), ...base } };
    }
    case "split": {
      if (o.split_mode === "ranges" && !o.split_ranges.trim()) return need(t("tl_ranges"));
      return { tool: "pdf_split", args: { file, mode: o.split_mode, ...(o.split_mode === "ranges" ? { ranges: o.split_ranges.trim() } : {}), ...(o.split_mode === "every" ? { every: Math.max(1, Number(o.split_every) || 1) } : {}), ...base } };
    }
    case "pages": {
      if ((o.pg_action === "extract" || o.pg_action === "delete") && !o.pg_pages.trim()) return need(t("tl_pages"));
      if (o.pg_action === "reorder" && !o.pg_order.trim()) return need(t("tl_order"));
      const extra = o.pg_action === "reorder" ? { order: o.pg_order.trim() } : o.pg_action === "rotate" ? { degrees: o.pg_degrees, pages: o.pg_pages.trim() } : { pages: o.pg_pages.trim() };
      return { tool: "pdf_pages", args: { action: o.pg_action, file, ...extra, ...base } };
    }
    case "compress": {
      const target = Number(String(o.target).replace(",", "."));
      return { tool: "pdf_compress", args: { file, preset: o.preset, ...(target > 0 ? { target_mb: target } : {}), ...base } };
    }
    case "password": {
      if (!o.pw_new) return need(o.pw_mode === "protect" ? t("tl_password") : t("tl_password_current"));
      if (o.pw_mode === "unprotect") return { tool: "pdf_protect", args: { action: "unprotect", file, password: o.pw_new } };
      return { tool: "pdf_protect", args: { action: "protect", file, password: o.pw_new, ...(o.pw_owner ? { owner_password: o.pw_owner } : {}), ...(password ? { current_password: password } : {}),
        allow_print: o.allow_print, allow_copy: o.allow_copy, allow_modify: o.allow_modify } };
    }
    case "watermark": {
      if (!o.wm_text.trim()) return need(t("tl_wm_text"));
      return { tool: "pdf_watermark", args: { file, text: o.wm_text.trim(), opacity: Number(o.wm_opacity) / 100, angle: Number(o.wm_angle) || 0, font_size: Number(o.wm_size) || 60, color: o.wm_color,
        ...(o.wm_pages.trim() ? { pages: o.wm_pages.trim() } : {}), ...base } };
    }
    case "images_pdf":
      return { tool: "pdf_from_images", args: { images: refs, page_size: o.page_size, margin_mm: Number(o.margin) || 0, orientation: o.orientation } };
    case "office_pdf":
      return { tool: "pdf_from_office", args: { file, engine: o.engine } };
    case "markdown":
      return { tool: "pdf_to_markdown", args: { file, mode: o.md_mode, tables_as: o.md_tables, math: o.md_math, furniture: o.md_furniture,
        ...(o.md_pages.trim() ? { pages: o.md_pages.trim() } : {}), wait_s: 30 } };
    case "tables":
      return { tool: "pdf_tables", args: { file, format: o.tb_format, mode: o.tb_mode, ...(o.tb_pages.trim() ? { pages: o.tb_pages.trim() } : {}), wait_s: 30 } };
    case "pdf_images":
      return { tool: "pdf_to_images", args: { file, format: o.fmt, dpi: Number(o.dpi) || 150, quality: Number(o.quality) || 90, ...(o.pi_pages.trim() ? { pages: o.pi_pages.trim() } : {}), ...base } };
    case "images_compress": {
      const limit = Number(String(o.limit).replace(",", "."));
      if (!(limit > 0)) return need(t("tl_limit"));
      return { tool: "images_compress", args: { sources: refs, ...(o.unit === "KB" ? { limit_kb: limit } : { limit_mb: limit }), recursive: o.recursive, lossless_only: o.lossless, skip_small: o.skip_small, time_limit_s: 0 } };
    }
    default:
      return { tool: "pdf_info", args: { file, ...base } };
  }
}

// ------------------------------------------------------------------ result card
function Output({ out }) {
  const { t, changed, toastError } = useApp();
  const [busy, run] = useBusy();
  const [filed, setFiled] = useState(null);
  const isPdf = /\.pdf$/i.test(out.name || "");
  const file = () => run("file", async () => {
    const r = await api.call("doc_add_file", { path: out.path });
    const id = r?.documents?.[0]?.id || r?.duplicate_of;
    if (!id) throw new Error(r?.error || t("tl_upload_failed", { name: out.name, why: "" }));
    setFiled({ id, duplicate: !!r.duplicate_of });
    changed();
  });
  return (
    <li className="k-bloque k-junto">
      <div className="flex flex-wrap items-center gap-2">
        <Icon16 n="documento" size={14} />
        <span className="h-crece k-corta" title={out.path}>{out.name}</span>
        <span className="h-sub num">{out.size_text}</span>
        {out.pages ? <span className="h-sub num">{t("tl_pages_n", { n: out.pages })}</span> : null}
        <a className="h-btn h-btn-1" href={api.workshopFileUrl(out.path)} download={out.name}>{t("tl_download")}</a>
        {isPdf && !filed && <Busy className="h-btn" busy={busy.file} onClick={file}>{t("tl_file_it")}</Busy>}
        {filed && <a className="h-btn" href={`#/documentos/${filed.id}`}><Chip className="h-ins-ok">{filed.duplicate ? t("tl_filed_dup") : t("tl_filed")}</Chip>{t("tl_open_doc")}</a>}
      </div>
    </li>
  );
}

function Result({ result }) {
  const { t } = useApp();
  const outs = result.outputs || [];
  const shown = outs.slice(0, 8);
  const folder = result.out_dir || (outs[0] ? dirOf(outs[0].path) : "");
  const before = result.size_before;
  const after = result.size_after;
  const pct = before > 0 && after >= 0 && after < before ? Math.round((1 - after / before) * 100) : null;
  const imgs = result.operation === "images_compress";
  const failedItems = (result.items || []).filter((i) => i.status === "failed");
  return (
    <section className="space-y-3" aria-label={t("tl_result")} aria-live="polite">
      <div className="flex flex-wrap items-center gap-2">
        <h2>{t("tl_result")}</h2>
        {result.pages ? <Chip>{t("tl_pages_result", { n: result.pages })}</Chip> : null}
        {before !== undefined && after !== undefined && (
          <span className="h-sub num">{t("tl_before")}: {result.size_before_text} → {t("tl_after")}: {result.size_after_text}</span>
        )}
        {pct !== null && <Chip className="h-ins-ok">{t("tl_saved_pct", { pct })}</Chip>}
      </div>
      {imgs && <p>{t("tl_img_summary", { ok: result.compressed, skipped: result.skipped, failed: result.failed, saved: result.saved_text })}</p>}
      {imgs && result.partial && <div className="h-aviso">{t("tl_partial", { n: result.pending })}</div>}
      {shown.length > 0 && <ul className="space-y-1.5">{shown.map((o) => <Output key={o.path} out={o} />)}</ul>}
      {outs.length > shown.length && <p className="h-sub">{t("tl_outputs_more", { n: outs.length - shown.length })}</p>}
      {folder && <p className="h-sub">{t("tl_saved_in")}: <span className="k-mono">{folder}</span></p>}
      {failedItems.length > 0 && (
        <details>
          <summary className="font-semibold">{t("tl_item_failed")} <Chip>{failedItems.length}</Chip></summary>
          <ul className="h-sub mt-2 space-y-1 pl-4">{failedItems.slice(0, 40).map((i, k) => <li key={k} style={{ overflowWrap: "anywhere" }}>{i.source}: {i.reason}</li>)}</ul>
        </details>
      )}
      {(result.notes || []).map((n, i) => <p key={i} className="h-sub">{n}</p>)}
    </section>
  );
}

// ------------------------------------------------------------------ info and metadata
function Info({ info, onSave, busy }) {
  const { t } = useApp();
  const meta = info.metadata || {};
  const [draft, setDraft] = useState({ title: meta.title || "", author: meta.author || "", subject: meta.subject || "", keywords: meta.keywords || "" });
  const changedKeys = ["title", "author", "subject", "keywords"].filter((k) => draft[k] !== (meta[k] || ""));
  return (
    <section className="space-y-3" aria-label={t("op_info")}>
      {info.locked ? <div className="h-aviso">{t("tl_locked")}</div> : (
        <>
          <dl className="tl-facts">
            <div><dt>{t("tl_info_pages")}</dt><dd className="num">{info.pages}</dd></div>
            <div><dt>{t("tl_info_size")}</dt><dd className="num">{info.size_text}</dd></div>
            <div><dt>{t("tl_info_text")}</dt><dd>{info.scanned ? t("tl_scanned") : t("tl_has_text")}</dd></div>
            {info.encrypted && <div><dt>{t("tl_encrypted")}</dt><dd>AES</dd></div>}
            <div className="tl-facts-wide"><dt>{t("tl_info_sizes")}</dt><dd>{(info.page_sizes || []).map((s) => `${s.pages}: ${s.name || ""} ${s.width_mm}×${s.height_mm} mm`.replace("  ", " ")).join(", ")}</dd></div>
          </dl>
          {(info.notes || []).map((n, i) => <p key={i} className="h-sub">{n}</p>)}
          <div className="k-campos">
            <Text label={t("tl_meta_title")} value={draft.title} onChange={(v) => setDraft({ ...draft, title: v })} />
            <Text label={t("tl_meta_author")} value={draft.author} onChange={(v) => setDraft({ ...draft, author: v })} />
            <Text label={t("tl_meta_subject")} value={draft.subject} onChange={(v) => setDraft({ ...draft, subject: v })} />
            <Text label={t("tl_meta_keywords")} value={draft.keywords} onChange={(v) => setDraft({ ...draft, keywords: v })} />
          </div>
          <p className="h-sub">{t("tl_meta_hint")}</p>
          <Busy className="h-btn h-btn-1" busy={busy} disabled={!changedKeys.length} onClick={() => onSave(Object.fromEntries(changedKeys.map((k) => [k, draft[k]])))}>{t("tl_meta_save")}</Busy>
        </>
      )}
    </section>
  );
}

// ------------------------------------------------------------------ page
export default function Taller({ query }) {
  const { t, notify } = useApp();
  const [busy, run] = useBusy();
  const status = useLoad(() => api.workshopStatus(), []);
  const [opId, setOpId] = useState("");
  const [files, setFiles] = useState([]);
  const [job, setJob] = useState("");
  const [o, setO] = useState(DEFAULTS);
  const [password, setPassword] = useState("");
  const [needPw, setNeedPw] = useState(false);
  const [result, setResult] = useState(null);
  const [info, setInfo] = useState(null);
  const [error, setError] = useState(null);
  const [doc, setDoc] = useState(null);
  const [progress, setProgress] = useState(null);
  const docId = query?.get("doc") || "";

  const op = OPS.find((x) => x.id === opId) || OPS[0];
  const asked = query?.get("op") || (docId ? "pages" : "merge");
  const askedDocs = query?.get("docs") || "";
  const set = (key, value) => setO((v) => ({ ...v, [key]: value }));

  // A document opened from its detail page: offered as the first file of any PDF operation.
  useEffect(() => {
    if (!docId) { setDoc(null); return; }
    setDoc({ id: docId, title: docId });
    api.document(docId).then((r) => setDoc({ id: docId, title: r?.document?.title || docId })).catch(() => {});
  }, [docId]);

  const choose = (next) => {
    setOpId(next.id);
    setResult(null);
    setInfo(null);
    setError(null);
    setNeedPw(false);
    setPassword("");
    // Keep what is still valid for the new operation (a PDF stays for the next PDF operation).
    setFiles((list) => {
      const kind = (f) => (f.kind === "doc" ? "pdf" : f.ext || extOf(f.name));
      const pdfLike = next.accepts === "pdf" || next.accepts === "scan";
      const keep = list.filter((f) => f.kind === "doc" ? pdfLike : (f.kind === "path" && !extOf(f.name) && next.folders) || (next.accepts === "scan" ? kind(f) === "pdf" || IMAGE_EXT.includes(kind(f)) : next.accepts === "pdf" ? kind(f) === "pdf" : next.accepts === "office" ? OFFICE_EXT.includes(kind(f)) : IMAGE_EXT.includes(kind(f))));
      const withDoc = doc && pdfLike && !keep.some((f) => f.ref === doc.id) ? [{ ref: doc.id, name: doc.title, kind: "doc", ranges: "" }, ...keep] : keep;
      return next.multi ? withDoc : withDoc.slice(0, 1);
    });
  };

  useEffect(() => { if (asked === "edit" || asked === "tax") setOpId(asked); else choose(OPS.find((x) => x.id === asked) || OPS[0]); }, [asked, doc?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  // Several papers chosen in the list arrive together.
  useEffect(() => {
    const ids = askedDocs.split(",").filter(Boolean);
    if (!ids.length) return;
    api.call("docs_list", { doc_ids: ids }).then((r) => {
      const name = new Map(r.documents.map((d) => [d.id, d.title]));
      setFiles(ids.map((id) => ({ ref: id, name: name.get(id) || id, kind: "doc", ranges: "" })));
    }).catch(() => {});
  }, [askedDocs]);

  const call = async (tool, args) => {
    try {
      const r = await api.call(tool, args);
      if (r && r.ok === false) throw Object.assign(new Error(r.error || "Error"), { hint: r.hint });
      return r;
    } catch (e) {
      if (/contraseña|password|protegid/i.test(e.message || "")) setNeedPw(true);
      setError(e);
      return null;
    }
  };

  const submit = (e) => {
    e?.preventDefault();
    const built = build(op, files, o, password, t);
    if (built.error) { notify(built.error, "error"); return; }
    setError(null);
    setResult(null);
    setInfo(null);
    run("go", async () => {
      let r = await call(built.tool, built.args);
      // A long read answers with its job: follow it until it is done (the OCR of a long PDF takes a while).
      while (r && r.job_id && (r.status === "queued" || r.status === "running")) {
        setProgress(Math.round((r.progress || 0) * 100));
        r = await call("ocr_status", { job_id: r.job_id, wait_s: 20 });
      }
      setProgress(null);
      if (!r) return;
      if (r.status === "error") { setError(Object.assign(new Error(r.error || "Error"), {})); return; }
      if (built.tool === "pdf_info") setInfo(r);
      else setResult(r);
    });
  };

  const saveMeta = (values) => {
    setError(null);
    run("meta", async () => {
      const r = await call("pdf_metadata_set", { file: files[0].ref, ...values, ...(password ? { password } : {}) });
      if (r) setResult(r);
    });
  };

  const showPassword = needPw || files.some((f) => f.encrypted);

  const opened = opId === "edit" || opId === "tax" ? opId : "";
  const go = (id) => { window.location.hash = `#/taller?${new URLSearchParams({ op: id, ...(docId ? { doc: docId } : {}) })}`; };
  const side = (
    <>
      {GROUPS.map(([name, ids]) => <SideGroup key={name} title={t(name)}>{ids.map((id) => <SideRow key={id} onClick={() => go(id)} here={opId === id}>{t(`op_${id}`)}</SideRow>)}</SideGroup>)}
      <SideGroup title={t("tl_g_more")}><SideRow onClick={() => go("edit")} here={opId === "edit"}>{t("pc_title")}</SideRow><SideRow onClick={() => go("tax")} here={opId === "tax"}>{t("tx_pack_title")}</SideRow></SideGroup>
    </>
  );
  if (opened) return (
    <Frame title={t(opened === "tax" ? "tx_pack_title" : "pc_title")} side={side}>
      <div className="k-hoja"><h1>{t(opened === "tax" ? "tx_pack_title" : "pc_title")}</h1>{opened === "tax" ? <TaxPack /> : <KafkaPdfEditor status={status.data?.printcraft} doc={doc} />}</div>
    </Frame>
  );
  const isInfo = op.id === "info";
  const options = !isInfo && op.id !== "merge";
  return (
    <Frame title={t(`op_${op.id}`)} side={side} className="k-taller" inspectorLabel={t("tl_options")} inspector={
      <form className="contents" onSubmit={submit} noValidate>
        <div className="k-insp-cab"><h2>{t(`op_${op.id}`)}</h2></div>
        <div className="h-rueda"><div className="k-insp">
          <FileList op={op} files={files} setFiles={setFiles} />
          {options && <Options op={op} o={o} set={set} status={status.data} />}
          {showPassword && op.accepts === "pdf" && <Text label={t("tl_src_password")} hint={t("tl_src_password_hint")} type="password" autoComplete="off" value={password} onChange={setPassword} />}
        </div></div>
        <div className="k-pie">
          <span className="h-crece k-t2" aria-live="polite">{progress !== null ? t("tl_running", { pct: progress }) : ""}</span>
          <Busy type="submit" className="h-btn h-btn-1" busy={busy.go} disabled={files.length < (op.id === "merge" ? 2 : 1)}>{t(busy.go ? "tl_working" : isInfo ? "tl_show_info" : `tl_do_${op.id}`)}</Busy>
        </div>
        {progress !== null && <div className="h-prog" style={{ "--v": progress / 100 }} />}
      </form>
    }>
      <h1 className="k-sr">{t(`op_${op.id}`)}</h1>
      <div className="k-hoja">
        <FilePicker op={op} setFiles={setFiles} job={job} setJob={setJob} status={status.data} />
        <ErrorBox error={error} />
        {info && <Info key={`${info.file}-${info.size}`} info={info} onSave={saveMeta} busy={busy.meta} />}
        {result && <Result result={result} />}
        <Shelf op={op} files={files} setFiles={setFiles} title={t("nav_papers")} />
      </div>
    </Frame>
  );
}
