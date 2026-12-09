# Documento Seguro

Aplicación de escritorio para proteger documentos personales antes de compartirlos.
Basada en `Documento_Seguro_Propuesta.pdf`. Funciona sin Internet, sin cuenta y sin
enviar archivos a ningún servidor.

## Cómo ejecutarla

Doble clic en `ejecutar.bat`. La primera vez crea el entorno `.venv` e instala las dependencias.

Desde la terminal:

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m documento_seguro
```

Pruebas: `.venv\Scripts\pip install pytest` y luego `.venv\Scripts\python -m pytest tests`.

## Interfaz (versión 0.3.0)

Diseño inspirado en la sencillez de dokus.app: pocas decisiones a la vista y valores sugeridos.

Desde la versión 0.3.0 usa el mismo estilo visual que Media Converter y Herramientas PDF:
degradado violeta a cian, tarjetas de vidrio translúcido sobre un fondo con brillos de color, y
tema claro u oscuro (botón de sol y luna arriba a la derecha). Empieza en claro y recuerda la
elección. La interfaz anterior está guardada en `respaldo/ui_v0.2.0`.

- Pantalla de inicio con zona para arrastrar el archivo y cuatro garantías de privacidad.
- Editor con la vista previa en el centro y tres pasos a la derecha:
  1. ¿Para quién es? (destinatario y trámite con botones rápidos)
  2. Marca de agua (intensidad, estilo y color; lo demás en «Ajustes avanzados»)
  3. Protección extra (ocultar datos, contraseña, lote, historial)
- Un solo botón fijo abajo: «Descargar copia protegida».
- Atajos: Ctrl+O añadir, Ctrl+S descargar, Ctrl+H historial, Esc terminar de ocultar.

## Qué incluye

| Fase de la propuesta | Funcionalidad | Estado |
|---|---|---|
| 1 (MVP) | Importar PDF, JPG, PNG, BMP, TIFF y WEBP, con varias páginas y vista previa | Hecho |
| 1 (MVP) | Marca de agua con destinatario, finalidad, fecha y restricción; color, opacidad, tamaño, rotación, posición y separación | Hecho |
| 1 (MVP) | Acoplamiento: cada página se exporta como imagen con la marca integrada | Hecho |
| 2 | Ocultamiento irreversible (recuadros negros dibujados con el mouse) | Hecho |
| 2 | Limpieza de metadatos (PDF: Info y XMP; imágenes: EXIF, GPS, dispositivo) | Hecho |
| 2 | Cifrado AES-256 con contraseña de apertura | Hecho |
| 2 | Procesamiento por lotes | Hecho |
| 3 | Identificador único de entrega (marca y sello en la esquina) | Hecho |
| 3 | Historial local opcional en SQLite, con búsqueda por identificador | Hecho |
| 3 | Plantillas reutilizables y gestión de destinatarios | Pendiente |
| 4 | Versión web, móvil y empresarial | Pendiente |

## Estructura

```
documento_seguro/
  core/document.py    carga de PDF e imágenes, renderizado por página
  core/watermark.py   marca de agua, ocultamiento y sello del identificador
  core/exporter.py    exportación a PDF/JPG/PNG, metadatos, cifrado, identificador
  core/history.py     historial local (SQLite)
  ui/main_window.py   pantalla de inicio y editor (PySide6)
  ui/widgets.py       componentes: pasos, chips, interruptores, zona de arrastre
  ui/theme.py         colores y hoja de estilos
  ui/icons.py         íconos de línea en SVG
  ui/page_view.py     visor central y dibujo de áreas ocultas
  ui/history_dialog.py
tests/test_core.py
```

## Privacidad

- El archivo original solo se lee; nunca se escribe.
- La exportación se arma en memoria, sin archivos temporales.
- El historial se guarda en `%APPDATA%\DocumentoSeguro\historial.db` y solo contiene
  fecha, identificador, nombre del documento, destinatario, finalidad y ruta de salida.
- Las preferencias de apariencia se guardan con QSettings (registro de Windows).

## Limitaciones

Una marca de agua puede manipularse y una contraseña no impide que el destinatario
autorizado copie el contenido. El identificador permite reconocer a quién se entregó
una copia, pero no demuestra quién la filtró. Como la copia se exporta como imagen,
el texto deja de ser seleccionable (es parte del acoplamiento).
