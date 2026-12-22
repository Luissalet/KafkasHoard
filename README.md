# Kafka's Hoard

A local archive for invoices, contracts, insurance policies, receipts and official letters, with extracted amounts and dates, deadlines and reminders.

[Versión en español](README.es.md)

## What it is

Kafka's Hoard reads invoices, contracts, insurance policies, receipts, warranties, letters from the tax office, the traffic authority or the town hall, fines, ITV reports and ID documents. It identifies issuers, amounts and dates with their roles, turns supported dates and periods into deadlines using Spanish working-day calendars where applicable, provides reminders and gathers answers with citations to the source documents.

It is one app of the Hoard family. It runs locally, keeps its data in `data/` by default, works on its own in the browser and can be driven by an assistant over MCP.

## What it does

**One screen**
- Papers and deadlines share one list: the side panel divides them by due date, kind, tag, state and saved search, with how many there are of each. The first row is chosen, and its data, the paper, its history, the law it rests on and its family links open beside it. Column headers sort; the search box filters deadlines as you type and looks inside the text of papers.
- Data are edited in place. **Why this date** is always in sight, one click from the passage in the page. What is half written survives moving through the list, and marking, snoozing, archiving or dismissing can be undone from the notice, the bar or Ctrl Z.
- Pick several with Ctrl, Shift or **Pick several** to merge them into one PDF, compare two, add them to a dossier, send the originals, publish them, archive or delete them.
- Space gives a large look at the chosen row, Ctrl K does something with it (turn it into something else, mark it paid, snooze it, ask Faustus) or finds any paper, and rows can be dragged to the family tray. Enter opens the paper, Delete removes it.
- Dark and light, and a phone layout with the sections at the bottom.

**Reading documents**
- Drop files on the page, put them in a watched folder (default `data/inbox`), or connect the hub's mail gateway or a mail account configured in Faustus. Kafka files relevant PDF and image attachments and can file the message body when there is no suitable attachment. The mail source handles the account password.
- Formats include PDF (with OCR for scanned pages when an engine is available), images (PNG, JPEG, WebP, HEIC, TIFF, BMP, GIF), `.eml`, `.docx`, `.pptx` (one page per slide, with speaker notes), HTML and plain text. Originals are stored once by SHA-256.
- Rules classify documents without a model (invoice, receipt, bill, contract, insurance, warranty, tax, official notice, fine, vehicle/ITV, identity, subscription, payslip, bank, instruction manual). They extract the issuer, reference, amount, billing period and recognised dates with their roles, such as issue, due, renewal, effect, purchase, delivery, expiry, notification, next ITV or end of commitment. Extracted facts can carry supporting quotes and page numbers.
- Documents left in review and mail flagged as possible paperwork can be checked in **To review**. Kafka keeps corrections to extracted fields when it reads a document again. It also keeps the title, date, reminder lead days and recurrence of edited deadlines.
- The first mail scan and old files are filed quietly, with past deadlines created as done, so you only hear about what is still ahead.

**Deadlines and reminders**
- Payment due dates, renewals, the last day to cancel a renewal, warranty expiry of things that last (three years by default, with overrides; a meal, fuel or a ticket have none), the end of a commitment period, traffic-fine deadlines (20 calendar days by default), administrative response periods, ID expiry and next ITV. Each one shows the rule behind its date and any supporting quote. See [docs/RULES.md](docs/RULES.md).
- The days a paper gives for something: signing a lease and its deposit, the keys, the end of the contract and the rent of each month, a meeting or an appointment with its hour, the day and the hour of a ticket or a booking. Also the last day to pay a tax, return a book, collect a parcel, answer an invitation, sign up, use a voucher or take a purchase back. A photo of an identity card or a passport says whose it is and when it expires.
- Lead days are configurable by deadline kind. Each run sends at most one reminder per deadline. Overdue reminders are sent once, up to 14 days late. Quiet hours default to 23:00–07:00 and can allow urgent reminders through.
- Channels: Windows toast, the Hoard family hub, ntfy, Telegram and e-mail. Recurring deadlines roll to the next occurrence when marked done.
- Working-day calendars cover national holidays and the regions Madrid, Catalonia, Andalusia, Valencia, Galicia and the Basque Country, plus extra holidays you add.
- Other family apps (for example home maintenance) send their own deadlines with a source and external key; sending again updates instead of duplicating, and what you change or dismiss here wins.
- Open by URI: the manifest declares `x-family.open`, so the hub opens `hoard://kafka/document/<id>` on its document page and a passage with the locator `page:N` on that page (`#/documentos/<id>?p=N`).

