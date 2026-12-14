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

Columnas del Excel (quoted): `FECHA OP`, `N° DOCS`, `OT`, `N° REP.`, `N°PROTO`, `PROTO FIN`, `FECHA REP.`, `NOTARIO`.

## Tasks

- T1. Andamiaje: pyproject, paquete src, gitignore. — done — 177f2e6
- T2. Dominio: modelos, reglas, parseo de fechas en español. — done — 1604d4e
- T3. Adaptadores: Excel con selección de hoja; manual. — done — 64f36ef
- T4. Descubrimiento y asignación pre-completada. — done — 64f36ef
- T5. Motor de estampado + plantilla `sello_proto.pdf`. — done — 64f36ef
- T6. UI PySide6 con worker en hilo. — done — 8704120
- T7. Tests, README y suite verde. — done — 8704120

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
