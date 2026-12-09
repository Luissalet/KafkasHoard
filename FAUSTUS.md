# Kafka's Hoard

## App Dock

When opened beside a Faustus chat, this page registers `kafka_open`, `kafka_filter`, `kafka_view` through `window.HoardApp`. These tools resolve records by id or unique name, apply the app's filters and switch sections. Ambiguous names return candidates. The current section, open document and visible document filters are reported. Document lookup and navigation use the existing UI APIs.

`dock/changed` refreshes the mounted views without a page reload. Existing pending form fields are retained by the app's refresh handlers. The standalone interface continues to use its normal routes and controls. The Dock tools are exposed through the host's `app_view` and `app_act`; the existing backend tool catalogue is unchanged.

## Related across the family

The document detail (`client/src/pages/Detalle.jsx`, after the "same series" section) mounts the shared `<hoard-related>` element through `client/src/components/FamilyRelated.jsx` with only `uri="hoard://kafka/document/<id>"`, the title and the interface language. `kafka_hoard/family_related.py` installs the shared routes (`fam_related.install_fastapi`, scope `{sphere: "personal"}`, Kafka excluded) and puts Kafka's own `GET /api/family/related` in front of them: the question comes from the stored record (title, issuer, kind label, item; at most 160 characters of text), and the page's `text`, `title` (for a known document) and `scope` are ignored. An unknown URI asks with the page title alone (120 characters). Tests: `tests/test_family_related.py`.

## Open by URI

`faustus-plugin.json` → `x-family.open` maps `hoard://kafka/document/<id>` to `/#/documentos/<id>` and, with a `page:N` locator, to `?p=N` (`Detalle.jsx` shows that page of the preview). `hoard://kafka/series/*` has no page: the importer only writes it as an edge target, never as an item. Tests: `tests/test_open_uri.py` (runs the Hub's own resolver when the Hub repo sits next to this one).
