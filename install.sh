#!/usr/bin/env sh
# Setup fuer gui2terminal (g2t).
#
# Laeuft auf Linux und -- weil es ein sh-Script ist -- unter Windows nur in
# Git Bash, MSYS2 oder WSL. Fuer natives Windows (PowerShell) liegt
# install.ps1 daneben.
#
# Das Script installiert nichts heimlich: jeder Eingriff ins System wird
# vorher genannt und einzeln bestaetigt. Mit --yes laeuft es ohne Rueckfragen.

set -eu

MIN_PY_MAJOR=3
MIN_PY_MINOR=10
VENV_DIR=".venv"
ASSUME_YES=0

# Haelt fest, was dieses Script am System geaendert hat. uninstall.sh liest es,
# um nur das zurueckzudrehen, was wirklich von hier kam -- ein Python, das
# vorher schon installiert war, darf ein Deinstallieren nicht mitnehmen.
MANIFEST=".g2t-install"

# ---------------------------------------------------------------- Ausgabe ---

say()  { printf '%s\n' "$*"; }
step() { printf '\n==> %s\n' "$*"; }
warn() { printf '!   %s\n' "$*" >&2; }
die()  { printf '\nFEHLER: %s\n' "$*" >&2; exit 1; }

ask() {
    # ask "Frage" -> 0 = ja, 1 = nein
    if [ "$ASSUME_YES" -eq 1 ]; then
        say "    $1 -> ja (--yes)"
        return 0
    fi
    printf '    %s [j/N] ' "$1"
    read -r reply || reply=""
    case "$reply" in
        j|J|y|Y|ja|JA|yes|YES) return 0 ;;
        *) return 1 ;;
    esac
}

record() {
    # record schluessel wert -- wird angehaengt, nicht ueberschrieben: ein
    # zweiter Lauf soll nicht vergessen, was der erste angefasst hat.
    printf '%s=%s\n' "$1" "$2" >> "$MANIFEST"
}

usage() {
    say "gui2terminal -- Setup"
    say ""
    say "Aufruf:  ./install.sh [--yes] [--help]"
    say ""
    say "  --yes   Alle Rueckfragen mit ja beantworten (fuer CI oder Skripte)."
    say "  --help  Diese Hilfe."
    say ""
    say "Das Script sucht ein Python >= 3.10, installiert fehlende Systempakete"
    say "ueber den Paketmanager der Distribution, legt ein virtuelles Environment"
    say "in .venv an und installiert die Abhaengigkeiten aus requirements.txt"
    say "hinein. Das System-Python wird dabei nicht veraendert."
    say ""
    say "Auf Wunsch wird ausserdem der Startbefehl 'g2t' angelegt."
    say "Jede Systemaenderung wird in $MANIFEST notiert; ./uninstall.sh"
    say "dreht genau diese Aenderungen wieder zurueck."
}

for arg in "$@"; do
    case "$arg" in
        -y|--yes) ASSUME_YES=1 ;;
        -h|--help) usage; exit 0 ;;
        *) die "Unbekannte Option: $arg (siehe --help)" ;;
    esac
done

cd "$(dirname "$0")"

say "#####################################"
say "#                                   #"
say "#         gui2terminal              #"
say "#                                   #"
say "#####################################"

# ------------------------------------------------------------- Plattform ---

case "$(uname -s)" in
    Linux*)               PLATFORM="linux" ;;
    MINGW*|MSYS*|CYGWIN*) PLATFORM="windows" ;;
    Darwin*)              PLATFORM="macos" ;;
    *)                    PLATFORM="unbekannt" ;;
esac

step "Plattform: $(uname -s) -> $PLATFORM"

if [ "$PLATFORM" = "macos" ]; then
    warn "macOS ist ungetestet. Die Commands-Liste sollte gehen, der Logs-Tab"
    warn "braucht journalctl und bleibt leer."
fi
if [ "$PLATFORM" = "unbekannt" ]; then
    warn "Unbekanntes System -- das Script versucht es trotzdem."
fi

# ---------------------------------------------------- Python finden/pruefen ---

