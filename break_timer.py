#!/usr/bin/env python3
import subprocess
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk

from session_history import SessionHistory
from timer_core import Timer


APP_ID = "io.github.satishryali.XfceBreakTimer"
SOUND_DIR = Path("/usr/share/sounds/freedesktop/stereo")


def play_sound(filename):
    path = SOUND_DIR / filename
    if path.is_file():
        try:
            subprocess.Popen(
                ["paplay", str(path)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError:
            pass


class BreakApp(Gtk.Application):
    def __init__(self, test_mode=False):
        app_id = f"{APP_ID}.Test" if test_mode else APP_ID
        super().__init__(application_id=app_id, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.add_main_option(
            "test", 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
            "Use a 10-second work timer and a 5-second break without saving sessions", None,
        )
        self.add_main_option(
            "background", 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
            "Start the timer without showing the dashboard", None,
        )
        self.add_main_option(
            "quit", 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
            "Stop the running timer (add --test to stop the test instance)", None,
        )
        self.test_mode = test_mode
        self.dash = None
        self.overlay_windows = []
        self.grabbed_seat = None
        self.panel_status = None

    def do_command_line(self, command_line):
        options = command_line.get_options_dict()
        if options.contains("quit"):
            self.quit()
        elif options.contains("background"):
            if self.dash is None:
                self.start_timer()
        else:
            self.activate()
        return 0

    def start_timer(self):
        self.timer = Timer(10, 5) if self.test_mode else Timer()
        self.history = SessionHistory(test_mode=self.test_mode)
        if not self.test_mode:
            self.panel_status = Path(GLib.get_user_runtime_dir()) / "xfce-break-timer.status"
        self.apply_css()
        self.build_dashboard()
        self.refresh_history_table()
        self.update_ui()
        GLib.timeout_add(250, self.tick)

    def do_activate(self):
        if self.dash is None:
            self.start_timer()

        if self.overlay_windows:
            main_overlay = self.overlay_windows[0]
            if main_overlay.get_window_type() == Gtk.WindowType.POPUP:
                for window in self.overlay_windows:
                    window.get_window().raise_()
            else:
                main_overlay.present()
        else:
            self.dash.show_all()
            self.dash.present()

    def do_shutdown(self):
        self.hide_overlay()
        if self.panel_status is not None:
            try:
                self.panel_status.unlink(missing_ok=True)
            except OSError:
                pass
        Gtk.Application.do_shutdown(self)

    def apply_css(self):
        css = b"""
        .break-overlay { background-color: #3a3f42; background-image: none; }
        .overlay-title { color: #f2f2f2; font-size: 36px; font-weight: bold; }
        .overlay-sub { color: #cccccc; font-size: 20px; }
        button.resume-btn {
            background-image: none;
            background-color: #4caf50;
            color: #ffffff;
            font-size: 20px;
            font-weight: bold;
            padding: 14px 36px;
            border-radius: 8px;
            border: none;
        }
        button.resume-btn:hover { background-color: #45a049; }
        .dash-timer { font-size: 38px; font-weight: bold; }
        .dash-state { font-size: 15px; font-weight: bold; color: #4caf50; }
        .dash-stat { font-size: 16px; }
        """
        provider = Gtk.CssProvider()
        provider.load_from_data(css)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

    def build_dashboard(self):
        title = "Break Timer & Session Tracker"
        if self.test_mode:
            title += " (Test Mode)"
        self.dash = Gtk.ApplicationWindow(application=self, title=title)
        self.dash.set_default_size(380, 440)
        self.dash.set_position(Gtk.WindowPosition.CENTER)
        self.dash.set_border_width(16)
        self.dash.connect("delete-event", self.on_dash_close)

        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.dash.add(main_box)

        self.dash_state = Gtk.Label()
        self.dash_state.get_style_context().add_class("dash-state")
        main_box.pack_start(self.dash_state, False, False, 0)

        self.dash_timer = Gtk.Label()
        self.dash_timer.get_style_context().add_class("dash-timer")
        main_box.pack_start(self.dash_timer, False, False, 0)

        self.dash_today = Gtk.Label()
        self.dash_today.get_style_context().add_class("dash-stat")
        main_box.pack_start(self.dash_today, False, False, 4)

        self.pause_btn = Gtk.Button(label="Pause")
        self.pause_btn.connect("clicked", lambda _: self.change_timer(self.timer.toggle_pause))
        self.reset_btn = Gtk.Button(label="Reset Timer")
        self.reset_btn.connect("clicked", lambda _: self.change_timer(self.timer.reset))
        self.break_btn = Gtk.Button(label="Take Break Now")
        self.break_btn.connect("clicked", lambda _: self.change_timer(self.timer.start_break))
        hide_btn = Gtk.Button(label="Hide to Background")
        hide_btn.connect("clicked", lambda _: self.dash.hide())

        for buttons in ((self.pause_btn, self.reset_btn), (self.break_btn, hide_btn)):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            row.set_homogeneous(True)
            for button in buttons:
                row.pack_start(button, True, True, 0)
            main_box.pack_start(row, False, False, 0)

        main_box.pack_start(Gtk.Separator(), False, False, 4)
        history_title = Gtk.Label(label="Daily Completed Sessions")
        history_title.set_halign(Gtk.Align.START)
        main_box.pack_start(history_title, False, False, 0)

        self.store = Gtk.ListStore(str, str, str)
        tree = Gtk.TreeView(model=self.store)
        for index, title in enumerate(("Date", "Sessions", "Focus Time")):
            column = Gtk.TreeViewColumn(title, Gtk.CellRendererText(), text=index)
            column.set_expand(True)
            tree.append_column(column)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.add(tree)
        main_box.pack_start(scroll, True, True, 0)

    def on_dash_close(self, window, _event):
        window.hide()
        return True

    def refresh_history_table(self):
        self.store.clear()
        for day, count in sorted(self.history.days.items(), reverse=True):
            focus_seconds = count * self.timer.work_seconds
            if self.test_mode:
                focus_time = f"{focus_seconds}s"
            else:
                hours, minutes = divmod(focus_seconds // 60, 60)
                focus_time = f"{hours}h {minutes}m" if hours else f"{minutes}m"
            label = f"{day} (Today)" if day == self.history.today else day
            self.store.append([label, str(count), focus_time])

    def update_ui(self):
        state = self.timer.state
        time_text = self.timer.time_text
        state_text = {
            "WORK": "WORKING",
            "PAUSED": "PAUSED",
            "BREAK": "ON BREAK",
            "WAITING": "BREAK FINISHED",
        }[state]
        self.dash_state.set_text(state_text)
        self.dash_timer.set_text(time_text)
        sessions = self.history.today_count
        focus_seconds = sessions * self.timer.work_seconds
        focus_time = f"{focus_seconds} sec" if self.test_mode else f"{focus_seconds // 60} min"
        self.dash_today.set_text(f"Today: {sessions} session(s) ({focus_time})")
        self.pause_btn.set_label("Resume" if state == "PAUSED" else "Pause")
        self.pause_btn.set_sensitive(self.timer.can_control_work)
        self.reset_btn.set_sensitive(self.timer.can_control_work)
        self.break_btn.set_sensitive(self.timer.can_control_work)
        self.publish_panel_status(state, time_text)

        if self.overlay_windows:
            title = "Break Complete!" if state == "WAITING" else f"Break Time — {time_text}"
            self.overlay_status.set_text(title)
            self.overlay_sub.set_text(f"Completed Sessions Today: {sessions}")

    def publish_panel_status(self, state, time_text):
        if self.panel_status is None:
            return
        text = {
            "WORK": f"Work: {time_text}",
            "PAUSED": f"Paused: {time_text}",
            "BREAK": f"Break: {time_text}",
            "WAITING": "Ready to Resume",
        }[state]
        temp_path = self.panel_status.with_suffix(".tmp")
        try:
            temp_path.write_text(text + "\n", encoding="utf-8")
            temp_path.replace(self.panel_status)
        except OSError:
            pass

    def show_overlay(self):
        display = Gdk.Display.get_default()
        screen = display.get_default_screen()
        monitor_count = display.get_n_monitors()
        on_x11 = display.__gtype__.name == "GdkX11Display"
        position_overlays = on_x11 and monitor_count > 0
        primary = next(
            (index for index in range(monitor_count) if display.get_monitor(index).is_primary()),
            0,
        )
        monitor_indices = list(range(max(1, monitor_count)))
        monitor_indices.insert(0, monitor_indices.pop(primary))
        window_type = Gtk.WindowType.POPUP if position_overlays else Gtk.WindowType.TOPLEVEL

        for index in monitor_indices:
            window = Gtk.Window(type=window_type)
            window.get_style_context().add_class("break-overlay")
            window.set_decorated(False)
            window.set_keep_above(True)
            window.set_skip_taskbar_hint(True)
            window.set_accept_focus(index == primary)
            window.connect("delete-event", lambda _window, _event: True)
            window.connect("key-press-event", self.on_overlay_key)

            if index == primary:
                window.connect("map-event", self.on_overlay_map)
                box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
                box.set_valign(Gtk.Align.CENTER)
                box.set_halign(Gtk.Align.CENTER)
                self.overlay_status = Gtk.Label()
                self.overlay_status.get_style_context().add_class("overlay-title")
                self.overlay_sub = Gtk.Label()
                self.overlay_sub.get_style_context().add_class("overlay-sub")
                self.overlay_btn = Gtk.Button(label="Resume Work")
                self.overlay_btn.get_style_context().add_class("resume-btn")
                self.overlay_btn.set_no_show_all(True)
                self.overlay_btn.connect("clicked", lambda _: self.change_timer(self.timer.resume_work))
                box.pack_start(self.overlay_status, False, False, 0)
                box.pack_start(self.overlay_sub, False, False, 0)
                box.pack_start(self.overlay_btn, False, False, 10)
                window.add(box)

            if position_overlays:
                # XFCE's window manager can put several fullscreen windows on
                # one screen. Place opaque X11 windows at each exact geometry.
                geometry = display.get_monitor(index).get_geometry()
                window.set_visual(screen.get_system_visual())
                window.move(geometry.x, geometry.y)
                window.set_default_size(geometry.width, geometry.height)
            elif monitor_count:
                window.fullscreen_on_monitor(screen, index)
            else:
                window.fullscreen()
            window.show_all()
            self.overlay_windows.append(window)

        if not position_overlays:
            self.overlay_windows[0].present()

    def on_overlay_map(self, window, _event):
        if self.timer.state == "BREAK":
            self.grab_input(window, Gdk.SeatCapabilities.ALL)
        return False

    def grab_input(self, window, capabilities):
        seat = window.get_display().get_default_seat()
        if seat is not None and self.grabbed_seat is None:
            result = seat.grab(
                window.get_window(), capabilities, False, None, None, None,
            )
            if result == Gdk.GrabStatus.SUCCESS:
                self.grabbed_seat = seat

    def release_input(self):
        if self.grabbed_seat is not None:
            self.grabbed_seat.ungrab()
            self.grabbed_seat = None

    def on_overlay_key(self, _window, event):
        if self.timer.state == "BREAK":
            return True
        if event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space):
            self.change_timer(self.timer.resume_work)
            return True
        return False

    def start_break(self):
        self.dash.hide()
        play_sound("suspend-error.oga")
        self.show_overlay()

    def finish_break(self):
        self.release_input()
        if self.timer.completed_work:
            self.history.record_completed_session()
            self.refresh_history_table()
        self.overlay_btn.show()
        self.overlay_btn.grab_focus()
        main_overlay = self.overlay_windows[0]
        if main_overlay.get_window_type() == Gtk.WindowType.POPUP:
            # The window manager does not focus unmanaged X11 windows.
            self.grab_input(main_overlay, Gdk.SeatCapabilities.KEYBOARD)
        else:
            main_overlay.present()
        play_sound("complete.oga")

    def hide_overlay(self):
        self.release_input()
        for window in self.overlay_windows:
            window.destroy()
        self.overlay_windows.clear()

    def change_timer(self, action):
        previous_state = self.timer.state
        previous_time = self.timer.time_text
        action()
        state = self.timer.state
        if previous_state != state:
            if state == "BREAK":
                self.start_break()
            elif state == "WAITING":
                self.finish_break()
            elif previous_state == "WAITING":
                self.hide_overlay()
        if previous_state != state or previous_time != self.timer.time_text:
            self.update_ui()

    def tick(self):
        if self.history.roll_over_day():
            self.refresh_history_table()
            self.update_ui()
        self.change_timer(self.timer.tick)
        return GLib.SOURCE_CONTINUE


if __name__ == "__main__":
    # Select a separate D-Bus instance for test mode before registration.
    app = BreakApp(test_mode="--test" in sys.argv[1:])
    sys.exit(app.run(sys.argv))
