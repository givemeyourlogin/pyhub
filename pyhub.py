#!/usr/bin/env python3
"""PyHub - GUI do projektów Python, venvów, testów i szybkiego uruchamiania kodu (macOS, tkinter)."""
import bisect
import builtins
import codecs
import json
import keyword
import os
import queue
import re
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

__version__ = "1.0.0"

APP_DIR = Path.home() / ".pyhub"
CONFIG = APP_DIR / "projects.json"
HISTORY = APP_DIR / "history.json"
SCRATCH = APP_DIR / "scratch.py"
VENV = ".venv"
HISTORY_MAX = 30
SKIP_DIRS = {"venv", "__pycache__", "node_modules", "build", "dist", "site-packages"}
EDITORS = ["Sublime Text", "Visual Studio Code", "PyCharm", "PyCharm CE", "BBEdit",
           "CotEditor", "TextEdit", "Własny…"]
DEFAULT_TOOLS = [
    {"name": "Black (projekt)", "cmd": "{python} -m black ."},
    {"name": "Black (plik)", "cmd": "{python} -m black {file}"},
    {"name": "Ruff check", "cmd": "{python} -m ruff check ."},
]
SCRATCH_HINT = "# Wklej tutaj kod i kliknij ▶ Uruchom kod z pola (lub ⌘+Enter)\nprint('Hello from PyHub!')\n"

# --- kolorowanie składni ---
PY_KW = set(keyword.kwlist)
PY_BUILTINS = {n for n in dir(builtins) if not n.startswith("_")} - PY_KW
TOKEN_RE = re.compile(
    r"(?P<comment>#[^\n]*)"
    r"|(?P<string>(?:[rRbBuUfF]{1,2})?(?:\"\"\"[\s\S]*?(?:\"\"\"|\Z)|'''[\s\S]*?(?:'''|\Z)"
    r"|\"(?:\\.|[^\"\\\n])*\"?|'(?:\\.|[^'\\\n])*'?))"
    r"|(?P<number>\b\d+(?:\.\d+)?\b)"
    r"|(?P<word>[A-Za-z_][A-Za-z0-9_]*)"
)
SYNTAX_COLORS = {"kw": "#c586c0", "str": "#ce9178", "com": "#6a9955",
                 "num": "#b5cea8", "bi": "#dcdcaa", "defn": "#4fc1ff"}


def find_pythons():
    found = []
    for name in ("python3", "python3.14", "python3.13", "python3.12", "python3.11", "python3.10"):
        p = shutil.which(name)
        if p and p not in found:
            found.append(p)
    for p in ("/opt/homebrew/bin/python3", "/usr/local/bin/python3", "/usr/bin/python3"):
        if os.path.exists(p) and p not in found:
            found.append(p)
    return found or [sys.executable]


