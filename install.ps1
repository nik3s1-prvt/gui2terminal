# Setup fuer gui2terminal (g2t) unter Windows.
#
# install.sh ist ein sh-Script und braucht Git Bash, MSYS2 oder WSL. Dieses
# Script macht dasselbe in nativem PowerShell, ohne Zusatzwerkzeuge.
#
# Es installiert nichts heimlich: jeder Eingriff wird vorher genannt und
# bestaetigt. Mit -Yes laeuft es ohne Rueckfragen.
#
#   powershell -ExecutionPolicy Bypass -File .\install.ps1

[CmdletBinding()]
param(
    [switch]$Yes
)

$ErrorActionPreference = "Stop"

$MinPython = [version]"3.10"
$VenvDir = ".venv"
$WingetPackage = "Python.Python.3.13"

# Haelt fest, was dieses Script am System geaendert hat. uninstall.ps1 liest es,
# um nur das zurueckzudrehen, was wirklich von hier kam -- ein Python, das
# vorher schon installiert war, darf ein Deinstallieren nicht mitnehmen.
$Manifest = ".g2t-install"

function Write-Step { param([string]$Text) Write-Host ""; Write-Host "==> $Text" }
function Write-Note { param([string]$Text) Write-Host "    $Text" }
function Write-Warn { param([string]$Text) Write-Warning $Text }
function Stop-WithError { param([string]$Text) Write-Host ""; Write-Error "FEHLER: $Text"; exit 1 }

function Add-Record {
    # Wird angehaengt, nicht ueberschrieben: ein zweiter Lauf soll nicht
    # vergessen, was der erste angefasst hat.
    param([string]$Key, [string]$Value)
    Add-Content -LiteralPath $Manifest -Value "$Key=$Value" -Encoding utf8
}

function Confirm-Action {
    param([string]$Question)
    if ($Yes) {
        Write-Note "$Question -> ja (-Yes)"
        return $true
    }
    $reply = Read-Host "    $Question [j/N]"
    return @("j", "ja", "y", "yes") -contains $reply.Trim().ToLower()
}

Set-Location -LiteralPath $PSScriptRoot

Write-Host "#####################################"
Write-Host "#                                   #"
Write-Host "#         gui2terminal              #"
Write-Host "#                                   #"
Write-Host "#####################################"

# ------------------------------------------------------------ Python finden ---

function Get-PythonCandidates {
    # Der Launcher "py -3" zuerst: er findet auch Installationen, die nicht
    # im PATH stehen.
    $candidates = @()
    if (Get-Command py -ErrorAction SilentlyContinue) {
        $candidates += , @("py", @("-3"))
    }
    foreach ($name in @("python", "python3")) {
        if (Get-Command $name -ErrorAction SilentlyContinue) {
            $candidates += , @($name, @())
        }
    }
    return $candidates
}

function Get-PythonVersion {
    param([string]$Exe, [string[]]$PreArgs)
    try {
        $args = @()
        if ($PreArgs) { $args += $PreArgs }
        $args += @("-c", "import sys;print('%d.%d.%d' % sys.version_info[:3])")
        $out = & $Exe @args 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $out) { return $null }
        return [version]($out | Select-Object -First 1).Trim()
    } catch {
        return $null
    }
}

function Find-Python {
    foreach ($cand in Get-PythonCandidates) {
        $exe = $cand[0]
        $pre = $cand[1]
        $version = Get-PythonVersion -Exe $exe -PreArgs $pre
        if ($null -ne $version -and $version -ge $MinPython) {
            return [pscustomobject]@{ Exe = $exe; PreArgs = $pre; Version = $version }
        }
    }
    return $null
}

function Invoke-Python {
    param([object]$Python, [string[]]$Arguments)
    $args = @()
    if ($Python.PreArgs) { $args += $Python.PreArgs }
    $args += $Arguments
    & $Python.Exe @args
}

Write-Step "Python >= $MinPython suchen"

$python = Find-Python
if ($null -eq $python) {
    Write-Warn "Kein Python >= $MinPython gefunden."
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        Stop-WithError "Kein winget vorhanden. Installiere Python >= $MinPython von python.org und starte das Script neu."
    }
    Write-Note "winget install --id $WingetPackage -e"
    if (-not (Confirm-Action "Python jetzt per winget installieren?")) {
        Stop-WithError "Abgebrochen -- ohne Python geht es nicht weiter."
    }
    winget install --id $WingetPackage -e --accept-source-agreements --accept-package-agreements
    Add-Record -Key "winget" -Value $WingetPackage
    Write-Host ""
    Write-Warn "winget aendert PATH nur fuer neue Shells. Schliesse dieses Fenster, oeffne es neu und starte install.ps1 erneut."
    exit 0
}

$shown = if ($python.PreArgs) { "$($python.Exe) $($python.PreArgs -join ' ')" } else { $python.Exe }
Write-Note "gefunden: $shown ($($python.Version))"

# ---------------------------------------------------------------- Tkinter ---

Write-Step "Tkinter pruefen (die GUI steht und faellt damit)"

Invoke-Python -Python $python -Arguments @("-c", "import tkinter") 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    Stop-WithError "tkinter fehlt. Python-Installer erneut ausfuehren und 'tcl/tk and IDLE' anwaehlen."
}
Write-Note "tkinter ist da"

# ------------------------------------------------------ Virtual Environment ---

Write-Step "Virtuelles Environment in $VenvDir"

$venvPy = Join-Path $VenvDir "Scripts\python.exe"

