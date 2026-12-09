from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QPoint,
    QPropertyAnimation,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLayoutItem,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .theme import COLORS, make_icon


def clear_layout(layout: QLayout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.deleteLater()
        child_layout = item.layout()
        if child_layout is not None:
            clear_layout(child_layout)
            child_layout.deleteLater()


def make_label(
    text: str = "",
    object_name: str = "",
    *,
    wrap: bool = False,
    selectable: bool = False,
    alignment: Qt.AlignmentFlag | None = None,
) -> QLabel:
    label = QLabel(text)
    if object_name:
        label.setObjectName(object_name)
    label.setWordWrap(wrap)
    label.setTextInteractionFlags(
        Qt.TextInteractionFlag.TextSelectableByMouse
        if selectable
        else Qt.TextInteractionFlag.NoTextInteraction
    )
    if alignment is not None:
        label.setAlignment(alignment)
    label.setTextFormat(Qt.TextFormat.PlainText)
    return label


def make_divider() -> QFrame:
    divider = QFrame()
    divider.setObjectName("divider")
    divider.setFixedHeight(1)
    return divider


def icon_label(name: str, color: str = COLORS["muted"], size: int = 18) -> QLabel:
    label = QLabel()
    label.setPixmap(make_icon(name, color, size).pixmap(size, size))
    label.setFixedSize(size, size)
    return label


class IconButton(QPushButton):
    def __init__(
        self,
        icon_name: str,
        tooltip: str = "",
        *,
        size: int = 30,
        icon_size: int = 17,
        color: str = COLORS["text_soft"],
        checkable: bool = False,
        checked_icon: str | None = None,
        checked_color: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._icon_name = icon_name
        self._checked_icon = checked_icon or icon_name
        self._color = color
        self._checked_color = checked_color or COLORS["accent"]
        self._icon_size = icon_size
        self.setObjectName("iconButton")
        self.setFixedSize(size, size)
        self.setIconSize(QSize(icon_size, icon_size))
        self.setToolTip(tooltip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setCheckable(checkable)
        self._refresh_icon()
        if checkable:
            self.toggled.connect(self._refresh_icon)

    def _refresh_icon(self) -> None:
        name = self._checked_icon if self.isCheckable() and self.isChecked() else self._icon_name
        color = (
            self._checked_color
            if self.isCheckable() and self.isChecked()
            else self._color
        )
        self.setIcon(make_icon(name, color, self._icon_size))


class TextIconButton(QPushButton):
    def __init__(
        self,
        text: str,
        icon_name: str | None = None,
        *,
        object_name: str = "softButton",
        color: str = COLORS["accent"],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        self.setObjectName(object_name)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if icon_name:
            self.setIcon(make_icon(icon_name, color, 15))
            self.setIconSize(QSize(15, 15))


class SearchBox(QFrame):
    submitted = Signal(str)
    text_changed = Signal(str)
    escape_pressed = Signal()
    screenshot_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("searchBox")
        self.setFixedHeight(48)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 0, 8, 0)
        layout.setSpacing(8)

        self.search_icon = icon_label("search", COLORS["muted"], 18)
        layout.addWidget(self.search_icon)

        self.input = QLineEdit()
        self.input.setObjectName("searchInput")
        self.input.setPlaceholderText("输入英文单词或句子…")
        self.input.setClearButtonEnabled(False)
        self.input.setMaxLength(300)
        self.input.setMinimumWidth(60)
        self.input.textChanged.connect(self._on_text_changed)
        self.input.returnPressed.connect(self._submit)
        layout.addWidget(self.input, 1)

        self.clear_button = IconButton(
            "close",
            "清空",
            size=26,
            icon_size=13,
            color=COLORS["faint"],
        )
        self.clear_button.clicked.connect(self.clear)
        self.clear_button.hide()
        layout.addWidget(self.clear_button)

        self.screenshot_button = IconButton(
            "scan",
            "截图翻译",
            size=27,
            icon_size=16,
            color=COLORS["muted"],
        )
        self.screenshot_button.clicked.connect(self.screenshot_requested)
        layout.addWidget(self.screenshot_button)

        hint = make_label("↵", "faint")
        hint.setStyleSheet(
            f"color: {COLORS['faint']}; font-size: 14px; padding: 2px 5px;"
            f"background: {COLORS['surface']}; border-radius: 5px;"
        )
        hint.setToolTip("按 Enter 查询")
        layout.addWidget(hint)

        self.input.installEventFilter(self)

    def eventFilter(self, watched, event):
        from PySide6.QtCore import QEvent

        if watched is self.input:
            if event.type() == QEvent.Type.FocusIn:
                self.setProperty("active", True)
                self._repolish()
            elif event.type() == QEvent.Type.FocusOut:
                self.setProperty("active", False)
                self._repolish()
            elif event.type() == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Escape:
                self.escape_pressed.emit()
                return True
        return super().eventFilter(watched, event)

    def _repolish(self) -> None:
        self.style().unpolish(self)
        self.style().polish(self)

    def _on_text_changed(self, text: str) -> None:
        self.clear_button.setVisible(bool(text))
        self.text_changed.emit(text)

    def _submit(self) -> None:
        self.submitted.emit(self.input.text().strip())

    def text(self) -> str:
        return self.input.text()

    def set_text(self, text: str, focus: bool = False) -> None:
        self.input.setText(text)
        if focus:
            self.input.setFocus()
            self.input.selectAll()

    def clear(self) -> None:
        self.input.clear()
        self.input.setFocus()

    def set_screenshot_shortcut(self, shortcut: str) -> None:
        self.screenshot_button.setToolTip(f"截图翻译（{shortcut}）")


class ToggleSwitch(QAbstractButton):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(42, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._offset = 3.0
        self._animation = QPropertyAnimation(self, b"offset", self)
        self._animation.setDuration(155)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._animate)

    def _get_offset(self) -> float:
        return self._offset

    def _set_offset(self, value: float) -> None:
        self._offset = value
        self.update()

    offset = Property(float, _get_offset, _set_offset)

    def setChecked(self, checked: bool) -> None:
        super().setChecked(checked)
        if not self._animation.state():
            self._offset = 21.0 if checked else 3.0
            self.update()

    def _animate(self, checked: bool) -> None:
        self._animation.stop()
        self._animation.setStartValue(self._offset)
        self._animation.setEndValue(21.0 if checked else 3.0)
        self._animation.start()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(0.5, 1.5, self.width() - 1, self.height() - 3)
        if self.isChecked():
            gradient = QLinearGradient(rect.topLeft(), rect.topRight())
            gradient.setColorAt(0.0, QColor(COLORS["accent"]))
            gradient.setColorAt(1.0, QColor(COLORS["mint"]))
            painter.setBrush(gradient)
            painter.setPen(Qt.PenStyle.NoPen)
        else:
            painter.setBrush(QColor("#D9E0EA" if self.underMouse() else "#E3E8F0"))
            painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)

        knob_rect = QRectF(self._offset, 3.5, 18.0, 18.0)
        painter.setBrush(QColor("white"))
        painter.setPen(QPen(QColor(19, 32, 51, 20), 0.6))
        painter.drawEllipse(knob_rect)


class SegmentedControl(QFrame):
    changed = Signal(str)

    def __init__(
        self,
        options: Iterable[tuple[str, str]],
        current: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("segmented")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(1)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: dict[str, QPushButton] = {}
        for value, label in options:
            button = QPushButton(label)
            button.setObjectName("segment")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _checked=False, v=value: self.changed.emit(v))
            self._group.addButton(button)
            self._buttons[value] = button
            layout.addWidget(button)
        self.set_value(current)

    def set_value(self, value: str) -> None:
        button = self._buttons.get(value)
        if button is not None:
            button.setChecked(True)


class ClickableFrame(QFrame):
    clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class FlowLayout(QLayout):
    def __init__(
        self,
        parent: QWidget | None = None,
        margin: int = 0,
        horizontal_spacing: int = 7,
        vertical_spacing: int = 7,
    ) -> None:
        super().__init__(parent)
        self._items: list[QLayoutItem] = []
        self._hspace = horizontal_spacing
        self._vspace = vertical_spacing
        self.setContentsMargins(margin, margin, margin, margin)

    def addItem(self, item: QLayoutItem) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int) -> QLayoutItem | None:
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int) -> QLayoutItem | None:
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self) -> Qt.Orientation:
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._do_layout(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._do_layout(rect, False)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        margins = self.contentsMargins()
        size += QSize(margins.left() + margins.right(), margins.top() + margins.bottom())
        return size

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        margins = self.contentsMargins()
        effective = rect.adjusted(
            margins.left(), margins.top(), -margins.right(), -margins.bottom()
        )
        x = effective.x()
        y = effective.y()
        line_height = 0
        for item in self._items:
            widget = item.widget()
            if widget is not None and widget.isHidden():
                continue
            item_size = item.sizeHint()
            next_x = x + item_size.width() + self._hspace
            if next_x - self._hspace > effective.right() and line_height > 0:
                x = effective.x()
                y += line_height + self._vspace
                next_x = x + item_size.width() + self._hspace
                line_height = 0
            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), item_size))
            x = next_x
            line_height = max(line_height, item_size.height())
        return y + line_height - rect.y() + margins.bottom()