**Letters**
- A deadline that is met by writing gets its letter: not renewing a policy, cancelling a contract, ending a rent, allegations against a fine, an appeal, a claim under warranty, returning a purchase or a complaint. Kafka composes it from the paper's data and the article that supports it, with fixed texts and no model, and leaves in brackets what only you know.
- It is written on its sheet: tick the reasons, fill the gaps, attach papers. It saves itself, and downloads as Word, as PDF or as one PDF with its papers behind. Your name and address come from Settings; the first time Kafka suggests the ones most of your papers are addressed to.
- **Mark as sent** files a copy, closes the deadline with it (or with the receipt) as proof, dismisses the renewal that no longer applies and opens a deadline for the answer. It can be taken back whole. Kafka sends nothing itself. An assistant can propose changes to the text, word by word.

**Series, warranties and search**
- Documents can form a series by issuer and stable reference, or by issuer and kind for supported recurring documents without a reference. Insurance and subscriptions can trigger an alert when the price rises by 5% or more (configurable). Alerts for utility bills can be enabled in Settings.
- Full-text search (SQLite FTS5, accent-insensitive) across stored page text returns snippets with document and page, optionally restricted to given documents. `warranty_check` lists active warranties with their end dates.
- On a document, **Search document** steps through each occurrence of a phrase or amount. The line under the amount and **See on page** next to each fact lead to its evidence. When the PDF text layer agrees with the archived text, the preview shows an upright crop and highlights the passage on the full page. Correcting an amount keeps the original figure in the citation. If a rectangle cannot be verified, the passage and its page remain available.
- Instruction manuals are stored and searchable and never create a deadline.
- Compare two archived versions of a document with citations to both ([docs/DOCUMENT_COMPARE.md](docs/DOCUMENT_COMPARE.md)).
- Dossiers gather cited passages (`[d_id · p. N · l. M]`), dates, amounts, durations, percentages and obligations from filed documents using fixed rules. They show conflicting positions side by side and flag sources that were changed or removed. The requirements comparison aligns clauses between two documents. See [docs/DOSSIER.md](docs/DOSSIER.md).

**Links to other apps**
- Invoices and receipts with an amount and a date are matched against the money ledger; when exactly one movement scores 0.8 or more it is linked, and you can pick one by hand when none is clear.
- Dated action items assigned to you or left unassigned can be imported from meeting minutes. The shipment tracker can add warranty deadlines for eligible delivered purchases.
- Prepare a tax-return folder or ZIP for the calendar year with the relevant paperwork, an index, a CSV, a ledger summary when available and a list of missing certificates.

