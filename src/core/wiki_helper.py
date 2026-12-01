import os
from pathlib import Path

COMMAND_INFO = {
    "mkdir": ("FS", "man mkdir", "https://wiki.ubuntuusers.de/Shell/mkdir/"),
    "ls": ("FS", "man ls", "https://wiki.ubuntuusers.de/Shell/ls/"),
    "rm": ("FS", "man rm", "https://wiki.ubuntuusers.de/Shell/rm/"),
    "cp": ("FS", "man cp", "https://wiki.ubuntuusers.de/Shell/cp/"),
    "mv": ("FS", "man mv", "https://wiki.ubuntuusers.de/Shell/mv/"),
}

FALLBACK_WIKI_URL = "https://wiki.ubuntuusers.de/Startseite/"


def lookup_key(cmd_name: str) -> str:
    """Der Name, unter dem ein Befehl in COMMAND_INFO steht.

    Auf Windows heisst der Prozess ``ls.exe``; die Endung gehoert nicht in die
    Wiki-Zuordnung. Gross-/Kleinschreibung ist dort ebenfalls unerheblich.
    """
    if os.name == "nt":
        return Path(cmd_name).stem.lower()
    return cmd_name


def resolve_command_info(cmd_name: str) -> tuple[str, str, str]:
    """Liefert (tag, man_cmd, wiki_url) fuer einen Befehl."""
    key = lookup_key(cmd_name)
    if key in COMMAND_INFO:
        return COMMAND_INFO[key]
    return ("CMD", f"man {key}", FALLBACK_WIKI_URL)
