# Kafka's Hoard

Archivo local de facturas, contratos, pólizas de seguros, recibos y cartas oficiales, con extracción de importes y fechas, plazos y avisos.

[English version](README.md)

## Qué es

Kafka's Hoard lee facturas, contratos, pólizas de seguros, recibos, garantías, cartas de Hacienda, Tráfico o el ayuntamiento, multas, informes de la ITV y documentos de identidad. Identifica emisores, importes y fechas con su función, convierte las fechas y periodos compatibles en plazos con calendarios de días hábiles españoles cuando corresponde, envía avisos y reúne respuestas con citas a los documentos de origen.

Es una app de la familia Hoard. Se ejecuta en local, guarda sus datos en `data/` por defecto, funciona por sí sola en el navegador y un asistente puede manejarla por MCP.

## Qué hace

**Una sola pantalla**
- Papeles y plazos comparten una lista: el lateral los reparte por vencimiento, tipo, etiqueta, estado y búsqueda guardada, con cuántos hay de cada uno. Se abre con la primera fila elegida, y al lado están sus datos, el papel, su historial, la ley en la que se apoya y sus enlaces con otras apps. Las cabeceras ordenan; el buscador filtra los plazos mientras escribes y busca dentro del texto de los papeles.
- Los datos se corrigen en su sitio. **Por qué esa fecha** está siempre a la vista, a un clic del pasaje en la página. Lo que dejas a medias sigue ahí al moverte por la lista, y marcar, aplazar, archivar o descartar se deshace desde el aviso, la barra o Ctrl Z.
- Elige varios con Ctrl, Mayús o **Elegir varios** para unirlos en un PDF, comparar dos, añadirlos a un expediente, enviar los originales, publicarlos, archivarlos o eliminarlos.
- Espacio enseña en grande la fila elegida, Ctrl K hace algo con ella (convertirla, marcarla pagada, aplazarla, preguntar a Faustus) o encuentra cualquier papel, y las filas se arrastran a la bandeja de la familia. Intro abre el papel y Supr lo elimina.
- Oscuro y claro, y en el móvil las secciones quedan abajo.

**Lectura de documentos**
- Arrastra archivos a la página, déjalos en una carpeta vigilada (`data/inbox` por defecto) o conecta la pasarela de correo del hub o una cuenta de correo configurada en Faustus. Kafka archiva los PDF y las imágenes pertinentes y puede archivar el cuerpo del mensaje si no hay un adjunto adecuado. El origen del correo se encarga de la contraseña de la cuenta.
- Entre los formatos admitidos están PDF (con OCR para páginas escaneadas si hay un motor disponible), imágenes (PNG, JPEG, WebP, HEIC, TIFF, BMP, GIF), `.eml`, `.docx`, `.pptx` (una página por diapositiva, con notas del ponente), HTML y texto plano. Los originales se guardan una sola vez por SHA-256.
- Las reglas clasifican documentos sin modelo (factura, recibo, factura de suministro, contrato, seguro, garantía, impuesto, notificación oficial, multa, vehículo/ITV, identidad, suscripción, nómina, banco, manual de instrucciones). Extraen el emisor, la referencia, el importe, el periodo de facturación y las fechas reconocidas con su función, como emisión, vencimiento, renovación, efecto, compra, entrega, caducidad, notificación, próxima ITV o fin de permanencia. Los datos extraídos pueden incluir la cita y su página.
- En **Por revisar** puedes comprobar los documentos pendientes y los correos que podrían ser documentación. Al volver a leer un documento, Kafka conserva las correcciones a los campos extraídos. También conserva el título, la fecha, los días de antelación de los avisos y la recurrencia de los plazos editados.
- El primer escaneo del correo y los archivos antiguos se archivan sin avisos y sus plazos pasados se crean como hechos, de modo que solo oyes hablar de lo que aún está por venir.

