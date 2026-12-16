from __future__ import annotations

import ipaddress
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Iterable

PAIR_CODE_RE = re.compile(r"^\d{6}$")
HOST_RE = re.compile(r"^[A-Za-z0-9.-]+$")

def parse_devices(output: str) -> list[tuple[str, str, str]]:
    """Parse `adb devices -l` into (serial, state, details), ignoring headers."""
    rows: list[tuple[str, str, str]] = []
    for raw in output.splitlines():
        line = raw.strip()
        if not line or line.startswith("List of devices") or line.startswith("* daemon"):
            continue
        parts = line.split(maxsplit=2)
        if len(parts) >= 2 and parts[1] in {"device", "offline", "unauthorized", "authorizing", "no permissions"}:
            rows.append((parts[0], parts[1], parts[2] if len(parts) > 2 else ""))
    return rows


def parse_mdns_services(output: str) -> list[tuple[str, str, str]]:
    """Return (service type, endpoint, original line) from `adb mdns services`."""
    found: list[tuple[str, str, str]] = []
    for raw in output.splitlines():
        line = raw.strip()
        if not line or line.startswith("List of discovered services"):
            continue
        service_match = re.search(r"(_adb(?:-tls-(?:connect|pairing))?\._tcp\.)", line)
        if not service_match:
            continue
        endpoint = None
        for token in reversed(line.split()):
            candidate = token.strip("[]")
            if ":" in candidate:
                host, sep, port_text = candidate.rpartition(":")
                if sep and port_text.isdigit() and host:
                    endpoint = f"{host}:{port_text}"
                    break
        if endpoint:
            found.append((service_match.group(1), endpoint, line))
    return found


def parse_music_volume(output: str) -> tuple[int, int] | None:
    """Read Android's STREAM_MUSIC max/current values from `dumpsys audio`."""
    match = re.search(
        r"STREAM_MUSIC[\s\S]{0,500}?Min:\s*(\d+)\s*,?\s*Max:\s*(\d+)\s*,?\s*Current:\s*(\d+)",
        output,
    )
    if not match:
        return None
    maximum, current = int(match.group(2)), int(match.group(3))
    if maximum < 1:
        return None
    return maximum, min(max(current, 0), maximum)


def validate_endpoint(value: str) -> str:
    """Validate a single explicit ADB host:port; never accepts a scan/range."""
    value = value.strip()
    if value.startswith("["):
        close = value.find("]")
        if close < 0 or value[close + 1:close + 2] != ":":
            raise ValueError("Use IPv6 as [address]:port.")
        host, port_text = value[1:close], value[close + 2:]
        try:
            ipaddress.IPv6Address(host)
        except ValueError as exc:
            raise ValueError("Enter a valid IPv6 address.") from exc
    else:
        host, sep, port_text = value.rpartition(":")
        if not sep or not HOST_RE.fullmatch(host):
            raise ValueError("Enter one device address as IP:port or hostname:port.")
        # Reject network ranges and malformed dotted numeric addresses rather than
        # accidentally treating them as hostnames.
        if re.fullmatch(r"[0-9.-]+", host):
            try:
                ipaddress.IPv4Address(host)
            except ValueError as exc:
                raise ValueError("Enter one IPv4 address, not a range.") from exc
        if len(host.rstrip(".")) > 253 or any(not label or len(label) > 63 or label.startswith("-") or label.endswith("-") for label in host.rstrip(".").split(".")):
            raise ValueError("Enter a valid device hostname.")
    if not port_text.isdigit() or not 1 <= int(port_text) <= 65535:
        raise ValueError("The port must be between 1 and 65535.")
    return f"{host}:{int(port_text)}" if not value.startswith("[") else f"[{host}]:{int(port_text)}"


def bundled_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parents[1]


def locate_tool(name: str) -> str | None:
    executable = name + (".exe" if os.name == "nt" else "")
    for root in (bundled_root(), Path(sys.executable).resolve().parent):
        candidate = root / "tools" / "scrcpy" / executable
        if candidate.is_file():
            return str(candidate)
    return shutil.which(executable)


def run_command(args: Iterable[str], timeout: float = 20) -> subprocess.CompletedProcess[str]:
    kwargs: dict = {"capture_output": True, "text": True, "timeout": timeout, "check": False}
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.run(list(args), **kwargs)


