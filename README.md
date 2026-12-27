# XFCE Break Timer

A GTK desktop break timer with a clickable XFCE panel countdown. It runs a
30-minute work timer, covers all connected monitors with grey overlays for a
5-minute break, and waits for you to resume. The dashboard shows daily
completed sessions and focus time.

## Supported desktops

- **Tested:** Linux Mint 22.3 with XFCE on X11, including a dual-monitor setup.
- **Dependencies are available on:** other XFCE/X11 Linux distributions with
  Python 3.9 or newer, PyGObject built for the system Python, and GTK 3. The
  dependency command below is for Debian, Ubuntu/Xubuntu, and Linux Mint.
- The panel countdown requires XFCE's **Generic Monitor** plugin. The dashboard
  can run without it. Wayland, Windows, and macOS are not supported.

## Install

On Debian, Ubuntu/Xubuntu, or Linux Mint:

```sh
sudo apt update
sudo apt install git python3-gi gir1.2-gtk-3.0 xfce4-genmon-plugin \
    pulseaudio-utils sound-theme-freedesktop
```

`pulseaudio-utils` and `sound-theme-freedesktop` provide optional start and
end alerts; the timer also works without sound.

```sh
git clone https://github.com/satishryali/xfce-break-timer.git
cd xfce-break-timer
/usr/bin/python3 install.py
"$HOME/.local/bin/xfce-break-timer"
```

Run the installer as your normal user. It copies the app into your user data
directory, installs the launcher and panel command in `~/.local/bin`, adds
**XFCE Break Timer** to the application menu, and enables background startup
at the next XFCE login. Run the installer again from a newer checkout to
update; quit and reopen the running app to load the new version.

## Set up the clickable panel countdown

1. Right-click the XFCE panel and select **Panel → Add New Items…**.
2. Add **Generic Monitor**, then open its **Properties**.
3. Run the command below and paste its output into the **Command** field:

   ```sh
   printf '%s\n' "$HOME/.local/bin/xfce-break-timer-panel"
   ```

4. Uncheck **Label**, set the update period to **1 second**, and close the
   properties window.
5. Click the timer text, for example `Work: 29:59`, to open the dashboard.
   When the timer is stopped, the panel shows `Break Timer`; clicking it
   starts the app.

## Use the timer

- **Pause** freezes the work countdown; **Resume** continues it. **Reset Timer**
  starts a fresh work interval.
- **Take Break Now** starts a break without recording an unfinished work
  session. When a full work interval and its break finish, the app records
  one completed session for that day.
- At the end of a break, click **Resume Work** on the primary monitor or press
  **Enter**. The overlays then close and a new work interval begins.
- Closing the dashboard or choosing **Hide to Background** keeps the
  countdown running. Click the panel timer or launch the app again to reopen
  the same dashboard.
- To stop the app entirely, run `"$HOME/.local/bin/xfce-break-timer" --quit`.
  To disable startup at login, uncheck **XFCE Break Timer** in XFCE's
  **Session and Startup → Application Autostart**.

### Try a 15-second cycle

Stop your normal timer first to avoid overlapping breaks, then run:

```sh
"$HOME/.local/bin/xfce-break-timer" --test
```

Or try it straight from the clone after installing the dependencies:

```sh
/usr/bin/python3 break_timer.py --test
```

Test mode uses **10 seconds of work** and **5 seconds of break**. It does not
write to the panel or your saved history. To stop it from a second terminal,
run `"$HOME/.local/bin/xfce-break-timer" --test --quit`, or add
`--test --quit` to the command you used from the clone.

## Session history and local files

The dashboard shows daily totals and an estimate of focus time based on
completed work intervals. History is saved by date in
`${XDG_STATE_HOME:-$HOME/.local/state}/xfce-break-timer/history.json`.
The countdown itself starts fresh if the process is stopped.

If you used an earlier standalone `~/break_timer.py`, stop it and disable its
old autostart entry before using this version. Point any existing Generic
Monitor item to the new panel command rather than adding a second item.
On first run, existing `~/.break_history.json` and `~/.break_sessions.txt`
entries are imported without duplicating dates. The old files are left in place.

To clear all saved sessions, quit the app and replace `history.json` with an
empty JSON object (`{}`). Then launch the timer again. Keeping the empty file
prevents older standalone history files from being imported again.

### Troubleshooting

- **`No module named gi`:** install `python3-gi` and use `/usr/bin/python3`
  rather than a virtual environment.
- **No Generic Monitor option:** install `xfce4-genmon-plugin`, then reopen
  the panel's Add New Items dialog.
- **Overlays don't cover the screens:** verify that `echo "$XDG_SESSION_TYPE"`
  prints `x11`, confirm your displays are active in XFCE's display settings,
  then try the 15-second test.

### Uninstall

Quit the app and remove its Generic Monitor item from the panel. Then remove
the installed launchers, desktop entries, and app files:

```sh
data_home=${XDG_DATA_HOME:-"$HOME/.local/share"}
config_home=${XDG_CONFIG_HOME:-"$HOME/.config"}
rm -f "$HOME/.local/bin/xfce-break-timer" \
    "$HOME/.local/bin/xfce-break-timer-panel" \
    "$data_home/applications/io.github.satishryali.XfceBreakTimer.desktop" \
    "$config_home/autostart/io.github.satishryali.XfceBreakTimer.desktop" \
    "$data_home/xfce-break-timer/break_timer.py" \
    "$data_home/xfce-break-timer/timer_core.py" \
    "$data_home/xfce-break-timer/session_history.py"
```

Saved session history remains in the state directory if you reinstall later.
