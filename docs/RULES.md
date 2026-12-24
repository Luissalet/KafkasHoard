# Rules

How Kafka's Hoard turns dates into deadlines. The code is in `kafka_hoard/extract/rules.py` (pure functions), `kafka_hoard/bizdays.py` (calendar) and `kafka_hoard/extract/deadlines.py` (which deadline each document produces). Every deadline stores its basis (the rule, the base date, the days counted) and the quote and page it comes from; «why this date?» in the UI and the `deadline_explain` tool show them.

These are the rules of an assistant, not legal advice. For anything important check the original notice.

## Administrative periods — Ley 39/2015, art. 30

Applies to letters from the administration (tax office, town hall, social security, traffic authority) that give a period to respond, allege, appeal or pay.

- Periods in **days** are **working days** (días hábiles) unless the text says «naturales». Saturdays, Sundays and holidays do not count.
- Counting starts **the day after** the notification (or, when the notification date is not in the text, the day the mail arrived, else the issue date of the document; the basis says which).
- Periods in **months or years** run from date to date: the same day number n months later, or the last day of the month when there is no such day (31 January + 1 month = 28 or 29 February).
- When the last day is not a working day, the period ends on the **next working day**.

Words that set the unit: «hábiles», «laborables» (working days), «naturales», «de calendario» (natural days). A period with a number and no word is read as working days when it is in days.

Example: notified Monday 5 October 2026, «10 días hábiles» → 6, 7, 8 and 9 October count; 10 and 11 October are a weekend and 12 October is a national holiday, 13, 14, 15, 16, 19 and 20 October count → the deadline is **20 October 2026**.

## Traffic fines — dgt.es

A fine can be paid with a **50 % reduction** and, in that case, without allegations, within **20 natural days** from the notification; the same 20 natural days apply to make allegations. Kafka creates a `fine_discount` deadline with the discounted amount when the notice gives one. When the notice states its own period for the reduction (for example «15 días hábiles»), that period is used instead and counted as the text says; when it writes the last day («45,00 € si paga antes del 15/01/2027») and no notification date, that day is the only one. Periods the notice gives for allegations or appeals become `appeal` deadlines counted under Ley 39/2015 (above). A last day that falls on a weekend or holiday moves to the next working day. The base is the notification date when written; otherwise the arrival date of the mail.

## Insurance renewal — Ley 50/1980, art. 22 (as amended by Ley 20/2015)

The policyholder opposes the renewal by written notice **at least one month before** the end of the current period; the insurer must do so **two months** before. Kafka creates:

- a `renewal` deadline on the renewal date written in the policy («fecha de renovación», «vencimiento», «efecto hasta»), or one year after the effective date when only that is given (marked as an estimate);
- a `cancel_by` deadline one month before it (the same day number one month earlier, or the last day of the month), explained as the policyholder's notice.

Pure payments (the premium receipt) are a separate `payment` deadline.

## Legal warranty — Real Decreto Legislativo 7/2021 (consumer law)

New goods have a legal guarantee of **3 years** from delivery. Kafka creates a `warranty_end` deadline for purchases (receipts, warranty certificates, shop invoices and any document with an item) counting from the delivery date, else the purchase date, else the issue date. The number of years is a setting (`warranty.years`, 1–10); a period written in the document («garantía de 2 años») wins. Utilities, telecom, insurers, banks and public bodies get no warranty deadline.

Only things that last have one. A receipt for food, fuel, parking, a haircut, a medicine, a room or a ticket gets none, read from its lines and from the name of the shop (`extract/bought.py`); neither does a repair. An appliance, shoes or a tool get theirs wherever they were bought. The deadline carries the name of the dearest line («Fin de la garantía de Lavadora Norda 8 kg») and counts from the day printed on the till, even with no word before it. It is noted from 30 € on (`warranty.least`, in Settings), from 15 € for a thing made to last whose name is read, and from 100 € when nobody names the thing. Parcels follow the same rule: a book, a pack of cards, a cable or a parcel that only says who brings it leaves none. A purchase that is returned (an invoice below zero for the same amount, up to 60 days later) loses its own. A period stated in the paper, or years set by hand on it, always count. Papers filed before this rule are settled once, in the hourly tidy-up: a wrong warranty is dismissed with its reason and can be brought back.

