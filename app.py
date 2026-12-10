import re
import subprocess
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from serial import SerialException
from serial.tools import list_ports

from controller import CarController


class CarApp(tk.Tk):
    SPEED_COMMANDS = {
        10: "1",
        20: "2",
        30: "3",
        40: "4",
        50: "5",
        60: "6",
        70: "7",
        80: "8",
        90: "9",
        100: "q",
    }

    KEY_COMMANDS = {
        "Up": "F",
        "w": "F",
        "Down": "B",
        "s": "B",
        "Left": "L",
        "a": "L",
        "Right": "R",
        "d": "R",
    }

    def __init__(self):
        super().__init__()
        self.title("ESP32 Car Controller")
        self.resizable(False, False)
        self.controller = CarController()
        self.active_command = None
        self.closing = False
        self.connection_description = None

        self.port = tk.StringVar()
        self.bluetooth_device = tk.StringVar()
        self.connection_type = tk.StringVar(value="Bluetooth")
        self.speed = tk.StringVar(value="50%")
        self.status = tk.StringVar(value="Disconnected")

        self._build_ui()
        self._refresh_ports()
        self.bind("<KeyPress>", self._on_key_press)
        self.bind("<KeyRelease>", self._on_key_release)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self):
        frame = ttk.Frame(self, padding=18)
        frame.grid()

        ttk.Label(
            frame, text="ESP32 Car Controller", font=("TkDefaultFont", 16, "bold")
        ).grid(row=0, column=0, columnspan=3, pady=(0, 14))

        ttk.Label(frame, text="Connect using").grid(row=1, column=0, sticky="w")
        self.connection_picker = ttk.Combobox(
            frame,
            textvariable=self.connection_type,
            values=("Bluetooth", "Serial port"),
            state="readonly",
            width=20,
        )
        self.connection_picker.grid(row=2, column=0, columnspan=3, sticky="ew")
        self.connection_picker.bind(
            "<<ComboboxSelected>>", self._on_connection_type_changed
        )

        self.serial_frame = ttk.Frame(frame)
        ttk.Label(self.serial_frame, text="Serial port").grid(
            row=0, column=0, sticky="w"
        )
        self.port_picker = ttk.Combobox(
            self.serial_frame, textvariable=self.port, width=24, state="normal"
        )
        self.port_picker.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 8))
        ttk.Button(
            self.serial_frame, text="Refresh", command=self._refresh_ports
        ).grid(
            row=1, column=2, padx=(8, 0), pady=(4, 8)
        )
        self.serial_frame.grid(
            row=3, column=0, columnspan=3, sticky="ew", pady=(8, 0)
        )

        self.bluetooth_frame = ttk.Frame(frame)
        ttk.Label(self.bluetooth_frame, text="Bluetooth device").grid(
            row=0, column=0, sticky="w"
        )
        self.bluetooth_picker = ttk.Combobox(
            self.bluetooth_frame,
            textvariable=self.bluetooth_device,
            width=24,
            state="normal",
        )
        self.bluetooth_picker.grid(
            row=1, column=0, columnspan=2, sticky="ew", pady=(4, 8)
        )
        self.scan_button = ttk.Button(
            self.bluetooth_frame, text="Scan", command=self._scan_bluetooth
        )
        self.scan_button.grid(row=1, column=2, padx=(8, 0), pady=(4, 8))
        self.bluetooth_frame.grid(
            row=3, column=0, columnspan=3, sticky="ew", pady=(8, 0)
        )

        self.connect_button = ttk.Button(
            frame, text="Connect", command=self._toggle_connection
        )
        self.connect_button.grid(row=4, column=0, sticky="ew")
        ttk.Label(frame, textvariable=self.status).grid(
            row=4, column=1, columnspan=2, padx=(10, 0), sticky="w"
        )

        ttk.Label(frame, text="Speed").grid(row=5, column=0, sticky="w")
        self.speed_picker = ttk.Combobox(
            frame,
            textvariable=self.speed,
            values=tuple(f"{value}%" for value in self.SPEED_COMMANDS),
            state="readonly",
            width=8,
        )
        self.speed_picker.grid(row=5, column=1, sticky="w")
        self.speed_picker.bind("<<ComboboxSelected>>", self._on_speed_change)

        ttk.Separator(frame).grid(row=6, column=0, columnspan=3, sticky="ew", pady=14)
        ttk.Label(frame, text="Hold a direction to drive; release to stop").grid(
            row=7, column=0, columnspan=3, pady=(0, 10)
        )

        controls = ttk.Frame(frame)
        controls.grid(row=8, column=0, columnspan=3)
        self._add_direction_button(controls, "↑\nForward", "F", 0, 1)
        self._add_direction_button(controls, "←\nLeft", "L", 1, 0)
        self._add_direction_button(controls, "STOP", "S", 1, 1, stop=True)
        self._add_direction_button(controls, "→\nRight", "R", 1, 2)
        self._add_direction_button(controls, "↓\nReverse", "B", 2, 1)

        ttk.Label(frame, text="Keyboard: arrows or W A S D").grid(
            row=9, column=0, columnspan=3, pady=(12, 0)
        )

        self._on_connection_type_changed()

    def _on_connection_type_changed(self, _event=None):
        if self.connection_type.get() == "Bluetooth":
            self.serial_frame.grid_remove()
            self.bluetooth_frame.grid()
        else:
            self.bluetooth_frame.grid_remove()
            self.serial_frame.grid(
                row=3, column=0, columnspan=3, sticky="ew", pady=(8, 0)
            )

    def _add_direction_button(self, parent, label, command, row, column, stop=False):
        button = ttk.Button(
            parent,
            text=label,
            width=10,
            command=self._emergency_stop if stop else None,
        )
        button.grid(row=row, column=column, padx=4, pady=4, ipadx=4, ipady=7)
        if not stop:
            button.bind(
                "<ButtonPress-1>",
                lambda _event, value=command: self._begin_drive(value),
            )
            button.bind("<ButtonRelease-1>", self._stop_drive)

    def _refresh_ports(self):
        ports = [item.device for item in list_ports.comports()]
        self.port_picker["values"] = ports
        if self.port.get() not in ports and ports and not self.port.get():
            self.port.set(ports[0])

    def _scan_bluetooth(self):
        self.scan_button.configure(state="disabled")
        self.status.set("Scanning for Bluetooth devices...")
        threading.Thread(target=self._discover_bluetooth_devices, daemon=True).start()

    def _discover_bluetooth_devices(self):
        try:
            scan_command = ["bluetoothctl", "--timeout", "8", "scan", "on"]
            scan = subprocess.run(
                scan_command,
                capture_output=True,
                text=True,
                timeout=12,
                check=False,
            )
            if scan.returncode:
                details = scan.stderr.strip() or scan.stdout.strip()
                raise RuntimeError(
                    details or "Bluetooth discovery could not be started."
                )
            scan_output = f"{scan.stdout}\n{scan.stderr}"
            if "No default controller available" in scan_output:
                raise RuntimeError("No Bluetooth adapter is available.")
            result = subprocess.run(
                ["bluetoothctl", "devices"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if result.returncode:
                details = result.stderr.strip() or result.stdout.strip()
                raise RuntimeError(details or "Could not list Bluetooth devices.")
            devices = []
            for line in result.stdout.splitlines():
                match = re.match(
                    r"Device\s+([0-9A-Fa-f:]{17})\s+(.+)", line.strip()
                )
                if match:
                    address, name = match.groups()
                    devices.append((f"{name} ({address})", address))
            error = None
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            devices, error = [], str(exc)
        if not self.closing:
            try:
                self.after(0, self._show_bluetooth_devices, devices, error)
            except (RuntimeError, tk.TclError):
                pass

    def _show_bluetooth_devices(self, devices, error):
        if self.closing:
            return
        self.scan_button.configure(state="normal")
        if error:
            self.status.set("Bluetooth scan failed")
            messagebox.showerror("Bluetooth scan failed", error)
            return
        self.bluetooth_picker["values"] = [label for label, _ in devices]
        if devices:
            self.bluetooth_device.set(devices[0][0])
            self.status.set(f"Found {len(devices)} Bluetooth device(s)")
        else:
            self.status.set("No Bluetooth devices found; pair the ESP32 first")

    def _toggle_connection(self):
        if self.controller.connected:
            self._stop_drive()
            self.controller.disconnect()
            self.connection_description = None
            self.connect_button.configure(text="Connect")
            self.status.set("Disconnected")
            return

        if self.connection_type.get() == "Bluetooth":
            selection = self.bluetooth_device.get().strip()
            match = re.search(
                r"([0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5})", selection
            )
            if not match:
                messagebox.showwarning(
                    "Select a device", "Scan for and select your ESP32 first."
                )
                return
            device = match.group(1)
            self.connect_button.configure(text="Connecting...", state="disabled")
            self.connection_picker.configure(state="disabled")
            self.status.set(f"Connecting to {device}...")
            threading.Thread(
                target=self._connect_bluetooth, args=(device,), daemon=True
            ).start()
            return

        try:
            device = self.port.get().strip()
            if not device:
                messagebox.showwarning(
                    "Select a port", "Choose or enter a serial port."
                )
                return
            self.controller.connect(device)
        except (SerialException, OSError) as exc:
            self.status.set("Connection failed")
            messagebox.showerror("Could not connect", str(exc))
            return

        self.connection_description = f"serial: {device}"
        self.connect_button.configure(text="Disconnect")
        self._apply_selected_speed()
        self.focus_set()

    def _connect_bluetooth(self, device):
        try:
            self.controller.connect_bluetooth(device)
            error = None
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            error = exc
        if self.closing:
            self.controller.disconnect()
            return
        try:
            self.after(0, self._finish_bluetooth_connect, device, error)
        except (RuntimeError, tk.TclError):
            self.controller.disconnect()

    def _finish_bluetooth_connect(self, device, error):
        if self.closing:
            self.controller.disconnect()
            return
        self.connect_button.configure(state="normal")
        self.connection_picker.configure(state="readonly")
        if error is not None:
            if self.controller.connected:
                self.controller.disconnect()
            self.connect_button.configure(text="Connect")
            self.status.set("Bluetooth connection failed")
            messagebox.showerror("Could not connect via Bluetooth", str(error))
            return

        self.connection_description = f"Bluetooth: {device}"
        self.connect_button.configure(text="Disconnect")
        self._apply_selected_speed()
        self.focus_set()

    def _selected_speed(self):
        return int(self.speed.get().rstrip("%"))

    def _on_speed_change(self, _event=None):
        if self.controller.connected:
            self._apply_selected_speed()
        else:
            self.status.set(
                f"Speed set to {self._selected_speed()}%; applies when connected"
            )

    def _apply_selected_speed(self):
        command = self.SPEED_COMMANDS[self._selected_speed()]
        if self._send_command(command):
            self.status.set(
                f"Connected via {self.connection_description} "
                f"| Speed: {self._selected_speed()}%"
            )

    def _begin_drive(self, command):
        if not self.controller.connected:
            self.status.set("Connect to a device before driving")
            return
        self.active_command = command
        self._send_command(command)

    def _stop_drive(self, _event=None):
        if self.active_command is not None:
            self.active_command = None
            self._send_command("S")

    def _emergency_stop(self):
        self.active_command = None
        if not self.controller.connected:
            self.status.set("Not connected")
            return
        self._send_command("S")

    def _on_key_press(self, event):
        command = self.KEY_COMMANDS.get(event.keysym)
        if command is None:
            command = self.KEY_COMMANDS.get(event.keysym.lower())
        if command and command != self.active_command:
            self._begin_drive(command)

    def _on_key_release(self, event):
        command = self.KEY_COMMANDS.get(event.keysym)
        if command is None:
            command = self.KEY_COMMANDS.get(event.keysym.lower())
        if command and command == self.active_command:
            self._stop_drive()

    def _send_command(self, command):
        try:
            self.controller.send(command)
        except (SerialException, OSError) as exc:
            self.active_command = None
            self.controller.disconnect()
            self.connection_description = None
            self.connect_button.configure(text="Connect")
            self.status.set("Disconnected after connection error")
            messagebox.showerror("Connection error", str(exc))
            return False
        return True

    def _on_close(self):
        self.closing = True
        if self.controller.connected:
            try:
                self.controller.send("S")
            except (SerialException, OSError) as exc:
                messagebox.showwarning(
                    "Stop command failed",
                    f"Could not send a stop command before closing: {exc}",
                )
            self.controller.disconnect()
        self.destroy()


if __name__ == "__main__":
    CarApp().mainloop()