def list_py_files(root, limit=500):
    out = []
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in SKIP_DIRS]
        for f in files:
            if f.endswith(".py"):
                out.append(os.path.relpath(os.path.join(dirpath, f), root))
        if len(out) >= limit:
            break
    return sorted(out)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("PyHub")
        w = min(1200, self.winfo_screenwidth() - 80)
        h = min(900, self.winfo_screenheight() - 140)
        self._size = (w, h)
        self.geometry(f"{w}x{h}+40+40")
        self.minsize(800, 560)
        self.q = queue.Queue()
        self.proc = None
        self.t0 = 0.0
        self.files = []
        self._hl_job = None
        self.cfg = self.load()
        self.projects = self.cfg["projects"]
        self.history = self.load_history()
        self.build_ui()
        self.refresh_list()
        self.refresh_history()
        self.highlight()
        self.after(50, self.pump)

    # ---------- konfiguracja ----------
    def load(self):
        try:
            data = json.loads(CONFIG.read_text())
        except Exception:
            data = {}
        if isinstance(data, list):  # stary format
            data = {"projects": data}
        data.setdefault("projects", [])
        data.setdefault("editor", "Sublime Text")
        data.setdefault("tools", [dict(t) for t in DEFAULT_TOOLS])
        return data

    def save(self):
        APP_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG.write_text(json.dumps(self.cfg, indent=2, ensure_ascii=False))

    def load_history(self):
        try:
            return json.loads(HISTORY.read_text())[:HISTORY_MAX]
        except Exception:
            return []

    def save_history(self):
        APP_DIR.mkdir(parents=True, exist_ok=True)
        HISTORY.write_text(json.dumps(self.history, ensure_ascii=False))

    # ---------- UI ----------
    def build_ui(self):
        paned = ttk.PanedWindow(self, orient="horizontal")
        paned.pack(fill="both", expand=True)

        # --- lewa kolumna: projekty ---
        left = ttk.Frame(paned, padding=8)
        paned.add(left, weight=1)
        ttk.Label(left, text="Projekty", font=("", 13, "bold")).pack(anchor="w")
        self.listbox = tk.Listbox(left, exportselection=False, activestyle="none")
        self.listbox.pack(fill="both", expand=True, pady=6)
        self.listbox.bind("<<ListboxSelect>>", lambda e: self.on_project_select())
        ttk.Button(left, text="＋ Nowy projekt", command=self.new_project).pack(fill="x", pady=(4, 0))
        ttk.Button(left, text="📂 Dodaj istniejący folder", command=self.add_project).pack(fill="x", pady=2)
        ttk.Button(left, text="Usuń z listy", command=self.remove_project).pack(fill="x")

        # --- prawa kolumna ---
        right = ttk.Frame(paned, padding=8)
        paned.add(right, weight=5)

        self.info = ttk.Label(right, text="Wybierz projekt", font=("", 12, "bold"))
        self.info.pack(anchor="w")
        self.venv_lbl = ttk.Label(right, text="")
        self.venv_lbl.pack(anchor="w", pady=(0, 4))

        # Kod
        kod = ttk.LabelFrame(right, text="Kod", padding=6)
        kod.pack(fill="x", pady=3)
        ttk.Button(kod, text="📂 Przeglądaj…", command=self.browse).pack(side="left", padx=3)
        ttk.Button(kod, text="✏️ Edytuj", command=self.edit).pack(side="left", padx=3)
        ttk.Button(kod, text="＋ Nowy plik", command=self.new_file).pack(side="left", padx=3)
        ttk.Label(kod, text="  Edytor:").pack(side="left")
        values = list(EDITORS)
        if self.cfg["editor"] not in values:
            values.insert(0, self.cfg["editor"])
        self.editor = ttk.Combobox(kod, values=values, width=24, state="readonly")
        self.editor.set(self.cfg["editor"])
        self.editor.bind("<<ComboboxSelected>>", self.on_editor_change)
        self.editor.pack(side="left", padx=3)
        self.script_lbl = ttk.Label(kod, text="skrypt: -")
        self.script_lbl.pack(side="right", padx=6)

        # Uruchamianie
        run = ttk.LabelFrame(right, text="Uruchamianie", padding=6)
        run.pack(fill="x", pady=3)
        ttk.Button(run, text="▶ Uruchom plik", command=self.run_script).pack(side="left", padx=3)
        ttk.Button(run, text="■ Przerwij skrypt", command=self.stop).pack(side="left", padx=3)
        ttk.Button(run, text="✔ Testy", command=self.run_tests).pack(side="left", padx=3)
        ttk.Button(run, text="Terminal z venv", command=lambda: self.terminal(False)).pack(side="left", padx=(18, 3))
        ttk.Button(run, text="Python REPL z venv", command=lambda: self.terminal(True)).pack(side="left", padx=3)
        ttk.Button(run, text="Finder", command=self.open_folder).pack(side="left", padx=3)

        # Venv
        vb = ttk.LabelFrame(right, text="Środowisko wirtualne (.venv)", padding=6)
        vb.pack(fill="x", pady=3)
        self.interp = ttk.Combobox(vb, values=find_pythons(), width=36, state="readonly")
        self.interp.current(0)
        self.interp.grid(row=0, column=0, padx=3, sticky="w")
        ttk.Button(vb, text="Utwórz venv", command=self.create_venv).grid(row=0, column=1, padx=3)
        ttk.Button(vb, text="Usuń venv", command=self.delete_venv).grid(row=0, column=2, padx=3)
        ttk.Button(vb, text="pip list", command=lambda: self.pip("list")).grid(row=0, column=3, padx=3)
        ttk.Button(vb, text="Instaluj requirements.txt", command=self.install_reqs).grid(row=1, column=0, padx=3, pady=4, sticky="w")
        ttk.Button(vb, text="pip freeze → requirements", command=self.freeze).grid(row=1, column=1, columnspan=2, padx=3)
        self.pkg = ttk.Entry(vb, width=20)
        self.pkg.grid(row=1, column=3, padx=3)
        self.pkg.bind("<Return>", lambda e: self.install_pkg())
        ttk.Button(vb, text="pip install", command=self.install_pkg).grid(row=1, column=4, padx=3)

        # Narzędzia (konfigurowalne)
        self.tools_frame = ttk.LabelFrame(right, text="Narzędzia (działają w .venv projektu)", padding=6)
        self.tools_frame.pack(fill="x", pady=3)
        self.rebuild_tools()

        # Dół: zakładki + konsola
        vp = ttk.PanedWindow(right, orient="vertical")
        vp.pack(fill="both", expand=True, pady=(6, 0))

        nb = ttk.Notebook(vp)
        vp.add(nb, weight=2)

        # zakładka: pliki projektu
        tab_files = ttk.Frame(nb, padding=4)
        nb.add(tab_files, text="Pliki projektu")
        sb = ttk.Scrollbar(tab_files)
        sb.pack(side="right", fill="y")
        self.flist = tk.Listbox(tab_files, exportselection=False, activestyle="none", yscrollcommand=sb.set)
        self.flist.pack(fill="both", expand=True)
        sb.config(command=self.flist.yview)
        self.flist.bind("<<ListboxSelect>>", self.on_file_select)
        self.flist.bind("<Double-Button-1>", lambda e: self.edit())

        # zakładka: scratchpad
        tab_sc = ttk.Frame(nb, padding=4)
        nb.add(tab_sc, text="Scratchpad (wklej kod)")
        bar = ttk.Frame(tab_sc)
        bar.pack(fill="x", pady=(0, 4))
        ttk.Button(bar, text="▶ Uruchom kod z pola", command=self.run_scratch).pack(side="left", padx=3)
        ttk.Button(bar, text="■ Przerwij", command=self.stop).pack(side="left", padx=3)
        ttk.Button(bar, text="📋 Wklej ze schowka", command=self.paste_scratch).pack(side="left", padx=3)
        ttk.Button(bar, text="Wyczyść pole", command=self.clear_scratch).pack(side="left", padx=3)
        ttk.Button(bar, text="💾 Zapisz jako plik…", command=self.save_scratch).pack(side="left", padx=3)
        ssb = ttk.Scrollbar(tab_sc)
        ssb.pack(side="right", fill="y")
        self.scratch = tk.Text(tab_sc, font=("Menlo", 12), undo=True, wrap="none", yscrollcommand=ssb.set,
                               bg="#1e1e1e", fg="#d4d4d4", insertbackground="white",
                               selectbackground="#264f78", padx=6, pady=4)
        self.scratch.pack(fill="both", expand=True)
        ssb.config(command=self.scratch.yview)
        for tag, color in SYNTAX_COLORS.items():
            self.scratch.tag_config(tag, foreground=color)
        self.scratch.insert("1.0", SCRATCH_HINT)
        self.scratch.bind("<Command-Return>", lambda e: (self.run_scratch(), "break")[1])
        self.scratch.bind("<Control-Return>", lambda e: (self.run_scratch(), "break")[1])
        self.scratch.bind("<Return>", self.auto_indent)
        self.scratch.bind("<Tab>", lambda e: (self.scratch.insert("insert", "    "), "break")[1])
        self.scratch.bind("<KeyRelease>", lambda e: self.schedule_highlight())
        self.scratch.bind("<<Paste>>", lambda e: self.schedule_highlight())

        # zakładka: historia
        tab_h = ttk.Frame(nb, padding=4)
        nb.add(tab_h, text="Historia")
        hb = ttk.Frame(tab_h)
        hb.pack(fill="x", pady=(0, 4))
        ttk.Button(hb, text="Pokaż log", command=self.show_history_log).pack(side="left", padx=3)
        ttk.Button(hb, text="↻ Uruchom ponownie", command=self.rerun_history).pack(side="left", padx=3)
        ttk.Button(hb, text="Wyczyść historię", command=self.clear_history).pack(side="left", padx=3)
        hsb = ttk.Scrollbar(tab_h)
        hsb.pack(side="right", fill="y")
        self.hlist = tk.Listbox(tab_h, exportselection=False, activestyle="none", yscrollcommand=hsb.set)
        self.hlist.pack(fill="both", expand=True)
        hsb.config(command=self.hlist.yview)
        self.hlist.bind("<Double-Button-1>", lambda e: self.show_history_log())

        # konsola
        cf = ttk.Frame(vp)
        vp.add(cf, weight=3)
        top = ttk.Frame(cf)
        top.pack(fill="x", pady=(0, 3))
        self.status = ttk.Label(top, text="● Bezczynny", foreground="gray", font=("", 12, "bold"))
        self.status.pack(side="left")
        ttk.Button(top, text="Zapisz log…", command=self.save_log).pack(side="right", padx=3)
        ttk.Button(top, text="Wyczyść log", command=self.clear_log).pack(side="right", padx=3)
        ttk.Button(top, text="📋 Kopiuj log", command=self.copy_log).pack(side="right", padx=3)

        inp = ttk.Frame(cf)
        inp.pack(side="bottom", fill="x", pady=(3, 0))
        ttk.Label(inp, text="Wejście (stdin):").pack(side="left")
        self.stdin_entry = ttk.Entry(inp)
        self.stdin_entry.pack(side="left", fill="x", expand=True, padx=4)
        self.stdin_entry.bind("<Return>", self.send_input)
        ttk.Button(inp, text="Wyślij", command=self.send_input).pack(side="left")

        csb = ttk.Scrollbar(cf)
        csb.pack(side="right", fill="y")
        self.console = tk.Text(cf, bg="#1e1e1e", fg="#d4d4d4", font=("Menlo", 11), wrap="word",
                               state="disabled", yscrollcommand=csb.set)
        self.console.pack(fill="both", expand=True)
        csb.config(command=self.console.yview)
        self.console.tag_config("out", foreground="#d4d4d4")
        self.console.tag_config("err", foreground="#f48771")
        self.console.tag_config("info", foreground="#4fc1ff")

    # ---------- scratchpad: kolorowanie i wcięcia ----------
    def schedule_highlight(self):
        if self._hl_job:
            self.after_cancel(self._hl_job)
        self._hl_job = self.after(150, self.highlight)

    def highlight(self):
        self._hl_job = None
        t = self.scratch
        for tag in SYNTAX_COLORS:
            t.tag_remove(tag, "1.0", "end")
        text = t.get("1.0", "end-1c")
        starts = [0] + [m.end() for m in re.finditer("\n", text)]

        def idx(off):
            line = bisect.bisect_right(starts, off) - 1
            return f"{line + 1}.{off - starts[line]}"

        prev = None
        for m in TOKEN_RE.finditer(text):
            kind = m.lastgroup
            tag = None
            if kind == "word":
                w = m.group()
                if w in PY_KW:
                    tag = "kw"
                elif prev in ("def", "class"):
                    tag = "defn"
                elif w in PY_BUILTINS:
                    tag = "bi"
                prev = w
            else:
                tag = {"comment": "com", "string": "str", "number": "num"}[kind]
                prev = None
            if tag:
                t.tag_add(tag, idx(m.start()), idx(m.end()))

    def auto_indent(self, _e):
        t = self.scratch
        line = t.get("insert linestart", "insert")
        indent = re.match(r"[ \t]*", line).group()
        if line.rstrip().endswith(":"):
            indent += "    "
        t.insert("insert", "\n" + indent)
        t.see("insert")
        self.schedule_highlight()
        return "break"

    def clear_scratch(self):
        self.scratch.delete("1.0", "end")
        self.highlight()

    def paste_scratch(self):
        try:
            text = self.clipboard_get()
        except tk.TclError:
            return
        self.scratch.delete("1.0", "end")
        self.scratch.insert("1.0", text)
        self.highlight()

    # ---------- projekty ----------
    def cur(self):
        sel = self.listbox.curselection()
        return self.projects[sel[0]] if sel else None

    def need(self):
        p = self.cur()
        if not p:
            messagebox.showinfo("PyHub", "Najpierw wybierz projekt.")
        return p

    def refresh_list(self, select=None):
        self.listbox.delete(0, "end")
        for p in self.projects:
            self.listbox.insert("end", Path(p["path"]).name)
        if select is not None and self.projects:
            self.listbox.selection_clear(0, "end")
            self.listbox.selection_set(select)
        self.on_project_select()

    def on_project_select(self):
        self.refresh_info()
        self.refresh_files()

    def refresh_info(self):
        p = self.cur()
        if not p:
            self.info.config(text="Wybierz projekt")
            self.venv_lbl.config(text="")
            self.script_lbl.config(text="skrypt: -")
            return
        self.info.config(text=p["path"])
        py = self.venv_py(p)
        if py:
            try:
                ver = subprocess.run([py, "--version"], capture_output=True, text=True, timeout=5).stdout.strip()
            except Exception:
                ver = "?"
            self.venv_lbl.config(text=f"venv: ✅ .venv ({ver})")
        else:
            self.venv_lbl.config(text="venv: ❌ brak - kliknij „Utwórz venv”")
        self.script_lbl.config(text=f"skrypt: {p.get('main', 'main.py')}")

    def refresh_files(self):
        self.flist.delete(0, "end")
        self.files = []
        p = self.cur()
        if not p:
            return
        self.files = list_py_files(p["path"])
        for f in self.files:
            self.flist.insert("end", f)
        main = p.get("main")
        if main in self.files:
            self.flist.selection_set(self.files.index(main))

    def on_file_select(self, _e=None):
        p = self.cur()
        sel = self.flist.curselection()
        if p and sel:
            p["main"] = self.files[sel[0]]
            self.save()
            self.refresh_info()

    def add_project(self):
        d = filedialog.askdirectory(title="Wybierz folder projektu")
        if d and not any(p["path"] == d for p in self.projects):
            self.projects.append({"path": d, "main": "main.py"})
            self.save()
            self.refresh_list(len(self.projects) - 1)

    def new_project(self):
        parent = filedialog.askdirectory(title="Gdzie utworzyć projekt?")
        if not parent:
            return
        name = simpledialog.askstring("Nowy projekt", "Nazwa projektu:")
        if not name:
            return
        path = Path(parent) / name
        if path.exists():
            messagebox.showerror("PyHub", "Taki folder już istnieje.")
            return
        path.mkdir(parents=True)
        (path / "main.py").write_text('def main():\n    print("Hello from PyHub!")\n\n\nif __name__ == "__main__":\n    main()\n')
        self.projects.append({"path": str(path), "main": "main.py"})
        self.save()
        self.refresh_list(len(self.projects) - 1)
        self.create_venv()

    def remove_project(self):
        sel = self.listbox.curselection()
        if sel:
            del self.projects[sel[0]]
            self.save()
            self.refresh_list()

    # ---------- kod: przeglądaj / edytuj / nowy ----------
    def script_path(self, p):
        return os.path.join(p["path"], p.get("main", "main.py"))

    def browse(self):
        p = self.need()
        if not p:
            return
        f = filedialog.askopenfilename(initialdir=p["path"], filetypes=[("Python", "*.py"), ("Wszystkie", "*.*")])
        if not f:
            return
        try:
            f = str(Path(f).relative_to(p["path"]))
        except ValueError:
            pass  # plik spoza projektu - zostaje ścieżka bezwzględna
        p["main"] = f
        self.save()
        self.refresh_files()
        self.refresh_info()

    def on_editor_change(self, _e=None):
        choice = self.editor.get()
        if choice == "Własny…":
            f = filedialog.askopenfilename(title="Wybierz aplikację (.app)", initialdir="/Applications")
            if not f:
                self.editor.set(self.cfg["editor"])
                return
            choice = f
            vals = list(self.editor["values"])
            if f not in vals:
                vals.insert(0, f)
                self.editor["values"] = vals
            self.editor.set(f)
        self.cfg["editor"] = choice
        self.save()

    def open_in_editor(self, path):
        app = self.editor.get()
        r = subprocess.run(["open", "-a", app, str(path)], capture_output=True, text=True)
        if r.returncode != 0:
            messagebox.showwarning(
                "PyHub",
                f"Nie znaleziono edytora „{app}”.\nOtwieram plik w domyślnym edytorze tekstu.\n"
                "Wybierz inny edytor z listy lub „Własny…”.")
            subprocess.run(["open", "-t", str(path)])

    def edit(self):
        p = self.need()
        if not p:
            return
        path = self.script_path(p)
        if not os.path.exists(path):
            messagebox.showinfo("PyHub", f"Plik nie istnieje:\n{path}\nWybierz plik („Przeglądaj…”) albo utwórz nowy.")
            return
        self.open_in_editor(path)

    def new_file(self):
        p = self.need()
        if not p:
            return
        name = simpledialog.askstring("Nowy plik", "Nazwa pliku (np. app.py):")
        if not name:
            return
        if not name.endswith(".py"):
            name += ".py"
        path = Path(p["path"]) / name
        if path.exists():
            messagebox.showerror("PyHub", "Taki plik już istnieje.")
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('print("Hello!")\n')
        p["main"] = name
        self.save()
        self.refresh_files()
        self.refresh_info()
        self.open_in_editor(path)

    def open_folder(self):
        p = self.need()
        if p:
            subprocess.run(["open", p["path"]])

    # ---------- venv / pip ----------
    def venv_py(self, p):
        py = Path(p["path"]) / VENV / "bin" / "python"
        return str(py) if py.exists() else None

    def python_for(self, p):
        return (self.venv_py(p) if p else None) or self.interp.get()

    def create_venv(self):
        p = self.need()
        if not p:
            return
        if self.venv_py(p):
            messagebox.showinfo("PyHub", "venv już istnieje.")
            return
        self.run([self.interp.get(), "-m", "venv", VENV], p["path"], "Tworzenie .venv")

    def delete_venv(self):
        p = self.need()
        if p and self.venv_py(p) and messagebox.askyesno("PyHub", "Usunąć .venv?"):
            shutil.rmtree(Path(p["path"]) / VENV, ignore_errors=True)
            self.log("[usunięto .venv]\n", "info")
            self.refresh_info()

    def pip(self, *args):
        p = self.need()
        if not p:
            return
        if not self.venv_py(p):
            messagebox.showinfo("PyHub", "Najpierw utwórz venv.")
            return
        self.run([self.venv_py(p), "-m", "pip", *args], p["path"], "pip " + " ".join(args))

    def install_reqs(self):
        p = self.need()
        if not p:
            return
        if (Path(p["path"]) / "requirements.txt").exists():
            self.pip("install", "-r", "requirements.txt")
        else:
            messagebox.showinfo("PyHub", "Brak requirements.txt w projekcie.")

    def install_pkg(self):
        pkgs = self.pkg.get().split()
        if pkgs:
            self.pip("install", *pkgs)
            self.pkg.delete(0, "end")

    def freeze(self):
        p = self.need()
        if not p or not self.venv_py(p):
            return
        out = subprocess.run([self.venv_py(p), "-m", "pip", "freeze"], capture_output=True, text=True)
        (Path(p["path"]) / "requirements.txt").write_text(out.stdout)
        self.log("[zapisano requirements.txt]\n", "info")

    # ---------- narzędzia (black, ruff, ...) ----------
    def rebuild_tools(self):
        for w in self.tools_frame.winfo_children():
            w.destroy()
        for t in self.cfg["tools"]:
            ttk.Button(self.tools_frame, text=t["name"],
                       command=lambda t=t: self.run_tool(t)).pack(side="left", padx=3)
        ttk.Button(self.tools_frame, text="⚙ Edytuj narzędzia…", command=self.edit_tools).pack(side="right", padx=3)

    def run_tool(self, tool):
        p = self.need()
        if not p:
            return
        py = self.venv_py(p)
        if not py:
            messagebox.showinfo("PyHub", "Narzędzia działają w .venv - najpierw utwórz venv.")
            return
        file = self.script_path(p)
        try:
            toks = shlex.split(tool["cmd"])
        except ValueError as e:
            messagebox.showerror("PyHub", f"Błędne polecenie: {e}")
            return
        if "{file}" in tool["cmd"] and not os.path.exists(file):
            messagebox.showinfo("PyHub", f"Plik nie istnieje:\n{file}")
            return
        # polecenia „{python} -m moduł”: sprawdź, czy moduł jest zainstalowany
        if len(toks) >= 3 and toks[0] == "{python}" and toks[1] == "-m":
            mod = toks[2]
            try:
                ok = subprocess.run([py, "-m", mod, "--version"], capture_output=True, timeout=20).returncode == 0
            except Exception:
                ok = False
            if not ok:
                if messagebox.askyesno("PyHub", f"Moduł „{mod}” nie jest zainstalowany w .venv.\nZainstalować teraz?\n"
                                                "(po instalacji kliknij przycisk jeszcze raz)"):
                    self.run([py, "-m", "pip", "install", mod], p["path"], f"Instalacja {mod}")
                return
        cmd = [t.replace("{python}", py).replace("{file}", file).replace("{project}", p["path"]) for t in toks]
        self.run(cmd, p["path"], tool["name"])

    def edit_tools(self):
        win = tk.Toplevel(self)
        win.title("Narzędzia")
        win.geometry("680x400")
        win.transient(self)
        tools = self.cfg["tools"]
        lb = tk.Listbox(win, exportselection=False, activestyle="none")
        lb.pack(fill="both", expand=True, padx=8, pady=8)
        ttk.Label(win, text="Nazwa przycisku:").pack(anchor="w", padx=8)
        name = ttk.Entry(win)
        name.pack(fill="x", padx=8, pady=(0, 6))
        ttk.Label(win, text="Polecenie - dostępne: {python} {file} {project}   np.  {python} -m black .").pack(anchor="w", padx=8)
        cmd = ttk.Entry(win)
        cmd.pack(fill="x", padx=8, pady=(0, 6))

        def fill():
            lb.delete(0, "end")
            for t in tools:
                lb.insert("end", f"{t['name']}   →   {t['cmd']}")

        def on_sel(_e=None):
            sel = lb.curselection()
            if sel:
                name.delete(0, "end")
                name.insert(0, tools[sel[0]]["name"])
                cmd.delete(0, "end")
                cmd.insert(0, tools[sel[0]]["cmd"])

        def save_tool():
            n, c = name.get().strip(), cmd.get().strip()
            if not n or not c:
                return
            for t in tools:
                if t["name"] == n:
                    t["cmd"] = c
                    break
            else:
                tools.append({"name": n, "cmd": c})
            self.save()
            fill()
            self.rebuild_tools()

        def del_tool():
            sel = lb.curselection()
            if sel:
                del tools[sel[0]]
                self.save()
                fill()
                self.rebuild_tools()

        lb.bind("<<ListboxSelect>>", on_sel)
        row = ttk.Frame(win)
        row.pack(fill="x", padx=8, pady=8)
        ttk.Button(row, text="Dodaj / zapisz", command=save_tool).pack(side="left", padx=3)
        ttk.Button(row, text="Usuń zaznaczone", command=del_tool).pack(side="left", padx=3)
        ttk.Button(row, text="Zamknij", command=win.destroy).pack(side="right", padx=3)
        fill()

    # ---------- uruchamianie ----------
    def run_script(self):
        p = self.need()
        if not p:
            return
        path = self.script_path(p)
        if not os.path.exists(path):
            messagebox.showinfo("PyHub", f"Plik nie istnieje:\n{path}")
            return
        self.run([self.python_for(p), "-u", path], p["path"], f"Uruchamianie {p.get('main')}")

    def run_tests(self):
        p = self.need()
        if not p:
            return
        py = self.python_for(p)
        has_pytest = subprocess.run([py, "-c", "import pytest"], capture_output=True).returncode == 0
        cmd = [py, "-m", "pytest", "-q"] if has_pytest else [py, "-m", "unittest", "discover", "-v"]
        self.run(cmd, p["path"], "Testy")

    def run_scratch(self):
        code = self.scratch.get("1.0", "end-1c")
        if not code.strip():
            return
        APP_DIR.mkdir(parents=True, exist_ok=True)
        SCRATCH.write_text(code, encoding="utf-8")
        p = self.cur()
        cwd = p["path"] if p else str(Path.home())
        self.run([self.python_for(p), "-u", str(SCRATCH)], cwd, "Scratchpad", code=code)

    def save_scratch(self):
        p = self.cur()
        f = filedialog.asksaveasfilename(initialdir=p["path"] if p else str(Path.home()),
                                         defaultextension=".py", filetypes=[("Python", "*.py")])
        if f:
            Path(f).write_text(self.scratch.get("1.0", "end-1c"), encoding="utf-8")
            self.log(f"[zapisano {f}]\n", "info")
            self.refresh_files()

    def running(self):
        return self.proc is not None and self.proc.poll() is None

    def run(self, cmd, cwd, label, code=None):
        if self.running():
            messagebox.showwarning("PyHub", "Coś już działa. Kliknij „Przerwij skrypt”.")
            return
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONPATH"] = cwd + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        vd = Path(cwd) / VENV
        if vd.exists():
            env["VIRTUAL_ENV"] = str(vd)
            env["PATH"] = f"{vd / 'bin'}:{env['PATH']}"
        self.log(f"\n▶ {label}\n$ {' '.join(shlex.quote(c) for c in cmd)}\n", "info")
        try:
            proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, start_new_session=True)
        except Exception as e:
            self.log(f"[błąd uruchomienia] {e}\n", "err")
            return
        run = {"label": label, "cmd": cmd, "cwd": cwd, "code": code, "output": [],
               "stamp": time.strftime("%Y-%m-%d %H:%M:%S")}
        self.proc = proc
        self.t0 = time.time()
        readers = [threading.Thread(target=self.reader, args=(proc.stdout.fileno(), "out", run), daemon=True),
                   threading.Thread(target=self.reader, args=(proc.stderr.fileno(), "err", run), daemon=True)]
        for r in readers:
            r.start()

        def waiter():
            rc = proc.wait()
            for r in readers:
                r.join(timeout=1)
            self.q.put(("end", (proc, rc), run))

        threading.Thread(target=waiter, daemon=True).start()

    def reader(self, fd, tag, run):
        dec = codecs.getincrementaldecoder("utf-8")(errors="replace")
        while True:
            try:
                data = os.read(fd, 4096)
            except OSError:
                break
            if not data:
                break
            self.q.put((tag, dec.decode(data), run))

    def finish(self, proc, rc, run):
        if proc is not self.proc:
            return
        elapsed = time.time() - self.t0
        if rc == 0:
            self.set_status(f"✔ Zakończono pomyślnie (kod 0) - {elapsed:.1f} s", "#30a14e")
        elif rc < 0:
            self.set_status(f"■ Przerwano - {elapsed:.1f} s", "#d9822b")
        else:
            self.set_status(f"✖ Błąd (kod {rc}) - {elapsed:.1f} s", "#e5534b")
        self.log(f"[koniec: kod {rc}, {elapsed:.1f} s]\n", "info")
        self.add_history(run, rc, elapsed)
        self.refresh_info()

    def stop(self):
        if not self.running():
            return
        proc = self.proc
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        self.log("■ Przerwano skrypt (SIGTERM)\n", "info")
        self.after(2000, lambda: self.kill_if_alive(proc))

    def kill_if_alive(self, proc):
        if proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
                self.log("■ Wymuszone zatrzymanie (SIGKILL)\n", "info")
            except ProcessLookupError:
                pass

    def send_input(self, _e=None):
        if not self.running():
            return
        s = self.stdin_entry.get()
        try:
            self.proc.stdin.write((s + "\n").encode())
            self.proc.stdin.flush()
            self.log(f"{s}\n", "info")
        except (BrokenPipeError, OSError):
            pass
        self.stdin_entry.delete(0, "end")

    # ---------- historia ----------
    def add_history(self, run, rc, elapsed):
        entry = {"stamp": run["stamp"], "label": run["label"], "cmd": run["cmd"], "cwd": run["cwd"],
                 "rc": rc, "elapsed": round(elapsed, 1),
                 "output": "".join(run["output"])[-30000:],
                 "code": (run["code"] or "")[:20000] or None}
        self.history.insert(0, entry)
        del self.history[HISTORY_MAX:]
        try:
            self.save_history()
        except OSError:
            pass
        self.refresh_history()

    def refresh_history(self):
        self.hlist.delete(0, "end")
        for e in self.history:
            icon = "✔" if e["rc"] == 0 else ("■" if e["rc"] < 0 else "✖")
            self.hlist.insert("end", f"{e['stamp']}   {icon}   {e['label']}   ({e['elapsed']} s)   {Path(e['cwd']).name}")

    def selected_history(self):
        sel = self.hlist.curselection()
        if not sel:
            messagebox.showinfo("PyHub", "Zaznacz wpis w historii.")
            return None
        return self.history[sel[0]]

    def show_history_log(self):
        e = self.selected_history()
        if not e:
            return
        self.log(f"\n── historia: {e['stamp']} · {e['label']} · kod {e['rc']} ──\n", "info")
        self.log(e["output"] or "(brak wyjścia)\n", "out")
        if not e["output"].endswith("\n"):
            self.log("\n", "out")

    def rerun_history(self):
        e = self.selected_history()
        if not e:
            return
        if e.get("code"):
            self.scratch.delete("1.0", "end")
            self.scratch.insert("1.0", e["code"])
            self.highlight()
            self.run_scratch()
        else:
            self.run(e["cmd"], e["cwd"], e["label"])

    def clear_history(self):
        if self.history and messagebox.askyesno("PyHub", "Wyczyścić całą historię?"):
            self.history.clear()
            self.save_history()
            self.refresh_history()

    # ---------- terminal macOS ----------
    def terminal(self, repl):
        p = self.need()
        if not p:
            return
        cmd = f"cd {shlex.quote(p['path'])}"
        if self.venv_py(p):
            cmd += f" && source {VENV}/bin/activate"
        if repl:
            cmd += " && python"
        script = cmd.replace("\\", "\\\\").replace('"', '\\"')
        subprocess.run(["osascript",
                        "-e", 'tell application "Terminal" to activate',
                        "-e", f'tell application "Terminal" to do script "{script}"'])

    # ---------- log ----------
    def log(self, text, tag="out"):
        self.console.config(state="normal")
        self.console.insert("end", text, tag)
        self.console.see("end")
        self.console.config(state="disabled")

    def clear_log(self):
        self.console.config(state="normal")
        self.console.delete("1.0", "end")
        self.console.config(state="disabled")

    def copy_log(self):
        text = self.console.get("1.0", "end-1c")
        self.clipboard_clear()
        self.clipboard_append(text)
        self.set_status("📋 Skopiowano log do schowka", "#0a84ff")

    def save_log(self):
        f = filedialog.asksaveasfilename(defaultextension=".txt", initialfile="log.txt")
        if f:
            Path(f).write_text(self.console.get("1.0", "end-1c"), encoding="utf-8")

    def set_status(self, text, color):
        self.status.config(text=text, foreground=color)

    def pump(self):
        try:
            while True:
                tag, data, run = self.q.get_nowait()
                if tag == "end":
                    self.finish(data[0], data[1], run)
                else:
                    run["output"].append(data)
                    self.log(data, tag)
        except queue.Empty:
            pass
        if self.running():
            self.set_status(f"● Działa… {time.time() - self.t0:.0f} s", "#0a84ff")
        self.after(50, self.pump)


