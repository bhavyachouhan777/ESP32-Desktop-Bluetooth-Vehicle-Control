# ESP32 Bluetooth Car Controller

A desktop remote-control application for an ESP32-powered robot car. The
application is built with Python and Tkinter and communicates over classic
Bluetooth Serial Port Profile (SPP) or through an existing serial/`rfcomm`
device.

The controller provides four-direction driving, an emergency stop, a 10-100%
speed selector, mouse controls, and keyboard controls. It is designed for
Linux systems and uses Ubuntu Bluetooth utilities for device discovery and
SPP channel lookup.

## Features

- Direct classic Bluetooth connection to an ESP32 SPP service
- Alternative serial-port connection for RFCOMM or USB-serial devices
- Forward, reverse, left, right, and stop commands
- 10% through 100% speed selection
- On-screen hold-to-drive buttons
- Arrow-key and `W`, `A`, `S`, `D` keyboard controls
- Automatic stop command when a button/key is released or the app closes
- Connection-status messages and user-friendly error dialogs
- Background Bluetooth scanning and connection handling

## How It Works

The GUI sends single-byte ASCII command characters to the ESP32:

| Function | Key/Button | Bluetooth/Serial command |
| --- | --- | --- |
| Forward | `Up` / `W` | `F` |
| Reverse | `Down` / `S` | `B` |
| Left | `Left` / `A` | `L` |
| Right | `Right` / `D` | `R` |
| Stop | `STOP` / release | `S` |
| 10% speed | Speed selector | `1` |
| 20% speed | Speed selector | `2` |
| 30% speed | Speed selector | `3` |
| 40% speed | Speed selector | `4` |
| 50% speed | Speed selector | `5` |
| 60% speed | Speed selector | `6` |
| 70% speed | Speed selector | `7` |
| 80% speed | Speed selector | `8` |
| 90% speed | Speed selector | `9` |
| 100% speed | Speed selector | `q` |

In Bluetooth mode, the app:

1. Lists paired devices using `bluetoothctl`.
2. Extracts the selected device MAC address.
3. Browses the ESP32 services using `sdptool`.
4. Finds the Serial Port Profile channel (class `0x1101`).
5. Opens an RFCOMM socket and sends command bytes directly.

In serial mode, the app opens the selected device with PySerial at
`115200` baud. This mode works with an existing serial path such as
`/dev/rfcomm0` or a USB serial adapter.

## Requirements

### Desktop

- Ubuntu or another Linux distribution with Bluetooth support
- Python 3.9 or newer
- Python Tkinter support
- BlueZ and `bluetoothctl`
- `sdptool` for Bluetooth SPP service discovery
- Paired ESP32 with its Bluetooth Serial Port service enabled

### Python Package

- `pyserial >= 3.5, < 4`

## Ubuntu Installation

Install the system dependencies:

```bash
sudo apt update
sudo apt install bluez bluez-tools python3-tk python3-venv python3-pip
```

Package availability for `bluez-tools` can vary by Ubuntu release. It provides
`sdptool`; if it is not available, install the SPP tooling supplied by your
distribution.

Verify that a Bluetooth adapter is available:

```bash
bluetoothctl show
```

### Pair the ESP32

Use Ubuntu Bluetooth Settings or pair from the terminal:

```bash
bluetoothctl
power on
scan on
pair <ESP32_MAC_ADDRESS>
trust <ESP32_MAC_ADDRESS>
quit
```

The ESP32 firmware must advertise the Bluetooth Serial Port service and use
the same baud-independent behavior expected by the app; the application sends
data through Bluetooth RFCOMM or serial, not a fixed ESP32 Arduino IDE upload
setting.

## Run the Application

Clone or download this project, then run:

```bash
cd esp32
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python3 app.py
```

To exit the virtual environment:

```bash
deactivate
```

## Using the Controller

### Bluetooth mode

1. Pair the ESP32 with Ubuntu.
2. Start the application.
3. Keep **Connect using** set to **Bluetooth**.
4. Click **Scan**.
5. Select the ESP32 from the Bluetooth-device list.
6. Click **Connect**.
7. Choose a speed and hold a movement button or keyboard key.
8. Release the control to send `S`, or use the **STOP** button.
9. Click **Disconnect** to close the connection.

### Serial-port mode

