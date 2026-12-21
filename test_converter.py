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
