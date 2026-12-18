# Feature: estampado de membrete/watermark en PDFs de registro documental

Objetivo: automatizar el estampado del sello (Repertorio, protocolizado, fecha) en la esquina superior derecha de cada PDF, agregando espacio previo, reemplazando el proceso semi-manual con Adobe Reader.
Rama: feat/mark-document. Estrategia de entrega: commit por unidad de trabajo. Runner de tests: pytest.

## Specs

- S1. Entrada desde Excel (.xlsx exportado de Google Sheets): el usuario elige qué hoja clasificatoria cargar. La tabla se pre-completa con `N° REP.`, `N°PROTO` a `PROTO FIN` y `FECHA REP.`.
- S2. Alternativa de ingreso manual de datos (mismos campos), elegible por el usuario.
- S3. Estampar el sello con los valores del registro como "Marca de agua" en cada PDF, en la "esquina superior derecha", agregando previamente el "espacio necesario".
- S4. Usar la plantilla del membrete `sello_proto.pdf` (posición, tipografía y estilo) aplicada a cada PDF.
- S5. Recorrer el directorio principal con n subdirectorios, máximo 100 PDFs por directorio; emparejar subdirectorio ↔ `N° REP.`.
- S6. Los documentos no tienen orden estricto respecto del protocolizado: la asignación es editable y pre-completada con el rango.
- S7. Los `N° REP.` no son necesariamente correlativos (permitido); los protocolizados dentro de un repertorio sí son correlativos, máximo 100.
- S8. `N° DOCS` distinto del rango de protocolizados ⇒ advertencia (warning), no bloqueo.
- S9. La salida se escribe en carpeta separada; nunca se sobreescribe el PDF original. Vista previa antes de aplicar.
- S10. UI de escritorio PySide6 con progreso en segundo plano (no congela la ventana).
- S11. La salida debe alcanzar un resultado como `example_post.pdf` a partir de `example_pre.pdf`: página 612×936 (alto +144, contenido anclado arriba), marco del sello en la posición medida arriba-derecha, valores a 14 pt (protocolizado) y 13 pt (repertorio/fecha) y fecha `DD-MM-YYYY`.
- S12. Pipeline por referencia: derivar la geometría de un par pre/post (modo, banda, margen derecho, top, ancho de marco) y reproducir `post_second_document.pdf` desde `pre_second_document.pdf` (página 612×864, banda 72 arriba con contenido desplazado, marco en 350.7..519.96). El sello debe incluir marco y etiquetas (anotación FreeText horneada).
- S13. `Sin agregado` reproduce el primer pipeline (`example_pre.pdf` → `example_post.pdf`): estampa arriba y agrega 144 pt abajo con el contenido anclado arriba; marco a 30.529 pt del borde derecho, sin autodetección.
- S14. Simplificación de UI: tabla con los datos crudos del Excel/manuales; membrete fijo sin selector; salida en subcarpeta `_estampados` del directorio principal (misma estructura, sin sobrescribir originales); selector de espacio con `Agregar espacio superior` (segundo ejemplo: +72 pt arriba, contenido desplazado, margen derecho 92.041) y `Sin agregado` (primer pipeline: +144 pt abajo, contenido anclado, margen derecho 30.529). `Cargar / Previsualizar` descubre/empareja/asigna PDFs y llena la tabla de asignación; no carga el Excel.
- S15. Emparejamiento por posición: carpetas `P1`, `P2`, ... se asocian a la primera, segunda, ... fila del Excel cargado; si el nombre incluye `N° REP.` se mantiene el emparejamiento por número.
- S16. El sello se estampa solo en la primera página del PDF; las páginas restantes se copian sin cambios (tamaño original, sin sello).
- S17. Build de Windows por GitHub Actions: `.github/workflows/build-windows.yml` (windows-latest, Python 3.11, PyInstaller onefile/windowed), plantilla resuelta desde `sys._MEIPASS` y artefacto `MarkDocument-windows`.

Columnas del Excel (quoted): `FECHA OP`, `N° DOCS`, `OT`, `N° REP.`, `N°PROTO`, `PROTO FIN`, `FECHA REP.`, `NOTARIO`.

## Tasks

