# Kafka's Hoard — agent tools

Every tool is served by the app at `GET /api/agent/tools` and `POST /api/agent/call` (Bearer token from `data/mcp-token`), by the stdio bridge `mcp_server.py`, and to the bundled UI through `POST /api/ui/call`. The argument tables are generated from the code (`python scripts/gen_api_doc.py`).

Through `/api/agent/call` every tool that is not read-only needs a `reason` (3-300 characters, one sentence for the history); the UI route needs none. Agent writes are journaled (`GET /api/agent/journal`) and a whole session can be undone (`POST /api/agent/undo`): `Undo: yes` below means the tool keeps a snapshot and has an undo handler; `Undo: no` writes are reported as not undoable. `draftSafeHint` marks the tools a `drafts` token may call.

## `kafka_link_health`

Check the HTTP tool connection. Comprobar la conexión HTTP de herramientas.

Sinónimos: sonda HTTP, salud del enlace

Annotations: readOnlyHint, idempotentHint.

## `kafka_overview`

Overdue and upcoming deadlines, documents to review, news. Mis papeles y plazos de un vistazo.

Overdue, this week, next 30 days, later; documents and mails that need review; recent documents; notifications since the last visit.
Sinónimos: plazos, vencimientos, qué tengo pendiente, papeles, qué vence, resumen, avisos

Annotations: readOnlyHint, idempotentHint.

## `kafka_status`

Health: folders, mail, OCR, model pass, channels, scheduler, settings. Estado de Kafka.

Sinónimos: configuración, claves, canales de aviso, último escaneo, carpetas vigiladas

Annotations: readOnlyHint, idempotentHint.

## `deadlines_list`

List deadlines: overdue, upcoming, open, done. Lista de plazos y vencimientos.

Filter by kind (payment, renewal, cancel_by, warranty_end, permanence_end, appeal, fine_discount, expiry, itv, tax, custom) and text.
Sinónimos: qué vence este mes, plazos de pago, renovaciones, multas pendientes, garantías

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `filter` (overdue \| upcoming \| open \| done \| all) | no |  |
| `days` (integer) | no | For 'upcoming': how many days ahead. |
| `kind` (string) | no | One of payment, renewal, cancel_by, warranty_end, permanence_end, appeal, fine_discount, expiry, itv, tax, custom. |
| `text` (string) | no |  |
| `source` (string) | no | Only deadlines another app keeps here (e.g. homehoard). |
| `limit` (integer) | no |  |

## `deadline_get`

One deadline with its basis, rule, evidence and document. Detalle de un plazo.

Sinónimos: cuándo vence, de dónde sale esta fecha, plazo concreto

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `deadline` (string) | yes | Deadline id (t_…). |
| `reveal` (boolean) | no | Show personal identifiers unmasked (only when the user asks for that exact number). |

## `deadline_from_citation`

Create a follow-up that keeps a cited passage. Crear un plazo desde una cita.

Keep the exact citation in the deadline history and in the dossier when one is supplied.
Sinónimos: plazo desde una cita, fecha de seguimiento, recordar un pasaje

Annotations: idempotentHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `title` (string) | yes | Title of the follow-up. |
| `due` (string) | yes | Date chosen for the follow-up in YYYY-MM-DD format. |
| `citation` () | yes | Exact original reference and the excerpt to keep with the deadline. |
| `dossier` (string) | no | Keep the new deadline in this dossier when the citation is used from one. |

## `deadline_add_proof`

Attach a filed proof document to a deadline. Añadir justificante a un plazo.

Keeps the document and exact page with the chosen due date. Repeating the same link keeps one attachment.
Sinónimos: añadir justificante, adjuntar comprobante, guardar acreditación

Annotations: idempotentHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `deadline` (string) | yes | ID of the deadline the proof documents. |
| `doc` (string) | yes | ID of the filed proof document. |
| `page` (integer/null) | no | Physical page of the proof, when it has a specific page. |
| `occurrence` (string) | no | Due date of the occurrence. Defaults to the deadline's current date. |

## `deadline_archive_proof`

File an original from the family as deadline proof. Archivar un justificante de la familia.

Files the requested Atlas revision and keeps it as proof of the chosen deadline occurrence.
Sinónimos: justificante de la familia, archivar comprobante, traer justificante de un proyecto

Annotations: idempotentHint, openWorldHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `uri` (string) | yes | Address hoard://atlas/file/... of the registered original. |
| `revision` (string/null) | no | Exact Atlas revision or sequence number. Defaults to the current revision. |
| `deadline` (string) | yes | ID of the deadline the archived original documents. |
| `page` (integer/null) | no | Physical page of the proof when known. |
| `occurrence` (string) | no | Due date of the occurrence. Defaults to the deadline's current date. |

## `deadline_complete_with_proof`

Record the proof and complete its occurrence. Guardar justificante y completar el plazo.

Completes the supplied occurrence if it is still open. Recurring deadlines move to the next date and retain the proof.
Sinónimos: completar con justificante, cerrar con comprobante, marcar hecho con documento

Annotations: idempotentHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `deadline` (string) | yes | ID of the deadline the proof documents. |
| `doc` (string) | yes | ID of the filed proof document. |
| `page` (integer/null) | no | Physical page of the proof, when it has a specific page. |
| `occurrence` (string) | yes | Exact due date of the occurrence to complete in YYYY-MM-DD format. |

## `deadline_list_proofs`

List the filed proof documents of a deadline. Ver justificantes de un plazo.

Returns their due dates and exact document references.
Sinónimos: ver justificantes, comprobantes del plazo, papeles acreditativos

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `deadline` (string) | yes | Deadline id (t_…). |
| `reveal` (boolean) | no | Show personal identifiers unmasked (only when the user asks for that exact number). |

## `document_proof_deadlines`

Find the deadlines a document proves. Ver qué plazos acredita un documento.

Lists the deadline and occurrence for every use of this proof document, with the cited page.
Sinónimos: plazos acreditados, usos del justificante, abrir vencimientos del comprobante

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Document id (d_…). |

## `deadline_add`

Add a deadline by hand or for another app (source + external_key upserts). Añadir un plazo.

With source and external_key (another app of the family, e.g. homehoard) adding again updates the same deadline: a new date reopens it; a title, reminders or date the user changed here and a deadline the user dismissed are kept. basis and rule are shown by deadline_explain.
Sinónimos: recuérdame, apunta una fecha, nuevo vencimiento, aviso, mantenimiento

Annotations: draftSafeHint.

Undo: yes.

| Argument | Required | Description |
|---|---|---|
| `title` (string) | yes |  |
| `date` (string) | no | YYYY-MM-DD |
| `due` (string) | no | YYYY-MM-DD: the same as date, under the name other family apps use. One of date or due is required. |
| `kind` (string) | no | One of payment, renewal, cancel_by, warranty_end, permanence_end, appeal, fine_discount, expiry, itv, tax, custom (the agenda kinds followup, maintenance, exam and the like are filed as custom). |
| `remind` (array/null) | no | Lead days before the date, e.g. [30, 7, 0]. Default depends on the kind. |
| `doc` (string) | no | Document id it belongs to (optional). |
| `recurring` (none \| monthly \| yearly) | no |  |
| `notes` (string) | no |  |
| `note` (string) | no | The same as notes, under the name other family apps use. |
| `amount` (number/null) | no |  |
| `source_ref` (string) | no | hoard://<app>/<kind>/<id> of the record in another app this deadline comes from. With the title it makes adding idempotent: the same pair updates the deadline. |
| `source` (string) | no | App id that owns this deadline (e.g. homehoard). With external_key: adding again updates it. |
| `external_key` (string) | no | The owner app's stable key for this deadline; (source, external_key) never duplicates. |
| `basis` (string) | no | Why this date: the rule or legal basis the owner app applied (shown by deadline_explain). |
| `rule` (string) | no | Short name of the rule or norm, e.g. «RITE IT 3.3» or «Recomendación». |
| `url` (string) | no | Link back to the thing in the owner app; used by notifications. |

## `deadline_update_by_key`

Close, reopen or reschedule a deadline another app keeps here, by its key. Plazo por clave externa.

For the owner app: state done/dismissed closes it, a new date reschedules it. A deadline the user dismissed stays.
Sinónimos: cerrar plazo de otra app, mantenimiento hecho, reprogramar, mover fecha

Annotations: idempotentHint, draftSafeHint.

Undo: yes.

| Argument | Required | Description |
|---|---|---|
| `source` (string) | yes | App id that owns the deadline (e.g. homehoard). |
| `external_key` (string) | yes | The owner app's key for the deadline. |
| `date` (string/null) | no | YYYY-MM-DD: reschedule (a new occurrence: reopened, reminders start again). |
| `state` (string/null) | no | Close (done, dismissed) or reopen. |
| `title` (string/null) | no |  |
| `notes` (string/null) | no |  |

## `deadlines_import`

Add the deadlines of a calendar file, a task or another app's deadline. Importar plazos.

Takes .ics or JSON; the same record again updates its deadline instead of repeating it.
Sinónimos: importar calendario, ics, traer tareas con fecha, añadir varios plazos

Annotations: idempotentHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `path` (string) | no | Absolute path of a calendar (.ics) or JSON file with the deadlines. |
| `items` () | no | Instead of path: one object or a list of {title, date, kind?, amount?, notes?, recurring?, uri?}. |
| `source_ref` (string) | no | hoard:// address of the record they come from. |

## `deadline_update`

Change a deadline: date, title, reminders, done, dismissed, snooze. Editar o cerrar un plazo.

Marking a recurring deadline done moves it to its next occurrence.
Sinónimos: hecho, pagado, posponer, descartar, cambiar fecha, aplazar

Annotations: idempotentHint, draftSafeHint.

Undo: yes.

| Argument | Required | Description |
|---|---|---|
| `deadline` (string) | yes |  |
| `date` (string/null) | no | YYYY-MM-DD |
| `title` (string/null) | no |  |
| `remind` (array/null) | no |  |
| `state` (string/null) | no |  |
| `snooze_days` (integer/null) | no | Move the date this many days from today (or from its date when later). |
| `notes` (string/null) | no |  |
| `recurring` (string/null) | no |  |

## `deadline_explain`

Why a deadline has that date: basis, legal rule, evidence quote, page. Explicar un plazo.

Quote the basis and the citation to the user; Kafka does not give legal advice.
Sinónimos: cómo se calcula, días hábiles, por qué esa fecha, fuente, artículo

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `deadline` (string) | yes | Deadline id (t_…). |
| `reveal` (boolean) | no | Show personal identifiers unmasked (only when the user asks for that exact number). |

## `deadline_delete`

Delete a deadline (confirm=true). Borrar un plazo.

Sinónimos: eliminar plazo, quitar vencimiento

Annotations: destructiveHint.

Undo: yes.

| Argument | Required | Description |
|---|---|---|
| `deadline` (string) | yes |  |
| `confirm` (boolean) | no |  |

## `deadlines_from_minutes`

Add a deadline per dated action item of meeting minutes. Plazos desde el acta de una reunión.

Reads the minutes from Funes through the family hub; items for someone else or without a date are skipped. Adding the same minutes again changes nothing. Own names go in the minutes.me setting.
Sinónimos: acta, reunión, tareas de la reunión, compromisos con fecha, acciones acordadas

Annotations: idempotentHint, openWorldHint, draftSafeHint.

Undo: yes.

| Argument | Required | Description |
|---|---|---|
| `minutes_id` (string) | yes | Id of the minutes in Funes (funes.minutes.ready event, minutes_get). |

## `tax_pack`

Build the income-tax folder of a year: documents, index, CSV, Ledger summary. Paquete de la renta.

Copies (never moves) the year's tax office letters, payslips and withholding certificates, bank certificates, donations, rent, mortgage and loan papers and invoices tagged deducible into «Renta <year>» with index.md, documentos.csv and a zip, and lists the usual certificates that are missing. The fiscal year is the calendar year.
Sinónimos: declaración de la renta, IRPF, Hacienda, certificados, desgravaciones, gastos deducibles, preparar la renta

Annotations: openWorldHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `year` (integer/null) | no | Fiscal year (the calendar year in Spain). Default: the previous year. |
| `out_dir` (string) | no | Absolute folder to create «Renta <year>» in. Default: the workshop folder. |
| `zip` (boolean) | no | Also write «Renta <year>.zip» next to the folder. |

## `document_link_tx`

Link an invoice or receipt to its payment in Ledger; candidates when unsure. Enlazar factura con su pago.

Looks the amount and date up in Ledger through the family hub; a single strong match is linked both ways, otherwise the candidates come back and tx_id picks one.
Sinónimos: a qué pago corresponde esta factura, conciliar factura con movimiento, buscar el cargo, justificante del gasto

Annotations: idempotentHint, openWorldHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc_id` (string) | yes | Document id (d_…) of an invoice or receipt with an amount and a date. |
| `tx_id` (string) | no | Ledger transaction to link (one of the candidates). Empty: look for it and link only a single strong match. |

## `docs_list`

List documents with filters: kind, issuer, year, state, text. Lista de documentos.

Sinónimos: facturas, contratos, pólizas, tickets, multas, notificaciones, mis papeles, buscar documento

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `kind` (string) | no | One of invoice, receipt, bill, contract, insurance, warranty, tax, official_notice, fine, vehicle, identity, subscription, payslip, bank, manual, other. |
| `issuer` (string) | no |  |
| `year` (string) | no |  |
| `state` (string) | no | review, ok or archived. Empty: everything but archived. |
| `text` (string) | no | Matches title, issuer, reference, item, file name or mail subject. |
| `tag` (string) | no | Only documents with this tag. |
| `doc_ids` (array/null) | no | Only these document ids (d_…), archived included; unknown ids are listed in missing. |
| `include_archived` (boolean) | no | Include archived documents in the selection. |
| `limit` (integer) | no |  |
| `offset` (integer/null) | no | Number of matching documents to skip. Set 0 for the first page. |

## `doc_get`

One document: fields, extracted facts with evidence, deadlines, series, page text. Detalle de un documento.

Facts carry a citation [d_id · p. N]. Identifiers are masked unless reveal=true.
Sinónimos: abre este documento, qué dice, importe, emisor, fechas, texto de la página

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Document id (d_…). |
| `include_text` (boolean) | no | Include the page text (capped). |
| `pages` (array/null) | no | Only these page numbers. |
| `reveal` (boolean) | no | Show personal identifiers unmasked (only when the user asks for that exact number). |

## `doc_compare`

Compare two archived documents with changed text and page citations. Comparar versiones de papeles.

Pass before and after document IDs. Optional before_pages/after_pages select physical pages. Aligns lines across page breaks, ignoring only whitespace and empty lines; preserves amounts and repeated rows. Returns ordered changes, same_text (null when equality cannot be established from empty page text), coverage and next_offset. Compare extracted text only: not visual differences or legal interpretation. Originals and deadlines unchanged.
Sinónimos: compare documents, diff, changed clauses, versions, comparar contratos, qué cambió, comparar recibos

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `before` (string) | yes | Earlier archived document ID, d_… |
| `after` (string) | yes | Later archived document ID, d_… |
| `before_pages` (array/null) | no | Physical pages to compare from before; absent means all archived pages. |
| `after_pages` (array/null) | no | Physical pages to compare from after; absent means all archived pages. |
| `offset` (integer) | no | Zero-based change index; use next_offset for more. |
| `limit` (integer) | no | Maximum changes; output byte budget can return fewer, with next_offset. |
| `reveal` (boolean) | no | Show personal identifiers only when the user explicitly requests them. |

## `kafka_dossier`

Dossier for a question over filed sources: cited claims and contradictions. Expediente de una pregunta.

Reads each source's archived text (PDF, mail, text, csv tables, OCR) with fixed rules: relevant passages with [d_id · p. N · l. M] citations, claims (date, amount, duration, percent, obligation) and a cross-source synthesis. Incompatible values are listed side by side with their sources and never resolved; the conclusion separates agreement, conflict and open questions. No model text. Saves the dossier (dos_…).
Sinónimos: expediente, dossier, contrastar documentos, contradicciones, qué dicen los papeles, fechas distintas, importes que no cuadran, cruzar fuentes

Annotations: draftSafeHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `question` (string) | yes | The question the dossier answers, e.g. «¿cuándo y por cuánto se firma la renovación?» |
| `doc_ids` (array/null) | no | Filed documents (d_…) to use as sources, 2 to 12 for a cross-check. Absent: the best full-text matches of the question. |
| `lang` (es \| en) | no | Language of the synthesis texts and open questions. |
| `max_passages` (integer) | no | Relevant passages kept per source. |
| `detail` (summary \| full) | no | summary: relevant claims only; full: every claim read from each source. |

## `kafka_dossier_prepare`

Prepare an empty dossier to receive its first documents. Preparar un expediente.

Returns the address for incoming archive_revision and deadline_from_agreement calls.
Sinónimos: expediente vacio, preparar expediente, recibir acta

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `question` (string) | yes | Question or title of the dossier that will receive the first source. |
| `lang` (es \| en) | no |  |

## `kafka_dossier_package`

Package a dossier with its originals, text and citations. Descargar expediente.

Returns a ZIP download with an index, family references, deadline proof documents and the open deadline calendar.
Sinónimos: expediente comprimido, descargar originales, exportar expediente

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `dossier` (string) | yes | ID of the dossier to package. |

## `kafka_dossier_deadlines`

List the current deadlines of a dossier. Ver plazos del expediente.

Combines deadlines from source documents and received agreements. Each deadline appears once with its current due date.
Sinónimos: agenda del expediente, vencimientos del caso, próximos pasos

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `dossier` (string) | yes | ID of the dossier whose deadlines to list. |
| `include_closed` (boolean) | no | Include closed deadlines alongside open ones. |

## `kafka_dossier_proofs`

List the proof documents of a dossier's deadlines. Ver justificantes del expediente.

Keeps past and closed occurrences with their exact document reference and page.
Sinónimos: justificantes del expediente, comprobantes del caso, ver pruebas del vencimiento

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `dossier` (string) | yes | ID of the dossier to package. |

## `kafka_dossier_add_deadline`

Create a native deadline from a dossier. Crear un plazo en el expediente.

Keeps the deadline in the family agenda and adds its dossier reference to the delivery history.
Sinónimos: crear seguimiento, plazo propio del expediente, vencimiento del caso

Annotations: idempotentHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `dossier` (string) | yes | ID of the dossier that receives the new deadline. |
| `title` (string) | yes | Title of the follow-up. |
| `due` (string) | yes | Due date in YYYY-MM-DD format. |

## `kafka_dossier_calendar`

Export open dossier deadlines as iCalendar. Descargar el calendario del expediente.

Outputs one all-day event per open deadline with its current date, stable identifier and family address.
Sinónimos: calendario del expediente, exportar plazos, descargar ics

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `dossier` (string) | yes | ID of the dossier to package. |

## `kafka_dossier_send_package`

Save the dossier package to an existing project. Guardar expediente en un proyecto.

Uploads the archive in resumable blocks and saves the file address confirmed by the project.
Sinónimos: enviar expediente, guardar zip en proyecto

Annotations: idempotentHint, openWorldHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `dossier` (string) | yes | ID of the dossier to package. |
| `project` () | yes |  |

## `kafka_dossier_add_sources`

Add filed documents to an existing dossier. Añadir fuentes a un expediente.

Existing sources keep their order and new sources are added in the supplied order.
Sinónimos: añadir fuentes, sumar documentos, completar expediente

Annotations: idempotentHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `dossier` (string) | yes | ID of the dossier to add the documents to. |
| `doc_ids` (array) | yes | Filed document IDs, in the order to add them. |

## `kafka_dossier_add_citation`

Keep a family citation in an existing dossier. Guardar una cita en un expediente.

Keep the cited excerpt, revision and locator in the dossier history and its downloadable package.
Sinónimos: guardar cita, vincular pasaje, añadir referencia al expediente

Annotations: idempotentHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `dossier` (string) | yes | ID of the dossier that receives the citation. |
| `title` (string) | yes | Title of the cited record. |
| `citation` () | yes | Source reference and excerpt to keep in the dossier. |

## `archive_revision`

File a delivered revision and its citations in an existing dossier. Archivar revision.

Reads the exact file revision from Atlas, files it as a native document and adds its sources to the dossier.
Sinónimos: acta revisada, archivar anexo, guardar revision

Annotations: idempotentHint, openWorldHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `v` (integer) | no |  |
| `request_id` (string) | yes | Identifier of this delivery, reused for a retry. |
| `flow_id` (string) | yes | Workflow that initiated the delivery. |
| `origin` () | yes |  |
| `scope` (object) | yes |  |
| `project` () | yes |  |
| `payload` () | yes |  |

## `archive_family_file`

File a registered family original by its address. Archivar desde la familia.

Accepts Atlas file addresses and an optional exact revision, reads the verified bytes and keeps the source.
Sinónimos: archivar archivo de atlas, recibir original, importar revision

Annotations: idempotentHint, openWorldHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `uri` (string) | yes | Address hoard://atlas/file/... of the registered original. |
| `revision` (string/null) | no | Exact Atlas revision or sequence number. Defaults to the current revision. |

## `family_file_revision_link`

Resolve the exact source revision of a filed family file. Abrir la revision de origen.

Returns the provider's native URL for the requested revision.
Sinónimos: abrir version original, enlace a revision

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `uri` (string) | yes | Address hoard://atlas/file/... of the registered original. |
| `revision` (string/null) | no | Exact Atlas revision or sequence number. Defaults to the current revision. |

## `deadline_from_agreement`

Create or update a deadline from a cited agreement. Plazo de un acuerdo.

The origin and agreement key keep the same deadline when the due date is corrected.
Sinónimos: acta, acuerdo, corregir fecha, plazo pendiente

Annotations: idempotentHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `v` (integer) | no |  |
| `request_id` (string) | yes | Identifier of this delivery, reused for a retry. |
| `flow_id` (string) | yes | Workflow that initiated the delivery. |
| `origin` () | yes |  |
| `scope` (object) | yes |  |
| `project` () | yes |  |
| `payload` () | yes |  |

## `agenda_put_milestone`

Keep a commitment of another app as one deadline. Plazo de un compromiso del acta.

Origin address and key identify it: a corrected date moves the same deadline and a repeated request id returns the saved receipt. The deadline opens the exact item of its origin. Moving or closing it here tells the origin app (agenda_apply_change), which updates the other apps that hold it.
Sinónimos: compromiso de la reunión, acuerdo con fecha, plazo del acta, cerrar una reunión

Annotations: idempotentHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `v` (integer) | no |  |
| `request_id` (string) | yes | Identifier of this delivery, reused for a retry. |
| `flow_id` (string) | yes | Workflow that initiated the delivery. |
| `origin` () | yes |  |
| `scope` (object) | yes |  |
| `project` () | yes |  |
| `payload` () | yes |  |

## `family_projects`

List available family projects with their addresses. Elegir un proyecto de la familia.

Lists active projects by name and address for sending originals or dossier packages.
Sinónimos: seleccionar proyecto, catálogo de proyectos, destino del envío

Annotations: readOnlyHint, idempotentHint, openWorldHint.

## `document_send_originals`

Send filed originals to a project as individual files. Enviar originales a un proyecto.

Keeps a separate result and receipt per document. Repeating the same original in the same project resumes or reuses its upload.
Sinónimos: enviar varios documentos, copiar originales, guardar archivos en un proyecto

Annotations: idempotentHint, openWorldHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc_ids` (array) | yes | Archived document IDs, in the order to send them. |
| `project` () | yes | Destination project address. |

