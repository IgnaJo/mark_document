##  Contexto 
para un registro documental se asigna un número Repertorio, el cual puede tener hasta 100 números de protocolizados asociados, además de añadir la fecha. actualmente se lleva un registro en una plantilla excel sobre estos datos y se usa adobe reader action para ir añadiendo el membrete por medio de "comprobación de documento" "Ajuste A4" con los datos, esto convierte el proceso en semi automatizado ya que hay que ir ingresando por carpeta los datos e ir cargándolos.

## Requisito
Se necesita agregar el sello con los valores del registro en forma de  "Marca de agua" de agua a cada documento pdf, para esto se debe agregar espacio necesario para "estampar"  los datos en la esquina superior derecha.

## Consideraciones
los documentos se encuentran en un directorio principal, en su interior pueden haber n cantidad de subdirectorios en los cuales se encuentran los PDFs, con un maximo de 100 por directorio, ejemplo si un directorio principal contiene 1340 documentos, estos se ubican repartidos en 14 subdirectorios, 13 tienen 100 pdf y el 14 contiene 40 pdf.


### Ejemplo de Tabla



| FECHA OP           | N° DOCS | OT     | N° REP. | N°PROTO | PROTO FIN | FECHA REP.     | NOTARIO   |
| ------------------ | ------- | ------ | ------- | ------- | --------- | -------------- | --------- |
| 07 diciembre, 2026 | 100     | 123456 | 87623   | 57228   | 57327     | 23 julio, 2021 | notario 1 |
| 07 diciembre, 2026 | 100     | 123456 | 87624   | 57328   | 57427     | 26 julio, 2021 | notario 1 |
| 07 diciembre, 2026 | 100     | 123456 | 87628   | 57429   | 57528     | 27 julio, 2021 | notario 1 |
| 07 diciembre, 2026 | 57      | 123456 | 87629   | 57529   | 57628     | 28 julio, 2021 | notario 1 |



Distribución Directorios

```mermaid
flowchart TD
    A["<b>Directorio Principal</b><br/>07 diciembre, 2026"]

    A --> B1["<b>Subdirectorio</b><br/>Nº Repertorio 87623<br/>Protocolizados<br/>57228 - 57327"]
    A --> B2["<b>Subdirectorio</b><br/>Nº Repertorio 87624<br/>Protocolizados<br/>57328 - 57427"]
    A --> B3["<b>Subdirectorio</b><br/>Nº Repertorio 87628<br/>Protocolizados<br/>57429 - 57529"]
    A --> B4["<b>Subdirectorio</b><br/>Nº Repertorio 87629<br/>Protocolizados<br/>57530 - 57629"]
```


## Definiciones de la solución

### Carga de datos
- La herramienta acepta dos formas de carga, a elección del usuario: **Excel** o **ingreso manual** de los datos.
- Con Excel, el usuario **elige qué hoja** clasificatoria utilizar.
- La tabla de asignación se **pre-completa** con los valores cargados (`N° REP.`, `N°PROTO` a `PROTO FIN` y `FECHA REP.`). El operador puede ajustar cada fila antes de estampar, ya que los documentos no tienen un orden estricto respecto del número de protocolizado.
- El lector tolera variantes de encabezado (`N° REP.`, `N RE`, `N° DOCS`, `N°PROTO`, etc.) y fechas en español con coma o punto (`10 diciembre. 2026`). Un rango como `30 al 03 noviembre. 2026` no se interpreta como fecha única.

### Membrete
- Se dispone de una **plantilla del membrete** llamada "sello_proto" que define posición, tipografía y estilo del sello a estampar en la esquina superior derecha.
- El resultado replica la referencia de Adobe (`example_post.pdf`): la página crece 144 pt (de 792 a 936 pt, Letter) conservando el contenido original anclado arriba, y el sello se superpone en la esquina superior derecha con su marco en la posición medida.
- Los valores se escriben a 14 pt (N° protocolizado) y 13 pt (N° repertorio y fecha), destacando sobre las etiquetas de 6 pt de la plantilla. La fecha se estampa como `DD-MM-AAAA`.
- En `sello_proto.pdf` el marco y las etiquetas son una anotación **FreeText**; `show_pdf_page` ignora anotaciones, por lo que el render la "hornea" con `Document.bake()` antes de insertar los valores. Así el sello sale completo (marco + etiquetas + valores).

### Pipeline por referencia
- Las familias de documentos pueden variar la geometría: `example_pre/post` agrega una banda de 144 pt abajo (contenido anclado arriba), mientras `pre/post_second_document` inserta una banda de 72 pt arriba (contenido desplazado 72 pt) y ubica el sello con 92 pt de margen derecho.
- `mark_document.pipeline` deriva esos parámetros de un par pre/post de referencia y los aplica a cualquier PDF de la misma familia:

```bash
PYTHONPATH=src python3 -m mark_document.pipeline \
  --reference-pre pre.pdf --reference-post post.pdf \
  --input documento.pdf --output salida.pdf --template sello_proto.pdf \
  --rep 101041 --proto 199540 --date 14-12-2026
```

- `--show-profile` imprime la geometría derivada (banda, modo, margen derecho, top y ancho de marco) sin estampar.

### Interfaz de escritorio
- La ventana muestra dos tablas: **Datos cargados del Excel / manuales** (filas crudas del registro: `FECHA OP`, `N° DOCS`, `OT`, `N° REP.`, `N°PROTO`, `PROTO FIN`, `FECHA REP.`, `NOTARIO`) y **Asignación de PDFs** (carpeta, archivo, repertorio, protocolizado, fecha y estado).
- El membrete es fijo (`sello_proto.pdf`); no se puede cambiar desde la UI.
- El sello se estampa **solo en la primera página**; el resto de las páginas se conserva intacto (mismo tamaño, sin sello).
- El selector **Espacio** tiene dos opciones, cada una con la geometría fija de un par pre/post de `assets` (sin autodetección):
  - `Sin agregado`: primer pipeline (`example_pre.pdf` → `example_post.pdf`). Estampa arriba y **agrega 144 pt abajo**, con el contenido anclado arriba; página 612×936 y marco a 30.53 pt del borde derecho.
  - `Agregar espacio superior`: segundo ejemplo (`pre_second_document.pdf` → `post_second_document.pdf`). **Agrega 72 pt arriba**, desplaza el contenido hacia abajo y estampa; página 612×864 y marco a 92.04 pt del borde derecho.
- **Cargar / Previsualizar** no carga el Excel (eso pasa al elegir archivo y hoja): descubre los PDFs del directorio (excluyendo la carpeta de salida), empareja carpetas con repertorios, asigna protocolizados, llena la tabla de asignación y habilita **Aplicar estampado**.
- La salida se escribe en `_estampados`, subcarpeta del directorio principal, con la misma estructura de subcarpetas; los PDF originales nunca se sobrescriben.

### Tecnologías
- Python + PyMuPDF (manipulación de PDF), openpyxl (lectura de Excel) y PySide6 (interfaz de escritorio).
- La salida se escribe en la subcarpeta `_estampados` del directorio principal; nunca se sobrescribe el PDF original.

### Build de Windows
- `.github/workflows/build-windows.yml` corre en `windows-latest` con Python 3.11: instala dependencias y PyInstaller, ejecuta los tests y genera `dist/MarkDocument.exe`.
- Se dispara con push o PR a `main`, y también manualmente (`workflow_dispatch`). El ejecutable se descarga como artefacto `MarkDocument-windows`.
- La plantilla `sello_proto.pdf` se empaqueta dentro del ejecutable; en el modo onefile se resuelve desde `sys._MEIPASS`.