class Toast(QFrame):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("toast")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setVisible(False)
        self._label = make_label("", "toastText")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 8, 14, 8)
        layout.addWidget(self._label)
        self._opacity = QGraphicsOpacityEffect(self)
        self._opacity.setOpacity(0.0)
        self.setGraphicsEffect(self._opacity)
        self._fade = QPropertyAnimation(self._opacity, b"opacity", self)
        self._fade.setDuration(160)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide_animated)

    def show_message(self, text: str, duration: int = 1500) -> None:
        self._label.setText(text)
        self.adjustSize()
        parent = self.parentWidget()
        if parent is None:
            return
        self.move(max(12, (parent.width() - self.width()) // 2), parent.height() - 64)
        self.raise_()
        self.show()
        self._fade.stop()
        self._fade.setStartValue(self._opacity.opacity())
        self._fade.setEndValue(1.0)
        self._fade.start()
        self._timer.start(duration)

    def hide_animated(self) -> None:
        self._fade.stop()
        self._fade.setStartValue(self._opacity.opacity())
        self._fade.setEndValue(0.0)
        self._fade.finished.connect(self._after_hide)
        self._fade.start()

    def _after_hide(self) -> None:
        try:
            self._fade.finished.disconnect(self._after_hide)
        except (RuntimeError, TypeError):
            pass
        if self._opacity.opacity() <= 0.01:
            self.hide()


DAILY_WORDS = [
    {
        "word": "serendipity",
        "phonetic": "/ˌserənˈdɪpəti/",
        "meaning": "意外发现美好事物的运气，机缘巧合",
        "tag": "GRE",
    },
    {
        "word": "resilience",
        "phonetic": "/rɪˈzɪliəns/",
        "meaning": "韧性；从困境中恢复的能力",
        "tag": "CET6",
    },
    {
        "word": "ephemeral",
        "phonetic": "/ɪˈfemərəl/",
        "meaning": "短暂的；转瞬即逝的",
        "tag": "GRE",
    },
    {
        "word": "luminous",
        "phonetic": "/ˈluːmɪnəs/",
        "meaning": "发光的；明亮而柔和的",
        "tag": "TOEFL",
    },
    {
        "word": "solace",
        "phonetic": "/ˈsɒləs/",
        "meaning": "慰藉；在悲伤中带来的安慰",
        "tag": "CET6",
    },
    {
        "word": "ethereal",
        "phonetic": "/iˈθɪəriəl/",
        "meaning": "空灵的；轻盈脱俗的",
        "tag": "GRE",
    },
    {
        "word": "wanderlust",
        "phonetic": "/ˈwɒndəlʌst/",
        "meaning": "漫游癖；对远方的强烈向往",
        "tag": "旅行",
    },
]


class DailyWordCard(QFrame):
    open_word = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(198)
        self.word_data = DAILY_WORDS[datetime.now().timetuple().tm_yday % len(DAILY_WORDS)]
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 17)
        layout.setSpacing(5)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.addWidget(make_label("每日一词  ·  WORD OF THE DAY", "heroCaption"))
        top.addStretch(1)
        badge = make_label(self.word_data["tag"], "heroBadge")
        top.addWidget(badge)
        layout.addLayout(top)

        self.word_label = make_label(self.word_data["word"], "heroWord")
        layout.addWidget(self.word_label)
        self.phonetic_label = make_label(self.word_data["phonetic"], "heroMeaning")
        self.phonetic_label.setStyleSheet("color: #CFE6FF; font-size: 12px;")
        layout.addWidget(self.phonetic_label)
        self.meaning_label = make_label(self.word_data["meaning"], "heroMeaning", wrap=True)
        layout.addWidget(self.meaning_label)
        layout.addStretch(1)

        bottom = QHBoxLayout()
        bottom.setContentsMargins(0, 7, 0, 0)
        self.open_button = TextIconButton(
            "查看详解",
            "arrow_right",
            object_name="heroAction",
            color=COLORS["white"],
        )
        self.open_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_button.clicked.connect(lambda: self.open_word.emit(self.word_data["word"]))
        bottom.addWidget(self.open_button)
        bottom.addStretch(1)
        layout.addLayout(bottom)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
        gradient.setColorAt(0.0, QColor("#2D6FE8"))
        gradient.setColorAt(0.58, QColor("#3478F6"))
        gradient.setColorAt(1.0, QColor("#13BDA8"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawRoundedRect(rect, 18, 18)

        painter.save()
        painter.setOpacity(0.085)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("white"))
        painter.drawEllipse(QRectF(rect.right() - 105, rect.top() - 58, 184, 184))
        painter.drawEllipse(QRectF(rect.right() - 41, rect.bottom() - 55, 76, 76))
        painter.restore()

        painter.save()
        font = QFont("Georgia", 64, QFont.Weight.Bold)
        font.setItalic(True)
        painter.setFont(font)
        painter.setPen(QColor(255, 255, 255, 24))
        painter.drawText(
            QRectF(rect.right() - 128, rect.top() + 18, 110, 100),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop,
            "Aa",
        )
        painter.restore()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and not self.open_button.geometry().contains(
            event.position().toPoint()
        ):
            self.open_word.emit(self.word_data["word"])
        super().mouseReleaseEvent(event)


class RecentRow(ClickableFrame):
    def __init__(self, entry: dict, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.entry = entry
        self.setObjectName("listRow")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 8, 8)
        layout.setSpacing(10)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(1)
        word = str(entry.get("word") or entry.get("query") or "")
        summary = str(entry.get("translation") or "查看释义")
        text_layout.addWidget(make_label(word, "recentWord"))
        snippet = summary if len(summary) <= 46 else summary[:45] + "…"
        text_layout.addWidget(make_label(snippet, "faint"))
        layout.addLayout(text_layout, 1)
        layout.addWidget(icon_label("chevron_right", COLORS["faint"], 15))


class HomeView(QScrollArea):
    search_requested = Signal(str)
    library_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.shortcut_text = "Ctrl + Alt + Space"
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setObjectName("homeScroll")
        self._content = QWidget()
        self._content.setObjectName("scrollContent")
        self.setWidget(self._content)
        self._layout = QVBoxLayout(self._content)
        self._layout.setContentsMargins(18, 8, 14, 24)
        self._layout.setSpacing(13)
        self._build()

    def _build(self) -> None:
        clear_layout(self._layout)
        hour = datetime.now().hour
        if 5 <= hour < 11:
            greeting = "早上好，词汇探索者"
        elif 11 <= hour < 14:
            greeting = "中午好，词汇探索者"
        elif 14 <= hour < 18:
            greeting = "下午好，词汇探索者"
        else:
            greeting = "晚上好，词汇探索者"

        title = make_label(greeting, "pageGreeting")
        self._layout.addWidget(title)
        subtitle = make_label("贴边即用，让查词不再打断你的思路。", "pageSubtitle")
        self._layout.addWidget(subtitle)
        self._layout.addSpacing(2)

        hero = DailyWordCard()
        hero.open_word.connect(self.search_requested)
        self._layout.addWidget(hero)

        self._layout.addSpacing(1)
        self._layout.addWidget(make_label("灵感词库", "sectionTitle"))
        chips_host = QWidget()
        flow = FlowLayout(chips_host, horizontal_spacing=7, vertical_spacing=7)
        for word in ("resilient", "eloquent", "wanderlust", "ephemeral", "solace"):
            chip = QPushButton(word)
            chip.setObjectName("chip")
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            chip.clicked.connect(lambda _checked=False, w=word: self.search_requested.emit(w))
            flow.addWidget(chip)
        self._layout.addWidget(chips_host)

        tip_row = QHBoxLayout()
        tip_row.setContentsMargins(0, 4, 0, 0)
        tip_row.setSpacing(7)
        tip_row.addWidget(icon_label("keyboard", COLORS["faint"], 15))
        shortcut = make_label(self.shortcut_text, "shortcutHint")
        shortcut.setStyleSheet(
            f"color: {COLORS['text_soft']}; background: {COLORS['surface']};"
            f"border: 1px solid {COLORS['border']}; border-radius: 5px;"
            "padding: 3px 6px; font-size: 10px;"
        )
        tip_row.addWidget(shortcut)
        tip_row.addWidget(make_label("随时唤出，Esc 自动收起", "faint"))
        tip_row.addStretch(1)
        self._layout.addLayout(tip_row)

        guide = QFrame()
        guide.setObjectName("listCard")
        guide_layout = QVBoxLayout(guide)
        guide_layout.setContentsMargins(13, 4, 13, 4)
        guide_layout.setSpacing(0)
        tips = (
            ("search", "即输即查", "单词、短语或整句都可以直接查询"),
            ("scan", "截图翻译", "框选屏幕文字，离线识别后自动翻译"),
            ("pin", "固定窗口", "点击图钉，让释义一直留在屏幕边缘"),
            ("globe", "中英互译", "中文输入会自动翻译成英文"),
        )
        for index, (icon_name, title, caption) in enumerate(tips):
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(2, 8, 2, 8)
            row_layout.setSpacing(9)
            row_layout.addWidget(icon_label(icon_name, COLORS["accent"], 16))
            text = QVBoxLayout()
            text.setSpacing(1)
            text.addWidget(make_label(title, "settingsTitle"))
            text.addWidget(make_label(caption, "settingsCaption"))
            row_layout.addLayout(text, 1)
            guide_layout.addWidget(row)
            if index < len(tips) - 1:
                guide_layout.addWidget(make_divider())
        self._layout.addWidget(guide)

    def set_shortcut_text(self, text: str) -> None:
        self.shortcut_text = text
        self.set_recent([])

    def set_recent(self, history: list[dict]) -> None:
        self._build()
        if not history:
            self._layout.addStretch(1)
            return
        self._layout.addSpacing(2)
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.addWidget(make_label("最近查询", "sectionTitle"))
        header.addStretch(1)
        more = QPushButton("查看全部")
        more.setObjectName("textButton")
        more.setCursor(Qt.CursorShape.PointingHandCursor)
        more.clicked.connect(self.library_requested)
        header.addWidget(more)
        self._layout.addLayout(header)

        card = QFrame()
        card.setObjectName("listCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(4, 4, 4, 4)
        card_layout.setSpacing(0)
        for index, entry in enumerate(history[:3]):
            row = RecentRow(entry)
            query = str(entry.get("query") or entry.get("word") or "")
            row.clicked.connect(
                lambda q=query: self.search_requested.emit(q)
            )
            card_layout.addWidget(row)
            if index < min(2, len(history) - 1):
                line = make_divider()
                line.setContentsMargins(12, 0, 12, 0)
                card_layout.addWidget(line)
        self._layout.addWidget(card)
        self._layout.addStretch(1)


class SuggestionRow(ClickableFrame):
    def __init__(self, item: dict[str, str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.item = item
        self.setObjectName("listRow")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 9, 10, 9)
        layout.setSpacing(10)

        text = QVBoxLayout()
        text.setSpacing(1)
        text.addWidget(make_label(item.get("word", ""), "suggestWord"))
        explain = item.get("explain", "")
        if len(explain) > 58:
            explain = explain[:57] + "…"
        text.addWidget(make_label(explain or "点击查询释义", "faint"))
        layout.addLayout(text, 1)
        layout.addWidget(icon_label("arrow_right", COLORS["faint"], 15))


class SuggestionsView(QScrollArea):
    query_requested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._content = QWidget()
        self._content.setObjectName("scrollContent")
        self.setWidget(self._content)
        self._layout = QVBoxLayout(self._content)
        self._layout.setContentsMargins(18, 10, 14, 24)
        self._layout.setSpacing(12)
        self._query = ""

    def set_suggestions(self, query: str, suggestions: list[dict[str, str]]) -> None:
        self._query = query
        clear_layout(self._layout)
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.addWidget(make_label("猜你想查", "pageTitle"))
        header.addStretch(1)
        header.addWidget(make_label(f"{len(suggestions)} 个建议", "countBadge"))
        self._layout.addLayout(header)
        self._layout.addWidget(make_label(f"与「{query}」相关的词条", "pageSubtitle"))

        card = QFrame()
        card.setObjectName("suggestionView")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(4, 4, 4, 4)
        card_layout.setSpacing(0)
        if suggestions:
            for index, item in enumerate(suggestions):
                row = SuggestionRow(item)
                word = str(item.get("word") or "")
                row.clicked.connect(
                    lambda q=word: self.query_requested.emit(q)
                )
                card_layout.addWidget(row)
                if index < len(suggestions) - 1:
                    card_layout.addWidget(make_divider())
        else:
            empty = make_label("没有匹配的联想词，按 Enter 试试完整查询。", "muted", wrap=True)
            empty.setContentsMargins(16, 22, 16, 22)
            card_layout.addWidget(empty)
        self._layout.addWidget(card)
        self._layout.addStretch(1)
        self.verticalScrollBar().setValue(0)