1. Prepare or open an existing serial/RFCOMM port.
2. Select **Serial port** in **Connect using**.
3. Choose or enter a device path such as `/dev/rfcomm0`.
4. Click **Connect**.
5. Use the controls as in Bluetooth mode.

Example serial setup with an RFCOMM port:

```bash
sudo rfcomm bind /dev/rfcomm0 <ESP32_MAC_ADDRESS>
```

This project can use an existing `/dev/rfcomm0` port, but the app itself does
not create or manage RFCOMM bindings.

## ESP32 Firmware Contract

This repository contains the desktop controller and **does not contain ESP32
firmware**. Your firmware must:

- Enable Bluetooth Serial Port Profile/Classic Bluetooth serial.
- Advertise a serial device that Ubuntu can discover.
- Read raw ASCII characters on the serial receive stream.
- Implement the command table below.
- Send a stop command or motor state when no command is received for a safe
  timeout period.
- Use hardware-protected motor control, for example PWM limits and H-bridge
  enable pins.

Suggested firmware behavior:

| Command | Motor behavior |
| --- | --- |
| `F` | Run both motors forward |
| `B` | Run both motors in reverse |
| `L` | Turn left |
| `R` | Turn right |
| `S` | Stop both motors |
| `1`-`9` | Set drive output to 10%-90% |
| `q` | Set drive output to 100% |

Firmware should validate or ignore unknown bytes and should implement a command
timeout because a lost Bluetooth link will not allow the desktop app to deliver
a final stop command in every failure scenario.

## Project Structure

```text
esp32/
├── app.py          # Tkinter GUI, controls, Bluetooth scan, and connection UI
├── controller.py   # Serial and RFCOMM transport, SPP discovery, command sending
├── requirements.txt
└── README.md
```

### `app.py`

- Creates and manages the Tkinter window.
- Maps keyboard and mouse input to commands.
- Connects Bluetooth or serial devices.
- Runs Bluetooth discovery in a worker thread.
- Updates the status label and displays connection errors.
- Sends `S` before normal application shutdown.

### `controller.py`

- Opens `pyserial.Serial` connections.
- Creates Python `AF_BLUETOOTH` RFCOMM sockets.
- Finds SPP using `sdptool browse`.
- Validates command characters.
- Sends and disconnects connections.

## Safety Notes

- Test the vehicle elevated or with wheels clear of nearby people and objects.
- Keep the emergency stop button and firmware timeout reachable.
- Drive only in a low-speed, unobstructed environment initially.
- Use a suitable motor power supply isolated from ESP32 logic where required.
- The desktop stop command is a convenience; firmware must fail safe on link loss.
- Do not share high-current motor wiring directly with ESP32 GPIO pins.

## Troubleshooting

### No Bluetooth device appears

- Confirm the ESP32 is paired and trusted.
- Run `bluetoothctl devices`.
- Make sure the Bluetooth adapter is powered:

  ```bash
  bluetoothctl
  power on
  quit
  ```

- Check that the ESP32 firmware is advertising an SPP service.

### `No default controller available`

The desktop has no usable Bluetooth adapter. Check hardware, adapters, and
desktop Bluetooth services:

```bash
rfkill list
sudo systemctl status bluetooth
```

### Selected device has no SPP service

Run the following to inspect services:

```bash
sdptool browse <ESP32_MAC_ADDRESS>
```

The output must contain `Serial Port` or service class `0x1101` and an RFCOMM
channel.

### Permission denied for `/dev/rfcomm0`

Add the active user to the appropriate serial device group, typically `dialout`,
then log out and back in:

```bash
sudo usermod -aG dialout "$USER"
```

Log out or reboot before retrying the connection.

### App says the connection failed

- Verify that the ESP32 is powered and not already connected to another device.
- Re-pair the ESP32.
- Confirm that the SPP channel is open.
- Verify that an existing serial port is not held by another process.

### Tkinter is missing

Install Tkinter with:

```bash
sudo apt install python3-tk
```

## Development

Check Python syntax:

```bash
python3 -m py_compile app.py controller.py
```

Run the application from the project directory:

```bash
python3 app.py
```

When changing command behavior, update both:

- `SPEED_COMMANDS` or `KEY_COMMANDS` in `app.py`
- The valid-command set and handling logic in `controller.py`
- The ESP32 firmware command contract
- This README