**Dossiers, citations and proof**
- A dossier starts empty or from selected documents and gathers sources, family citations, deadlines and proof documents. It downloads as a ZIP with an index of cited passages, originals, per-page text, a calendar of open deadlines and a manifest, or is saved to an Atlas project.
- **Compare documents** shows text added, removed or changed between two documents or versions, with separate page ranges for each. A compared passage becomes a citation or a deadline.
- **Meeting commitments**: Talos sends each firm commitment of its minutes with `agenda_put_milestone`. It becomes one deadline per commitment, keyed by its origin address and key, whether it arrives by that send or by `deadlines_from_minutes`; a repeated request returns the saved receipt and a corrected date moves the same deadline. The deadline opens the exact item of the minutes. Moving, closing or reopening it here tells Talos, which updates the minutes and the appointment in People (`origin_sync` in the answer of `deadline_update`); if Talos is closed the change waits and is sent again every minute. A corrected owner reaches the title unless you renamed the deadline. Each version of the minutes is filed in the dossier of the meeting with its citations, can be compared with the previous one and creates no deadlines of its own. Family addresses (`hoard://…`) are never masked in what the assistant reads.
- Deadlines come from minutes, citations or manual entry. A correction keeps the original deadline. A proof document covers a due date, links its exact page and completes the occurrence, including recurring deadlines.
- Family deliveries have a filterable history and a linkable card: originals to projects, citations to the study notebook or a job application, pages to central memory. Interrupted deliveries resume from **Pending deliveries**.
- **Search the memory** filters by app and type, shows dates, sorts by relevance or recency and saves named searches with a link. Details in [docs/ENTREGAS.md](docs/ENTREGAS.md).

**Law (Spanish legislation kept locally)**
- Kafka keeps the BOE consolidated legislation in Markdown with its history in `data/legal/legalize-es` (a clone without texts, about 170 MB: each text is downloaded the first time it is read and stays local; `KAFKA_LAW_REPO` points at another copy). The first download runs from **Leyes** or `kafka_law_sync`; afterwards it checks for new reforms daily (`law.auto_sync`).
- Find a norm by number («Ley 39/2015», «RDL 6/2015», «Orden HFP/417/2017»), alias (lpac, lau, lcs, código civil, ley de tráfico) or title words, and read an article **as it was in force on a date**, with the reform that set that wording, the BOE link and a warning when it reads differently today. **History** lists every version of the article.
- **Legal basis** on a paper's detail: the norms its deadlines rest on (fine discounts and allegations, appeals, insurance renewal notice, warranty, tax payments, rent renewal) and the norms its text names, frozen at the paper's date. Citations can be added or removed by hand.
- When a reform changes an article cited by a paper that is not archived, Kafka marks it and notifies once (`kafka_law_changes`). It is informative consolidated text, not legal advice.

**Workshop (Taller)**
- Papers already filed stand on a shelf with their first page: click to take them. Merge PDFs, split by page, ranges or every N pages, extract, delete, rotate or reorder pages, compress (Ghostscript if installed, otherwise a built-in compressor, with an optional size target), set or remove a password (AES-256 when encrypting), stamp a text watermark, view and edit metadata, convert photos or Word, ODT and RTF documents to PDF, and render PDF pages as images. The workshop also compresses PNG, JPEG and WebP files to a target size and exports structured Markdown and tables (XLSX or CSV) from PDFs or images, using OCR for scans.
- The standard workshop runs with the Python dependencies. Build Kafka's optional native PDF engine with `python scripts/build_pdf_engine.py` (requires Rust) to edit paragraphs, run sequences of PDF edits and inspect or download saved revisions. Its agent catalogue also covers bookmarks, forms, annotations, signatures, redaction and accessibility. See [docs/API.md](docs/API.md) for the available operations.
- Workshop result cards show input and output sizes when both are available. File results can be downloaded, and standard PDF results can be filed in Kafka. File operations write new outputs and keep their inputs intact.

**Document reading for the family**
- Other apps call Kafka through the hub for document reading and pass local paths: `doc_extract` (including PDF, images, word-processing documents, presentations, mail, HTML, text, spreadsheets and supported archives), `ocr_image`, `ocr_file`, `ocr_pdf`, `ocr_engine`, `ocr_status`, `ocr_tables` and `doc_structure`. `ocr_status` can poll an OCR job.
- OCR engines include `indra`, `winocr`, `rapidocr`, `light-ocr` and `tesseract`. In Settings, `auto` tries Indra first, `indra` prefers it explicitly and `current` uses the other engines. If Indra fails on an image, Kafka can try the other engines for that image. Scans without readable text go to review when OCR is unavailable.

