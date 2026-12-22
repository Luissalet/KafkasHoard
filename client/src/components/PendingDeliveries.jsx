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
    failed: "El envío sigue pendiente.", missing: "El envío ya no está pendiente.", retryAll: "Reintentar todos",
    completed: (count) => count === 1 ? "Un envío completado." : `${count} envíos completados.`,
    noOriginal: "El original ya no está disponible." },
  en: { title: "Pending deliveries", loading: "Loading pending deliveries…", empty: "Everything has been sent.",
    memory: "Publication to memory", original: "Original to a project", project: "Open project",
    pages: "The pages are waiting to be published.", metadata: "The search fields are waiting to be published.",
    upload: "The upload can resume from the last block.", done: "Delivery completed.",
    failed: "The delivery is still pending.", missing: "The delivery is no longer pending.", retryAll: "Retry all",
    completed: (count) => count === 1 ? "One delivery completed." : `${count} deliveries completed.`,
    noOriginal: "The original is no longer available." },
};

export default function PendingDeliveries() {
  const { t, lang, version, changed, notify } = useApp();
  const copy = labels[lang] || labels.es;
  const [busy, run] = useBusy();
  const { data, error, reload } = useLoad(() => api.call("family_pending_deliveries", {}), [version]);
  const root = useRef(null);
  useReferenceLinks(root, data, lang);
  const retryAll = () => run("all", async () => {
    const { items } = await api.call("family_pending_retry_many", { ids: data.items.map(({ id }) => id) });
    const completed = items.filter(({ status }) => status === "done").length;
    notify(completed ? copy.completed(completed) : items.some(({ status }) => status === "failed") ? copy.failed : copy.missing);
    changed();
  });
  return (
    <section className="space-y-2" aria-label={copy.title} ref={root}>
      <header className="flex flex-wrap items-baseline gap-2">
        <h2>{copy.title}</h2>
        {!error && data?.items.length > 1 && <Busy className="btn btn-sm" busy={busy.all}
          disabled={Object.values(busy).some(Boolean)} onClick={retryAll}>{copy.retryAll}</Busy>}
      </header>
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
            <Busy className="btn btn-sm" busy={busy[item.id]} disabled={busy.all} onClick={() => run(item.id, async () => {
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