## Contracts and subscriptions

- **Commitment** («permanencia de 12 meses»): `permanence_end` = effective date + n months, calendar arithmetic, no working-day shift.
- **Renewal**: the renewal date written in a contract or subscription becomes a `renewal` deadline (yearly when the text says annual). A monthly subscription becomes a recurring monthly `payment` instead.
- **Payments**: the due date of an invoice or bill, or the date of the next charge of a subscription.

## Leases, meetings and appointments

Read only where the text says what the day is for, and only while it is still to come.

| Day | Read from |
|---|---|
| Sign the contract | «En …, a <date>» at the head of a lease |
| Deposit | the amount of the «fianza» handed over on signing |
| Keys | «entrega de llaves» |
| End of the lease | its start plus its stated duration; with no amount, because the rent is not the price of renewing |
| Rent, monthly | «los N primeros días de cada mes» with an amount a month, for a lease that starts now (up to 31 days ago) |
| Trip, show or stay | the day a ticket or a booking is for: «Viaje de Valdemar a Lisboa, 7:05», «La marea, 19:15», «Estancia en Hotel Mirador, 14:00» |
| Meeting or appointment | the day beside «Día», «se celebrará», «cita»…, with its hour in the title |

A date without its year («el martes 12 de enero a las 17:30», «antes del 25 de enero») is read when the words beside it say it is a day of now: a weekday, a limit or an hour. The year is the one that suits the weekday, nearest to the day the paper came. A law cited without its year is no date. Hours are read as they are written («a las 5 de la tarde», «4:15 pm») and shown as 17:00 and 16:15. A paper with several days and hours is a programme, and none is noted.

## Amounts

An amount is what the paper calls a total; «Total artículos: 3» is a count, «Importe a pagar 0,00» says it is paid, and a year is a year. A figure of 20.000 € or more that nothing on its line calls a total is left blank, like any figure in the small print of a shop. What a paper of many pages is, and how much, its first pages say. When part was paid before, the amount is what is still to pay; when a renewal gives the old premium and the new one, it is the new one.

An invoice whose receipt came with it («Amount paid») has its payment done. When it is Ledger that has the payment, closing the deadline is proposed on it.

## The last day to do something

Read from the words next to the date (`extract/limits.py`): «antes del», «hasta el», «del 7 al 15», «Due back».

| Day | Example |
|---|---|
| Pay a tax or a bill | «Periodo voluntario de pago: del 1 de marzo al 5 de mayo de 2027». The tax is named: IBI, impuesto de circulación, tasa de basuras |
| Pay in several times | rows with a day and an amount; each one is a payment with its own |
| Return a loan | «Devolver antes del 05/01/2027» |
| Collect a parcel | «hasta el 29/12/2026 para recogerlo» |
| Answer an invitation | «Confirma antes del 10 de enero» |
| Sign up, hand in | «Inscripciones: del 7 al 13 de enero» |
| Cancel at no cost | «Puede darse de baja sin coste hasta el 31 de enero» |
| Use a voucher, a pass, a prescription or a certificate | «Válido hasta el 31/03/2027», «validez de tres meses» |
| Take a purchase back | «Cambios y devoluciones: 30 días», counted from the day of the receipt |
| Accept a quote | «Validez del presupuesto: 30 días» |

