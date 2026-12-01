import tkinter as tk
import traceback

from src.core.bin_scanner import scan_path_binaries
from src.core.process_watcher import ProcessWatcher
from src.ui.window import MonitorWindow

POLL_INTERVAL_MS = 500


def main() -> None:
    watcher = ProcessWatcher(known_binaries=scan_path_binaries())
    app = MonitorWindow()

    def poll_loop() -> None:
        try:
            for detected in watcher.poll_new_processes():
                app.add_row(detected)
                app.add_process_log_node(
                    pid=detected.pid,
                    name=detected.base_cmd,
                    cmdline=detected.cmdline,
                    create_time=detected.create_time,
                )
        except tk.TclError:
            # Fenster ist zu, waehrend dieser Durchlauf noch lief.
            return
        except Exception:
            # Ein einzelner Fehlschlag darf den Monitor nicht stillschweigend
            # beenden -- melden und beim naechsten Takt weitermachen.
            traceback.print_exc()

        app.root.after(POLL_INTERVAL_MS, poll_loop)

    # Der erste Durchlauf merkt sich nur die laufenden Prozesse als Basislinie.
    app.root.after(0, poll_loop)
    app.run()


if __name__ == "__main__":
    main()
