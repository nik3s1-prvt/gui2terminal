import os
from pathlib import Path

DEFAULT_PATHEXT = ".COM;.EXE;.BAT;.CMD"


def _executable_suffixes() -> set[str]:
    """Die Endungen, die Windows als ausfuehrbar betrachtet (aus PATHEXT)."""
    raw = os.environ.get("PATHEXT") or DEFAULT_PATHEXT
    return {suffix.lower() for suffix in raw.split(os.pathsep) if suffix.strip()}


def scan_path_binaries() -> dict[str, str]:
    """Findet alle ausfuehrbaren Dateien in PATH und liefert {befehlsname: pfad}.

    Auf Windows liefert os.access(..., os.X_OK) fuer jede existierende Datei True,
    also auch fuer DLLs und Textdateien in den PATH-Ordnern. Dort entscheidet
    deshalb PATHEXT. Jeder Treffer wird unter seinem vollen Namen (``git.exe``)
    und unter dem Namen ohne Endung (``git``) hinterlegt: der Prozessname traegt
    die Endung, die Wiki-Zuordnung braucht sie nicht.
    """
    binaries: dict[str, str] = {}
    path_env = os.environ.get("PATH", "")
    is_windows = os.name == "nt"
    suffixes = _executable_suffixes() if is_windows else set()

    for raw_dir in path_env.split(os.pathsep):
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

            binaries.setdefault(entry.name, entry.path)
            if is_windows:
                binaries.setdefault(Path(entry.name).stem, entry.path)

    return binaries