`tests/test_everyday_papers.py` holds some hundred and eighty invented papers with the days each one must leave, and the ones that must leave none; the hard ones also say what they are, who sends them and how much. A paper of no known kind is no longer left to review when it says who sends it and which day matters. Papers filed before are read again once, in the hourly tidy-up (`READER_VERSION`): missed days are added, wrong amounts corrected and deadlines the paper does not hold dismissed with their reason, so they can be brought back. What somebody wrote or moved stays.

## Letters

`kafka_hoard/letters.py` composes the letter a paper asks for with fixed Spanish texts. Each one quotes its norm and, once sent, opens a deadline for the answer.

| Letter | Offered for | Norm quoted | Answer expected in |
|---|---|---|---|
| Do not renew the insurance | insurance | Ley 50/1980, art. 22 | 15 days |
| Cancel the contract | contracts, subscriptions, bills | RDLeg 1/2007, art. 62.3 | 15 days |
| Do not renew the rent | a contract that speaks of a rented home | Ley 29/1994, arts. 10.1 and 36.4 | 30 days |
| Allegations | fines, official notices, tax | Ley 39/2015, arts. 53.1.e and 76.1 | 90 days |
| Appeal for reversal | the same | Ley 39/2015, arts. 123 and 124; for taxes, Ley 58/2003, arts. 222 to 225 | 30 days |
| Claim under warranty | invoices, receipts, warranties | RDLeg 1/2007, arts. 117 to 121 (three years; two for goods delivered before 2022) | 14 days |
| Return the purchase | bought in the last 14 days | RDLeg 1/2007, arts. 104 and 107 | 14 days |
| Complaint | any paper | RDLeg 1/2007, art. 21 | 30 days |

Data Kafka does not know stay in brackets, and a letter with brackets cannot be marked as sent.

## Instruction manuals

A document of kind `manual` (given when filing it, chosen in Detalle, or recognised by its wording) is stored and searched like the rest but never produces a deadline, and it does not need a date to be complete.

## Documents with an expiry

Identity documents (DNI, passport, driving licence, health card, residence card) produce an `expiry` deadline on the date of validity, with 90, 30 and 7 days of notice by default. Other documents get an `expiry` deadline only when the expiry date is stated explicitly (a label such as «válido hasta» or «caducidad»). A vehicle inspection report produces an `itv` deadline on «próxima inspección» (or the expiry date). Correcting the end date of a paper by hand moves its deadline.

## Calendar

National holidays: 1 January, 6 January, Good Friday, 1 May, 15 August, 12 October, 1 November, 6 December, 8 December, 25 December. Regional additions for the settings `calendar.region`: ES-MD (2 May, Holy Thursday), ES-CT (Easter Monday, 24 June, 11 September, 26 December), ES-AN (28 February, Holy Thursday), ES-VC (19 March, 9 October, Holy Thursday), ES-GA (17 May, 25 July, Holy Thursday), ES-PV (25 July, Holy Thursday). Local holidays go in `calendar.extra_holidays` (comma-separated `YYYY-MM-DD`). Holidays that fall on a Sunday and are moved are not modelled; add the Monday by hand.

## When a date becomes a deadline

- A deadline is created only when the date is today or later, except administrative ones (fine, official notice, tax), which are kept up to 60 days after their end so a recent letter still shows what you may have missed.
- Dates from a document that is old history (a mail older than two days on the first scan, an old file) create their deadlines already as done.
- Labels are read in Spanish and English, and the usual ones of invoices, bills and appointments also in French and Portuguese. A table that comes out by columns, first the labels and then their values, is read in order. A day that the paper says is cancelled leaves nothing.
- A date without a role (for example a bare date in a table) never becomes a deadline; it stays as a fact with its evidence.
- Your edits always win: a deadline you changed (date, title, reminders) is not replaced when the document is read again, and a field you corrected on the document is used by every rule.

## Deadlines from other apps

Another app of the family (HomeHoard sends the next date of each maintenance task) can keep its deadlines here with `deadline_add` plus `source` and `external_key`. The pair is unique: sending it again never duplicates.

