"""Family delivery arguments, references and completed receipts."""

import hashlib
import json
from typing import Literal
from urllib.parse import unquote, urlsplit

from pydantic import BaseModel, Field

from .errors import KafkaError


class Ref(BaseModel):
    uri: str = Field(description="Stable hoard:// address of the record.")
    revision: str = Field(description="Revision recorded by the owning app.")
    locator: str | None = Field(None, description="Optional exact place within the record.")


class Quote(BaseModel):
    source: Ref
    excerpt: str


class Asset(BaseModel):
    file: Ref
    mime: str
    sha256: str
    size_bytes: int


class Delivery(BaseModel):
    v: Literal[1] = 1
    request_id: str = Field(description="Identifier of this delivery, reused for a retry.")
    flow_id: str = Field(description="Workflow that initiated the delivery.")
    origin: Ref
    scope: dict[str, str]
    project: Ref


class RevisionPayload(BaseModel):
    dossier: Ref
    rendered: Asset
    citations: list[Quote]
    previous: Ref | None = None


class ArchiveRevision(Delivery):
    payload: RevisionPayload


class ArchiveFamilyFile(BaseModel):
    uri: str = Field(description="Address hoard://atlas/file/... of the registered original.")
    revision: str | None = Field(None, description="Exact Atlas revision or sequence number. Defaults to the current revision.")


class AgreementPayload(BaseModel):
    key: str = Field(description="Stable identifier of this agreement within the originating record.")
    agreement: Quote
    due: str = Field(description="Due date in YYYY-MM-DD format.")
    dossier: Ref


class DeadlineFromAgreement(Delivery):
    payload: AgreementPayload


class MilestonePayload(BaseModel):
    key: str = Field(description="Stable identifier of the commitment within its origin record.")
    caption: str = Field(description="What has to be done, with who does it.")
    start: str = Field(description="Due day (YYYY-MM-DD) or local date-time.")
    end: str | None = None
    state: Literal["planned", "done", "cancelled"] = "planned"
    person: str = Field("", description="The other person of the commitment, when there is one.")
    direction: str = Field("", description="i_owe or owed_to_me.")
    quote: str = Field("", description="The words the commitment comes from.")
    dossier: Ref | None = Field(None, description="Dossier that holds the document of the commitment, such as the filed minutes.")


class MilestonePut(Delivery):
    payload: MilestonePayload


class DeadlineFromCitation(BaseModel):
    title: str = Field(description="Title of the follow-up.")
    due: str = Field(description="Date chosen for the follow-up in YYYY-MM-DD format.")
    citation: Quote = Field(description="Exact original reference and the excerpt to keep with the deadline.")
    dossier: str = Field("", description="Keep the new deadline in this dossier when the citation is used from one.")


class DeadlineProof(BaseModel):
    deadline: str = Field(description="ID of the deadline the proof documents.")
    doc: str = Field(description="ID of the filed proof document.")
    page: int | None = Field(None, gt=0, description="Physical page of the proof, when it has a specific page.")
    occurrence: str = Field("", description="Due date of the occurrence. Defaults to the deadline's current date.")


class CompleteDeadlineProof(DeadlineProof):
    occurrence: str = Field(description="Exact due date of the occurrence to complete in YYYY-MM-DD format.")


class AtlasDeadlineProof(ArchiveFamilyFile):
    deadline: str = Field(description="ID of the deadline the archived original documents.")
    page: int | None = Field(None, gt=0, description="Physical page of the proof when known.")
    occurrence: str = Field("", description="Due date of the occurrence. Defaults to the deadline's current date.")


class DocumentDispatch(BaseModel):
    doc: str = Field(description="ID of the filed document to send.")
    project: Ref
    scope: dict[str, str] = Field(default_factory=lambda: {"sphere": "personal"})


class PageExcerpt(BaseModel):
    page: int
    excerpt: str


class SendStudyPassages(DocumentDispatch):
    notebook: Ref
    passages: list[PageExcerpt]


class AttachToApplication(DocumentDispatch):
    application: Ref
    purpose: str


class SendDossierPackage(BaseModel):
    dossier: str = Field(description="ID of the dossier to package.")
    project: Ref


class SendDocumentOriginals(BaseModel):
    doc_ids: list[str] = Field(description="Archived document IDs, in the order to send them.")
    project: Ref = Field(description="Destination project address.")


class DossierCitation(BaseModel):
    dossier: str = Field(description="ID of the dossier that receives the citation.")
    title: str = Field(description="Title of the cited record.")
    citation: Quote = Field(description="Source reference and excerpt to keep in the dossier.")


class DossierDeadline(BaseModel):
    dossier: str = Field(description="ID of the dossier that receives the new deadline.")
    title: str = Field(description="Title of the follow-up.")
    due: str = Field(description="Due date in YYYY-MM-DD format.")


class DeliveryGet(BaseModel):
    request_id: str


class PendingDelivery(BaseModel):
    id: str = Field(description="Identifier from family_pending_deliveries.")


class PendingDeliveries(BaseModel):
    ids: list[str] = Field(description="Pending delivery identifiers to resume.")


class DeliveryHistory(BaseModel):
    uri: str = Field("", description="Show deliveries for this record.")
    dossier: str = Field("", description="Show deliveries filed in this dossier ID.")
    operation: str = Field("", description="Only show this delivery operation, such as document_original_upload.")
    request_id: str = Field("", description="Show the exact delivery with this request ID.")
    offset: int = Field(0, ge=0, description="Skip this many matching deliveries, newest first.")
    limit: int | None = Field(None, ge=1, description="Page size. Omit for the full history.")


def record_id(ref: Ref, app: str, kind: str) -> str:
    address = urlsplit(ref.uri)
    prefix = f"/{kind}/"
    record = address.path.removeprefix(prefix) if address.path.startswith(prefix) else ""
    if address.scheme != "hoard" or address.netloc != app or not record:
        raise KafkaError("invalid", f"Expected a {kind} address from {app}.")
    return unquote(record)


def fingerprint(operation: str, request: Delivery) -> str:
    return hashlib.sha256(json.dumps([operation, request.model_dump(mode="json")], sort_keys=True).encode()).hexdigest()


def completed(request: Delivery, result: Ref, *, details: dict) -> dict:
    return {"status": "done", "request_id": request.request_id, "result": result.model_dump(exclude_none=True),
            "outputs": [], "details": details}
