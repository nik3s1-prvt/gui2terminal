import os
from pathlib import Path

DEFAULT_PATHEXT = ".COM;.EXE;.BAT;.CMD"


def _executable_suffixes() -> set[str]:
    """Die Endungen, die Windows als ausfuehrbar betrachtet (aus PATHEXT)."""
    raw = os.environ.get("PATHEXT") or DEFAULT_PATHEXT
    return {suffix.lower() for suffix in raw.split(os.pathsep) if suffix.strip()}


def scan_path_binaries() -> set[str]:
    """Liefert die Namen aller ausfuehrbaren Dateien in PATH.

    Auf Windows liefert os.access(..., os.X_OK) fuer jede existierende Datei True,
    also auch fuer DLLs und Textdateien in den PATH-Ordnern. Dort entscheidet
    deshalb PATHEXT. Jeder Treffer kommt dort klein geschrieben und zusaetzlich
    ohne Endung in die Menge: die Datei heisst ``PING.EXE``, der Prozess ``ping``.
    """
    names: set[str] = set()
    is_windows = os.name == "nt"
    suffixes = _executable_suffixes() if is_windows else set()

    for raw_dir in os.environ.get("PATH", "").split(os.pathsep):
        if not raw_dir:
            continue

        try:
            entries = list(os.scandir(raw_dir))
        except OSError:
            # Nicht lesbar, kein Verzeichnis, toter Mount -- PATH-Eintraege sind
            # oft Muell, das darf den Start nicht kosten.
            continue

        for entry in entries:
            try:
                if not entry.is_file():
                    continue
                if is_windows:
                    if Path(entry.name).suffix.lower() not in suffixes:
                        continue
                elif not os.access(entry.path, os.X_OK):
                    continue
            except OSError:
                continue

            if is_windows:
                names.add(entry.name.lower())
                names.add(Path(entry.name).stem.lower())
            else:
                names.add(entry.name)

    return names
