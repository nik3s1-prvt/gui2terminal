# Deinstallation von gui2terminal (g2t) unter Windows.
#
# Dreht zurueck, was install.ps1 angelegt hat. Grundlage ist das Protokoll
# .g2t-install: entfernt wird nur, was dort steht. Ein Python, das vor dem
# Setup schon vorhanden war, taucht dort nicht auf und bleibt unangetastet.
#
# Das Projektverzeichnis selbst wird nicht geloescht -- das ist dein Klon.
#
#   powershell -ExecutionPolicy Bypass -File .\uninstall.ps1

[CmdletBinding()]
param(
    [switch]$Yes,
    [switch]$Purge,
    [switch]$Help
)

$ErrorActionPreference = "Stop"

$VenvDir = ".venv"
$Manifest = ".g2t-install"

function Write-Step { param([string]$Text) Write-Host ""; Write-Host "==> $Text" }
function Write-Note { param([string]$Text) Write-Host "    $Text" }
function Write-Warn { param([string]$Text) Write-Warning $Text }

function Confirm-Action {
    param([string]$Question)
    if ($Yes) {
        Write-Note "$Question -> ja (-Yes)"
        return $true
    }
    $reply = Read-Host "    $Question [j/N]"
    return @("j", "ja", "y", "yes") -contains $reply.Trim().ToLower()
}

if ($Help) {
    Write-Host "gui2terminal -- Deinstallation"
    Write-Host ""
    Write-Host "Aufruf:  .\uninstall.ps1 [-Yes] [-Purge] [-Help]"
    Write-Host ""
    Write-Host "  -Yes     Alle Rueckfragen mit ja beantworten. Python bleibt"
    Write-Host "           dabei erhalten -- das will niemand unbeabsichtigt"
    Write-Host "           in einem Script verlieren."
    Write-Host "  -Purge   Auch das Python entfernen, das install.ps1 per winget"
    Write-Host "           installiert hat. Mit -Yes ohne Rueckfrage."
    Write-Host "  -Help    Diese Hilfe."
    Write-Host ""
    Write-Host "Ohne -Purge wird im Dialog trotzdem gefragt, ob Python mit weg soll."
    Write-Host "Entfernt wird immer nur, was in $Manifest protokolliert ist."
    Write-Host "Das Projektverzeichnis selbst bleibt liegen."
    exit 0
}

Set-Location -LiteralPath $PSScriptRoot

Write-Host "#####################################"
Write-Host "#                                   #"
Write-Host "#   gui2terminal  deinstallieren    #"
Write-Host "#                                   #"
Write-Host "#####################################"

# --------------------------------------------------------------- Protokoll ---

function Get-ManifestValues {
    # Die Werte eines Schluessels, einmal je Wert.
    param([string]$Key)
    if (-not (Test-Path -LiteralPath $Manifest)) { return @() }
    return @(
        Get-Content -LiteralPath $Manifest |
            Where-Object { $_ -like "$Key=*" } |
            ForEach-Object { $_.Substring($Key.Length + 1) } |
            Where-Object { $_ } |
            Select-Object -Unique
    )
}

Write-Step "Protokoll lesen"

if (Test-Path -LiteralPath $Manifest) {
    Write-Note "$Manifest gefunden"
} else {
    Write-Warn "Kein $Manifest vorhanden."
    Write-Warn "Entweder wurde nie installiert, oder mit einer aelteren Version des Setups. Python wird dann nicht angefasst -- es ist nicht bekannt, ob es von hier kam. .venv und ein Startbefehl an der ueblichen Stelle werden trotzdem angeboten."
}

# ------------------------------------------------------------- Startbefehl ---

Write-Step "Startbefehl 'g2t'"

$launchers = Get-ManifestValues -Key "launcher"
if ($launchers.Count -eq 0) {
    # Auch ohne Protokoll an der Stelle nachsehen, die install.ps1 benutzt.
    $fallback = Join-Path $env:LOCALAPPDATA "Programs\g2t\g2t.cmd"
    if (Test-Path -LiteralPath $fallback) { $launchers = @($fallback) }
}

if ($launchers.Count -eq 0) {
    Write-Note "keiner gefunden"
}
foreach ($launcher in $launchers) {
    if (-not (Test-Path -LiteralPath $launcher)) {
        Write-Note "$launcher ist schon weg"
        continue
    }
    # Nur entfernen, wenn es wirklich unser Wrapper ist: ein fremdes g2t.cmd
    # im PATH darf dieses Script nicht loeschen.
    if (-not (Select-String -LiteralPath $launcher -Pattern "install.ps1 angelegt" -Quiet)) {
        Write-Warn "$launcher stammt nicht von install.ps1 -- bleibt liegen."
        continue
    }
    if (Confirm-Action "$launcher loeschen?") {
        Remove-Item -LiteralPath $launcher -Force
        Write-Note "geloescht"

        # Das Verzeichnis nur mitnehmen, wenn es dadurch leer geworden ist.
        $dir = Split-Path -Parent $launcher
        if ((Test-Path -LiteralPath $dir) -and -not (Get-ChildItem -LiteralPath $dir -Force)) {
            Remove-Item -LiteralPath $dir -Force
            Write-Note "$dir war leer und ist jetzt weg"
        }
    } else {
        Write-Note "behalten"
    }
}