- T1. Andamiaje: pyproject, paquete src, gitignore. — done — 177f2e6
- T2. Dominio: modelos, reglas, parseo de fechas en español. — done — 1604d4e
- T3. Adaptadores: Excel con selección de hoja; manual. — done — 64f36ef
- T4. Descubrimiento y asignación pre-completada. — done — 64f36ef
- T5. Motor de estampado + plantilla `sello_proto.pdf`. — done — 64f36ef
- T6. UI PySide6 con worker en hilo. — done — 8704120
- T7. Tests, README y suite verde. — done — 8704120
- T8. Modo `reference` que reproduce `example_post.pdf` (alto +144, contenido arriba, sello medido, valores 14/13 pt, fecha `DD-MM-YYYY`) + test de paridad. — done — 54901cd
- T9. Pipeline por referencia (`mark_document.pipeline`) + `extend` con marco medido + bake de la anotación de la plantilla + tests de paridad del segundo documento. — done — d025ce0
- T10. Integración UI: campos Referencia pre/post opcionales, resumen de perfil, resolvedor de opciones en preview/apply, modo `auto` por página + tests de autofit y UI. — done — 3f3ade4
- T11. Tolerancia de entrada real: alias de encabezado `N RE` y fechas con punto (`10 diciembre. 2026`); rango `30 al 03 ...` no se toma como fecha; aviso en UI ante hoja inválida + tests. — done — d394cc4
- T12. Simplificación de UI (tabla Excel, plantilla fija, sin carpeta de salida ni referencias, selector auto/overlay, salida `_estampados` excluida del descubrimiento) + tests. — done — 0944a10
- T13. Emparejamiento posicional `P<n>` + test. — done — e5ee8c1
- T14. Sello solo en la primera página + `auto` siempre agrega espacio según los pares pre/post + tests. — done — f19fadc
- T15. Corrección de semántica: `Sin agregado` = primer pipeline (+144 abajo) y `Agregar espacio superior` = segundo ejemplo (+72 arriba), perfiles fijos sin autodetección + tests. — done — bf2f584
- T16. Workflow de build Windows + resolución de plantilla en ejecutable congelado. — done — adc66c1

## Log

- L1 (usuario): "lee el Readme para que demos incio a la planificacion de desarrollo"
- L2 (usuario): aclaraciones — Excel en Google Docs con varias hojas clasificatorias; entrada por archivo subido, ruta fija o manual. Las inconsistencias 2 y 3 del ejemplo son error humano; repertorios no correlativos, protocolizados sí (máx 100).
- L3 (usuario): "los documentos no tiene un orden estricto en cuanto a la relacion al número de proto, en este monde es cuando se le vincula. antes de planear, definamos tecnologias"
- L4 (usuario): "python + pyMuPDF, pero agreguemos pyside para la UI"
- L5 (usuario): "se precompleta con el excel cargado, permitiendo que el usuario eliga la hoja a cargar, adémas se cuenta con la plantilla del 'membrete'."
- L6 (usuario): pantalla de carga debe permitir Excel o ingreso manual, a elección del usuario; el resto de la spec de UI queda aprobada.
- L7 (usuario): "perfecto, procede" (autoriza implementación).
- L8 (decisión): página de salida extiende la altura (banda superior configurable) preservando el contenido original 1:1; modo alternativo "keep_a4_scale" disponible por configuración.
- L9 (decisión): fecha estampada = `FECHA REP.` por defecto, configurable a `FECHA OP`.
- L10 (verificación): `python3 -m pytest -q` → 20 passed. Smoke UI offscreen OK (`MainWindow` instancia). Integración E2E: salida con altura 914 pt y texto `57228`/`87623` en el PDF final.
- L11 (usuario): "ahora lo agregué" — agrega `example_pre.pdf` (612×792, sin sello). Análisis: `example_post.pdf` es 612×936; las 37 líneas de texto comunes tienen posiciones idénticas (0 diffs) ⇒ el contenido no se desplaza, el alto extra (+144) va abajo y el sello se superpone arriba-derecha.
- L12 (decisión): modo `reference` por defecto. Marco del sello objetivo `Rect(412.21, 18.88, 581.47, 71.21)`; valores: protocolizado 14 pt en (493.3, 34.2), repertorio+fecha 13 pt en (434.7, 50.0). Anclas en coordenadas de plantilla derivadas de la referencia: protocolizado (89.25, 22.90), rep (34.23, 38.63), fecha (102.73, 38.63). Fecha `DD-MM-YYYY`.
- L13 (verificación): estampando `example_pre` con 100128/195477/10-12-2026 se obtiene 612×936, encabezado en y=85.7, valores a ≤1 pt de `example_post` en x y ≤2.2 pt en y, marco en (404.0, 11.3, 588.5). Diff medio de píxeles en la zona del sello: 15.4 (variación de fuente). `python3 -m pytest -q` → 21 passed.

- L14 (usuario): "aun no, ahora agregué un segundo documento ubicado en assets (pre/post_second_document), genera un pipeline para realizar la misma operación".
- L15 (análisis): `pre_second_document` 612×792 → `post_second_document` 612×864 (+72). Contenido desplazado (0,+72) (banda arriba). Misma plantilla `sello_proto` trasladada; marco 350.7..519.96 (margen derecho 92.04), top 18.88. El pre tiene "N° OP." arriba-derecha, por eso la banda.
- L16 (bug hallado y corregido): el marco y las etiquetas de `sello_proto.pdf` son una anotación FreeText; `show_pdf_page` la ignora, así que los sellos previos no tenían marco/etiquetas. Se corrige con `Document.bake()` antes de insertar valores.
- L17 (decisión): `StampOptions` gana `stamp_right_margin`, `stamp_top`, `frame_width`; `extend` usa el marco medido. `pipeline.derive_options(pre, post)` mide banda, desplazamiento y marco; `stamp_from_reference(...)` aplica; CLI `--show-profile`.
- L18 (verificación): pytest → 25 passed. CLI genera `/tmp/cli_second.pdf`. Píxeles oscuros del sello: doc1 4859(ref)/4881(mío), doc2 4822/4861; etiquetas presentes; diff medio 16.5/21.7.

