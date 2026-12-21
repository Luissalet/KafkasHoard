import { useMemo } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { fileFromFamily } from "./FamilyFileIntake.jsx";

// What can be done with a paper or a deadline, with its way back. Lists, the inspector, the menu and the palette share it.
export function useActions() {
  const { t, notify, done, changed, confirm, toastError, dialog } = useApp();
  return useMemo(() => {
    const run = (fn) => async (...args) => { try { return await fn(...args); } catch (error) { toastError(error); return undefined; } };
    const deadline = (id, values) => api.call("deadline_update", { deadline: id, ...values });
    const move = (d, values, message) => run(async () => {
      await deadline(d.id, values);
      changed();
      done(message, async () => { await deadline(d.id, { state: d.state, date: d.date }); changed(); });
    })();
    const a = {
      finish: (d) => move(d, { state: "done" }, d.recurring !== "none" ? t("rolled") : t("marked_done")),
      reopen: (d) => move(d, { state: "open" }, t("reopened")),
      dismiss: (d) => move(d, { state: "dismissed" }, t("dismissed")),
      snooze: (d, days) => move(d, { snooze_days: days }, t("snoozed")),
      removeDeadline: run(async (d) => {
        if (!(await confirm({ title: t("delete_deadline"), message: t("delete_deadline_msg", { title: d.title }) }))) return;
        await api.call("deadline_delete", { deadline: d.id, confirm: true });
        changed();
        notify(t("deleted"));
      }),
      setState: run(async (docs, state, message) => {
        const before = docs.map((doc) => [doc.id, doc.state]);
        for (const doc of docs) await api.call("doc_update", { doc: doc.id, state });
        changed();
        done(message || t(state === "archived" ? "archived_ok" : "saved"), async () => {
          for (const [id, was] of before) await api.call("doc_update", { doc: id, state: was });
          changed();
        });
      }),
      removeDocs: run(async (docs) => {
        const ok = await confirm({ title: t("delete_doc"), message: docs.length === 1 ? t("delete_doc_msg", { title: docs[0].title }) : t("delete_docs_msg", { n: docs.length }) });
        if (!ok) return false;
        for (const doc of docs) await api.call("doc_delete", { doc: doc.id, confirm: true });
        changed();
        notify(t("deleted"));
        return true;
      }),
      reprocess: run(async (doc, llm = false) => {
        const r = await api.call("doc_reprocess", { doc: doc.id, llm });
        changed();
        notify(r.llm === "unavailable" ? t("model_unavailable") : t("reprocessed"));
      }),
      publish: run(async (docs) => {
        const r = await api.call("documents_publish_memory", { doc_ids: docs.map((d) => d.id) });
        const failed = r.items.filter((x) => x.status !== "done").length;
        changed();
        notify(failed ? t("publish_failed", { n: failed }) : t("published_ok"), failed ? "error" : "ok");
      }),
      copyAddress: run(async (kind, id) => {
        await navigator.clipboard.writeText(`hoard://kafka/${kind}/${encodeURIComponent(id)}`);
        notify(t("family_copied"));
      }),
      acceptMail: run(async (m) => { const r = await api.call("mail_accept", { message_id: m.message_id }); changed(); notify(t("mail_filed", { n: r.documents.length })); }),
      ignoreMail: run(async (m) => { await api.call("mail_ignore", { message_id: m.message_id }); changed(); notify(t("mail_ignored")); }),
      scanFolders: run(async () => { const r = await api.call("folder_scan"); changed(); notify(t("folder_scan_result", { n: r.new_documents ?? 0 })); }),
      scanMail: run(async () => {
        const r = await api.call("mail_scan", {});
        if (!r || r.ok === false) throw new Error((r && r.error) || t("scan_failed"));
        changed();
        notify([t("scan_result", { n: r.messages ?? 0, d: r.documents_created ?? 0 }), r.maybe ? t("scan_maybe", { n: r.maybe }) : ""].filter(Boolean).join(". "));
      }),
      letter: run(async (doc) => { const x = await api.call("letter_prepare", { doc: doc.id }); changed(); window.location.hash = `#/escritos/${x.id}`; }),
      fromFamily: fileFromFamily,
      dialog,
    };
    return a;
  }, [t, notify, done, changed, confirm, toastError, dialog]);
}

export const PAYS = new Set(["payment", "tax", "fine_discount"]);

// The menu of a deadline and of a paper: the same entries on right click, in «…» and in the palette.
export function deadlineItems(a, d, t) {
  const open = d.state === "open";
  return [
    open && { label: t(PAYS.has(d.kind) ? "mark_paid" : "mark_done_long"), icon: "ok", words: "hecho pagado cerrar listo done paid close", run: () => a.finish(d) },
    open && { label: t("snooze_1"), icon: "reloj", words: "posponer retrasar later", run: () => a.snooze(d, 1) },
    open && { label: t("snooze_7"), icon: "reloj", words: "posponer retrasar later", run: () => a.snooze(d, 7) },
    open && { label: t("snooze_30"), icon: "reloj", words: "posponer retrasar later", run: () => a.snooze(d, 30) },
    open && { label: t("dismiss_deadline"), icon: "x", run: () => a.dismiss(d) },
    !open && { label: t("reopen"), icon: "girar", run: () => a.reopen(d) },
  ].filter(Boolean);
}

export function docItems(a, doc, t, { viewing } = {}) {
  const go = (hash) => { window.location.hash = hash; };
  return [
    !viewing && { label: t("open_paper"), icon: "documento", keys: t("key_enter"), run: () => go(`#/documentos/${doc.id}`) },
    doc.has_file !== false && { label: t("open_original"), icon: "fuera", run: () => window.open(api.fileUrl(doc.id), "_blank", "noopener") },
    doc.state === "review" && { label: t("mark_ok"), icon: "ok", run: () => a.setState([doc], "ok") },
    { label: t("write_letter"), icon: "lapiz", words: "carta escrito baja alegaciones recurso reclamar garantia letter", run: () => a.letter(doc) },
    null,
    { label: t("to_dossier"), icon: "carpeta", run: () => a.dialog({ kind: "dossier", docs: [doc] }) },
    { label: t("to_project"), icon: "enviar", run: () => a.dialog({ kind: "project", docs: [doc] }) },
    { label: t("to_notebook"), icon: "enviar", run: () => a.dialog({ kind: "send", doc }) },
    { label: t("publish_memory"), icon: "enlace", run: () => a.publish([doc]) },
    (doc.mime || "application/pdf") === "application/pdf" && { label: t("tl_open_in_workshop"), icon: "herramienta", run: () => go(`#/taller?doc=${encodeURIComponent(doc.id)}`) },
    { label: t("compare_with"), icon: "comparar", run: () => go(`#/documentos?comparar=1&antes=${doc.id}`) },
    { label: t("family_copy"), icon: "copiar", run: () => a.copyAddress("document", doc.id) },
    null,
    { label: t("reprocess"), icon: "girar", run: () => a.reprocess(doc) },
    { label: t("reprocess_model"), icon: "girar", run: () => a.reprocess(doc, true) },
    doc.state === "archived" ? { label: t("unarchive"), icon: "archivo", run: () => a.setState([doc], "ok") } : { label: t("archive"), icon: "archivo", run: () => a.setState([doc], "archived") },
    { label: t("delete_paper"), icon: "papelera", keys: t("key_del"), danger: true, run: () => a.removeDocs([doc]) },
  ].filter((x) => x !== false && x !== undefined);
}
