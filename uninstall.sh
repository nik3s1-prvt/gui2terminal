#!/usr/bin/env sh
# Deinstallation von gui2terminal (g2t).
#
# Dreht zurueck, was install.sh angelegt hat. Grundlage ist das Protokoll
# .g2t-install: entfernt wird nur, was dort steht. Ein Python, das vor dem
# Setup schon vorhanden war, taucht dort nicht auf und bleibt unangetastet.
#
# Das Projektverzeichnis selbst wird nicht geloescht -- das ist dein Klon.

set -eu

VENV_DIR=".venv"
MANIFEST=".g2t-install"
ASSUME_YES=0
PURGE=0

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

usage() {
    say "gui2terminal -- Deinstallation"
    say ""
    say "Aufruf:  ./uninstall.sh [--yes] [--purge] [--help]"
    say ""
    say "  --yes     Alle Rueckfragen mit ja beantworten. Systempakete und"
    say "            Python bleiben dabei erhalten -- die will niemand"
    say "            unbeabsichtigt in einem Script verlieren."
    say "  --purge   Auch Python und die Systempakete entfernen, die install.sh"
    say "            installiert hat. Zusammen mit --yes ohne Rueckfrage."
    say "  --help    Diese Hilfe."
    say ""
    say "Ohne --purge wird im Dialog trotzdem gefragt, ob Python mit weg soll."
    say "Entfernt wird immer nur, was in $MANIFEST protokolliert ist."
    say "Das Projektverzeichnis selbst bleibt liegen."
}

for arg in "$@"; do
    case "$arg" in
        -y|--yes) ASSUME_YES=1 ;;
        --purge) PURGE=1 ;;
        -h|--help) usage; exit 0 ;;
        *) die "Unbekannte Option: $arg (siehe --help)" ;;
    esac
done

cd "$(dirname "$0")"

say "#####################################"
say "#                                   #"
say "#   gui2terminal  deinstallieren    #"
say "#                                   #"
say "#####################################"

# --------------------------------------------------------------- Protokoll ---

manifest_values() {
    # manifest_values schluessel -> die Werte dieses Schluessels, einmal je Wert.
    [ -f "$MANIFEST" ] || return 0
    sed -n "s/^$1=//p" "$MANIFEST" | sort -u
}

step "Protokoll lesen"

if [ -f "$MANIFEST" ]; then
    say "    $MANIFEST gefunden"
else
    warn "Kein $MANIFEST vorhanden."
    warn "Entweder wurde nie installiert, oder mit einer aelteren Version des"
    warn "Setups. Systempakete werden dann nicht angefasst -- es ist nicht"
    warn "bekannt, ob sie von hier kamen. .venv und ein Startbefehl an der"
    warn "ueblichen Stelle werden trotzdem angeboten."
fi

run_privileged() {
    if [ "$(id -u)" = "0" ]; then
        "$@"
    elif command -v sudo >/dev/null 2>&1; then
        say "    sudo $*"
        sudo "$@"
    else
        warn "Brauche root fuer: $* -- aber weder root noch sudo vorhanden."
        return 1
    fi
}

# ------------------------------------------------------------- Startbefehl ---

step "Startbefehl 'g2t'"

launchers=$(manifest_values launcher)
# Auch ohne Protokoll an der Stelle nachsehen, die install.sh benutzt.
if [ -z "$launchers" ]; then
    fallback="${XDG_BIN_HOME:-$HOME/.local/bin}/g2t"
    [ -f "$fallback" ] && launchers="$fallback"
fi

if [ -z "$launchers" ]; then
    say "    keiner gefunden"
else
    for launcher in $launchers; do
        if [ ! -e "$launcher" ]; then
            say "    $launcher ist schon weg"
            continue
        fi
        # Nur entfernen, wenn es wirklich unser Wrapper ist: ein fremdes g2t
        # im PATH darf dieses Script nicht loeschen.
        if ! grep -q "install.sh angelegt" "$launcher" 2>/dev/null; then
            warn "$launcher stammt nicht von install.sh -- bleibt liegen."
            continue
        fi
        if ask "$launcher loeschen?"; then
            rm -f "$launcher" && say "    geloescht"
        else
            say "    behalten"
        fi
    done
fi

# -------------------------------------------------------------------- venv ---

step "Virtuelles Environment"

if [ -d "$VENV_DIR" ]; then
    say "    $VENV_DIR ($(du -sh "$VENV_DIR" 2>/dev/null | cut -f1 || printf '?'))"
    if ask "$VENV_DIR mit allen installierten Paketen loeschen?"; then
        rm -rf "$VENV_DIR" && say "    geloescht"
    else
        say "    behalten"
    fi
else
    say "    kein $VENV_DIR vorhanden"
fi

step "Python-Cache"

if find . -name __pycache__ -type d -prune 2>/dev/null | grep -q .; then
    if ask "__pycache__-Verzeichnisse loeschen?"; then
        find . -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true
        say "    geloescht"
    else
        say "    behalten"
    fi
