import React, { useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import FamilyHistory, { historyLabels } from "./FamilyHistory.jsx";
import { Busy, ErrorBox, Field, useBusy, useLoad } from "./ui.jsx";

const labels = {
  es: { prepare: "Preparar expediente", question: "Título o pregunta", choose: "Expediente", all: "Todas las entregas", loading: "Cargando expedientes…",
    address: "Dirección del expediente", open: "Abrir expediente", empty: "El expediente está preparado para recibir su primera fuente.",
    download: "Descargar ZIP", ready: "Volver a descargar el paquete" },
  en: { prepare: "Prepare dossier", question: "Title or question", choose: "Dossier", all: "All deliveries", loading: "Loading dossiers…",
    address: "Dossier address", open: "Open dossier", empty: "The dossier is ready to receive its first source.",
    download: "Download ZIP", ready: "Download the package again" },
};

function choose(dossier) {
  window.location.hash = `#/documentos?entregas=${encodeURIComponent(dossier || "1")}`;
}

function DownloadDossier({ id, copy }) {
  const [artifact, setArtifact] = useState(null);
  const [busy, run] = useBusy();
  const download = () => run("download", async () => {
    const result = await api.call("kafka_dossier_package", { dossier: id });
    setArtifact(result);
    window.location.assign(result.download_url);
  });
  return (
    <>
      <Busy className="btn btn-sm" busy={busy.download} onClick={download}>{copy.download}</Busy>
      {artifact && <a className="btn-link" href={artifact.download_url}>{copy.ready}</a>}
    </>
  );
}

export default function DossierWorkspace({ dossier }) {
  const { t, lang, version, changed, notify } = useApp();
  const copy = labels[lang] || labels.es;
  const [question, setQuestion] = useState("");
  const [busy, run] = useBusy();
  const { data, error, reload } = useLoad(() => api.call("kafka_dossier_status"), [version]);
  const dossiers = data?.dossiers || [];
  const selected = dossiers.find((item) => item.id === dossier);
  const uri = dossier ? `hoard://kafka/dossier/${dossier}` : "";

  const prepare = (event) => {
    event.preventDefault();
    if (!question.trim()) return;
    run("prepare", async () => {
      const { id } = await api.call("kafka_dossier_prepare", { question: question.trim(), lang });
      setQuestion("");
      event.target.closest("details")?.removeAttribute("open");
      changed();
      choose(id);
    });
  };
  const copyAddress = async () => {
    try {
      await navigator.clipboard.writeText(uri);
      notify(t("copied"));
    } catch {
      notify(t("copy_failed"), "error");
    }
  };

  return (
    <div className="space-y-4">
      <a className="btn btn-sm" href="#/documentos">{t("nav_documents")}</a>
      <h1>{(historyLabels[lang] || historyLabels.es).title}</h1>
      <div className="grid gap-3 sm:grid-cols-2 sm:items-start">
        <Field label={copy.choose}>
          <select className="field" aria-label={copy.choose} value={dossier} onChange={(event) => choose(event.target.value)}>
            <option value="">{copy.all}</option>
            {dossier && !selected && <option value={dossier}>{dossier}</option>}
            {dossiers.map((item) => <option key={item.id} value={item.id}>{item.question}</option>)}
          </select>
        </Field>
        <details className="panel panel-tight">
          <summary className="font-semibold">{copy.prepare}</summary>
          <form className="mt-3 space-y-3" onSubmit={prepare}>
            <Field label={copy.question}><input className="field" value={question} onChange={(event) => setQuestion(event.target.value)} required /></Field>
            <Busy className="btn btn-primary" type="submit" busy={busy.prepare}>{t("save")}</Busy>
          </form>
        </details>
      </div>
      {!data && !error && <p className="help" role="status">{copy.loading}</p>}
      {error && <><ErrorBox error={error} /><button type="button" className="btn btn-sm" onClick={reload}>{t("retry")}</button></>}
      {selected && (
        <section className="panel space-y-2" aria-label={copy.choose}>
          <h2 className="wrap-anywhere">{selected.question}</h2>
          {selected.sources.length === 0 && <p className="help">{copy.empty}</p>}
          <Field label={copy.address}><input className="field" value={uri} readOnly /></Field>
          <div className="flex flex-wrap gap-2">
            <button type="button" className="btn btn-sm" onClick={copyAddress}>{t("copy")}</button>
            <a className="btn btn-sm" href={`#/expedientes/${encodeURIComponent(selected.id)}`}>{copy.open}</a>
            <DownloadDossier key={selected.id} id={selected.id} copy={copy} />
          </div>
        </section>
      )}
      <FamilyHistory key={dossier} dossier={dossier} showEmpty />
    </div>
  );
}
