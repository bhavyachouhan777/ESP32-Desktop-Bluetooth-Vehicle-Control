import re
import socket
import subprocess

import serial


class CarController:
    def __init__(self):
        self._connection = None
        self._connection_kind = None

    @property
    def connected(self):
        if self._connection is None:
            return False
        if self._connection_kind == "serial":
            return self._connection.is_open
        return self._connection.fileno() != -1

    def connect(self, device):
        self._disconnect_current()
        self._connection = serial.Serial(device, baudrate=115200, timeout=1)
        self._connection_kind = "serial"

    def connect_bluetooth(self, address):
        self._disconnect_current()
        channel = self._find_spp_channel(address)
        connection = socket.socket(
            socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM
        )
        connection.settimeout(5)
        try:
            connection.connect((address, channel))
        except OSError:
            connection.close()
            raise
        self._connection = connection
        self._connection_kind = "bluetooth"

    @staticmethod
    def _find_spp_channel(address):
        result = subprocess.run(
            ["sdptool", "browse", address],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if result.returncode:
            raise RuntimeError(
                result.stderr.strip() or "Could not query Bluetooth services."
            )

        services = re.finditer(
            r"Service Class ID List:(.*?)(?:Protocol Descriptor List:)"
            r"(.*?)(?=\nService Name:|\Z)",
            result.stdout,
            re.DOTALL,
        )
        for service in services:
            classes, protocols = service.groups()
            if "0x1101" not in classes and "Serial Port" not in classes:
                continue
            match = re.search(
                r'"RFCOMM".*?Channel:\s*(\d+)', protocols, re.DOTALL
            )
            if match:
                return int(match.group(1))
        raise RuntimeError(
            "The selected device does not advertise a Bluetooth Serial Port "
            "(SPP) service. Pair it and make sure its firmware supports SPP."
        )

    def _disconnect_current(self):
        if self.connected:
            self.disconnect()

    def send(self, command):
        if command not in {"F", "B", "L", "R", "S", "1", "2", "3", "4", "5",
                           "6", "7", "8", "9", "q"}:
            raise ValueError(f"Unsupported car command: {command}")
        if not self.connected:
            raise serial.SerialException("Not connected to a Bluetooth serial port.")
        payload = command.encode("ascii")
        if self._connection_kind == "serial":
            self._connection.write(payload)
        else:
            self._connection.sendall(payload)

    def disconnect(self):
        if self._connection is not None:
            self._connection.close()
            self._connection = None
            self._connection_kind = None
