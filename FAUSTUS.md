# Kafka's Hoard

## App Dock

When opened beside a Faustus chat, this page registers `kafka_open`, `kafka_filter`, `kafka_view` through `window.HoardApp`. These tools resolve records by id or unique name, apply the app's filters and switch sections. Ambiguous names return candidates. The current section, open document and visible document filters are reported. Document lookup and navigation use the existing UI APIs.

`dock/changed` refreshes the mounted views without a page reload. Existing pending form fields are retained by the app's refresh handlers. The standalone interface continues to use its normal routes and controls. The Dock tools are exposed through the host's `app_view` and `app_act`; the existing backend tool catalogue is unchanged.

## Direcciones de la familia

| Elemento | Dirección | Herramienta MCP que lee el elemento |
| --- | --- | --- |
| Documento | `hoard://kafka/document/<id>` o `hoard://kafka/document/<id>#page:N` | `doc_get` |
| Serie | `hoard://kafka/series/<id>` | `price_history` |
| Plazo | `hoard://kafka/deadline/<id>` | `deadline_get` |
| Expediente | `hoard://kafka/dossier/<id>` | `kafka_dossier_status` |
| Escrito | `hoard://kafka/letter/<id>` | `letter_get` |

Los patrones de `x-family.open` en el manifiesto resuelven esas direcciones a los detalles de Kafka. Quien llega desde la familia ve el elemento enfocado y marcado durante cuatro segundos. Un localizador de página abre y marca la vista previa. Los enlaces en texto de solo lectura y en «Relacionado en la familia» usan `/api/family/open`.

## Escritos

`letter_prepare` compone el escrito que pide un plazo o un papel (no renovar, baja, alquiler, alegaciones, reposición, garantía, desistimiento, reclamación). `missing` dice lo que Kafka no sabe: pregúntaselo a la persona, no lo inventes. Para mejorar el texto usa una propuesta sobre `hoard://kafka/letter/<id>` (`subject`, `to_name`, `to_address`, `place`, `date`, `body`). `letter_sent` solo apunta que ha salido; enviar es cosa de la persona. Todo se deshace con `letter_reopen`.

## Relacionado en la familia

`GET /api/family/related` toma la dirección del documento y busca su título guardado. La consulta retira referencias, campos identificativos y datos con formato reconocible. El ámbito se fija en la esfera personal y excluye Kafka. Los documentos archivados, los etiquetados como privados y las direcciones sin un documento existente se omiten. `GET /api/family/related.js` sirve el componente compartido. El panel espera hasta cuatro segundos y ofrece reintentar si la memoria no puede responder.

## Memoria central

`doc_locate(doc, query)` localiza cada aparición literal de una frase o importe en el texto archivado, sin distinguir mayúsculas ni espacios repetidos. `page` limita la consulta a una página, empezando en 1. Usa `next_offset` como `offset` para continuar. Cada resultado indica página, ordinal, cita, contexto y posiciones de inicio y fin dentro del contexto. En PDF, `boxes` contiene recuadros normalizados [izquierda, arriba, derecha, abajo] sobre la página completa, con origen arriba a la izquierda. `rotation` indica la orientación en grados en sentido horario. Si la capa de texto y la lectura guardada difieren o no hay geometría comprobable, `boxes` queda vacío. La herramienta enmascara identificadores antes de extraer el contexto y devuelve coordenadas sin imágenes. Para comprobar un campo usa la evidencia y la página de `doc_get`. Una corrección manual puede diferir de la cifra impresa.

`doc_search` usa `knowledge.backend`. En `local` responde el índice local. En `shadow` se sirve la respuesta local y se compara en segundo plano. En `mopple` la memoria puede ordenar los resultados en los modos `strict` o `semantic`. Se sirve la respuesta local si se agota el plazo, se saturan las consultas remotas o falla la memoria. `kafka_status` y `GET /api/health` exponen el resumen bajo `knowledge`.
