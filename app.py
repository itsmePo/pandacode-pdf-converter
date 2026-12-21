"""Pandacode PDF Converter — Windows desktop interface."""
from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, messagebox

from converter import OFFICE, SUPPORTED, collect, clean_name, find_office, run_batch

try:
    from tkinterdnd2 import TkinterDnD, DND_FILES
except ImportError:
    TkinterDnD = None

BG = "#f4f6fa"
INK = "#172338"
MUTED = "#53657b"
BLUE = "#2357c8"

class App:
    def __init__(self):
        try:
            self.root = TkinterDnD.Tk() if TkinterDnD else tk.Tk()
            self.dnd = TkinterDnD is not None
        except tk.TclError:
            self.root = tk.Tk()
            self.dnd = False
        self.root.title("Pandacode PDF Converter")
        # Leave room for the Windows taskbar and title bar at small resolutions.
        width = min(850, max(320, self.root.winfo_screenwidth() - 40))
        height = min(650, max(260, self.root.winfo_screenheight() - 100))
        self.root.geometry(f"{width}x{height}")
        self.root.minsize(min(560, width), min(420, height))
        self.root.configure(bg=BG)
        self.files: list[Path] = []
        self.details: dict[int, str] = {}
        self.statuses: dict[int, str] = {}
        self.outputs: list[Path] = []
        self.events = queue.Queue()
        self.busy = False
        self.finished = 0
        self.mode = tk.StringVar(value="individual")
        self.name = tk.StringVar(value="Documento completo")
        self.dest = tk.StringVar(value="")
        self.summary = tk.StringVar(value="Añade los archivos que quieres convertir.")
        self.destination_text = tk.StringVar(value="Junto a los originales")
        self.office_text = tk.StringVar()
        self.office = find_office()
        self.make_ui()
        self.refresh_office()
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def make_ui(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 10), background=BG, foreground=INK)
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG)
        style.configure("Title.TLabel", font=("Segoe UI", 20, "bold"), foreground=INK)
        style.configure("Muted.TLabel", foreground=MUTED)
        style.configure("TButton", padding=(8,5), background="#ffffff")
        style.configure("Primary.TButton", font=("Segoe UI", 12, "bold"), padding=8, background=BLUE, foreground="white")
        style.map("Primary.TButton", background=[("disabled","#9aa8c2"),("active","#1947ac")], foreground=[("disabled","#ffffff")])
        style.configure("Treeview", rowheight=25, fieldbackground="white", background="white")
        style.configure("Treeview.Heading", font=("Segoe UI",10,"bold"), background="#e6ebf4")
        style.map("Treeview", background=[("selected","#dce8ff")], foreground=[("selected",INK)])
        style.configure("Horizontal.TProgressbar", background=BLUE, troughcolor="#e1e6ef")
        # Allocate the fixed action strip before the variable-height content.
        # The primary action cannot be pushed below the viewport by a long list.
        header = ttk.Frame(self.root, padding=(12, 10, 12, 0))
        header.pack(side="top", fill="x")
        ttk.Label(header, text="Pandacode PDF Converter", style="Title.TLabel").pack(anchor="w")
        actions = ttk.Frame(header)
        actions.pack(fill="x", pady=(5, 6))
        self.convert_button = ttk.Button(actions, text="Convertir a PDF", style="Primary.TButton", command=self.start)
        self.convert_button.pack(side="left", fill="x", expand=True)
        self.open_button = ttk.Button(actions, text="Abrir resultados", command=self.open_results, state="disabled")
        self.open_button.pack(side="right", padx=(6, 0), fill="y")
        self.root.bind("<Control-Return>", lambda _: self.start() if not self.busy else None)

        # Status is also allocated before the body, at the opposite edge.
        footer = ttk.Frame(self.root, padding=(12, 2, 12, 10))
        footer.pack(side="bottom", fill="x")
        ttk.Label(footer, textvariable=self.summary, style="Muted.TLabel", wraplength=510).pack(anchor="w")
        self.bar = ttk.Progressbar(footer, mode="determinate", maximum=100)
        self.bar.pack(fill="x", pady=(3, 0))

        main = ttk.Frame(self.root, padding=(12, 2, 12, 2))
        main.pack(fill="both", expand=True)
        drop = tk.Label(main, text="＋  Arrastra archivos o carpetas aquí" if self.dnd else "＋  Selecciona archivos o carpetas", bg="#e8efff", fg=BLUE, font=("Segoe UI",13,"bold"), pady=8, cursor="hand2")
        drop.pack(fill="x")
        drop.bind("<Button-1>", lambda _: self.add_files())
        if self.dnd:
            for widget in (drop, self.root):
                widget.drop_target_register(DND_FILES)
                widget.dnd_bind("<<Drop>>", self.drop_files)
        controls = ttk.Frame(main)
        controls.pack(fill="x", pady=(5,5))
        self.buttons = []
        def btn(parent, text, cmd):
            b = ttk.Button(parent, text=text, command=cmd)
            b.pack(side="left", padx=(0,5))
            self.buttons.append(b)
            return b
        btn(controls, "Añadir archivos", self.add_files)
        btn(controls, "Añadir carpeta", self.add_folder)
        btn(controls, "Quitar", self.remove)
        btn(controls, "Vaciar", self.clear)
        listing = ttk.Frame(main)
        # Pack settings before allocating the remaining height to the list.
        self.tree = ttk.Treeview(listing, columns=("name","status"), show="headings", selectmode="extended", height=3)
        self.tree.heading("name", text="Archivo (en orden)")
        self.tree.heading("status", text="Estado")
        self.tree.column("name", width=450, minwidth=170, stretch=True)
        self.tree.column("status", width=115, minwidth=100, stretch=False)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(listing, orient="vertical", command=self.tree.yview)
        scroll.pack(side="left", fill="y")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.bind("<Double-1>", self.show_detail)
        self.tree.tag_configure("Error", foreground="#b32232")
        self.tree.tag_configure("Listo", foreground="#16734a")
        moves = ttk.Frame(listing)
        moves.pack(side="left", padx=(8,0), anchor="n")
        for label, direction in (("↑ Subir",-1),("↓ Bajar",1)):
            b = ttk.Button(moves, text=label, command=lambda d=direction:self.move(d))
            b.pack(fill="x", pady=(0,5))
            self.buttons.append(b)
        settings = ttk.Frame(main)
        settings.pack(side="bottom", fill="x", pady=(5, 0))
        ttk.Separator(settings).pack(fill="x")
        ttk.Label(settings, text="Resultado", font=("Segoe UI",11,"bold")).pack(anchor="w", pady=(3,1))
        self.individual = ttk.Radiobutton(settings, text="Un PDF por archivo", value="individual", variable=self.mode, command=self.update_mode)
        self.individual.pack(anchor="w")
        self.merged = ttk.Radiobutton(settings, text="Un único PDF con todos los archivos", value="merged", variable=self.mode, command=self.update_mode)
        self.merged.pack(anchor="w")
        namerow = ttk.Frame(settings)
        namerow.pack(fill="x", pady=(2,4))
        ttk.Label(namerow, text="Nombre del PDF: ").pack(side="left")
        self.name_entry = ttk.Entry(namerow, textvariable=self.name)
        self.name_entry.pack(side="left", fill="x", expand=True)
        folder = ttk.Frame(settings)
        folder.pack(fill="x", pady=(0,4))
        ttk.Label(folder,text="Guardar en: ").pack(side="left")
        ttk.Label(folder,textvariable=self.destination_text, style="Muted.TLabel", wraplength=255).pack(side="left",fill="x",expand=True)
        self.destination_button = btn(folder,"Cambiar",self.pick_destination)
        btn(folder,"Originales",self.reset_destination)
        office_row = ttk.Frame(settings)
        office_row.pack(fill="x")
        ttk.Label(office_row,textvariable=self.office_text,style="Muted.TLabel",wraplength=300).pack(side="left")
        btn(office_row,"Comprobar motor",self.refresh_office)
        listing.pack(fill="both", expand=True)
        self.update_mode()
        if self.dnd:
            self.tree.drop_target_register(DND_FILES)
            self.tree.dnd_bind("<<Drop>>", self.drop_files)

    def refresh_office(self):
        self.office = find_office()
        self.office_text.set("Motor de documentos: LibreOffice disponible" if self.office else "LibreOffice no detectado. Las imágenes y PDF sí funcionan.")

    def update_mode(self):
        self.name_entry.configure(state="normal" if self.mode.get()=="merged" and not self.busy else "disabled")
        if not self.dest.get():
            self.destination_text.set("Carpeta del primer archivo" if self.mode.get()=="merged" else "Junto a los originales")

    def add(self, paths):
        if self.busy: return
        collected, skipped = collect(paths)
        existing = {os.path.normcase(str(p.resolve())) for p in self.files}
        self.files.extend(p for p in collected if os.path.normcase(str(p.resolve())) not in existing)
        self.reset_results()
        if skipped:
            messagebox.showwarning("Archivos omitidos", f"No se añadieron {len(skipped)} elementos incompatibles o inaccesibles.\n\n" + "\n".join(skipped[:8]))
        elif not collected:
            self.summary.set("No hay archivos compatibles en la selección.")

    def add_files(self):
        if self.busy: return
        paths = filedialog.askopenfilenames(title="Selecciona los archivos", filetypes=[("Archivos compatibles"," ".join("*"+ext for ext in sorted(SUPPORTED))),("Todos los archivos","*.*")])
        if paths: self.add(paths)

    def add_folder(self):
        if self.busy: return
        path = filedialog.askdirectory(title="Añadir carpeta (incluye subcarpetas)")
        if path: self.add([path])

    def drop_files(self, event):
        if not self.busy:
            self.add(self.root.tk.splitlist(event.data))
        return "copy"

    def selected(self):
        return sorted(int(x) for x in self.tree.selection())

    def reset_results(self):
        self.details.clear()
        self.statuses.clear()
        self.outputs.clear()
        self.bar["value"]=0
        self.open_button.configure(state="disabled")
        self.render()
        self.summary.set(f"{len(self.files)} archivos seleccionados" if self.files else "Añade los archivos que quieres convertir.")

    def render(self):
        self.tree.delete(*self.tree.get_children())
        for i,p in enumerate(self.files):
            status=self.statuses.get(i,"Pendiente")
            self.tree.insert("", "end", iid=str(i),values=(p.name,status),tags=(status,))

    def remove(self):
        if self.busy: return
        selection = set(self.selected())
        self.files=[p for i,p in enumerate(self.files) if i not in selection]
        self.reset_results()

    def clear(self):
        if not self.busy:
            self.files.clear()
            self.reset_results()

    def move(self, direction):
        if self.busy: return
        selected=set(self.selected())
        if not selected: return
        for i in sorted(selected, reverse=direction>0):
            j=i+direction
            if 0<=j<len(self.files) and j not in selected:
                self.files[i],self.files[j]=self.files[j],self.files[i]
                selected.remove(i)
                selected.add(j)
        self.reset_results()
        self.tree.selection_set(*(str(i) for i in selected))

    def show_detail(self,event=None):
        row=self.tree.identify_row(event.y) if event else self.tree.focus()
        if row:
            i=int(row)
            messagebox.showinfo("Detalle del archivo",f"{self.files[i]}\n\n{self.statuses.get(i,'Pendiente')}\n{self.details.get(i,'')}")

    def pick_destination(self):
        folder=filedialog.askdirectory(title="Carpeta para los PDF")
        if folder:
            self.dest.set(folder)
            self.destination_text.set(folder)

    def reset_destination(self):
        self.dest.set("")
        self.update_mode()

    def set_busy(self, busy):
        self.busy=busy
        for b in self.buttons+[self.individual,self.merged,self.convert_button]:
            b.configure(state="disabled" if busy else "normal")
        self.update_mode()

    def start(self):
        if self.busy:
            return
        if not self.files:
            messagebox.showinfo("Añade archivos","Primero selecciona uno o varios archivos.")
            return
        self.refresh_office()
        if not self.office and any(f.suffix.lower() in OFFICE for f in self.files):
            messagebox.showwarning("Falta LibreOffice","Instala LibreOffice para convertir documentos, presentaciones y hojas de cálculo.\n\nPuedes volver a pulsar Comprobar motor cuando termine la instalación.")
            return
        mode=self.mode.get()
        name=self.name.get()
        if mode=="merged":
            try: name=clean_name(name)
            except Exception as e:
                messagebox.showwarning("Nombre incorrecto",str(e))
                return
        dest=Path(self.dest.get()) if self.dest.get() else None
        self.reset_results()
        self.finished=0
        self.set_busy(True)
        self.summary.set("Convirtiendo… Puedes dejar la ventana abierta.")
        def worker():
            try:
                res=run_batch(list(self.files),mode,dest,name,self.office,lambda i,s,d:self.events.put(("progress",i,s,d)))
                self.events.put(("done",res))
            except Exception as exc:
                self.events.put(("fatal",str(exc)))
        threading.Thread(target=worker,daemon=True).start()
        self.root.after(70,self.poll)

    def poll(self):
        try:
            while True:
                event=self.events.get_nowait()
                if event[0]=="progress":
                    _,i,status,detail=event
                    self.statuses[i]=status
                    self.details[i]=detail
                    self.tree.item(str(i),values=(self.files[i].name,status),tags=(status,))
                    if status!="Convirtiendo…":
                        self.finished=sum(s not in ("Convirtiendo…","Pendiente") for s in self.statuses.values())
                        self.bar["value"]=100*self.finished/len(self.files)
                    self.summary.set(f"Procesados: {self.finished}/{len(self.files)}" + (" · Preparando PDF final…" if self.finished==len(self.files) and self.mode.get()=="merged" else ""))
                elif event[0]=="done":
                    self.set_busy(False)
                    res=event[1]
                    self.outputs=res.outputs
                    failures=sum(x.status=="Error" for x in res.items)
                    self.summary.set(f"Terminado: {len(self.outputs)} PDF guardados · {failures} errores")
                    self.open_button.configure(state="normal" if self.outputs else "disabled")
                    if failures:
                        messagebox.showwarning("Conversión con errores",f"{failures} archivos con error. Se han guardado {len(self.outputs)} PDF.\n\nHaz doble clic en una fila para ver el detalle.")
                    else:
                        messagebox.showinfo("Conversión terminada",f"Se han guardado {len(self.outputs)} PDF correctamente.")
                    return
                elif event[0]=="fatal":
                    self.set_busy(False)
                    self.summary.set("No se pudo completar la conversión.")
                    messagebox.showerror("Error",event[1])
                    return
        except queue.Empty:
            self.root.after(70,self.poll)

    def open_results(self):
        if not self.outputs: return
        folders=list(dict.fromkeys(p.parent for p in self.outputs))
        try:
            if len(folders)>1:
                messagebox.showinfo("Varias carpetas",f"Los PDF se han guardado en {len(folders)} carpetas. Se abrirá la primera. Puedes ver cada ruta con doble clic en su fila.")
            path=str(folders[0])
            if sys.platform=="win32": os.startfile(path)
            elif sys.platform=="darwin": subprocess.Popen(["open",path])
            else: subprocess.Popen(["xdg-open",path])
        except OSError as e:
            messagebox.showerror("No se pudo abrir la carpeta",str(e))

    def close(self):
        if self.busy:
            messagebox.showinfo("Conversión en curso","Espera a que termine antes de cerrar el programa.")
        else: self.root.destroy()

