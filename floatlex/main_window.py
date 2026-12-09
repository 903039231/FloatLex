from __future__ import annotations

import sys
import time
from pathlib import Path
from urllib.parse import quote_plus

from PySide6.QtCore import (
    QEasingCurve,
    QPoint,
    QPropertyAnimation,
    QRect,
    QSize,
    Qt,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QColor,
    QCursor,
    QGuiApplication,
    QIcon,
    QImage,
    QKeyEvent,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QMenu,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

try:
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
except ImportError:  # pragma: no cover - optional at runtime
    QAudioOutput = None
    QMediaPlayer = None

from .data import DictionaryService, LookupResult, TextTranslationService
from .ocr import OCRService, OCRText
from .screenshot import ScreenSelectionOverlay
from .storage import Store
from .system import (
    SCREENSHOT_HOTKEY_CANDIDATES,
    NativeHotkey,
    is_startup_enabled,
    open_data_directory,
    set_startup_enabled,
)
from .theme import COLORS, logo_pixmap
from .views import (
    LibraryView,
    ScreenshotTranslationView,
    SearchResultsView,
    SettingsView,
)
from .widgets import (
    HomeView,
    IconButton,
    SearchBox,
    SuggestionsView,
    Toast,
    make_label,
)

CARD_WIDTH = 430
CARD_HEIGHT = 720
HANDLE_WIDTH = 17
HANDLE_HEIGHT = 116
EDGE_HOVER_DELAY_MS = 60
EDGE_REVEAL_WIDTH = 96
SHOW_ANIMATION_MS = 150
HIDE_ANIMATION_MS = 170


def resource_path(relative: str) -> Path:
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    else:
        base = Path(__file__).resolve().parent.parent
    return base / relative


def app_icon() -> QIcon:
    icon_path = resource_path("assets/app_icon.png")
    if icon_path.exists():
        icon = QIcon(str(icon_path))
        if not icon.isNull():
            return icon
    return QIcon(logo_pixmap(64))


class WindowPanel(QWidget):
    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(0, 0, -1, -1)
        rounded = QPainterPath()
        rounded.addRoundedRect(rect, 22, 22)
        painter.setClipPath(rounded)

        background = QLinearGradient(rect.topLeft(), rect.bottomRight())
        background.setColorAt(0.0, QColor("#FCFDFF"))
        background.setColorAt(0.48, QColor("#F8FAFE"))
        background.setColorAt(1.0, QColor("#F5F9FF"))
        painter.fillRect(rect, background)

        blue_glow = QRadialGradient(rect.right() - 30, rect.top() + 10, 210)
        blue_glow.setColorAt(0.0, QColor(64, 132, 255, 20))
        blue_glow.setColorAt(1.0, QColor(64, 132, 255, 0))
        painter.fillRect(rect, blue_glow)

        mint_glow = QRadialGradient(rect.left() + 20, rect.bottom() - 20, 230)
        mint_glow.setColorAt(0.0, QColor(23, 196, 164, 13))
        mint_glow.setColorAt(1.0, QColor(23, 196, 164, 0))
        painter.fillRect(rect, mint_glow)

        painter.setClipping(False)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor("#DDE5F1"), 1.0))
        painter.drawPath(rounded)


class DragTopBar(QFrame):
    drag_started = Signal(QPoint)
    drag_moved = Signal(QPoint)
    drag_finished = Signal()
    double_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("topBar")
        self._dragging = False
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.drag_started.emit(event.globalPosition().toPoint())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._dragging:
            self.drag_moved.emit(event.globalPosition().toPoint())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            self.drag_finished.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.double_clicked.emit()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


class EdgeHandle(QWidget):
    hovered = Signal()
    clicked = Signal()

    def __init__(self) -> None:
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.NoDropShadowWindowHint,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(HANDLE_WIDTH, HANDLE_HEIGHT)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("展开浮词")
        self._side = "right"
        self._hover = False
        self._expand_timer = QTimer(self)
        self._expand_timer.setSingleShot(True)
        self._expand_timer.setInterval(EDGE_HOVER_DELAY_MS)
        self._expand_timer.timeout.connect(self._hover_expand)

    def set_side(self, side: str) -> None:
        self._side = side
        self.update()

    def enterEvent(self, event) -> None:
        self._hover = True
        self.update()
        self._expand_timer.start()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover = False
        self._expand_timer.stop()
        self.update()
        super().leaveEvent(event)

    def _hover_expand(self) -> None:
        if self.isVisible():
            self.hovered.emit()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._expand_timer.stop()
            self.clicked.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(0, 0, -1, -1)
        radius = 8
        gradient = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        top = "#4B89FF" if self._hover else "#3A7CF0"
        bottom = "#20C8AC" if self._hover else "#14B79D"
        gradient.setColorAt(0.0, QColor(top))
        gradient.setColorAt(1.0, QColor(bottom))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawRoundedRect(rect, radius, radius)

        painter.setPen(QPen(QColor(255, 255, 255, 235), 1.7))
        center_y = rect.center().y()
        if self._side == "right":
            x1, x2 = rect.right() - 7, rect.left() + 6
            painter.drawLine(x1, center_y - 4, x2, center_y)
            painter.drawLine(x2, center_y, x1, center_y + 4)
        else:
            x1, x2 = rect.left() + 6, rect.right() - 6
            painter.drawLine(x1, center_y - 4, x2, center_y)
            painter.drawLine(x2, center_y, x1, center_y + 4)


