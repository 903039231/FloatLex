from __future__ import annotations

import math

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QImage,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QScreen,
)
from PySide6.QtWidgets import QWidget

from .theme import draw_icon


def crop_capture(
    capture: QPixmap,
    selection: QRect,
    logical_rect: QRect,
) -> QImage:
    image = capture.toImage()
    if logical_rect.width() <= 0 or logical_rect.height() <= 0:
        return QImage()
    scale_x = image.width() / logical_rect.width()
    scale_y = image.height() / logical_rect.height()
    left = max(0, math.floor(selection.left() * scale_x))
    top = max(0, math.floor(selection.top() * scale_y))
    right = min(image.width(), math.ceil((selection.right() + 1) * scale_x))
    bottom = min(image.height(), math.ceil((selection.bottom() + 1) * scale_y))
    if right <= left or bottom <= top:
        return QImage()
    return image.copy(QRect(left, top, right - left, bottom - top))


class ScreenSelectionOverlay(QWidget):
    selected = Signal(object)
    cancelled = Signal()

    def __init__(self, screen: QScreen, capture: QPixmap) -> None:
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.NoDropShadowWindowHint,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self._screen = screen
        self._capture = capture
        self._origin: QPoint | None = None
        self._current: QPoint | None = None
        self._dragging = False
        self._finished = False
        self._hint_font = QFont("Microsoft YaHei UI", 10)
        self._hint_font.setWeight(QFont.Weight.DemiBold)
        self._small_font = QFont("Microsoft YaHei UI", 8)
        self._size_font = QFont("Segoe UI", 9)
        self._size_font.setWeight(QFont.Weight.DemiBold)
        self.setGeometry(screen.geometry())

    def start(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus(Qt.FocusReason.ActiveWindowFocusReason)

    def _selection(self) -> QRect:
        if self._origin is None or self._current is None:
            return QRect()
        return QRect(self._origin, self._current).normalized().intersected(self.rect())

    def _cancel(self) -> None:
        if self._finished:
            return
        self._finished = True
        self.cancelled.emit()
        self.close()

    def _accept(self) -> None:
        selection = self._selection()
        if selection.width() < 18 or selection.height() < 12:
            self._origin = None
            self._current = None
            self._dragging = False
            self.update()
            return
        crop = crop_capture(self._capture, selection, self.rect())
        if crop.isNull():
            self._cancel()
            return
        self._finished = True
        self.selected.emit(crop)
        self.close()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self._cancel()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            point = event.position().toPoint()
            self._origin = point
            self._current = point
            self._dragging = True
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging:
            self._current = event.position().toPoint()
            self.update()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._current = event.position().toPoint()
            self._dragging = False
            self._accept()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self._cancel()
            return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self._selection().isValid():
            self._accept()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event) -> None:
        if not self._finished:
            self._finished = True
            self.cancelled.emit()
        super().closeEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.drawPixmap(self.rect(), self._capture)
        painter.fillRect(self.rect(), QColor(4, 12, 27, 150))

        selection = self._selection()
        if selection.isValid() and not selection.isEmpty():
            painter.save()
            painter.setClipRect(selection)
            painter.drawPixmap(self.rect(), self._capture)
            painter.restore()

            border = QPainterPath()
            border.addRoundedRect(QRectF(selection).adjusted(1, 1, -1, -1), 3, 3)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor("#8EDCFF"), 3.0))
            painter.drawPath(border)
            painter.setPen(QPen(QColor("#FFFFFF"), 1.0))
            painter.drawPath(border)
            self._draw_corners(painter, selection)
            self._draw_size_badge(painter, selection)
        elif not self._dragging:
            center = self.rect().center()
            painter.setPen(QPen(QColor(255, 255, 255, 155), 1.0))
            painter.drawLine(center.x() - 12, center.y(), center.x() + 12, center.y())
            painter.drawLine(center.x(), center.y() - 12, center.x(), center.y() + 12)

        self._draw_hint(painter)

    def _draw_corners(self, painter: QPainter, rect: QRect) -> None:
        length = 10
        offset = 2
        painter.setPen(QPen(QColor("#FFFFFF"), 3.0))
        for x, y, dx, dy in (
            (rect.left() + offset, rect.top() + offset, 1, 1),
            (rect.right() - offset, rect.top() + offset, -1, 1),
            (rect.left() + offset, rect.bottom() - offset, 1, -1),
            (rect.right() - offset, rect.bottom() - offset, -1, -1),
        ):
            painter.drawLine(x, y, x + dx * length, y)
            painter.drawLine(x, y, x, y + dy * length)

    def _draw_size_badge(self, painter: QPainter, selection: QRect) -> None:
        text = f"{selection.width()} × {selection.height()}"
        painter.setFont(self._size_font)
        width = painter.fontMetrics().horizontalAdvance(text) + 18
        top = selection.top() - 30 if selection.top() > 40 else selection.top() + 9
        rect = QRectF(selection.left(), top, width, 23)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(8, 20, 38, 225))
        painter.drawRoundedRect(rect, 7, 7)
        painter.setPen(QColor("#DDF7FF"))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)

    def _draw_hint(self, painter: QPainter) -> None:
        text = "拖动框选要翻译的区域"
        subtitle = "松开鼠标开始识别  ·  Esc 取消"
        painter.setFont(self._hint_font)
        title_width = painter.fontMetrics().horizontalAdvance(text)
        painter.setFont(self._small_font)
        subtitle_width = painter.fontMetrics().horizontalAdvance(subtitle)
        width = max(title_width + 78, subtitle_width + 42, 360)
        rect = QRectF((self.width() - width) / 2, 28, width, 65)
        path = QPainterPath()
        path.addRoundedRect(rect, 16, 16)
        painter.fillPath(path, QColor(8, 20, 38, 236))
        painter.setPen(QPen(QColor(122, 216, 255, 80), 1))
        painter.drawPath(path)
        draw_icon(
            painter,
            "scan",
            QRectF(rect.left() + 17, rect.top() + 20, 24, 24),
            "#79DDF7",
            1.8,
        )
        painter.setFont(self._hint_font)
        painter.setPen(QColor("#F5FCFF"))
        painter.drawText(
            QRectF(rect.left() + 52, rect.top() + 11, rect.width() - 66, 24),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            text,
        )
        painter.setFont(self._small_font)
        painter.setPen(QColor(177, 207, 225, 210))
        painter.drawText(
            QRectF(rect.left() + 52, rect.top() + 34, rect.width() - 66, 20),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            subtitle,
        )

        if not self._dragging:
            badge = QRectF(rect.left(), rect.bottom() + 9, rect.width(), 22)
            painter.setPen(QColor(198, 224, 238, 165))
            painter.drawText(
                badge,
                Qt.AlignmentFlag.AlignCenter,
                "支持英文、中文与中英混排",
            )
