# Third-party components in Windows build artifacts

- **scrcpy and bundled ADB**: upstream Windows x64 release `v5.1`, downloaded only from the official Genymobile GitHub release URL and checked against the SHA-256 published in its official Windows documentation. scrcpy is Apache-2.0; the official archive's notices and license files are kept in the packaged `tools/scrcpy` directory. Project: https://github.com/Genymobile/scrcpy
- **Python runtime / PyInstaller**: the app is packaged with PyInstaller; see the PyInstaller license and notices shipped by the package/build environment. Project: https://github.com/pyinstaller/pyinstaller

This project is independent and is not affiliated with Google, Android, or Genymobile. The app runs ADB commands locally and uses scrcpy for screen viewing and recording.