**Privacy**
- Recognised Spanish ID numbers, IBANs, card numbers and Spanish phone numbers in assistant results are masked by default. Tools that support `reveal=true` can return the original text. The local interface displays unmasked values.

## Screens

Spanish or English, dark or light.

- **Papers (Papeles)**. The list of deadlines and papers with its filters, the detail beside it, what waits for review (papers and doubtful mail) and what is new since the last visit. With a paper open, the page takes the centre.
- **Letters (Escritos)**. Drafts and sent letters, and each one on its sheet with its reasons, heading and attachments beside it.
- **Workshop (Taller)**. The operations on the left, papers and results in the centre, and on the right what is chosen, its options and the button that applies them. Also the PDF editor and the tax-return folder.
- **Dossiers (Expedientes)**. Create, refresh and delete dossiers, review cited findings and compare requirements across documents.
- **Law (Leyes)**. Download and update the legislation, find a norm, read an article in force on a date and its history, and see which articles cited by open papers changed.
- **Settings (Ajustes)**. Workshop and watched folders, mail source, calendar region, reminder lead days, notification route and channel tests, OCR engine, device and worker settings, model status, language, recent activity and scheduler pause.

## Run it

Requires Python 3.11+. Rebuilding the interface requires Node 22.13 or later. Automatic mail reading needs a configured hub mail gateway or a Faustus mail account in the configured installation.

Windows:

```powershell
git clone https://github.com/Luissalet/KafkasHoard.git
cd KafkasHoard
python -m venv venv
venv\Scripts\python -m pip install .
venv\Scripts\python -m kafka_hoard   # http://127.0.0.1:5200
```

Linux and macOS:

```sh
git clone https://github.com/Luissalet/KafkasHoard.git
cd KafkasHoard
python3 -m venv venv
venv/bin/python -m pip install .
venv/bin/python -m kafka_hoard   # http://127.0.0.1:5200
```

The UI is prebuilt in `kafka_hoard/static`. To rebuild it, run `npm ci --include=dev` and `npm run build`. To open the browser on Windows, use `python scripts/launch.py` or pass `--browser` to `python -m kafka_hoard`. On other platforms, `scripts/launch.py` prints the address. The module also accepts `--port`, `--data-dir`, `--host` and `--no-browser`. Install with `pip install ".[ocr]"` to add the packaged OCR engines, or use `requirements.txt` for the pinned development dependencies, including OCR and pytest.

| Variable | Purpose |
| --- | --- |
| `KAFKA_PORT` | Port (default `5200`). |
| `PORT_STRICT=1` | Do not fall back to another port. |
| `KAFKA_DATA_DIR` | Data folder (default `data/` at the project root). |
| `KAFKA_ALLOWED_HOSTS` | Extra host names accepted behind a tunnel. |
| `KAFKA_SCHEDULER=0` | Disable scheduled scans, reminders and maintenance. |
| `KAFKA_OFFLINE=1` | Disable scheduled mail scans, calls from the deadline engine to other apps and delivery through the hub notification service. Manual scans use the configured Faustus account. Other configured notification channels can still send. |
| `KAFKA_OCR=0`, `KAFKA_OCR_BACKEND`, `KAFKA_OCR_LANG` | Disable OCR, choose the initial engine (default `auto`) or set the default OCR language (`es`). A saved engine setting takes precedence over the environment. |
| `KAFKA_OCR_DEVICE`, `KAFKA_OCR_GPU`, `KAFKA_OCR_THREADS`, `KAFKA_OCR_WORKERS` | Tune Indra's device, GPU index, thread count and PDF workers. The saved device and worker settings take precedence. |
| `KAFKA_TELEGRAM_TOKEN`, `KAFKA_TELEGRAM_CHAT_ID`, `KAFKA_NTFY_TOPIC`, `KAFKA_NTFY_TOKEN`, `KAFKA_SMTP_*`, `KAFKA_FAUSTUS_DIR` | Notification settings and optional Faustus folder. Set them in the environment, in `.env` (see `.env.example`) or in Settings. |
| `KAFKA_LAW_REPO` | Local copy of the legal corpus (default `data/legal/legalize-es`). |
| `KAFKA_URL`, `KAFKA_TOKEN_FILE`, `KAFKA_TOKEN`, `KAFKA_BRIDGE_AUTOSTART=0` | For the MCP bridge: use an explicit local URL, use a different file or supply the bearer token directly, or disable automatic start. |

