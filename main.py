from __future__ import annotations

import ctypes
import sys
import traceback
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

from floatlex.main_window import MainWindow, app_icon
from floatlex.storage import app_data_dir
from floatlex.system import SingleInstance
from floatlex.theme import stylesheet


def install_exception_logger() -> None:
    log_path = app_data_dir() / "error.log"

    def handle_exception(exc_type, exc_value, exc_traceback) -> None:
        message = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))
        try:
            with log_path.open("a", encoding="utf-8") as handle:
                handle.write(f"\n[{datetime.now():%Y-%m-%d %H:%M:%S}]\n{message}")
        except OSError:
            pass
        sys.__excepthook__(exc_type, exc_value, exc_traceback)

    sys.excepthook = handle_exception


def select_ui_font() -> QFont:
    families = set(QFontDatabase.families())
    for family in (
        "Segoe UI Variable Text",
        "Microsoft YaHei UI",
        "Segoe UI",
    ):
        if family in families:
            font = QFont(family)
            font.setPointSize(10)
            return font
    return QFont()


def main() -> int:
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("FloatLex.Desktop.1")
        except (AttributeError, OSError):
            pass

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("FloatLex")
    app.setApplicationDisplayName("浮词")
    app.setOrganizationName("FloatLex")
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    app.setFont(select_ui_font())
    app.setWindowIcon(app_icon())
    app.setStyleSheet(stylesheet())

    install_exception_logger()

    window: MainWindow | None = None

    def activate_window() -> None:
        if window is not None:
            window.show_docked(focus=True)

    singleton = SingleInstance("FloatLex.Desktop.SingleInstance.1", activate_window)
    if not singleton.start():
        return 0

    window = MainWindow()
    app._floatlex_window = window
    app._floatlex_singleton = singleton

    if "--start-hidden" in sys.argv:
        window.start_hidden()
    else:
        window.show_docked(focus=True)

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