## `document_send_study_passages`

Send cited document passages to an existing study notebook. Enviar pasajes al cuaderno.

Keeps the cited page and the destination's confirmed reference.
Sinónimos: enviar citas, cuaderno de estudio, remitir pasajes

Annotations: idempotentHint, openWorldHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | ID of the filed document to send. |
| `project` () | yes |  |
| `scope` (object) | no |  |
| `notebook` () | yes |  |
| `passages` (array) | yes |  |

## `document_attach_to_application`

Attach a filed document to a job application. Adjuntar documento a una candidatura.

Sends the document reference rather than a copy and keeps the confirmed destination.
Sinónimos: adjuntar papel, vincular documento, candidatura

Annotations: idempotentHint, openWorldHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | ID of the filed document to send. |
| `project` () | yes |  |
| `scope` (object) | no |  |
| `application` () | yes |  |
| `purpose` (string) | yes |  |

## `family_delivery_get`

Recover the confirmed result of a family delivery. Recuperar una entrega.

Sinónimos: resultado de entrega, recuperar confirmacion

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `request_id` (string) | yes |  |

## `family_delivery_history`

Read family deliveries and citations for a record or dossier. Historial de entregas.

Supports filtering by operation and pagination. Includes a comparison pair when both revisions have been filed.
Sinónimos: historial de revisiones, citas de una entrega

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `uri` (string) | no | Show deliveries for this record. |
| `dossier` (string) | no | Show deliveries filed in this dossier ID. |
| `operation` (string) | no | Only show this delivery operation, such as document_original_upload. |
| `request_id` (string) | no | Show the exact delivery with this request ID. |
| `offset` (integer) | no | Skip this many matching deliveries, newest first. |
| `limit` (integer/null) | no | Page size. Omit for the full history. |

## `family_pending_deliveries`

Find outgoing document deliveries waiting to finish. Ver envíos pendientes.

Lists interrupted or unfinished original uploads and document publications, with their recorded destination.
Sinónimos: envíos pendientes, publicaciones pendientes, envíos interrumpidos

Annotations: readOnlyHint, idempotentHint.

## `family_pending_retry`

Resume a pending original upload or publication. Reintentar un envío pendiente.

Uses the recorded document and destination, and preserves the same successful receipt on retries.
Sinónimos: reanudar envío, reintentar publicación, completar copia

Annotations: idempotentHint, openWorldHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `id` (string) | yes | Identifier from family_pending_deliveries. |

## `family_pending_retry_many`

Resume selected pending document deliveries. Reintentar varios envíos pendientes.

Each attempt reports its own outcome. A destination that is still unavailable remains in the pending list.
Sinónimos: reanudar varios envíos, reintentar todos, completar publicaciones pendientes

Annotations: idempotentHint, openWorldHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `ids` (array) | yes | Pending delivery identifiers to resume. |

## `kafka_dossier_status`

Is a dossier up to date? Lists dossiers or one with its stale sections. Estado del expediente.

Compares the text hash each source had when the dossier was built with the one it has now: fresh, changed or missing. Without dossier it lists all of them. Read-only.
Sinónimos: expediente desactualizado, ha cambiado una fuente, dossier obsoleto, estado del expediente

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `dossier` (string) | no | Dossier id (dos_…). Empty: list every dossier with its state. |
| `detail` (index \| state \| summary \| full) | no | Use index to list only titles and source counts. |

## `kafka_dossier_refresh`

Recompute only the sections of a dossier whose source changed. Actualizar expediente.

Re-reads the changed sources, drops deleted ones, rebuilds synthesis and conclusion; unchanged sources are kept as they were.
Sinónimos: actualizar expediente, refrescar dossier, recalcular lo que cambió

Annotations: idempotentHint, draftSafeHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `dossier` (string) | no | Dossier id (dos_…). Empty: list every dossier with its state. |
| `detail` (state \| summary \| full) | no | state: only fresh/stale per source; summary or full: also the dossier content. |

## `kafka_dossier_delete`

Delete a dossier (derived data; the sources stay). Borrar expediente.

Needs confirm=true. Documents and their deadlines are not touched.
Sinónimos: borrar expediente, eliminar dossier

Annotations: destructiveHint, idempotentHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `dossier` (string) | yes | Dossier id (dos_…). |
| `confirm` (boolean) | no | Must be true: the dossier (derived data only) is removed; sources are untouched. |

## `kafka_requirements_diff`

Clauses added, removed or modified between two versions, with affected claims. Qué requisitos cambiaron.

Aligns clauses by number (cláusula, artículo, N.) then by text similarity; for each change returns both texts with citations, the word changes and the dates, amounts, durations or obligations that differ. Works for two sources too. Archived text only; no legal reading.
Sinónimos: qué cambió, requisitos nuevos, cláusulas modificadas, comparar versiones del contrato, qué requisitos han cambiado

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `before` (string) | yes | Earlier version or first source, d_… |
| `after` (string) | yes | Later version or second source, d_… |
| `lang` (es \| en) | no | Language of the displayed values. |
| `offset` (integer) | no | Zero-based change index; use next_offset for more. |
| `limit` (integer) | no | Maximum clause changes returned. |

## `family_search`

Find family records and their exact citations. Buscar en la familia.

Returns page links and a result count from the central memory.
Sinónimos: buscar otras apps, memoria de la familia, localizar una fuente

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `query` (string) | yes | Search words for family results. |
| `sphere` (string) | no | Memory sphere, or all to include every sphere. |
| `offset` (integer) | no | Number of earlier results to skip. |
| `source_app` (string) | no | Keep results from this application. |
| `kind` (string) | no | Keep results of this memory kind. |
| `order` (relevance \| recent) | no | Sort by relevance or newest source date. |

## `search_presets_list`

List the searches saved in a search view. Ver búsquedas guardadas.

Returns each name and the search parameters to apply again.
Sinónimos: consultas guardadas, ver búsquedas, favoritos de búsqueda

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `area` (documents \| family \| deadlines) | no | Search view that owns these saved searches. |

## `search_preset_save`

Save a named search and its filters. Guardar una búsqueda.

Saving the same name in the same view keeps the saved search ID and updates its filters.
Sinónimos: guardar consulta, fijar búsqueda, actualizar búsqueda guardada

Annotations: idempotentHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `area` (documents \| family \| deadlines) | no | Search view that owns these saved searches. |
| `name` (string) | yes | Name shown in the saved-search list. Saving under the same name replaces its filters. |
| `parameters` (object) | yes | Search text and filters used by this view. |

## `search_preset_remove`

Remove a search from the saved list. Quitar una búsqueda guardada.

Removes the saved filters. The documents and deadlines stay in their views.
Sinónimos: quitar consulta guardada, retirar búsqueda de favoritos

Annotations: idempotentHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `id` (string) | yes | ID returned by search_presets_list. |

## `document_publish_memory`

Index a filed document and its pages in the family memory. Publicar documento.

Uses the same document URI and page locators as the family importer.
Sinónimos: publicar en memoria, indexar paginas, actualizar memoria

Annotations: idempotentHint, openWorldHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | ID of the filed document to index in the family memory. |

## `documents_publish_memory`

Index a selection of filed documents with their pages. Publicar documentos en la memoria.

Returns an independent result for each document. Keep successful results and retry those that report a failure.
Sinónimos: publicar selección, indexar lote, memoria de varios documentos

