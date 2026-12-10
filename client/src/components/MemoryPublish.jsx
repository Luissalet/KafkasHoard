import React, { useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { familySearchHref } from "./FamilySearch.jsx";
import { Busy, useBusy } from "./ui.jsx";

const labels = {
  es: { publish: "Publicar en la memoria", published: "Documento publicado", search: "Buscar en la memoria",
    pagesFailed: "No se pudieron publicar las páginas.", metadataPending: "Páginas publicadas. Reintenta para completar los datos de búsqueda." },
  en: { publish: "Publish to memory", published: "Document published", search: "Find in memory",
    pagesFailed: "The pages could not be published.", metadataPending: "Pages published. Retry to finish saving the search fields." },
};

export default function MemoryPublish({ doc }) {
  const { t, lang, changed } = useApp();
  const copy = labels[lang] || labels.es;
  const [busy, run] = useBusy();
  const [receipt, setReceipt] = useState(null);
  const publish = () => run("publish", async () => {
    const result = await api.call("document_publish_memory", { doc });
    setReceipt(result);
    if (result.status === "done") changed();
  });
  return (
    <div className="flex flex-wrap items-center gap-2">
      <Busy className="btn btn-sm" busy={busy.publish} onClick={publish}>{receipt?.status === "failed" ? t("retry") : copy.publish}</Busy>
      {receipt?.status === "done" && (
        <div className="flex flex-wrap items-center gap-2" role="status">
          <span>{copy.published}</span><a href={familySearchHref(receipt.details.title)}>{copy.search}</a>
        </div>
      )}
      {receipt?.status === "failed" && (
        <p className="help" role="alert">{receipt.phase === "metadata" ? copy.metadataPending : copy.pagesFailed}</p>
      )}
    </div>
  );
}