py_version_ok() {
    # Erfolgreich, wenn das uebergebene Kommando ein Python >= MIN ist. Die
    # Pruefung macht Python selbst, damit kein Versions-String geparst wird.
    "$@" -c "import sys; raise SystemExit(0 if sys.version_info >= ($MIN_PY_MAJOR, $MIN_PY_MINOR) else 1)" 2>/dev/null
}

find_python() {
    # Setzt PYTHON. Auf Windows kann das "py -3" sein, deshalb eine
    # Kommandozeile und kein einzelner Pfad.
    PYTHON=""
    if [ "$PLATFORM" = "windows" ]; then
        candidates="py|python|python3"
    else
        candidates="python3|python"
    fi

    old_ifs="$IFS"
    IFS="|"
    for cand in $candidates; do
        IFS="$old_ifs"
        command -v "$cand" >/dev/null 2>&1 || { IFS="|"; continue; }
        if [ "$cand" = "py" ]; then
            if py_version_ok py -3; then
                PYTHON="py -3"
                return 0
            fi
        elif py_version_ok "$cand"; then
            PYTHON="$cand"
            return 0
        fi
        IFS="|"
    done
    IFS="$old_ifs"
    return 1
}

python_version_string() {
    # shellcheck disable=SC2086
    $PYTHON -c "import sys;print(sys.version.split()[0])" 2>/dev/null || printf '?'
}

detect_pkg_manager() {
    for mgr in apt-get dnf pacman zypper apk; do
        if command -v "$mgr" >/dev/null 2>&1; then
            printf '%s' "$mgr"
            return 0
        fi
    done
    return 1
}

run_privileged() {
    # Fuehrt die Argumente als root aus -- mit sudo, wenn wir nicht root sind.
    if [ "$(id -u)" = "0" ]; then
        "$@"
    elif command -v sudo >/dev/null 2>&1; then
        say "    sudo $*"
        sudo "$@"
    else
        die "Brauche root fuer: $* -- aber weder root noch sudo vorhanden."
    fi
}

install_python_linux() {
    mgr=$(detect_pkg_manager) || die "Kein bekannter Paketmanager gefunden. Installiere manuell: Python >= $MIN_PY_MAJOR.$MIN_PY_MINOR, das venv-Modul und Tkinter."

    # Tkinter und venv stecken je nach Distribution in eigenen Paketen --
    # genau daran scheitert ein Start sonst mit "No module named tkinter".
    case "$mgr" in
        apt-get) pkgs="python3 python3-venv python3-tk" ;;
        dnf)     pkgs="python3 python3-tkinter" ;;
        pacman)  pkgs="python tk" ;;
        zypper)  pkgs="python3 python3-tk" ;;
        apk)     pkgs="python3 py3-tkinter" ;;
        *)       die "Paketmanager $mgr ist nicht eingeplant." ;;
    esac

    say "    Paketmanager: $mgr"
    say "    Zu installieren: $pkgs"
    ask "Diese Pakete jetzt installieren?" || die "Abgebrochen -- ohne Python und Tkinter geht es nicht weiter."

    # Wortaufteilung ist hier gewollt: pkgs ist eine Liste.
    # shellcheck disable=SC2086
    case "$mgr" in
        apt-get) run_privileged apt-get update
                 run_privileged apt-get install -y $pkgs ;;
        dnf)     run_privileged dnf install -y $pkgs ;;
        pacman)  run_privileged pacman -Sy --needed --noconfirm $pkgs ;;
        zypper)  run_privileged zypper --non-interactive install $pkgs ;;
        apk)     run_privileged apk add --no-cache $pkgs ;;
    esac

    record pkg_manager "$mgr"
    record packages "$pkgs"
}

install_python_windows() {
    if ! command -v winget >/dev/null 2>&1; then
        die "Kein winget gefunden. Installiere Python >= $MIN_PY_MAJOR.$MIN_PY_MINOR von python.org und starte das Script neu."
    fi
    say "    winget install --id Python.Python.3.13 -e"
    ask "Python jetzt per winget installieren?" || die "Abgebrochen -- ohne Python geht es nicht weiter."
    winget install --id Python.Python.3.13 -e --accept-source-agreements --accept-package-agreements
    record winget Python.Python.3.13
    say ""
    warn "winget aendert PATH nur fuer neue Shells. Schliesse dieses Fenster,"
    warn "oeffne es neu und starte ./install.sh noch einmal."
    exit 0
}

