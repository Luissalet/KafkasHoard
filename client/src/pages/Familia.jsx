import React from "react";
import { useApp } from "../context.js";
import DocumentComparison from "../components/DocumentComparison.jsx";
import DossierWorkspace from "../components/DossierWorkspace.jsx";
import FamilyHistory from "../components/FamilyHistory.jsx";
import FamilySearch from "../components/FamilySearch.jsx";
import Frame from "../components/Frame.jsx";
import PapersSide from "../components/PapersSide.jsx";

export const isFamilyRoute = ({ page, param, query }) => page === "documentos" && !param && ["entregas", "comparar", "familia"].some((k) => query.has(k));

// Papers with the rest of the family: what was delivered, two versions side by side, and the search over the shared memory.
export default function Familia({ query }) {
  const { t } = useApp();
  const dossier = query.get("entregas");
  const mine = dossier === "1" ? "" : dossier || "";
  const kind = query.has("entregas") ? "deliveries" : query.has("comparar") ? "compare" : "fam_search";
  return (
    <Frame title={t(kind)} side={<PapersSide here={kind} />}>
      <div className="k-hoja">
        {kind === "deliveries" ? (query.get("entrega") ? <FamilyHistory dossier={mine} query={query} browse showEmpty /> : <DossierWorkspace dossier={mine} query={query} />)
          : kind === "compare" ? <DocumentComparison query={query} /> : <FamilySearch query={query} />}
      </div>
    </Frame>
  );
}