else
    say "    keiner vorhanden"
fi

# --------------------------------------------------------- Journal-Gruppe ---

groups_added=$(manifest_values group)

if [ -n "$groups_added" ]; then
    step "Gruppenmitgliedschaft"
    for grp in $groups_added; do
        if ! id -nG 2>/dev/null | tr ' ' '\n' | grep -qx "$grp"; then
            say "    nicht mehr in $grp"
            continue
        fi
        say "    install.sh hat dich zur Gruppe $grp hinzugefuegt"
        if ask "Aus der Gruppe $grp wieder austragen?"; then
            if command -v gpasswd >/dev/null 2>&1; then
                run_privileged gpasswd -d "$(id -un)" "$grp" >/dev/null &&
                    warn "Erledigt -- wirksam erst nach Ab- und Neuanmeldung."
            elif command -v deluser >/dev/null 2>&1; then
                run_privileged deluser "$(id -un)" "$grp" >/dev/null &&
                    warn "Erledigt -- wirksam erst nach Ab- und Neuanmeldung."
            else
                warn "Weder gpasswd noch deluser vorhanden -- bitte manuell."
            fi
        else
            say "    behalten"
        fi
    done
fi

# ------------------------------------------------- Python und Systempakete ---

pkg_manager=$(manifest_values pkg_manager | head -n 1)
packages=$(manifest_values packages | tr '\n' ' ')
winget_pkgs=$(manifest_values winget)

if [ -n "$pkg_manager$winget_pkgs" ]; then
    step "Python und Systempakete"

    say "    install.sh hat Folgendes installiert:"
    [ -n "$packages" ]    && say "      $pkg_manager: $packages"
    [ -n "$winget_pkgs" ] && say "      winget: $(printf '%s' "$winget_pkgs" | tr '\n' ' ')"
    say ""
    warn "Das ist der weitreichende Teil: an Python haengen auf einem"
    warn "Linux-System ueblicherweise Systemwerkzeuge, die danach nicht mehr"
    warn "starten. Nur machen, wenn du weisst, dass du Python nicht brauchst."

    do_purge=0
    if [ "$PURGE" -eq 1 ]; then
        ask "Diese Pakete jetzt entfernen?" && do_purge=1
    elif [ "$ASSUME_YES" -eq 1 ]; then
        say "    uebersprungen (--yes allein entfernt kein Python, dafuer --purge)"
    else
        ask "Python und diese Pakete wirklich mitentfernen?" && do_purge=1
    fi

    if [ "$do_purge" -eq 1 ] && [ -n "$packages" ]; then
        # apt kann vorher zeigen, was alles mitgehen wuerde -- diese Zahl ist
        # oft das ueberzeugendste Argument dagegen.
        if [ "$pkg_manager" = "apt-get" ]; then
            # shellcheck disable=SC2086
            count=$(apt-get -s remove $packages 2>/dev/null | grep -c '^Remv ' || printf '?')
            say ""
            warn "apt wuerde dabei $count Pakete entfernen."
            ask "Weiter?" || do_purge=0
        fi
    fi

    if [ "$do_purge" -eq 1 ]; then
        # shellcheck disable=SC2086
        case "$pkg_manager" in
            apt-get) run_privileged apt-get remove -y $packages || warn "apt-get remove fehlgeschlagen." ;;
            dnf)     run_privileged dnf remove -y $packages || warn "dnf remove fehlgeschlagen." ;;
            pacman)  run_privileged pacman -Rs --noconfirm $packages || warn "pacman -Rs fehlgeschlagen." ;;
            zypper)  run_privileged zypper --non-interactive remove $packages || warn "zypper remove fehlgeschlagen." ;;
            apk)     run_privileged apk del $packages || warn "apk del fehlgeschlagen." ;;
            "")      : ;;
            *)       warn "Paketmanager $pkg_manager ist nicht eingeplant -- bitte manuell." ;;
        esac

        for pkg in $winget_pkgs; do
            if command -v winget >/dev/null 2>&1; then
                winget uninstall --id "$pkg" -e || warn "winget uninstall $pkg fehlgeschlagen."
            else
                warn "Kein winget vorhanden -- $pkg bitte ueber die Windows-Einstellungen."
            fi
        done
        say "    erledigt"
    else
        say "    Python und Systempakete bleiben erhalten"
    fi
fi

# -------------------------------------------------------------- Protokoll ---

if [ -f "$MANIFEST" ]; then
    step "Protokoll"
    if ask "$MANIFEST loeschen?"; then
        rm -f "$MANIFEST" && say "    geloescht"
    else
        say "    behalten"
    fi
fi

# -------------------------------------------------------------- Abschluss ---

step "Fertig."
say ""
say "  Das Projektverzeichnis selbst ist noch da. Wenn auch das weg soll:"
say ""
say "      cd .. && rm -rf \"$(basename "$(pwd -P)")\""
say ""