step "Python >= $MIN_PY_MAJOR.$MIN_PY_MINOR suchen"

if find_python; then
    say "    gefunden: $PYTHON ($(python_version_string))"
else
    warn "Kein passendes Python gefunden."
    case "$PLATFORM" in
        linux)   install_python_linux ;;
        windows) install_python_windows ;;
        *)       die "Installiere Python >= $MIN_PY_MAJOR.$MIN_PY_MINOR selbst und starte neu." ;;
    esac
    find_python || die "Python ist installiert, aber nicht auffindbar. Neue Shell oeffnen und nochmal versuchen."
    say "    gefunden: $PYTHON ($(python_version_string))"
fi

# --------------------------------------------------------------- Tkinter ---

step "Tkinter pruefen (die GUI steht und faellt damit)"

# shellcheck disable=SC2086
if $PYTHON -c "import tkinter" >/dev/null 2>&1; then
    say "    tkinter ist da"
elif [ "$PLATFORM" = "linux" ]; then
    warn "tkinter fehlt -- auf Linux ist das ein eigenes Paket."
    install_python_linux
    # shellcheck disable=SC2086
    $PYTHON -c "import tkinter" >/dev/null 2>&1 || die "tkinter laesst sich weiterhin nicht importieren."
    say "    tkinter ist jetzt da"
else
    die "tkinter fehlt. Unter Windows: Python-Installer erneut ausfuehren und 'tcl/tk and IDLE' anwaehlen."
fi

# ------------------------------------------------------- Virtual Environment ---

step "Virtuelles Environment in $VENV_DIR"

if [ "$PLATFORM" = "windows" ]; then
    VENV_PY="$VENV_DIR/Scripts/python.exe"
else
    VENV_PY="$VENV_DIR/bin/python"
fi

if [ -x "$VENV_PY" ]; then
    say "    existiert schon, wird weiterverwendet"
else
    # Ein venv statt "pip --break-system-packages": das System-Python bleibt
    # unangetastet, und Distributionen mit PEP-668-Schutz meckern nicht.
    # shellcheck disable=SC2086
    $PYTHON -m venv "$VENV_DIR" || die "venv liess sich nicht anlegen. Auf Debian/Ubuntu fehlt dafuer meist das Paket python3-venv."
    record venv "$VENV_DIR"
    say "    angelegt"
fi

step "Abhaengigkeiten installieren"

[ -f requirements.txt ] || die "requirements.txt fehlt -- stehst du im Projektverzeichnis?"

"$VENV_PY" -m pip install --upgrade pip --quiet --disable-pip-version-check ||
    warn "pip liess sich nicht aktualisieren -- weiter mit der vorhandenen Version."
"$VENV_PY" -m pip install -r requirements.txt --quiet --disable-pip-version-check ||
    die "Installation aus requirements.txt fehlgeschlagen."
say "    aus requirements.txt installiert"

# -------------------------------------------------------------- Zugriffe ---

step "Zugriffe pruefen, die das Programm braucht"

# 1) Prozessliste mit Kommandozeile. Ohne cmdline bleibt eine Zeile im
#    Fenster nahezu leer, deshalb wird genau das gezaehlt.
"$VENV_PY" - <<'PYCHECK' || warn "Die Pruefung der Prozessliste ist fehlgeschlagen."
import psutil

total = readable = 0
for proc in psutil.process_iter(attrs=["pid", "cmdline"]):
    total += 1
    if proc.info.get("cmdline"):
        readable += 1

print(f"    Prozesse sichtbar: {total}, davon mit lesbarer Kommandozeile: {readable}")
if total and readable * 2 < total:
    print("    Hinweis: bei der Mehrheit ist die Kommandozeile nicht lesbar.")
    print("    Fremde Prozesse zeigen dann nur ihren Namen.")
PYCHECK

