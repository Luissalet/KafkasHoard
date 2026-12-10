import React, { useState } from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { Busy, Empty, ErrorBox, Field, useBusy, useLoad } from "./ui.jsx";

const labels = {
  es: { title: "Búsquedas guardadas", name: "Nombre de la búsqueda", save: "Guardar búsqueda", saved: "Búsqueda guardada",
    empty: "Todavía no hay búsquedas guardadas.", loading: "Cargando búsquedas guardadas…", copy: "Copiar enlace" },
  en: { title: "Saved searches", name: "Search name", save: "Save search", saved: "Search saved",
    empty: "There are no saved searches yet.", loading: "Loading saved searches…", copy: "Copy link" },
};

export default function SearchPresets({ area, parameters, href, shareHref = href, canSave = true }) {
  const { t, lang, notify } = useApp();
  const copy = labels[lang] || labels.es;
  const [opened, setOpened] = useState(false);
  const [name, setName] = useState("");
  const [busy, run] = useBusy();
  const { data, error, reload } = useLoad(
    () => opened ? api.call("search_presets_list", { area }) : Promise.resolve(null),
    [area, opened],
  );
  const copyLink = async (preset) => {
    try {
      await navigator.clipboard.writeText(new URL(shareHref(preset.parameters), window.location.href).href);
      notify(t("copied"));
    } catch {
      notify(t("copy_failed"), "error");
    }
  };
  return (
    <details className="panel panel-tight space-y-3" onToggle={(event) => {
      if (event.currentTarget.open) setOpened(true);
    }}>
      <summary className="cursor-pointer font-semibold">{copy.title}</summary>
      {canSave && (
        <form className="flex flex-wrap items-end gap-2" onSubmit={(event) => {
          event.preventDefault();
          run("save", async () => {
            await api.call("search_preset_save", { area, name, parameters });
            setName("");
            notify(copy.saved);
            await reload();
          });
        }}>
          <Field label={copy.name} className="min-w-0 flex-1">
            <input className="field" value={name} onChange={(event) => setName(event.target.value)} required />
          </Field>
          <Busy className="btn btn-sm" type="submit" busy={busy.save}>{copy.save}</Busy>
        </form>
      )}
      {!data && !error && <p className="help" role="status">{copy.loading}</p>}
      {error && <div className="space-y-2"><ErrorBox error={error} /><button className="btn btn-sm" type="button" onClick={reload}>{t("retry")}</button></div>}
      {!error && data && (data.searches.length === 0 ? <Empty>{copy.empty}</Empty> : (
        <ul className="m-0 list-none space-y-2 p-0">
          {data.searches.map((preset) => (
            <li className="flex flex-wrap items-center gap-2" key={preset.id}>
              <a className="min-w-0 flex-1 wrap-anywhere" href={href(preset.parameters)}>{preset.name}</a>
              <button type="button" className="btn btn-sm" aria-label={`${copy.copy} ${preset.name}`} onClick={() => copyLink(preset)}>{copy.copy}</button>
              <Busy className="btn btn-sm" busy={busy[preset.id]} aria-label={`${t("remove")} ${preset.name}`} onClick={() => run(preset.id, async () => {
                await api.call("search_preset_remove", { id: preset.id });
                await reload();
              })}>{t("remove")}</Busy>
            </li>
          ))}
        </ul>
      ))}
    </details>
  );
}