**Plazos y recordatorios**
- Vencimientos de pago, renovaciones, último día para cancelar una renovación, fin de garantía de lo que dura (tres años por defecto, con posibilidad de cambiarlo; una comida, la gasolina o una entrada no la llevan), fin de permanencia, plazos de multas de tráfico (20 días naturales por defecto), plazos de respuesta administrativa, caducidad del documento de identidad y próxima ITV. Cada uno muestra la regla de la que sale su fecha y la cita cuando la hay. Véase [docs/RULES.md](docs/RULES.md).
- Los días que un papel trae para algo: la firma de un contrato de alquiler con su fianza, la entrega de llaves, el fin del contrato y el alquiler de cada mes, una junta o una cita con su hora, el día y la hora de un billete, una entrada o una reserva. También el último día para pagar un impuesto, devolver un libro, recoger un paquete, contestar una invitación, inscribirse, usar un vale o devolver una compra. Un DNI o un pasaporte fotografiado dice de quién es y cuándo caduca.
- Los días de antelación se ajustan por tipo de plazo. En cada ejecución se envía como máximo un aviso por plazo. El aviso de vencimiento se envía una vez, hasta 14 días después. Las horas de silencio son de 23:00 a 07:00 por defecto y pueden dejar pasar los avisos urgentes.
- Canales: aviso de Windows, el hub de la familia Hoard, ntfy, Telegram y correo. Los plazos recurrentes pasan a la siguiente ocurrencia al marcarlos como hechos.
- Los calendarios de días hábiles cubren los festivos nacionales y las comunidades de Madrid, Cataluña, Andalucía, Valencia, Galicia y País Vasco, más los festivos extra que añadas.
- Otras apps de la familia (por ejemplo, mantenimiento del hogar) envían sus plazos con un origen y una clave externa; reenviar actualiza en lugar de duplicar, y lo que cambias o descartas aquí prevalece.
- Abrir por URI: el manifiesto declara `x-family.open`, así que el hub abre `hoard://kafka/document/<id>` en la página del documento y un pasaje con el localizador `page:N` en esa página (`#/documentos/<id>?p=N`).

**Escritos**
- El plazo que se cumple escribiendo trae su escrito: no renovar una póliza, dar de baja un contrato, no renovar el alquiler, alegaciones a una multa, recurso de reposición, reclamación en garantía, devolución de una compra o una reclamación. Kafka lo compone con los datos del papel y el artículo que lo ampara, con textos fijos y sin modelo, y deja entre corchetes lo que solo sabes tú.
- Se escribe sobre su hoja: marca los motivos, rellena los huecos, adjunta papeles. Se guarda solo y se descarga en Word, en PDF o en un único PDF con los adjuntos detrás. Tu nombre y tu dirección salen de Ajustes; la primera vez Kafka propone los que aparecen en la mayoría de tus papeles.
- **Marcar enviado** archiva una copia, cierra el plazo con ella (o con el justificante) como prueba, descarta la renovación que ya no toca y abre un plazo para la respuesta. Se puede deshacer entero. Kafka no envía nada por su cuenta. Un asistente puede proponer cambios en el texto, palabra a palabra.

**Series, garantías y búsqueda**
- Los documentos pueden formar series por emisor y referencia estable, o por emisor y tipo cuando son documentos recurrentes compatibles sin referencia. Los seguros y las suscripciones pueden generar un aviso si el precio sube un 5 % o más (configurable). Los avisos de facturas de suministros se pueden activar en Ajustes.
- La búsqueda de texto completo (SQLite FTS5, sin acentos) sobre el texto guardado de las páginas devuelve fragmentos con documento y página y se puede limitar a ciertos documentos. `warranty_check` lista las garantías vigentes y cuándo terminan.
- En la ficha, **Buscar en el documento** recorre cada aparición de una frase o importe. La línea bajo el importe y **Ver en la página** junto a cada dato leído llevan a la cita de origen. Cuando la capa de texto del PDF coincide con el archivo, la vista muestra el recorte orientado y resalta su posición en la página completa. Al corregir un importe, la cita conserva la cifra que figura en el original. Si la posición no se puede comprobar, se muestra el texto con su página.
- Los manuales de instrucciones se guardan y se pueden buscar, y nunca crean un plazo.
- Comparar dos versiones archivadas de un documento con citas a ambos ([docs/DOCUMENT_COMPARE.md](docs/DOCUMENT_COMPARE.md)).
- Los expedientes reúnen pasajes citados (`[d_id · p. N · l. M]`), fechas, importes, duraciones, porcentajes y obligaciones de documentos archivados mediante reglas fijas. Muestran las posiciones enfrentadas y señalan las fuentes que se han modificado o eliminado. La comparación de requisitos alinea las cláusulas de dos documentos. Véase [docs/DOSSIER.md](docs/DOSSIER.md).