Annotations: idempotentHint, openWorldHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc_ids` (array) | yes | IDs of the filed documents to index in the family memory. |

## `doc_locate`

Find literal occurrences and their PDF rectangles. Localizar un texto en el original.

Page and occurrence start at 1. Boxes are [left, top, right, bottom] fractions of the rendered page, origin top left. Empty boxes mean text only. Follow next_offset. Identifiers remain masked.
Sinónimos: localiza, buscar importe, cita exacta, recorte, coordenadas, localizar en PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Document id (d_…). |
| `query` (string) | yes | Literal text to locate. Case and whitespace are ignored. |
| `page` (integer/null) | no | Only this page, numbered from one. Omit for all pages. |
| `offset` (integer) | no | Skip this many occurrences, using next_offset. |
| `limit` (integer) | no | Maximum occurrences returned at once. |

## `doc_search`

Full-text search over every page, with snippets and citations. Buscar en los documentos.

Quote only what the snippets say and cite them as [d_id · p. N].
Sinónimos: busca, encuentra, dónde pone, cuánto pagué, número de póliza, buscar en mis papeles

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `query` (string) | yes |  |
| `kind` (string) | no |  |
| `issuer` (string) | no |  |
| `year` (string) | no |  |
| `state` (string) | no |  |
| `doc_ids` (array/null) | no | Search only inside these documents (d_…), e.g. the manuals of one appliance. |
| `limit` (integer) | no |  |
| `reveal` (boolean) | no | Show personal identifiers unmasked (only when the user asks for that exact number). |

## `doc_add_file`

File a document from an absolute path on this computer (PDF, image, .eml, text). Archivar un fichero.

Accepts PDF, image, .eml, .txt, .html, .docx and .pptx. System folders and credential files are refused. Identical content is filed once.
Sinónimos: añade este PDF, sube esta factura, guarda este documento, importar

Annotations: idempotentHint, draftSafeHint.

Undo: yes.

| Argument | Required | Description |
|---|---|---|
| `path` (string) | yes | Absolute path of a PDF, image, .eml, .txt, .html, .docx or .pptx on this computer. |
| `kind` (string) | no | Kind to file it as, when the caller knows it (e.g. manual for an instruction manual); kept like a user edit. One of invoice, receipt, bill, contract, insurance, warranty, tax, official_notice, fine, vehicle, identity, subscription, payslip, bank, manual, other. |
| `item` (string) | no | The product or thing the document is about (optional); kept like a user edit. |

## `doc_add_text`

File a document pasted as text. Archivar un texto pegado.

Sinónimos: pegar texto, guardar este correo, nota

Annotations: idempotentHint, draftSafeHint.

Undo: yes.

| Argument | Required | Description |
|---|---|---|
| `title` (string) | no |  |
| `text` (string) | yes | The document as plain text. |
| `kind` (string) | no | Kind to file it as, when the caller knows it (e.g. manual for an instruction manual); kept like a user edit. One of invoice, receipt, bill, contract, insurance, warranty, tax, official_notice, fine, vehicle, identity, subscription, payslip, bank, manual, other. |
| `item` (string) | no | The product or thing the document is about (optional); kept like a user edit. |

## `doc_update`

Correct a document: title, kind, issuer, ref, amount, dates, item, tags, notes, warranty. Editar documento.

What you fix is kept when the document is re-read, and its deadlines are recomputed.
Sinónimos: corrige el importe, cambia el emisor, es una factura, garantía de 2 años, archivar

Annotations: idempotentHint, draftSafeHint.

Undo: yes.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes |  |
| `title` (string/null) | no |  |
| `kind` (string/null) | no |  |
| `issuer` (string/null) | no |  |
| `ref` (string/null) | no |  |
| `amount` (number/null) | no |  |
| `issue_date` (string/null) | no | YYYY-MM-DD |
| `period_from` (string/null) | no | YYYY-MM-DD |
| `period_to` (string/null) | no | YYYY-MM-DD |
| `item` (string/null) | no |  |
| `tags` (array/null) | no |  |
| `notes` (string/null) | no |  |
| `state` (string/null) | no |  |
| `warranty_years` (number/null) | no | Legal guarantee for this purchase, in years (default 3). |

## `doc_reprocess`

Re-read a document with the current rules (optionally the local model). Reprocesar documento.

Sinónimos: vuelve a leer, recalcula plazos, revisar extracción

Annotations: idempotentHint, draftSafeHint.

Undo: yes.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes |  |
| `llm` (boolean) | no | Also ask the local model when the rules leave the document in review. |

## `doc_delete`

Delete a document and its deadlines (confirm=true). Borrar documento.

The stored file goes too unless another document uses the same content.
Sinónimos: eliminar, quitar, borrar papel

Annotations: destructiveHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes |  |
| `confirm` (boolean) | no |  |

## `extract_preview`

What Kafka would extract from a text (kind, issuer, amounts, dates, deadlines); saves nothing. Vista previa.

Sinónimos: qué plazos tiene este texto, probar extracción, analizar sin guardar

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `text` (string) | yes | The document text. |
| `subject` (string) | no |  |
| `from_address` (string) | no |  |
| `received` (string) | no | YYYY-MM-DD the document arrived (base date when it states none). |
| `reveal` (boolean) | no |  |

## `warranty_check`

Active warranties (legal guarantee) for a product or shop, with days left. Comprobar garantía.

Legal guarantee for goods: 3 years from delivery (RDL 7/2021).
Sinónimos: ¿sigue en garantía?, garantía de, cuánto le queda, compré, devolución, reclamar

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `text` (string) | no | Product or shop. Empty: every active warranty. |
| `include_expired` (boolean) | no |  |

## `series_list`

Documents of the same contract, policy or subscription across periods. Series de documentos.

Sinónimos: mi seguro cada año, histórico de recibos, suscripciones, evolución

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `kind` (string) | no |  |
| `issuer` (string) | no |  |

## `price_history`

Amounts of a series over time with the % change between periods. Histórico de precios.

Sinónimos: cuánto sube, subida de la prima, precio de la luz, evolución del precio, cuota

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `series` (string) | no | Series id (r_…). |
| `issuer` (string) | no | Or an issuer name: every series of that issuer. |

## `mail_scan`

Read paperwork mail now (or N days back, or a query) and file it; see `filed`. Leer el correo ya.

Sinónimos: revisa el correo, importar facturas del correo, busca en el correo, adjuntos

Annotations: idempotentHint, openWorldHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `since_days` (integer/null) | no | How far back to read (default: the configured window). |
| `query` (string) | no | Optional search, e.g. an issuer or a word. |

## `mail_list`

Mails Kafka read: to review (maybe), with documents (doc), noise. Correos leídos y dudosos.

Sinónimos: correos dudosos, qué correos ha leído, adjuntos, revisión

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `kind` (maybe \| doc \| noise \| all) | no |  |
| `state` (new \| filed \| ignored \| all) | no |  |
| `limit` (integer) | no |  |
| `reveal` (boolean) | no |  |

## `mail_accept`

File a doubtful mail (attachments or body) as documents. Aceptar correo dudoso.

Sinónimos: sí es un documento, archivar este correo

Annotations: idempotentHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `message_id` (string) | yes |  |

## `mail_ignore`

Ignore a doubtful mail. Ignorar correo dudoso.

Sinónimos: no es un papel, descartar correo

Annotations: idempotentHint, draftSafeHint.

Undo: yes.

| Argument | Required | Description |
|---|---|---|
| `message_id` (string) | yes |  |

## `mail_status`

Which mail account Kafka reads (Faustus) and whether it answers. Estado del correo.

Sinónimos: cuenta de correo, conexión, Faustus

Annotations: readOnlyHint, idempotentHint, openWorldHint.

## `folders_list`

Watched folders (the inbox and any added) and the last scan. Carpetas vigiladas.

Sinónimos: carpeta de entrada, inbox, dónde dejo los papeles

Annotations: readOnlyHint, idempotentHint.

## `folder_add`

Watch a folder: new files are filed, nothing is moved or deleted. Vigilar una carpeta.

Drive roots, the profile folder and system folders are refused.
Sinónimos: añade carpeta, escanear carpeta, Descargas

Annotations: idempotentHint.

Undo: yes.

| Argument | Required | Description |
|---|---|---|
| `path` (string) | yes | Absolute path of an existing folder. |

## `folder_remove`

Stop watching a folder (its files are untouched). Dejar de vigilar una carpeta.

Sinónimos: quitar carpeta

Annotations: idempotentHint.

Undo: yes.

| Argument | Required | Description |
|---|---|---|
| `path` (string) | yes | Absolute path of an existing folder. |

## `folder_scan`

Scan the watched folders now; `filed` lists each new paper and its deadlines. Escanear carpetas ya.

Sinónimos: busca documentos nuevos, revisa la carpeta

Annotations: idempotentHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `folder` (string) | no | One watched folder; empty scans all. |

## `phileas_sync`

Create warranties from delivered parcels in Phileas's Hoard. Garantías de compras entregadas.

Sinónimos: paquetes entregados, compras, sincronizar envíos, garantía legal 3 años

Annotations: idempotentHint, openWorldHint.

Undo: no.

## `notifications_list`

Notifications sent (newest first). Avisos enviados.

Sinónimos: historial de avisos, qué me has avisado

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `limit` (integer) | no |  |

## `notify_status`

Notification channels: toast, hub, ntfy, Telegram, email. Canales de aviso.

Sinónimos: avisos, notificaciones, Telegram, correo, ntfy

Annotations: readOnlyHint, idempotentHint.

## `notify_test`

Send a test notification through one channel. Probar un canal de aviso.

Sinónimos: prueba de aviso, comprobar notificación

Annotations: openWorldHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `channel` (toast \| hub \| ntfy \| telegram \| email) | yes |  |

## `telegram_find_chat_id`

Find and save the Telegram chat id after writing to the bot. Buscar chat de Telegram.

Sinónimos: configurar Telegram

Annotations: idempotentHint, openWorldHint.

Undo: no.

## `settings_set`

Change settings: reminders per kind, warranty years, region, price alert, intervals. Cambiar ajustes.

Sinónimos: avisarme antes, días de antelación, comunidad autónoma, festivos, idioma, intervalo

Annotations: idempotentHint.

Undo: yes.

| Argument | Required | Description |
|---|---|---|
| `values` (object) | yes | Setting key -> value. See kafka_status → settings for the keys. |

## `secret_set`

Store a key (Telegram, ntfy, SMTP, Faustus folder). Guardar una clave.

Sinónimos: token de Telegram, tema de ntfy, contraseña SMTP

Annotations: idempotentHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `name` (FAUSTUS_DIR \| TELEGRAM_TOKEN \| TELEGRAM_CHAT_ID \| NTFY_TOPIC \| NTFY_TOKEN \| SMTP_HOST \| SMTP_PORT \| SMTP_USER \| SMTP_PASSWORD \| SMTP_FROM \| SMTP_TO) | yes |  |
| `value` (string) | no | Empty clears it. |

## `scheduler_status`

Background jobs: lanes, queue, last scans and reminders. Estado del planificador.

Sinónimos: tareas en segundo plano

Annotations: readOnlyHint, idempotentHint.

## `runs_list`

Recent folder scans, mail scans and syncs with their result. Últimas ejecuciones.

Sinónimos: historial de escaneos, errores

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `limit` (integer) | no |  |

## `housekeeping_run`

Archive old closed deadlines, roll recurring ones, tidy series and caches. Mantenimiento.

Sinónimos: limpiar, ordenar, archivar plazos hechos

Annotations: idempotentHint.

Undo: no.

## `pdf_merge`

Merge PDFs into one, optionally only some pages of each. Unir PDF en uno solo.

Inputs are absolute paths or document ids (d_…); order matters. Writes «<first>_unido.pdf» next to the first file (never overwrites). file_result=true also files the result in Kafka.
Sinónimos: une estos pdf, junta los pdf, juntar documentos, combinar pdf, unir facturas en un solo pdf

Annotations: draftSafeHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `output` (string) | no | Absolute path of the result file. Default: next to the source with a suffix, or in the workshop folder for stored documents. |
| `out_dir` (string) | no | Absolute folder for the result instead of the default one. |
| `file_result` (boolean) | no | Also file each resulting PDF in Kafka as a new document and return its id (doc_ids). |
| `files` (array) | yes | PDFs to join, in order: absolute paths or document ids (d_…). |
| `ranges` (array/null) | no | Optional, same length as files: pages to take from each, e.g. ['', '1-3', '2,5-']. Empty string: all pages. |
| `password` (string) | no | Password for protected inputs (used in memory only). |

## `pdf_split`

Split a PDF: one file per page, per range or every N pages. Dividir un PDF en varios.

Writes the parts into a new folder «<name>_dividido» next to the source.
Sinónimos: divide el pdf, sepáralo por páginas, trocea el pdf, un pdf por página, parte el documento en dos

Annotations: draftSafeHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `file` (string) | yes | PDF: absolute path or document id (d_…). |
| `mode` (pages \| ranges \| every) | no | pages: one file per page. ranges: one file per comma-separated range. every: one file per N pages. |
| `ranges` (string) | no | For mode=ranges, e.g. '1-3,4-6,7-' (also last, -1, odd, even). |
| `every` (integer) | no | For mode=every: pages per file. |
| `password` (string) | no | Password of the PDF if it is protected. |
| `out_dir` (string) | no | Absolute folder for the files. Default: a new folder «<name>_dividido» next to the source. |
| `file_result` (boolean) | no | Also file each part in Kafka as a new document (doc_ids). |

## `pdf_pages`

Extract, delete, rotate or reorder the pages of a PDF. Extraer, quitar, girar o reordenar páginas.

action=extract keeps the given pages; delete removes them; rotate turns them (default all) 90, 180 or 270 degrees clockwise; reorder takes the full new order. Pages: '1-3,5,8-', 'last', '-1', 'odd', 'even'.
Sinónimos: quita la página 3, borra páginas del pdf, saca las páginas 2 a 5, gira el pdf, rota la página, pon las páginas en otro orden, invierte el pdf

Annotations: draftSafeHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `output` (string) | no | Absolute path of the result file. Default: next to the source with a suffix, or in the workshop folder for stored documents. |
| `out_dir` (string) | no | Absolute folder for the result instead of the default one. |
| `file_result` (boolean) | no | Also file each resulting PDF in Kafka as a new document and return its id (doc_ids). |
| `action` (extract \| delete \| rotate \| reorder) | yes | extract: keep only these pages. delete: remove these pages. rotate: turn these pages (default all). reorder: new order of all pages. |
| `file` (string) | yes | PDF: absolute path or document id (d_…). |
| `pages` (string) | no | Pages as '1-3,5,8-', 'last', '-1' (the last), 'odd', 'even'. Needed for extract and delete. |
| `degrees` (integer) | no | For rotate: 90, 180 or 270 clockwise (-90 turns left). |
| `order` (string) | no | For reorder: every page once in the new order, e.g. '3,1,2,4-6', or 'reverse'. |
| `password` (string) | no | Password of the PDF if it is protected. |

## `pdf_compress`

Shrink a PDF (Ghostscript if installed, else built-in), optionally under a size. Comprimir PDF.

target_mb tries stronger settings until the file fits and says when it cannot. Presets: screen, ebook, printer, prepress. Writes «<name>_comprimido.pdf».
Sinónimos: comprime el pdf, que pese menos de 2 MB, reduce el tamaño del pdf, el pdf es muy grande, aligera el documento, para enviarlo por correo

Annotations: draftSafeHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `output` (string) | no | Absolute path of the result file. Default: next to the source with a suffix, or in the workshop folder for stored documents. |
| `out_dir` (string) | no | Absolute folder for the result instead of the default one. |
| `file_result` (boolean) | no | Also file each resulting PDF in Kafka as a new document and return its id (doc_ids). |
| `file` (string) | yes | PDF: absolute path or document id (d_…). |
| `preset` (screen \| ebook \| printer \| prepress) | no | Strength: screen (smallest) < ebook < printer < prepress (best quality). |
| `target_mb` (number/null) | no | Try stronger settings until the file is at most this many MB; reports when that is impossible. |
| `engine` (auto \| ghostscript \| pypdf) | no | auto: Ghostscript when installed, else the built-in compressor. |
| `password` (string) | no | Password of the PDF if it is protected. |

## `pdf_protect`

Put a password on a PDF (AES-256) or remove it. Proteger con contraseña o quitársela a un PDF.

The password is never returned or stored. unprotect needs the current password. Writes «_protegido» or «_sin_clave».
Sinónimos: ponle contraseña, protege el pdf, cifra el documento, quítale la contraseña, desbloquea el pdf, quita la clave

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `output` (string) | no | Absolute path of the result file. Default: next to the source with a suffix, or in the workshop folder for stored documents. |
| `out_dir` (string) | no | Absolute folder for the result instead of the default one. |
| `file_result` (boolean) | no | Also file each resulting PDF in Kafka as a new document and return its id (doc_ids). |
| `action` (protect \| unprotect) | yes | protect: encrypt with AES-256. unprotect: remove the password (needs the current one). |
| `file` (string) | yes | PDF: absolute path or document id (d_…). |
| `password` (string) | yes | protect: the password to set. unprotect: the current password. Never repeated back. |
| `owner_password` (string) | no | protect: optional separate owner password (default: the same). |
| `current_password` (string) | no | protect: password the input already has, if any. |
| `allow_print` (boolean) | no | protect: allow printing. |
| `allow_copy` (boolean) | no | protect: allow copying text. |
| `allow_modify` (boolean) | no | protect: allow editing. |

## `pdf_watermark`

Stamp a text watermark on the pages of a PDF. Marca de agua de texto en un PDF.

Diagonal by default; opacity, angle, size, colour and pages are adjustable. Writes «<name>_marca.pdf».
Sinónimos: marca de agua, ponle CONFIDENCIAL, sello de borrador, texto diagonal en cada página

Annotations: draftSafeHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `output` (string) | no | Absolute path of the result file. Default: next to the source with a suffix, or in the workshop folder for stored documents. |
| `out_dir` (string) | no | Absolute folder for the result instead of the default one. |
| `file_result` (boolean) | no | Also file each resulting PDF in Kafka as a new document and return its id (doc_ids). |
| `file` (string) | yes | PDF: absolute path or document id (d_…). |
| `text` (string) | yes | Watermark text, e.g. CONFIDENCIAL. |
| `opacity` (number) | no | 0.02 to 1 (default 0.3). |
| `angle` (number) | no | Degrees counter-clockwise (default 45, diagonal; 0 is horizontal). |
| `font_size` (number) | no | Size in points; long texts are shrunk to fit the page. |
| `color` (string) | no | gris, rojo, azul, negro, verde, naranja or a code like #808080. |
| `pages` (string) | no | Pages to mark (default all), e.g. '1-3,last'. |
| `password` (string) | no | Password of the PDF if it is protected. |

## `pdf_info`

Pages, sizes, password, metadata and whether a PDF has text. Información y metadatos de un PDF.

Read-only. Tells if it is scanned (no text layer) and if it needs a password.
Sinónimos: cuántas páginas tiene, qué tamaño tiene, quién es el autor, está protegido, es un escaneo, propiedades del pdf

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `file` (string) | yes | PDF: absolute path or document id (d_…). |
| `password` (string) | no | Password of the PDF if it is protected. |

## `pdf_metadata_set`

Set the title, author, subject or keywords of a PDF. Cambiar metadatos de un PDF.

Omit a field to keep it; an empty string clears it. Writes «<name>_metadatos.pdf».
Sinónimos: cámbiale el título al pdf, pon el autor, edita las propiedades, palabras clave

Annotations: draftSafeHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `output` (string) | no | Absolute path of the result file. Default: next to the source with a suffix, or in the workshop folder for stored documents. |
| `out_dir` (string) | no | Absolute folder for the result instead of the default one. |
| `file_result` (boolean) | no | Also file each resulting PDF in Kafka as a new document and return its id (doc_ids). |
| `file` (string) | yes | PDF: absolute path or document id (d_…). |
| `title` (string/null) | no | New title (empty string clears it; omit to keep). |
| `author` (string/null) | no | New author (empty string clears it; omit to keep). |
| `subject` (string/null) | no | New subject (empty string clears it; omit to keep). |
| `keywords` (string/null) | no | New keywords, comma separated (empty string clears them; omit to keep). |
| `password` (string) | no | Password of the PDF if it is protected. |

## `pdf_from_images`

Make a PDF from images (JPG, PNG, WEBP, HEIC), one per page. Pasar fotos a PDF.

Page size A4, Letter or fit; margin; photo orientation is honoured. A folder means all its images in name order.
Sinónimos: pasa estas fotos a pdf, junta las imágenes en un pdf, escaneos a pdf, hazme un pdf con estas capturas

Annotations: draftSafeHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `output` (string) | no | Absolute path of the result file. Default: next to the source with a suffix, or in the workshop folder for stored documents. |
| `out_dir` (string) | no | Absolute folder for the result instead of the default one. |
| `file_result` (boolean) | no | Also file each resulting PDF in Kafka as a new document and return its id (doc_ids). |
| `images` (array) | yes | Images in page order: absolute paths, document ids or a folder (its images, in natural name order). |
| `page_size` (A4 \| Letter \| fit) | no | Page size, or fit: each page takes its image's size. |
| `margin_mm` (number) | no | Margin around each image in millimetres. |
| `orientation` (auto \| portrait \| landscape) | no | auto: landscape for wide images. |

## `pdf_from_office`

Convert Word, ODT or RTF documents to PDF (Word or LibreOffice). Convertir un Word a PDF.

Uses Microsoft Word on Windows when installed, otherwise LibreOffice; says clearly when neither exists. Writes «<name>.pdf» next to the source.
Sinónimos: convierte el word a pdf, pasa el docx a pdf, guarda el documento como pdf, de doc a pdf

Annotations: draftSafeHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `output` (string) | no | Absolute path of the result file. Default: next to the source with a suffix, or in the workshop folder for stored documents. |
| `out_dir` (string) | no | Absolute folder for the result instead of the default one. |
| `file_result` (boolean) | no | Also file each resulting PDF in Kafka as a new document and return its id (doc_ids). |
| `file` (string) | yes | A .docx, .doc, .odt or .rtf file: absolute path or document id (d_…). |
| `engine` (auto \| word \| libreoffice) | no | auto: Word on Windows when installed, else LibreOffice. |

## `pdf_to_images`

Render PDF pages as PNG or JPG images. Pasar páginas de un PDF a imágenes.

Writes into a new folder «<name>_imagenes». dpi 36-600 (default 150).
Sinónimos: pdf a png, pdf a jpg, exporta las páginas como imágenes, saca una foto de cada página

Annotations: draftSafeHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `file` (string) | yes | PDF: absolute path or document id (d_…). |
| `pages` (string) | no | Pages to render (default all), e.g. '1-3'. |
| `format` (png \| jpg) | no | Image format of each page. |
| `dpi` (integer) | no | Resolution (default 150). |
| `quality` (integer) | no | JPEG quality. |
| `password` (string) | no | Password of the PDF if it is protected. |
| `out_dir` (string) | no | Absolute folder. Default: a new folder «<name>_imagenes» next to the source. |

## `images_compress`

Compress PNG, JPEG and WEBP images under a size limit, single or folder. Comprimir imágenes.

Copies, never touches the originals: lossless first, then fewer colours or lower quality, then smaller size. lossless_only reports what cannot fit. A folder goes to «<folder>_comprimidas»; a file to «<name>_comprimida».
Sinónimos: comprime las imágenes, que cada png pese menos de 5 MB, reduce el tamaño de las fotos, las fotos pesan mucho, optimiza los png

Annotations: draftSafeHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `sources` (array) | yes | Image files (PNG, JPEG, WEBP), document ids or folders: absolute paths. |
| `limit_mb` (number/null) | no | Maximum size of each image in MB (1 MB = 1024 KB). |
| `limit_kb` (number/null) | no | Maximum size of each image in KB (use this or limit_mb). |
| `recursive` (boolean) | no | Folders: include subfolders. |
| `lossless_only` (boolean) | no | Never lower quality or size: images that stay above the limit are reported as failed. |
| `skip_small` (boolean) | no | Leave images already under the limit alone (not copied). |
| `out_dir` (string) | no | Absolute output folder. Default: «<folder>_comprimidas» next to a folder, or «<name>_comprimida» next to a file. An existing file there is skipped. |
| `time_limit_s` (number) | no | Stop after this many seconds and say what is left (0: no limit); repeat with the same out_dir to continue. |

## `doc_extract`

Text of a file, scans too: PDF, image, Office, html, eml. Leer un documento, con OCR si es escaneo.

Stateless: nothing is filed in Kafka. Returns kind, title, text, units (page, section, slide, sheet), needs_ocr, notes and pages_ocr; pages without a text layer are read with OCR (ocr=auto|off|force). A long scan answers a job_id: follow it with ocr_status.
Sinónimos: extrae el texto, lee este pdf escaneado, OCR, leer una foto de un documento, texto de un word, contenido del fichero

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `path` (string) | yes | Absolute path of the file to read: PDF, image, docx, odt, pptx, xlsx, epub, rtf, html, eml or text. |
| `ocr` (auto \| off \| force) | no | auto: OCR only the pages without a text layer. off: never. force: every page. |
| `max_pages` (integer) | no | Read at most this many pages. |
| `lang` (string) | no | Language of the text for OCR (es, en, fr, pt, it, de, ca). |
| `wait_s` (number) | no | Wait up to this many seconds (clamped to 150) for the result; past it the answer is the running job (job_id, status): follow it with ocr_status. |

## `ocr_image`

OCR of one image: its text, and the lines with boxes on request. Leer el texto de una imagen.

Spanish by default. 503 ocr_unavailable (with an install hint) when no engine is installed.
Sinónimos: reconocer texto, captura de pantalla, foto de un ticket, texto de una imagen, OCR

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `path` (string) | yes | Absolute path of the image (PNG, JPEG, WEBP, HEIC, BMP, TIFF, GIF). |
| `lang` (string) | no | Language of the text (es, en, fr, pt, it, de, ca). |
| `blocks` (boolean) | no | Also return every recognised line with its box and confidence. |
| `markdown` (boolean) | no | Also return the page as Markdown and its layout blocks (Indra); other engines give the text as the Markdown. |
| `engine` (string) | no | Use this engine for this call only: auto, indra, current or an engine name. Empty: the Kafka setting «Motor de OCR». |
| `structure` (boolean) | no | Also return structure: Markdown with tables, typed blocks (heading, paragraph, list, table, caption, footnote, page_header, page_footer, picture, equation) in reading order with their lines, tables as rows and CSV, the language. |
| `tables_as` (markdown \| html) | no | Tables in the structured Markdown: GitHub tables, or HTML (keeps merged cells). |
| `math` (boolean) | no | Write equations as LaTeX (Indra; slower, its models download on first use). |
| `furniture` (boolean) | no | Keep page headers and footers in the Markdown. |

## `ocr_file`

OCR of an image with the chosen engine, plus Markdown and timing. Leer una imagen con el motor.

Like ocr_image but returns blocks and markdown by default plus seconds and the engine asked for; engine compares auto, indra and current without changing the setting.
Sinónimos: comparar motores de OCR, leer captura con indra, markdown de una imagen, cuánto tarda el OCR

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `path` (string) | yes | Absolute path of the image (PNG, JPEG, WEBP, HEIC, BMP, TIFF, GIF). PDFs go through ocr_pdf. |
| `engine` (string) | no | auto, indra or current for this call only (compare engines). Empty: the Kafka setting «Motor de OCR». |
| `lang` (string) | no | Language of the text (es, en, fr, pt, it, de, ca). |
| `blocks` (boolean) | no | Return every recognised line with its box and confidence. |
| `markdown` (boolean) | no | Return the page as Markdown and its layout blocks. |
| `structure` (boolean) | no | Also return the structure (typed blocks, tables as rows, language), as in ocr_image. |

## `ocr_engine`

Choose or report the OCR engine (auto, indra, current). Elegir el motor de OCR.

Without engine it only reports. auto uses Indra when installed and the current engines as backup; current is winocr, rapidocr, light-ocr, tesseract. Returns the engine report (installed engines, chain, chosen engine). Same as the setting «Motor de OCR».
Sinónimos: motor de OCR, cambiar a indra, usar rapidocr, qué motor de OCR hay

Annotations: idempotentHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `engine` (string) | no | auto (Indra if installed, the current engines as backup), indra, or current (winocr, rapidocr, light-ocr, tesseract). Empty: only report. |
| `device` ( \| cpu \| gpu) | no | Indra's device: cpu, or gpu (CUDA device 3; needs onnxruntime-gpu, otherwise it stays on the CPU and says so). Empty: unchanged. |
| `workers` (integer/null) | no | Worker processes for long PDFs (0 or 1: none). Empty: unchanged. |

## `ocr_pdf`

OCR of the pages of a PDF, without its text layer. Reconocer el texto de un PDF escaneado.

Runs as a job: wait_s up to 150 s, then the running job comes back; follow it with ocr_status. pages is e.g. '1-5,9'.
Sinónimos: pdf escaneado, ocr de las páginas, texto de un escaneo, reconocimiento de texto

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `path` (string) | yes | Absolute path of the PDF. |
| `pages` (string) | no | Pages to recognise, e.g. '1-5,9' (default: the first max_pages). |
| `dpi` (integer) | no | Resolution the pages are rendered at before OCR. |
| `lang` (string) | no | Language of the text (es, en, fr, pt, it, de, ca). |
| `max_pages` (integer) | no | Recognise at most this many pages. |
| `wait_s` (number) | no | Wait up to this many seconds (clamped to 150); past it the answer is the running job. |
| `structure` (boolean) | no | Also return each page's structure and the document's Markdown, tables (rows, CSV) and language. |
| `mode` (ocr \| auto \| text) | no | ocr: ignore the text layer (default). auto: use it where it is sound (Indra), OCR elsewhere. |
| `tables_as` (markdown \| html) | no | Tables in the structured Markdown: GitHub tables or HTML. |
| `math` (boolean) | no | Equations as LaTeX (Indra; slower). |
| `furniture` (boolean) | no | Keep page headers and footers in the Markdown. |

## `ocr_status`

The OCR engine, or a doc_extract / ocr_pdf job. Estado del OCR y de sus trabajos.

Without job_id: {available, backend, languages, reason?}. With a job_id: that job, waiting up to wait_s (max 150 s) for it to finish.
Sinónimos: motor de OCR, ¿hay OCR instalado?, seguir un trabajo, cómo va el escaneo

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `job_id` (string) | no | A doc_extract or ocr_pdf job. Empty: report the OCR engine instead. |
| `wait_s` (number) | no | With a job_id: wait up to this many seconds (clamped to 150) for it to finish. |

## `ocr_tables`

Tables of a PDF or image as rows and columns, CSV or XLSX. Extraer tablas de un PDF o imagen.

Stateless family tool. Returns tables [{index, page, rows, n_rows, n_cols, header, bbox, csv}]; format=csv writes one .csv per table in «<name>_tablas», xlsx one workbook «<name>_tablas.xlsx» (next to the source unless out_dir). Digital PDFs use their text layer (mode=auto). Simple grid tables read well; merged or wrapped cells can land in the wrong row. Runs as a job (ocr_status).
Sinónimos: extraer tabla, tabla a excel, tabla a csv, pasar tabla de un escaneo a hoja de cálculo, filas y columnas

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `path` (string) | yes | Absolute path of a PDF (scanned or digital) or an image. |
| `pages` (string) | no | PDF pages, e.g. '1-5,9' (default all). |
| `format` (json \| csv \| xlsx) | no | json: only return the rows. csv: one .csv per table in «<name>_tablas». xlsx: «<name>_tablas.xlsx», a sheet per table. |
| `out_dir` (string) | no | Absolute folder for csv/xlsx. Default: next to the source. |
| `mode` (auto \| ocr \| text) | no | PDFs: auto uses the text layer where it is sound and OCR elsewhere; ocr always recognises the image. |
| `lang` (string) | no | Language of the text. |
| `wait_s` (number) | no | Wait up to this many seconds (clamped to 150); past it the answer is the running job (follow it with ocr_status). |

## `pdf_to_markdown`

Convert a PDF or image (scan or digital) to Markdown with tables. Convertir a Markdown.

Workshop operation: headings, paragraphs, lists and tables (GitHub or HTML) in reading order, page headers and footers dropped unless furniture=true, equations as LaTeX with math=true. Writes «<name>.md» next to the source (the Taller folder for a d_… id); returns a preview, the language and which OCR engine read it.
Sinónimos: pdf a markdown, convertir a markdown, escaneo a texto con formato, md de un pdf, documento a markdown

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `file` (string) | yes | PDF or image: absolute path or document id (d_…). |
| `pages` (string) | no | PDF pages (default all), e.g. '1-3'. |
| `mode` (auto \| ocr \| text) | no | auto: the text layer where it is sound, OCR elsewhere. ocr: recognise every page. |
| `tables_as` (markdown \| html) | no | Tables as GitHub tables or HTML (keeps merged cells). |
| `math` (boolean) | no | Equations as LaTeX (slower). |
| `furniture` (boolean) | no | Keep page headers and footers. |
| `out_dir` (string) | no | Absolute folder. Default: next to the source (the Taller folder for a document id). |
| `wait_s` (number) | no | Wait up to this many seconds (clamped to 150); past it the running job comes back (ocr_status). |

## `pdf_tables`

Extract the tables of a PDF or image to XLSX or CSV files. Extraer tablas a Excel o CSV.

Workshop operation: «<name>_tablas.xlsx» with a sheet per table, or a folder «<name>_tablas» with one .csv per table, next to the source (the Taller folder for a d_… id). Returns the tables too (rows and columns).
Sinónimos: extraer tablas, tabla a excel, tablas del pdf a csv, sacar la tabla de la factura

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `file` (string) | yes | PDF or image: absolute path or document id (d_…). |
| `pages` (string) | no | PDF pages (default all). |
| `format` (xlsx \| csv) | no | xlsx: one workbook with a sheet per table. csv: a folder with one .csv per table. |
| `mode` (auto \| ocr \| text) | no | auto: the text layer where it is sound, OCR elsewhere. ocr: recognise every page. |
| `out_dir` (string) | no | Absolute folder. Default: next to the source (the Taller folder for a document id). |
| `wait_s` (number) | no | Wait up to this many seconds (clamped to 150); past it the running job comes back (ocr_status). |

## `doc_structure`

Structured version of a filed document: Markdown, blocks, tables, language. Estructura de un documento.

Scanned documents keep it from the OCR at filing time. rebuild=true reads the stored file again (digital PDFs too), keeps the new structure, refreshes the text and search index of OCR'd pages and re-reads the document.
Sinónimos: markdown del documento, tablas del documento, rehacer OCR, estructura de un escaneo, orden de lectura

Annotations: idempotentHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Document id (d_…). |
| `pages` (string) | no | Pages to return, e.g. '1-3' (default all that have a structure). |
| `rebuild` (boolean) | no | Read the stored file again with the OCR engine and keep the new structure; the text of OCR'd pages and the search index are refreshed. |
| `tables_as` (markdown \| html) | no | Tables in the returned Markdown (rebuild only). |
| `wait_s` (number) | no | With rebuild: wait up to this many seconds (clamped to 150). |
| `reveal` (boolean) | no | Show personal identifiers unmasked (only when the user asks for that exact number). |

## `printcraft_doc_open`

Kafka PDF doc_open. Operación PDF doc_open.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `password` (string) | no | User or owner password for encrypted files. |
| `path` (string) | no | Absolute path to a PDF, or use doc for a filed Kafka document. |
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `printcraft_doc_list`

Kafka PDF doc_list. Operación PDF doc_list.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `printcraft_doc_info`

Kafka PDF doc_info. Operación PDF doc_info.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `printcraft_doc_close`

Kafka PDF doc_close. Operación PDF doc_close.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `discard_changes` (boolean) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `printcraft_doc_save`

Kafka PDF doc_save. Operación PDF doc_save.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `full` (boolean) | no | Force a full rewrite (or, with false, an incremental update). |
| `path` (string) | no | Save as this file. Omit to save in place. |

## `printcraft_doc_set_info`

Kafka PDF doc_set_info. Operación PDF doc_set_info.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `key` (string) | yes |  |
| `value` (string) | yes |  |

## `printcraft_page_render`

Kafka PDF page_render. Operación PDF page_render.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `dpi` (number) | no |  |
| `page` (integer) | yes |  |

## `printcraft_text_extract`

Kafka PDF text_extract. Operación PDF text_extract.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `pages` (array) | no | 1-based page numbers to extract (default: all). |

## `printcraft_text_find`

Kafka PDF text_find. Operación PDF text_find.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `limit` (integer) | no | Maximum matches (default 500). |
| `query` (string) | yes |  |

## `printcraft_page_rotate`

Kafka PDF page_rotate. Operación PDF page_rotate.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `degrees` (integer) | yes |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `orientation` (all \| landscape \| portrait) | no |  |
| `pages` (array) | no | 1-based page numbers to rotate (default: all). |
| `subset` (all \| even \| odd) | no |  |

## `printcraft_page_delete`

Kafka PDF page_delete. Operación PDF page_delete.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `pages` (array) | yes | 1-based page numbers to delete. |

## `printcraft_page_move`

Kafka PDF page_move. Operación PDF page_move.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `pages` (array) | yes | 1-based page numbers to move. |
| `to` (integer) | yes |  |

## `printcraft_page_insert_blank`

Kafka PDF page_insert_blank. Operación PDF page_insert_blank.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `at` (integer) | yes |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `height` (number) | no | Points. |
| `width` (number) | no | Points. |

## `printcraft_page_insert_file`

Kafka PDF page_insert_file. Operación PDF page_insert_file.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `at` (integer) | yes |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `pages` (array) | no | 1-based page numbers of the source file (default: all). |
| `path` (string) | yes |  |

## `printcraft_page_extract`

Kafka PDF page_extract. Operación PDF page_extract.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `delete` (boolean) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `open` (boolean) | no | Also open the result as a new document (default: only when out is omitted). |
| `out` (string) | no | File to write. Omit to open the result as a new unsaved document instead. |
| `out_dir` (string) | no |  |
| `pages` (array) | yes | 1-based page numbers to extract. |
| `separate` (boolean) | no |  |

## `printcraft_doc_combine`

Kafka PDF doc_combine. Operación PDF doc_combine.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `open` (boolean) | no | Also open the result as a new document (default: only when out is omitted). |
| `out` (string) | no | File to write. Omit to open the result as a new unsaved document instead. |
| `pages` (array) | no |  |
| `paths` (array) | yes |  |
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `printcraft_doc_split`

Kafka PDF doc_split. Operación PDF doc_split.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `before` (array) | no | 1-based page numbers that start a new part. |
| `bookmarks` (boolean) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `every` (integer) | no |  |
| `max_mb` (number) | no |  |
| `out_dir` (string) | yes |  |

## `printcraft_bookmark_list`

Kafka PDF bookmark_list. Operación PDF bookmark_list.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `printcraft_bookmark_add`

Kafka PDF bookmark_add. Operación PDF bookmark_add.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `page` (integer) | yes |  |
| `parent` (array) | no | Parent bookmark (omit for the top level): 1-based positions from the top level, e.g. [2, 1] = the first child of the second bookmark. |
| `position` (integer) | no | 1-based position among the parent's children (default: last). |
| `title` (string) | yes |  |

## `printcraft_bookmark_rename`

Kafka PDF bookmark_rename. Operación PDF bookmark_rename.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `path` (array) | yes | The bookmark: 1-based positions from the top level, e.g. [2, 1] = the first child of the second bookmark. |
| `title` (string) | yes |  |

## `printcraft_bookmark_delete`

Kafka PDF bookmark_delete. Operación PDF bookmark_delete.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `path` (array) | yes | The bookmark: 1-based positions from the top level, e.g. [2, 1] = the first child of the second bookmark. |

## `printcraft_bookmark_move`

Kafka PDF bookmark_move. Operación PDF bookmark_move.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `parent` (array) | no | New parent (omit for the top level): 1-based positions from the top level, e.g. [2, 1] = the first child of the second bookmark. |
| `path` (array) | yes | The bookmark to move: 1-based positions from the top level, e.g. [2, 1] = the first child of the second bookmark. |
| `position` (integer) | no | 1-based position among the new parent's children, counted after the bookmark is removed (default: last). |

## `printcraft_bookmark_set_page`

Kafka PDF bookmark_set_page. Operación PDF bookmark_set_page.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `page` (integer) | yes |  |
| `path` (array) | yes | The bookmark: 1-based positions from the top level, e.g. [2, 1] = the first child of the second bookmark. |

## `printcraft_page_number`

Kafka PDF page_number. Operación PDF page_number.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `from` (integer) | yes |  |
| `prefix` (string) | no |  |
| `start` (integer) | no | Number of the first page in the range (default 1). |
| `style` (decimal \| upper-roman \| lower-roman \| upper-alpha \| lower-alpha \| none) | no | Numbering style (default decimal; none = prefix only). |
| `to` (integer) | yes |  |

## `printcraft_form_fields`

Kafka PDF form_fields. Operación PDF form_fields.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `printcraft_form_fill`

Kafka PDF form_fill. Operación PDF form_fill.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `values` (object) | yes | Field name → value. |

## `printcraft_form_reset`

Kafka PDF form_reset. Operación PDF form_reset.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `fields` (array) | no |  |

## `printcraft_form_add_field`

Kafka PDF form_add_field. Operación PDF form_add_field.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `caption` (string) | no | Button label. |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `editable` (boolean) | no | Combo box accepts typed text. |
| `export` (string) | no | Radio button export value (default Choice1). |
| `group` (string) | no | Radio group to join. |
| `multi_select` (boolean) | no |  |
| `multiline` (boolean) | no |  |
| `name` (string) | no |  |
| `options` (array) | no | Combo box / list box items. |
| `page` (integer) | yes |  |
| `rect` (array) | yes |  |
| `type` (text \| date \| checkbox \| radio \| combo \| list \| button \| image \| signature) | yes |  |

## `printcraft_stamp_custom`

Kafka PDF stamp_custom. Operación PDF stamp_custom.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `at` (array) | yes |  |
| `author` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `file_page` (integer) | no |  |
| `name` (string) | no |  |
| `page` (integer) | yes |  |
| `path` (string) | yes |  |

## `printcraft_form_set_image`

Kafka PDF form_set_image. Operación PDF form_set_image.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `field` (string) | yes |  |
| `path` (string) | yes |  |

## `printcraft_form_set_props`

Kafka PDF form_set_props. Operación PDF form_set_props.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `align` (left \| center \| right) | no |  |
| `appearance` (object) | no | Appearance tab: border, fill, text_color (#RRGGBB, a name or "none"), width (1 thin, 2 medium, 3 thick), style (solid, dashed, beveled, inset, underline), font (helvetica, times, courier). |
| `calculate` () | no | Calculate tab: {"op": "sum"\|"product"\|"average"\|"min"\|"max", "fields": ["a", "b"]}, {"notation": "Price * Qty"} (simplified field notation), or "none". |
| `default` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `field` (string) | yes | The field's current name. |
| `flags` (object) | no |  |
| `font_size` (number) | no |  |
| `format` () | no | Format tab: {"type": "number", "decimals": 2, "currency": "$", "separator": 0-4, "negative": 0-3}, {"type": "percent"}, {"type": "date"\|"time", "pattern": "mm/dd/yyyy"}, {"type": "zip"\|"zip4"\|"phone"\|"ssn"}, {"type": "mask", "mask": "AA-9999"}, or "none". |
| `locked` (boolean) | no | Lock the field's properties (only unlocking is accepted while locked). |
| `max_length` (integer) | no |  |
| `multiline` (boolean) | no |  |
| `name` (string) | no |  |
| `options` (array) | no |  |
| `read_only` (boolean) | no |  |
| `rect` (array) | no | Move/resize: points from the top-left of the displayed page. |
| `required` (boolean) | no |  |
| `tooltip` (string) | no |  |
| `validate` () | no | Validate tab: {"min": 0, "max": 100} (either may be left out) or "none". |

## `printcraft_form_tab_order`

Kafka PDF form_tab_order. Operación PDF form_tab_order.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `field` (string) | no |  |
| `move` (earlier \| later) | no |  |
| `order` (row \| column \| structure \| annotations) | no |  |
| `pages` (array) | no | 1-based page numbers to set (default: all). |

## `printcraft_doc_export_data`

Kafka PDF doc_export_data. Operación PDF doc_export_data.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `path` (string) | yes |  |
| `what` (all \| comments \| fields) | no |  |

## `printcraft_doc_import_data`

Kafka PDF doc_import_data. Operación PDF doc_import_data.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `path` (string) | yes |  |

## `printcraft_form_delete_field`

Kafka PDF form_delete_field. Operación PDF form_delete_field.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `field` (string) | yes |  |

## `printcraft_redact_mark`

Kafka PDF redact_mark. Operación PDF redact_mark.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `author` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `fill` (string) | no | #RRGGBB or a colour name. |
| `find` (string) | no |  |
| `overlay` (string) | no |  |
| `page` (integer) | no |  |
| `pages` (array) | no | 1-based page numbers to search or mark (default: all). |
| `pattern` (phone \| email \| credit-card \| ssn \| date) | no |  |
| `rect` (array) | no |  |
| `whole_pages` (boolean) | no |  |

## `printcraft_redact_apply`

Kafka PDF redact_apply. Operación PDF redact_apply.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: destructiveHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `pages` (array) | no | 1-based page numbers whose marks to apply (default: all). |

## `printcraft_redact_clear`

Kafka PDF redact_clear. Operación PDF redact_clear.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `printcraft_doc_hidden_info`

Kafka PDF doc_hidden_info. Operación PDF doc_hidden_info.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `printcraft_doc_remove_hidden`

Kafka PDF doc_remove_hidden. Operación PDF doc_remove_hidden.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `categories` (array) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `printcraft_printers`

Kafka PDF printers. Operación PDF printers.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `printcraft_doc_print`

Kafka PDF doc_print. Operación PDF doc_print.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `auto_rotate` (boolean) | no |  |
| `binding` (left \| right) | no |  |
| `booklet_subset` (both \| front \| back) | no |  |
| `border` (boolean) | no |  |
| `collate` (boolean) | no |  |
| `comments_forms` (document \| document-and-markups \| document-and-stamps \| form-fields-only) | no |  |
| `copies` (integer) | no |  |
| `cut_marks` (boolean) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `duplex` (off \| long-edge \| short-edge) | no |  |
| `grayscale` (boolean) | no |  |
| `layout` (fit \| actual \| shrink \| custom \| multiple \| booklet \| poster) | no |  |
| `order` (horizontal \| horizontal-reversed \| vertical \| vertical-reversed) | no |  |
| `orientation` (auto \| portrait \| landscape) | no |  |
| `overlap` (number) | no |  |
| `pages` (string) | no |  |
| `paper` (string) | no |  |
| `path` (string) | no |  |
| `per_sheet` (integer) | no |  |
| `printer` (string) | no |  |
| `reverse` (boolean) | no |  |
| `scale` (number) | no |  |
| `subset` (all \| odd \| even) | no |  |

## `printcraft_content_list`

Kafka PDF content_list. Operación PDF content_list.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `printcraft_page_add_text`

Kafka PDF page_add_text. Operación PDF page_add_text.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `align` (left \| center \| right \| justify) | no |  |
| `at` (array) | no |  |
| `bold` (boolean) | no |  |
| `color` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `font` (helvetica \| times \| courier) | no |  |
| `italic` (boolean) | no |  |
| `page` (integer) | yes |  |
| `rect` (array) | no |  |
| `size` (number) | no |  |
| `text` (string) | yes |  |
| `width` (number) | no |  |

## `printcraft_page_add_image`

Kafka PDF page_add_image. Operación PDF page_add_image.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `page` (integer) | yes |  |
| `path` (string) | yes |  |
| `rect` (array) | no |  |

## `printcraft_content_update`

Kafka PDF content_update. Operación PDF content_update.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `align` (left \| center \| right \| justify) | no |  |
| `bold` (boolean) | no |  |
| `color` (string) | no |  |
| `crop` (array) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `flip_h` (boolean) | no |  |
| `flip_v` (boolean) | no |  |
| `font` (helvetica \| times \| courier) | no |  |
| `image` (string) | no | Replace the picture with this file. |
| `index` (integer) | yes |  |
| `italic` (boolean) | no |  |
| `page` (integer) | yes |  |
| `rect` (array) | no |  |
| `rotate` (integer) | no |  |
| `size` (number) | no |  |
| `text` (string) | no |  |

## `printcraft_content_delete`

Kafka PDF content_delete. Operación PDF content_delete.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `index` (integer) | yes |  |
| `page` (integer) | yes |  |

## `printcraft_link_list`

Kafka PDF link_list. Operación PDF link_list.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `printcraft_link_add`

Kafka PDF link_add. Operación PDF link_add.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `color` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `highlight` (none \| invert \| outline \| inset) | no |  |
| `page` (integer) | yes |  |
| `rect` (array) | yes |  |
| `to_page` (integer) | no |  |
| `url` (string) | no |  |
| `visible` (boolean) | no |  |
| `width` (number) | no |  |

## `printcraft_link_edit`

Kafka PDF link_edit. Operación PDF link_edit.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `color` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `highlight` (none \| invert \| outline \| inset) | no |  |
| `index` (integer) | yes |  |
| `page` (integer) | yes |  |
| `rect` (array) | no |  |
| `to_page` (integer) | no |  |
| `url` (string) | no |  |
| `visible` (boolean) | no |  |
| `width` (number) | no |  |

## `printcraft_link_delete`

Kafka PDF link_delete. Operación PDF link_delete.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `index` (integer) | yes |  |
| `page` (integer) | yes |  |

## `printcraft_links_from_urls`

Kafka PDF links_from_urls. Operación PDF links_from_urls.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `printcraft_links_remove`

Kafka PDF links_remove. Operación PDF links_remove.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `printcraft_comment_list`

Kafka PDF comment_list. Operación PDF comment_list.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `page` (integer) | no | Only this page. |

## `printcraft_comment_add`

Kafka PDF comment_add. Operación PDF comment_add.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `all` (boolean) | no | Mark every match of `find` on the page, not just the first. |
| `at` (array) | no | [x, y] in points from the top-left of the displayed page. |
| `author` (string) | no |  |
| `color` (string) | no | #RRGGBB or a name: yellow, red, orange, green, blue, purple, pink, black, gray, white. |
| `contents` (string) | no | The comment text (what a text box shows). |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `dynamic` (boolean) | no |  |
| `fill` (string) | no | #RRGGBB or a name: yellow, red, orange, green, blue, purple, pink, black, gray, white. |
| `find` (string) | no | Text on the page to mark up (case-insensitive). |
| `font_size` (number) | no |  |
| `from` (array) | no | [x, y] in points from the top-left of the displayed page. |
| `icon` (string) | no | note: Comment, Note, Help, Insert, Key, NewParagraph, Paragraph; attachment: PushPin, Paperclip, Graph, Tag. |
| `knee` (array) | no | [x, y] in points from the top-left of the displayed page. |
| `opacity` (number) | no |  |
| `page` (integer) | yes |  |
| `path` (string) | no | attachment: the file to attach. |
| `points` (array) | no |  |
| `quads` (array) | no |  |
| `rect` (array) | no |  |
| `stamp` (string) | no |  |
| `strokes` (array) | no |  |
| `to` (array) | no | [x, y] in points from the top-left of the displayed page. |
| `type` (note \| highlight \| underline \| strikeout \| squiggly \| replace \| rectangle \| oval \| line \| arrow \| ink \| textbox \| stamp \| polygon \| cloud \| polyline \| callout \| caret \| attachment) | yes |  |
| `width` (number) | no | Line width in points. |

## `printcraft_comment_reply`

Kafka PDF comment_reply. Operación PDF comment_reply.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `author` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `id` (string) | no | The comment's id (from comment_list). |
| `index` (integer) | no | 1-based position on the page, as comment_list reports. |
| `page` (integer) | no | With `index`, instead of `id`. |
| `text` (string) | yes |  |

## `printcraft_comment_set_status`

Kafka PDF comment_set_status. Operación PDF comment_set_status.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `author` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `id` (string) | no | The comment's id (from comment_list). |
| `index` (integer) | no | 1-based position on the page, as comment_list reports. |
| `page` (integer) | no | With `index`, instead of `id`. |
| `status` (none \| accepted \| rejected \| cancelled \| completed) | yes |  |

## `printcraft_sign_list`

Kafka PDF sign_list. Operación PDF sign_list.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `printcraft_sign_id_create`

Kafka PDF sign_id_create. Operación PDF sign_id_create.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `country` (string) | no | Two-letter country code. |
| `email` (string) | no |  |
| `key` (rsa2048 \| rsa3072 \| rsa4096 \| p256) | no |  |
| `name` (string) | yes |  |
| `organization` (string) | no |  |
| `password` (string) | yes |  |
| `path` (string) | yes | The .p12 file to write. |
| `unit` (string) | no |  |
| `years` (integer) | no |  |
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `printcraft_sign_keychain_ids`

Kafka PDF sign_keychain_ids. Operación PDF sign_keychain_ids.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `printcraft_sign_document`

Kafka PDF sign_document. Operación PDF sign_document.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `certify` (no_changes \| form_fill \| comments) | no |  |
| `contact` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `field` (string) | no |  |
| `id` (string) | yes | Path of the digital ID (.p12 / .pfx). |
| `location` (string) | no |  |
| `out` (string) | yes | Where to save the signed document. |
| `page` (integer) | no |  |
| `password` (string) | no |  |
| `reason` (string) | no |  |
| `rect` (array) | no |  |

## `printcraft_sign_trust`

Kafka PDF sign_trust. Operación PDF sign_trust.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `clear` (boolean) | no |  |
| `password` (string) | no |  |
| `paths` (array) | no |  |
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `printcraft_comment_mark`

Kafka PDF comment_mark. Operación PDF comment_mark.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `author` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `id` (string) | no | The comment's id (from comment_list). |
| `index` (integer) | no | 1-based position on the page, as comment_list reports. |
| `marked` (boolean) | no | Default true. |
| `page` (integer) | no | With `index`, instead of `id`. |

## `printcraft_comment_lock`

Kafka PDF comment_lock. Operación PDF comment_lock.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `id` (string) | no | The comment's id (from comment_list). |
| `index` (integer) | no | 1-based position on the page, as comment_list reports. |
| `locked` (boolean) | no | Default true. |
| `page` (integer) | no | With `index`, instead of `id`. |

## `printcraft_comments_hide`

Kafka PDF comments_hide. Operación PDF comments_hide.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `hidden` (boolean) | no | Default true. |

## `printcraft_comments_summarize`

Kafka PDF comments_summarize. Operación PDF comments_summarize.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `open` (boolean) | no | Also open the result as a new document (default: only when out is omitted). |
| `out` (string) | no | File to write. Omit to open the result as a new unsaved document instead. |
| `sort` (page \| author \| date \| type) | no |  |

## `printcraft_comment_edit`

Kafka PDF comment_edit. Operación PDF comment_edit.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `color` (string) | no | #RRGGBB or a name: yellow, red, orange, green, blue, purple, pink, black, gray, white. |
| `contents` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `id` (string) | no | The comment's id (from comment_list). |
| `index` (integer) | no | 1-based position on the page, as comment_list reports. |
| `move` (array) | no | [x, y] in points from the top-left of the displayed page. |
| `opacity` (number) | no |  |
| `page` (integer) | no | With `index`, instead of `id`. |
| `rect` (array) | no |  |
| `width` (number) | no |  |

## `printcraft_comment_delete`

Kafka PDF comment_delete. Operación PDF comment_delete.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `id` (string) | no | The comment's id (from comment_list). |
| `index` (integer) | no | 1-based position on the page, as comment_list reports. |
| `page` (integer) | no | With `index`, instead of `id`. |

## `printcraft_doc_protect`

Kafka PDF doc_protect. Operación PDF doc_protect.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `accessibility` (boolean) | no | Allow screen readers to read the text (default true). |
| `changes` (none \| pages \| fill-sign \| comment-fill-sign \| any-except-extract) | no | Default none. |
| `compatibility` (aes-256 \| aes-128 \| rc4-128 \| rc4-40) | no | Default aes-256 (Acrobat X and later). |
| `copy` (boolean) | no | Allow copying text and images (default false). |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `encrypt_metadata` (boolean) | no | Default true. |
| `open_password` (string) | no |  |
| `permissions_password` (string) | no |  |
| `printing` (none \| low \| high) | no | Default high. |

## `printcraft_doc_unprotect`

Kafka PDF doc_unprotect. Operación PDF doc_unprotect.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `printcraft_page_replace`

Kafka PDF page_replace. Operación PDF page_replace.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `from_pages` (array) | no | 1-based page numbers of the other file, in order (default: its first pages). |
| `pages` (array) | yes | 1-based page numbers to replace. |
| `path` (string) | yes | A file path (relative to --root when set). |

## `printcraft_page_duplicate`

Kafka PDF page_duplicate. Operación PDF page_duplicate.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `pages` (array) | yes | 1-based page numbers to duplicate. |

## `printcraft_page_set_box`

Kafka PDF page_set_box. Operación PDF page_set_box.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `box` (crop \| trim \| bleed \| art \| media) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `margins` (array) | no |  |
| `pages` (array) | no | 1-based page numbers to change (default: all). |
| `rect` (array) | no |  |

## `printcraft_doc_header_footer`

Kafka PDF doc_header_footer. Operación PDF doc_header_footer.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `color` (string) | no | #RRGGBB or a colour name. |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `font_size` (number) | no |  |
| `footer_center` (string) | no |  |
| `footer_left` (string) | no |  |
| `footer_right` (string) | no |  |
| `header_center` (string) | no |  |
| `header_left` (string) | no |  |
| `header_right` (string) | no |  |
| `margins` (array) | no | Top, bottom, left, right in points (default 36, 36, 72, 72). |
| `pages` (array) | no | 1-based page numbers to mark (default: all). |
| `replace` (boolean) | no |  |
| `start_number` (integer) | no |  |

## `printcraft_doc_watermark`

Kafka PDF doc_watermark. Operación PDF doc_watermark.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `behind` (boolean) | no |  |
| `color` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `file` (string) | no |  |
| `file_page` (integer) | no |  |
| `font_size` (number) | no |  |
| `opacity` (number) | no |  |
| `pages` (array) | no | 1-based page numbers to mark (default: all). |
| `replace` (boolean) | no |  |
| `rotation` (number) | no |  |
| `scale` (number) | no |  |
| `text` (string) | no |  |

## `printcraft_doc_background`

Kafka PDF doc_background. Operación PDF doc_background.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `color` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `file` (string) | no |  |
| `file_page` (integer) | no |  |
| `opacity` (number) | no |  |
| `pages` (array) | no | 1-based page numbers to fill (default: all). |
| `replace` (boolean) | no |  |
| `scale` (number) | no |  |

## `printcraft_doc_remove_marks`

Kafka PDF doc_remove_marks. Operación PDF doc_remove_marks.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `kind` (header_footer \| watermark \| background) | yes |  |

## `printcraft_doc_export_images`

Kafka PDF doc_export_images. Operación PDF doc_export_images.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `dpi` (number) | no |  |
| `folder` (string) | yes |  |
| `format` (png \| jpeg \| tiff) | no |  |
| `pages` (array) | no | 1-based page numbers to export (default: all). |
| `quality` (integer) | no | JPEG quality (default 85). |

## `printcraft_accessibility_check`

Kafka PDF accessibility_check. Operación PDF accessibility_check.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `all` (boolean) | no | Include rules that are off by default (colour contrast). |
| `categories` (array) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `pages` (array) | no | 1-based page numbers for the page rules (default: all). |
| `rules` (array) | no |  |

## `printcraft_accessibility_report`

Kafka PDF accessibility_report. Operación PDF accessibility_report.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `all` (boolean) | no |  |
| `categories` (array) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `pages` (array) | no | 1-based page numbers for the page rules (default: all). |
| `path` (string) | yes |  |
| `rules` (array) | no |  |

## `printcraft_accessibility_fix`

Kafka PDF accessibility_fix. Operación PDF accessibility_fix.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `rule` (primary-language \| title \| tab-order) | yes |  |
| `value` (string) | no |  |

## `printcraft_accessibility_figures`

Kafka PDF accessibility_figures. Operación PDF accessibility_figures.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `printcraft_accessibility_set_alt`

Kafka PDF accessibility_set_alt. Operación PDF accessibility_set_alt.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `alt` (string) | no |  |
| `decorative` (boolean) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `figure` (integer) | yes |  |

## `printcraft_form_merge_data`

Kafka PDF form_merge_data. Operación PDF form_merge_data.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `path` (string) | yes |  |
| `paths` (array) | yes |  |
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `printcraft_js_run`

Kafka PDF js_run. Operación PDF js_run.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `field` (string) | no | Run as this button's Mouse Up event. |
| `script` (string) | yes |  |

## `printcraft_js_document_scripts`

Kafka PDF js_document_scripts. Operación PDF js_document_scripts.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `printcraft_js_set_document_script`

Kafka PDF js_set_document_script. Operación PDF js_set_document_script.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `name` (string) | yes |  |
| `script` (string) | no |  |

## `printcraft_form_set_script`

Kafka PDF form_set_script. Operación PDF form_set_script.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `event` (keystroke \| format \| validate \| calculate \| mouse_up) | yes |  |
| `field` (string) | yes |  |
| `script` (string) | no |  |

## `printcraft_doc_export_office`

Kafka PDF doc_export_office. Operación PDF doc_export_office.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `path` (string) | yes |  |

## `printcraft_pdfa_verify`

Kafka PDF pdfa_verify. Operación PDF pdfa_verify.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `level` (2b \| 3b) | no | Default 2b. |

## `printcraft_pdfa_convert`

Kafka PDF pdfa_convert. Operación PDF pdfa_convert.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `level` (2b \| 3b) | no |  |

## `printcraft_action_list`

Kafka PDF action_list. Operación PDF action_list.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `printcraft_action_run`

Kafka PDF action_run. Operación PDF action_run.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `action` (string) | no |  |
| `folder` (string) | yes |  |
| `paths` (array) | yes |  |
| `steps` (array) | no |  |
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `printcraft_doc_compare`

Kafka PDF doc_compare. Operación PDF doc_compare.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `limit` (integer) | no | List at most this many changes (default 500). |
| `other` (integer) | yes | The older document (from doc_open). |
| `visual` (boolean) | no | Also compare how pages look (page n with page n): regions that differ visually. |

## `printcraft_doc_compare_report`

Kafka PDF doc_compare_report. Operación PDF doc_compare_report.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `other` (integer) | yes |  |
| `path` (string) | yes |  |

## `printcraft_doc_compare_mark`

Kafka PDF doc_compare_mark. Operación PDF doc_compare_mark.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `other` (integer) | yes |  |

## `printcraft_form_detect_fields`

Kafka PDF form_detect_fields. Operación PDF form_detect_fields.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `add` (boolean) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `pages` (array) | no | 1-based page numbers to look at (default: all). |

## `printcraft_form_actions`

Kafka PDF form_actions. Operación PDF form_actions.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `field` (string) | yes |  |

## `printcraft_form_set_actions`

Kafka PDF form_set_actions. Operación PDF form_set_actions.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `actions` (array) | yes |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `field` (string) | yes |  |

## `printcraft_js_enabled`

Kafka PDF js_enabled. Operación PDF js_enabled.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `enabled` (boolean) | no |  |
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `printcraft_ocr_recognize`

Kafka PDF ocr_recognize. Operación PDF ocr_recognize.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `dpi` (number) | no | Resolution pages are read at (default 300; a scanned page is read at most at its own resolution). |
| `language` (en) | no | Document language (default en). |
| `pages` (array) | no | 1-based page numbers to recognise (default: all). |
| `skip_text_pages` (boolean) | no | Leave pages that already contain text alone (default true). |

## `printcraft_ocr_recognize_files`

Kafka PDF ocr_recognize_files. Operación PDF ocr_recognize_files.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `dpi` (number) | no |  |
| `folder` (string) | yes |  |
| `language` (en) | no |  |
| `paths` (array) | yes |  |
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `printcraft_ocr_status`

Kafka PDF ocr_status. Operación PDF ocr_status.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `printcraft_doc_export_all_images`

Kafka PDF doc_export_all_images. Operación PDF doc_export_all_images.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `folder` (string) | yes |  |
| `min_size` (integer) | no | Skip images smaller than this many pixels on their shorter side (default 0). |
| `pages` (array) | no | 1-based page numbers whose images to export (default: all). |

## `printcraft_doc_export_text`

Kafka PDF doc_export_text. Operación PDF doc_export_text.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `pages` (array) | no | 1-based page numbers to export (default: all). |
| `path` (string) | yes |  |

## `printcraft_fill_sign_add`

Kafka PDF fill_sign_add. Operación PDF fill_sign_add.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `at` (array) | yes | [x, y] in points from the top-left of the displayed page. |
| `author` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `page` (integer) | yes |  |
| `text` (string) | no |  |
| `type` (text \| check \| cross \| dot \| line \| date \| signature \| initials) | yes |  |

## `printcraft_doc_create`

Kafka PDF doc_create. Operación PDF doc_create.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `from` (blank \| images \| text) | yes |  |
| `height` (number) | no |  |
| `name` (string) | no | Name for the new document (default derived from the source). |
| `pages` (integer) | no |  |
| `path` (string) | no |  |
| `paths` (array) | no |  |
| `text` (string) | no |  |
| `width` (number) | no |  |
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `printcraft_doc_reduce`

Kafka PDF doc_reduce. Operación PDF doc_reduce.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `path` (string) | yes |  |

## `printcraft_doc_initial_view`

Kafka PDF doc_initial_view. Operación PDF doc_initial_view.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `binding` (left \| right) | no |  |
| `center_window` (boolean) | no |  |
| `display_title` (boolean) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `fit_window` (boolean) | no |  |
| `full_screen` (boolean) | no |  |
| `hide_menubar` (boolean) | no |  |
| `hide_toolbar` (boolean) | no |  |
| `hide_window_ui` (boolean) | no |  |
| `language` (string) | no |  |
| `layout` (default \| single \| continuous \| two_up \| two_up_continuous \| two_up_cover \| two_up_continuous_cover) | no |  |
| `magnification` () | no |  |
| `navigation` (page \| bookmarks \| pages \| attachments \| layers) | no |  |
| `page` (integer) | no |  |

## `printcraft_doc_audit_space`

Kafka PDF doc_audit_space. Operación PDF doc_audit_space.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `printcraft_text_lines`

Kafka PDF text_lines. Operación PDF text_lines.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `page` (integer) | yes |  |

## `printcraft_page_images`

Kafka PDF page_images. Operación PDF page_images.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `page` (integer) | yes |  |

## `printcraft_image_edit`

Kafka PDF image_edit. Operación PDF image_edit.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `action` (move \| rotate \| flip_horizontal \| flip_vertical \| replace \| delete) | yes |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `image` (integer) | yes |  |
| `page` (integer) | yes |  |
| `path` (string) | no |  |
| `quarters` (integer) | no |  |
| `rect` (array) | no |  |

## `printcraft_image_save`

Kafka PDF image_save. Operación PDF image_save.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `image` (integer) | yes |  |
| `page` (integer) | yes |  |
| `path` (string) | yes |  |

## `printcraft_text_paragraphs`

Kafka PDF text_paragraphs. Operación PDF text_paragraphs.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `page` (integer) | yes |  |

## `printcraft_text_edit`

Kafka PDF text_edit. Operación PDF text_edit.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `align` (left \| center \| right \| justify) | no |  |
| `bold` (boolean) | no |  |
| `char_spacing` (number) | no | Points. |
| `color` (string) | no | #rrggbb |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `dx` (number) | no | Paragraph only: move right by this many points (negative: left). |
| `dy` (number) | no | Paragraph only: move up by this many points (negative: down). |
| `font` (helvetica \| times \| courier) | no |  |
| `italic` (boolean) | no |  |
| `line` (integer) | no |  |
| `line_spacing` (number) | no | Multiple of the font size (1.2 is ordinary). |
| `page` (integer) | yes |  |
| `paragraph` (integer) | no |  |
| `scale` (number) | no | Horizontal scale in percent. |
| `size` (number) | no |  |
| `text` (string) | no |  |
| `underline` (boolean) | no |  |
| `width` (number) | no | Paragraph only: rewrap to this width in points (dragging the box's edge). |

## `printcraft_doc_revisions`

Kafka PDF doc_revisions. Operación PDF doc_revisions.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `printcraft_doc_open_revision`

Kafka PDF doc_open_revision. Operación PDF doc_open_revision.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `revision` (integer) | yes |  |

## `printcraft_doc_optimize`

Kafka PDF doc_optimize. Operación PDF doc_optimize.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `color` (object) | no |  |
| `discard` (array) | no |  |
| `discard_alternate_images` (boolean) | no |  |
| `discard_print_settings` (boolean) | no |  |
| `discard_tags` (boolean) | no |  |
| `discard_thumbnails` (boolean) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `flate_unencoded` (boolean) | no |  |
| `gray` (object) | no |  |
| `path` (string) | yes |  |
| `remove_invalid_links` (boolean) | no |  |
| `remove_unreferenced_dests` (boolean) | no |  |

## `printcraft_doc_flatten`

Kafka PDF doc_flatten. Operación PDF doc_flatten.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: destructiveHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `comments` (boolean) | no | Default true. |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `fields` (boolean) | no | Default true. |

## `printcraft_edit_undo`

Kafka PDF edit_undo. Operación PDF edit_undo.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `printcraft_edit_redo`

Kafka PDF edit_redo. Operación PDF edit_redo.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `printcraft_command_list`

Kafka PDF command_list. Operación PDF command_list.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | no | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `printcraft_workflow`

Edit a filed PDF in one saved workflow. Editar párrafos y páginas de un PDF.

Use an existing Kafka PDF id (d_…) or revision (pc_…). actions is an ordered list of {tool, arguments}. The source is copied, edits are saved as a new PDF, and an artifact receipt links it to the document. Original files are preserved.
Sinónimos: editar texto de un PDF, cambiar párrafo, insertar páginas, girar páginas, componer documento

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes |  |
| `actions` (array) | yes |  |
| `confirm` (boolean) | no | Required for destructive actions. |

## `printcraft_status`

Owned PDF engine and live operation discovery. Motor PDF incorporado y operaciones.

Kafka builds and runs its own PDF worker from incorporated source. Historical CLI paths are preserved as data and ignored for execution.
Sinónimos: motor PDF editable local

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `discover` (boolean) | no |  |

## `printcraft_artifacts`

List PDF revisions and receipt hashes linked to a Kafka document. Ver revisiones PDF.

Pass doc=d_… or pc_…; omit doc to list the 100 newest receipts.
Sinónimos: revisiones de PDF, recibos de edición

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | no |  |

## `printcraft_catalog`

Inspect all 123 owned PDF operation schemas. Consultar catálogo del motor PDF.

Returns the JSON schemas used by API, UI and MCP dispatch. The historical printcraft_* names remain aliases.
Sinónimos: descubrir herramientas PDF, schemas PDF

Annotations: readOnlyHint, idempotentHint.

## `kafka_law_status`

Local Spanish legislation corpus: present, norms, newest reform, last sync. Estado de las leyes.

The corpus is the consolidated BOE in Markdown with its history, kept on this computer.
Sinónimos: leyes descargadas, BOE local, corpus legal

Annotations: readOnlyHint, idempotentHint.

## `kafka_law_sync`

Download new reforms of Spanish law, index them and flag cited articles that changed. Actualizar leyes.

The first run clones the corpus (commits only, about 170 MB); later runs fetch only what is new. Daily on its own while law.auto_sync is on.
Sinónimos: actualizar BOE, descargar legislación, sincronizar leyes

Annotations: idempotentHint, openWorldHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `full` (boolean) | no | Rebuild the whole index instead of adding the new reforms only. |

## `kafka_law_find`

Find a Spanish norm by number, alias or title words. Buscar una ley.

«Ley 39/2015», «RDL 6/2015», «Orden HFP/417/2017», lpac, lau, lcs, código civil, ley de tráfico, or words of the title.
Sinónimos: qué ley es, buscar ley, buscar real decreto, BOE

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `query` (string) | yes | «Ley 39/2015», «RDL 6/2015», «Orden HFP/417/2017», an alias (lpac, lau, lcs, código civil, ley de tráfico) or words of the title; a BOE id (BOE-A-2015-10565) goes straight to it. |
| `limit` (integer) | no |  |

## `kafka_law_article`

A law's article as in force on a date, with the reform that set it. Artículo vigente en una fecha.

Without article it lists the articles (or, with words, those that contain them). changed_since says if it reads differently today.
Sinónimos: qué dice el artículo, artículo vigente, texto de la ley, cita legal

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `norm` (string) | yes | BOE id, number («Ley 50/1980») or alias of the norm. |
| `article` (string) | no | «30», «22», «veintidós», «9 bis», «disposición adicional tercera». Empty: list the articles. |
| `date` (string) | no | YYYY-MM-DD: the text in force on that day (a paper's date). Empty: today. |
| `words` (string) | no | Without article: only the articles whose text has all these words. |

## `kafka_law_history`

Every version of one article of a Spanish law, oldest first. Historial de un artículo.

Each version with its entry into force, the reform (BOE id and link) and its text.
Sinónimos: cómo ha cambiado el artículo, reformas, versiones

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `norm` (string) | yes | BOE id, number or alias of the norm. |
| `article` (string) | yes | The article whose versions you want. |
| `limit` (integer) | no |  |

## `kafka_law_cite`

The norms a filed paper rests on, frozen at its date (or add one). Base legal de un papel.

Rules behind its deadlines (fines, appeals, insurance, warranty, tax, rent) plus the norms its text names, each as it read on the paper's date.
Sinónimos: base legal, qué ley aplica, citar artículo, normativa de la multa

Annotations: idempotentHint, draftSafeHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Document id (d_…). |
| `refresh` (boolean) | no | Read the paper again and replace the citations found automatically (manual ones stay). |
| `norm` (string) | no | Add this norm by hand (BOE id, number or alias) instead of searching. |
| `article` (string) | no | With norm: the article to add. |
| `text` (boolean) | no | Include each cited article's text as it read on the paper's date (capped). |

## `kafka_law_uncite`

Remove one law citation from a paper. Quitar una cita legal.

Sinónimos: borrar cita, quitar norma

Annotations: destructiveHint, idempotentHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `citation` (integer) | yes | Citation id from kafka_law_cite. |

## `kafka_law_changes`

Cited articles of open papers that read differently in force today. Normas citadas que cambiaron.

notify=true also sends one notice per new change, like the daily check.
Sinónimos: ha cambiado la ley, reforma que afecta, aviso de cambio legal

Annotations: idempotentHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `notify` (boolean) | no | Also send one notice per newly changed article (what the daily check does). |
| `all_papers` (boolean) | no | Include archived papers too. |

## `letter_options`

Which letters a paper or deadline asks for, and those already begun. Qué escrito pide un papel.

Not renewing a policy, cancelling a contract, ending a rent, allegations, appeal, warranty claim, withdrawal, complaint.
Sinónimos: qué puedo contestar, cómo respondo a esto

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | no | Id of the paper the letter answers. |
| `deadline` (string) | no | Id of the deadline it is written for. |

## `letter_prepare`

Compose the letter a paper asks for, with its data and its article of law. Preparar un escrito.

Fixed Spanish texts, no model. What Kafka cannot know stays in [brackets] and is listed in missing: ask the person, never invent it.
Sinónimos: carta de baja, no renovar el seguro, alegaciones a la multa, recurso de reposición, reclamar garantía, desistimiento, reclamación

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | no | Id of the paper the letter answers. |
| `deadline` (string) | no | Id of the deadline it is written for. |
| `kind` (string) | no | One of no_renewal, cancel, rent_end, allegations, appeal, warranty, withdraw, complaint. Empty: the likeliest for that paper. |
| `reasons` (array/null) | no | Paragraphs to add, of those its kind offers: no_penalty, equipment, deposit, facts, evidence, not_driver, signal, late, amount, paid, replace, refund. |

## `letters_list`

Letters being written and sent, with the date they are due. Escritos a medias y enviados.

Sinónimos: mis escritos, cartas pendientes, qué he enviado

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `state` ( \| draft \| sent) | no |  |
| `doc` (string) | no |  |
| `limit` (integer) | no |  |

## `letter_get`

One letter whole: addressee, subject, text, what is missing and what goes with it. Leer un escrito.

Sinónimos: ver la carta, texto del escrito

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `letter` (string) | yes | Id of the letter. |

## `letter_update`

Change a letter: text, addressee, reasons, attached papers. Corregir un escrito.

Sinónimos: cambiar la carta, añadir un motivo, adjuntar un papel

Annotations: idempotentHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `letter` (string) | yes | Id of the letter. |
| `subject` (string/null) | no |  |
| `to_name` (string/null) | no |  |
| `to_address` (string/null) | no | One line per address line. |
| `place` (string/null) | no |  |
| `date` (string/null) | no | YYYY-MM-DD |
| `body` (string/null) | no | The whole text; a blank line separates paragraphs. |
| `reasons` (array/null) | no | The paragraphs that stay: adds the new ones and removes the untouched ones left out. |
| `attachments` (array/null) | no | Ids of the papers that go with it, in order. |

## `letter_export`

Save a letter as PDF or Word; the PDF can carry its papers behind. Guardar un escrito como PDF o Word.

Sinónimos: imprimir la carta, descargar el escrito

Annotations: idempotentHint, draftSafeHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `letter` (string) | yes | Id of the letter. |
| `format` (pdf \| docx) | no |  |
| `attachments` (boolean) | no | PDF only: the papers that go with it behind the letter, in one file. |

## `letter_sent`

Mark a letter as sent: files it, closes its deadline with proof, opens one for the answer. Escrito enviado.

Kafka sends nothing itself. Refused while the letter has gaps. letter_reopen takes it all back.
Sinónimos: ya he enviado la carta, presentado en el registro, burofax enviado

Annotations: idempotentHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `letter` (string) | yes | Id of the letter. |
| `on` (string) | no | YYYY-MM-DD. Empty: today. |
| `channel` (string) | no | How it went: registry, burofax, mail, post, hand, web. |
| `proof` (string) | no | Id of the filed receipt, when there is one. |

## `letter_reopen`

Take back «sent»: the letter is a draft again and its deadlines return. Deshacer el envío.

Sinónimos: no se envió, volver a borrador

Annotations: idempotentHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `letter` (string) | yes | Id of the letter. |

## `letter_delete`

Delete a letter (confirm=true). Eliminar un escrito.

Sinónimos: borrar la carta

Annotations: destructiveHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `letter` (string) | yes | Id of the letter. |
| `confirm` (boolean) | no | Must be true. |

## `pdf_doc_open`

Kafka PDF doc_open. Operación PDF doc_open.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `password` (string) | no | User or owner password for encrypted files. |
| `path` (string) | no | Absolute path to a PDF, or use doc for a filed Kafka document. |
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `pdf_doc_list`

Kafka PDF doc_list. Operación PDF doc_list.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `pdf_doc_info`

Kafka PDF doc_info. Operación PDF doc_info.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `pdf_doc_close`

Kafka PDF doc_close. Operación PDF doc_close.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `discard_changes` (boolean) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `pdf_doc_save`

Kafka PDF doc_save. Operación PDF doc_save.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `full` (boolean) | no | Force a full rewrite (or, with false, an incremental update). |
| `path` (string) | no | Save as this file. Omit to save in place. |

## `pdf_doc_set_info`

Kafka PDF doc_set_info. Operación PDF doc_set_info.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `key` (string) | yes |  |
| `value` (string) | yes |  |

## `pdf_page_render`

Kafka PDF page_render. Operación PDF page_render.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `dpi` (number) | no |  |
| `page` (integer) | yes |  |

## `pdf_text_extract`

Kafka PDF text_extract. Operación PDF text_extract.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `pages` (array) | no | 1-based page numbers to extract (default: all). |

## `pdf_text_find`

Kafka PDF text_find. Operación PDF text_find.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `limit` (integer) | no | Maximum matches (default 500). |
| `query` (string) | yes |  |

## `pdf_page_rotate`

Kafka PDF page_rotate. Operación PDF page_rotate.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `degrees` (integer) | yes |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `orientation` (all \| landscape \| portrait) | no |  |
| `pages` (array) | no | 1-based page numbers to rotate (default: all). |
| `subset` (all \| even \| odd) | no |  |

## `pdf_page_delete`

Kafka PDF page_delete. Operación PDF page_delete.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `pages` (array) | yes | 1-based page numbers to delete. |

## `pdf_page_move`

Kafka PDF page_move. Operación PDF page_move.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `pages` (array) | yes | 1-based page numbers to move. |
| `to` (integer) | yes |  |

## `pdf_page_insert_blank`

Kafka PDF page_insert_blank. Operación PDF page_insert_blank.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `at` (integer) | yes |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `height` (number) | no | Points. |
| `width` (number) | no | Points. |

## `pdf_page_insert_file`

Kafka PDF page_insert_file. Operación PDF page_insert_file.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `at` (integer) | yes |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `pages` (array) | no | 1-based page numbers of the source file (default: all). |
| `path` (string) | yes |  |

## `pdf_page_extract`

Kafka PDF page_extract. Operación PDF page_extract.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `delete` (boolean) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `open` (boolean) | no | Also open the result as a new document (default: only when out is omitted). |
| `out` (string) | no | File to write. Omit to open the result as a new unsaved document instead. |
| `out_dir` (string) | no |  |
| `pages` (array) | yes | 1-based page numbers to extract. |
| `separate` (boolean) | no |  |

## `pdf_doc_combine`

Kafka PDF doc_combine. Operación PDF doc_combine.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `open` (boolean) | no | Also open the result as a new document (default: only when out is omitted). |
| `out` (string) | no | File to write. Omit to open the result as a new unsaved document instead. |
| `pages` (array) | no |  |
| `paths` (array) | yes |  |
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `pdf_doc_split`

Kafka PDF doc_split. Operación PDF doc_split.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `before` (array) | no | 1-based page numbers that start a new part. |
| `bookmarks` (boolean) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `every` (integer) | no |  |
| `max_mb` (number) | no |  |
| `out_dir` (string) | yes |  |

## `pdf_bookmark_list`

Kafka PDF bookmark_list. Operación PDF bookmark_list.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `pdf_bookmark_add`

Kafka PDF bookmark_add. Operación PDF bookmark_add.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `page` (integer) | yes |  |
| `parent` (array) | no | Parent bookmark (omit for the top level): 1-based positions from the top level, e.g. [2, 1] = the first child of the second bookmark. |
| `position` (integer) | no | 1-based position among the parent's children (default: last). |
| `title` (string) | yes |  |

## `pdf_bookmark_rename`

Kafka PDF bookmark_rename. Operación PDF bookmark_rename.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `path` (array) | yes | The bookmark: 1-based positions from the top level, e.g. [2, 1] = the first child of the second bookmark. |
| `title` (string) | yes |  |

## `pdf_bookmark_delete`

Kafka PDF bookmark_delete. Operación PDF bookmark_delete.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `path` (array) | yes | The bookmark: 1-based positions from the top level, e.g. [2, 1] = the first child of the second bookmark. |

## `pdf_bookmark_move`

Kafka PDF bookmark_move. Operación PDF bookmark_move.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `parent` (array) | no | New parent (omit for the top level): 1-based positions from the top level, e.g. [2, 1] = the first child of the second bookmark. |
| `path` (array) | yes | The bookmark to move: 1-based positions from the top level, e.g. [2, 1] = the first child of the second bookmark. |
| `position` (integer) | no | 1-based position among the new parent's children, counted after the bookmark is removed (default: last). |

## `pdf_bookmark_set_page`

Kafka PDF bookmark_set_page. Operación PDF bookmark_set_page.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `page` (integer) | yes |  |
| `path` (array) | yes | The bookmark: 1-based positions from the top level, e.g. [2, 1] = the first child of the second bookmark. |

## `pdf_page_number`

Kafka PDF page_number. Operación PDF page_number.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `from` (integer) | yes |  |
| `prefix` (string) | no |  |
| `start` (integer) | no | Number of the first page in the range (default 1). |
| `style` (decimal \| upper-roman \| lower-roman \| upper-alpha \| lower-alpha \| none) | no | Numbering style (default decimal; none = prefix only). |
| `to` (integer) | yes |  |

## `pdf_form_fields`

Kafka PDF form_fields. Operación PDF form_fields.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `pdf_form_fill`

Kafka PDF form_fill. Operación PDF form_fill.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `values` (object) | yes | Field name → value. |

## `pdf_form_reset`

Kafka PDF form_reset. Operación PDF form_reset.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `fields` (array) | no |  |

## `pdf_form_add_field`

Kafka PDF form_add_field. Operación PDF form_add_field.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `caption` (string) | no | Button label. |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `editable` (boolean) | no | Combo box accepts typed text. |
| `export` (string) | no | Radio button export value (default Choice1). |
| `group` (string) | no | Radio group to join. |
| `multi_select` (boolean) | no |  |
| `multiline` (boolean) | no |  |
| `name` (string) | no |  |
| `options` (array) | no | Combo box / list box items. |
| `page` (integer) | yes |  |
| `rect` (array) | yes |  |
| `type` (text \| date \| checkbox \| radio \| combo \| list \| button \| image \| signature) | yes |  |

## `pdf_stamp_custom`

Kafka PDF stamp_custom. Operación PDF stamp_custom.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `at` (array) | yes |  |
| `author` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `file_page` (integer) | no |  |
| `name` (string) | no |  |
| `page` (integer) | yes |  |
| `path` (string) | yes |  |

## `pdf_form_set_image`

Kafka PDF form_set_image. Operación PDF form_set_image.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `field` (string) | yes |  |
| `path` (string) | yes |  |

## `pdf_form_set_props`

Kafka PDF form_set_props. Operación PDF form_set_props.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `align` (left \| center \| right) | no |  |
| `appearance` (object) | no | Appearance tab: border, fill, text_color (#RRGGBB, a name or "none"), width (1 thin, 2 medium, 3 thick), style (solid, dashed, beveled, inset, underline), font (helvetica, times, courier). |
| `calculate` () | no | Calculate tab: {"op": "sum"\|"product"\|"average"\|"min"\|"max", "fields": ["a", "b"]}, {"notation": "Price * Qty"} (simplified field notation), or "none". |
| `default` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `field` (string) | yes | The field's current name. |
| `flags` (object) | no |  |
| `font_size` (number) | no |  |
| `format` () | no | Format tab: {"type": "number", "decimals": 2, "currency": "$", "separator": 0-4, "negative": 0-3}, {"type": "percent"}, {"type": "date"\|"time", "pattern": "mm/dd/yyyy"}, {"type": "zip"\|"zip4"\|"phone"\|"ssn"}, {"type": "mask", "mask": "AA-9999"}, or "none". |
| `locked` (boolean) | no | Lock the field's properties (only unlocking is accepted while locked). |
| `max_length` (integer) | no |  |
| `multiline` (boolean) | no |  |
| `name` (string) | no |  |
| `options` (array) | no |  |
| `read_only` (boolean) | no |  |
| `rect` (array) | no | Move/resize: points from the top-left of the displayed page. |
| `required` (boolean) | no |  |
| `tooltip` (string) | no |  |
| `validate` () | no | Validate tab: {"min": 0, "max": 100} (either may be left out) or "none". |

## `pdf_form_tab_order`

Kafka PDF form_tab_order. Operación PDF form_tab_order.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `field` (string) | no |  |
| `move` (earlier \| later) | no |  |
| `order` (row \| column \| structure \| annotations) | no |  |
| `pages` (array) | no | 1-based page numbers to set (default: all). |

## `pdf_doc_export_data`

Kafka PDF doc_export_data. Operación PDF doc_export_data.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `path` (string) | yes |  |
| `what` (all \| comments \| fields) | no |  |

## `pdf_doc_import_data`

Kafka PDF doc_import_data. Operación PDF doc_import_data.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `path` (string) | yes |  |

## `pdf_form_delete_field`

Kafka PDF form_delete_field. Operación PDF form_delete_field.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `field` (string) | yes |  |

## `pdf_redact_mark`

Kafka PDF redact_mark. Operación PDF redact_mark.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `author` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `fill` (string) | no | #RRGGBB or a colour name. |
| `find` (string) | no |  |
| `overlay` (string) | no |  |
| `page` (integer) | no |  |
| `pages` (array) | no | 1-based page numbers to search or mark (default: all). |
| `pattern` (phone \| email \| credit-card \| ssn \| date) | no |  |
| `rect` (array) | no |  |
| `whole_pages` (boolean) | no |  |

## `pdf_redact_apply`

Kafka PDF redact_apply. Operación PDF redact_apply.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: destructiveHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `pages` (array) | no | 1-based page numbers whose marks to apply (default: all). |

## `pdf_redact_clear`

Kafka PDF redact_clear. Operación PDF redact_clear.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `pdf_doc_hidden_info`

Kafka PDF doc_hidden_info. Operación PDF doc_hidden_info.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `pdf_doc_remove_hidden`

Kafka PDF doc_remove_hidden. Operación PDF doc_remove_hidden.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `categories` (array) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `pdf_printers`

Kafka PDF printers. Operación PDF printers.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `pdf_doc_print`

Kafka PDF doc_print. Operación PDF doc_print.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `auto_rotate` (boolean) | no |  |
| `binding` (left \| right) | no |  |
| `booklet_subset` (both \| front \| back) | no |  |
| `border` (boolean) | no |  |
| `collate` (boolean) | no |  |
| `comments_forms` (document \| document-and-markups \| document-and-stamps \| form-fields-only) | no |  |
| `copies` (integer) | no |  |
| `cut_marks` (boolean) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `duplex` (off \| long-edge \| short-edge) | no |  |
| `grayscale` (boolean) | no |  |
| `layout` (fit \| actual \| shrink \| custom \| multiple \| booklet \| poster) | no |  |
| `order` (horizontal \| horizontal-reversed \| vertical \| vertical-reversed) | no |  |
| `orientation` (auto \| portrait \| landscape) | no |  |
| `overlap` (number) | no |  |
| `pages` (string) | no |  |
| `paper` (string) | no |  |
| `path` (string) | no |  |
| `per_sheet` (integer) | no |  |
| `printer` (string) | no |  |
| `reverse` (boolean) | no |  |
| `scale` (number) | no |  |
| `subset` (all \| odd \| even) | no |  |

## `pdf_content_list`

Kafka PDF content_list. Operación PDF content_list.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `pdf_page_add_text`

Kafka PDF page_add_text. Operación PDF page_add_text.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `align` (left \| center \| right \| justify) | no |  |
| `at` (array) | no |  |
| `bold` (boolean) | no |  |
| `color` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `font` (helvetica \| times \| courier) | no |  |
| `italic` (boolean) | no |  |
| `page` (integer) | yes |  |
| `rect` (array) | no |  |
| `size` (number) | no |  |
| `text` (string) | yes |  |
| `width` (number) | no |  |

## `pdf_page_add_image`

Kafka PDF page_add_image. Operación PDF page_add_image.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `page` (integer) | yes |  |
| `path` (string) | yes |  |
| `rect` (array) | no |  |

## `pdf_content_update`

Kafka PDF content_update. Operación PDF content_update.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `align` (left \| center \| right \| justify) | no |  |
| `bold` (boolean) | no |  |
| `color` (string) | no |  |
| `crop` (array) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `flip_h` (boolean) | no |  |
| `flip_v` (boolean) | no |  |
| `font` (helvetica \| times \| courier) | no |  |
| `image` (string) | no | Replace the picture with this file. |
| `index` (integer) | yes |  |
| `italic` (boolean) | no |  |
| `page` (integer) | yes |  |
| `rect` (array) | no |  |
| `rotate` (integer) | no |  |
| `size` (number) | no |  |
| `text` (string) | no |  |

## `pdf_content_delete`

Kafka PDF content_delete. Operación PDF content_delete.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `index` (integer) | yes |  |
| `page` (integer) | yes |  |

## `pdf_link_list`

Kafka PDF link_list. Operación PDF link_list.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `pdf_link_add`

Kafka PDF link_add. Operación PDF link_add.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `color` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `highlight` (none \| invert \| outline \| inset) | no |  |
| `page` (integer) | yes |  |
| `rect` (array) | yes |  |
| `to_page` (integer) | no |  |
| `url` (string) | no |  |
| `visible` (boolean) | no |  |
| `width` (number) | no |  |

## `pdf_link_edit`

Kafka PDF link_edit. Operación PDF link_edit.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `color` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `highlight` (none \| invert \| outline \| inset) | no |  |
| `index` (integer) | yes |  |
| `page` (integer) | yes |  |
| `rect` (array) | no |  |
| `to_page` (integer) | no |  |
| `url` (string) | no |  |
| `visible` (boolean) | no |  |
| `width` (number) | no |  |

## `pdf_link_delete`

Kafka PDF link_delete. Operación PDF link_delete.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `index` (integer) | yes |  |
| `page` (integer) | yes |  |

## `pdf_links_from_urls`

Kafka PDF links_from_urls. Operación PDF links_from_urls.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `pdf_links_remove`

Kafka PDF links_remove. Operación PDF links_remove.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `pdf_comment_list`

Kafka PDF comment_list. Operación PDF comment_list.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `page` (integer) | no | Only this page. |

## `pdf_comment_add`

Kafka PDF comment_add. Operación PDF comment_add.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `all` (boolean) | no | Mark every match of `find` on the page, not just the first. |
| `at` (array) | no | [x, y] in points from the top-left of the displayed page. |
| `author` (string) | no |  |
| `color` (string) | no | #RRGGBB or a name: yellow, red, orange, green, blue, purple, pink, black, gray, white. |
| `contents` (string) | no | The comment text (what a text box shows). |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `dynamic` (boolean) | no |  |
| `fill` (string) | no | #RRGGBB or a name: yellow, red, orange, green, blue, purple, pink, black, gray, white. |
| `find` (string) | no | Text on the page to mark up (case-insensitive). |
| `font_size` (number) | no |  |
| `from` (array) | no | [x, y] in points from the top-left of the displayed page. |
| `icon` (string) | no | note: Comment, Note, Help, Insert, Key, NewParagraph, Paragraph; attachment: PushPin, Paperclip, Graph, Tag. |
| `knee` (array) | no | [x, y] in points from the top-left of the displayed page. |
| `opacity` (number) | no |  |
| `page` (integer) | yes |  |
| `path` (string) | no | attachment: the file to attach. |
| `points` (array) | no |  |
| `quads` (array) | no |  |
| `rect` (array) | no |  |
| `stamp` (string) | no |  |
| `strokes` (array) | no |  |
| `to` (array) | no | [x, y] in points from the top-left of the displayed page. |
| `type` (note \| highlight \| underline \| strikeout \| squiggly \| replace \| rectangle \| oval \| line \| arrow \| ink \| textbox \| stamp \| polygon \| cloud \| polyline \| callout \| caret \| attachment) | yes |  |
| `width` (number) | no | Line width in points. |

## `pdf_comment_reply`

Kafka PDF comment_reply. Operación PDF comment_reply.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `author` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `id` (string) | no | The comment's id (from comment_list). |
| `index` (integer) | no | 1-based position on the page, as comment_list reports. |
| `page` (integer) | no | With `index`, instead of `id`. |
| `text` (string) | yes |  |

## `pdf_comment_set_status`

Kafka PDF comment_set_status. Operación PDF comment_set_status.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `author` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `id` (string) | no | The comment's id (from comment_list). |
| `index` (integer) | no | 1-based position on the page, as comment_list reports. |
| `page` (integer) | no | With `index`, instead of `id`. |
| `status` (none \| accepted \| rejected \| cancelled \| completed) | yes |  |

## `pdf_sign_list`

Kafka PDF sign_list. Operación PDF sign_list.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `pdf_sign_id_create`

Kafka PDF sign_id_create. Operación PDF sign_id_create.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `country` (string) | no | Two-letter country code. |
| `email` (string) | no |  |
| `key` (rsa2048 \| rsa3072 \| rsa4096 \| p256) | no |  |
| `name` (string) | yes |  |
| `organization` (string) | no |  |
| `password` (string) | yes |  |
| `path` (string) | yes | The .p12 file to write. |
| `unit` (string) | no |  |
| `years` (integer) | no |  |
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `pdf_sign_keychain_ids`

Kafka PDF sign_keychain_ids. Operación PDF sign_keychain_ids.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `pdf_sign_document`

Kafka PDF sign_document. Operación PDF sign_document.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `certify` (no_changes \| form_fill \| comments) | no |  |
| `contact` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `field` (string) | no |  |
| `id` (string) | yes | Path of the digital ID (.p12 / .pfx). |
| `location` (string) | no |  |
| `out` (string) | yes | Where to save the signed document. |
| `page` (integer) | no |  |
| `password` (string) | no |  |
| `reason` (string) | no |  |
| `rect` (array) | no |  |

## `pdf_sign_trust`

Kafka PDF sign_trust. Operación PDF sign_trust.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `clear` (boolean) | no |  |
| `password` (string) | no |  |
| `paths` (array) | no |  |
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `pdf_comment_mark`

Kafka PDF comment_mark. Operación PDF comment_mark.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `author` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `id` (string) | no | The comment's id (from comment_list). |
| `index` (integer) | no | 1-based position on the page, as comment_list reports. |
| `marked` (boolean) | no | Default true. |
| `page` (integer) | no | With `index`, instead of `id`. |

## `pdf_comment_lock`

Kafka PDF comment_lock. Operación PDF comment_lock.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `id` (string) | no | The comment's id (from comment_list). |
| `index` (integer) | no | 1-based position on the page, as comment_list reports. |
| `locked` (boolean) | no | Default true. |
| `page` (integer) | no | With `index`, instead of `id`. |

## `pdf_comments_hide`

Kafka PDF comments_hide. Operación PDF comments_hide.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `hidden` (boolean) | no | Default true. |

## `pdf_comments_summarize`

Kafka PDF comments_summarize. Operación PDF comments_summarize.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `open` (boolean) | no | Also open the result as a new document (default: only when out is omitted). |
| `out` (string) | no | File to write. Omit to open the result as a new unsaved document instead. |
| `sort` (page \| author \| date \| type) | no |  |

## `pdf_comment_edit`

Kafka PDF comment_edit. Operación PDF comment_edit.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `color` (string) | no | #RRGGBB or a name: yellow, red, orange, green, blue, purple, pink, black, gray, white. |
| `contents` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `id` (string) | no | The comment's id (from comment_list). |
| `index` (integer) | no | 1-based position on the page, as comment_list reports. |
| `move` (array) | no | [x, y] in points from the top-left of the displayed page. |
| `opacity` (number) | no |  |
| `page` (integer) | no | With `index`, instead of `id`. |
| `rect` (array) | no |  |
| `width` (number) | no |  |

## `pdf_comment_delete`

Kafka PDF comment_delete. Operación PDF comment_delete.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `id` (string) | no | The comment's id (from comment_list). |
| `index` (integer) | no | 1-based position on the page, as comment_list reports. |
| `page` (integer) | no | With `index`, instead of `id`. |

## `pdf_doc_protect`

Kafka PDF doc_protect. Operación PDF doc_protect.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `accessibility` (boolean) | no | Allow screen readers to read the text (default true). |
| `changes` (none \| pages \| fill-sign \| comment-fill-sign \| any-except-extract) | no | Default none. |
| `compatibility` (aes-256 \| aes-128 \| rc4-128 \| rc4-40) | no | Default aes-256 (Acrobat X and later). |
| `copy` (boolean) | no | Allow copying text and images (default false). |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `encrypt_metadata` (boolean) | no | Default true. |
| `open_password` (string) | no |  |
| `permissions_password` (string) | no |  |
| `printing` (none \| low \| high) | no | Default high. |

## `pdf_doc_unprotect`

Kafka PDF doc_unprotect. Operación PDF doc_unprotect.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `pdf_page_replace`

Kafka PDF page_replace. Operación PDF page_replace.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `from_pages` (array) | no | 1-based page numbers of the other file, in order (default: its first pages). |
| `pages` (array) | yes | 1-based page numbers to replace. |
| `path` (string) | yes | A file path (relative to --root when set). |

## `pdf_page_duplicate`

Kafka PDF page_duplicate. Operación PDF page_duplicate.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `pages` (array) | yes | 1-based page numbers to duplicate. |

## `pdf_page_set_box`

Kafka PDF page_set_box. Operación PDF page_set_box.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `box` (crop \| trim \| bleed \| art \| media) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `margins` (array) | no |  |
| `pages` (array) | no | 1-based page numbers to change (default: all). |
| `rect` (array) | no |  |

## `pdf_doc_header_footer`

Kafka PDF doc_header_footer. Operación PDF doc_header_footer.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `color` (string) | no | #RRGGBB or a colour name. |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `font_size` (number) | no |  |
| `footer_center` (string) | no |  |
| `footer_left` (string) | no |  |
| `footer_right` (string) | no |  |
| `header_center` (string) | no |  |
| `header_left` (string) | no |  |
| `header_right` (string) | no |  |
| `margins` (array) | no | Top, bottom, left, right in points (default 36, 36, 72, 72). |
| `pages` (array) | no | 1-based page numbers to mark (default: all). |
| `replace` (boolean) | no |  |
| `start_number` (integer) | no |  |

## `pdf_doc_watermark`

Kafka PDF doc_watermark. Operación PDF doc_watermark.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `behind` (boolean) | no |  |
| `color` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `file` (string) | no |  |
| `file_page` (integer) | no |  |
| `font_size` (number) | no |  |
| `opacity` (number) | no |  |
| `pages` (array) | no | 1-based page numbers to mark (default: all). |
| `replace` (boolean) | no |  |
| `rotation` (number) | no |  |
| `scale` (number) | no |  |
| `text` (string) | no |  |

## `pdf_doc_background`

Kafka PDF doc_background. Operación PDF doc_background.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `color` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `file` (string) | no |  |
| `file_page` (integer) | no |  |
| `opacity` (number) | no |  |
| `pages` (array) | no | 1-based page numbers to fill (default: all). |
| `replace` (boolean) | no |  |
| `scale` (number) | no |  |

## `pdf_doc_remove_marks`

Kafka PDF doc_remove_marks. Operación PDF doc_remove_marks.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `kind` (header_footer \| watermark \| background) | yes |  |

## `pdf_doc_export_images`

Kafka PDF doc_export_images. Operación PDF doc_export_images.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `dpi` (number) | no |  |
| `folder` (string) | yes |  |
| `format` (png \| jpeg \| tiff) | no |  |
| `pages` (array) | no | 1-based page numbers to export (default: all). |
| `quality` (integer) | no | JPEG quality (default 85). |

## `pdf_accessibility_check`

Kafka PDF accessibility_check. Operación PDF accessibility_check.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `all` (boolean) | no | Include rules that are off by default (colour contrast). |
| `categories` (array) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `pages` (array) | no | 1-based page numbers for the page rules (default: all). |
| `rules` (array) | no |  |

## `pdf_accessibility_report`

Kafka PDF accessibility_report. Operación PDF accessibility_report.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `all` (boolean) | no |  |
| `categories` (array) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `pages` (array) | no | 1-based page numbers for the page rules (default: all). |
| `path` (string) | yes |  |
| `rules` (array) | no |  |

## `pdf_accessibility_fix`

Kafka PDF accessibility_fix. Operación PDF accessibility_fix.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `rule` (primary-language \| title \| tab-order) | yes |  |
| `value` (string) | no |  |

## `pdf_accessibility_figures`

Kafka PDF accessibility_figures. Operación PDF accessibility_figures.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `pdf_accessibility_set_alt`

Kafka PDF accessibility_set_alt. Operación PDF accessibility_set_alt.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `alt` (string) | no |  |
| `decorative` (boolean) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `figure` (integer) | yes |  |

## `pdf_form_merge_data`

Kafka PDF form_merge_data. Operación PDF form_merge_data.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `path` (string) | yes |  |
| `paths` (array) | yes |  |
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `pdf_js_run`

Kafka PDF js_run. Operación PDF js_run.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `field` (string) | no | Run as this button's Mouse Up event. |
| `script` (string) | yes |  |

## `pdf_js_document_scripts`

Kafka PDF js_document_scripts. Operación PDF js_document_scripts.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `pdf_js_set_document_script`

Kafka PDF js_set_document_script. Operación PDF js_set_document_script.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `name` (string) | yes |  |
| `script` (string) | no |  |

## `pdf_form_set_script`

Kafka PDF form_set_script. Operación PDF form_set_script.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `event` (keystroke \| format \| validate \| calculate \| mouse_up) | yes |  |
| `field` (string) | yes |  |
| `script` (string) | no |  |

## `pdf_doc_export_office`

Kafka PDF doc_export_office. Operación PDF doc_export_office.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `path` (string) | yes |  |

## `pdf_pdfa_verify`

Kafka PDF pdfa_verify. Operación PDF pdfa_verify.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `level` (2b \| 3b) | no | Default 2b. |

## `pdf_pdfa_convert`

Kafka PDF pdfa_convert. Operación PDF pdfa_convert.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `level` (2b \| 3b) | no |  |

## `pdf_action_list`

Kafka PDF action_list. Operación PDF action_list.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `pdf_action_run`

Kafka PDF action_run. Operación PDF action_run.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `action` (string) | no |  |
| `folder` (string) | yes |  |
| `paths` (array) | yes |  |
| `steps` (array) | no |  |
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `pdf_doc_compare`

Kafka PDF doc_compare. Operación PDF doc_compare.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `limit` (integer) | no | List at most this many changes (default 500). |
| `other` (integer) | yes | The older document (from doc_open). |
| `visual` (boolean) | no | Also compare how pages look (page n with page n): regions that differ visually. |

## `pdf_doc_compare_report`

Kafka PDF doc_compare_report. Operación PDF doc_compare_report.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `other` (integer) | yes |  |
| `path` (string) | yes |  |

## `pdf_doc_compare_mark`

Kafka PDF doc_compare_mark. Operación PDF doc_compare_mark.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `other` (integer) | yes |  |

## `pdf_form_detect_fields`

Kafka PDF form_detect_fields. Operación PDF form_detect_fields.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `add` (boolean) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `pages` (array) | no | 1-based page numbers to look at (default: all). |

## `pdf_form_actions`

Kafka PDF form_actions. Operación PDF form_actions.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `field` (string) | yes |  |

## `pdf_form_set_actions`

Kafka PDF form_set_actions. Operación PDF form_set_actions.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `actions` (array) | yes |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `field` (string) | yes |  |

## `pdf_js_enabled`

Kafka PDF js_enabled. Operación PDF js_enabled.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `enabled` (boolean) | no |  |
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `pdf_ocr_recognize`

Kafka PDF ocr_recognize. Operación PDF ocr_recognize.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `dpi` (number) | no | Resolution pages are read at (default 300; a scanned page is read at most at its own resolution). |
| `language` (en) | no | Document language (default en). |
| `pages` (array) | no | 1-based page numbers to recognise (default: all). |
| `skip_text_pages` (boolean) | no | Leave pages that already contain text alone (default true). |

## `pdf_ocr_recognize_files`

Kafka PDF ocr_recognize_files. Operación PDF ocr_recognize_files.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `dpi` (number) | no |  |
| `folder` (string) | yes |  |
| `language` (en) | no |  |
| `paths` (array) | yes |  |
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `pdf_ocr_status`

Kafka PDF ocr_status. Operación PDF ocr_status.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `pdf_doc_export_all_images`

Kafka PDF doc_export_all_images. Operación PDF doc_export_all_images.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `folder` (string) | yes |  |
| `min_size` (integer) | no | Skip images smaller than this many pixels on their shorter side (default 0). |
| `pages` (array) | no | 1-based page numbers whose images to export (default: all). |

## `pdf_doc_export_text`

Kafka PDF doc_export_text. Operación PDF doc_export_text.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `pages` (array) | no | 1-based page numbers to export (default: all). |
| `path` (string) | yes |  |

## `pdf_fill_sign_add`

Kafka PDF fill_sign_add. Operación PDF fill_sign_add.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `at` (array) | yes | [x, y] in points from the top-left of the displayed page. |
| `author` (string) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `page` (integer) | yes |  |
| `text` (string) | no |  |
| `type` (text \| check \| cross \| dot \| line \| date \| signature \| initials) | yes |  |

## `pdf_doc_create`

Kafka PDF doc_create. Operación PDF doc_create.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `from` (blank \| images \| text) | yes |  |
| `height` (number) | no |  |
| `name` (string) | no | Name for the new document (default derived from the source). |
| `pages` (integer) | no |  |
| `path` (string) | no |  |
| `paths` (array) | no |  |
| `text` (string) | no |  |
| `width` (number) | no |  |
| `doc` (string) | no | Optional Kafka document id (d_…) or prior PDF artifact id (pc_…). |

## `pdf_doc_reduce`

Kafka PDF doc_reduce. Operación PDF doc_reduce.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `path` (string) | yes |  |

## `pdf_doc_initial_view`

Kafka PDF doc_initial_view. Operación PDF doc_initial_view.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `binding` (left \| right) | no |  |
| `center_window` (boolean) | no |  |
| `display_title` (boolean) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `fit_window` (boolean) | no |  |
| `full_screen` (boolean) | no |  |
| `hide_menubar` (boolean) | no |  |
| `hide_toolbar` (boolean) | no |  |
| `hide_window_ui` (boolean) | no |  |
| `language` (string) | no |  |
| `layout` (default \| single \| continuous \| two_up \| two_up_continuous \| two_up_cover \| two_up_continuous_cover) | no |  |
| `magnification` () | no |  |
| `navigation` (page \| bookmarks \| pages \| attachments \| layers) | no |  |
| `page` (integer) | no |  |

## `pdf_doc_audit_space`

Kafka PDF doc_audit_space. Operación PDF doc_audit_space.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `pdf_text_lines`

Kafka PDF text_lines. Operación PDF text_lines.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `page` (integer) | yes |  |

## `pdf_page_images`

Kafka PDF page_images. Operación PDF page_images.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `page` (integer) | yes |  |

## `pdf_image_edit`

Kafka PDF image_edit. Operación PDF image_edit.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `action` (move \| rotate \| flip_horizontal \| flip_vertical \| replace \| delete) | yes |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `image` (integer) | yes |  |
| `page` (integer) | yes |  |
| `path` (string) | no |  |
| `quarters` (integer) | no |  |
| `rect` (array) | no |  |

## `pdf_image_save`

Kafka PDF image_save. Operación PDF image_save.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `image` (integer) | yes |  |
| `page` (integer) | yes |  |
| `path` (string) | yes |  |

## `pdf_text_paragraphs`

Kafka PDF text_paragraphs. Operación PDF text_paragraphs.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `page` (integer) | yes |  |

## `pdf_text_edit`

Kafka PDF text_edit. Operación PDF text_edit.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `align` (left \| center \| right \| justify) | no |  |
| `bold` (boolean) | no |  |
| `char_spacing` (number) | no | Points. |
| `color` (string) | no | #rrggbb |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `dx` (number) | no | Paragraph only: move right by this many points (negative: left). |
| `dy` (number) | no | Paragraph only: move up by this many points (negative: down). |
| `font` (helvetica \| times \| courier) | no |  |
| `italic` (boolean) | no |  |
| `line` (integer) | no |  |
| `line_spacing` (number) | no | Multiple of the font size (1.2 is ordinary). |
| `page` (integer) | yes |  |
| `paragraph` (integer) | no |  |
| `scale` (number) | no | Horizontal scale in percent. |
| `size` (number) | no |  |
| `text` (string) | no |  |
| `underline` (boolean) | no |  |
| `width` (number) | no | Paragraph only: rewrap to this width in points (dragging the box's edge). |

## `pdf_doc_revisions`

Kafka PDF doc_revisions. Operación PDF doc_revisions.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `pdf_doc_open_revision`

Kafka PDF doc_open_revision. Operación PDF doc_open_revision.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `revision` (integer) | yes |  |

## `pdf_doc_optimize`

Kafka PDF doc_optimize. Operación PDF doc_optimize.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `color` (object) | no |  |
| `discard` (array) | no |  |
| `discard_alternate_images` (boolean) | no |  |
| `discard_print_settings` (boolean) | no |  |
| `discard_tags` (boolean) | no |  |
| `discard_thumbnails` (boolean) | no |  |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `flate_unencoded` (boolean) | no |  |
| `gray` (object) | no |  |
| `path` (string) | yes |  |
| `remove_invalid_links` (boolean) | no |  |
| `remove_unreferenced_dests` (boolean) | no |  |

## `pdf_doc_flatten`

Kafka PDF doc_flatten. Operación PDF doc_flatten.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: destructiveHint.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `comments` (boolean) | no | Default true. |
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |
| `fields` (boolean) | no | Default true. |

## `pdf_edit_undo`

Kafka PDF edit_undo. Operación PDF edit_undo.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `pdf_edit_redo`

Kafka PDF edit_redo. Operación PDF edit_redo.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `pdf_command_list`

Kafka PDF command_list. Operación PDF command_list.

Owned Kafka PDF operation. Pass doc as a Kafka document id (d_…) or a prior revision (pc_…). Saved PDFs are new workshop outputs with receipts. Existing text editing may not preserve every font or script; verify the exported PDF.
Sinónimos: PDF editable, taller de PDF

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | no | Kafka document id (d_…) or a prior PDF artifact id (pc_…). |

## `pdf_workflow`

Edit a filed PDF in one saved workflow. Editar párrafos y páginas de un PDF.

Use an existing Kafka PDF id (d_…) or revision (pc_…). actions is an ordered list of {tool, arguments}. The source is copied, edits are saved as a new PDF, and an artifact receipt links it to the document. Original files are preserved.
Sinónimos: editar texto de un PDF, cambiar párrafo, insertar páginas, girar páginas, componer documento

Annotations: none.

Undo: no.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | yes |  |
| `actions` (array) | yes |  |
| `confirm` (boolean) | no | Required for destructive actions. |

## `pdf_engine_status`

Owned PDF engine and live operation discovery. Motor PDF incorporado y operaciones.

Kafka builds and runs its own PDF worker from incorporated source. Historical CLI paths are preserved as data and ignored for execution.
Sinónimos: motor PDF editable local

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `discover` (boolean) | no |  |

## `pdf_artifacts`

List PDF revisions and receipt hashes linked to a Kafka document. Ver revisiones PDF.

Pass doc=d_… or pc_…; omit doc to list the 100 newest receipts.
Sinónimos: revisiones de PDF, recibos de edición

Annotations: readOnlyHint, idempotentHint.

| Argument | Required | Description |
|---|---|---|
| `doc` (string) | no |  |

## `pdf_catalog`

Inspect all 123 owned PDF operation schemas. Consultar catálogo del motor PDF.

Returns the JSON schemas used by API, UI and MCP dispatch. The historical printcraft_* names remain aliases.
Sinónimos: descubrir herramientas PDF, schemas PDF

Annotations: readOnlyHint, idempotentHint.

## REST routes for the UI

- `GET /api/health`, `GET /api/status`
- `GET /api/dashboard` — open deadlines grouped as overdue, this week, next 30 days and later; recently closed; recent documents; notifications since the last visit; mails to review; mail and scheduler state.
- `POST /api/dashboard/visit` — marks notifications seen and records the visit.
- `POST /api/documents/upload` — multipart `files` (several allowed); each file is stored once by its SHA-256 and read.
- `GET /api/documents/{id}` — one document with facts and evidence, deadlines, series and price history, page text.
- `GET /api/documents/{id}/file` — the stored original, inline with its real type (HTML and mail are served as plain text); same-origin only.
- `GET /api/documents/{id}/page/{n}.png` — page preview of a PDF or the picture of an image document (cached in `data/cache/pages`).
- `POST /api/workshop/upload` — multipart `files` (PDF, images, Word/ODT/RTF; up to 60 files, 400 MB each) and an optional `job`; stores them in `data/workshop/in/<job>/` and returns the job id and each file's path (pages and whether it is protected, for PDFs). The UI then calls the `pdf_*` tools and `images_compress` with those paths; results of uploaded files go to `data/workshop/out/<job>/`.
- `GET /api/workshop/file?path=` — downloads a file under `data/workshop/` or one the workshop wrote in this run (attachment; `inline=1` shows a PDF or image); any other path is refused with 403; same-origin only.
- `GET /api/workshop/status` — workshop folder and installed helpers; includes the owned Kafka PDF worker and operation schema release.
- `POST /api/ui/call` `{name, arguments}` — any tool above, uncapped and unmasked (the UI is local).
