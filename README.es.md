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

`faustus-plugin.json` declara la app. El puente MCP por stdio, `mcp_server.py`, reenvía las llamadas a la app en marcha con su token y puede arrancarla bajo demanda. `GET /api/agent/tools` sirve el catálogo vivo. [docs/API.md](docs/API.md) recoge cada herramienta con sus argumentos. Las herramientas por grupos, los ajustes del puente, los permisos, los relevos con otras apps y el deshacer están en [docs/CONNECTIONS.es.md](docs/CONNECTIONS.es.md).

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