**Enlaces con otras apps**
- Las facturas y recibos con importe y fecha se cotejan con el libro de cuentas; cuando exactamente un movimiento puntúa 0,8 o más se enlaza, y puedes elegir uno a mano si ninguno está claro.
- Se pueden importar como plazos las tareas con fecha que tienes asignadas o que figuran sin responsable en actas de reuniones. El seguimiento de envíos puede añadir plazos de garantía de las compras entregadas que cumplen los requisitos.
- Prepara una carpeta o ZIP de la renta del año natural con los documentos pertinentes, un índice, un CSV, el resumen del libro de cuentas si está disponible y la lista de certificados que faltan.

**Expedientes, citas y justificantes**
- Un expediente se prepara vacío o desde documentos seleccionados y reúne fuentes, citas de la familia, plazos y justificantes. Se descarga como ZIP con índice de pasajes citados, originales, texto por página, calendario de plazos abiertos y manifiesto, o se guarda en un proyecto de Atlas.
- **Comparar documentos** muestra lo añadido, eliminado o modificado entre dos documentos o versiones, con intervalos de páginas propios para cada una. Un pasaje comparado se convierte en cita o en plazo.
- **Compromisos de reuniones**: Talos envía cada compromiso firme de su acta con `agenda_put_milestone`. Queda un plazo por compromiso, identificado por la dirección y la clave de origen, llegue por ese envío o por `deadlines_from_minutes`; una petición repetida devuelve el recibo guardado y una fecha corregida mueve el mismo plazo. El plazo abre el punto exacto del acta. Si lo mueves, cierras o reabres aquí, Kafka avisa a Talos, que actualiza el acta y la cita de People (`origin_sync` en la respuesta de `deadline_update`); si Talos está cerrado, el cambio espera y se reintenta cada minuto. Un responsable corregido llega al título salvo que hayas renombrado el plazo. Cada versión del acta se archiva en el expediente de la reunión con sus citas, se puede comparar con la anterior y no crea plazos por su cuenta. Las direcciones de la familia (`hoard://…`) nunca se ocultan en lo que lee el asistente.
- Los plazos nacen de actas, citas o a mano. Una corrección conserva el plazo original. Un justificante acredita un vencimiento, enlaza su página exacta y completa la ocurrencia, también en plazos recurrentes.
- Envíos a la familia con historial filtrable y ficha enlazable: originales a proyectos, citas al cuaderno de estudio o a una candidatura y páginas a la memoria central. Los envíos interrumpidos se reanudan desde **Envíos pendientes**.
- **Buscar en la memoria** filtra por aplicación y tipo, muestra fechas, ordena por relevancia o recencia y guarda búsquedas con nombre y enlace. Detalle en [docs/ENTREGAS.md](docs/ENTREGAS.md).

**Leyes (legislación española en local)**
- Kafka guarda en `data/legal/legalize-es` la legislación consolidada del BOE en Markdown con su historial (un clon sin textos de unos 170 MB: cada texto se descarga la primera vez que se lee y se queda en local; `KAFKA_LAW_REPO` apunta a otra copia). La primera vez se descarga desde **Leyes** o con `kafka_law_sync`; después busca reformas nuevas cada día (`law.auto_sync`).
- Busca una norma por número («Ley 39/2015», «RDL 6/2015», «Orden HFP/417/2017»), por alias (lpac, lau, lcs, código civil, ley de tráfico) o por palabras del título, y lee un artículo **tal como estaba en vigor en una fecha**, con la reforma que fijó esa redacción, el enlace al BOE y un aviso si hoy dice otra cosa. **Historial** enseña cada versión del artículo.
- **Base legal** en el detalle de un papel: las normas en que se apoyan sus plazos (pronto pago y alegaciones de multas, recursos, oposición a la prórroga del seguro, garantía, pagos tributarios, prórroga del alquiler) y las que nombra su texto, congeladas en la fecha del papel. Se pueden añadir o quitar a mano.
- Cuando una reforma cambia un artículo citado por un papel no archivado, Kafka lo marca y avisa una vez (`kafka_law_changes`). Es texto consolidado informativo, no asesoramiento jurídico.

