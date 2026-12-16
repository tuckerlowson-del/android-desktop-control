# Android Desktop Control

A lightweight Windows desktop helper for devices you own or have permission to control. This repository initially contained only a README; the supplied source ZIP was not available in the workspace, so this isolated branch is a fresh implementation from the written feature request rather than edits to that missing source.

## Included in this branch

- ADB USB/Wi-Fi device list and status refresh.
- Wireless debugging discovery through `adb mdns services`, explicit host/port connect, and Android pairing-code flow.
- Media-volume slider using Android's reported music-stream range where available.
- Opens the official scrcpy app for live viewing and control.
- Screen recording with scrcpy `--record` to a file path selected on the PC; video is written on the laptop, not the phone.
- A GitHub Actions Windows x64 build that tests helper logic, verifies the official scrcpy archive checksum, packages a portable app folder, and uploads a 14-day build artifact. It does not publish a GitHub Release.

## Important limits and safety

- This uses ADB's advertised mDNS services and the exact host/port entered by the user. It does not scan the entire LAN or guess arbitrary ports. For modern Android Wireless debugging, pair using the code shown on the phone, then connect to its separate connection port. Keep the phone on the same trusted Wi-Fi and accept its prompts.
- Screen capture/control requires the phone's normal Android consent and visible sharing indicators. This tool does not hide or bypass them.
- Recording is video-only and saved to the selected PC path. Close the scrcpy window normally to finalize the recording file.
- ADB volume control varies by Android build; actual device testing is still needed.
- The packaged build downloads scrcpy v5.1 from Genymobile's official release and verifies SHA-256 `c605b06a5875f54dcceecc499dcee0eca0e3102ecfacf738660c12dbcbdc78d4` before packaging.

## Build and test locally

```powershell
python -m unittest discover -s tests -v
python -m pip install pyinstaller==6.16.0
# Windows package build also needs the official scrcpy v5.1 Windows x64 files under tools/scrcpy/
pyinstaller --noconfirm --clean --onedir --windowed --name AndroidDesktopControl --add-data "tools;tools" src/android_desktop_control.py
```

Download the app from **Actions → Windows EXE → Artifacts** after a successful run. This repository does not yet have a verified device test or a release.