Set process and bridge variables in the environment. The `.env` file is used for notification and mail settings.
Application preferences are saved in `kafka.db` in the data folder. The family hub can list, start and stop Kafka on demand.

## Connect to Faustus and the Hoard family

- **MCP**. `mcp_server.py` is the `kafka-hoard` stdio bridge. It forwards calls to the local app using a bearer token (by default from `mcp-token` in the data folder). It can start the app on demand when automatic start is enabled. `faustus-plugin.json` declares the app, `GET /api/health` and the bridge. See [docs/API.md](docs/API.md) for tool arguments and `GET /api/agent/tools` for the served catalogue.
- **Tool groups**

| Area | Tools |
| --- | --- |
| Overview | `kafka_overview`, `kafka_status` |
| Deadlines | `deadlines_list`, `deadline_get`, `deadline_add`, `deadlines_import`, `deadlines_from_minutes`, `agenda_put_milestone`, `deadline_update`, `deadline_update_by_key`, `deadline_explain`, `deadline_delete` |
| Documents | `docs_list`, `doc_get`, `doc_search`, `doc_locate`, `doc_add_file`, `doc_add_text`, `doc_update`, `doc_reprocess`, `doc_delete`, `doc_compare`, `extract_preview`, `document_link_tx` |
| Letters | `letter_options`, `letter_prepare`, `letters_list`, `letter_get`, `letter_update`, `letter_export`, `letter_sent`, `letter_reopen`, `letter_delete` |
| Dossiers | `kafka_dossier`, `kafka_dossier_status`, `kafka_dossier_refresh`, `kafka_dossier_delete`, `kafka_requirements_diff` |
| Law | `kafka_law_status`, `kafka_law_sync`, `kafka_law_find`, `kafka_law_article`, `kafka_law_history`, `kafka_law_cite`, `kafka_law_uncite`, `kafka_law_changes` |
| Series and warranties | `series_list`, `price_history`, `warranty_check`, `phileas_sync` |
| Mail and folders | `mail_scan`, `mail_list`, `mail_accept`, `mail_ignore`, `mail_status`, `folders_list`, `folder_add`, `folder_remove`, `folder_scan` |
| Notifications and settings | `notifications_list`, `notify_status`, `notify_test`, `telegram_find_chat_id`, `settings_set`, `secret_set`, `scheduler_status`, `runs_list`, `housekeeping_run` |
| Workshop | `pdf_*` operations, including `pdf_text_paragraphs`, `pdf_workflow`, `pdf_artifacts`, `pdf_catalog` and `pdf_engine_status` for the native engine, plus `images_compress` and `tax_pack` |
| Reading and OCR | `doc_extract`, `ocr_image`, `ocr_file`, `ocr_engine`, `ocr_pdf`, `ocr_status`, `ocr_tables`, `pdf_to_markdown`, `pdf_tables`, `doc_structure` |

