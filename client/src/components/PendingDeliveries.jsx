import React, { useRef } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { RefLink, useReferenceLinks } from "./FamilyHistory.jsx";
import { Busy, Empty, ErrorBox, useBusy, useLoad } from "./ui.jsx";

const labels = {
  es: { title: "Envíos pendientes", loading: "Cargando envíos pendientes…", empty: "Todo enviado.",
    memory: "Publicación en la memoria", original: "Original a un proyecto", project: "Abrir proyecto",
    pages: "Quedan por publicar las páginas.", metadata: "Quedan por publicar los campos de búsqueda.",
    upload: "La subida puede continuar desde el último bloque.", done: "Envío completado.",
    failed: "El envío sigue pendiente.", missing: "El envío ya no está pendiente.",
    noOriginal: "El original ya no está disponible." },
  en: { title: "Pending deliveries", loading: "Loading pending deliveries…", empty: "Everything has been sent.",
    memory: "Publication to memory", original: "Original to a project", project: "Open project",
    pages: "The pages are waiting to be published.", metadata: "The search fields are waiting to be published.",
    upload: "The upload can resume from the last block.", done: "Delivery completed.",
    failed: "The delivery is still pending.", missing: "The delivery is no longer pending.",
    noOriginal: "The original is no longer available." },
};

export default function PendingDeliveries() {
  const { t, lang, version, changed, notify } = useApp();
  const copy = labels[lang] || labels.es;
  const [busy, run] = useBusy();
  const { data, error, reload } = useLoad(() => api.call("family_pending_deliveries", {}), [version]);
  const root = useRef(null);
  useReferenceLinks(root, data, lang);
  return (
    <section className="space-y-2" aria-label={copy.title} ref={root}>
      <h2>{copy.title}</h2>
      {!data && !error && <p className="help" role="status">{copy.loading}</p>}
      {error && <div className="space-y-2"><ErrorBox error={error} /><button className="btn btn-sm" type="button" onClick={reload}>{t("retry")}</button></div>}
      {!error && data && !data.items.length && <Empty>{copy.empty}</Empty>}
      {!error && data?.items.map((item) => (
        <article className="panel panel-tight space-y-2" key={item.id}>
          <div className="flex flex-wrap items-baseline gap-2">
            <h3 className="min-w-0 wrap-anywhere"><RefLink reference={item.document}>{item.title}</RefLink></h3>
            <span className="chip">{item.project ? copy.original : copy.memory}</span>
          </div>
          {copy[item.phase] && <p className="help">{copy[item.phase]}</p>}
          <div className="flex flex-wrap items-center gap-2">
            <Busy className="btn btn-sm" busy={busy[item.id]} onClick={() => run(item.id, async () => {
              const result = await api.call("family_pending_retry", { id: item.id });
              notify(result.status === "no_original" ? copy.noOriginal : copy[result.status]);
              changed();
            })}>{t("retry")}</Busy>
            <RefLink reference={item.project}>{copy.project}</RefLink>
          </div>
        </article>
      ))}
    </section>
  );
}