# 2) Journal-Logs. Der Logs-Tab liest journalctl; fremde Units sieht nur, wer
#    in systemd-journal oder adm ist. Das ist eine dauerhafte Rechteaenderung,
#    deshalb nur auf ausdrueckliches Ja.
if [ "$PLATFORM" = "linux" ] && command -v journalctl >/dev/null 2>&1; then
    if id -nG 2>/dev/null | tr ' ' '\n' | grep -qx -e systemd-journal -e adm; then
        say "    Journal-Zugriff: ok (Gruppe systemd-journal/adm)"
    else
        warn "Journal-Zugriff fehlt: der Logs-Tab sieht nur deine eigenen Logs."
        warn "Abhilfe: Mitgliedschaft in der Gruppe systemd-journal."
        if ask "Dich jetzt zur Gruppe systemd-journal hinzufuegen (braucht Neuanmeldung)?"; then
            if run_privileged usermod -aG systemd-journal "$(id -un)"; then
                record group systemd-journal
                warn "Erledigt -- wirksam erst nach Ab- und Neuanmeldung."
            fi
        else
            say "    uebersprungen"
        fi
    fi
elif [ "$PLATFORM" != "linux" ]; then
    say "    journalctl gibt es hier nicht -- der Logs-Tab sagt das im Fenster."
fi

# 3) Grafische Anzeige. Ohne DISPLAY/WAYLAND_DISPLAY startet kein Fenster,
#    typisch in einer SSH-Sitzung ohne X-Forwarding.
if [ "$PLATFORM" = "linux" ] && [ -z "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
    warn "Weder DISPLAY noch WAYLAND_DISPLAY gesetzt -- eine GUI kann so nicht"
    warn "starten (SSH ohne X-Forwarding?)."
fi

# ------------------------------------------------------------- Abschluss ---

step "Gegenprobe: laesst sich alles importieren?"
"$VENV_PY" -c "import tkinter, psutil; print('    tkinter', tkinter.TkVersion, '| psutil', psutil.__version__)" ||
    die "Import fehlgeschlagen -- das Setup ist nicht vollstaendig."

# --------------------------------------------------------- Startbefehl g2t ---

step "Startbefehl 'g2t' einrichten"

PROJECT_DIR=$(pwd -P)
BIN_DIR="${XDG_BIN_HOME:-$HOME/.local/bin}"
LAUNCHER="$BIN_DIR/g2t"

say "    $LAUNCHER"
say "    startet: $PROJECT_DIR"

if ask "Startbefehl 'g2t' jetzt anlegen?"; then
    mkdir -p "$BIN_DIR" || die "$BIN_DIR laesst sich nicht anlegen."

    # Das Wrapper-Script wechselt selbst ins Projektverzeichnis: ohne das
    # findet Python das Paket src nicht, egal von wo g2t aufgerufen wird.
    # PROJECT_DIR wird hier absichtlich eingesetzt, \$@ bleibt stehen.
    cat > "$LAUNCHER" <<EOF
#!/bin/sh
# Von install.sh angelegt. Wieder entfernen: ./uninstall.sh
cd "$PROJECT_DIR" || exit 1
exec "$PROJECT_DIR/$VENV_PY" -m src.main "\$@"
EOF
    chmod +x "$LAUNCHER" || die "$LAUNCHER laesst sich nicht ausfuehrbar machen."
    record launcher "$LAUNCHER"
    say "    angelegt"

    case ":$PATH:" in
        *":$BIN_DIR:"*)
            say "    $BIN_DIR liegt im PATH -- 'g2t' geht sofort" ;;
        *)
            warn "$BIN_DIR liegt nicht im PATH. Diese Zeile in ~/.profile"
            warn "oder ~/.bashrc aufnehmen und die Shell neu oeffnen:"
            warn ""
            warn "    export PATH=\"\$PATH:$BIN_DIR\"" ;;
    esac
else
    say "    uebersprungen"
fi

# ------------------------------------------------------------- Abschluss ---

step "Fertig. Starten mit:"
say ""
if [ -x "$LAUNCHER" ]; then
    say "    g2t                     (von ueberall)"
    say "    g2t &                   (im Hintergrund, Terminal bleibt frei)"
else
    say "    $VENV_PY -m src.main"
    say "    (aus dem Projektverzeichnis, sonst findet Python das Paket src nicht)"
fi
say ""
say "  Wieder entfernen:  ./uninstall.sh"
say ""