if (Test-Path $venvPy) {
    Write-Note "existiert schon, wird weiterverwendet"
} else {
    # Ein venv statt Installation ins System-Python: nichts Globales wird
    # angefasst, und das Projekt laesst sich spurlos wieder entfernen.
    Invoke-Python -Python $python -Arguments @("-m", "venv", $VenvDir)
    if ($LASTEXITCODE -ne 0) { Stop-WithError "venv liess sich nicht anlegen." }
    Add-Record -Key "venv" -Value $VenvDir
    Write-Note "angelegt"
}

Write-Step "Abhaengigkeiten installieren"

if (-not (Test-Path "requirements.txt")) {
    Stop-WithError "requirements.txt fehlt -- stehst du im Projektverzeichnis?"
}

& $venvPy -m pip install --upgrade pip --quiet --disable-pip-version-check
if ($LASTEXITCODE -ne 0) { Write-Warn "pip liess sich nicht aktualisieren -- weiter mit der vorhandenen Version." }

& $venvPy -m pip install -r requirements.txt --quiet --disable-pip-version-check
if ($LASTEXITCODE -ne 0) { Stop-WithError "Installation aus requirements.txt fehlgeschlagen." }
Write-Note "aus requirements.txt installiert"

# --------------------------------------------------------------- Zugriffe ---

Write-Step "Zugriffe pruefen, die das Programm braucht"

# Die Kommandozeile fremder Prozesse ist unter Windows oft nicht lesbar; dann
# zeigt eine Zeile im Fenster nur den exe-Pfad. Das ist kein Fehler, soll aber
# vorher gesagt sein.
$probe = @'
import psutil

total = readable = 0
for proc in psutil.process_iter(attrs=["pid", "cmdline"]):
    total += 1
    if proc.info.get("cmdline"):
        readable += 1

print(f"    Prozesse sichtbar: {total}, davon mit lesbarer Kommandozeile: {readable}")
if total and readable * 2 < total:
    print("    Hinweis: bei der Mehrheit ist die Kommandozeile nicht lesbar.")
    print("    Als Administrator gestartet sieht das Programm mehr.")
'@
$probe | & $venvPy -
if ($LASTEXITCODE -ne 0) { Write-Warn "Die Pruefung der Prozessliste ist fehlgeschlagen." }

Write-Note "journalctl gibt es hier nicht -- der Logs-Tab sagt das im Fenster."

# -------------------------------------------------------------- Abschluss ---

Write-Step "Gegenprobe: laesst sich alles importieren?"
& $venvPy -c "import tkinter, psutil; print('    tkinter', tkinter.TkVersion, '| psutil', psutil.__version__)"
if ($LASTEXITCODE -ne 0) { Stop-WithError "Import fehlgeschlagen -- das Setup ist nicht vollstaendig." }

# ------------------------------------------------------- Startbefehl g2t ---

Write-Step "Startbefehl 'g2t' einrichten"

$projectDir = (Get-Location).Path
$binDir = Join-Path $env:LOCALAPPDATA "Programs\g2t"
$launcher = Join-Path $binDir "g2t.cmd"
$venvPyFull = Join-Path $projectDir $venvPy

Write-Note $launcher
Write-Note "startet: $projectDir"

$launcherReady = $false
if (Confirm-Action "Startbefehl 'g2t' jetzt anlegen?") {
    if (-not (Test-Path -LiteralPath $binDir)) {
        New-Item -ItemType Directory -Force -Path $binDir | Out-Null
    }

    # Der Wrapper wechselt selbst ins Projektverzeichnis: ohne das findet
    # Python das Paket src nicht, egal von wo g2t aufgerufen wird.
    $cmd = @"
@echo off
rem Von install.ps1 angelegt. Wieder entfernen: .\uninstall.ps1
setlocal
cd /d "$projectDir"
if errorlevel 1 (
    echo Projektverzeichnis nicht gefunden: $projectDir
    exit /b 1
)
"$venvPyFull" -m src.main %*
"@
    Set-Content -LiteralPath $launcher -Value $cmd -Encoding ascii
    Add-Record -Key "launcher" -Value $launcher
    Write-Note "angelegt"
    $launcherReady = $true

    # PATH der *Benutzer*-Umgebung, nicht der Maschine: keine Adminrechte und
    # kein Eingriff in andere Konten.
    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    $entries = @()
    if ($userPath) { $entries = $userPath -split ';' | Where-Object { $_ } }

    if ($entries -contains $binDir) {
        Write-Note "$binDir liegt schon im PATH"
    } elseif (Confirm-Action "$binDir dauerhaft in deinen PATH aufnehmen?") {
        $newPath = (@($entries) + $binDir) -join ';'
        [Environment]::SetEnvironmentVariable("Path", $newPath, "User")
        Add-Record -Key "path_entry" -Value $binDir
        Write-Note "eingetragen"
        Write-Warn "PATH gilt erst in neu geoeffneten Fenstern."
    } else {
        Write-Note "PATH nicht geaendert -- 'g2t' nur mit vollem Pfad aufrufbar"
    }
} else {
    Write-Note "uebersprungen"
}

# -------------------------------------------------------------- Abschluss ---

Write-Step "Fertig. Starten mit:"
Write-Host ""
if ($launcherReady) {
    Write-Host "    g2t                     (in einem neuen Fenster, von ueberall)"
} else {
    Write-Host "    $venvPy -m src.main"
    Write-Host "    (aus dem Projektverzeichnis, sonst findet Python das Paket src nicht)"
}
Write-Host ""
Write-Host "  Wieder entfernen:  powershell -ExecutionPolicy Bypass -File .\uninstall.ps1"
Write-Host ""
