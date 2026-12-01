import tkinter as tk
from tkinter import ttk

from src.core.process_watcher import DetectedProcess
from src.ui.logs_tab import LogsTab

ALL = "Alle"

# Mehr Zeilen braucht niemand, und ohne Obergrenze waechst die Tabelle
# unbegrenzt, bis das Neuaufbauen beim Filtern spuerbar wird.
MAX_ROWS = 5000

# Wartezeit nach dem letzten Tastendruck, bevor neu gefiltert wird.
FILTER_DELAY_MS = 150

COLUMNS = ("started", "tag", "pid", "parent", "command")
HEADINGS = ("Time", "Type", "PID", "Started by", "Command")
# (width, minwidth, stretch) in der Reihenfolge von COLUMNS
COLUMN_SIZES = (
    (80, 70, False),
    (70, 55, False),
    (70, 60, False),
    (150, 100, False),
    (520, 240, True),
)

# Welche Spalten die Textsuche durchsucht, als Index in COLUMNS.
SEARCH_FIELDS: dict[str, tuple[int, ...]] = {
    ALL: (0, 1, 2, 3, 4),
    "Command": (4,),
    "Started by": (3,),
    "Typ": (1,),
    "PID": (2,),
    "Time": (0,),
}

# Grobe Einordnung. None heisst: nicht nach PATH-Zugehoerigkeit einschraenken.
TYPE_FILTERS: dict[str, bool | None] = {
    ALL: None,
    "nur PATH-Befehle": True,
    "nur Programme (APP)": False,
}


def cells(row: DetectedProcess) -> tuple[str, ...]:
    """Die fuenf Spaltenwerte einer Zeile, in der Reihenfolge von COLUMNS."""
    return (row.started_at, row.tag, str(row.pid), row.parent_name, row.cmdline)


