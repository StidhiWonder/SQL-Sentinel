"""Reusable CustomTkinter dashboard components."""
import logging
import tkinter as tk
from tkinter import ttk

import customtkinter as ctk

from sql_sentinel.dashboard import filter_rows, sorted_rows, trend
from sql_sentinel.reporting import display

LOG = logging.getLogger(__name__)


def palette():
    dark = ctk.get_appearance_mode() == "Dark"
    return {"bg": "#101827" if dark else "#f1f5f9",
            "panel": "#192638" if dark else "#ffffff",
            "alt": "#1e2d40" if dark else "#f1f5f9",
            "text": "#e5edf8" if dark else "#17263a",
            "muted": "#a5b5c9" if dark else "#52657c",
            "line": "#30425a" if dark else "#d8e2ed",
            "accent": "#60a5fa" if dark else "#1d4ed8",
            "warn": "#fbbf24" if dark else "#92400e"}


class TrendChart(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, corner_radius=10)
        self.history = []
        self.key = "memory"
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=12, pady=(6, 0))
        ctk.CTkLabel(header, text="Session trends", font=ctk.CTkFont(size=14, weight="bold")).pack(side="left")
        self.selector = ctk.CTkSegmentedButton(header, values=["Memory", "Blocking", "Deadlocks"], command=self.select)
        self.selector.set("Memory")
        self.selector.pack(side="right")
        self.canvas = tk.Canvas(self, height=116, highlightthickness=0, bd=0)
        self.canvas.pack(fill="x", padx=12, pady=(2, 8))
        self.canvas.bind("<Configure>", lambda _: self.draw())

    def select(self, value):
        self.key = value.lower()
        LOG.info("Trend selected: %s", self.key)
        self.draw()

    def update_history(self, history):
        self.history = history[-100:]
        self.draw()

    def draw(self):
        p = palette()
        c = self.canvas
        c.configure(bg=p["panel"])
        c.delete("all")
        values = trend(self.history, self.key)
        known = [v for v in values if v is not None]
        w, h = c.winfo_width(), c.winfo_height()
        if w < 100 or h < 60:
            return
        if not known:
            c.create_text(w/2, h/2, text="No samples available", fill=p["muted"])
            return
        lo, hi = min(0, min(known)), max(1, max(known))
        left, right, top, bottom = 54, w-18, 12, h-23
        for i in range(3):
            y = top + (bottom-top)*i/2
            c.create_line(left, y, right, y, fill=p["line"], dash=(3, 4))
            c.create_text(left-6, y, text=f"{hi-(hi-lo)*i/2:,.0f}", anchor="e", fill=p["muted"])
        prev = None
        for i, v in enumerate(values):
            if v is None:
                prev = None
                continue
            x = left+(right-left)*i/max(1, len(values)-1) if len(values)>1 else (left+right)/2
            y = bottom-(bottom-top)*(v-lo)/(hi-lo)
            if prev is not None:
                c.create_line(*prev, x, y, fill=p["accent"], width=2)
            c.create_oval(x-3, y-3, x+3, y+3, fill=p["accent"], outline="")
            prev = (x, y)
        c.create_text(left, h-7, text="Oldest", anchor="w", fill=p["muted"])
        c.create_text(right, h-7, text=f"Latest · {len(values)} samples", anchor="e", fill=p["muted"])


class DiagnosticTable(ctk.CTkFrame):
    def __init__(self, master, section):
        super().__init__(master, fg_color="transparent")
        self.section = section
        self.column = None
        self.descending = False
        self.query = tk.StringVar()
        self.trace_id = self.query.trace_add("write", lambda *_: self.populate())
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", pady=(0, 7))
        ctk.CTkLabel(header, text=section.title, font=ctk.CTkFont(size=15, weight="bold"), wraplength=420, justify="left").pack(side="left", padx=(0, 5))
        self.search = ctk.CTkEntry(header, width=135, textvariable=self.query)
        self.search.pack(side="right")
        ctk.CTkLabel(header, text="Filter:").pack(side="right", padx=5)
        self.count = ctk.CTkLabel(self, text="", anchor="w")
        self.count.pack(fill="x", side="bottom")
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True)
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=1)
        self.ids = [str(i) for i in range(len(section.columns))]
        self.tree = ttk.Treeview(body, columns=self.ids, show="headings", style="Sentinel.Treeview", selectmode="browse")
        for i, label in enumerate(section.columns):
            self.tree.heading(self.ids[i], text=label, command=lambda idx=i: self.sort(idx))
            self.tree.column(self.ids[i], width=max(125, len(label)*8), minwidth=80)
        sy = ctk.CTkScrollbar(body, command=self.tree.yview)
        sx = ctk.CTkScrollbar(body, orientation="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        sy.grid(row=0, column=1, sticky="ns")
        sx.grid(row=1, column=0, sticky="ew")
        self.tree.bind("<Control-c>", self.copy)
        self.retheme()

    def destroy(self):
        self.query.trace_remove("write", self.trace_id)
        super().destroy()

    def sort(self, idx):
        self.descending = not self.descending if idx == self.column else False
        self.column = idx
        LOG.info("Table sorted: %s column %d", self.section.key, idx)
        self.populate()

    def copy(self, _event=None):
        selection = self.tree.selection()
        if selection:
            self.clipboard_clear()
            self.clipboard_append("\t".join(map(str, self.tree.item(selection[0], "values"))))
            LOG.info("Diagnostic row copied: %s", self.section.key)
        return "break"

    def retheme(self):
        p = palette()
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Sentinel.Treeview", background=p["panel"], fieldbackground=p["panel"], foreground=p["text"], rowheight=31, borderwidth=0)
        style.configure("Sentinel.Treeview.Heading", background=p["alt"], foreground=p["text"], padding=7, relief="flat")
        style.map("Sentinel.Treeview", background=[("selected", "#2563eb")], foreground=[("selected", "#ffffff")])
        self.tree.tag_configure("even", background=p["panel"])
        self.tree.tag_configure("odd", background=p["alt"])
        self.populate()

    def populate(self):
        rows = filter_rows(self.section.rows, self.query.get())
        if self.column is not None:
            rows = sorted_rows(rows, self.column, self.descending)
        for i, label in enumerate(self.section.columns):
            mark = (" ▼" if self.descending else " ▲") if i == self.column else ""
            self.tree.heading(self.ids[i], text=label+mark)
        self.tree.delete(*self.tree.get_children())
        for i, row in enumerate(rows):
            self.tree.insert("", "end", values=[display(v) for v in row], tags=("odd" if i%2 else "even",))
        self.count.configure(text=f"{len(rows)} / {len(self.section.rows)} rows · Click a column to sort · Ctrl+C to copy")
