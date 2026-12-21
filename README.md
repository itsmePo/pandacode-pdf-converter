# 🐼 Pandacode PDF Converter

Convierte documentos Office, LibreOffice, imágenes y PDF en Windows, sin cuentas ni suscripciones. El procesamiento se hace en tu equipo.

**[Descargas y versiones](https://github.com/itsmePo/pandacode-pdf-converter/releases)** · **[Página de descarga](https://itsmepo.github.io/pandacode-pdf-converter/)**

## Elige tu versión
- **Portable completa**: extrae todo el ZIP y abre el EXE; incluye LibreOffice. Windows 10/11 x64. Puede requerir Visual C++ en equipos que no lo tengan.
- **Ligera**: EXE independiente para imágenes y PDF; para documentos, detecta LibreOffice instalado.
- Las versiones aparecerán en Releases solo después de superar la compilación y el test portable de Windows. La primera es una beta; el test manual de interfaz sigue pendiente.

## Uso
1. Añade o arrastra archivos y carpetas.
2. Ordena la lista y elige PDF individual o combinado.
3. Selecciona dónde guardar y pulsa **Convertir a PDF**.

Admite PPT/PPTX, ODP, DOC/DOCX, ODT, XLS/XLSX, ODS, formatos de imagen habituales y PDF, entre otros. Consulta LEEME.txt para la lista completa. No se sobrescriben los originales. Si falla un archivo del PDF conjunto no se guarda un PDF incompleto.

## Desarrollo
Python 3.12, tkinterdnd2, Pillow, pypdf y LibreOffice. Sin telemetría añadida.
```bash
python -m pip install -r requirements-test.txt
python -m unittest -v
python app.py
```
El workflow Windows descarga el MSI oficial con hash y firma verificados, extrae el motor, ejecuta las pruebas reales de Office, compila con PyInstaller y prueba el EXE congelado antes de publicar archivos. Ver TERCEROS.txt para licencias y fuentes.

**Limitaciones:** no es una sandbox para documentos hostiles; desconecta Internet si necesitas impedir cualquier acceso externo causado por documentos con vínculos. La fidelidad depende de filtros y fuentes. Los binarios no llevan firma digital comercial.