class MainWindow(QWidget):
    def __init__(self) -> None:
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("浮词 FloatLex")
        self.setWindowIcon(app_icon())
        self.setFixedSize(CARD_WIDTH, CARD_HEIGHT)

        self.store = Store()
        self.service = DictionaryService(self)
        self._quitting = False
        self._is_shown = False
        self._pinned = False
        self._dragging = False
        self._drag_offset = 0
        self._startup = is_startup_enabled()
        self._notified_hide = False
        self._awaiting_query: str | None = None
        self._lookup_in_progress = False
        self._auto_hide_armed = False
        self._outside_since: float | None = None
        self._last_page = "search"
        self._selection_overlay: ScreenSelectionOverlay | None = None
        self._capture_screen = None
        self._capture_pending = False
        self._screenshot_was_shown = False
        self._screenshot_request = 0
        self._screenshot_translation_request = 0
        self._screenshot_image = QImage()
        self._screenshot_text = ""
        self._screenshot_confidence = 0.0

        self._screen = QGuiApplication.primaryScreen()
        self._screen.availableGeometryChanged.connect(self._screen_geometry_changed)
        self._screen.geometryChanged.connect(self._screen_geometry_changed)

        self._suggest_timer = QTimer(self)
        self._suggest_timer.setSingleShot(True)
        self._suggest_timer.setInterval(330)
        self._suggest_timer.timeout.connect(self._request_suggestions)

        self._auto_hide_timer = QTimer(self)
        self._auto_hide_timer.setInterval(160)
        self._auto_hide_timer.timeout.connect(self._tick_auto_hide)

        self._hotkey = NativeHotkey(self.toggle_window)
        self._hotkey_active = self._hotkey.register()
        self._screenshot_hotkey = NativeHotkey(
            self.start_screenshot_translation,
            candidates=SCREENSHOT_HOTKEY_CANDIDATES,
            id_base=0x474C,
        )
        self._screenshot_hotkey_active = self._screenshot_hotkey.register()
        self._ocr_service = OCRService(self)
        self._screenshot_translator = TextTranslationService(self)

        self._build_window()
        self._build_tray()
        self._build_audio()
        self._connect_signals()
        self._position_for_dock()
        self._update_topbar_state()
        self.home_view.set_shortcut_text(self._hotkey.shortcut_text)
        self.home_view.set_recent(self.store.history)
        self.search_box.set_screenshot_shortcut(self._screenshot_hotkey.shortcut_text)
        self._auto_hide_timer.start()

    def _build_window(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.panel = WindowPanel()
        self.panel.setObjectName("windowPanel")
        root.addWidget(self.panel)

        panel_layout = QVBoxLayout(self.panel)
        panel_layout.setContentsMargins(0, 0, 0, 0)
        panel_layout.setSpacing(0)

        self.top_bar = self._build_top_bar()
        panel_layout.addWidget(self.top_bar)

        self.pages = QStackedWidget()
        self.pages.setObjectName("pageStack")
        panel_layout.addWidget(self.pages, 1)

        self.search_page = QWidget()
        self.search_page.setObjectName("page")
        search_layout = QVBoxLayout(self.search_page)
        search_layout.setContentsMargins(16, 0, 12, 0)
        search_layout.setSpacing(8)
        self.search_box = SearchBox()
        self.search_box.setToolTip("输入英文单词或句子，按 Enter 查询")
        search_layout.addWidget(self.search_box)

        self.search_stack = QStackedWidget()
        self.home_view = HomeView()
        self.results_view = SearchResultsView()
        self.suggestions_view = SuggestionsView()
        self.screenshot_view = ScreenshotTranslationView()
        self.search_stack.addWidget(self.home_view)
        self.search_stack.addWidget(self.results_view)
        self.search_stack.addWidget(self.suggestions_view)
        self.search_stack.addWidget(self.screenshot_view)
        search_layout.addWidget(self.search_stack, 1)
        self.pages.addWidget(self.search_page)

        self.library_view = LibraryView(self.store)
        self.pages.addWidget(self.library_view)
        self.settings_view = SettingsView(
            self.store,
            startup_active=self._startup,
            hotkey_active=self._hotkey_active,
            hotkey_text=self._hotkey.shortcut_text,
            screenshot_hotkey_active=self._screenshot_hotkey_active,
            screenshot_hotkey_text=self._screenshot_hotkey.shortcut_text,
        )
        self.pages.addWidget(self.settings_view)

        self.toast = Toast(self.panel)
        self._handle = EdgeHandle()

    def _build_top_bar(self) -> DragTopBar:
        bar = DragTopBar()
        bar.setFixedHeight(53)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(12, 6, 10, 4)
        layout.setSpacing(5)

        self.back_button = IconButton(
            "back",
            "返回查词",
            size=27,
            icon_size=15,
        )
        self.back_button.hide()
        layout.addWidget(self.back_button)

        logo_button = QPushButton()
        logo_button.setObjectName("iconButton")
        logo_button.setFixedSize(29, 29)
        logo_button.setIcon(QIcon(app_icon().pixmap(27, 27)))
        logo_button.setIconSize(QSize(27, 27))
        logo_button.setCursor(Qt.CursorShape.PointingHandCursor)
        logo_button.setToolTip("回到查词首页")
        logo_button.clicked.connect(self._go_home)
        layout.addWidget(logo_button)

        brand_layout = QVBoxLayout()
        brand_layout.setSpacing(0)
        brand_layout.setContentsMargins(1, 1, 5, 1)
        brand = make_label("浮词", "brandName")
        brand.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        brand_layout.addWidget(brand)
        caption = make_label("FLOATLEX", "brandCaption")
        caption.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        brand_layout.addWidget(caption)
        layout.addLayout(brand_layout)

        self.status_dot = make_label("●")
        self.status_dot.setStyleSheet(f"color: {COLORS['mint']}; font-size: 8px;")
        self.status_dot.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(self.status_dot)
        self.status_label = make_label("在线", "statusText")
        self.status_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(self.status_label)
        layout.addStretch(1)

        self.library_button = IconButton(
            "book",
            "打开词汇库",
            size=29,
            icon_size=17,
            checkable=True,
        )
        layout.addWidget(self.library_button)

        self.pin_button = IconButton(
            "pin",
            "固定窗口",
            size=29,
            icon_size=17,
            checkable=True,
            checked_icon="pin_filled",
        )
        layout.addWidget(self.pin_button)

        self.settings_button = IconButton(
            "gear",
            "设置",
            size=29,
            icon_size=18,
            checkable=True,
        )
        layout.addWidget(self.settings_button)

        self.close_button = IconButton(
            "close",
            "收起到屏幕边缘",
            size=29,
            icon_size=17,
        )
        layout.addWidget(self.close_button)

        bar.drag_started.connect(self._start_drag)
        bar.drag_moved.connect(self._drag_window)
        bar.drag_finished.connect(self._finish_drag)
        bar.double_clicked.connect(self._reset_vertical_position)
        return bar

    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(app_icon(), self)
        self.tray.setToolTip(f"浮词 FloatLex · {self._hotkey.shortcut_text} 唤起")
        self.tray_menu = QMenu()
        self.tray_toggle_action = QAction("贴边隐藏", self)
        self.tray_toggle_action.triggered.connect(self.toggle_window)
        self.tray_menu.addAction(self.tray_toggle_action)
        screenshot_action = QAction(
            f"截图翻译  ({self._screenshot_hotkey.shortcut_text})",
            self,
        )
        screenshot_action.triggered.connect(self.start_screenshot_translation)
        self.tray_menu.addAction(screenshot_action)
        clipboard_action = QAction("查询剪贴板内容", self)
        clipboard_action.triggered.connect(self.query_clipboard)
        self.tray_menu.addAction(clipboard_action)
        self.tray_menu.addSeparator()
        self.tray_pin_action = QAction("固定窗口", self)
        self.tray_pin_action.setCheckable(True)
        self.tray_pin_action.toggled.connect(self._set_pinned_from_tray)
        self.tray_menu.addAction(self.tray_pin_action)
        self.tray_startup_action = QAction("开机自动启动", self)
        self.tray_startup_action.setCheckable(True)
        self.tray_startup_action.setChecked(self._startup)
        self.tray_startup_action.toggled.connect(self._on_tray_startup_toggled)
        self.tray_menu.addAction(self.tray_startup_action)
        self.tray_menu.addSeparator()
        quit_action = QAction("退出浮词", self)
        quit_action.triggered.connect(self.quit_application)
        self.tray_menu.addAction(quit_action)
        self.tray.setContextMenu(self.tray_menu)
        self.tray.activated.connect(self._on_tray_activated)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()

    def _build_audio(self) -> None:
        self.player = None
        self.audio_output = None
        if QMediaPlayer is None or QAudioOutput is None:
            return
        self.player = QMediaPlayer(self)
        self.audio_output = QAudioOutput(self)
        self.audio_output.setVolume(0.85)
        self.player.setAudioOutput(self.audio_output)
        self.player.errorOccurred.connect(self._on_audio_error)

    def start_hidden(self) -> None:
        self._position_for_dock()
        self._is_shown = False
        self._position_handle()
        self._handle.show()
        self._handle.raise_()
        self._update_tray_action()

    def _connect_signals(self) -> None:
        self.search_box.text_changed.connect(self._on_search_text_changed)
        self.search_box.submitted.connect(self.search)
        self.search_box.escape_pressed.connect(self._on_escape)
        self.search_box.screenshot_requested.connect(self.start_screenshot_translation)
        self.service.lookup_ready.connect(self._on_lookup_ready)
        self.service.lookup_failed.connect(self._on_lookup_failed)
        self.service.suggestions_ready.connect(self._on_suggestions)
        self._ocr_service.recognized.connect(self._on_ocr_recognized)
        self._ocr_service.failed.connect(self._on_ocr_failed)
        self._screenshot_translator.translated.connect(self._on_screenshot_translated)
        self._screenshot_translator.failed.connect(self._on_screenshot_translation_failed)

        self.home_view.search_requested.connect(self.search)
        self.home_view.library_requested.connect(self.open_library)
        self.suggestions_view.query_requested.connect(self.search)
        self.results_view.favorite_requested.connect(self._toggle_favorite)
        self.results_view.copy_requested.connect(self.copy_text)
        self.results_view.speak_requested.connect(self._speak)
        self.results_view.query_requested.connect(self.search)
        self.results_view.refresh_requested.connect(self.search)
        self.results_view.back_requested.connect(self._go_home)
        self.screenshot_view.scan_requested.connect(self.start_screenshot_translation)
        self.screenshot_view.back_requested.connect(self._go_home)
        self.screenshot_view.copy_requested.connect(self.copy_text)
        self.library_view.query_requested.connect(self.search)
        self.library_view.remove_requested.connect(self._remove_library_item)

        self.library_button.clicked.connect(self.open_library)
        self.settings_button.clicked.connect(self.open_settings)
        self.pin_button.toggled.connect(self._set_pinned)
        self.close_button.clicked.connect(lambda: self.hide_to_edge(True))
        self.back_button.clicked.connect(self._go_back)

        self.settings_view.dock_side_changed.connect(self._change_dock_side)
        self.settings_view.auto_hide_changed.connect(self._change_auto_hide)
        self.settings_view.startup_changed.connect(self._change_startup)
        self.settings_view.clear_history_requested.connect(self._clear_history)
        self.settings_view.clear_favorites_requested.connect(self._clear_favorites)
        self.settings_view.open_data_requested.connect(
            lambda: open_data_directory(self.store.data_dir)
        )

        self._handle.hovered.connect(lambda: self.show_docked(focus=False, switch_to_search=False))
        self._handle.clicked.connect(lambda: self.show_docked(focus=True))

    def _screen_geometry_changed(self, *_args) -> None:
        if self._screen is None:
            return
        self._clamp_geometry()
        if self._is_shown and not self._dragging:
            self._apply_dock_position()
        if not self._is_shown:
            self._position_handle()

    def _available_rect(self) -> QRect:
        screen = self._screen or QGuiApplication.primaryScreen()
        return screen.availableGeometry()

    def _dock_x(self) -> int:
        available = self._available_rect()
        side = str(self.store.get_setting("dock_side", "right"))
        if side == "left":
            return available.left()
        return available.right() - self.width() + 1

    def _default_y(self) -> int:
        available = self._available_rect()
        y = available.top() + max(0, (available.height() - self.height()) // 2)
        return self._clamp_y(y)

    def _clamp_y(self, value: int) -> int:
        available = self._available_rect()
        minimum = available.top()
        maximum = max(minimum, available.bottom() - self.height() + 1)
        return max(minimum, min(maximum, value))

    def _clamp_geometry(self) -> None:
        available = self._available_rect()
        target_height = min(CARD_HEIGHT, max(560, available.height() - 24))
        if self.height() != target_height:
            self.setFixedHeight(target_height)
        stored_y = self.store.get_setting("dock_y", None)
        y = self._default_y() if stored_y is None else self._clamp_y(int(stored_y))
        self.move(self._dock_x(), y)

    def _position_for_dock(self) -> None:
        self._clamp_geometry()
        self.move(self._dock_x(), self.y())
        self._position_handle()

    def _apply_dock_position(self) -> None:
        self.move(self._dock_x(), self._clamp_y(self.y()))
        self._position_handle()

    def _position_handle(self) -> None:
        self._handle.set_side(str(self.store.get_setting("dock_side", "right")))
        available = self._available_rect()
        side = str(self.store.get_setting("dock_side", "right"))
        x = available.left() if side == "left" else available.right() - HANDLE_WIDTH + 1
        center_y = self.y() + self.height() // 2
        y = max(
            available.top() + 8,
            min(available.bottom() - HANDLE_HEIGHT - 8, center_y - HANDLE_HEIGHT // 2),
        )
        self._handle.move(x, y)

    def show_docked(
        self,
        focus: bool = True,
        switch_to_search: bool = True,
        animate: bool | None = None,
    ) -> None:
        if self._quitting:
            return
        if switch_to_search:
            self._go_home(restore_result=True)
        self._position_for_dock()
        self._handle.hide()
        self._is_shown = True
        self._auto_hide_armed = False
        self._outside_since = None
        self._update_tray_action()

        target = QPoint(self._dock_x(), self.y())
        available = self._available_rect()
        side = str(self.store.get_setting("dock_side", "right"))
        if side == "left":
            start = QPoint(available.left() - self.width() + EDGE_REVEAL_WIDTH, self.y())
        else:
            start = QPoint(available.right() - EDGE_REVEAL_WIDTH, self.y())

        should_animate = (
            bool(self.store.get_setting("animate", True)) if animate is None else animate
        )
        if not self.isVisible():
            self.move(start)
            self.show()
            self.raise_()
        if should_animate:
            self._animate_to(target, "show")
        else:
            self.move(target)
        if focus:
            self.raise_()
            self.activateWindow()
            QTimer.singleShot(80, self._focus_search)

    def hide_to_edge(self, notify: bool = False) -> None:
        if self._quitting or not self.isVisible():
            return
        self._is_shown = False
        self._auto_hide_armed = False
        self._outside_since = None
        available = self._available_rect()
        side = str(self.store.get_setting("dock_side", "right"))
        target_x = (
            available.left() - self.width() - 12
            if side == "left"
            else available.right() + 12
        )
        target = QPoint(target_x, self.y())
        self._position_handle()
        if bool(self.store.get_setting("animate", True)):
            self._animate_to(target, "hide")
        else:
            self.move(target)
            self._finish_hide()
        self._update_tray_action()
        if notify and not self._notified_hide and self.tray.isVisible():
            self.tray.showMessage(
                "浮词已贴边隐藏",
                f"将鼠标移到屏幕边缘，或按 {self._hotkey.shortcut_text} 随时唤回。",
                QSystemTrayIcon.MessageIcon.Information,
                2600,
            )
            self._notified_hide = True

    def _animate_to(self, target: QPoint, mode: str) -> None:
        previous = getattr(self, "_animation", None)
        if previous is not None:
            try:
                previous.stop()
                previous.deleteLater()
            except RuntimeError:
                pass
        self._animation = QPropertyAnimation(self, b"pos", self)
        self._animation.setDuration(
            SHOW_ANIMATION_MS if mode == "show" else HIDE_ANIMATION_MS
        )
        self._animation.setEasingCurve(
            QEasingCurve.Type.OutQuint if mode == "show" else QEasingCurve.Type.InCubic
        )
        self._animation.setStartValue(self.pos())
        self._animation.setEndValue(target)
        if mode == "hide":
            self._animation.finished.connect(self._finish_hide)
        else:
            self._animation.finished.connect(self._finish_show)
        self._animation.start()

    def _finish_show(self) -> None:
        self._position_handle()
        self.raise_()

    def _finish_hide(self) -> None:
        self.hide()
        if not self._quitting:
            self._position_handle()
            self._handle.show()
            self._handle.raise_()
        self._update_tray_action()

    def toggle_window(self) -> None:
        if self.isVisible() and self._is_shown:
            self.hide_to_edge()
        else:
            self.show_docked(focus=True)

    def _focus_search(self) -> None:
        if not self._is_shown:
            return
        self._show_search_page()
        self.search_box.input.setFocus()
        if self.search_box.text():
            self.search_box.input.selectAll()

    def _go_home(self, restore_result: bool = False) -> None:
        if self._screenshot_view_active():
            self._invalidate_screenshot_requests()
        self._show_search_page()
        if restore_result and self.results_view.current_result is not None:
            self.search_stack.setCurrentWidget(self.results_view)
        elif not self.search_box.text().strip():
            self.home_view.set_recent(self.store.history)
            self.home_view.verticalScrollBar().setValue(0)
            self.search_stack.setCurrentWidget(self.home_view)
        elif self.results_view.current_result is not None:
            self.search_stack.setCurrentWidget(self.results_view)
        else:
            self.search_stack.setCurrentWidget(self.home_view)
        self._last_page = "search"
        self._update_topbar_state()

    def _show_search_page(self) -> None:
        self.pages.setCurrentWidget(self.search_page)
        self._last_page = "search"
        self._update_topbar_state()

    def _go_back(self) -> None:
        self._show_search_page()
        if self.results_view.current_result is not None:
            self.search_stack.setCurrentWidget(self.results_view)
        else:
            self.home_view.set_recent(self.store.history)
            self.search_stack.setCurrentWidget(self.home_view)
        self.search_box.input.setFocus()

    def open_library(self) -> None:
        if self._screenshot_view_active():
            self._invalidate_screenshot_requests()
        self._suggest_timer.stop()
        self.library_view.refresh()
        self.settings_view.refresh_counts()
        self.pages.setCurrentWidget(self.library_view)
        self._last_page = "library"
        self._update_topbar_state()

    def open_settings(self) -> None:
        if self._screenshot_view_active():
            self._invalidate_screenshot_requests()
        self._suggest_timer.stop()
        self.settings_view.refresh_counts()
        actual_startup = is_startup_enabled()
        self._startup = actual_startup
        self.settings_view.set_startup_state(actual_startup)
        self.settings_view.set_dock_side(str(self.store.get_setting("dock_side", "right")))
        self.pages.setCurrentWidget(self.settings_view)
        self._last_page = "settings"
        self._update_topbar_state()

    def _update_topbar_state(self) -> None:
        current = self.pages.currentWidget()
        is_search = current is self.search_page
        self.back_button.setVisible(not is_search)
        self.library_button.setChecked(current is self.library_view)
        self.settings_button.setChecked(current is self.settings_view)
        self.status_dot.setVisible(is_search)
        self.status_label.setVisible(is_search)
        if is_search:
            self.library_button.setToolTip("打开词汇库")
            self.settings_button.setToolTip("设置")
        else:
            self.library_button.setToolTip("词汇库")
            self.settings_button.setToolTip("设置")

    def _update_tray_action(self) -> None:
        if hasattr(self, "tray_toggle_action"):
            self.tray_toggle_action.setText(
                "贴边隐藏" if self.isVisible() and self._is_shown else "显示浮词"
            )

    def _set_status(self, online: bool) -> None:
        self.status_dot.setStyleSheet(
            f"color: {COLORS['mint'] if online else COLORS['danger']}; font-size: 8px;"
        )
        self.status_label.setText("在线" if online else "网络异常")

    def _on_search_text_changed(self, text: str) -> None:
        if self.pages.currentWidget() is not self.search_page:
            return
        if text and self._screenshot_view_active():
            self._invalidate_screenshot_requests()
        if self._lookup_in_progress and text.strip().casefold() != (self._awaiting_query or ""):
            self._lookup_in_progress = False
            self._awaiting_query = None
        if not text.strip():
            self._suggest_timer.stop()
            self._awaiting_query = None
            self._lookup_in_progress = False
            self.search_stack.setCurrentWidget(self.home_view)
            self.home_view.set_recent(self.store.history)
            return
        if self._lookup_in_progress:
            return
        self._suggest_timer.start()

    def _request_suggestions(self) -> None:
        text = self.search_box.text().strip()
        if not text or self.pages.currentWidget() is not self.search_page:
            return
        self.service.suggest(text)

    def _on_suggestions(self, query: str, suggestions: list) -> None:
        if self.pages.currentWidget() is not self.search_page:
            return
        if self.search_box.text().strip().casefold() != query.casefold():
            return
        if self._lookup_in_progress:
            return
        self.suggestions_view.set_suggestions(query, suggestions)
        self.search_stack.setCurrentWidget(self.suggestions_view)

    def search(self, query: str) -> None:
        query = " ".join(query.split()).strip()
        if not query:
            return
        self._invalidate_screenshot_requests()
        self.search_box.set_text(query)
        self._suggest_timer.stop()
        self._show_search_page()
        self._lookup_in_progress = True
        self._awaiting_query = query.casefold()
        self.search_stack.setCurrentWidget(self.results_view)
        self.results_view.show_loading(query)
        self.service.lookup(query)

    def _on_lookup_ready(self, result: LookupResult) -> None:
        if self._awaiting_query is None:
            return
        if result.query.strip().casefold() != self._awaiting_query:
            return
        self._lookup_in_progress = False
        self._awaiting_query = None
        self.store.add_history(result)
        result.is_favorite = self.store.is_favorite(result.query)
        self.results_view.show_result(result, result.is_favorite)
        self.search_stack.setCurrentWidget(self.results_view)
        self.settings_view.refresh_counts()
        self._set_status(True)

    def _on_lookup_failed(self, message: str) -> None:
        if self._awaiting_query is None:
            return
        self._lookup_in_progress = False
        query = self._awaiting_query or self.search_box.text().strip()
        self._awaiting_query = None
        self.results_view.show_error(self.search_box.text().strip() or query, message)
        self.search_stack.setCurrentWidget(self.results_view)
        self._set_status(False)

    def _on_escape(self) -> None:
        if self._screenshot_view_active():
            self._go_home()
            return
        if self.search_stack.currentWidget() is self.suggestions_view:
            if self.results_view.current_result is not None:
                self.search_stack.setCurrentWidget(self.results_view)
            else:
                self.search_stack.setCurrentWidget(self.home_view)
            return
        if self.search_box.text():
            self.search_box.clear()
            return
        self.hide_to_edge()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape and self._screenshot_view_active():
            self._on_escape()
            event.accept()
            return
        super().keyPressEvent(event)

    def _toggle_favorite(self, result: LookupResult) -> None:
        active = self.store.toggle_favorite(result)
        result.is_favorite = active
        self.library_view.refresh()
        self.settings_view.refresh_counts()
        self.home_view.set_recent(self.store.history)
        self.toast.show_message("已加入生词本" if active else "已移出生词本")

    def copy_text(self, text: str, label: str = "内容") -> None:
        if not text:
            return
        QGuiApplication.clipboard().setText(text)
        self.toast.show_message(f"{label}已复制")

    def _speak(self, word: str, accent: str) -> None:
        if self.player is None:
            self.toast.show_message("当前环境无法播放发音")
            return
        dialect = "1" if accent == "uk" else "2"
        url = f"https://dict.youdao.com/dictvoice?audio={quote_plus(word)}&type={dialect}"
        self.player.stop()
        self.player.setSource(QUrl(url))
        self.player.play()
        self.toast.show_message("正在播放英式发音" if accent == "uk" else "正在播放美式发音")

    def _on_audio_error(self, *_args) -> None:
        self.toast.show_message("发音加载失败，请稍后重试")

    def query_clipboard(self) -> None:
        text = QGuiApplication.clipboard().text().strip()
        if not text:
            self.toast.show_message("剪贴板为空")
            return
        text = " ".join(text.split())
        if len(text) > 300:
            text = text[:300]
        self.show_docked(focus=True, switch_to_search=True)
        self.search(text)

    def start_screenshot_translation(self) -> None:
        if self._quitting or self._capture_pending or self._selection_overlay is not None:
            return
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        if screen is None:
            return
        self._capture_pending = True
        self._invalidate_screenshot_requests()
        self._capture_screen = screen
        self._screenshot_was_shown = bool(self.isVisible() and self._is_shown)
        if hasattr(self, "_animation"):
            self._animation.stop()
        self.hide()
        self._handle.hide()
        self._is_shown = False
        self._auto_hide_armed = False
        self._outside_since = None
        self._update_tray_action()
        QTimer.singleShot(140, self._capture_selected_screen)

    def _capture_selected_screen(self) -> None:
        screen = self._capture_screen
        if self._quitting:
            self._capture_pending = False
            return
        if screen is None:
            self._capture_pending = False
            self._restore_after_capture_cancel()
            self._show_capture_error("没有找到可截取的屏幕，请稍后重试。")
            return
        try:
            capture = screen.grabWindow(0)
        except (OSError, RuntimeError):
            self._capture_pending = False
            self._restore_after_capture_cancel()
            self._show_capture_error("无法截取屏幕，请检查显示器状态后重试。")
            return
        if capture.isNull():
            self._capture_pending = False
            self._restore_after_capture_cancel()
            self._show_capture_error("无法截取屏幕，请稍后重试。")
            return
        try:
            overlay = ScreenSelectionOverlay(screen, capture)
        except (OSError, RuntimeError):
            self._capture_pending = False
            self._restore_after_capture_cancel()
            self._show_capture_error("无法创建截图选区，请稍后重试。")
            return
        self._selection_overlay = overlay
        self._capture_pending = False
        overlay.selected.connect(self._on_screenshot_selected)
        overlay.cancelled.connect(self._on_screenshot_cancelled)
        overlay.destroyed.connect(
            lambda _obj=None, current=overlay: self._clear_selection_overlay(current)
        )
        overlay.start()

    def _clear_selection_overlay(self, overlay: ScreenSelectionOverlay) -> None:
        if self._selection_overlay is overlay:
            self._selection_overlay = None

    def _on_screenshot_cancelled(self) -> None:
        self._capture_pending = False
        self._restore_after_capture_cancel()

    def _restore_after_capture_cancel(self) -> None:
        if self._quitting:
            return
        self._capture_pending = False
        if self._screenshot_was_shown:
            self.show_docked(focus=True, switch_to_search=False)
            return
        self._position_handle()
        self._handle.show()
        self._handle.raise_()
        self._update_tray_action()

    def _show_capture_error(self, message: str) -> None:
        if self.isVisible():
            self.toast.show_message(message)
        elif self.tray.isVisible():
            self.tray.showMessage(
                "浮词截图翻译",
                message,
                QSystemTrayIcon.MessageIcon.Warning,
                3200,
            )

    def _on_screenshot_selected(self, image: QImage) -> None:
        self._capture_pending = False
        self._screenshot_image = image.copy()
        self._screenshot_text = ""
        self._screenshot_confidence = 0.0
        self._suggest_timer.stop()
        self._lookup_in_progress = False
        self._awaiting_query = None
        self._invalidate_screenshot_requests()
        self.search_box.blockSignals(True)
        self.search_box.set_text("")
        self.search_box.blockSignals(False)
        self._show_search_page()
        self.screenshot_view.show_ocr_loading(image)
        self.search_stack.setCurrentWidget(self.screenshot_view)
        self._update_topbar_state()
        self.show_docked(focus=False, switch_to_search=False)
        self.raise_()
        self.activateWindow()
        self._screenshot_request = self._ocr_service.request(image)

    def _on_ocr_recognized(self, request_id: int, result: OCRText) -> None:
        if request_id != self._screenshot_request:
            return
        text = result.text.strip()
        self._screenshot_text = text
        self._screenshot_confidence = result.confidence
        if not text:
            self.screenshot_view.show_error(
                self._screenshot_image,
                "没有识别到清晰文字。请放大文字，或重新框选更大的区域。",
            )
            return
        if len(text) > 2200:
            text = text[:2200].rsplit(" ", 1)[0].rstrip() + "…"
            self._screenshot_text = text
            self.toast.show_message("选中文字较多，已翻译前 2200 个字符")
        self.screenshot_view.show_translation_loading(
            self._screenshot_image,
            text,
        )
        self._screenshot_translation_request = self._screenshot_translator.translate(text)

    def _on_ocr_failed(self, request_id: int, message: str) -> None:
        if request_id != self._screenshot_request:
            return
        detail = f"本地文字识别失败：{message}"
        self.screenshot_view.show_error(self._screenshot_image, detail)

    def _on_screenshot_translated(
        self,
        request_id: int,
        translation: str,
        provider: str,
    ) -> None:
        if request_id != self._screenshot_translation_request:
            return
        self.screenshot_view.show_result(
            self._screenshot_image,
            self._screenshot_text,
            translation,
            provider,
            self._screenshot_confidence,
        )
        self._set_status(True)

    def _on_screenshot_translation_failed(self, request_id: int, message: str) -> None:
        if request_id != self._screenshot_translation_request:
            return
        self.screenshot_view.show_error(
            self._screenshot_image,
            message,
            self._screenshot_text,
        )
        self._set_status(False)

    def _screenshot_view_active(self) -> bool:
        return (
            self.pages.currentWidget() is self.search_page
            and self.search_stack.currentWidget() is self.screenshot_view
        )

    def _invalidate_screenshot_requests(self) -> None:
        self._screenshot_request = -1
        self._screenshot_translation_request = -1

    def _start_drag(self, global_pos: QPoint) -> None:
        self._dragging = True
        self._auto_hide_armed = False
        self._outside_since = None
        self._drag_offset = global_pos.y() - self.y()
        if hasattr(self, "_animation"):
            self._animation.stop()

    def _drag_window(self, global_pos: QPoint) -> None:
        if not self._dragging:
            return
        y = self._clamp_y(global_pos.y() - self._drag_offset)
        self.move(self._dock_x(), y)
        self._position_handle()

    def _finish_drag(self) -> None:
        self._dragging = False
        self.store.set_setting("dock_y", self.y())
        self._position_handle()

    def _reset_vertical_position(self) -> None:
        y = self._default_y()
        self.move(self._dock_x(), y)
        self.store.set_setting("dock_y", y)
        self._position_handle()
        self.toast.show_message("已重置窗口位置")

    def _set_pinned(self, pinned: bool) -> None:
        self._pinned = pinned
        if self.pin_button.isChecked() != pinned:
            self.pin_button.blockSignals(True)
            self.pin_button.setChecked(pinned)
            self.pin_button.blockSignals(False)
        if self.tray_pin_action.isChecked() != pinned:
            self.tray_pin_action.blockSignals(True)
            self.tray_pin_action.setChecked(pinned)
            self.tray_pin_action.blockSignals(False)
        self.toast.show_message("窗口已固定，不会自动隐藏" if pinned else "已取消固定")
        if pinned:
            self._auto_hide_armed = False
            self._outside_since = None

    def _set_pinned_from_tray(self, pinned: bool) -> None:
        self._set_pinned(pinned)

    def _change_dock_side(self, side: str) -> None:
        if side not in ("left", "right"):
            return
        self.store.set_setting("dock_side", side)
        self._apply_dock_position()
        self.toast.show_message("已贴靠在屏幕" + ("左侧" if side == "left" else "右侧"))

    def _change_auto_hide(self, enabled: bool) -> None:
        self.store.set_setting("auto_hide", enabled)
        if enabled:
            self._auto_hide_armed = True
        else:
            self._auto_hide_armed = False
            self._outside_since = None
        self.toast.show_message("已开启边缘自动隐藏" if enabled else "已关闭边缘自动隐藏")

    def _change_startup(self, enabled: bool) -> None:
        success, _error = set_startup_enabled(enabled)
        if success:
            self._startup = enabled
            self.store.set_setting("launch_at_startup", enabled)
            self.tray_startup_action.blockSignals(True)
            self.tray_startup_action.setChecked(enabled)
            self.tray_startup_action.blockSignals(False)
            self.toast.show_message("已开启开机启动" if enabled else "已关闭开机启动")
        else:
            self.settings_view.set_startup_state(not enabled)
            self.tray_startup_action.blockSignals(True)
            self.tray_startup_action.setChecked(not enabled)
            self.tray_startup_action.blockSignals(False)
            self.toast.show_message("开机启动设置失败")

    def _on_tray_startup_toggled(self, enabled: bool) -> None:
        success, _error = set_startup_enabled(enabled)
        if success:
            self._startup = enabled
            self.store.set_setting("launch_at_startup", enabled)
            self.settings_view.set_startup_state(enabled)
            self.toast.show_message("已开启开机启动" if enabled else "已关闭开机启动")
        else:
            self.tray_startup_action.blockSignals(True)
            self.tray_startup_action.setChecked(not enabled)
            self.tray_startup_action.blockSignals(False)

    def _confirm_clear(self, title: str, message: str) -> bool:
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setText(message)
        box.setIcon(QMessageBox.Icon.Question)
        confirm = box.addButton("清空", QMessageBox.ButtonRole.DestructiveRole)
        cancel = box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(cancel)
        box.exec()
        return box.clickedButton() is confirm

    def _clear_history(self) -> None:
        if not self._confirm_clear("清空查询历史", "本机保存的查询历史将被全部删除，且无法恢复。"):
            return
        self.store.clear_history()
        self.library_view.refresh()
        self.settings_view.refresh_counts()
        self.home_view.set_recent(self.store.history)
        self.toast.show_message("查询历史已清空")

    def _clear_favorites(self) -> None:
        if not self._confirm_clear("清空生词本", "所有收藏的单词都将被移除，且无法恢复。"):
            return
        self.store.clear_favorites()
        self.library_view.refresh()
        self.settings_view.refresh_counts()
        self.home_view.set_recent(self.store.history)
        self.toast.show_message("生词本已清空")

    def _remove_library_item(self, kind: str, query: str) -> None:
        if kind == "favorites":
            self.store.remove_favorite_item(query)
            self.toast.show_message("已从生词本移除")
        else:
            self.store.remove_history_item(query)
            self.toast.show_message("已删除这条历史")
        self.library_view.refresh()
        self.settings_view.refresh_counts()
        self.home_view.set_recent(self.store.history)

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.show_docked(focus=True)

    def _tick_auto_hide(self) -> None:
        if (
            not self.isVisible()
            or not self._is_shown
            or self._pinned
            or not bool(self.store.get_setting("auto_hide", True))
            or self.pages.currentWidget() is self.settings_view
            or self._screenshot_view_active()
            or self._dragging
        ):
            self._auto_hide_armed = False
            self._outside_since = None
            return
        if QApplication.activeModalWidget() is not None or QApplication.activePopupWidget() is not None:
            self._outside_since = None
            return
        cursor = QCursor.pos()
        inside = self.frameGeometry().contains(cursor)
        if inside:
            self._auto_hide_armed = True
            self._outside_since = None
            return
        if not self._auto_hide_armed:
            return
        if self._outside_since is None:
            self._outside_since = time.monotonic()
            return
        if time.monotonic() - self._outside_since >= 1.05:
            self.hide_to_edge()

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        if self._quitting or self._pinned:
            return
        if not bool(self.store.get_setting("auto_hide", True)):
            return
        QTimer.singleShot(650, self._maybe_hide_after_focus_loss)

    def _maybe_hide_after_focus_loss(self) -> None:
        if (
            not self.isVisible()
            or not self._is_shown
            or self._pinned
            or self._dragging
            or self.pages.currentWidget() is self.settings_view
            or self._screenshot_view_active()
        ):
            return
        if QApplication.activeModalWidget() is not None:
            return
        if QApplication.activePopupWidget() is not None:
            return
        active = QApplication.activeWindow()
        if active is self or (active is not None and active.window() is self):
            return
        self.hide_to_edge()

    def closeEvent(self, event) -> None:
        if self._quitting:
            event.accept()
            return
        event.ignore()
        self.hide_to_edge(True)

    def quit_application(self) -> None:
        self._quitting = True
        self._auto_hide_timer.stop()
        self._hotkey.unregister()
        self._screenshot_hotkey.unregister()
        self._ocr_service.shutdown()
        if self._selection_overlay is not None:
            self._selection_overlay.close()
            self._selection_overlay = None
        self.store.save()
        if self.player is not None:
            self.player.stop()
        self._handle.close()
        self.tray.hide()
        QApplication.quit()