def self_test(report: Path, require_office: bool = False) -> int:
    """Smoke test for the frozen executable; reports to a file (no console needed)."""
    import tempfile
    import traceback
    from PIL import Image
    from pypdf import PdfReader
    app = None
    try:
        app = App()
        # Exercise the actual mapped GUI at a small and a normal window size.
        # A previous beta rendered the conversion action below the client area.
        for width, height in ((640, 480), (800, 600)):
            app.root.geometry(f"{width}x{height}+0+0")
            app.root.update()
            root = app.root
            for widget in (app.convert_button, app.open_button, app.destination_button):
                if not widget.winfo_ismapped():
                    raise RuntimeError(f"Control oculto a {width}x{height}: {widget.cget('text')}")
                x = widget.winfo_rootx() - root.winfo_rootx()
                y = widget.winfo_rooty() - root.winfo_rooty()
                if not (x >= 0 and y >= 0 and x + widget.winfo_width() <= root.winfo_width()
                        and y + widget.winfo_height() <= root.winfo_height()):
                    raise RuntimeError(f"Control recortado a {width}x{height}: {widget.cget('text')}")
        app.root.withdraw()
        if not app.dnd:
            raise RuntimeError("TkinterDnD no disponible")
        app.root.update_idletasks()
        if require_office:
            expected = Path(sys.executable).resolve().parent / "LibreOffice" / "program"
            if not app.office or Path(app.office).resolve().parent != expected:
                raise RuntimeError("No se detectó LibreOffice incluido")
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            image = folder / "foto á.png"
            Image.new("RGB", (80, 100), "blue").save(image)
            files = [image]
            if require_office:
                document = folder / "texto á.txt"
                document.write_text("Pandacode prueba portable", encoding="utf-8")
                files.append(document)
            result = run_batch(files, "merged", folder, "Prueba", app.office)
            if len(result.outputs) != 1:
                raise RuntimeError(str(result.items))
            pages = PdfReader(result.outputs[0]).pages
            if len(pages) != len(files):
                raise RuntimeError("Número de páginas incorrecto")
            if require_office and "Pandacode prueba portable" not in pages[-1].extract_text():
                raise RuntimeError("Contenido de LibreOffice incorrecto")
        report.write_text("OK: interfaz 640x480 y 800x600, DnD, PDF, imagen" + (", LibreOffice incluido" if require_office else ""), encoding="utf-8")
        return 0
    except Exception:
        report.write_text(traceback.format_exc(), encoding="utf-8")
        return 1
    finally:
        if app:
            app.root.destroy()

if __name__=="__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--self-test":
        raise SystemExit(self_test(Path(sys.argv[2]), "--require-office" in sys.argv[3:]))
    App().root.mainloop()
