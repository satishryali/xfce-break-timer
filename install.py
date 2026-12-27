#!/usr/bin/env python3
"""Install the timer, panel command, and XFCE launchers for the current user."""

import os
import shutil
from pathlib import Path


DESKTOP_FILE = "io.github.satishryali.XfceBreakTimer.desktop"


def quote_exec_path(path):
    # Desktop Entry Exec fields apply field codes, quoting, then string escapes.
    value = str(path).replace("%", "%%")
    value = "".join("\\" + char if char in '"`$\\' else char for char in value)
    return '"' + value.replace("\\", "\\\\") + '"'


def main():
    if os.geteuid() == 0:
        raise SystemExit("Run the installer as your regular desktop user, without sudo.")
    try:
        import gi

        gi.require_version("Gtk", "3.0")
    except (ImportError, ValueError) as error:
        raise SystemExit(f"Install python3-gi and GTK 3 first: {error}")

    source = Path(__file__).resolve().parent
    home = Path.home()
    data_home = Path(os.environ.get("XDG_DATA_HOME") or home / ".local/share")
    config_home = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    bin_dir = home / ".local/bin"
    app_dir = data_home / "xfce-break-timer"
    menu_dir = data_home / "applications"
    autostart_dir = config_home / "autostart"
    for folder in (app_dir, bin_dir, menu_dir, autostart_dir):
        folder.mkdir(parents=True, exist_ok=True)

    for filename in ("break_timer.py", "timer_core.py", "session_history.py"):
        shutil.copyfile(source / filename, app_dir / filename)
    for filename in ("scripts/xfce-break-timer", "panel/xfce-break-timer-panel"):
        script = source / filename
        destination = bin_dir / script.name
        shutil.copyfile(script, destination)
        destination.chmod(0o755)

    command = quote_exec_path(bin_dir / "xfce-break-timer")
    desktop_entry = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=XFCE Break Timer\n"
        "Comment=Work and break timer with daily session tracking\n"
        "Icon=appointment-soon\n"
        "Terminal=false\n"
        "Categories=Utility;\n"
    )
    (menu_dir / DESKTOP_FILE).write_text(desktop_entry + f"Exec={command}\n", encoding="utf-8")
    autostart = autostart_dir / DESKTOP_FILE
    if not autostart.exists():
        autostart.write_text(
            desktop_entry + f"Exec={command} --background\nOnlyShowIn=XFCE;\n",
            encoding="utf-8",
        )

    print(f"Installed launcher: {bin_dir / 'xfce-break-timer'}")
    print(f"Generic Monitor command: {bin_dir / 'xfce-break-timer-panel'}")


if __name__ == "__main__":
    main()