- L19 (usuario): "que se integre con la UI".
- L20 (usuario): aclaración sobre autodetección → "mejor mantener como solo fallback": con par de referencia se deriva la geometría; sin par, la UI usa modo `auto` por página.
- L21 (verificación): `auto` sobre `example_pre` → 612×792 (fondo blanco ignorado); sobre `pre_second_document` → 612×864, contenido desplazado 72; decisión por página en doc sintético. pytest → 33 passed (incluye tests offscreen de UI para auto, par example, par second, par incompleto e inválido).
- L22 (usuario): agregó `Indice_proto.xlsx` en assets y la UI reportó encabezados no coincidentes. Diagnóstico: encabezado `N RE` fuera de alias y fechas con punto (`10 diciembre. 2026`) no parseadas. Corregido en `excel.py` y `dates.py`; el archivo real lee 13 repertorios. pytest → 36 passed.
- L23 (usuario): pidió tabla de datos del Excel, quitar examinar de plantilla (fija), quitar carpeta de salida (estampa en subcarpeta del directorio principal), quitar referencias pre/post y reemplazar por select `Agregar espacio superior` / `Sin agregado`; preguntó qué hace `Cargar / Previsualizar` (descubre PDFs, empareja repertorios, asigna protocolizados y habilita apply; el Excel ya se carga al elegir archivo/hoja).
- L24 (decisión): la salida va a `_estampados` dentro del directorio principal, preservando la estructura; se excluye del descubrimiento para no reprocesar salidas en una segunda corrida. `Agregar espacio superior` = modo `auto`; `Sin agregado` = modo `overlay` nuevo (alterna sin cambiar altura).
- L25 (verificación): pytest → 38 passed; smoke offscreen de la nueva UI; tabla de datos 8 columnas; sin campos de plantilla/salida/referencias.
- L26 (usuario): preguntó por qué aparecía "sin repertorio coincidentes" con carpetas `P1`..`P13`. Diagnóstico: `match_repertorio` sólo buscaba el `N° REP.` literal en el nombre de carpeta. El usuario confirmó: P1 = primer repertorio, P2 = segundo, etc. Se agrega fallback posicional `P<n>`.
- L27 (verificación): con `test procesar` y `Indice_proto.xlsx`, 13 carpetas emparejadas (P1→100128 ... P13→100140), 1227 PDFs sin repertorio asignado = 0, errores = 0; issue de datos: repertorio 100139 declara rango 196472-196671 (200) pero `N DOCS`=100, por eso faltan 100 PDFs. pytest → 39 passed.
- L28 (usuario): "la app funciona, pero algunas correcciones: el sello solo va en la primera página, además recuerda que el primer pipeline contemplabla estampar y agregar espacio, revisa los ejemplo de pre y post procesado correspondiente en assets"
- L29 (verificación): pytest → 39 passed. PDF real de P1 (14 páginas, 100036576.pdf) con modo `auto`: página 1 → 612×936 con sello en la geometría de `example_post`; páginas 2–14 → 612×792 sin sello. `pre_second_document` con `auto` → 612×864, contenido desplazado 72 y marco con margen derecho 92.04 como `post_second_document`.
- L30 (usuario): "al procesar ocn la ui un pdf real de P1 el resultado no se asemja al examplet post, eligiendo "sin agregad", porque se supone que "sin agregado" es para el primer pipeline, el que estapa arriba y agrega espacio abajo y "agegar espacio" es para el segndo ejemplo de documento el cual necesita agergar espacio superior. no toques el codigo hasta que aclaremos"
- L31 (usuario): "ambas preguntas si" — confirma que `Sin agregado` debe dar exactamente `example_post` (612×936, +144 abajo, sin autodetección) y `Agregar espacio superior` debe aplicar siempre el segundo ejemplo (+72 arriba, margen 92.04, sin autodetección).
- L32 (verificación): perfiles fijos `NO_TOP_SPACE_PROFILE` y `TOP_SPACE_PROFILE` en `pipeline.py`, mapeados en la UI; se elimina el modo `auto`. PDF real P1 (14 páginas): `Sin agregado` → página 1 612×936, desplazamiento 0, sello x0 404.0; `Agregar espacio superior` → 612×864, desplazamiento 72, sello x0 342.5; páginas 2–14 intactas sin sello. pytest → 40 passed.
- L33 (usuario): "perfecto, corrobore el resultado final y ahora si cumple. ahora genera el yaml para generar el build para windows por github action"
- L34 (verificación): YAML validado con parser; `pytest` → 41 passed;/assets de referencia rastreados en git; `Indice_proto.xlsx` sigue sin versionarse (no requerido por la app).
