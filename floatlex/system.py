from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from collections.abc import Callable
from ctypes import wintypes
from pathlib import Path

from PySide6.QtCore import QAbstractNativeEventFilter, QCoreApplication, QTimer
from PySide6.QtNetwork import QLocalServer, QLocalSocket

RUN_REGISTRY_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
STARTUP_VALUE_NAME = "FloatLex"
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312

HOTKEY_CANDIDATES = (
    ("Ctrl + Alt + Space", MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, 0x20),
    ("Ctrl + Alt + Q", MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, 0x51),
    ("Ctrl + Alt + F2", MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, 0x71),
    ("Ctrl + Shift + Space", MOD_CONTROL | MOD_SHIFT | MOD_NOREPEAT, 0x20),
)

SCREENSHOT_HOTKEY_CANDIDATES = (
    ("Ctrl + Alt + S", MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, 0x53),
    ("Ctrl + Alt + X", MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, 0x58),
    ("Ctrl + Alt + F3", MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, 0x72),
)


def _startup_command() -> str:
    if getattr(sys, "frozen", False):
        parts = [sys.executable, "--start-hidden"]
    else:
        python_exe = Path(sys.executable)
        pythonw = python_exe.with_name("pythonw.exe")
        executable = str(pythonw if pythonw.exists() else python_exe)
        parts = [executable, str(Path(sys.argv[0]).resolve()), "--start-hidden"]
    return subprocess.list2cmdline(parts)


def is_startup_enabled() -> bool:
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REGISTRY_KEY) as key:
            value, _ = winreg.QueryValueEx(key, STARTUP_VALUE_NAME)
            return bool(value)
    except (OSError, ImportError):
        return False


def set_startup_enabled(enabled: bool) -> tuple[bool, str]:
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            RUN_REGISTRY_KEY,
            0,
            winreg.KEY_SET_VALUE,
        ) as key:
            if enabled:
                winreg.SetValueEx(
                    key,
                    STARTUP_VALUE_NAME,
                    0,
                    winreg.REG_SZ,
                    _startup_command(),
                )
            else:
                try:
                    winreg.DeleteValue(key, STARTUP_VALUE_NAME)
                except FileNotFoundError:
                    pass
        return True, ""
    except (OSError, ImportError) as exc:
        return False, str(exc)


class NativeHotkey:
    def __init__(
        self,
        callback: Callable[[], None],
        candidates: tuple[tuple[str, int, int], ...] = HOTKEY_CANDIDATES,
        id_base: int = 0x464C,
    ) -> None:
        self._callback = callback
        self._candidates = candidates
        self._id_base = id_base
        self._registered = False
        self._event_filter: object | None = None
        self._user32 = None
        self._hotkey_id = 0
        self.shortcut_text = candidates[0][0]

    @property
    def registered(self) -> bool:
        return self._registered

    def register(self) -> bool:
        if sys.platform != "win32":
            return False
        try:
            user32 = ctypes.windll.user32
            self._user32 = user32
            for index, (label, modifiers, virtual_key) in enumerate(self._candidates):
                hotkey_id = self._id_base + index
                if user32.RegisterHotKey(None, hotkey_id, modifiers, virtual_key):
                    self._hotkey_id = hotkey_id
                    self.shortcut_text = label
                    self._registered = True
                    break
            if not self._registered:
                return False

            event_filter = _NativeEventFilter(self._callback, self._hotkey_id)
            self._event_filter = event_filter
            app = QCoreApplication.instance()
            if app is not None:
                app.installNativeEventFilter(event_filter)
            return True
        except (AttributeError, OSError):
            self._registered = False
            return False

    def unregister(self) -> None:
        if self._registered and self._user32 is not None and self._hotkey_id:
            try:
                self._user32.UnregisterHotKey(None, self._hotkey_id)
            except OSError:
                pass
        self._hotkey_id = 0
        self._registered = False


class _NativeEventFilter(QAbstractNativeEventFilter):
    def __init__(self, callback: Callable[[], None], hotkey_id: int) -> None:
        super().__init__()
        self._callback = callback
        self._hotkey_id = hotkey_id

    def nativeEventFilter(self, event_type, message):
        try:
            normalized = bytes(event_type)
        except (TypeError, ValueError):
            normalized = b""
        if normalized in (b"windows_generic_MSG", b"Windows_generic_MSG"):
            try:
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == WM_HOTKEY and msg.wParam == self._hotkey_id:
                    QTimer.singleShot(0, self._callback)
            except (ValueError, OSError, TypeError):
                pass
        return False, 0


class SingleInstance:
    def __init__(self, key: str, on_activate: Callable[[], None]) -> None:
        self._key = key
        self._on_activate = on_activate
        self._server: QLocalServer | None = None
        self._is_primary = False

    @property
    def is_primary(self) -> bool:
        return self._is_primary

    def start(self) -> bool:
        socket = QLocalSocket()
        socket.connectToServer(self._key)
        if socket.waitForConnected(250):
            socket.write(b"show")
            socket.waitForBytesWritten(250)
            socket.disconnectFromServer()
            return False

        QLocalServer.removeServer(self._key)
        server = QLocalServer()
        if not server.listen(self._key):
            self._is_primary = True
            return True
        server.newConnection.connect(self._handle_connection)
        self._server = server
        self._is_primary = True
        return True

    def _handle_connection(self) -> None:
        if self._server is None:
            return
        socket = self._server.nextPendingConnection()
        if socket is not None:
            socket.readyRead.connect(lambda s=socket: self._read_socket(s))
            QTimer.singleShot(0, self._on_activate)

    def _read_socket(self, socket: QLocalSocket) -> None:
        try:
            socket.readAll()
        except RuntimeError:
            pass


def open_data_directory(path: Path) -> None:
    try:
        os.startfile(str(path))
    except OSError:
        pass


def flash_window(window) -> None:
    if sys.platform != "win32":
        return
    try:
        hwnd = int(window.winId())
        ctypes.windll.user32.FlashWindow(hwnd, True)
    except (AttributeError, OSError, ValueError):
        pass
