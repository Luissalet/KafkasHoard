"""Agent tools (and the UI's calls) over the letters a paper asks for (see letters.py)."""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from .hoard_link.agentkit import Tool, ann as _ann, confirm as _confirm
from .letters import CHANNELS, KINDS, REASONS
from .law_tools import _d


class LetterOptionsArgs(BaseModel):
    doc: str = Field("", max_length=64, description="Id of the paper the letter answers.")
    deadline: str = Field("", max_length=64, description="Id of the deadline it is written for.")


class LetterPrepareArgs(LetterOptionsArgs):
    kind: str = Field("", max_length=30, description=f"One of {', '.join(KINDS)}. Empty: the likeliest for that paper.")
    reasons: Optional[list[str]] = Field(None, max_length=8, description=f"Paragraphs to add, of those its kind offers: {', '.join(REASONS)}.")


class LetterArgs(BaseModel):
    letter: str = Field(..., max_length=64, description="Id of the letter.")


class LettersListArgs(BaseModel):
    state: Literal["", "draft", "sent"] = ""
    doc: str = Field("", max_length=64)
    limit: int = Field(100, ge=1, le=200)


class LetterUpdateArgs(LetterArgs):
    subject: Optional[str] = Field(None, max_length=200)
    to_name: Optional[str] = Field(None, max_length=160)
    to_address: Optional[str] = Field(None, max_length=400, description="One line per address line.")
    place: Optional[str] = Field(None, max_length=80)
    date: Optional[str] = Field(None, max_length=10, description="YYYY-MM-DD")
    body: Optional[str] = Field(None, max_length=20_000, description="The whole text; a blank line separates paragraphs.")
    reasons: Optional[list[str]] = Field(None, max_length=8, description="The paragraphs that stay: adds the new ones and removes the untouched ones left out.")
    attachments: Optional[list[str]] = Field(None, max_length=20, description="Ids of the papers that go with it, in order.")


class LetterExportArgs(LetterArgs):
    format: Literal["pdf", "docx"] = "pdf"
    attachments: bool = Field(False, description="PDF only: the papers that go with it behind the letter, in one file.")


class LetterSentArgs(LetterArgs):
    on: str = Field("", max_length=10, description="YYYY-MM-DD. Empty: today.")
    channel: str = Field("registry", max_length=20, description=f"How it went: {', '.join(CHANNELS)}.")
    proof: str = Field("", max_length=64, description="Id of the filed receipt, when there is one.")


class LetterDeleteArgs(LetterArgs):
    confirm: bool = Field(False, description="Must be true.")


TOOLS: list[Tool] = [
    Tool("letter_options", _d("Which letters a paper or deadline asks for, and those already begun. Qué escrito pide un papel.",
         "Not renewing a policy, cancelling a contract, ending a rent, allegations, appeal, warranty claim, withdrawal, complaint.", "qué puedo contestar, cómo respondo a esto"),
         LetterOptionsArgs, _ann(True), lambda svc, a: svc.letters.options(a.doc, a.deadline)),
    Tool("letter_prepare", _d("Compose the letter a paper asks for, with its data and its article of law. Preparar un escrito.",
         "Fixed Spanish texts, no model. What Kafka cannot know stays in [brackets] and is listed in missing: ask the person, never invent it.",
         "carta de baja, no renovar el seguro, alegaciones a la multa, recurso de reposición, reclamar garantía, desistimiento, reclamación"),
         LetterPrepareArgs, _ann(False), lambda svc, a: svc.letters.prepare(kind=a.kind, doc_id=a.doc, deadline_id=a.deadline, reasons=a.reasons)),
    Tool("letters_list", _d("Letters being written and sent, with the date they are due. Escritos a medias y enviados.", synonyms="mis escritos, cartas pendientes, qué he enviado"),
         LettersListArgs, _ann(True), lambda svc, a: {"letters": svc.letters.list(state=a.state, doc_id=a.doc, limit=a.limit)}),
    Tool("letter_get", _d("One letter whole: addressee, subject, text, what is missing and what goes with it. Leer un escrito.", synonyms="ver la carta, texto del escrito"),
         LetterArgs, _ann(True), lambda svc, a: svc.letters.get(a.letter)),
    Tool("letter_update", _d("Change a letter: text, addressee, reasons, attached papers. Corregir un escrito.", synonyms="cambiar la carta, añadir un motivo, adjuntar un papel"),
         LetterUpdateArgs, _ann(False, idempotent=True), lambda svc, a: svc.letters.update(a.letter, a.model_dump(exclude={"letter"}, exclude_none=True))),
    Tool("letter_export", _d("Save a letter as PDF or Word; the PDF can carry its papers behind. Guardar un escrito como PDF o Word.", synonyms="imprimir la carta, descargar el escrito"),
         LetterExportArgs, _ann(False, idempotent=True, draft_safe=True), lambda svc, a: svc.letters.export(a.letter, format=a.format, attachments=a.attachments)),
    Tool("letter_sent", _d("Mark a letter as sent: files it, closes its deadline with proof, opens one for the answer. Escrito enviado.",
         "Kafka sends nothing itself. Refused while the letter has gaps. letter_reopen takes it all back.", "ya he enviado la carta, presentado en el registro, burofax enviado"),
         LetterSentArgs, _ann(False, idempotent=True), lambda svc, a: svc.letters.sent(a.letter, on=a.on, channel=a.channel, proof=a.proof)),
    Tool("letter_reopen", _d("Take back «sent»: the letter is a draft again and its deadlines return. Deshacer el envío.", synonyms="no se envió, volver a borrador"),
         LetterArgs, _ann(False, idempotent=True), lambda svc, a: svc.letters.reopen(a.letter)),
]


def _delete(svc: Any, a: LetterDeleteArgs) -> dict[str, Any]:
    row = svc.letters.row(a.letter)
    _confirm(a.confirm, f"letter {row['subject']}")
    svc.letters.delete(a.letter)
    return {"deleted": a.letter}


TOOLS.append(Tool("letter_delete", _d("Delete a letter (confirm=true). Eliminar un escrito.", synonyms="borrar la carta"), LetterDeleteArgs, _ann(False, destructive=True), _delete))
