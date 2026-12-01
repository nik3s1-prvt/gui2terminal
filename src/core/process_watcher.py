import time
from pathlib import Path
from typing import NamedTuple

import psutil

from src.core.wiki_helper import resolve_command_info

PROC_ATTRS = ["pid", "ppid", "name", "cmdline", "exe", "create_time"]


class DetectedProcess(NamedTuple):
    """Ein neu gestarteter Prozess mit allem, was seine Herkunft erklaert."""

    pid: int
    ppid: int
    parent_name: str
    create_time: float
    started_at: str
    base_cmd: str
    in_path: bool
    tag: str
    display_cmd: str
    cmdline_text: str
    info_text: str
    wiki_url: str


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
            pid = info["pid"]
            create_time = float(info.get("create_time") or 0.0)
            key = (pid, create_time)
            current_keys.add(key)

            if key in self._seen_keys or not self._initialized:
                continue

            new_rows.append(self._describe(info, pid, create_time, names_by_pid))

        self._seen_keys = current_keys
        self._initialized = True
        new_rows.sort(key=lambda row: row.create_time)
        return new_rows

    def _describe(
        self,
        info: dict,
        pid: int,
        create_time: float,
        names_by_pid: dict[int, str],
    ) -> DetectedProcess:
        name = (info.get("name") or "").strip()
        cmdline = info.get("cmdline") or []
        exe = info.get("exe") or ""
        base_cmd = Path(cmdline[0]).name if cmdline else (name or Path(exe).name)

        # Ohne cmdline (Rechte, Kernel-Thread) bleibt der exe-Pfad die beste
        # Auskunft darueber, was da eigentlich gestartet wurde.
        cmdline_text = " ".join(cmdline) if cmdline else (exe or base_cmd)

        in_path = base_cmd in self.known_binaries
        if in_path:
            tag, man_cmd, wiki_url = resolve_command_info(base_cmd)
            info_text = f"{man_cmd}  |  {wiki_url}"
        else:
            # Kein PATH-Befehl: es gibt kein man page und keinen Wiki-Artikel,
            # also auch nichts zu versprechen.
            tag, man_cmd, wiki_url = "APP", "", ""
            info_text = exe or ""

        ppid = int(info.get("ppid") or 0)
        return DetectedProcess(
            pid=pid,
            ppid=ppid,
            parent_name=names_by_pid.get(ppid, "") or "?",
            create_time=create_time,
            started_at=time.strftime("%H:%M:%S", time.localtime(create_time))
            if create_time
            else "",
            base_cmd=base_cmd,
            in_path=in_path,
            tag=tag,
            display_cmd=cmdline_text,
            cmdline_text=cmdline_text,
            info_text=info_text,
            wiki_url=wiki_url,
        )