def tk_version(app):
    patch = str(app.tk.call("info", "patchlevel"))
    return patch, tuple(int(x) for x in re.findall(r"\d+", patch)[:3])


def main():
    import traceback
    APP_DIR.mkdir(parents=True, exist_ok=True)
    app = App()

    def report(exc, val, tb):  # błędy z callbacków trafiają do pliku i na stderr
        msg = "".join(traceback.format_exception(exc, val, tb))
        with open(APP_DIR / "error.log", "a") as f:
            f.write(msg + "\n")
        sys.stderr.write(msg)

    app.report_callback_exception = report

    def redraw():  # obejście pustego okna w niektórych wersjach Tk na macOS
        w, h = app._size
        app.geometry(f"{w + 1}x{h}")
        app.after(60, lambda: app.geometry(f"{w}x{h}"))

    app.after(250, redraw)

    patch, nums = tk_version(app)
    sys.stderr.write(f"PyHub {__version__}: Python {sys.version.split()[0]}, Tk {patch}, {sys.executable}\n")
    if nums < (8, 6, 10):
        app.after(600, lambda: messagebox.showwarning(
            "PyHub",
            f"Ten Python używa starego Tk {patch}, przez co okno może być puste lub zawieszać się.\n\n"
            "Zainstaluj aktualnego Pythona z python.org (3.12 lub nowszy) "
            "albo: brew install python-tk"))
    app.mainloop()


if __name__ == "__main__":
    main()