- **Agent accountability**. Tools that write through the agent API require a `reason` of 3 to 300 characters. The journal in the data folder (`agent_journal.jsonl`) is available at `GET /api/agent/journal`. Use `POST /api/agent/undo` to preview or undo a session. The response identifies unsupported undo operations and conflicts with later changes. To issue a scoped token (`read_only`, `drafts`, `all`), run `python -m kafka_hoard.hoard_link.tokens mint --app-data-dir data --agent AGENT --profile PROFILE` with the app's data folder.
- **Hub**. Notifications with a fallback to the app's own channels, the mail gateway and the family agenda (`GET /api/family/agenda`). Events include `kafka.document.archived`, `kafka.document.added`, `kafka.warranty.created`, `kafka.deadline.created`, `kafka.deadline.soon`, `kafka.deadline.overdue` and `kafka.price.change`. Other apps reach Kafka through `POST /api/apps/kafka/call` on the hub.
- **Related across the family**. The **Family** tab of a paper shows related items. Kafka asks the central memory with the saved title after removing references and identifying fields. The server fixes the personal scope and excludes Kafka itself. Archived documents and documents tagged private are skipped. The panel distinguishes a slow reply, an empty reply, a stopped memory service and a failed search.
- **Family addresses and links**. Copy a document, series, deadline or dossier address from its detail. Opening it from the family takes you to the item or to the cited page, focuses it and highlights it. A missing item links back to its list. Family addresses in read-only document text and notes, deadline explanations and dossier questions open through the shared family opener.
- **Local HTTP API**. `POST /api/ui/call` is the local UI entry point and `POST /api/agent/call` is the authenticated agent entry point. The direct endpoints cover the dashboard, documents and structured exports, workshop, OCR settings, dossiers and requirements comparisons. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/DOSSIER.md](docs/DOSSIER.md).
- **Copilot**. The floating Faustus button opens the assistant in a side panel. Context includes the current section, summaries of the open document or deadline and unsaved changes in document and deadline editors. The view refreshes in place after a turn, and those editors preserve and submit only changed fields.
- **Materials**. Papers, deadlines, dossiers and series are offered to any app of the family with a preview and their formats: the original (PDF, Word or image), the text as Markdown, the expense (who, how much, when and what for), the `.ics` calendar, the dossier ZIP and the price table. Kafka takes documents, images, texts, quotes, calendars and dated tasks (`deadlines_import`), and turns images and Word files into PDF, and papers into Markdown, tables or images.
- **Proposals**. An assistant can work on a paper without touching it: it corrects data, moves deadlines or adds others, and the changes show on the paper's page with what was there and what would be. Each one is kept, discarded or undone on its own. What is kept counts as corrected by hand.
- **App Dock**: beside a Faustus chat the page registers `kafka_open`, `kafka_filter` and `kafka_view` so the assistant can open documents, apply filters and switch sections.
- **Skills**. The manifest requests `paperwork-intake-and-deadlines` and `hoard-daily-digest`. When available, agents can discover them with `skills_list` and read them with `skill_read` or as MCP prompts.
- **Knowledge backend (shadow comparison and Mopple answers)**. The setting `knowledge.backend` is `local` by default: document search is answered by Kafka alone and nothing else runs. With `shadow`, the local answer is still the only one returned, and the same query is also asked in the background to Mopple's Hoard (through the Hub, bounded queue, short timeout, never blocking or failing the search) to compare the two; each comparison is one line in `mopple-shadow.jsonl` in the data folder (only ids, overlap, counts, timings and a short hash of the query, never the query or document text; capped) and the summary appears under `knowledge` in `kafka_status` and `GET /api/health`. The health endpoint reads the in-memory summary without querying the database. With `mopple`, `doc_search` (and the same search through `/api/ui/call` and the agent route) is ordered by Mopple; writes never go through it and no comparison is logged. The setting `knowledge.match` chooses how:
  - `strict` (default) gives the local answer's pages, in Mopple's order. Kafka asks Mopple for passages of its own documents (personal sphere, origin app `kafka`, `granularity: passage`, up to 20 per document) holding every content word of the query (`match: all`), 100 at a time with `offset` until the answer is full (4 calls at most), and keeps only the pages its own full-text search matches, each with the local snippet: nothing is listed for its meaning alone, archived documents and unknown ids drop out, and the filters (`kind`, `issuer`, `state`, `year`, `doc_ids`) apply exactly as locally (Mopple has none of them, so filtered searches read more passages). When a word matches locally only as the start of longer words (`factura` in `facturas`), Kafka asks instead for any of the words of its matching pages that start with that stem (`match: text`, 32 words at most) and keeps only its pages, so the AND still holds. When every page fits in `limit`, the pages are exactly the local ones; with more, the first `limit` follow Mopple's ranking. Searches stay local and count as `local_only` when a page matches only through its title or issuer (Mopple's passages hold the page text only: `title_or_issuer`), when a stem starts too many words (`prefix`), when there is no word of letters (a reference, a number: `lookup`) or when the local search finds nothing (`no_match`, Mopple is not asked).
  - `semantic` is the earlier rule: any word plus meaning over a window of 20 documents, two pages per document chosen by Kafka (the page Mopple cited, then the best local pages, else a plain excerpt), so documents with no local match can appear; searches with a filter stay local (`filter`).
  
  In both, the local answer is served instead, and counted as a fallback, when Mopple fails, all remote search slots are busy, it takes longer than 2.5 s (all calls together) or, in `strict`, lists fewer of the local pages than the answer needs (`empty`, `incomplete`: its copy is behind); in `semantic`, when it finds nothing where the local search finds something. The local search still runs first on every query, so this mode is never faster than `local`. The `knowledge` block adds `match`, `served_by_mopple`, `fallbacks`, `last_fallback_reason`, `local_only`, `local_only_reasons`, `prefix_expanded`, `unmatched_pages` (pages Mopple listed that the local search does not match), `last_mopple_ms`, `last_mopple_calls`, `timeout_s` and, from shadow comparisons, `mean_local_recall` (share of the local page Mopple also found).

  The shadow log records `ts`, `query_sha` (the first 12 hexadecimal characters of the SHA-256 of the trimmed, lower-cased query), `query_len`, `filtered` and `lane` (`text`, `filter_meta` for kind, state and four-digit year, or `filter_local` for issuer or document IDs). Each entry also contains `local_ids`, `mopple_ids`, `overlap_at_k`, `local_recall`, `k`, `missing_in_mopple`, `missing_in_local`, `unmapped_mopple_uris`, `local_ms`, `mopple_ms` and `error`. Local recall is null when the local answer is empty or the central query failed.

