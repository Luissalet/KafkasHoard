"""The letter a paper asks for: not renewing a policy, cancelling a contract, allegations against a fine, an appeal, a claim under warranty.

A letter is composed from what Kafka already knows (who, which reference, which dates) and the article that supports it, with fixed texts and
no model. What Kafka cannot know is left as «[qué falla]» for the person to fill in. Marking it as sent files the letter, closes the deadline
with it as proof and opens another one for the answer; taking that back restores everything. Letters are in Spanish: the law they quote is.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import date, timedelta
from typing import Any, Callable, Optional

from . import handoffs, letterdoc
from . import model as M
from .errors import KafkaError
from .hoard_link.dates import parse_iso
from .hoard_link.money import format_money
from .files import sha256_of
from .util import new_id

CONSUMER = "Real Decreto Legislativo 1/2007, de defensa de los consumidores y usuarios"
MONTHS = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
SENDER = {"name": "me.name", "id": "me.id", "address": "me.address", "email": "me.email", "phone": "me.phone"}
CHANNELS = {"registry": ("Registro electrónico", "Electronic registry"), "burofax": ("Burofax", "Registered fax"), "mail": ("Correo electrónico", "E-mail"),
            "post": ("Correo certificado", "Registered post"), "hand": ("En mano", "By hand"), "web": ("Formulario web", "Web form")}
MISSING = re.compile(r"\[[^\[\]]{3,160}\]")
#: deadlines that are met by writing to somebody
ASKING = (M.CANCEL_BY, M.RENEWAL, M.PERMANENCE_END, M.APPEAL, M.FINE_DISCOUNT, M.WARRANTY_END)
EDITABLE = ("subject", "to_name", "to_address", "place", "date", "body")

#: kind -> (name es, name en, days to wait for the answer, reasons offered)
KINDS: dict[str, tuple[str, str, int, tuple[str, ...]]] = {
    "no_renewal": ("No renovar el seguro", "Do not renew the insurance", 15, ()),
    "cancel": ("Dar de baja el contrato", "Cancel the contract", 15, ("no_penalty", "equipment")),
    "rent_end": ("No renovar el alquiler", "Do not renew the rent", 30, ("deposit",)),
    "allegations": ("Presentar alegaciones", "Submit allegations", 90, ("facts", "evidence", "not_driver", "signal", "late")),
    "appeal": ("Recurrir en reposición", "Appeal for reversal", 30, ("facts", "evidence", "amount", "paid", "late")),
    "warranty": ("Reclamar la garantía", "Claim under warranty", 14, ("replace",)),
    "withdraw": ("Devolver la compra", "Return the purchase", 14, ()),
    "complaint": ("Reclamar por escrito", "Complain in writing", 30, ("refund",)),
}
REASONS: dict[str, tuple[str, str, str]] = {
    "no_penalty": ("Sin penalización", "No penalty", "Pido que no se aplique ninguna penalización por permanencia, ya que el compromiso ha terminado."),
    "equipment": ("Devolver los equipos", "Return the equipment", "Pido que me indiquen cómo y dónde devolver los equipos que son de la empresa."),
    "deposit": ("Pedir la fianza", "Ask for the deposit", "Pido la devolución de la fianza en el mes siguiente a la entrega de las llaves (artículo 36.4 de la misma ley)."),
    "facts": ("Los hechos no son así", "The facts are wrong", "Los hechos no ocurrieron como se describen: [cuenta qué pasó]."),
    "evidence": ("Falta la prueba", "No evidence", "No consta prueba suficiente de los hechos. Pido copia completa del expediente, con las imágenes y el certificado del aparato de medida si los hay."),
    "not_driver": ("No conducía yo", "I was not driving", "Yo no conducía el vehículo en la fecha y la hora de la denuncia. Lo conducía [nombre, documento y domicilio de quien conducía]."),
    "signal": ("La señal no se veía", "The sign was not visible", "La señalización del lugar no era visible en esa fecha: [describe el lugar o adjunta una foto]."),
    "late": ("Llegó fuera de plazo", "It came too late", "La notificación llegó fuera de plazo, por lo que pido que se declare la prescripción o la caducidad: [fecha de los hechos y fecha de la notificación]."),
    "amount": ("El importe está mal", "The amount is wrong", "El importe no es correcto: [qué importe corresponde y por qué]."),
    "paid": ("Ya está pagado", "Already paid", "La cantidad que se reclama ya está pagada. Adjunto el justificante."),
    "replace": ("Pedir uno nuevo", "Ask for a new one", "Prefiero la sustitución por uno nuevo a la reparación."),
    "refund": ("Pedir la devolución", "Ask for the money back", "Pido la devolución de [importe] por el mismo medio de pago."),
}


def long_day(day: Optional[date]) -> str:
    return f"{day.day} de {MONTHS[day.month - 1]} de {day.year}" if day else ""


def missing(*texts: str) -> list[str]:
    return [m.group(0)[1:-1] for text in texts for m in MISSING.finditer(text or "")]


class Letters:
    def __init__(self, svc: Any):
        self.svc = svc

    @property
    def store(self) -> Any:
        return self.svc.store

    # ------------------------------------------------------------------ who writes
    def sender(self) -> dict[str, Any]:
        """Who signs: what is kept in Settings, or a guess from the name and address most papers are addressed to."""
        mine = {key: self.svc.setting(name) or "" for key, name in SENDER.items()}
        if mine["name"]:
            return {**mine, "guessed": False}
        return {**mine, **{k: v for k, v in self._guess().items() if not mine[k]}, "guessed": True}

    def _guess(self) -> dict[str, str]:
        rows = self.svc.db.query("SELECT d.issuer_key AS who, p.text AS text FROM pages p JOIN documents d ON d.id = p.doc_id "
                                 "WHERE p.page = 1 AND d.state != 'archived' ORDER BY d.created_ts DESC LIMIT 400")
        blocks: dict[tuple[str, str], set[str]] = {}
        names: Counter[str] = Counter()
        for row in rows:
            lines = [x.strip() for x in row["text"].splitlines()[:40] if x.strip()]
            for n, line in enumerate(lines):
                if n >= 2 and re.fullmatch(r"\d{5},? [A-ZÁÉÍÓÚÑ][^\d]{2,40}", line) and re.search(r"\d", lines[n - 1]) and not re.search(r"\d", lines[n - 2]):
                    blocks.setdefault((lines[n - 1], line), set()).add(row["who"])
                    names[lines[n - 2]] += 1
        if not blocks:
            return {}
        (street, town), who = max(blocks.items(), key=lambda kv: len(kv[1]))
        if len(who) < 2:                                    # one issuer's own address is not the reader's
            return {}
        return {"name": names.most_common(1)[0][0], "address": f"{street}\n{town}"}

    # ------------------------------------------------------------------ what can be written
    def _context(self, doc_id: str, deadline_id: str) -> tuple[Optional[dict[str, Any]], Optional[dict[str, Any]]]:
        t = self.store.deadline(deadline_id) if deadline_id else None
        did = doc_id or (t or {}).get("doc_id") or ""
        return (self.store.document(did) if did else None), t

    def _text(self, doc: Optional[dict[str, Any]]) -> str:
        return "\n".join(p["text"] for p in self.store.pages(doc["id"])[:4]).lower() if doc else ""

    def kinds_for(self, doc: Optional[dict[str, Any]], t: Optional[dict[str, Any]]) -> list[str]:
        """The letters this paper can ask for, the likeliest first."""
        kind, due = (doc or {}).get("kind"), (t or {}).get("kind")
        out: list[str] = []
        if kind == M.INSURANCE:
            out = ["no_renewal"]
        elif kind in (M.CONTRACT, M.SUBSCRIPTION, M.BILL) or due in (M.RENEWAL, M.CANCEL_BY, M.PERMANENCE_END):
            out = ["rent_end" if re.search(r"arrendamiento|arrendatari|alquiler de vivienda", self._text(doc)) else "cancel"]
        elif kind == M.FINE:
            out = ["allegations", "appeal"]
        elif kind in (M.TAX, M.OFFICIAL):
            out = ["allegations", "appeal"] if re.search(r"alegaci", self._text(doc)) else ["appeal", "allegations"]
        elif kind in (M.INVOICE, M.RECEIPT, M.WARRANTY):
            bought = self._bought(doc)
            fresh = bought and (self.svc.engine.today() - bought).days <= 14
            out = ["withdraw", "warranty"] if fresh else ["warranty"]
        return [*out, "complaint"] if doc else out

    def options(self, doc_id: str = "", deadline_id: str = "") -> dict[str, Any]:
        doc, t = self._context(doc_id, deadline_id)
        at = 1 if self.svc.setting("ui.language") == "en" else 0
        done = [x for x in self.list(doc_id=doc["id"] if doc else "") if not t or x["deadline_id"] in (None, "", t["id"])] if doc else []
        likely = (t or {}).get("kind") in ASKING or (t is None and (doc or {}).get("kind") in (M.FINE, M.OFFICIAL))
        return {"kinds": [{"kind": k, "label": KINDS[k][at]} for k in self.kinds_for(doc, t)], "likely": likely, "letters": done}

    # ------------------------------------------------------------------ composing
    def _facts(self, doc: Optional[dict[str, Any]]) -> dict[str, str]:
        out: dict[str, str] = {}
        for f in ((doc or {}).get("facts") or {}).get("extracted") or []:
            out.setdefault(str(f.get("field")), str(f.get("value") or ""))
        return out

    def _bought(self, doc: Optional[dict[str, Any]]) -> Optional[date]:
        facts = self._facts(doc)
        return parse_iso(facts.get("date:delivery") or facts.get("date:purchase") or (doc or {}).get("issue_date") or "")

    def _compose(self, kind: str, doc: dict[str, Any], t: Optional[dict[str, Any]], reasons: list[str]) -> dict[str, str]:
        facts, today = self._facts(doc), self.svc.engine.today()
        ref = doc.get("ref") or ""
        who = doc.get("issuer") or ""
        day = lambda key, default="[fecha]": long_day(parse_iso(facts.get(key) or "")) or default  # noqa: E731
        price = format_money(doc["amount"], doc.get("currency") or "EUR", "es") if doc.get("amount") is not None else ""
        item = doc.get("item") or ""
        due = parse_iso((t or {}).get("date") or "")
        ends = next((parse_iso(facts[k]) for k in ("date:renewal", "date:permanence_end", "date:effect_to", "date:expiry") if parse_iso(facts.get(k) or "")), None)
        if ends is None and t and t["kind"] in (M.RENEWAL, M.PERMANENCE_END):
            ends = due
        end = long_day(ends) or "[fecha en que termina]"
        number = ref or "[número]"
        parts: list[str]
        if kind == "no_renewal":
            in_time = ends is None or today <= _month_before(ends)
            subject = f"No renovación de la póliza {number}"
            parts = [f"Soy titular de la póliza {number}, cuyo periodo en curso termina el {end}.",
                     "De acuerdo con el artículo 22 de la Ley 50/1980, de Contrato de Seguro, me opongo a su prórroga" + (" y lo comunico por escrito con al menos un mes de antelación." if in_time else "."),
                     f"Pido que la póliza quede sin efecto el {end}, que no se cargue ningún recibo posterior y que me confirmen la baja por escrito."]
        elif kind == "cancel":
            start = f"con efectos desde el {end}" if ends and ends > today else "con efectos desde que reciban este escrito"
            subject = f"Baja del contrato {number}"
            parts = [f"Soy titular del contrato {number}.", f"Comunico que quiero darlo de baja {start}.",
                     f"El artículo 62.3 del {CONSUMER}, reconoce el derecho a poner fin al contrato en la misma forma en que se celebró, sin sanciones ni cargas desproporcionadas.",
                     "Pido que me confirmen por escrito la fecha de la baja y que no se emitan más recibos desde entonces."]
        elif kind == "rent_end":
            subject = "No renovación del contrato de alquiler"
            parts = [f"Tengo arrendada la vivienda del contrato firmado el {long_day(parse_iso(doc.get('issue_date') or facts.get('date:effect_from') or '')) or '[fecha del contrato]'}, que termina el {end}.",
                     "Comunico que no voy a renovarlo, con la antelación mínima de dos meses que fija el artículo 10.1 de la Ley 29/1994, de Arrendamientos Urbanos.",
                     "Propongo entregar las llaves ese día y revisar juntos el estado de la vivienda."]
        elif kind == "allegations":
            subject = f"Alegaciones en el expediente {number}"
            parts = [f"El {day('date:notified', '[fecha de la notificación]')} recibí la notificación del expediente {number}. Dentro del plazo concedido presento estas alegaciones, "
                     "al amparo de los artículos 53.1.e) y 76.1 de la Ley 39/2015, del Procedimiento Administrativo Común.",
                     "Solicito que se admita este escrito, que se tengan en cuenta las alegaciones y que se archive el expediente."]
        elif kind == "appeal":
            tax = doc["kind"] == M.TAX or "tributari" in who.lower()
            law = "los artículos 222 a 225 de la Ley 58/2003, General Tributaria" if tax else "los artículos 123 y 124 de la Ley 39/2015, del Procedimiento Administrativo Común"
            subject = f"Recurso de reposición contra {number}"
            parts = [f"Presento recurso de reposición contra la resolución {number}, notificada el {day('date:notified', '[fecha de la notificación]')}, al amparo de {law} y dentro del plazo de un mes.",
                     "Solicito que se estime el recurso, que se anule la resolución y, si procede, que se suspenda su ejecución mientras se resuelve."]
        elif kind == "warranty":
            bought = self._bought(doc)
            years = 3 if bought is None or bought >= date(2022, 1, 1) else 2
            subject = f"Reclamación en garantía, {item or 'compra ' + number}"
            parts = [f"El {long_day(bought) or '[fecha de compra]'} recibí {item or '[qué compraste]'}" + (f", por {price}" if price else "") + (f", con la factura {ref}" if ref else "") + ".",
                     "El producto tiene este fallo: [qué falla y desde cuándo].",
                     f"Los artículos 117 y 118 del {CONSUMER}, me dan derecho a que lo pongan en conformidad sin ningún coste. La garantía legal cubre los {'tres' if years == 3 else 'dos'} años siguientes a la entrega (artículo 120).",
                     "Pido que lo reparen o lo sustituyan en un plazo razonable. Si no es posible, pediré la rebaja del precio o la resolución del contrato (artículo 119)."]
        elif kind == "withdraw":
            subject = f"Desistimiento de la compra {ref}".strip()
            parts = [f"El {long_day(self._bought(doc)) or '[fecha de entrega]'} recibí {item or '[qué compraste]'}, comprado a distancia" + (f", por {price}" if price else "") + (f" (pedido {ref})" if ref else "") + ".",
                     f"Ejerzo mi derecho de desistimiento dentro de los 14 días naturales del artículo 104 del {CONSUMER}.",
                     "Pido la devolución de todo lo pagado, incluida la entrega, en un máximo de 14 días naturales (artículo 107) y por el mismo medio de pago."]
        else:
            subject = f"Reclamación, {ref or doc['title']}"
            when = long_day(parse_iso(doc.get("issue_date") or ""))
            parts = [f"Me dirijo a ustedes por {M.kind_label(doc['kind'], 'es').lower()}" + (f" {ref}" if ref else "") + (f", del {when}" if when else "") + (f", por {price}" if price else "") + ".",
                     "[Cuenta qué ha pasado].", "Pido [qué quieres que hagan].", f"Espero su respuesta por escrito, como establece el artículo 21 del {CONSUMER}."]
        for name in reasons:
            parts.insert(len(parts) - 1, REASONS[name][2])
        return {"subject": subject[:200], "to_name": who or "[a quién se dirige]", "body": "\n\n".join(parts)}

    def prepare(self, *, kind: str = "", doc_id: str = "", deadline_id: str = "", reasons: Optional[list[str]] = None) -> dict[str, Any]:
        doc, t = self._context(doc_id, deadline_id)
        if doc is None:
            raise KafkaError("invalid", "A letter answers a filed paper.", "Pass doc, or a deadline that has one.")
        kind = kind or self.kinds_for(doc, t)[0]
        if kind not in KINDS:
            raise KafkaError("invalid", f"Unknown letter {kind}.", f"Known: {', '.join(KINDS)}.")
        chosen = [r for r in reasons or [] if r in KINDS[kind][3]]
        me = self.sender()
        town = re.sub(r"^\d{5},?\s*", "", (me["address"].split("\n")[-1] if me["address"] else "")).strip()
        now = self.svc.clock()
        lid = new_id("l", now)
        text = self._compose(kind, doc, t, chosen)
        self.svc.db.execute(
            "INSERT INTO letters(id, doc_id, deadline_id, kind, subject, to_name, to_address, place, date, body, reasons, attachments, state, created_ts, updated_ts) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,'draft',?,?)",
            (lid, doc["id"], (t or {}).get("id"), kind, text["subject"], text["to_name"], "", town, self.svc.engine.today().isoformat(), text["body"],
             json.dumps(chosen), json.dumps([doc["id"]]), now, now))
        return self.get(lid)

    # ------------------------------------------------------------------ reading
    def row(self, lid: str) -> dict[str, Any]:
        r = self.svc.db.one("SELECT * FROM letters WHERE id = ?", (lid,))
        if r is None:
            raise KafkaError("not_found", f"No letter {lid}.", "List them with letters_list.")
        data = dict(r)
        for key, empty in (("reasons", "[]"), ("attachments", "[]"), ("result", "{}")):
            data[key] = json.loads(data[key] or empty)
        return data

    def get(self, lid: str) -> dict[str, Any]:
        r = self.row(lid)
        at = 1 if self.svc.setting("ui.language") == "en" else 0
        docs = [d for d in (self.store.find_document(x) for x in r["attachments"]) if d]
        me = self.sender()
        day = parse_iso(r["date"])
        gaps = missing(r["to_name"], r["subject"], r["body"]) + ([] if me["name"] else ["tu nombre" if not at else "your name"])
        t = self.store.find_deadline(r["deadline_id"]) if r["deadline_id"] else None
        return {**{k: r[k] for k in ("id", "doc_id", "deadline_id", "kind", "state", "sent_on", "channel", "created_ts", "updated_ts", "reasons", *EDITABLE)},
                "kind_label": KINDS[r["kind"]][at], "channel_label": CHANNELS[r["channel"]][at] if r["channel"] else "",
                "place_date": ", ".join(x for x in (r["place"], long_day(day)) if x), "sender": me, "missing": gaps,
                "attachments": [{"id": d["id"], "title": d["title"].replace(" · ", ", "), "pages": d.get("pages") or 0} for d in docs],
                "offered": [{"reason": x, "label": REASONS[x][at], "on": x in r["reasons"]} for x in KINDS[r["kind"]][3]],
                "due": t["date"] if t and t["state"] == M.OPEN else None, "result": {k: r["result"].get(k) for k in ("filed", "reply", "proof")}}

    def list(self, *, state: str = "", doc_id: str = "", limit: int = 200) -> list[dict[str, Any]]:
        sql, params = "SELECT id FROM letters WHERE 1=1", []
        for name, value in (("state", state), ("doc_id", doc_id)):
            if value:
                sql += f" AND {name} = ?"
                params.append(value)
        rows = self.svc.db.query(sql + " ORDER BY state = 'sent', updated_ts DESC LIMIT ?", [*params, limit])
        out = [self.get(r["id"]) for r in rows]
        return [{k: x[k] for k in ("id", "doc_id", "deadline_id", "kind", "kind_label", "subject", "to_name", "state", "date", "due", "sent_on", "channel_label", "missing", "updated_ts")} for x in out]

    def count_drafts(self) -> int:
        return int(self.svc.db.one("SELECT COUNT(*) FROM letters WHERE state = 'draft'")[0])

    # ------------------------------------------------------------------ writing
    def update(self, lid: str, values: dict[str, Any]) -> dict[str, Any]:
        r = self.row(lid)
        if r["state"] == "sent":
            raise KafkaError("invalid", "The letter is marked as sent.", "Take it back first (letter_reopen).")
        fields = {k: str(values[k]) for k in EDITABLE if values.get(k) is not None}
        if "date" in fields and parse_iso(fields["date"]) is None:
            raise KafkaError("invalid", "date must be YYYY-MM-DD.")
        if values.get("reasons") is not None:
            body, wanted = fields.get("body", r["body"]), [x for x in values["reasons"] if x in KINDS[r["kind"]][3]]
            for name in r["reasons"]:
                if name not in wanted:                      # only the untouched paragraph goes: what somebody rewrote is theirs
                    body = body.replace(f"\n\n{REASONS[name][2]}", "").replace(f"{REASONS[name][2]}\n\n", "")
            for name in wanted:
                if name not in r["reasons"]:
                    head, _, tail = body.rpartition("\n\n")
                    body = "\n\n".join(x for x in (head, REASONS[name][2], tail) if x)
            fields.update(body=body, reasons=json.dumps(wanted))
        if values.get("attachments") is not None:
            ids = list(dict.fromkeys(values["attachments"]))[:20]
            for did in ids:
                self.store.document(did)
            fields["attachments"] = json.dumps(ids)
        if fields:
            sets = ", ".join(f"{k} = ?" for k in fields)
            self.svc.db.execute(f"UPDATE letters SET {sets}, updated_ts = ? WHERE id = ?", [*fields.values(), self.svc.clock(), lid])
        return self.get(lid)

    def delete(self, lid: str) -> None:
        self.row(lid)
        self.svc.db.execute("DELETE FROM letters WHERE id = ?", (lid,))

    # ------------------------------------------------------------------ files
    def pdf(self, lid: str, *, attachments: bool = False) -> bytes:
        letter = self.get(lid)
        data = letterdoc.pdf(letter)
        if not attachments or not letter["attachments"]:
            return data
        import io

        from pypdf import PdfWriter
        out = PdfWriter()
        out.append(io.BytesIO(data))
        for item in letter["attachments"]:
            doc = self.store.document(item["id"])
            path = self._as_pdf(doc)
            if path is not None:
                out.append(str(path))
        buf = io.BytesIO()
        out.write(buf)
        return buf.getvalue()

    def _as_pdf(self, doc: dict[str, Any]) -> Any:
        from . import readers
        ext = (doc.get("file_ext") or "").lower()
        if not doc.get("file_sha"):
            return None
        if ext == "pdf":
            return self.svc.files.path_of(doc["file_sha"], ext)
        if ext in readers.IMAGE_EXT:
            from .family_materials import image_pdf
            return image_pdf(self.svc, doc)
        return None

    def name(self, letter: dict[str, Any]) -> str:
        return re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", letter["subject"]).strip()[:90] or "Escrito"

    def export(self, lid: str, *, format: str = "pdf", attachments: bool = False) -> dict[str, Any]:
        letter = self.get(lid)
        folder = self.svc.config.data_dir / "letters"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{self.name(letter)}.{format}"
        path.write_bytes(letterdoc.docx(letter) if format == "docx" else self.pdf(lid, attachments=attachments))
        return {"path": str(path), "missing": letter["missing"]}

    # ------------------------------------------------------------------ sent, and back
    def sent(self, lid: str, *, on: str = "", channel: str = "registry", proof: str = "") -> dict[str, Any]:
        r = self.row(lid)
        if r["state"] == "sent":
            return self.get(lid)
        engine, store = self.svc.engine, self.store
        if channel not in CHANNELS:
            raise KafkaError("invalid", f"channel must be one of {', '.join(CHANNELS)}.")
        day = parse_iso(on) or engine.today()
        letter = self.get(lid)
        if letter["missing"]:
            raise KafkaError("invalid", f"The letter still has gaps: {', '.join(letter['missing'])}.", "Fill them in first.")
        if proof:
            store.document(proof)
        data = letterdoc.pdf(letter)
        text = "\n".join(line for line, _, _ in letterdoc.layout(letter))
        with self.svc.db.transaction():
            sha = sha256_of(data)
            self.svc.files.put(data, "pdf", sha)
            made = store.document_by_sha(sha) or store.create_document(
                title=f"Escrito: {letter['subject']}"[:160], kind=M.OTHER, issuer=letter["to_name"][:120], ref=(store.document(r["doc_id"])["ref"] if r["doc_id"] else ""),
                issue_date=day.isoformat(), file_sha=sha, file_ext="pdf", file_name=f"{self.name(letter)}.pdf", mime="application/pdf", size=len(data),
                pages=data.count(b"/Type /Page "), source="manual", source_ref=f"letter:{lid}", state=M.OK, tags=["escrito"], confidence=100,
                facts={"notes": [], "edited": ["title", "kind", "issuer", "issue_date"], "title_given": True})
            store.set_pages(made["id"], made["title"], made["issuer"], [text])
            closed = []
            t = store.find_deadline(r["deadline_id"]) if r["deadline_id"] else None
            if t and t["state"] == M.OPEN:
                closed.append({k: t[k] for k in ("id", "state", "date", "recurring", "done_ts")})
                engine.add_deadline_proof(handoffs.DeadlineProof(deadline=t["id"], doc=proof or made["id"], occurrence=t["date"]))
                store.update_deadline(t["id"], state=M.DONE, done_ts=self.svc.clock(), recurring="none")
            if r["kind"] in ("no_renewal", "cancel", "rent_end") and r["doc_id"]:   # nothing left to renew
                for other in store.deadlines(doc_id=r["doc_id"], states=[M.OPEN], limit=50):
                    if other["kind"] in (M.RENEWAL, M.CANCEL_BY):
                        closed.append({k: other[k] for k in ("id", "state", "date", "recurring", "done_ts")})
                        store.update_deadline(other["id"], state=M.DISMISSED, done_ts=self.svc.clock())
            reply = engine.add_deadline(title=f"Respuesta a: {letter['subject']}", date_=(day + timedelta(days=KINDS[r["kind"]][2])).isoformat(), doc_id=made["id"], kind=M.CUSTOM)
            result = {"filed": made["id"], "reply": reply["id"], "proof": proof or None, "closed": closed}
            self.svc.db.execute("UPDATE letters SET state = 'sent', sent_on = ?, channel = ?, result = ?, updated_ts = ? WHERE id = ?",
                                (day.isoformat(), channel, json.dumps(result), self.svc.clock(), lid))
        return self.get(lid)

    def reopen(self, lid: str) -> dict[str, Any]:
        """Back to a draft: the filed copy and the deadline for the answer go, the deadlines it closed return as they were."""
        r = self.row(lid)
        if r["state"] != "sent":
            return self.get(lid)
        store = self.store
        with self.svc.db.transaction():
            for old in r["result"].get("closed") or []:
                if store.find_deadline(old["id"]):
                    store.update_deadline(old["id"], **{k: v for k, v in old.items() if k != "id"})
            reply, filed = r["result"].get("reply"), r["result"].get("filed")
            if reply and store.find_deadline(reply):
                store.delete_deadline(reply)
            if filed and (store.find_document(filed) or {}).get("source_ref") == f"letter:{lid}":
                self.svc.engine.delete_document(filed)          # with its file, unless another paper is the same one
            self.svc.db.execute("UPDATE letters SET state = 'draft', sent_on = NULL, channel = '', result = '{}', updated_ts = ? WHERE id = ?", (self.svc.clock(), lid))
        return self.get(lid)


def _month_before(day: date) -> date:
    from .hoard_link.dates import add_months
    return add_months(day, -1)
