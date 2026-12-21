"""Populate the static download page from a published, complete GitHub release."""
import html
import json
import re
import sys
from pathlib import Path

page = Path(sys.argv[1])
releases = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
repo = sys.argv[3]
names = ("Pandacode-PDF-Converter-Portable-x64.zip", "Pandacode-PDF-Converter-Lite-x64.exe")
for release in sorted(releases, key=lambda x: x.get("published_at") or "", reverse=True):
    tag = release.get("tag_name", "")
    match = re.fullmatch(r"v(\d+\.\d+\.\d+)(?:-beta\.(\d+))?", tag)
    if release.get("draft") or not release.get("published_at") or not match:
        continue
    assets = {x["name"]: x for x in release.get("assets", []) if x.get("state") == "uploaded"}
    if not all(name in assets and assets[name].get("size", 0) > 0 and
               assets[name].get("browser_download_url") ==
               f"https://github.com/{repo}/releases/download/{tag}/{name}" for name in names):
        continue
    break
else:
    raise SystemExit("No se encontró una versión publicada con ambos archivos")

source = page.read_text(encoding="utf-8")
for element_id, name, label in zip(("download-portable", "download-lite"), names, ("Descargar portable", "Descargar versión ligera")):
    asset = assets[name]
    pattern = rf'(<a id="{element_id}" class="[^"]+" href=")[^"]+(">)[^<]+(</a>)'
    source, count = re.subn(pattern, lambda m: m[1]+html.escape(asset["browser_download_url"])+m[2]+f"{label} · {asset['size']/1e6:.0f} MB"+m[3], source)
    if count != 1:
        raise SystemExit("Falta el botón: " + element_id)
# Only display the installer after that release has actually published it.
installer_name = "Pandacode-PDF-Converter-Setup-x64.exe"
installer = assets.get(installer_name)
if installer and installer.get("size", 0) > 0 and installer.get("browser_download_url") == f"https://github.com/{repo}/releases/download/{tag}/{installer_name}":
    source, count = re.subn(r'(<a id="download-installer" class="[^"]+" href=")[^"]+(">)[^<]+(</a>)', lambda m: m[1]+html.escape(installer["browser_download_url"])+m[2]+f"Descargar instalador · {installer['size']/1e6:.0f} MB"+m[3], source)
    if count != 1:
        raise SystemExit("Falta el botón de instalador")
    source = source.replace('<article id="installer-card" hidden>', '<article id="installer-card">', 1)
version = match[1] + (f" beta {match[2]}" if match[2] else "")
source, count = re.subn(r'(<span id="download-version">)[^<]+(</span>)', lambda m: m[1]+"Versión "+version+m[2], source)
if count != 1:
    raise SystemExit("Falta la versión de descarga")
page.write_text(source, encoding="utf-8")
print("Descargas verificadas:", tag)