**Taller**
- Une PDF, divide por página, rangos o cada N páginas, extrae, elimina, gira o reordena páginas, comprime (Ghostscript si está instalado o el compresor incluido, con un tamaño objetivo opcional), pone o quita contraseñas (AES-256 al cifrar), estampa una marca de agua de texto, consulta y edita metadatos, convierte fotos o documentos de Word, ODT y RTF a PDF y convierte páginas de PDF en imágenes. El taller también comprime PNG, JPEG y WebP hasta un tamaño objetivo y exporta Markdown estructurado y tablas (XLSX o CSV) a partir de PDF o imágenes, con OCR para los escaneos.
- El taller básico funciona con las dependencias de Python. Compila el motor PDF nativo opcional de Kafka con `python scripts/build_pdf_engine.py` (requiere Rust) para editar párrafos, encadenar cambios en PDF y consultar o descargar revisiones guardadas. Su catálogo para agentes también incluye marcadores, formularios, anotaciones, firmas, supresión de contenido y accesibilidad. Véanse las operaciones en [docs/API.md](docs/API.md).
- Las tarjetas de resultados del taller muestran los tamaños de entrada y salida cuando están disponibles ambos. Se pueden descargar los archivos resultantes y archivar en Kafka los PDF del taller básico. Las operaciones generan archivos nuevos y conservan intactos los originales.

**Lectura de documentos para la familia**
- Otras apps llaman a Kafka a través del hub para leer documentos y pasan rutas locales: `doc_extract` (por ejemplo, PDF, imágenes, documentos de procesador de textos, presentaciones, correo, HTML, texto, hojas de cálculo y archivos comprimidos compatibles), `ocr_image`, `ocr_file`, `ocr_pdf`, `ocr_engine`, `ocr_status`, `ocr_tables` y `doc_structure`. `ocr_status` permite consultar el progreso de un trabajo de OCR.
- Los motores de OCR incluyen `indra`, `winocr`, `rapidocr`, `light-ocr` y `tesseract`. En Ajustes, `auto` prueba Indra primero, `indra` lo elige como preferente y `current` usa los otros motores. Si Indra falla en una imagen, Kafka puede probar con los otros motores para esa imagen. Los escaneos sin texto legible pasan a revisión si el OCR no está disponible.

**Privacidad**
- Los números de DNI, NIE, IBAN, tarjeta y teléfono español que se reconocen se enmascaran por defecto en los resultados para asistentes. Las herramientas que admiten `reveal=true` pueden devolver el texto original. La interfaz local muestra los valores sin enmascarar.

## Pantallas

En español o en inglés, oscuro o claro.

- **Papeles**. La lista de plazos y papeles con sus filtros, el detalle al lado, lo que está por revisar (papeles y correos dudosos) y las novedades desde la última visita. Con un papel abierto, la hoja ocupa el centro.
- **Escritos**. Los borradores y los enviados, y cada uno sobre su hoja con los motivos, el encabezado y los adjuntos al lado.
- **Taller**. Las operaciones a la izquierda, los papeles y los resultados en el centro, y a la derecha lo elegido, sus opciones y el botón que las aplica. También el editor de PDF y la carpeta de la renta.
- **Expedientes**. Crear, actualizar y eliminar expedientes, revisar los resultados citados y comparar requisitos entre documentos.
- **Leyes**. Descargar y actualizar la legislación, buscar una norma, leer un artículo vigente en una fecha y su historial, y ver qué artículos citados por papeles abiertos han cambiado.
- **Ajustes**. Carpetas del taller y vigiladas, origen del correo, comunidad del calendario, días de antelación, ruta de avisos y pruebas de canales, ajustes de motor, dispositivo y procesos de OCR, estado del modelo, idioma, actividad reciente y pausa del planificador.

## Cómo se ejecuta

Requiere Python 3.11 o posterior. Para recompilar la interfaz hace falta Node 22.13 o posterior. La lectura automática de correo requiere una pasarela de correo del hub configurada o una cuenta de Faustus en la instalación configurada.

Windows:

```powershell
git clone https://github.com/Luissalet/KafkasHoard.git
cd KafkasHoard
python -m venv venv
venv\Scripts\python -m pip install .
venv\Scripts\python -m kafka_hoard   # http://127.0.0.1:5200
```

Linux y macOS:

```sh
git clone https://github.com/Luissalet/KafkasHoard.git
cd KafkasHoard
python3 -m venv venv
venv/bin/python -m pip install .
venv/bin/python -m kafka_hoard   # http://127.0.0.1:5200
```

La interfaz ya está compilada en `kafka_hoard/static`. Para recompilarla, ejecuta `npm ci --include=dev` y `npm run build`. En Windows puedes abrir el navegador con `python scripts/launch.py` o pasando `--browser` a `python -m kafka_hoard`. En otros sistemas, `scripts/launch.py` muestra la dirección. El módulo también admite `--port`, `--data-dir`, `--host` y `--no-browser`. `pip install ".[ocr]"` añade los motores de OCR del paquete. `requirements.txt` incluye las versiones fijadas para desarrollo, con OCR y pytest.

| Variable | Para qué sirve |
| --- | --- |
| `KAFKA_PORT` | Puerto (por defecto `5200`). |
| `PORT_STRICT=1` | No pasar a otro puerto. |
| `KAFKA_DATA_DIR` | Carpeta de datos (por defecto `data/` en la raíz del proyecto). |
| `KAFKA_ALLOWED_HOSTS` | Nombres de host extra aceptados tras un túnel. |
| `KAFKA_SCHEDULER=0` | Desactiva las lecturas, los recordatorios y el mantenimiento programados. |
| `KAFKA_OFFLINE=1` | Desactiva las lecturas de correo programadas, las llamadas del motor de plazos a otras apps y el envío por el servicio de avisos del hub. Las lecturas manuales usan la cuenta configurada en Faustus. Los demás canales de avisos configurados pueden seguir enviando. |
| `KAFKA_OCR=0`, `KAFKA_OCR_BACKEND`, `KAFKA_OCR_LANG` | Desactiva el OCR, elige el motor inicial (`auto` por defecto) o fija su idioma por defecto (`es`). El ajuste guardado del motor prevalece sobre la variable. |
| `KAFKA_OCR_DEVICE`, `KAFKA_OCR_GPU`, `KAFKA_OCR_THREADS`, `KAFKA_OCR_WORKERS` | Configura el dispositivo, el índice de GPU, los hilos y los procesos de Indra para PDF. Prevalecen los ajustes guardados de dispositivo y procesos. |
| `KAFKA_TELEGRAM_TOKEN`, `KAFKA_TELEGRAM_CHAT_ID`, `KAFKA_NTFY_TOPIC`, `KAFKA_NTFY_TOKEN`, `KAFKA_SMTP_*`, `KAFKA_FAUSTUS_DIR` | Ajustes de avisos y carpeta opcional de Faustus. Se pueden configurar en el entorno, en `.env` (véase `.env.example`) o en Ajustes. |
| `KAFKA_LAW_REPO` | Copia local del corpus legal (por defecto `data/legal/legalize-es`). |
| `KAFKA_URL`, `KAFKA_TOKEN_FILE`, `KAFKA_TOKEN`, `KAFKA_BRIDGE_AUTOSTART=0` | Para el puente MCP: indicar una URL local, usar otro fichero o pasar el token de acceso directamente, o desactivar el arranque automático. |

Configura las variables del proceso y del puente en el entorno. El fichero `.env` se usa para los ajustes de avisos y correo.
Las preferencias de la aplicación se guardan en `kafka.db` dentro de la carpeta de datos. El hub puede listar, arrancar y parar Kafka bajo demanda.

## Conexión con Faustus y la familia Hoard

- **MCP**. `mcp_server.py` es el puente por stdio `kafka-hoard`. Reenvía llamadas a la app local con un token de acceso (por defecto el fichero `mcp-token` de la carpeta de datos). Puede arrancar la app bajo demanda si está habilitado el arranque automático. `faustus-plugin.json` declara la app, `GET /api/health` y el puente. Consulta [docs/API.md](docs/API.md) para ver los argumentos y `GET /api/agent/tools` para el catálogo servido.
- **Grupos de herramientas**

