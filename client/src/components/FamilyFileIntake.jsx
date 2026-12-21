import { api } from "../api.js";

// An original of Atlas, filed here with the revision it came from.
export async function fileFromFamily(uri, revision) {
  return api.call("archive_family_file", { uri: uri.trim(), ...(revision?.trim() && { revision: revision.trim() }) });
}

export function fileDetail(receipt) {
  return `#/documentos/${receipt.result.uri.split("/").pop()}`;
}
