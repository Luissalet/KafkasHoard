export function comparisonHref(before, after, { offset = 0, back = "", dossier = "", beforePages = "", afterPages = "" } = {}) {
  const query = new URLSearchParams({ comparar: "1", antes: before, despues: after });
  if (offset > 0) query.set("desde", String(offset));
  if (back) query.set("vuelta", back);
  if (dossier) query.set("expediente", dossier);
  if (beforePages) query.set("paginasAntes", beforePages);
  if (afterPages) query.set("paginasDespues", afterPages);
  return `#/documentos?${query}`;
}