| Área | Herramientas |
| --- | --- |
| Resumen | `kafka_overview`, `kafka_status` |
| Plazos | `deadlines_list`, `deadline_get`, `deadline_add`, `deadlines_import`, `deadlines_from_minutes`, `agenda_put_milestone`, `deadline_update`, `deadline_update_by_key`, `deadline_explain`, `deadline_delete` |
| Documentos | `docs_list`, `doc_get`, `doc_search`, `doc_locate`, `doc_add_file`, `doc_add_text`, `doc_update`, `doc_reprocess`, `doc_delete`, `doc_compare`, `extract_preview`, `document_link_tx` |
| Escritos | `letter_options`, `letter_prepare`, `letters_list`, `letter_get`, `letter_update`, `letter_export`, `letter_sent`, `letter_reopen`, `letter_delete` |
| Dosieres | `kafka_dossier`, `kafka_dossier_status`, `kafka_dossier_refresh`, `kafka_dossier_delete`, `kafka_requirements_diff` |
| Leyes | `kafka_law_status`, `kafka_law_sync`, `kafka_law_find`, `kafka_law_article`, `kafka_law_history`, `kafka_law_cite`, `kafka_law_uncite`, `kafka_law_changes` |
| Series y garantías | `series_list`, `price_history`, `warranty_check`, `phileas_sync` |
| Correo y carpetas | `mail_scan`, `mail_list`, `mail_accept`, `mail_ignore`, `mail_status`, `folders_list`, `folder_add`, `folder_remove`, `folder_scan` |
| Avisos y ajustes | `notifications_list`, `notify_status`, `notify_test`, `telegram_find_chat_id`, `settings_set`, `secret_set`, `scheduler_status`, `runs_list`, `housekeeping_run` |
| Taller | Operaciones `pdf_*`, entre ellas `pdf_text_paragraphs`, `pdf_workflow`, `pdf_artifacts`, `pdf_catalog` y `pdf_engine_status` para el motor nativo, además de `images_compress` y `tax_pack` |
| Lectura y OCR | `doc_extract`, `ocr_image`, `ocr_file`, `ocr_engine`, `ocr_pdf`, `ocr_status`, `ocr_tables`, `pdf_to_markdown`, `pdf_tables`, `doc_structure` |