- The app sends the date, the title, the reminders, the basis (for example «Mantenimiento por empresa habilitada al menos cada 2 años (RITE, RD 1027/2007, IT 3.3)») and a short rule name. «Why this date?» shows that basis and rule; Kafka does not compute or check them.
- A **new date** from the app is a new occurrence: the deadline moves to it, reopens and its reminders start again.
- **Your edits win for the current occurrence**: a title, reminders or notes you changed here are kept; a date you moved stays until the app sends a different date; a deadline you marked done stays done until the next occurrence; a deadline you dismissed stays dismissed.
- `deadline_update_by_key` lets the app close (done, dismissed), reopen or reschedule its deadline. It cannot reopen one you dismissed.
- Reminders follow the same lead days and channels as every other deadline and link back to the app (`url`).

## Reminders

Default days of notice per kind (setting `remind.<kind>`, comma-separated):

| Kind | Days before |
|---|---|
| `payment` | 3, 0 |
| `renewal` | 45, 30, 7 |
| `cancel_by` | 14, 3, 0 |
| `warranty_end` | 60, 14 |
| `permanence_end` | 30, 0 |
| `appeal` | 5, 2, 0 |
| `fine_discount` | 5, 2, 0 |
| `expiry` | 90, 30, 7 |
| `itv` | 30, 7 |
| `tax` | 15, 5, 1 |
| `custom` | 7, 1 |

Once the day of a notice has come, one notification is sent for the deadline (the most urgent lead not yet notified), once. A deadline that passes without being closed gets one «overdue» notification if it is at most 14 days late. Severity is high when overdue, due today, or an appeal, fine discount or cancel-by within three days; medium within a week; low otherwise. Nothing is sent between `notify.night_from` and `notify.night_to` (23–7 by default) except high-severity ones when `notify.night_high` is on; the rest waits for the morning. Each channel has an on switch and a minimum severity.

## Price changes

Insurance, subscriptions and utility bills can form a series by issuer and reference, or by issuer and kind when there is no reference. A recent document can trigger a `price_change` notification when the latest price rises by `prices.alert_pct` (5% by default) or more. Utility bill alerts additionally require `prices.bills`.

## Family links

- Ledger link: an invoice or receipt with an amount and a date is linked to a Ledger movement only when exactly one candidate (amount equal, date within 5 days) scores 0.8 or more; otherwise the candidates are listed and the user picks. A manual choice always links.
- Agenda priority: overdue or last-day deadlines are urgent when missing them costs money (appeal, fine discount, cancellation window, tax, payment), high otherwise; up to 3 days left: high for those kinds, normal for the rest; up to 14 days: normal and low; later: low.
- Meeting minutes: only action items with a date, owned by the user (`minutes.me`, or «yo») or by nobody, become deadlines; items of others and undated ones are reported, not created.
- Tax return folder: fiscal year is the calendar year; the folder is new each time («Renta 2025 (2)»), originals are copied, never moved. Kafka lists the usual certificates that are missing; it does not decide what is deductible.

## OCR and date evidence

Shared PDF extraction preserves repeated lines and their source page. Table
rows with changing amounts must not be removed as repeated headers. This applies
to document service output; it does not change deadline calculation rules.

OCR can read dates from scanned pages but does not change their roles or counting rules. `extract/scan.py` mends what a scan usually gets wrong before reading, each letter in its place: figures in a date, an hour or an amount («l9/12/2O26», «ll0,75», «18 , 40») and the words that label them («T0TAL»). Codes and references are left as they are, and the quote shown is the one on the paper. The optional `light-ocr` backend uses the same text, boxes and confidence contract as the other engines. An absent or unloadable engine falls back to the next available one; pages that no engine can read stay flagged for review. The original quote and page remain the basis for checking a proposed deadline.

## Text comparisons

`doc_compare` only compares archived page text. It does not reapply these rules or calculate a new deadline from a changed clause; citations point to the source wording for review.
