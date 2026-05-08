import json
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk

import keyboard
import pyautogui


DEFAULT_INTERVAL = 0.1
DEFAULT_BUTTON = "left"


def get_app_directory() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


SETTINGS_FILE = get_app_directory() / "autoclicker_settings.json"


class AutoClicker:
    def __init__(self, interval: float, button: str, positions: list[tuple[int, int]] | None = None) -> None:
        self.interval = max(0.01, interval)
        self.button = button if button in {"left", "right"} else DEFAULT_BUTTON
        self.positions: list[tuple[int, int]] = list(positions or [])
        self._running = False
        self._lock = threading.Lock()
        self._worker = threading.Thread(target=self._click_loop, daemon=True)
        self._worker.start()

    def set_interval(self, interval: float) -> None:
        with self._lock:
            self.interval = max(0.01, interval)

    def set_button(self, button: str) -> None:
        with self._lock:
            self.button = button if button in {"left", "right"} else DEFAULT_BUTTON

    def toggle(self) -> bool:
        with self._lock:
            if not self._running and not self.positions:
                return False
            self._running = not self._running
            return self._running

    def stop(self) -> None:
        with self._lock:
            self._running = False

    def is_running(self) -> bool:
        with self._lock:
            return self._running

    def add_position(self, x: int, y: int) -> int:
        with self._lock:
            self.positions.append((x, y))
            return len(self.positions)

    def remove_position(self, index: int) -> None:
        with self._lock:
            if 0 <= index < len(self.positions):
                del self.positions[index]
                if not self.positions:
                    self._running = False

    def clear_positions(self) -> None:
        with self._lock:
            self.positions.clear()
            self._running = False

    def get_positions(self) -> list[tuple[int, int]]:
        with self._lock:
            return list(self.positions)

    def get_settings(self) -> dict:
        with self._lock:
            return {
                "interval": self.interval,
                "button": self.button,
                "positions": [{"x": x, "y": y} for x, y in self.positions],
            }

    def _click_loop(self) -> None:
        while True:
            with self._lock:
                running = self._running
                positions = list(self.positions)
                interval = self.interval
                button = self.button

            if running and positions:
                for x, y in positions:
                    if not self.is_running():
                        break
                    pyautogui.click(x=x, y=y, button=button)
                    time.sleep(interval)
            else:
                time.sleep(0.05)


def load_settings() -> dict:
    if not SETTINGS_FILE.exists():
        return {
            "interval": DEFAULT_INTERVAL,
            "button": DEFAULT_BUTTON,
            "positions": [],
        }

    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {
            "interval": DEFAULT_INTERVAL,
            "button": DEFAULT_BUTTON,
            "positions": [],
        }

    positions = []
    for item in data.get("positions", []):
        try:
            positions.append((int(item["x"]), int(item["y"])))
        except (KeyError, TypeError, ValueError):
            continue

    try:
        interval = max(0.01, float(data.get("interval", DEFAULT_INTERVAL)))
    except (TypeError, ValueError):
        interval = DEFAULT_INTERVAL

    button = data.get("button", DEFAULT_BUTTON)
    if button not in {"left", "right"}:
        button = DEFAULT_BUTTON

    return {
        "interval": interval,
        "button": button,
        "positions": positions,
    }


def save_settings(clicker: AutoClicker) -> None:
    SETTINGS_FILE.write_text(
        json.dumps(clicker.get_settings(), indent=2),
        encoding="utf-8",
    )


class AutoClickerApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Auto Clicker")
        self.root.geometry("560x480")
        self.root.minsize(520, 630)
        self.root.configure(bg="#111827")

        settings = load_settings()
        self.clicker = AutoClicker(
            interval=settings["interval"],
            button=settings["button"],
            positions=settings["positions"],
        )

        self.status_var = tk.StringVar(value="Ready")
        self.position_var = tk.StringVar(value="Mouse: x=0, y=0")
        self.interval_var = tk.StringVar(value=f"{settings['interval']:.2f}")
        self.button_var = tk.StringVar(value=settings["button"])

        self.style = ttk.Style()
        self.style.theme_use("clam")
        self._configure_styles()
        self._build_ui()
        self.refresh_positions()
        self.update_mouse_position()
        self.register_hotkeys()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def _configure_styles(self) -> None:
        self.style.configure("Root.TFrame", background="#111827")
        self.style.configure("Panel.TFrame", background="#1f2937")
        self.style.configure("Title.TLabel", background="#111827", foreground="#f9fafb", font=("Segoe UI", 18, "bold"))
        self.style.configure("Body.TLabel", background="#1f2937", foreground="#e5e7eb", font=("Segoe UI", 10))
        self.style.configure("Status.TLabel", background="#111827", foreground="#93c5fd", font=("Segoe UI", 10, "bold"))
        self.style.configure("Action.TButton", font=("Segoe UI", 10, "bold"), padding=(10, 8))
        self.style.configure("Listbox.TFrame", background="#0f172a")
        self.style.configure("TEntry", fieldbackground="#f9fafb", padding=6)
        self.style.configure("TCombobox", fieldbackground="#f9fafb", padding=6)

    def _build_ui(self) -> None:
        main = ttk.Frame(self.root, style="Root.TFrame", padding=16)
        main.pack(fill="both", expand=True)

        header = ttk.Frame(main, style="Root.TFrame")
        header.pack(fill="x")

        ttk.Label(header, text="Auto Clicker", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text="Save positions, tune the loop, and reopen later with everything ready.",
            style="Status.TLabel",
        ).pack(anchor="w", pady=(4, 0))

        content = ttk.Frame(main, style="Root.TFrame")
        content.pack(fill="both", expand=True, pady=(16, 0))
        content.columnconfigure(0, weight=3)
        content.columnconfigure(1, weight=2)

        left_panel = ttk.Frame(content, style="Panel.TFrame", padding=14)
        left_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        ttk.Label(left_panel, text="Saved Loop Points", style="Body.TLabel").pack(anchor="w")

        list_frame = ttk.Frame(left_panel, style="Listbox.TFrame", padding=1)
        list_frame.pack(fill="both", expand=True, pady=(8, 12))

        self.positions_list = tk.Listbox(
            list_frame,
            bg="#0f172a",
            fg="#f9fafb",
            selectbackground="#2563eb",
            selectforeground="#f9fafb",
            relief="flat",
            highlightthickness=0,
            font=("Consolas", 11),
        )
        self.positions_list.pack(fill="both", expand=True)

        actions = ttk.Frame(left_panel, style="Panel.TFrame")
        actions.pack(fill="x")
        for column in range(3):
            actions.columnconfigure(column, weight=1)

        ttk.Button(actions, text="Add Current", style="Action.TButton", command=self.save_current_position).grid(row=0, column=0, padx=(0, 6), sticky="ew")
        ttk.Button(actions, text="Remove Selected", style="Action.TButton", command=self.remove_selected_position).grid(row=0, column=1, padx=3, sticky="ew")
        ttk.Button(actions, text="Clear All", style="Action.TButton", command=self.clear_positions).grid(row=0, column=2, padx=(6, 0), sticky="ew")

        right_panel = ttk.Frame(content, style="Panel.TFrame", padding=14)
        right_panel.grid(row=0, column=1, sticky="nsew")

        ttk.Label(right_panel, text="Loop Settings", style="Body.TLabel").pack(anchor="w")

        ttk.Label(right_panel, text="Click interval (seconds)", style="Body.TLabel").pack(anchor="w", pady=(12, 4))
        interval_entry = ttk.Entry(right_panel, textvariable=self.interval_var)
        interval_entry.pack(fill="x")
        interval_entry.bind("<FocusOut>", self.apply_settings)
        interval_entry.bind("<Return>", self.apply_settings)

        ttk.Label(right_panel, text="Mouse button", style="Body.TLabel").pack(anchor="w", pady=(12, 4))
        button_combo = ttk.Combobox(right_panel, textvariable=self.button_var, values=("left", "right"), state="readonly")
        button_combo.pack(fill="x")
        button_combo.bind("<<ComboboxSelected>>", self.apply_settings)

        ttk.Label(right_panel, textvariable=self.position_var, style="Body.TLabel").pack(anchor="w", pady=(18, 8))
        ttk.Label(
            right_panel,
            text="Hotkeys:\nCtrl+Alt+S save point\nCtrl+Alt+P show mouse\nCtrl+Alt+C clear points\nCtrl+S start or stop\nEsc quit",
            style="Body.TLabel",
            justify="left",
        ).pack(anchor="w")

        ttk.Button(right_panel, text="Start / Stop", style="Action.TButton", command=self.toggle_clicking).pack(fill="x", pady=(18, 8))
        ttk.Button(right_panel, text="Save Settings", style="Action.TButton", command=self.persist_settings).pack(fill="x")

        footer = ttk.Frame(main, style="Root.TFrame")
        footer.pack(fill="x", pady=(12, 0))
        ttk.Label(footer, textvariable=self.status_var, style="Status.TLabel").pack(anchor="w")

    def register_hotkeys(self) -> None:
        keyboard.add_hotkey("ctrl+s", lambda: self.root.after(0, self.toggle_clicking))
        keyboard.add_hotkey("ctrl+alt+s", lambda: self.root.after(0, self.save_current_position))
        keyboard.add_hotkey("ctrl+alt+p", lambda: self.root.after(0, self.show_position_message))
        keyboard.add_hotkey("ctrl+alt+c", lambda: self.root.after(0, self.clear_positions))
        keyboard.add_hotkey("esc", lambda: self.root.after(0, self.on_close))

    def unregister_hotkeys(self) -> None:
        keyboard.unhook_all_hotkeys()

    def set_status(self, text: str) -> None:
        self.root.after(0, lambda: self.status_var.set(text))

    def apply_settings(self, event: object | None = None) -> None:
        try:
            interval = max(0.01, float(self.interval_var.get().strip()))
        except ValueError:
            self.interval_var.set(f"{self.clicker.interval:.2f}")
            self.set_status("Interval must be a number like 0.1 or 1.5.")
            return

        button = self.button_var.get().strip().lower()
        if button not in {"left", "right"}:
            button = DEFAULT_BUTTON
            self.button_var.set(button)

        self.clicker.set_interval(interval)
        self.clicker.set_button(button)
        self.interval_var.set(f"{interval:.2f}")
        self.persist_settings(show_status=False)
        self.set_status(f"Settings updated: {interval:.2f}s, {button} click.")

    def refresh_positions(self) -> None:
        positions = self.clicker.get_positions()
        self.positions_list.delete(0, tk.END)
        for index, (x, y) in enumerate(positions, start=1):
            self.positions_list.insert(tk.END, f"{index:02d}. x={x:<5} y={y:<5}")

    def update_mouse_position(self) -> None:
        x, y = pyautogui.position()
        self.position_var.set(f"Mouse: x={x}, y={y}")
        self.root.after(200, self.update_mouse_position)

    def save_current_position(self) -> None:
        x, y = pyautogui.position()
        count = self.clicker.add_position(x, y)
        self.refresh_positions()
        self.persist_settings(show_status=False)
        self.set_status(f"Saved point {count}: x={x}, y={y}")

    def remove_selected_position(self) -> None:
        selection = self.positions_list.curselection()
        if not selection:
            self.set_status("Select a saved point to remove it.")
            return

        index = selection[0]
        self.clicker.remove_position(index)
        self.refresh_positions()
        self.persist_settings(show_status=False)
        self.set_status("Selected point removed.")

    def clear_positions(self) -> None:
        self.clicker.clear_positions()
        self.refresh_positions()
        self.persist_settings(show_status=False)
        self.set_status("All saved points cleared.")

    def toggle_clicking(self) -> None:
        self.apply_settings()
        running = self.clicker.toggle()
        if running:
            self.set_status("Loop clicking started.")
        elif self.clicker.get_positions():
            self.set_status("Loop clicking stopped.")
        else:
            self.set_status("Save at least one point before starting the loop.")

    def show_position_message(self) -> None:
        x, y = pyautogui.position()
        self.set_status(f"Current mouse position: x={x}, y={y}")

    def persist_settings(self, show_status: bool = True) -> None:
        try:
            save_settings(self.clicker)
        except OSError as exc:
            self.set_status(f"Could not save settings: {exc}")
            return

        if show_status:
            self.set_status(f"Saved to {SETTINGS_FILE.name}.")

    def on_close(self) -> None:
        self.clicker.stop()
        try:
            save_settings(self.clicker)
        except OSError:
            pass
        self.unregister_hotkeys()
        self.root.after(0, self.root.destroy)


def main() -> None:
    root = tk.Tk()
    app = AutoClickerApp(root)
    app.set_status(f"Loaded {len(app.clicker.get_positions())} saved point(s).")
    root.mainloop()


if __name__ == "__main__":
    main()