class MonitorWindow:
    """Clean dark UI window for gui2terminal (g2t) with Commands and Logs tabs."""

    def __init__(self) -> None:
        self._all_rows: list[DetectedProcess] = []
        self._visible = 0
        self._refresh_job: str | None = None
        self._known_parents: set[str] = set()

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

    # ------------------------------------------------------------------ Styles

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")

        # Fast jedes Widget hier will dieselben Rahmenfarben.
        frame_colors = {
            "bordercolor": self.border,
            "lightcolor": self.border,
            "darkcolor": self.border,
        }

        style.configure("App.TFrame", background=self.bg_app)
        style.configure("Surface.TFrame", background=self.bg_surface)

        for name, bg, fg, font in (
            ("Title.TLabel", self.bg_app, self.fg_primary, ("TkDefaultFont", 12, "bold")),
            ("Filter.TLabel", self.bg_surface, self.fg_muted, ("TkDefaultFont", 9, "bold")),
            ("Footer.TLabel", self.bg_app, self.fg_muted, ("TkDefaultFont", 9)),
        ):
            style.configure(name, background=bg, foreground=fg, font=font)

        style.configure(
            "G2T.TEntry",
            fieldbackground=self.bg_app,
            foreground=self.fg_primary,
            insertcolor=self.fg_primary,
            padding=(6, 4),
            **frame_colors,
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
            "G2T.TCombobox",
            fieldbackground=self.bg_app,
            background="#232832",
            foreground=self.fg_primary,
            arrowcolor=self.fg_muted,
            padding=(4, 3),
            **frame_colors,
        )
        style.map(
            "G2T.TCombobox",
            fieldbackground=[("readonly", self.bg_app)],
            foreground=[("readonly", self.fg_primary)],
            bordercolor=[("focus", self.accent)],
            arrowcolor=[("active", self.fg_primary)],
        )
        # Die Dropdown-Liste einer Combobox ist ein klassisches Listbox-Widget
        # und kennt keine ttk-Styles -- sie wird ueber die Option-Datenbank
        # eingefaerbt, sonst steht eine weisse Liste im dunklen Fenster.
        self.root.option_add("*TCombobox*Listbox.background", self.bg_surface)
        self.root.option_add("*TCombobox*Listbox.foreground", self.fg_primary)
        self.root.option_add("*TCombobox*Listbox.selectBackground", self.bg_selected)
        self.root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")
        self.root.option_add("*TCombobox*Listbox.borderWidth", "0")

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
            rowheight=32,
            font=("TkFixedFont", 10),
            **frame_colors,
        )
        style.map(
            "G2T.Treeview",
            background=[("selected", self.bg_selected)],
            foreground=[("selected", "#ffffff")],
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
        style.map("G2T.Treeview.Heading", background=[("active", "#22262e")])

        style.configure(
            "G2T.Vertical.TScrollbar",
            background="#252a34",
            troughcolor=self.bg_surface,
            bordercolor=self.bg_surface,
            arrowcolor=self.fg_muted,
        )

    # ------------------------------------------------------------------ Layout

    def _build_header(self) -> None:
        header = ttk.Frame(self.root, style="App.TFrame", padding=(14, 10))
        header.pack(fill=tk.X)
        ttk.Label(header, text="gui2terminal (g2t)", style="Title.TLabel").pack(side=tk.LEFT)
        tk.Frame(self.root, bg=self.border, height=1).pack(fill=tk.X)

    def _build_notebook(self) -> None:
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=(6, 8))

        commands_tab = ttk.Frame(self.notebook, style="Surface.TFrame", padding=8)
        self.logs_tab = LogsTab(self.notebook, style="Surface.TFrame")

        self.notebook.add(commands_tab, text="Commands")
        self.notebook.add(self.logs_tab, text="Logs")

        self._build_filter_bar(commands_tab)
        self._build_columns(commands_tab)
        self._build_context_menu()

    def _label(self, parent: tk.Misc, text: str) -> None:
        ttk.Label(parent, text=text, style="Filter.TLabel").pack(side=tk.LEFT, padx=(0, 6))

    def _filter_entry(self, parent: tk.Misc, width: int = 0) -> tk.StringVar:
        """Ein Eingabefeld, das nach kurzer Tipp-Pause neu filtert."""
        var = tk.StringVar()
        kwargs = {"width": width} if width else {}
        entry = ttk.Entry(parent, textvariable=var, style="G2T.TEntry", **kwargs)
        entry.pack(side=tk.LEFT, fill=tk.X, expand=not width, padx=(0, 6))
        entry.bind("<KeyRelease>", lambda _e: self._schedule_refresh())
        return var

    def _filter_combo(
        self, parent: tk.Misc, values: list[str], width: int
    ) -> tuple[tk.StringVar, ttk.Combobox]:
        var = tk.StringVar(value=ALL)
        box = ttk.Combobox(
            parent,
            textvariable=var,
            values=values,
            state="readonly",
            width=width,
            style="G2T.TCombobox",
        )
        box.pack(side=tk.LEFT, padx=(0, 10))
        box.bind("<<ComboboxSelected>>", lambda _e: self._refresh_tree())
        return var, box

    def _build_filter_bar(self, parent: tk.Misc) -> None:
        # Zeile 1: Textsuche, auf ein Feld eingrenzbar, plus Ausschluss.
        top = ttk.Frame(parent, style="Surface.TFrame")
        top.pack(fill=tk.X, pady=(0, 6))

        self._label(top, "Filter:")
        self.filter_var = self._filter_entry(top)
        self._label(top, "in")
        self.field_var, _ = self._filter_combo(top, list(SEARCH_FIELDS), width=11)
        self._label(top, "ohne:")
        self.exclude_var = self._filter_entry(top, width=18)

        # Zeile 2: Einordnung, Herkunft, Trefferzahl.
        bottom = ttk.Frame(parent, style="Surface.TFrame")
        bottom.pack(fill=tk.X, pady=(0, 8))

        self._label(bottom, "Typ:")
        self.type_var, _ = self._filter_combo(bottom, list(TYPE_FILTERS), width=18)
        self._label(bottom, "Started by:")
        self.parent_var, self.parent_box = self._filter_combo(bottom, [ALL], width=20)

        for text, command in (
            ("Reset", self._clear_filter),
            ("Copy Cmd", self.copy_selected_command),
        ):
            ttk.Button(bottom, text=text, style="G2T.TButton", command=command).pack(
                side=tk.LEFT, padx=(0, 6)
            )

        self.count_var = tk.StringVar(value="0 von 0")
        ttk.Label(bottom, textvariable=self.count_var, style="Filter.TLabel").pack(side=tk.RIGHT)

    def _build_columns(self, parent: tk.Misc) -> None:
        table_wrap = ttk.Frame(parent, style="Surface.TFrame")
        table_wrap.pack(fill=tk.BOTH, expand=True)

        self.tree = ttk.Treeview(
            table_wrap,
            columns=COLUMNS,
            show="headings",
            selectmode="browse",
            style="G2T.Treeview",
        )
        for key, heading, (width, minwidth, stretch) in zip(COLUMNS, HEADINGS, COLUMN_SIZES):
            self.tree.heading(key, text=heading, anchor=tk.W)
            self.tree.column(key, width=width, minwidth=minwidth, stretch=stretch, anchor=tk.W)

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
        self._menu.add_command(
            label="Befehl kopieren (Strg+C)", command=self.copy_selected_command
        )

    def _show_context_menu(self, event: tk.Event) -> None:
        row_id = self.tree.identify_row(event.y)
        if row_id:
            self.tree.selection_set(row_id)
            self._menu.tk_popup(event.x_root, event.y_root)

    def _build_footer(self) -> None:
        tk.Frame(self.root, bg=self.border, height=1).pack(fill=tk.X)
        footer = ttk.Frame(self.root, style="App.TFrame", padding=(14, 8))
        footer.pack(fill=tk.X)
        ttk.Label(
            footer,
            text="Fun project - Ctrl+C or right-click to copy command - Made with <3 in Germany",
            style="Footer.TLabel",
        ).pack(side=tk.LEFT)

    # ------------------------------------------------------------------ Filter

    def _clear_filter(self) -> None:
        """Setzt alle Filter zurueck, nicht nur das Textfeld."""
        self.filter_var.set("")
        self.exclude_var.set("")
        for var in (self.field_var, self.type_var, self.parent_var):
            var.set(ALL)
        self._refresh_tree()

    def _is_visible(self, row: DetectedProcess) -> bool:
        wanted_in_path = TYPE_FILTERS.get(self.type_var.get())
        if wanted_in_path is not None and row.in_path is not wanted_in_path:
            return False

        selected_parent = self.parent_var.get()
        if selected_parent != ALL and row.parent_name != selected_parent:
            return False

        values = cells(row)
        fields = SEARCH_FIELDS.get(self.field_var.get(), SEARCH_FIELDS[ALL])
        haystack = " ".join(values[i] for i in fields).lower()

        # Mehrere Begriffe im Suchfeld muessen alle zutreffen (UND).
        for term in self.filter_var.get().lower().split():
            if term not in haystack:
                return False

        # Der Ausschluss sieht immer die ganze Zeile: wer crashpad_handler
        # loswerden will, soll das nicht vom "in"-Dropdown abhaengig haben.
        whole_row = " ".join(values).lower()
        for term in self.exclude_var.get().lower().split():
            if term in whole_row:
                return False

        return True

    def _schedule_refresh(self) -> None:
        """Filtert erst, wenn das Tippen kurz ruht -- sonst pro Tastendruck neu."""
        if self._refresh_job is not None:
            self.root.after_cancel(self._refresh_job)
        self._refresh_job = self.root.after(FILTER_DELAY_MS, self._refresh_tree)

    def _refresh_tree(self) -> None:
        self._refresh_job = None
        children = self.tree.get_children()
        if children:
            self.tree.delete(*children)

        self._visible = 0
        for row in self._all_rows:
            if self._is_visible(row):
                self._insert(row)

        self._update_count()
        if self._visible:
            self.tree.see(self.tree.get_children()[-1])

    def _insert(self, row: DetectedProcess) -> str:
        tags = ("even" if self._visible % 2 == 0 else "odd",)
        if not row.in_path:
            tags += ("app",)
        self._visible += 1
        return self.tree.insert("", tk.END, values=cells(row), tags=tags)

    def _update_count(self) -> None:
        self.count_var.set(f"{self._visible} von {len(self._all_rows)}")

    def _register_parent(self, parent_name: str) -> None:
        """Haelt die Auswahlliste der Elternprozesse aktuell."""
        if not parent_name or parent_name in self._known_parents:
            return
        self._known_parents.add(parent_name)
        self.parent_box.configure(values=[ALL] + sorted(self._known_parents))

    # ------------------------------------------------------------------- Daten

    def add_row(self, row: DetectedProcess) -> None:
        """Nimmt einen erkannten Prozess in die Tabelle auf."""
        self._all_rows.append(row)
        self._register_parent(row.parent_name)

        if len(self._all_rows) > MAX_ROWS:
            # Aelteste Zeilen fallen raus. Danach stimmt die Streifung erst
            # nach einem vollen Neuaufbau wieder.
            del self._all_rows[: len(self._all_rows) - MAX_ROWS]
            self._refresh_tree()
            return

        if self._is_visible(row):
            self.tree.see(self._insert(row))

        self._update_count()

    def add_process_log_node(
        self, pid: int, name: str, cmdline: str = "", create_time: float = 0.0
    ) -> None:
        """Expose process registration for the Logs tab."""
        self.logs_tab.add_process(pid=pid, name=name, cmdline=cmdline, create_time=create_time)

    def copy_selected_command(self, _event: tk.Event | None = None) -> str:
        selected = self.tree.selection()
        if selected:
            values = self.tree.item(selected[0], "values")
            command_idx = COLUMNS.index("command")
            if len(values) > command_idx:
                self.root.clipboard_clear()
                self.root.clipboard_append(str(values[command_idx]).strip())
        return "break"

    def run(self) -> None:
        self.root.mainloop()