- **Registro y deshacer**. Las herramientas que escriben por la API de agentes requieren un `reason` de 3 a 300 caracteres. El registro de la carpeta de datos (`agent_journal.jsonl`) se consulta con `GET /api/agent/journal`. Usa `POST /api/agent/undo` para simular o deshacer una sesión. La respuesta identifica las operaciones que no tienen deshacer y los conflictos con cambios posteriores. Para emitir un token con perfil (`read_only`, `drafts`, `all`), ejecuta `python -m kafka_hoard.hoard_link.tokens mint --app-data-dir data --agent AGENT --profile PROFILE` con la carpeta de datos de la app.
- **Hub**. Avisos con respaldo en los canales propios de la app, pasarela de correo y agenda familiar (`GET /api/family/agenda`). Entre los eventos están `kafka.document.archived`, `kafka.document.added`, `kafka.warranty.created`, `kafka.deadline.created`, `kafka.deadline.soon`, `kafka.deadline.overdue` y `kafka.price.change`. Otras apps llegan a Kafka con `POST /api/apps/kafka/call` en el hub.
- **Relacionado en la familia**. La pestaña **Familia** de un papel muestra elementos relacionados. Kafka consulta la memoria central con el título guardado, tras retirar referencias y campos identificativos. El servidor fija la esfera personal y excluye Kafka. Los documentos archivados o con la etiqueta «privado» se omiten. El panel distingue una respuesta lenta, una respuesta sin resultados, la memoria parada y un fallo de consulta.
- **Direcciones y enlaces de la familia**. Copia la dirección de un documento, serie, plazo o expediente desde su detalle. Al abrirla desde la familia, Kafka enfoca y resalta el elemento o la página citada. Si el elemento ya no existe, vuelve a su lista desde el aviso. Las direcciones en el texto y las notas de un documento, las explicaciones de los plazos y las preguntas de los expedientes se abren con el lanzador común.
- **API HTTP local**. `POST /api/ui/call` es la entrada de la interfaz local y `POST /api/agent/call` es la entrada autenticada de los agentes. Las rutas directas cubren el panel, los documentos y sus exportaciones estructuradas, el taller, los ajustes de OCR, los expedientes y la comparación de requisitos. Véanse [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) y [docs/DOSSIER.md](docs/DOSSIER.md).
- **Copiloto**. El botón flotante de Faustus abre el asistente en un panel lateral. El contexto incluye la sección abierta, los resúmenes del documento o plazo abierto y los cambios sin guardar en los editores de documentos y plazos. La vista se actualiza en el sitio al terminar un turno y esos editores conservan y envían solo los campos que cambiaste.
- **Materiales**. Papeles, plazos, expedientes y series se ofrecen a cualquier app de la familia con su vista previa y sus formatos: el original (PDF, Word o imagen), el texto en Markdown, el gasto (quién, cuánto, cuándo y por qué concepto), el calendario `.ics`, el ZIP del expediente y la tabla de precios. Kafka recibe documentos, imágenes, textos, citas, calendarios y tareas con fecha (`deadlines_import`), y transforma imágenes y Word en PDF, y papeles en Markdown, tablas o imágenes.
- **Propuestas**. Un asistente puede trabajar sobre un papel sin tocarlo: corrige datos, mueve plazos o añade otros, y los cambios se ven en la ficha con lo de antes y lo de después. Cada uno se conserva, se descarta o se deshace por separado. Lo conservado cuenta como corregido a mano.
- **App Dock**: junto a un chat de Faustus, la página registra `kafka_open`, `kafka_filter` y `kafka_view` para que el asistente abra documentos, aplique filtros y cambie de sección.
- **Skills**. El manifiesto solicita `paperwork-intake-and-deadlines` y `hoard-daily-digest`. Cuando están disponibles, los agentes pueden encontrarlas con `skills_list` y leerlas con `skill_read` o como prompts MCP.
- **Backend de conocimiento (comparación en sombra y respuestas de Mopple)**. El ajuste `knowledge.backend` vale `local` por defecto: la búsqueda de documentos la responde solo Kafka y no se ejecuta nada más. Con `shadow`, la respuesta local sigue siendo la única que se devuelve y la misma consulta se hace también en segundo plano a Mopple's Hoard (por el Hub, cola acotada, plazo corto, sin bloquear ni hacer fallar la búsqueda) para comparar ambas; cada comparación es una línea de `mopple-shadow.jsonl` en la carpeta de datos (solo ids, solape, recuentos, tiempos y un hash corto de la consulta, nunca la consulta ni texto de documentos; con tope) y el resumen sale en `knowledge` de `kafka_status` y `GET /api/health`. El endpoint de salud lee el resumen en memoria sin consultar la base de datos. Con `mopple`, `doc_search` (y la misma búsqueda por `/api/ui/call` y por la ruta de agentes) la ordena Mopple; las escrituras nunca pasan por aquí y no se registra comparación. El ajuste `knowledge.match` elige cómo:
  - `strict` (por defecto) da las páginas de la respuesta local en el orden de Mopple. Kafka pide a Mopple pasajes de sus propios documentos (esfera personal, app de origen `kafka`, `granularity: passage`, hasta 20 por documento) que contengan todas las palabras con contenido de la consulta (`match: all`), de 100 en 100 con `offset` hasta llenar la respuesta (4 llamadas como mucho), y se queda solo con las páginas que encuentra su propia búsqueda de texto, cada una con el extracto local: nada aparece solo por significado, los documentos archivados y los ids desconocidos se caen, y los filtros (`kind`, `issuer`, `state`, `year`, `doc_ids`) se aplican exactamente como en local (Mopple no tiene ninguno, así que las búsquedas filtradas leen más pasajes). Cuando una palabra solo coincide en local como comienzo de palabras más largas (`factura` en `facturas`), Kafka pide en su lugar cualquiera de las palabras de sus páginas coincidentes que empiezan por esa raíz (`match: text`, 32 palabras como mucho) y se queda solo con sus páginas, de modo que el AND se mantiene. Si todas las páginas caben en `limit`, son exactamente las locales; si hay más, las primeras `limit` siguen la clasificación de Mopple. Las búsquedas se quedan en local y cuentan como `local_only` cuando una página solo coincide por su título o su emisor (los pasajes de Mopple solo guardan el texto de la página: `title_or_issuer`), cuando una raíz empieza demasiadas palabras (`prefix`), cuando no hay ninguna palabra con letras (una referencia, un número: `lookup`) o cuando la búsqueda local no encuentra nada (`no_match`, no se pregunta a Mopple).
  - `semantic` es la regla anterior: cualquier palabra más significado sobre una ventana de 20 documentos, dos páginas por documento elegidas por Kafka (la que cita Mopple, luego las mejores del índice local y, si no, un extracto sencillo), así que pueden salir documentos sin coincidencia local; las búsquedas con filtro se quedan en local (`filter`).
  
  En los dos casos se sirve la respuesta local, y se cuenta como respaldo, cuando Mopple falla, las consultas remotas están ocupadas, tarda más de 2,5 s (todas las llamadas juntas) o, en `strict`, devuelve menos páginas locales de las que necesita la respuesta (`empty`, `incomplete`: su copia va por detrás); en `semantic`, cuando no encuentra nada donde la búsqueda local sí encuentra. La búsqueda local se sigue ejecutando antes en cada consulta, así que este modo nunca es más rápido que `local`. El bloque `knowledge` añade `match`, `served_by_mopple`, `fallbacks`, `last_fallback_reason`, `local_only`, `local_only_reasons`, `prefix_expanded`, `unmatched_pages` (páginas que Mopple devolvió y la búsqueda local no encuentra), `last_mopple_ms`, `last_mopple_calls`, `timeout_s` y, de las comparaciones en sombra, `mean_local_recall` (la parte de la página local que Mopple también encontró).

  El registro en sombra guarda `ts`, `query_sha` (los 12 primeros caracteres hexadecimales del SHA-256 de la consulta recortada y en minúsculas), `query_len`, `filtered` y `lane` (`text`, `filter_meta` para tipo, estado y año de cuatro cifras, o `filter_local` para emisor o ids de documentos). Cada entrada también contiene `local_ids`, `mopple_ids`, `overlap_at_k`, `local_recall`, `k`, `missing_in_mopple`, `missing_in_local`, `unmapped_mopple_uris`, `local_ms`, `mopple_ms` y `error`. El valor de `local_recall` es nulo cuando la respuesta local está vacía o falla la consulta central.

