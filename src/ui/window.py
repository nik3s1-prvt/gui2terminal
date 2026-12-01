import tkinter as tk
from tkinter import ttk
from typing import NamedTuple

from src.ui.logs_tab import LogsTab


class CommandRow(NamedTuple):
    """Eine Zeile der Commands-Tabelle."""

    started: str
    tag: str
    pid: int
    parent: str
    command: str
    in_path: bool
    info: str
    wiki_url: str


class MonitorWindow:
    """Clean dark UI window for gui2terminal (g2t) with Commands and Logs tabs."""

    def __init__(self) -> None:
        self._all_rows: list[CommandRow] = []

        self.root = tk.Tk()
        self.root.title("gui2terminal (g2t)")
        self.root.geometry("920x540")
        self.root.minsize(700, 380)

        self.bg_app = "#14161a"
        self.bg_surface = "#1c1f26"
        self.bg_row_alt = "#21252e"
        self.bg_selected = "#2b3a52"
        self.fg_primary = "#e6edf3"
        self.fg_muted = "#9aa4b2"
        self.accent = "#58a6ff"
        self.border = "#2d333b"

        self.root.configure(bg=self.bg_app)
        self._configure_styles()

        self._build_header()
        self._build_notebook()
        self._build_footer()

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")

        style.configure("App.TFrame", background=self.bg_app)
        style.configure("Surface.TFrame", background=self.bg_surface)

        style.configure(
            "Title.TLabel",
            background=self.bg_app,
            foreground=self.fg_primary,
            font=("TkDefaultFont", 12, "bold"),
        )
        style.configure(
            "Filter.TLabel",
            background=self.bg_surface,
            foreground=self.fg_muted,
            font=("TkDefaultFont", 9, "bold"),
        )
        style.configure(
            "Footer.TLabel",
            background=self.bg_app,
            foreground=self.fg_muted,
            font=("TkDefaultFont", 9),
        )
        style.configure(
            "G2T.TEntry",
            fieldbackground="#14161a",
            foreground=self.fg_primary,
            bordercolor=self.border,
            lightcolor=self.border,
            darkcolor=self.border,
            insertcolor=self.fg_primary,
            padding=(6, 4),
        )
        style.configure(
            "G2T.TButton",
            background="#232832",
            foreground=self.fg_primary,
            bordercolor=self.border,
            lightcolor="#2b313d",
            darkcolor="#1a1e26",
            padding=(10, 4),
            font=("TkDefaultFont", 9),
        )
        style.map(
            "G2T.TButton",
            background=[("active", "#2f3644")],
            bordercolor=[("active", self.accent)],
        )

        style.configure(
            "G2T.TCheckbutton",
            background=self.bg_surface,
            foreground=self.fg_muted,
            font=("TkDefaultFont", 9),
        )
        style.map(
            "G2T.TCheckbutton",
            background=[("active", self.bg_surface)],
            foreground=[("active", self.fg_primary)],
        )

        style.configure(
            "TNotebook",
            background=self.bg_app,
            bordercolor=self.border,
            tabmargins=(8, 6, 8, 0),
        )
        style.configure(
            "TNotebook.Tab",
            background="#181b20",
            foreground=self.fg_muted,
            bordercolor=self.border,
            padding=(14, 6),
            font=("TkDefaultFont", 9, "bold"),
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", self.bg_surface), ("active", "#22262e")],
            foreground=[("selected", self.fg_primary)],
        )

        style.configure(
            "G2T.Treeview",
            background=self.bg_surface,
            fieldbackground=self.bg_surface,
            foreground=self.fg_primary,
            bordercolor=self.border,
            lightcolor=self.border,
            darkcolor=self.border,
            rowheight=32,
            font=("TkFixedFont", 10),
        )
        style.configure(
            "G2T.Treeview.Heading",
            background="#181b20",
            foreground=self.fg_muted,
            bordercolor=self.border,
            relief="flat",
            padding=(8, 6),
            font=("TkDefaultFont", 9, "bold"),
        )
        style.map(
            "G2T.Treeview.Heading",
            background=[("active", "#22262e")],
        )
        style.map(
            "G2T.Treeview",
            background=[("selected", self.bg_selected)],
            foreground=[("selected", "#ffffff")],
        )

        style.configure(
            "G2T.Vertical.TScrollbar",
            background="#252a34",
            troughcolor=self.bg_surface,
            bordercolor=self.bg_surface,
            arrowcolor=self.fg_muted,
        )

    def _build_header(self) -> None:
        header = ttk.Frame(self.root, style="App.TFrame", padding=(14, 10))
        header.pack(fill=tk.X)

        title = ttk.Label(header, text="gui2terminal (g2t)", style="Title.TLabel")
        title.pack(side=tk.LEFT)

        tk.Frame(self.root, bg=self.border, height=1).pack(fill=tk.X)

    def _build_notebook(self) -> None:
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=(6, 8))

        commands_tab = ttk.Frame(self.notebook, style="Surface.TFrame", padding=(8, 8, 8, 8))
        self.logs_tab = LogsTab(self.notebook, style="Surface.TFrame")

        self.notebook.add(commands_tab, text="Commands")
        self.notebook.add(self.logs_tab, text="Logs")

        self._build_filter_bar(commands_tab)
        self._build_columns(commands_tab)
        self._build_context_menu()

    def _build_filter_bar(self, parent: tk.Misc) -> None:
        bar = ttk.Frame(parent, style="Surface.TFrame")
        bar.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(bar, text="Filter:", style="Filter.TLabel").pack(side=tk.LEFT, padx=(0, 6))

        self.filter_var = tk.StringVar()
        entry = ttk.Entry(bar, textvariable=self.filter_var, style="G2T.TEntry")
        entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        entry.bind("<KeyRelease>", lambda _e: self._refresh_tree())

        clear_btn = ttk.Button(bar, text="Reset", style="G2T.TButton", command=self._clear_filter)
        clear_btn.pack(side=tk.LEFT, padx=(0, 6))

        copy_btn = ttk.Button(
            bar, text="Copy Cmd", style="G2T.TButton", command=self.copy_selected_command
        )
        copy_btn.pack(side=tk.LEFT, padx=(0, 6))

        # GUI-Programme machen den Grossteil der Treffer aus (ein Electron-Start
        # sind schnell fuenf Prozesse). Wer nur echte CLI-Befehle sehen will,
        # blendet sie hier aus.
        self.only_path_var = tk.BooleanVar(value=False)
        only_path = ttk.Checkbutton(
            bar,
            text="nur PATH-Befehle",
            variable=self.only_path_var,
            style="G2T.TCheckbutton",
            command=self._refresh_tree,
        )
        only_path.pack(side=tk.LEFT)

    def _build_columns(self, parent: tk.Misc) -> None:
        table_wrap = ttk.Frame(parent, style="Surface.TFrame")
        table_wrap.pack(fill=tk.BOTH, expand=True)

        columns = ("started", "tag", "pid", "parent", "command")
        self.tree = ttk.Treeview(
            table_wrap,
            columns=columns,
            show="headings",
            selectmode="browse",
            style="G2T.Treeview",
        )

        headings = {
            "started": "Time",
            "tag": "Type",
            "pid": "PID",
            "parent": "Started by",
            "command": "Command",
        }
        widths = {
            "started": (80, 70, False),
            "tag": (70, 55, False),
            "pid": (70, 60, False),
            "parent": (150, 100, False),
            "command": (520, 240, True),
        }
        for key in columns:
            self.tree.heading(key, text=headings[key], anchor=tk.W)
            width, minwidth, stretch = widths[key]
            self.tree.column(
                key, width=width, minwidth=minwidth, stretch=stretch, anchor=tk.W
            )

        self.tree.tag_configure("even", background=self.bg_surface)
        self.tree.tag_configure("odd", background=self.bg_row_alt)
        # GUI-Programme optisch zuruecknehmen, damit CLI-Befehle hervorstechen.
        self.tree.tag_configure("app", foreground=self.fg_muted)

        scrollbar = ttk.Scrollbar(
            table_wrap,
            orient=tk.VERTICAL,
            command=self.tree.yview,
            style="G2T.Vertical.TScrollbar",
        )
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree.bind("<Control-c>", self.copy_selected_command)
        self.tree.bind("<Button-3>", self._show_context_menu)

    def _build_context_menu(self) -> None:
        self._menu = tk.Menu(
            self.root,
            tearoff=0,
            bg="#232832",
            fg=self.fg_primary,
            activebackground=self.bg_selected,
            activeforeground="#ffffff",
        )
        self._menu.add_command(label="Befehl kopieren (Strg+C)", command=self.copy_selected_command)

    def _show_context_menu(self, event: tk.Event) -> None:
        row_id = self.tree.identify_row(event.y)
        if row_id:
            self.tree.selection_set(row_id)
            self._menu.tk_popup(event.x_root, event.y_root)

    def _clear_filter(self) -> None:
        self.filter_var.set("")
        self._refresh_tree()

    def _is_visible(self, row: CommandRow, needle: str) -> bool:
        if self.only_path_var.get() and not row.in_path:
            return False
        if not needle:
            return True
        haystack = f"{row.started} {row.tag} {row.pid} {row.parent} {row.command}".lower()
        return needle in haystack

    @staticmethod
    def _row_values(row: CommandRow) -> tuple[str, str, int, str, str]:
        return (row.started, row.tag, row.pid, row.parent, row.command)

    def _row_tags(self, row: CommandRow, visible_idx: int) -> tuple[str, ...]:
        stripe = "even" if visible_idx % 2 == 0 else "odd"
        return (stripe,) if row.in_path else (stripe, "app")

    def _refresh_tree(self) -> None:
        needle = self.filter_var.get().strip().lower()
        for item in self.tree.get_children():
            self.tree.delete(item)

        visible_idx = 0
        for row in self._all_rows:
            if not self._is_visible(row, needle):
                continue
            self.tree.insert(
                "",
                tk.END,
                values=self._row_values(row),
                tags=self._row_tags(row, visible_idx),
            )
            visible_idx += 1

        children = self.tree.get_children()
        if children:
            self.tree.see(children[-1])

    def _build_footer(self) -> None:
        tk.Frame(self.root, bg=self.border, height=1).pack(fill=tk.X)

        footer = ttk.Frame(self.root, style="App.TFrame", padding=(14, 8))
        footer.pack(fill=tk.X)

        label = ttk.Label(
            footer,
            text="Fun project • Ctrl+C or right-click to copy command • Made with <3 in Germany",
            style="Footer.TLabel",
        )
        label.pack(side=tk.LEFT)

    def add_row(
        self,
        *,
        tag: str,
        command: str,
        pid: int = 0,
        parent: str = "",
        started: str = "",
        in_path: bool = True,
        info: str = "",
        wiki_url: str = "",
    ) -> None:
        """Add a command row."""
        row = CommandRow(
            started=started,
            tag=tag,
            pid=pid,
            parent=parent,
            command=command,
            in_path=in_path,
            info=info,
            wiki_url=wiki_url,
        )
        self._all_rows.append(row)

        needle = self.filter_var.get().strip().lower()
        if self._is_visible(row, needle):
            item_id = self.tree.insert(
                "",
                tk.END,
                values=self._row_values(row),
                tags=self._row_tags(row, len(self.tree.get_children())),
            )
            self.tree.see(item_id)

    def add_process_log_node(
        self, pid: int, name: str, cmdline: str = "", create_time: float = 0.0
    ) -> None:
        """Expose process registration for the Logs tab."""
        self.logs_tab.add_process(
            pid=pid, name=name, cmdline=cmdline, create_time=create_time
        )

    def copy_selected_command(self, _event: tk.Event | None = None) -> str:
        selected = self.tree.selection()
        if not selected:
            return "break"
        values = self.tree.item(selected[0], "values")
        command_idx = self.tree["columns"].index("command")
        if len(values) > command_idx:
            cmd = str(values[command_idx]).removeprefix(">> ").strip()
            self.root.clipboard_clear()
            self.root.clipboard_append(cmd)
        return "break"

    def run(self) -> None:
        self.root.mainloop()