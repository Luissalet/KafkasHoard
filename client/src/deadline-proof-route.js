export function deadlineProofHref(deadline, dossier = "") {
  const query = new URLSearchParams({ deadline, justificantes: "1" });
  if (dossier) query.set("expediente", dossier);
  return `#/?${query}`;
}

export function dossierProofHref(dossier) {
  return `#/documentos?${new URLSearchParams({ entregas: dossier, justificantes: "1" })}`;
}
