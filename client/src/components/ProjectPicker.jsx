import React from "react";
import { api } from "../api.js";
import { useApp } from "../context.js";
import { Field, useLoad } from "./ui.jsx";

const labels = {
  es: { project: "Proyecto", choose: "Elige un proyecto", address: "Dirección del proyecto",
    loading: "Cargando proyectos…", empty: "El catálogo no tiene proyectos activos.",
    failed: "No se pudo cargar el catálogo de proyectos." },
  en: { project: "Project", choose: "Choose a project", address: "Project address",
    loading: "Loading projects…", empty: "The catalogue has no active projects.",
    failed: "The project catalogue could not be loaded." },
};

export default function ProjectPicker({ opened, value, onChange, disabled }) {
  const { t, lang } = useApp();
  const copy = labels[lang] || labels.es;
  const { data, error, reload } = useLoad(
    () => opened ? api.call("family_projects", {}) : Promise.resolve(null),
    [opened],
  );
  const projects = data?.projects || [];
  const listed = projects.some(({ uri }) => uri === value);
  return (
    <div className="space-y-2">
      {opened && !data && !error && <p className="h-sub" role="status">{copy.loading}</p>}
      {error && <div className="flex flex-wrap items-center gap-2"><p className="h-sub" role="alert">{copy.failed}</p><button className="h-btn" type="button" onClick={reload}>{t("retry")}</button></div>}
      {data && !projects.length && <p className="h-sub">{copy.empty}</p>}
      {!!projects.length && <Field label={copy.project}>
        <select className="h-sel max-w-full" value={listed ? value : ""} onChange={(event) => onChange(event.target.value)} disabled={disabled}>
          <option value="">{copy.choose}</option>
          {projects.map(({ name, uri }) => <option key={uri} value={uri}>{name}</option>)}
        </select>
      </Field>}
      <Field label={copy.address}>
        <input className="h-campo" value={value} onChange={(event) => onChange(event.target.value)} required disabled={disabled} />
      </Field>
    </div>
  );
}
