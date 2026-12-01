from pathlib import Path
from typing import NamedTuple

import psutil

from src.core.wiki_helper import resolve_command_info


class DetectedProcess(NamedTuple):
    """Ein neu erkannter Prozess, der zu einem bekannten PATH-Binary passt."""

    pid: int
    create_time: float
    base_cmd: str
    tag: str
    display_cmd: str
    cmdline_text: str
    info_text: str
    wiki_url: str


class ProcessWatcher:
    """Beobachtet neu gestartete Prozesse und gleicht sie mit bekannten PATH-Binaries ab."""

    def __init__(self, known_binaries: set[str]) -> None:
        self.known_binaries = known_binaries
        self._seen_keys: set[tuple[int, float]] = set()
        self._initialized = False

    def poll_new_processes(self) -> list[DetectedProcess]:
        """Gibt die seit dem letzten Aufruf neu gestarteten Prozesse zurueck."""
        current_keys: set[tuple[int, float]] = set()
        new_rows: list[DetectedProcess] = []

        for proc in psutil.process_iter(attrs=["pid", "name", "cmdline", "create_time"]):
            pid = proc.info.get("pid")
            if pid is None:
                continue

            # create_time haengt an der PID: so wird eine wiederverwendete PID
            # als neuer Prozess erkannt und nicht stillschweigend uebersprungen.
            create_time = float(proc.info.get("create_time") or 0.0)
            key = (pid, create_time)
            current_keys.add(key)

            if key in self._seen_keys or not self._initialized:
                continue

            name = (proc.info.get("name") or "").strip()
            cmdline = proc.info.get("cmdline") or []
            base_cmd = Path(cmdline[0]).name if cmdline else name

            if base_cmd not in self.known_binaries:
                continue

            cmdline_text = " ".join(cmdline) if cmdline else base_cmd
            tag, man_cmd, wiki_url = resolve_command_info(base_cmd)
            info_text = f"{man_cmd}  |  {wiki_url}"
            new_rows.append(
                DetectedProcess(
                    pid=pid,
                    create_time=create_time,
                    base_cmd=base_cmd,
                    tag=tag,
                    display_cmd=f">> {cmdline_text}",
                    cmdline_text=cmdline_text,
                    info_text=info_text,
                    wiki_url=wiki_url,
                )
            )

        self._seen_keys = current_keys
        self._initialized = True
        return new_rows
