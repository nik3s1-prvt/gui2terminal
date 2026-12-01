import os
import time
from pathlib import Path
from typing import NamedTuple

import psutil

PROC_ATTRS = ["pid", "ppid", "name", "cmdline", "exe", "create_time"]

# Windows unterscheidet keine Gross-/Kleinschreibung in Dateinamen; scan_path_binaries
# legt die Namen dort klein ab, also muss der Prozessname auch klein verglichen werden.
IS_WINDOWS = os.name == "nt"


class DetectedProcess(NamedTuple):
    """Ein neu gestarteter Prozess mit allem, was seine Herkunft erklaert."""

    pid: int
    parent_name: str
    create_time: float
    started_at: str
    base_cmd: str
    in_path: bool
    tag: str
    cmdline: str


class ProcessWatcher:
    """Beobachtet neu gestartete Prozesse.

    Ob ein Prozess zu einem PATH-Binary gehoert, entscheidet seine Einordnung,
    nicht ob er ueberhaupt auftaucht: GUI-Programme liegen meist ausserhalb des
    PATH (Obsidian unter %LOCALAPPDATA%, Firefox unter Program Files) und waeren
    sonst unsichtbar.
    """

    def __init__(self, known_binaries: set[str]) -> None:
        self.known_binaries = known_binaries
        self._seen_keys: set[tuple[int, float]] = set()
        self._initialized = False

    def poll_new_processes(self) -> list[DetectedProcess]:
        """Gibt die seit dem letzten Aufruf neu gestarteten Prozesse zurueck."""
        snapshot = [
            proc.info
            for proc in psutil.process_iter(attrs=PROC_ATTRS)
            if proc.info.get("pid") is not None
        ]
        # Elternnamen aus demselben Durchlauf, statt pro Treffer nachzufragen:
        # das kostet keine zusaetzlichen Syscalls und kann nicht ins Leere
        # laufen, wenn der Elternprozess inzwischen beendet ist.
        names_by_pid = {info["pid"]: (info.get("name") or "") for info in snapshot}

        current_keys: set[tuple[int, float]] = set()
        new_rows: list[DetectedProcess] = []

        for info in snapshot:
            key = (info["pid"], float(info.get("create_time") or 0.0))
            current_keys.add(key)

            if key in self._seen_keys or not self._initialized:
                continue

            new_rows.append(self._describe(info, names_by_pid))

        self._seen_keys = current_keys
        self._initialized = True
        new_rows.sort(key=lambda row: row.create_time)
        return new_rows

    def _describe(
        self, info: dict[str, object], names_by_pid: dict[int, str]
    ) -> DetectedProcess:
        name = str(info.get("name") or "").strip()
        cmdline = info.get("cmdline") or []
        exe = str(info.get("exe") or "")
        base_cmd = Path(cmdline[0]).name if cmdline else (name or Path(exe).name)
        create_time = float(info.get("create_time") or 0.0)
        ppid = int(info.get("ppid") or 0)
        in_path = (base_cmd.lower() if IS_WINDOWS else base_cmd) in self.known_binaries

        return DetectedProcess(
            pid=int(info["pid"]),
            parent_name=names_by_pid.get(ppid) or "?",
            create_time=create_time,
            started_at=time.strftime("%H:%M:%S", time.localtime(create_time))
            if create_time
            else "",
            base_cmd=base_cmd,
            in_path=in_path,
            tag="CMD" if in_path else "APP",
            # Ohne cmdline (Rechte, Kernel-Thread) bleibt der exe-Pfad die beste
            # Auskunft darueber, was da eigentlich gestartet wurde.
            cmdline=" ".join(cmdline) if cmdline else (exe or base_cmd),
        )
