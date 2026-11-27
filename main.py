"""Launch the Story Teller desktop application."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow


def main() -> int:
    """Create the Qt application and run the Story Teller main window."""
    app = QApplication(sys.argv)
    app.setOrganizationName("Story Teller")
    app.setApplicationName("Story Teller")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
