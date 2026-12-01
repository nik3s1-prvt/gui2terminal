import shutil
import subprocess
import sys
import tkinter as tk
from tkinter import ttk

JOURNALCTL_TIMEOUT_S = 2
MAX_LOG_LINES = 30

# Wie viele Prozesse der Tab behaelt. Ohne Grenze waechst der Baum endlos.
MAX_PROCESSES = 500


class LogsTab(ttk.Frame):
    """Tab showing expandable processes with associated log lines."""

    def __init__(self, parent: tk.Misc, **kwargs) -> None:
        super().__init__(parent, **kwargs)
        # Schluessel ist (pid, create_time) wie im ProcessWatcher: Linux vergibt
        # PIDs wieder, und ein recycelter Prozess darf den alten Knoten nicht
        # ueberschreiben.
        self._process_nodes: dict[tuple[int, float], str] = {}
        self._build_ui()

    def _build_ui(self) -> None:
        toolbar = ttk.Frame(self, padding=(8, 6))
        toolbar.pack(fill=tk.X)

        ttk.Label(toolbar, text="Prozesse & Logs (Klick zum Aufklappen)").pack(side=tk.LEFT)

        refresh_btn = ttk.Button(toolbar, text="Logs laden", command=self.refresh_selected_logs)
        refresh_btn.pack(side=tk.RIGHT)

        self.tree = ttk.Treeview(
            self,
            columns=("pid", "status", "detail"),
            show="tree headings",
            selectmode="browse",
            style="G2T.Treeview",
        )
        self.tree.heading("#0", text="Prozess / Log-Zeile", anchor=tk.W)
        self.tree.heading("pid", text="PID", anchor=tk.W)
        self.tree.heading("status", text="Typ", anchor=tk.W)
        self.tree.heading("detail", text="Info / Ausgabe", anchor=tk.W)

        self.tree.column("#0", width=260, stretch=True)
        self.tree.column("pid", width=80, stretch=False)
        self.tree.column("status", width=90, stretch=False)
        self.tree.column("detail", width=460, stretch=True)

        scrollbar = ttk.Scrollbar(
            self,
            orient=tk.VERTICAL,
            command=self.tree.yview,
            style="G2T.Vertical.TScrollbar",
        )
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(8, 0), pady=(0, 8))
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 8), pady=(0, 8))

        self.tree.bind("<<TreeviewOpen>>", self._on_node_open)

    def add_process(
        self, pid: int, name: str, cmdline: str = "", create_time: float = 0.0
    ) -> str:
        """Add or update a top-level process node."""
        key = (pid, create_time)
        if key in self._process_nodes:
            node_id = self._process_nodes[key]
            self.tree.item(node_id, text=name, values=(pid, "Prozess", cmdline))
            return node_id

        node_id = self.tree.insert(
            "",
            tk.END,
            text=name,
            values=(pid, "Prozess", cmdline),
            open=False,
        )
        self._process_nodes[key] = node_id
        # Platzhalter, damit das Aufklapp-Symbol sofort sichtbar ist
        self.tree.insert(node_id, tk.END, text="Lade Logs...", values=("", "Info", ""))
        self._trim()
        return node_id

    def _trim(self) -> None:
        """Entfernt die aeltesten Prozesse oberhalb von MAX_PROCESSES."""
        overflow = len(self._process_nodes) - MAX_PROCESSES
        if overflow <= 0:
            return
        for key in list(self._process_nodes)[:overflow]:
            self.tree.delete(self._process_nodes.pop(key))

    def _on_node_open(self, _event: tk.Event) -> None:
        # <<TreeviewOpen>> gilt fuer den aufgeklappten Knoten -- der muss nicht
        # der selektierte sein, denn ein Klick auf das Dreieck selektiert nicht.
        node_id = self.tree.focus()
        if not node_id:
            return
        if self.tree.parent(node_id) == "":
            self.load_logs_for_node(node_id)

    def refresh_selected_logs(self) -> None:
        selected = self.tree.selection()
        if not selected:
            return
        node_id = selected[0]
        parent_id = self.tree.parent(node_id) or node_id
        self.load_logs_for_node(parent_id)

    def load_logs_for_node(self, node_id: str) -> None:
        values = self.tree.item(node_id, "values")
        if not values or not values[0]:
            return
        pid = int(values[0])

        # Alte Kind-Zeilen entfernen
        for child in self.tree.get_children(node_id):
            self.tree.delete(child)

        if not self._journal_available():
            self.tree.insert(
                node_id,
                tk.END,
                text="Keine Logquelle auf diesem System",
                values=(
                    "",
                    "Hinweis",
                    f"journalctl gibt es auf {sys.platform} nicht -- Logs nur unter Linux/systemd",
                ),
            )
            return

        lines = self._fetch_journal_lines_for_pid(pid)
        if not lines:
            self.tree.insert(
                node_id,
                tk.END,
                text="Keine Journal-Logs für diese PID gefunden",
                values=("", "Hinweis", "Normale User-Apps loggen oft nicht ins Journal"),
            )
            return

        for line in lines[-MAX_LOG_LINES:]:
            self.tree.insert(node_id, tk.END, text="Log", values=("", "Journal", line))

    @staticmethod
    def _journal_available() -> bool:
        """Ob journalctl aufrufbar ist (auf Windows und macOS nie)."""
        return shutil.which("journalctl") is not None

    @staticmethod
    def _fetch_journal_lines_for_pid(pid: int) -> list[str]:
        try:
            proc = subprocess.run(
                [
                    "journalctl",
                    f"_PID={pid}",
                    "-n",
                    str(MAX_LOG_LINES),
                    "--no-pager",
                    "-o",
                    "short",
                ],
                capture_output=True,
                text=True,
                timeout=JOURNALCTL_TIMEOUT_S,
                check=False,
            )
            if proc.returncode != 0:
                # Fehlende Journal-Rechte sehen sonst aus wie "keine Logs".
                error = proc.stderr.strip().splitlines()
                return [f"journalctl: {error[0]}"] if error else []
            return [line.strip() for line in proc.stdout.splitlines() if line.strip()]
        except (OSError, subprocess.SubprocessError):
            # journalctl fehlt, bricht ab oder laeuft in den Timeout.
            return []