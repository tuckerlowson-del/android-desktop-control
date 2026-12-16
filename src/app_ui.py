from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

try:
    from .control_core import PAIR_CODE_RE, locate_tool, parse_devices, parse_mdns_services, parse_music_volume, run_command, validate_endpoint
except ImportError:
    from control_core import PAIR_CODE_RE, locate_tool, parse_devices, parse_mdns_services, parse_music_volume, run_command, validate_endpoint

try:
    from .device_actions import DeviceActions
except ImportError:
    from device_actions import DeviceActions

APP_NAME = "Android Desktop Control"

class DesktopControlApp(DeviceActions):
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(APP_NAME)
        self.root.geometry("760x590")
        self.root.minsize(680, 510)
        self.adb = locate_tool("adb")
        self.scrcpy = locate_tool("scrcpy")
        self.devices: list[tuple[str, str, str]] = []
        self._volume_after: str | None = None
        self._busy = False
        self._build_ui()
        self.refresh_devices()

    def _build_ui(self) -> None:
        outer = ttk.Frame(self.root, padding=14)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text=APP_NAME, font=("Segoe UI", 17, "bold")).pack(anchor="w")
        ttk.Label(outer, text="Local USB and Wi-Fi ADB • phone screen stays visible during sharing").pack(anchor="w", pady=(0, 12))

        device_box = ttk.LabelFrame(outer, text="Connected devices", padding=10)
        device_box.pack(fill="x")
        row = ttk.Frame(device_box)
        row.pack(fill="x")
        self.device_combo = ttk.Combobox(row, state="readonly", width=58)
        self.device_combo.pack(side="left", fill="x", expand=True)
        self.device_combo.bind("<<ComboboxSelected>>", lambda _e: self.load_volume())
        ttk.Button(row, text="Refresh", command=self.refresh_devices).pack(side="left", padx=(8, 0))
        ttk.Button(row, text="Connect discovered Wi-Fi", command=self.connect_discovered).pack(side="left", padx=(8, 0))

        wireless = ttk.LabelFrame(outer, text="Wireless debugging", padding=10)
        wireless.pack(fill="x", pady=10)
        ttk.Label(wireless, text="Pairing address and 6-digit code are shown on the phone in Developer options → Wireless debugging.").grid(row=0, column=0, columnspan=5, sticky="w", pady=(0, 5))
        ttk.Label(wireless, text="Pairing endpoint").grid(row=1, column=0, sticky="w")
        self.pair_endpoint = ttk.Entry(wireless, width=24)
        self.pair_endpoint.grid(row=1, column=1, padx=5, sticky="w")
        ttk.Label(wireless, text="Code").grid(row=1, column=2, sticky="e")
        self.pair_code = ttk.Entry(wireless, width=10, show="•")
        self.pair_code.grid(row=1, column=3, padx=5, sticky="w")
        ttk.Button(wireless, text="Pair", command=self.pair_device).grid(row=1, column=4, padx=5)
        ttk.Label(wireless, text="Connection endpoint").grid(row=2, column=0, sticky="w", pady=(8, 0))
        self.connect_endpoint = ttk.Entry(wireless, width=24)
        self.connect_endpoint.grid(row=2, column=1, padx=5, sticky="w", pady=(8, 0))
        ttk.Button(wireless, text="Connect exact address", command=self.connect_exact).grid(row=2, column=2, columnspan=2, sticky="w", padx=5, pady=(8, 0))
        ttk.Label(wireless, text="No broad LAN scan: uses ADB mDNS and the address you enter.", foreground="#555").grid(row=3, column=0, columnspan=5, sticky="w", pady=(8, 0))

        actions = ttk.LabelFrame(outer, text="Screen and volume", padding=10)
        actions.pack(fill="x")
        action_row = ttk.Frame(actions)
        action_row.pack(fill="x")
        ttk.Button(action_row, text="View and control screen (scrcpy)", command=self.mirror).pack(side="left")
        ttk.Button(action_row, text="Record to this laptop…", command=self.record).pack(side="left", padx=8)
        self.volume_text = tk.StringVar(value="Media volume: connect a device")
        ttk.Label(actions, textvariable=self.volume_text).pack(anchor="w", pady=(12, 0))
        self.volume_scale = ttk.Scale(actions, from_=0, to=15, orient="horizontal", command=self.volume_changed)
        self.volume_scale.pack(fill="x", pady=(2, 0))
        self.volume_scale.bind("<ButtonRelease-1>", lambda _e: self.apply_volume())

        self.log = tk.Text(outer, height=9, wrap="word", state="disabled", font=("Consolas", 9))
        self.log.pack(fill="both", expand=True, pady=(10, 0))
        self.status = tk.StringVar(value="Ready")
        ttk.Label(outer, textvariable=self.status, foreground="#444").pack(anchor="w", pady=(6, 0))

    def log_line(self, text: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", text.rstrip() + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def require_tools(self) -> bool:
        missing = []
        if not self.adb:
            missing.append("adb")
        if not self.scrcpy:
            missing.append("scrcpy")
        if missing:
            messagebox.showerror("Tools not found", "The bundled ADB/scrcpy files were not found. Download the Windows build artifact from this project's GitHub Actions, or install the official tools and add them to PATH.")
            return False
        return True

    def selected_serial(self) -> str | None:
        index = self.device_combo.current()
        if 0 <= index < len(self.devices):
            serial, state, _details = self.devices[index]
            if state == "device":
                return serial
        messagebox.showinfo("Select a device", "Select an authorized device first. On the phone, accept the USB debugging or wireless debugging prompt.")
        return None

    def adb_call(self, *args: str, timeout: float = 20) -> subprocess.CompletedProcess[str]:
        if not self.adb:
            raise RuntimeError("ADB was not found.")
        return run_command([self.adb, *args], timeout=timeout)

