from __future__ import annotations

import subprocess
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox

try:
    from .control_core import PAIR_CODE_RE, locate_tool, parse_devices, parse_mdns_services, parse_music_volume, run_command, validate_endpoint
except ImportError:
    from control_core import PAIR_CODE_RE, locate_tool, parse_devices, parse_mdns_services, parse_music_volume, run_command, validate_endpoint


class DeviceActions:
    def refresh_devices(self) -> None:
        if not self.adb:
            self.status.set("ADB missing; use the bundled GitHub Actions build.")
            return
        try:
            self.adb_call("start-server", timeout=12)
            result = self.adb_call("devices", "-l", timeout=12)
            self.devices = parse_devices(result.stdout + "\n" + result.stderr)
            labels = [f"{serial}  ·  {state}" + (f"  ·  {details}" if details else "") for serial, state, details in self.devices]
            self.device_combo["values"] = labels
            if labels:
                self.device_combo.current(0)
                self.status.set(f"Found {len(labels)} ADB device(s).")
                self.load_volume()
            else:
                self.device_combo.set("")
                self.volume_text.set("Media volume: connect a device")
                self.status.set("No authorized devices yet. Try USB, pair on Wi-Fi, or refresh.")
            mdns = self.adb_call("mdns", "services", timeout=12)
            services = parse_mdns_services(mdns.stdout + "\n" + mdns.stderr)
            if services:
                self.log_line("ADB mDNS services:")
                for kind, endpoint, original in services:
                    self.log_line(f"  {kind} {endpoint}  ({original})")
        except (OSError, subprocess.TimeoutExpired, RuntimeError) as exc:
            self.status.set(f"ADB check failed: {exc}")

    def connect_discovered(self) -> None:
        if not self.adb:
            self.require_tools()
            return
        try:
            result = self.adb_call("mdns", "services", timeout=12)
            services = parse_mdns_services(result.stdout + "\n" + result.stderr)
            endpoints = sorted({endpoint for kind, endpoint, _line in services if "tls-connect" in kind or kind == "_adb._tcp."})
            if not endpoints:
                self.log_line("No connectable ADB mDNS service found. Keep Wireless debugging open, then Refresh.")
                return
            for endpoint in endpoints:
                outcome = self.adb_call("connect", endpoint, timeout=12)
                self.log_line(f"adb connect {endpoint}: {(outcome.stdout + outcome.stderr).strip() or 'finished'}")
            self.refresh_devices()
        except (OSError, subprocess.TimeoutExpired, RuntimeError) as exc:
            self.log_line(f"Wireless discovery failed: {exc}")

    def pair_device(self) -> None:
        if not self.require_tools():
            return
        try:
            endpoint = validate_endpoint(self.pair_endpoint.get())
            code = self.pair_code.get().strip()
            if not PAIR_CODE_RE.fullmatch(code):
                raise ValueError("Enter the six-digit pairing code shown on the phone.")
            outcome = self.adb_call("pair", endpoint, code, timeout=25)
            text = (outcome.stdout + outcome.stderr).strip()
            self.log_line(f"adb pair {endpoint}: {text or 'finished'}")
            if outcome.returncode != 0:
                messagebox.showerror("Pairing failed", text or "ADB pairing failed.")
            else:
                messagebox.showinfo("Pairing complete", "Paired. Now enter the separate connection endpoint shown by Wireless debugging, or use Connect discovered Wi-Fi.")
        except (ValueError, OSError, subprocess.TimeoutExpired, RuntimeError) as exc:
            messagebox.showerror("Cannot pair", str(exc))

    def connect_exact(self) -> None:
        if not self.adb:
            self.require_tools()
            return
        try:
            endpoint = validate_endpoint(self.connect_endpoint.get())
            outcome = self.adb_call("connect", endpoint, timeout=15)
            text = (outcome.stdout + outcome.stderr).strip()
            self.log_line(f"adb connect {endpoint}: {text or 'finished'}")
            if outcome.returncode == 0:
                self.refresh_devices()
            else:
                messagebox.showerror("Connection failed", text or "ADB could not connect. Verify the IP, connection port, same Wi-Fi network and phone prompt.")
        except (ValueError, OSError, subprocess.TimeoutExpired, RuntimeError) as exc:
            messagebox.showerror("Cannot connect", str(exc))

    def load_volume(self) -> None:
        serial = self.selected_serial_silent()
        if not serial or not self.adb:
            return
        try:
            result = self.adb_call("-s", serial, "shell", "dumpsys", "audio", timeout=10)
            parsed = parse_music_volume(result.stdout + "\n" + result.stderr)
            if parsed:
                maximum, current = parsed
                self.volume_scale.configure(to=maximum)
                self.volume_scale.set(current)
                self.volume_text.set(f"Media volume: {current} / {maximum}")
            else:
                self.volume_text.set("Media volume: Android did not report its range; slider uses 0–15")
                self.volume_scale.configure(to=15)
        except (OSError, subprocess.TimeoutExpired, RuntimeError) as exc:
            self.log_line(f"Could not read media volume: {exc}")

    def selected_serial_silent(self) -> str | None:
        index = self.device_combo.current()
        if 0 <= index < len(self.devices) and self.devices[index][1] == "device":
            return self.devices[index][0]
        return None

    def volume_changed(self, value: str) -> None:
        max_value = int(float(self.volume_scale.cget("to")))
        self.volume_text.set(f"Media volume: {round(float(value))} / {max_value}")
        if self._volume_after:
            self.root.after_cancel(self._volume_after)
        self._volume_after = self.root.after(500, self.apply_volume)

    def apply_volume(self) -> None:
        self._volume_after = None
        serial = self.selected_serial_silent()
        if not serial or not self.adb:
            return
        value = str(round(float(self.volume_scale.get())))
        result = self.adb_call("-s", serial, "shell", "cmd", "media_session", "volume", "--show", "--stream", "3", "--set", value, timeout=10)
        if result.returncode != 0:
            result = self.adb_call("-s", serial, "shell", "media", "volume", "--show", "--stream", "3", "--set", value, timeout=10)
        if result.returncode != 0:
            self.log_line("This Android build did not accept either supported media-volume command.")
            self.load_volume()

    def mirror(self) -> None:
        serial = self.selected_serial()
        if not serial or not self.require_tools():
            return
        try:
            subprocess.Popen([self.scrcpy, "--serial", serial], cwd=str(Path(self.scrcpy).parent))
            self.status.set("scrcpy opened. The phone shows its normal screen-sharing indicator.")
        except OSError as exc:
            messagebox.showerror("scrcpy could not start", str(exc))

    def record(self) -> None:
        serial = self.selected_serial()
        if not serial or not self.require_tools():
            return
        default_dir = Path.home() / "Videos"
        default_dir.mkdir(parents=True, exist_ok=True)
        suggested = default_dir / f"Android-screen-{datetime.now():%Y%m%d-%H%M%S}.mp4"
        target = filedialog.asksaveasfilename(title="Save screen recording on this laptop", initialdir=str(default_dir), initialfile=suggested.name, defaultextension=".mp4", filetypes=[("MP4 video", "*.mp4"), ("Matroska video", "*.mkv")])
        if not target:
            return
        try:
            # scrcpy's --record writes the encoded stream on the PC; --no-audio keeps this a screen video.
            subprocess.Popen([self.scrcpy, "--serial", serial, "--no-audio", f"--record={target}"], cwd=str(Path(self.scrcpy).parent))
            self.status.set(f"Recording to this laptop: {target} • close the scrcpy window to finish the file")
            self.log_line(f"Recording output is local to this laptop: {target}")
        except OSError as exc:
            messagebox.showerror("Recording could not start", str(exc))


