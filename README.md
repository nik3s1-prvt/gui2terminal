<div align="center">

# 🖥️ g2t &nbsp;·&nbsp; `gui2terminal`

**See what your machine actually starts — and where it came from.**

A small, read-only monitor that notices every newly started process, says which
program launched it, and shows the command line behind it.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Linux](https://img.shields.io/badge/Linux-supported-FCC624?style=for-the-badge&logo=linux&logoColor=black)
![Windows](https://img.shields.io/badge/Windows-supported-0078D6?style=for-the-badge&logo=windows&logoColor=white)
![License](https://img.shields.io/badge/License-GPL--3.0-A42E2B?style=for-the-badge&logo=gnu&logoColor=white)

![Read only](https://img.shields.io/badge/read--only-never_executes_anything-2EA043?style=flat-square)
![Offline](https://img.shields.io/badge/100%25_local-zero_telemetry-2EA043?style=flat-square)
![GUI](https://img.shields.io/badge/GUI-tkinter-4B8BBE?style=flat-square)
![Deps](https://img.shields.io/badge/dependencies-psutil-4B8BBE?style=flat-square)
![Status](https://img.shields.io/badge/status-fun_project-8957E5?style=flat-square)

</div>

---

> [!NOTE]
> **Keep expectations low — this is a fun project, not a product.** It only
> *reads* system information and never runs a single command on your behalf.
> Nothing leaves your machine.

> [!WARNING]
> **This is not a GUI-to-CLI recorder.** A click inside an application does not
> produce a command, so there is nothing to capture. See
> [What it deliberately does not do](#limits).

---

## ✨ What you get

| | Feature | Detail |
| :-- | :-- | :-- |
| 🔎 | **Process detection** | Every newly started process, checked every 500 ms |
| 🧬 | **Origin** | A `Started by` column naming the parent process |
| 🏷️ | **Classification** | `CMD` for real `PATH` commands, `APP` for everything else |
| 🧰 | **Filtering** | Free text with AND terms, per-column search, exclude field, type and parent dropdowns, hit counter |
| 📋 | **Copy** | `Ctrl+C` or right-click copies the full command line |
| 📜 | **Logs tab** | `journalctl` output per PID — Linux only |
| 🌙 | **Dark UI** | Hand-styled `ttk` theme, no extra dependencies |

### How a few rows look

```text
Time      Type   PID     Started by      Command
10:24:33  CMD    23168   explorer.exe    C:\Python315\python.exe -m http.server
10:25:01  APP     7444   explorer.exe    ...\Programs\Obsidian\Obsidian.exe
10:25:01  APP    18688   Obsidian.exe    ...\Obsidian.exe --type=renderer
10:25:02  APP    20632   Obsidian.exe    ...\crashpad_handler.exe
```

Three of those four lines are one single click on an icon. The `Started by`
column is what makes that visible.

---

## ⚙️ How it works

```mermaid
flowchart LR
    A["🗂️ PATH scan<br/><i>once at startup</i>"] --> B["📇 known commands<br/><i>in memory, no database</i>"]
    C["🔁 psutil poll<br/><i>every 500 ms</i>"] --> D{"new<br/>(pid, create_time)?"}
    D -- no --> C
    D -- yes --> E{"name in PATH?"}
    B --> E
    E -- yes --> F["🏷️ CMD<br/><i>a real PATH command</i>"]
    E -- no --> G["🏷️ APP<br/><i>a program outside PATH</i>"]
    F --> H["📊 Commands tab"]
    G --> H
    D -- yes --> I["📜 Logs tab<br/><i>journalctl per PID</i>"]

    classDef scan fill:#1f6feb,stroke:#58a6ff,color:#ffffff
    classDef poll fill:#8957e5,stroke:#bc8cff,color:#ffffff
    classDef out  fill:#238636,stroke:#3fb950,color:#ffffff
    classDef tag  fill:#9e6a03,stroke:#d29922,color:#ffffff
    class A,B scan
    class C,D,E poll
    class F,G tag
    class H,I out
```

A process is identified by `(pid, create_time)`, not by its PID alone — Linux
reuses PIDs, and a recycled one would otherwise never be reported.

---

## 🚀 Quick start

### 🐧 Linux

```bash
./install.sh
g2t
```

### 🪟 Windows

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
g2t
```

> [!TIP]
> Git Bash or WSL? `./install.sh` works there too — it detects Windows and
> installs through `winget`. Plain PowerShell has no `sh`, which is the only
> reason `install.ps1` exists.

Both installers do the same thing:

- find a **Python ≥ 3.10** (on Windows the `py -3` launcher first, so
  installations outside `PATH` are found too)
- install what is missing — Linux via `apt-get` / `dnf` / `pacman` / `zypper` /
  `apk`, **including the separate `tkinter` and `venv` packages** that a plain
  `python3` install does not bring
- create a **`.venv`** and install `requirements.txt` into it, so the system
  Python stays untouched
- **check the access the program needs** and say what is missing
- offer the **`g2t` command**, so the program starts from any directory
- write every system change into **`.g2t-install`**, which is what makes a
  precise uninstall possible later

Every change to the system is named and confirmed first. Pass `--yes` (`-Yes`
in PowerShell) to skip the questions. Re-running is safe: an existing `.venv`
is reused.

### The `g2t` command

The installer offers to drop a small wrapper that `cd`s into the repository and
runs the program, so the import of `src` works from anywhere:

| | Where it lands | Made available via |
| :-- | :-- | :-- |
| 🐧 Linux | `~/.local/bin/g2t` (or `$XDG_BIN_HOME`) | that directory is usually already in `PATH`; the installer says so if it is not |
| 🪟 Windows | `%LOCALAPPDATA%\Programs\g2t\g2t.cmd` | its directory is added to **your** user `PATH` — separately confirmed, no admin rights, other accounts untouched |

The terminal stays attached while the window is open, so tracebacks are
visible. On Linux `g2t &` hands the prompt straight back.

> [!IMPORTANT]
> Without the wrapper, run the program from the repository root — otherwise
> Python cannot import the `src` package:
> `.venv/bin/python -m src.main` (`.venv\Scripts\python.exe -m src.main`).

---

## 🧹 Uninstall

```bash
./uninstall.sh                                            # Linux
powershell -ExecutionPolicy Bypass -File .\uninstall.ps1  # Windows
```

It reverses what the installer did, step by step, each one asked separately:
the `g2t` wrapper (and on Windows the `PATH` entry it added), `.venv`,
`__pycache__`, the `systemd-journal` group membership — and, if you want it,
**Python and the system packages themselves**.

That last part is why the installer keeps `.g2t-install`: only packages
recorded there are offered for removal. A Python that was already on the
machine before the setup never appears in that file and is never touched.

| Call | Python and system packages |
| :-- | :-- |
| `./uninstall.sh` | **asks** whether they should go too |
| `./uninstall.sh --yes` | **kept** — a script should not silently take your Python with it |
| `./uninstall.sh --purge` | removed, after one more confirmation |
| `./uninstall.sh --purge --yes` | removed without asking |

The PowerShell version takes the same decisions as `-Yes` and `-Purge`.

> [!WARNING]
> On Linux, system tools depend on `python3`. Before removing it, the script
> asks `apt` how many packages would go with it and shows that number — it is
> usually the most convincing argument against doing it. Only go ahead if you
> know you do not need Python.

The repository folder itself is never deleted; the script prints the command
for that and leaves it to you.

> [!NOTE]
> No `.g2t-install` present — installed with an older version of the setup, or
> never installed at all? Then `.venv` and a wrapper in the default location are
> still offered, but nothing system-wide is touched: it is not known whether it
> came from here.

---

## 🧭 The interface

### Commands tab

| Column | Meaning |
| :-- | :-- |
| `Time` | When the process started |
| `Type` | `CMD` for `PATH` commands, `APP` for everything else |
| `PID` | Process ID |
| `Started by` | The parent process — *this* is the "where did that come from" |
| `Command` | Full command line, or the executable path when the command line is not readable |

### Filter bar

| Control | What it does |
| :-- | :-- |
| **Filter** | Free text. Several terms are combined with **AND**: `obsidian renderer` matches only the renderer |
| **in** | Restricts the search to one column (`Command`, `Started by`, `Typ`, `PID`, `Time`) |
| **ohne** | Exclude field — searches the whole row regardless of **in**, one match hides it. Handy for `crashpad_handler` |
| **Typ** | All / only `PATH` commands / only programs |
| **Started by** | Fills itself with every parent seen so far |
| **Reset** | Clears *all* filters, not just the text field |

### Logs tab

Expands a process and shows its `journalctl` lines.

> [!NOTE]
> On Windows and macOS there is no `journalctl`, and the tab says so instead of
> staying mysteriously empty. On Linux you need to be in the `systemd-journal`
> (or `adm`) group to see anything but your own logs — the installer checks
> this and offers to add you.

---

<a id="limits"></a>

## 🚫 What it deliberately does not do

| | |
| :-- | :-- |
| **Record clicks** | A click inside an app calls a function in that app. No process, no command line, nothing to read. Mapping clicks to commands would mean making them up. |
| **Catch short-lived commands** | Polling compares snapshots every 500 ms. Anything that starts *and* finishes in between is invisible — which is most of `ls` or `git status`. Catching those needs kernel events (`auditd`/eBPF on Linux, ETW on Windows). |
| **Explain commands** | There is no man-page or wiki lookup. A hardcoded table for five commands was the only thing that ever existed, it was never shown in the UI, and it is gone. |
| **Run anything** | Detected commands are displayed, never executed. |
| **Keep everything** | The table holds the last 5000 rows, the Logs tab the last 500 processes. Older entries are dropped instead of growing the window forever. |

---

## 🔐 What it accesses, and why

| Component | Purpose | Why it is needed |
| :-- | :-- | :-- |
| **`PATH` directories** | Lists installed executable names | To know which CLI commands exist, without shipping a database. On Windows `PATHEXT` decides what counts as executable |
| **`psutil`** (`/proc` on Linux) | New processes, their `cmdline`, `exe`, `ppid` and start time | The actual detection, including the parent for the origin column |
| **`journalctl`** | Log lines for one PID | The Logs tab. Linux with systemd only |
| **`DISPLAY` / `WAYLAND_DISPLAY`** | Checked by the installer | A GUI cannot start without one, e.g. over SSH |
| **Your user `PATH`** | One entry on Windows, so `g2t` is found | Only with separate confirmation, only the user variable, and `uninstall.ps1` removes exactly that entry again |

No service is installed. Outside the project folder the only things ever
written are the `g2t` wrapper and the `PATH` entry above — both confirmed
separately, both removed again by the uninstaller.

<details>
<summary><b>🗺️ Ideas for later</b></summary>

- **Kernel-level process events** instead of polling, so short-lived commands
  stop slipping through — `auditd` or eBPF on Linux, ETW on Windows.
- **D-Bus monitoring** on Linux. Clicking "connect to WLAN" or "start service"
  travels over D-Bus to NetworkManager or systemd, and *those* have exact CLI
  equivalents (`nmcli …`, `systemctl …`). That is where a real GUI-to-CLI
  mapping is actually possible.
- **File activity** via `fanotify` / `inotify`, as an approximation of
  `cp` / `mv`.
- **`whatis` and `/etc/os-release`** for real local descriptions and a wiki
  target matching the distribution — *not implemented yet*, despite what
  earlier versions of this README claimed.

</details>

---

## 📄 License & credits

Licensed under the **GNU GPL v3.0** — see [LICENSE](LICENSE).

> [!NOTE]
> **Contains AI content.** Parts of the code, structure and documentation were
> written with AI assistance.

<div align="center">
<sub>Made with &lt;3 in Germany</sub>
</div>
