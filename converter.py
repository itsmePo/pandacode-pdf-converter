"""Local document conversion engine. No GUI or network dependencies."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

from PIL import Image, ImageOps, ImageSequence
from pypdf import PdfReader, PdfWriter

# Microsoft Office (including 365), modern ODF and legacy OpenOffice/StarOffice.
PRESENTATIONS = frozenset(".ppt .pptx .pptm .pps .ppsx .ppsm .pot .potx .potm .odp .fodp .otp .sxi .sti".split())
DOCUMENTS = frozenset(".doc .docx .docm .dot .dotx .dotm .odt .fodt .ott .sxw .stw .rtf .txt .html .htm".split())
SPREADSHEETS = frozenset(".xls .xlsx .xlsm .xlsb .xlt .xltx .xltm .ods .fods .ots .sxc .stc .csv .tsv".split())
DRAWINGS = frozenset(".odg .fodg .otg .sxd .std".split())
OFFICE = PRESENTATIONS | DOCUMENTS | SPREADSHEETS | DRAWINGS
IMAGES = frozenset(".jpg .jpeg .jfif .png .bmp .tif .tiff .webp .gif .ico .ppm .pgm .pbm".split())
SUPPORTED = OFFICE | IMAGES | {".pdf"}

class ConversionError(Exception):
    pass

@dataclass
class Result:
    source: Path
    status: str
    detail: str = ""

@dataclass
class BatchResult:
    items: list[Result]
    outputs: list[Path]

def find_office() -> str | None:
    base = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
    candidates = [
        base / "LibreOffice" / "program" / "soffice.exe",
        base / "LibreOffice" / "App" / "libreoffice" / "program" / "soffice.exe",
        base / "LibreOfficePortable" / "App" / "libreoffice" / "program" / "soffice.exe",
    ]
    for variable in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        if os.environ.get(variable):
            root = Path(os.environ[variable])
            candidates.extend([root / "LibreOffice" / "program" / "soffice.exe",
                               root / "Programs" / "LibreOffice" / "program" / "soffice.exe"])
    for candidate in candidates:
        # On Windows, soffice.com is the console launcher and waits for conversion.
        console = candidate.with_suffix(".com")
        if console.is_file():
            return str(console)
        if candidate.is_file():
            return str(candidate)
    return shutil.which("soffice") or shutil.which("libreoffice")

def collect(paths: Iterable[str | Path]) -> tuple[list[Path], list[str]]:
    """Expand directories recursively in predictable name order. Never follow folder symlinks."""
    result: list[Path] = []
    skipped: list[str] = []
    seen: set[str] = set()
    for entry in paths:
        path = Path(entry).expanduser().absolute()
        if path.is_dir():
            for root, dirs, names in os.walk(path, followlinks=False, onerror=lambda e: skipped.append(str(e))):
                dirs[:] = sorted((d for d in dirs if not Path(root, d).is_symlink()), key=str.casefold)
                for name in sorted(names, key=str.casefold):
                    f = Path(root, name)
                    if f.suffix.lower() in SUPPORTED:
                        key = os.path.normcase(str(f.resolve()))
                        if key not in seen and not name.startswith("~$"):
                            result.append(f)
                            seen.add(key)
            continue
        if not path.is_file() or path.suffix.lower() not in SUPPORTED or path.name.startswith("~$"):
            skipped.append(str(path))
            continue
        key = os.path.normcase(str(path.resolve()))
        if key not in seen:
            result.append(path)
            seen.add(key)
    return result, skipped

def clean_name(name: str) -> str:
    name = name.strip()
    if name.lower().endswith(".pdf"):
        name = name[:-4]
    name = name.strip(" .")
    reserved = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1,10)), *(f"LPT{i}" for i in range(1,10))}
    if (not name or any(c in '<>:"/\\|?*' or ord(c) < 32 for c in name)
            or name.split(".")[0].upper() in reserved or len(name) > 180):
        raise ConversionError("Escribe un nombre de PDF válido (sin barras ni caracteres especiales).")
    return name

def _validate_pdf(path: Path) -> int:
    with path.open("rb") as stream:
        reader = PdfReader(stream)
        if reader.is_encrypted:
            raise ConversionError("El PDF está protegido con contraseña.")
        count = len(reader.pages)
        if not count:
            raise ConversionError("El PDF no contiene páginas.")
        return count

def _office_pdf(source: Path, folder: Path, office: str | None) -> Path:
    if not office:
        raise ConversionError("Falta LibreOffice. Instálalo gratuitamente para convertir documentos de Office.")
    profile = folder / "profile"
    profile_user = profile / "user"
    profile_user.mkdir(parents=True)
    (profile_user / "registrymodifications.xcu").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<oor:items xmlns:oor="http://openoffice.org/2001/registry">'
        '<item oor:path="/org.openoffice.Office.Security/Scripting">'
        '<prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop>'
        '</item></oor:items>', encoding="utf-8")
    output = folder / (source.stem + ".pdf")
    args = [office, "-env:UserInstallation=" + profile.resolve().as_uri(),
            "--headless", "--nologo", "--nodefault", "--norestore",
            "--convert-to", "pdf", "--outdir", str(folder), str(source.resolve())]
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = subprocess.run(args, capture_output=True, timeout=300, creationflags=flags)
    except subprocess.TimeoutExpired as e:
        raise ConversionError("La conversión ha tardado más de 5 minutos.") from e
    except OSError as e:
        raise ConversionError(f"No se pudo iniciar LibreOffice: {e}") from e
    if proc.returncode or not output.is_file():
        detail = (proc.stderr or proc.stdout).decode("utf-8", "replace").strip()
        raise ConversionError("LibreOffice no ha podido convertir el archivo. " + detail[-500:])
    return output

def _image_pdf(source: Path, folder: Path) -> Path:
    output = folder / "image.pdf"
    # One page per frame. Fit onto A4 without cropping or stretching, rotating paper if needed.
    writer = PdfWriter()
    try:
        with Image.open(source) as image:
            for index, frame in enumerate(ImageSequence.Iterator(image)):
                frame = ImageOps.exif_transpose(frame).convert("RGBA")
                frame.thumbnail((1654, 1654), Image.Resampling.LANCZOS)
                landscape = frame.width > frame.height
                width, height = (1654, 1169) if landscape else (1169, 1654)
                frame.thumbnail((width - 100, height - 100), Image.Resampling.LANCZOS)
                canvas = Image.new("RGB", (width, height), "white")
                canvas.paste(frame, ((width-frame.width)//2, (height-frame.height)//2), frame.getchannel("A"))
                page = folder / f"frame-{index}.pdf"
                canvas.save(page, "PDF", resolution=141.5)
                writer.append(str(page))
        if not len(writer.pages):
            raise ConversionError("Imagen sin páginas.")
        writer.write(str(output))
    finally:
        writer.close()
    return output

def convert_one(source: Path, folder: Path, office: str | None) -> Path:
    if not source.is_file():
        raise ConversionError("El archivo ya no existe.")
    ext = source.suffix.lower()
    if ext == ".pdf":
        output = folder / "source.pdf"
        shutil.copyfile(source, output)
    elif ext in IMAGES:
        output = _image_pdf(source, folder)
    elif ext in OFFICE:
        output = _office_pdf(source, folder, office)
    else:
        raise ConversionError("Formato no compatible.")
    _validate_pdf(output)
    return output

def save_unique(temp: Path, dest: Path, name: str) -> Path:
    """Exclusive creation: never overwrite even if another program creates the output concurrently."""
    dest.mkdir(parents=True, exist_ok=True)
    for index in range(10000):
        suffix = "" if not index else f" ({index})"
        target = dest / f"{name}{suffix}.pdf"
        try:
            stream = target.open("xb")
        except FileExistsError:
            continue
        try:
            with stream, temp.open("rb") as src:
                shutil.copyfileobj(src, stream)
        except BaseException:
            target.unlink(missing_ok=True)
            raise
        return target
    raise ConversionError("Demasiados archivos con el mismo nombre.")

def run_batch(sources: Iterable[Path], mode: str, dest: Path | None, name: str = "Documento completo",
              office: str | None = None, progress: Callable[[int, str, str], None] = lambda *_: None) -> BatchResult:
    sources = list(sources)
    if mode not in {"individual", "merged"} or not sources:
        raise ConversionError("Selecciona archivos y modo de conversión.")
    if mode == "merged":
        name = clean_name(name)
    records: list[Result] = []
    outputs: list[Path] = []
    with tempfile.TemporaryDirectory(prefix="pandacode-pdf-") as work:
        root = Path(work)
        staged: list[Path] = []
        for i, source in enumerate(sources):
            progress(i, "Convirtiendo…", "")
            folder = root / str(i)
            folder.mkdir()
            try:
                pdf = convert_one(source, folder, office)
                if mode == "individual":
                    output = save_unique(pdf, dest or source.parent, source.stem)
                    outputs.append(output)
                    result = Result(source, "Listo", str(output))
                else:
                    staged.append(pdf)
                    result = Result(source, "Preparado")
            except Exception as exc:
                result = Result(source, "Error", str(exc) or type(exc).__name__)
            records.append(result)
            progress(i, result.status, result.detail)
        if mode == "merged":
            # Never silently create an incomplete combined document.
            if len(staged) != len(sources):
                for i, result in enumerate(records):
                    if result.status == "Preparado":
                        result.status = "No guardado"
                        result.detail = "No se genera un PDF incompleto. Corrige o quita los archivos con error."
                        progress(i, result.status, result.detail)
            else:
                writer = PdfWriter()
                try:
                    for pdf in staged:
                        writer.append(str(pdf), import_outline=False)
                    combined = root / "combined.pdf"
                    writer.write(str(combined))
                    _validate_pdf(combined)
                    output = save_unique(combined, dest or sources[0].parent, name)
                    outputs.append(output)
                    for i, result in enumerate(records):
                        result.status = "Listo"
                        result.detail = str(output)
                        progress(i, result.status, result.detail)
                except Exception as exc:
                    for i, result in enumerate(records):
                        result.status = "Error"
                        result.detail = f"No se pudo guardar el PDF conjunto: {exc}"
                        progress(i, result.status, result.detail)
                finally:
                    writer.close()
    return BatchResult(records, outputs)
