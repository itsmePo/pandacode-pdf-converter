import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from pypdf import PdfReader, PdfWriter
from converter import *

class Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.out = self.root / "salida"
    def tearDown(self):
        self.temp.cleanup()
    def pdf(self, name, n=1, width=100):
        p = self.root / name
        w = PdfWriter()
        for i in range(n): w.add_blank_page(width+i, 200)
        w.write(str(p)); w.close()
        return p
    def test_merge_order(self):
        a,b = self.pdf("a.pdf",2,123),self.pdf("b.pdf",1,555)
        res=run_batch([b,a],"merged",self.out,"Todo")
        self.assertEqual(len(res.outputs),1)
        widths=[int(p.mediabox.width) for p in PdfReader(res.outputs[0]).pages]
        self.assertEqual(widths,[555,123,124])
    def test_no_overwrite(self):
        a=self.pdf("a.pdf")
        before=a.read_bytes()
        res=run_batch([a],"individual",None)
        self.assertEqual(res.outputs[0].name,"a (1).pdf")
        self.assertEqual(a.read_bytes(),before)
        self.assertEqual(len(PdfReader(res.outputs[0]).pages),1)
    def test_duplicate_and_recursive(self):
        sub=self.root/"sub"; sub.mkdir()
        a=self.pdf("a.pdf")
        (sub/"z.pdf").write_bytes(a.read_bytes())
        (sub/"junk.exe").write_text("x")
        paths,skipped=collect([a,self.root,self.root/"missing.pdf"])
        self.assertEqual(len(paths),2)
        self.assertEqual(len(skipped),1)
    def test_images(self):
        p=self.root/"foto á ü.png"
        Image.new("RGBA",(640,300),(200,10,20,127)).save(p)
        res=run_batch([p],"individual",self.out)
        self.assertEqual(len(res.outputs),1, res.items)
        page=PdfReader(res.outputs[0]).pages[0]
        self.assertGreater(page.mediabox.width,page.mediabox.height)
    def test_tiff(self):
        p=self.root/"multipagina.tiff"
        Image.new("RGB",(50,100),"red").save(p,save_all=True,append_images=[Image.new("RGB",(100,50),"blue")])
        res=run_batch([p],"individual",self.out)
        self.assertEqual(len(res.outputs),1,res.items)
        self.assertEqual(len(PdfReader(res.outputs[0]).pages),2)
    def test_failed_merge(self):
        a=self.pdf("a.pdf")
        b=self.root/"b.pdf"; b.write_bytes(b"corrupt")
        res=run_batch([a,b],"merged",self.out,"Todo")
        self.assertFalse(res.outputs)
        self.assertEqual([x.status for x in res.items],["No guardado","Error"])
    def test_individual_partial(self):
        a=self.pdf("a.pdf")
        b=self.root/"b.pdf"; b.write_bytes(b"corrupt")
        res=run_batch([b,a],"individual",self.out)
        self.assertEqual(len(res.outputs),1)
        self.assertEqual([x.status for x in res.items],["Error","Listo"])
    def test_password(self):
        p=self.root/"locked.pdf"
        w=PdfWriter(); w.add_blank_page(100,100); w.encrypt("secret"); w.write(str(p)); w.close()
        res=run_batch([p],"individual",self.out)
        self.assertFalse(res.outputs)
        self.assertIn("contraseña",res.items[0].detail)
    def test_clean_name(self):
        for bad in ["../other","", "CON", "a:b","NUL.pdf"]:
            with self.assertRaises(ConversionError): clean_name(bad)
        self.assertEqual(clean_name(" Tema.pdf "), "Tema")
    def test_missing_office(self):
        p=self.root/"a.docx"; p.write_bytes(b"x")
        res=run_batch([p],"individual",self.out)
        self.assertIn("Falta LibreOffice",res.items[0].detail)
    def test_office_extensions(self):
        for extension in ".ppt .pptx .pps .ppsx .pptm .ppsm .pot .potx .potm .doc .docx .docm .dot .dotx .dotm .xls .xlsx .xlsm .xlsb .xlt .xltx .xltm .odt .odp .ods .sxw .sxi .sxc .stw .sti .stc .odg .sxd .otg .std".split():
            with self.subTest(extension=extension):
                self.assertIn(extension, OFFICE)
        # A misspelt or arbitrary extension is not silently interpreted as an Office file.
        self.assertNotIn(".psx", OFFICE)
        self.assertNotIn(".ppts", OFFICE)

    def test_real_office_legacy_and_slideshows(self):
        import subprocess
        office = find_office()
        if not office:
            if os.environ.get("PANDACODE_REQUIRE_OFFICE") == "1":
                self.fail("LibreOffice obligatorio en CI")
            self.skipTest("LibreOffice no instalado")
        try:
            from pptx import Presentation
            from docx import Document
            from openpyxl import Workbook
        except ImportError:
            if os.environ.get("PANDACODE_REQUIRE_OFFICE") == "1":
                self.fail("Generadores de muestras obligatorios en CI")
            self.skipTest("Generadores de muestras no instalados")
        slide = self.root / "Diapositivas.pptx"
        pres = Presentation()
        for title in ("Pandacode primera", "Pandacode segunda"):
            pres.slides.add_slide(pres.slide_layouts[0]).shapes.title.text = title
        pres.save(slide)
        doc = self.root / "Documento.docx"
        d = Document()
        d.add_paragraph("Pandacode documento")
        d.save(doc)
        sheet = self.root / "Tabla.xlsx"
        wb = Workbook()
        wb.active["A1"] = "Pandacode tabla"
        wb.save(sheet)
        samples = [
            (slide, "ppt:MS PowerPoint 97", 2),
            (slide, "pps:MS PowerPoint 97 AutoPlay", 2),
            (slide, "ppsx:Impress MS PowerPoint 2007 XML AutoPlay", 2),
            (slide, "potx:Impress MS PowerPoint 2007 XML Template", 2),
            (doc, "doc:MS Word 97", 1),
            (doc, "odt:writer8", 1),
            (sheet, "xls:MS Excel 97", 1),
            (sheet, "ods:calc8", 1),
        ]
        for index, (source, spec, count) in enumerate(samples):
            extension = spec.split(":", 1)[0]
            with self.subTest(format=extension):
                # Write genuine files using the official export filters, never just rename.
                stage = self.root / ("fixture-" + str(index))
                stage.mkdir()
                profile = stage / "profile"
                process = subprocess.run(
                    [office, "-env:UserInstallation=" + profile.as_uri(), "--headless", "--convert-to", spec, "--outdir", str(stage), str(source)],
                    capture_output=True, timeout=90)
                fixture = stage / (source.stem + "." + extension)
                self.assertTrue(fixture.is_file(), (process.stdout, process.stderr))
                original = fixture.read_bytes()
                result = run_batch([fixture], "individual", self.out, office=office)
                self.assertEqual(len(result.outputs), 1, (extension, result.items))
                pages = PdfReader(result.outputs[0]).pages
                self.assertEqual(len(pages), count, extension)
                self.assertIn("Pandacode", " ".join(page.extract_text() for page in pages))
                self.assertEqual(fixture.read_bytes(), original)
    def test_legacy_openoffice_xml(self):
        from zipfile import ZipFile, ZIP_STORED
        office = find_office()
        if not office:
            if os.environ.get("PANDACODE_REQUIRE_OFFICE") == "1":
                self.fail("LibreOffice obligatorio en CI")
            self.skipTest("LibreOffice no instalado")
        # LibreOffice imports these obsolete formats but its export filters
        # can be unavailable. Construct genuine legacy XML packages instead.
        slides = "".join(
            f'<draw:page draw:name="Slide {i}"><draw:text-box svg:x="1cm" svg:y="1cm" svg:width="10cm" svg:height="2cm"><text:p>Pandacode {i}</text:p></draw:text-box></draw:page>'
            for i in (1, 2))
        samples = [
            ("sxw", "writer", "text", "<text:p>Pandacode documento</text:p>", 1),
            ("sxc", "calc", "spreadsheet", '<table:table table:name="Tabla"><table:table-row><table:table-cell table:value-type="string"><text:p>Pandacode tabla</text:p></table:table-cell></table:table-row></table:table>', 1),
            ("sxi", "impress", "presentation", slides, 2),
        ]
        for extension, app, cls, body, count in samples:
            with self.subTest(format=extension):
                mime = "application/vnd.sun.xml." + app
                manifest = (
                    '<manifest:manifest xmlns:manifest="http://openoffice.org/2001/manifest">'
                    f'<manifest:file-entry manifest:media-type="{mime}" manifest:full-path="/"/>'
                    '<manifest:file-entry manifest:media-type="text/xml" manifest:full-path="content.xml"/>'
                    '</manifest:manifest>')
                content = (
                    '<office:document-content xmlns:office="http://openoffice.org/2000/office" '
                    'xmlns:text="http://openoffice.org/2000/text" xmlns:table="http://openoffice.org/2000/table" '
                    'xmlns:draw="http://openoffice.org/2000/drawing" xmlns:svg="http://www.w3.org/2000/svg" '
                    f'office:version="1.0" office:class="{cls}"><office:automatic-styles/>'
                    f'<office:body>{body}</office:body></office:document-content>')
                fixture = self.root / ("OpenOffice." + extension)
                with ZipFile(fixture, "w") as archive:
                    archive.writestr("mimetype", mime, compress_type=ZIP_STORED)
                    archive.writestr("META-INF/manifest.xml", manifest)
                    archive.writestr("content.xml", content)
                original = fixture.read_bytes()
                result = run_batch([fixture], "individual", self.out, office=office)
                self.assertEqual(len(result.outputs), 1, (extension, result.items))
                pages = PdfReader(result.outputs[0]).pages
                self.assertEqual(len(pages), count, extension)
                self.assertIn("Pandacode", " ".join(page.extract_text() for page in pages))
                self.assertEqual(fixture.read_bytes(), original)
    def test_real_office(self):
        office=find_office()
        if not office:
            if os.environ.get("PANDACODE_REQUIRE_OFFICE") == "1":
                self.fail("LibreOffice obligatorio en CI")
            self.skipTest("LibreOffice no instalado")
        try:
            from docx import Document
            from pptx import Presentation
            from openpyxl import Workbook
        except ImportError:
            if os.environ.get("PANDACODE_REQUIRE_OFFICE") == "1":
                self.fail("Generadores de muestras obligatorios en CI")
            self.skipTest("Generadores de muestras no instalados")
        a=self.root/"Presentación.pptx"
        pres=Presentation()
        for phrase in ["Primera diapositiva","Segunda diapositiva"]:
            slide=pres.slides.add_slide(pres.slide_layouts[0])
            slide.shapes.title.text=phrase
        pres.save(a)
        b=self.root/"Documento.docx"; doc=Document(); doc.add_paragraph("Texto de prueba"); doc.save(b)
        c=self.root/"Tabla.xlsx"; wb=Workbook(); wb.active["A1"]="Datos de prueba"; wb.save(c)
        d=self.root/"Texto.txt"; d.write_text("Hola, prueba de texto.", encoding="utf-8")
        e=self.root/"Presentación abierta.odp"
        import subprocess
        profile=self.root/"profile-export"
        subprocess.run([office,"-env:UserInstallation="+profile.as_uri(),"--headless","--convert-to","odp","--outdir",str(self.root),str(a)],check=True,capture_output=True,timeout=60)
        (self.root/"Presentación.odp").rename(e)
        files=[a,b,c,d,e]
        hashes=[p.read_bytes() for p in files]
        res=run_batch(files,"individual",self.out,office=office)
        self.assertEqual(len(res.outputs),5,res.items)
        self.assertEqual(len(PdfReader(res.outputs[0]).pages),2)
        self.assertEqual(len(PdfReader(res.outputs[4]).pages),2)
        self.assertEqual([p.read_bytes() for p in files],hashes)
        # Mixed formats with existing PDF + image, order checked via number of pages/text.
        img=self.root/"sample.png"; Image.new("RGB",(80,100),"blue").save(img)
        res=run_batch([a,img,b],"merged",self.out,"Mixto",office=office)
        self.assertEqual(len(res.outputs),1,res.items)
        pages=PdfReader(res.outputs[0]).pages
        self.assertEqual(len(pages),4)
        self.assertIn("Primera",pages[0].extract_text())
        self.assertIn("Texto de prueba",pages[-1].extract_text())

if __name__=="__main__":
    unittest.main(verbosity=2)
