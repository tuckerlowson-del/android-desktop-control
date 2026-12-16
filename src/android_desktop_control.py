from __future__ import annotations

import os
import tkinter as tk
from tkinter import ttk

try:
    from .app_ui import DesktopControlApp
except ImportError:
    from app_ui import DesktopControlApp


def main() -> None:
    root = tk.Tk()
    try:
        ttk.Style(root).theme_use("vista" if os.name == "nt" else "clam")
    except tk.TclError:
        pass
    DesktopControlApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
