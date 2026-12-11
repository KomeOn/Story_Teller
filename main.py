"""Launch the Story Teller desktop application."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow


def main() -> int:
    """Create the Qt application and run the Story Teller main window."""
    app = QApplication(sys.argv)
    app.setOrganizationName("Story Teller")
    app.setApplicationName("Story Teller")
    resource_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    logo_path = resource_root / "assets" / "story-teller-logo.png"
    if logo_path.is_file():
        app.setWindowIcon(QIcon(str(logo_path)))
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