## Estructura del proyecto

| Ruta | Contenido |
| --- | --- |
| `kafka_hoard/` | App FastAPI, almacén SQLite, reglas de extracción, calendario de días hábiles, planificador, avisos, correo, OCR, taller, herramientas del agente |
| `kafka_hoard/static/` | Interfaz React 19 + Vite + Tailwind ya compilada (código en `client/`) |
| `native/pdf/` | Código del motor PDF nativo |
| `mcp_server.py` | Puente MCP por stdio |
| `docs/` | Referencia de la API, arquitectura, reglas de plazos, dosieres, comparación de documentos, prueba comparativa de OCR |
| `tests/` | Suite de pytest |

```bash
python -m pytest -q
```

Véase [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Límites

- Las operaciones básicas de páginas PDF funcionan con escaneos. Para leer el texto de un escaneo hace falta OCR. Los archivos cifrados necesitan su contraseña, HEIC requiere el opcional `pillow-heif`, la conversión de archivos de ofimática requiere Word o LibreOffice y la marca de agua básica usa texto latino sencillo.
- Las fechas se leen con reglas para texto en español e inglés; un formato poco habitual puede acabar en la lista de revisión en lugar de convertirse en plazo.
- La pasada opcional del modelo exige texto de la fuente como evidencia para las fechas propuestas. Las reglas y las sugerencias del modelo ayudan a seguir los plazos. Comprueba el aviso original antes de basarte en una fecha calculada.

## Licencia

MIT

La herramienta de solo lectura `kafka_link_health` acepta una llamada HTTP autenticada sin argumentos. Devuelve el ID y la versión de la app sin leer documentos o correo ni ejecutar OCR.

| Resumen | `kafka_link_health`, `kafka_overview`, `kafka_status` |