# -------------------------------------------------------------- PATH-Eintrag ---

$pathEntries = Get-ManifestValues -Key "path_entry"
if ($pathEntries.Count -gt 0) {
    Write-Step "PATH-Eintrag"
    foreach ($entry in $pathEntries) {
        # Nur die Benutzer-Variable, und nur den einen Eintrag: alles andere
        # im PATH gehoert nicht diesem Projekt.
        $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
        $current = @()
        if ($userPath) { $current = $userPath -split ';' | Where-Object { $_ } }

        if ($current -notcontains $entry) {
            Write-Note "$entry steht nicht mehr im PATH"
            continue
        }
        Write-Note "install.ps1 hat $entry in deinen PATH aufgenommen"
        if (Confirm-Action "Diesen Eintrag wieder entfernen?") {
            $kept = $current | Where-Object { $_ -ne $entry }
            [Environment]::SetEnvironmentVariable("Path", ($kept -join ';'), "User")
            Write-Note "entfernt"
            Write-Warn "Gilt erst in neu geoeffneten Fenstern."
        } else {
            Write-Note "behalten"
        }
    }
}

# -------------------------------------------------------------------- venv ---

Write-Step "Virtuelles Environment"

if (Test-Path -LiteralPath $VenvDir) {
    $size = (Get-ChildItem -LiteralPath $VenvDir -Recurse -Force -ErrorAction SilentlyContinue |
        Measure-Object -Property Length -Sum).Sum
    $mb = [math]::Round(($size / 1MB), 1)
    Write-Note "$VenvDir ($mb MB)"
    if (Confirm-Action "$VenvDir mit allen installierten Paketen loeschen?") {
        Remove-Item -LiteralPath $VenvDir -Recurse -Force
        Write-Note "geloescht"
    } else {
        Write-Note "behalten"
    }
} else {
    Write-Note "kein $VenvDir vorhanden"
}

Write-Step "Python-Cache"

$caches = @(Get-ChildItem -Path . -Filter "__pycache__" -Recurse -Directory -Force -ErrorAction SilentlyContinue)
if ($caches.Count -gt 0) {
    if (Confirm-Action "$($caches.Count) __pycache__-Verzeichnisse loeschen?") {
        foreach ($cache in $caches) {
            Remove-Item -LiteralPath $cache.FullName -Recurse -Force -ErrorAction SilentlyContinue
        }
        Write-Note "geloescht"
    } else {
        Write-Note "behalten"
    }
} else {
    Write-Note "keiner vorhanden"
}

# ------------------------------------------------------------------ Python ---

$wingetPkgs = Get-ManifestValues -Key "winget"

if ($wingetPkgs.Count -gt 0) {
    Write-Step "Python"

    Write-Note "install.ps1 hat per winget installiert:"
    foreach ($pkg in $wingetPkgs) { Write-Note "  $pkg" }
    Write-Host ""
    Write-Warn "Das ist der weitreichende Teil: andere Programme und Scripte auf diesem Rechner koennen dieses Python benutzen. Nur machen, wenn du weisst, dass du es nicht brauchst."

    $doPurge = $false
    if ($Purge) {
        $doPurge = Confirm-Action "Dieses Python jetzt entfernen?"
    } elseif ($Yes) {
        Write-Note "uebersprungen (-Yes allein entfernt kein Python, dafuer -Purge)"
    } else {
        $doPurge = Confirm-Action "Python wirklich mitentfernen?"
    }

    if ($doPurge) {
        if (Get-Command winget -ErrorAction SilentlyContinue) {
            foreach ($pkg in $wingetPkgs) {
                winget uninstall --id $pkg -e
                if ($LASTEXITCODE -ne 0) { Write-Warn "winget uninstall $pkg fehlgeschlagen." }
            }
            Write-Note "erledigt"
        } else {
            Write-Warn "Kein winget vorhanden -- bitte ueber Einstellungen > Apps entfernen."
        }
    } else {
        Write-Note "Python bleibt erhalten"
    }
}

# -------------------------------------------------------------- Protokoll ---

if (Test-Path -LiteralPath $Manifest) {
    Write-Step "Protokoll"
    if (Confirm-Action "$Manifest loeschen?") {
        Remove-Item -LiteralPath $Manifest -Force
        Write-Note "geloescht"
    } else {
        Write-Note "behalten"
    }
}

# -------------------------------------------------------------- Abschluss ---

Write-Step "Fertig."
Write-Host ""
Write-Host "  Das Projektverzeichnis selbst ist noch da. Wenn auch das weg soll:"
Write-Host ""
Write-Host "      Remove-Item -Recurse -Force '$($PSScriptRoot)'"
Write-Host ""
