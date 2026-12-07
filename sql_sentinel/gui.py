import logging
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from sql_sentinel import __version__
from sql_sentinel.dashboard import metrics
from sql_sentinel.models import ConnectionSettings
from sql_sentinel.paths import resource_path
from sql_sentinel.providers import DemoProvider, ProviderError, SqlServerProvider
from sql_sentinel.reporting import export
from sql_sentinel.widgets import DiagnosticTable, TrendChart, palette

LOG = logging.getLogger(__name__)


class SentinelApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("SQL Sentinel | Database diagnostics")
        self.geometry("1280x820")
        self.configure(fg_color=("#f1f5f9", "#101827"))
        try:
            self.logo = tk.PhotoImage(file=resource_path("sql_sentinel/assets/logo.png"))
            self.iconphoto(True, self.logo)
        except (tk.TclError, OSError):
            self.logo = None
            LOG.warning("Application icon unavailable")
        self.minsize(1000, 680)
        self.snapshot = None
        self.history = []
        self.busy = False
        self.results = queue.Queue()
        self.provider = None
        self.tables = {}
        self.selected_tab = "Server"
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._sidebar()
        self._workspace()
        for key, action in {"<Control-d>": self.demo, "<Control-l>": self.connect,
                            "<F5>": self.refresh, "<Control-s>": self.save,
                            "<Control-h>": self.show_history, "<Control-q>": self.destroy,
                            "<Control-t>": self.toggle_theme,
                            "<Control-r>": self.toggle_auto, "<Control-f>": self.focus_filter}.items():
            self.bind(key, lambda event, fn=action: fn())
        self.after(100, self.poll)
        self.after(300, self.demo)
        self.after(30000, self.auto_tick)
        LOG.info("GUI started")

    def _sidebar(self):
        panel = ctk.CTkScrollableFrame(self, width=235, corner_radius=0, fg_color=("#ffffff", "#192638"))
        panel.grid(row=0, column=0, sticky="nsew")
        ctk.CTkLabel(panel, text="SQL SENTINEL", font=ctk.CTkFont(size=23, weight="bold")).pack(
            anchor="w", padx=12, pady=(16, 0))
        ctk.CTkLabel(panel, text=f"PORTFOLIO EDITION  /  v{__version__}").pack(anchor="w", padx=12)
        ctk.CTkLabel(panel, text="CONNECTION", text_color=("#52657c", "#a5b5c9"), font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w", padx=12, pady=(18, 0))
        self.fields = {}
        for label, default in (("Server", "localhost"), ("Database", "master"),
                               ("ODBC driver", "ODBC Driver 18 for SQL Server"),
                               ("SQL username (optional)", ""), ("Password", "")):
            ctk.CTkLabel(panel, text=label).pack(anchor="w", padx=12, pady=(10, 0))
            entry = ctk.CTkEntry(panel, show="*" if label == "Password" else "")
            entry.insert(0, default)
            entry.pack(fill="x", padx=12)
            self.fields[label] = entry
        self.trust = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(panel, text="Trust certificate (lab only)", variable=self.trust).pack(
            anchor="w", padx=12, pady=10)
        for title, action in (("Connect / collect   Ctrl+L", self.connect),
                              ("Synthetic demo   Ctrl+D", self.demo),
                              ("Refresh   F5", self.refresh),
                              ("Export report   Ctrl+S", self.save),
                              ("Session history   Ctrl+H", self.show_history),
                              ("Switch theme   Ctrl+T", self.toggle_theme)):
            ctk.CTkButton(panel, text=title, command=action).pack(fill="x", padx=12, pady=4)
        self.auto = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(panel, text="Auto refresh 30s   Ctrl+R", variable=self.auto,
                        command=self.log_auto).pack(anchor="w", padx=12, pady=10)
        ctk.CTkLabel(panel, text="No credentials are saved to disk.", wraplength=230).pack(padx=12)

    def _workspace(self):
        frame = ctk.CTkFrame(self, fg_color="transparent")
        frame.grid(row=0, column=1, sticky="nsew", padx=22, pady=20)
        ctk.CTkLabel(frame, text="Instance overview", font=ctk.CTkFont(size=28, weight="bold")).pack(anchor="w")
        self.status = ctk.CTkLabel(frame, text="Ready", anchor="w", wraplength=700, justify="left", font=ctk.CTkFont(size=13, weight="bold"))
        self.status.pack(fill="x", pady=(4, 12))
        metrics = ctk.CTkFrame(frame, fg_color="transparent")
        metrics.pack(fill="x", pady=(0, 12))
        self.metrics = {}
        self.notes = {}
        for key, title in (("memory", "SQL memory (MB)"), ("blocking", "Blocked rows"),
                           ("deadlocks", "Deadlocks (raw)"), ("backups", "Missing backup records")):
            card = ctk.CTkFrame(metrics, fg_color=("#ffffff", "#192638"), corner_radius=10)
            card.pack(side="left", expand=True, fill="both", padx=3)
            ctk.CTkLabel(card, text=title, font=ctk.CTkFont(size=12)).pack(pady=(8, 0))
            value = ctk.CTkLabel(card, text="—", font=ctk.CTkFont(size=27, weight="bold"))
            value.pack()
            note = ctk.CTkLabel(card, text="", font=ctk.CTkFont(size=11), text_color=("#52657c", "#a5b5c9"))
            note.pack(pady=(0, 7))
            self.metrics[key], self.notes[key] = value, note
        self.chart = TrendChart(frame)
        self.chart.configure(fg_color=("#ffffff", "#192638"))
        self.chart.pack(fill="x", pady=(0, 10))
        self.tab_names = []
        self.tabs = ctk.CTkTabview(frame, fg_color=("#ffffff", "#192638"), corner_radius=10)
        self.tabs.pack(expand=True, fill="both")
        ctk.CTkLabel(frame, text="Read-only snapshots • Backup history is not restore verification",
                     text_color=("#52657c", "#a5b5c9"), wraplength=700).pack(anchor="w", pady=(6, 0))

    def toggle_theme(self):
        ctk.set_appearance_mode("Light" if ctk.get_appearance_mode() == "Dark" else "Dark")
        LOG.info("Theme changed")
        for table in self.tables.values():
            table.retheme()
        if self.snapshot:
            self.update_metrics(self.snapshot)
        self.chart.draw()

    def focus_filter(self):
        table = self.tables.get(self.tabs.get()) if self.tab_names else None
        if table:
            table.search.focus_set()
        return "break"

    def log_auto(self):
        LOG.info("Automatic refresh: %s", self.auto.get())

    def toggle_auto(self):
        self.auto.set(not self.auto.get())
        self.log_auto()

    def auto_tick(self):
        if self.auto.get() and not self.busy:
            self.refresh()
        self.after(30000, self.auto_tick)

    def connect(self):
        if self.busy:
            return
        values = {k: v.get() for k, v in self.fields.items()}
        try:
            settings = ConnectionSettings(values["Server"], values["Database"], values["ODBC driver"],
                                          values["SQL username (optional)"], values["Password"],
                                          self.trust.get())
        except ValueError as exc:
            messagebox.showerror("Settings", str(exc))
            return
        self.fields["Password"].delete(0, "end")
        self.start(SqlServerProvider(settings))

    def demo(self):
        self.start(DemoProvider())

    def refresh(self):
        if self.provider is not None:
            self.start(self.provider)

    def start(self, provider):
        if self.busy:
            return
        self.busy = True
        if provider is not self.provider:
            self.history.clear()
        self.provider = provider
        self.snapshot = None
        if self.tab_names:
            self.selected_tab = self.tabs.get()
        self.tables.clear()
        self.chart.update_history(self.history)
        for key in self.tab_names:
            self.tabs.delete(key)
        self.tab_names.clear()
        for key, metric in self.metrics.items():
            metric.configure(text="—", text_color=palette()["text"])
            self.notes[key].configure(text="Collecting…")
        self.status.configure(text="COLLECTING  •  Please check the connection", text_color=palette()["accent"])
        LOG.info("Collection requested")

        def worker():
            # Η πρόσβαση στο Tk γίνεται αποκλειστικά από το κύριο νήμα.
            try:
                self.results.put((provider.collect(), None))
            except ProviderError as exc:
                self.results.put((None, str(exc)))
            except Exception:  # noqa: BLE001
                LOG.error("Unexpected collection failure")
                self.results.put((None, "Unexpected diagnostic failure."))

        threading.Thread(target=worker, daemon=True).start()

    def poll(self):
        try:
            snapshot, error = self.results.get_nowait()
        except queue.Empty:
            pass
        else:
            self.busy = False
            if error:
                self.status.configure(text=f"CONNECTION ERROR  •  {error}", text_color=palette()["warn"])
                for note in self.notes.values():
                    note.configure(text="Unavailable")
                self.auto.set(False)
            else:
                self.snapshot = snapshot
                self.history.append(snapshot)
                self.history = self.history[-100:]
                self.render(snapshot)
        self.after(100, self.poll)

    def update_metrics(self, snapshot):
        p = palette()
        mode = "DEMO" if snapshot.demo else "LIVE SQL"
        state = "PARTIAL" if snapshot.partial else "COMPLETE"
        self.status.configure(text=f"{mode}  /  {state}  •  {snapshot.captured_at[:19].replace('T', ' ')} UTC",
                              text_color=p["warn"] if snapshot.partial else p["accent"])
        for metric in metrics(snapshot):
            self.metrics[metric.key].configure(text=f"{metric.value:,}" if metric.value is not None else "N/A",
                text_color=p["warn"] if metric.tone == "warning" else p["text"])
            self.notes[metric.key].configure(text=metric.note if metric.value is not None else "Unavailable")

    def render(self, snapshot):
        self.update_metrics(snapshot)
        self.chart.update_history(self.history)
        names = {"server": "Server", "memory": "Memory", "databases": "Databases", "queries": "Queries",
                 "blocking": "Blocking", "deadlocks": "Deadlocks", "backups": "Backups"}
        for section in snapshot.sections:
            name = names[section.key]
            tab = self.tabs.add(name)
            self.tab_names.append(name)
            if section.error or not section.rows:
                ctk.CTkLabel(tab, text=section.title, font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", pady=8)
                ctk.CTkLabel(tab, text=section.error or "No rows returned (not proof of absence).",
                             wraplength=520).pack(anchor="w")
            else:
                table = DiagnosticTable(tab, section)
                table.pack(fill="both", expand=True)
                self.tables[name] = table
        if self.selected_tab in self.tab_names:
            self.tabs.set(self.selected_tab)

    def save(self):
        if self.snapshot is None or self.busy:
            messagebox.showinfo("Export", "Collect a snapshot first.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".html", filetypes=[("HTML", "*.html"), ("JSON", "*.json")])
        if path:
            try:
                export(self.snapshot, Path(path))
            except (OSError, ValueError):
                messagebox.showerror("Export", "Could not save report.")
            else:
                messagebox.showinfo("Export", "Report saved.")

    def show_history(self):
        LOG.info("Session history viewed")
        win = ctk.CTkToplevel(self)
        win.title("Session history — last 100 snapshots")
        win.geometry("680x400")
        box = ctk.CTkTextbox(win)
        box.pack(fill="both", expand=True, padx=15, pady=15)
        for snap in reversed(self.history):
            metrics = {s.key: s for s in snap.sections}
            memory = metrics["memory"]
            blocked = metrics["blocking"]
            deadlocks = metrics["deadlocks"]
            box.insert("end", f"{snap.captured_at} | {'PARTIAL' if snap.partial else 'COMPLETE'}\n"
                       f"Memory MB: {memory.rows[0][0] if memory.rows else 'N/A'} | "
                       f"Blocked rows: {len(blocked.rows) if not blocked.error else 'N/A'} | "
                       f"Deadlocks raw: {deadlocks.rows[0][1] if deadlocks.rows else 'N/A'}\n\n")
        if not self.history:
            box.insert("end", "No snapshots in this session.")
        box.configure(state="disabled")


def run():
    ctk.set_appearance_mode("Dark")
    ctk.set_default_color_theme("blue")
    SentinelApp().mainloop()
