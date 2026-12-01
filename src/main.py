from src.core.bin_scanner import scan_path_binaries
from src.core.process_watcher import ProcessWatcher
from src.ui.window import MonitorWindow

POLL_INTERVAL_MS = 500


def main() -> None:
    binaries = scan_path_binaries()
    watcher = ProcessWatcher(known_binaries=set(binaries.keys()))
    watcher.poll_new_processes()  # Vorhandene Prozesse beim Start als Basis merken

    app = MonitorWindow()

    def poll_loop() -> None:
        for detected in watcher.poll_new_processes():
            app.add_row(
                tag=detected.tag,
                command=detected.display_cmd,
                pid=detected.pid,
                parent=detected.parent_name,
                started=detected.started_at,
                in_path=detected.in_path,
                info=detected.info_text,
                wiki_url=detected.wiki_url,
            )
            app.add_process_log_node(
                pid=detected.pid,
                name=detected.base_cmd,
                cmdline=detected.cmdline_text,
                create_time=detected.create_time,
            )

        app.root.after(POLL_INTERVAL_MS, poll_loop)

    app.root.after(POLL_INTERVAL_MS, poll_loop)
    app.run()


if __name__ == "__main__":
    main()
