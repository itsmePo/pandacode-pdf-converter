# 🐼 Pandacode PDF Converter

Convierte documentos Office, LibreOffice, imágenes y PDF en Windows, sin cuentas ni suscripciones. El procesamiento se hace en tu equipo.

**[Descargas y versiones](https://github.com/itsmePo/pandacode-pdf-converter/releases)** · **[Página de descarga](https://itsmepo.github.io/pandacode-pdf-converter/)**

## Elige tu versión
- **Instalador completo**: descarga el Setup cuando esté disponible. Instala el programa y LibreOffice incluido en tu perfil, con accesos en el escritorio y el menú Inicio y desinstalación desde Configuración de Windows. Sin administrador ni conexión necesaria durante la instalación. No modifica asociaciones ni añade servicios.
- **Portable completa**: extrae todo el ZIP y abre el EXE; incluye LibreOffice. Windows 10/11 x64. Puede requerir Visual C++ en equipos que no lo tengan.
- **Ligera**: EXE independiente para imágenes y PDF; para documentos, detecta LibreOffice instalado.
- Las versiones aparecerán en Releases solo después de superar la compilación y las pruebas de Windows, incluido el instalador cuando esté disponible. La primera es una beta; el test manual de interfaz sigue pendiente.

## Uso
1. Añade o arrastra archivos y carpetas.
2. Ordena la lista y elige PDF individual o combinado.
3. Selecciona dónde guardar y pulsa **Convertir a PDF**.

## Formatos de entrada
No necesitas Microsoft Office ni Microsoft 365.
| Familia | Microsoft Office (antiguo y moderno) | LibreOffice / OpenOffice |
|---|---|---|
| Presentaciones | PPT, PPTX, PPS, PPSX, PPTM, PPSM, POT, POTX, POTM | ODP, FODP, OTP, SXI, STI |
| Documentos | DOC, DOCX, DOCM, DOT, DOTX, DOTM, RTF | ODT, FODT, OTT, SXW, STW |
| Hojas de cálculo | XLS, XLSX, XLSM, XLSB, XLT, XLTX, XLTM | ODS, FODS, OTS, SXC, STC |
| Dibujos | — | ODG, FODG, OTG, SXD, STD |

También CSV, TSV, TXT, HTML, HTM, imágenes y PDF.
La compatibilidad depende de los filtros del motor. Las pruebas incluyen presentaciones PPT/PPS/PPSX y muestras sintéticas en los formatos XML antiguos de OpenOffice (SXI, SXW, SXC); no todos los formatos, macros, plantillas o variantes han sido probados individualmente.
Las presentaciones se exportan como páginas estáticas; no se conservan animaciones, macros ni vídeos interactivos. No se sobrescriben los originales. Si falla un archivo del PDF conjunto no se guarda un PDF incompleto.

## Desarrollo
Python 3.12, tkinterdnd2, Pillow, pypdf y LibreOffice. Sin telemetría añadida.
```bash
python -m pip install -r requirements-test.txt
python -m unittest -v
python app.py
```
El workflow Windows descarga el MSI oficial con hash y firma verificados, extrae el motor, ejecuta las pruebas reales de Office, compila con PyInstaller y prueba el EXE congelado antes de publicar archivos. Ver TERCEROS.txt para licencias y fuentes.

**Limitaciones:** no es una sandbox para documentos hostiles; desconecta Internet si necesitas impedir cualquier acceso externo causado por documentos con vínculos. La fidelidad depende de filtros y fuentes. Los binarios no llevan firma digital comercial.