## Project layout

| Path | Contents |
| --- | --- |
| `kafka_hoard/` | FastAPI app, SQLite store, extraction rules, working-day calendar, scheduler, notifications, mail, OCR, workshop, agent tools |
| `kafka_hoard/static/` | Prebuilt React 19 + Vite + Tailwind interface (source in `client/`) |
| `native/pdf/` | Source of the native PDF engine |
| `mcp_server.py` | Stdio MCP bridge |
| `docs/` | API reference, architecture, deadline rules, dossiers, document comparison, OCR benchmark |
| `tests/` | pytest suite |

```bash
python -m pytest -q
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Limits

- Standard PDF page operations can work on scanned PDFs. Reading the text of a scan requires OCR. Encrypted inputs need their password, HEIC needs optional `pillow-heif` support, office conversion needs Word or LibreOffice, and the standard text watermark uses basic Latin text.
- Dates are read with rules for Spanish and English text; an unusual layout may land in the review list instead of becoming a deadline.
- The optional model pass requires supporting text from the source for proposed dates. Rules and model suggestions can help track deadlines. Check the original notice before relying on a calculated date.

## License

MIT

The read-only `kafka_link_health` tool takes no arguments. Its authenticated HTTP call returns the app ID and version without reading documents or mail or running OCR.

| Overview | `kafka_link_health`, `kafka_overview`, `kafka_status` |
