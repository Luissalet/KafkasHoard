export function deadlineProofHref(deadline) {
  return `#/?${new URLSearchParams({ deadline, justificantes: "1" })}`;
}
