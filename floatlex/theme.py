from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)

COLORS = {
    "bg": "#F7F9FD",
    "panel": "#FFFFFF",
    "surface": "#F7F9FC",
    "surface_strong": "#F1F5FA",
    "text": "#172033",
    "text_soft": "#4E5A70",
    "muted": "#7C879B",
    "faint": "#A7B0C0",
    "border": "#E5EAF2",
    "border_strong": "#D8E0EC",
    "accent": "#3478F6",
    "accent_dark": "#2464D8",
    "mint": "#17C4A4",
    "accent_soft": "#EDF4FF",
    "mint_soft": "#EAFBF7",
    "gold": "#E6A83A",
    "gold_soft": "#FFF6E4",
    "danger": "#E66464",
    "danger_soft": "#FFF0F0",
    "white": "#FFFFFF",
}


def stylesheet() -> str:
    c = COLORS
    return f"""
    * {{
        outline: none;
    }}
    QWidget {{
        color: {c["text"]};
        font-family: "Segoe UI Variable Text", "Segoe UI", "Microsoft YaHei UI";
        font-size: 13px;
    }}
    QWidget#windowPanel, QWidget#page, QWidget#scrollContent {{
        background: transparent;
    }}
    QStackedWidget, QStackedWidget#pageStack {{
        background: transparent;
    }}
    QLabel {{
        background: transparent;
    }}
    QScrollArea {{
        border: none;
        background: transparent;
    }}
    QScrollArea > QWidget > QWidget {{
        background: transparent;
    }}
    QScrollBar:vertical {{
        width: 6px;
        background: transparent;
        margin: 2px 0 2px 0;
    }}
    QScrollBar::handle:vertical {{
        background: #D7DFEA;
        min-height: 34px;
        border-radius: 3px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: #C2CDDC;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        height: 0px;
        background: transparent;
    }}
    QPushButton {{
        border: none;
        background: transparent;
        color: {c["text"]};
    }}
    QPushButton#iconButton {{
        border-radius: 9px;
        padding: 0px;
    }}
    QPushButton#iconButton:hover {{
        background: #EEF3FA;
    }}
    QPushButton#iconButton:pressed {{
        background: #E3EBF6;
    }}
    QPushButton#iconButton:checked {{
        background: {c["accent_soft"]};
    }}
    QPushButton#iconButton:disabled {{
        background: transparent;
    }}
    QPushButton#primaryButton {{
        min-height: 38px;
        padding: 0 18px;
        border-radius: 12px;
        color: white;
        font-weight: 600;
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 {c["accent"]}, stop:1 {c["mint"]});
    }}
    QPushButton#primaryButton:hover {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 #2C6EE8, stop:1 #12B99B);
    }}
    QPushButton#primaryButton:pressed {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 #245DCA, stop:1 #0EA88E);
    }}
    QPushButton#softButton {{
        min-height: 32px;
        padding: 0 13px;
        border-radius: 10px;
        color: {c["accent"]};
        background: {c["accent_soft"]};
        font-weight: 600;
    }}
    QPushButton#softButton:hover {{
        background: #E3EEFF;
    }}
    QPushButton#softButton:pressed {{
        background: #D7E6FD;
    }}
    QPushButton#textButton {{
        color: {c["accent"]};
        padding: 4px 2px;
        font-weight: 600;
    }}
    QPushButton#textButton:hover {{
        color: {c["accent_dark"]};
    }}
    QPushButton#chip {{
        color: {c["text_soft"]};
        background: #F5F7FB;
        border: 1px solid {c["border"]};
        border-radius: 11px;
        padding: 5px 10px;
        font-size: 12px;
    }}
    QPushButton#chip:hover {{
        color: {c["accent"]};
        border-color: #C9DBFB;
        background: #F2F7FF;
    }}
    QPushButton#tag {{
        color: {c["accent"]};
        background: {c["accent_soft"]};
        border-radius: 7px;
        padding: 3px 8px;
        font-size: 10px;
        font-weight: 700;
    }}
    QPushButton#tagGold {{
        color: #A67416;
        background: {c["gold_soft"]};
        border-radius: 7px;
        padding: 3px 8px;
        font-size: 10px;
        font-weight: 700;
    }}
    QPushButton#tagMint {{
        color: #087D69;
        background: {c["mint_soft"]};
        border-radius: 7px;
        padding: 3px 8px;
        font-size: 10px;
        font-weight: 700;
    }}
    QPushButton#speakerButton {{
        color: {c["text_soft"]};
        background: #F5F8FC;
        border: 1px solid {c["border"]};
        border-radius: 10px;
        padding: 4px 8px;
        font-size: 11px;
        font-weight: 600;
    }}
    QPushButton#speakerButton:hover {{
        color: {c["accent"]};
        border-color: #CADBF7;
        background: #F0F6FF;
    }}
    QPushButton#navTab {{
        color: {c["muted"]};
        background: transparent;
        border-radius: 9px;
        padding: 6px 15px;
        font-weight: 600;
    }}
    QPushButton#navTab:hover {{
        color: {c["text"]};
        background: #F1F5FA;
    }}
    QPushButton#navTab:checked {{
        color: {c["text"]};
        background: white;
        border: 1px solid {c["border"]};
    }}
    QFrame#topBar {{
        background: transparent;
        border: none;
    }}
    QFrame#searchBox {{
        background: white;
        border: 1px solid #E1E7F0;
        border-radius: 15px;
    }}
    QFrame#searchBox[active="true"] {{
        border: 1px solid #AFC8F8;
        background: #FCFDFF;
    }}
    QLineEdit#searchInput {{
        border: none;
        background: transparent;
        selection-background-color: #CFE0FF;
        selection-color: {c["text"]};
        font-size: 14px;
    }}
    QLabel#brandName {{
        color: {c["text"]};
        font-family: "Microsoft YaHei UI", "Segoe UI";
        font-size: 16px;
        font-weight: 700;
    }}
    QLabel#brandCaption {{
        color: {c["faint"]};
        font-size: 9px;
        font-weight: 700;
    }}
    QLabel#pageGreeting {{
        color: {c["text"]};
        font-size: 21px;
        font-weight: 700;
    }}
    QLabel#pageTitle {{
        color: {c["text"]};
        font-size: 20px;
        font-weight: 700;
    }}
    QLabel#pageSubtitle {{
        color: {c["muted"]};
        font-size: 11px;
    }}
    QLabel#recentWord, QLabel#suggestWord {{
        color: {c["text"]};
        font-size: 13px;
        font-weight: 600;
    }}
    QLabel#statusText {{
        color: {c["muted"]};
        font-size: 10px;
    }}
    QLabel#eyebrow {{
        color: {c["faint"]};
        font-size: 9px;
        font-weight: 700;
    }}
    QLabel#wordTitle {{
        color: {c["text"]};
        font-family: "Georgia";
        font-size: 34px;
        font-weight: 700;
    }}
    QLabel#phonetic {{
        color: {c["muted"]};
        font-family: "Segoe UI";
        font-size: 12px;
    }}
    QLabel#primaryTranslation {{
        color: {c["text"]};
        font-size: 17px;
        font-weight: 600;
    }}
    QLabel#translationBig {{
        color: {c["text"]};
        font-size: 20px;
        font-weight: 600;
    }}
    QLabel#sectionTitle {{
        color: {c["muted"]};
        font-size: 10px;
        font-weight: 700;
    }}
    QLabel#bodyText {{
        color: {c["text_soft"]};
        font-size: 13px;
    }}
    QLabel#definition {{
        color: {c["text"]};
        font-size: 13px;
    }}
    QLabel#exampleEn {{
        color: {c["text"]};
        font-family: "Segoe UI";
        font-size: 13px;
    }}
    QLabel#exampleZh {{
        color: {c["muted"]};
        font-size: 12px;
    }}
    QLabel#muted {{
        color: {c["muted"]};
        font-size: 12px;
    }}
    QLabel#faint {{
        color: {c["faint"]};
        font-size: 11px;
    }}
    QLabel#countBadge {{
        color: {c["accent"]};
        background: {c["accent_soft"]};
        border-radius: 7px;
        padding: 2px 7px;
        font-size: 10px;
        font-weight: 700;
    }}
    QFrame#resultHeader {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
            stop:0 #F2F7FF, stop:0.62 #F8FBFF, stop:1 #EFFCF9);
        border: 1px solid #E1EAF8;
        border-radius: 16px;
    }}
    QFrame#translationCard {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
            stop:0 #F0F6FF, stop:1 #EEFCF8);
        border: 1px solid #DDE9F8;
        border-radius: 16px;
    }}
    QFrame#screenshotHeader {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
            stop:0 #10243E, stop:0.55 #174A70, stop:1 #0C766F);
        border: 1px solid #285875;
        border-radius: 16px;
    }}
    QLabel#screenshotEyebrow {{
        color: #98DDF2;
        font-size: 9px;
        font-weight: 700;
    }}
    QLabel#screenshotTitle {{
        color: white;
        font-size: 20px;
        font-weight: 700;
    }}
    QLabel#screenshotSubtitle {{
        color: #C7E1EE;
        font-size: 11px;
    }}
    QLabel#screenshotBadge {{
        color: #B8F3E8;
        background: rgba(92, 224, 205, 30);
        border: 1px solid rgba(132, 241, 225, 60);
        border-radius: 7px;
        padding: 2px 7px;
        font-size: 8px;
        font-weight: 700;
    }}
    QFrame#ocrCard {{
        background: white;
        border: 1px solid {c["border"]};
        border-radius: 14px;
    }}
    QLabel#ocrConfidence {{
        color: #087D69;
        background: {c["mint_soft"]};
        border-radius: 6px;
        padding: 2px 6px;
        font-size: 9px;
        font-weight: 700;
    }}
    QFrame#homeHero {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
            stop:0 #2E6FE9, stop:0.56 #3478F6, stop:1 #13BFA9);
        border-radius: 18px;
    }}
    QFrame#exampleCard {{
        background: #F8FAFD;
        border: 1px solid #E9EDF4;
        border-radius: 12px;
    }}
    QFrame#emptyCard, QFrame#settingsCard, QFrame#listCard {{
        background: white;
        border: 1px solid {c["border"]};
        border-radius: 14px;
    }}
    QFrame#suggestionView {{
        background: white;
        border: 1px solid {c["border"]};
        border-radius: 14px;
    }}
    QFrame#divider {{
        background: #E9EDF4;
        border: none;
    }}
    QLabel#heroWord {{
        color: white;
        font-family: "Georgia";
        font-size: 30px;
        font-weight: 700;
    }}
    QLabel#heroMeaning {{
        color: #E6F2FF;
        font-size: 12px;
    }}
    QLabel#heroCaption {{
        color: #D5E9FF;
        font-size: 9px;
        font-weight: 700;
    }}
    QLabel#heroBadge {{
        color: white;
        background: rgba(255, 255, 255, 34);
        border: 1px solid rgba(255, 255, 255, 48);
        border-radius: 8px;
        padding: 3px 8px;
        font-size: 10px;
    }}
    QPushButton#heroAction {{
        color: white;
        background: rgba(255, 255, 255, 28);
        border: 1px solid rgba(255, 255, 255, 52);
        border-radius: 9px;
        padding: 5px 11px;
        font-size: 11px;
        font-weight: 600;
    }}
    QPushButton#heroAction:hover {{
        background: rgba(255, 255, 255, 42);
    }}
    QLabel#posBadge {{
        color: {c["accent"]};
        background: {c["accent_soft"]};
        border-radius: 6px;
        padding: 2px 6px;
        font-size: 9px;
        font-weight: 700;
    }}
    QLabel#translationBlock {{
        color: {c["text"]};
        background: rgba(255, 255, 255, 165);
        border: 1px solid rgba(255, 255, 255, 200);
        border-radius: 11px;
        padding: 10px 12px;
        font-size: 15px;
        font-weight: 600;
    }}
    QLabel#sourceBadge {{
        color: {c["muted"]};
        background: #F4F7FB;
        border-radius: 6px;
        padding: 2px 7px;
        font-size: 9px;
    }}
    QFrame#toast {{
        background: rgba(20, 31, 48, 235);
        border-radius: 10px;
    }}
    QLabel#toastText {{
        color: white;
        font-size: 11px;
    }}
    QProgressBar#loadingBar {{
        min-height: 3px;
        max-height: 3px;
        border: none;
        border-radius: 1px;
        background: #E8EDF5;
    }}
    QProgressBar#loadingBar::chunk {{
        border-radius: 1px;
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 {c["accent"]}, stop:1 {c["mint"]});
    }}
    QPushButton#dangerText {{
        color: {c["danger"]};
        padding: 4px 3px;
        font-weight: 600;
        font-size: 11px;
    }}
    QPushButton#dangerText:hover {{
        color: #C94848;
    }}
    QLabel#keycap {{
        color: {c["text_soft"]};
        background: white;
        border: 1px solid {c["border_strong"]};
        border-bottom: 2px solid #CBD4E1;
        border-radius: 6px;
        padding: 4px 8px;
        font-size: 10px;
        font-weight: 700;
    }}
    QLabel#settingsTitle {{
        color: {c["text"]};
        font-size: 14px;
        font-weight: 600;
    }}
    QLabel#settingsCaption {{
        color: {c["muted"]};
        font-size: 11px;
    }}
    QLabel#dangerLabel {{
        color: {c["danger"]};
        font-size: 11px;
    }}
    QFrame#segmented {{
        background: #F1F4F9;
        border-radius: 10px;
    }}
    QPushButton#segment {{
        color: {c["muted"]};
        border-radius: 8px;
        padding: 5px 14px;
        font-size: 11px;
        font-weight: 600;
    }}
    QPushButton#segment:checked {{
        color: {c["text"]};
        background: white;
        border: 1px solid #E1E6EF;
    }}
    QFrame#listRow {{
        background: transparent;
        border-bottom: 1px solid #EDF1F6;
    }}
    QFrame#listRow:hover {{
        background: #F9FBFE;
    }}
    QToolTip {{
        color: {c["text"]};
        background: white;
        border: 1px solid {c["border"]};
        padding: 5px 8px;
        border-radius: 6px;
        font-size: 11px;
    }}
    QMessageBox {{
        background: {c["panel"]};
    }}
    QMessageBox QLabel {{
        color: {c["text"]};
        min-width: 260px;
    }}
    QMessageBox QPushButton {{
        background: {c["accent_soft"]};
        color: {c["accent"]};
        border-radius: 8px;
        min-width: 72px;
        min-height: 28px;
        padding: 0 12px;
    }}
    QMenu {{
        background: white;
        border: 1px solid {c["border"]};
        border-radius: 10px;
        padding: 5px;
    }}
    QMenu::item {{
        color: {c["text_soft"]};
        padding: 7px 28px 7px 11px;
        border-radius: 7px;
        font-size: 12px;
    }}
    QMenu::item:selected {{
        color: {c["accent"]};
        background: {c["accent_soft"]};
    }}
    QMenu::item:disabled {{
        color: {c["faint"]};
    }}
    QMenu::separator {{
        height: 1px;
        background: {c["border"]};
        margin: 4px 7px;
    }}
    QMenu::indicator {{
        width: 12px;
        height: 12px;
        margin-left: 6px;
    }}
    """


def _pen(color: str, width: float = 1.8) -> QPen:
    pen = QPen(QColor(color), width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def draw_icon(
    painter: QPainter,
    name: str,
    rect: QRectF,
    color: str = COLORS["muted"],
    stroke: float = 1.8,
) -> None:
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.translate(rect.left(), rect.top())
    scale = min(rect.width(), rect.height()) / 24.0
    painter.scale(scale, scale)
    pen = _pen(color, stroke)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    if name == "search":
        painter.drawEllipse(QPointF(10.4, 10.4), 5.5, 5.5)
        painter.drawLine(QPointF(14.5, 14.5), QPointF(20.0, 20.0))
    elif name == "scan":
        painter.drawLine(QPointF(4.0, 8.2), QPointF(4.0, 4.0))
        painter.drawLine(QPointF(4.0, 4.0), QPointF(8.2, 4.0))
        painter.drawLine(QPointF(15.8, 4.0), QPointF(20.0, 4.0))
        painter.drawLine(QPointF(20.0, 4.0), QPointF(20.0, 8.2))
        painter.drawLine(QPointF(20.0, 15.8), QPointF(20.0, 20.0))
        painter.drawLine(QPointF(20.0, 20.0), QPointF(15.8, 20.0))
        painter.drawLine(QPointF(8.2, 20.0), QPointF(4.0, 20.0))
        painter.drawLine(QPointF(4.0, 20.0), QPointF(4.0, 15.8))
        painter.drawLine(QPointF(7.0, 12.0), QPointF(17.0, 12.0))
    elif name == "close":
        painter.drawLine(QPointF(7.0, 7.0), QPointF(17.0, 17.0))
        painter.drawLine(QPointF(17.0, 7.0), QPointF(7.0, 17.0))
    elif name == "minimize":
        painter.drawLine(QPointF(6.0, 13.0), QPointF(18.0, 13.0))
    elif name == "sliders":
        for y in (6.5, 12.0, 17.5):
            painter.drawLine(QPointF(3.5, y), QPointF(20.5, y))
        knobs = ((8.0, 6.5), (15.0, 12.0), (10.5, 17.5))
        painter.setBrush(QColor(COLORS["panel"]))
        for x, y in knobs:
            painter.drawEllipse(QPointF(x, y), 2.1, 2.1)
    elif name == "gear":
        import math

        path = QPainterPath()
        for index in range(16):
            angle = math.radians(index * 22.5 - 90)
            radius = 8.1 if index % 2 == 0 else 6.1
            point = QPointF(12 + radius * math.cos(angle), 12 + radius * math.sin(angle))
            if index == 0:
                path.moveTo(point)
            else:
                path.lineTo(point)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawEllipse(QPointF(12.0, 12.0), 2.7, 2.7)
    elif name == "pin":
        path = QPainterPath()
        path.moveTo(8.2, 4.2)
        path.lineTo(15.8, 4.2)
        path.lineTo(14.3, 7.1)
        path.lineTo(14.3, 12.1)
        path.lineTo(9.7, 12.1)
        path.lineTo(9.7, 7.1)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(QPointF(12.0, 12.1), QPointF(12.0, 20.0))
    elif name == "pin_filled":
        path = QPainterPath()
        path.moveTo(8.2, 4.2)
        path.lineTo(15.8, 4.2)
        path.lineTo(14.3, 7.1)
        path.lineTo(14.3, 12.1)
        path.lineTo(9.7, 12.1)
        path.lineTo(9.7, 7.1)
        path.closeSubpath()
        painter.fillPath(path, QColor(color))
        painter.drawLine(QPointF(12.0, 12.1), QPointF(12.0, 20.0))
    elif name == "book":
        path = QPainterPath()
        path.moveTo(3.5, 5.4)
        path.cubicTo(7.0, 4.7, 9.6, 5.7, 12.0, 7.5)
        path.cubicTo(14.4, 5.7, 17.0, 4.7, 20.5, 5.4)
        path.lineTo(20.5, 18.3)
        path.cubicTo(17.0, 17.6, 14.4, 18.6, 12.0, 20.4)
        path.cubicTo(9.6, 18.6, 7.0, 17.6, 3.5, 18.3)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(QPointF(12.0, 7.6), QPointF(12.0, 20.2))
    elif name == "star":
        points = []
        for idx in range(10):
            angle = -90 + idx * 36
            radius = 8.1 if idx % 2 == 0 else 3.8
            import math

            rad = math.radians(angle)
            points.append(QPointF(12 + radius * math.cos(rad), 12 + radius * math.sin(rad)))
        painter.drawPolygon(QPolygonF(points))
    elif name == "star_filled":
        points = []
        for idx in range(10):
            angle = -90 + idx * 36
            radius = 8.1 if idx % 2 == 0 else 3.8
            import math

            rad = math.radians(angle)
            points.append(QPointF(12 + radius * math.cos(rad), 12 + radius * math.sin(rad)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color))
        painter.drawPolygon(QPolygonF(points))
    elif name == "clock":
        painter.drawEllipse(QPointF(12.0, 12.0), 8.0, 8.0)
        painter.drawLine(QPointF(12.0, 7.5), QPointF(12.0, 12.2))
        painter.drawLine(QPointF(12.0, 12.2), QPointF(15.3, 14.1))
    elif name == "speaker":
        path = QPainterPath()
        path.moveTo(3.5, 9.5)
        path.lineTo(7.2, 9.5)
        path.lineTo(11.5, 6.0)
        path.lineTo(11.5, 18.0)
        path.lineTo(7.2, 14.5)
        path.lineTo(3.5, 14.5)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawArc(QRectF(11.0, 7.2, 7.0, 9.6), -55 * 16, 110 * 16)
        painter.drawArc(QRectF(13.0, 4.8, 8.0, 14.4), -52 * 16, 104 * 16)
    elif name == "copy":
        painter.drawRoundedRect(QRectF(8.2, 8.2, 11.2, 11.2), 2.0, 2.0)
        path = QPainterPath()
        path.moveTo(15.8, 8.2)
        path.lineTo(15.8, 5.8)
        path.cubicTo(15.8, 4.8, 15.0, 4.0, 14.0, 4.0)
        path.lineTo(5.8, 4.0)
        path.cubicTo(4.8, 4.0, 4.0, 4.8, 4.0, 5.8)
        path.lineTo(4.0, 14.0)
        path.cubicTo(4.0, 15.0, 4.8, 15.8, 5.8, 15.8)
        path.lineTo(8.2, 15.8)
        painter.drawPath(path)
    elif name == "check":
        painter.drawLine(QPointF(5.0, 12.5), QPointF(9.6, 17.0))
        painter.drawLine(QPointF(9.6, 17.0), QPointF(19.0, 7.0))
    elif name == "trash":
        painter.drawRoundedRect(QRectF(6.5, 7.0, 11.0, 13.0), 2.0, 2.0)
        painter.drawLine(QPointF(4.5, 7.0), QPointF(19.5, 7.0))
        painter.drawLine(QPointF(9.0, 4.0), QPointF(15.0, 4.0))
        painter.drawLine(QPointF(10.0, 10.5), QPointF(10.0, 16.5))
        painter.drawLine(QPointF(14.0, 10.5), QPointF(14.0, 16.5))
    elif name == "back":
        painter.drawLine(QPointF(14.5, 5.5), QPointF(8.0, 12.0))
        painter.drawLine(QPointF(8.0, 12.0), QPointF(14.5, 18.5))
    elif name == "chevron_right":
        painter.drawLine(QPointF(9.5, 5.5), QPointF(16.0, 12.0))
        painter.drawLine(QPointF(16.0, 12.0), QPointF(9.5, 18.5))
    elif name == "arrow_right":
        painter.drawLine(QPointF(4.0, 12.0), QPointF(20.0, 12.0))
        painter.drawLine(QPointF(14.3, 6.3), QPointF(20.0, 12.0))
        painter.drawLine(QPointF(20.0, 12.0), QPointF(14.3, 17.7))
    elif name == "refresh":
        painter.drawArc(QRectF(4.0, 4.0, 16.0, 16.0), 35 * 16, 285 * 16)
        painter.drawLine(QPointF(16.8, 3.7), QPointF(19.8, 4.2))
        painter.drawLine(QPointF(19.8, 4.2), QPointF(19.3, 7.2))
    elif name == "globe":
        painter.drawEllipse(QPointF(12.0, 12.0), 8.2, 8.2)
        painter.drawEllipse(QPointF(12.0, 12.0), 3.8, 8.2)
        painter.drawLine(QPointF(3.8, 12.0), QPointF(20.2, 12.0))
    elif name == "keyboard":
        painter.drawRoundedRect(QRectF(3.0, 6.0, 18.0, 12.0), 2.5, 2.5)
        for x in (6.2, 9.3, 12.4, 15.5, 18.0):
            painter.drawPoint(QPointF(x, 9.5))
        painter.drawLine(QPointF(7.0, 14.5), QPointF(17.0, 14.5))
    elif name == "sparkle":
        painter.drawLine(QPointF(12.0, 3.5), QPointF(12.0, 8.5))
        painter.drawLine(QPointF(12.0, 15.5), QPointF(12.0, 20.5))
        painter.drawLine(QPointF(3.5, 12.0), QPointF(8.5, 12.0))
        painter.drawLine(QPointF(15.5, 12.0), QPointF(20.5, 12.0))
        painter.drawLine(QPointF(6.2, 6.2), QPointF(9.1, 9.1))
        painter.drawLine(QPointF(14.9, 14.9), QPointF(17.8, 17.8))
        painter.drawLine(QPointF(17.8, 6.2), QPointF(14.9, 9.1))
        painter.drawLine(QPointF(9.1, 14.9), QPointF(6.2, 17.8))
    elif name == "plus":
        painter.drawLine(QPointF(12.0, 5.0), QPointF(12.0, 19.0))
        painter.drawLine(QPointF(5.0, 12.0), QPointF(19.0, 12.0))
    elif name == "external":
        painter.drawRoundedRect(QRectF(4.0, 7.5, 12.0, 12.5), 2.0, 2.0)
        painter.drawLine(QPointF(11.0, 4.0), QPointF(20.0, 4.0))
        painter.drawLine(QPointF(20.0, 4.0), QPointF(20.0, 13.0))
        painter.drawLine(QPointF(20.0, 4.0), QPointF(10.0, 14.0))
    else:
        painter.drawEllipse(QPointF(12.0, 12.0), 4.0, 4.0)
    painter.restore()


def make_icon(name: str, color: str = COLORS["muted"], size: int = 20) -> QIcon:
    pixel_size = size * 2
    pixmap = QPixmap(pixel_size, pixel_size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    draw_icon(painter, name, QRectF(0, 0, pixel_size, pixel_size), color, 1.75)
    painter.end()
    return QIcon(pixmap)


def draw_logo(painter: QPainter, rect: QRectF) -> None:
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    radius = rect.width() * 0.28
    gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
    gradient.setColorAt(0.0, QColor("#2E72ED"))
    gradient.setColorAt(0.55, QColor("#3478F6"))
    gradient.setColorAt(1.0, QColor("#17C4A4"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(gradient)
    painter.drawRoundedRect(rect, radius, radius)

    inset = rect.width() * 0.22
    bubble = QRectF(
        rect.left() + inset,
        rect.top() + rect.height() * 0.22,
        rect.width() - inset * 2,
        rect.height() * 0.52,
    )
    painter.setBrush(QColor(255, 255, 255, 242))
    painter.drawRoundedRect(bubble, bubble.height() * 0.26, bubble.height() * 0.26)

    tail = QPainterPath()
    tail.moveTo(bubble.left() + bubble.width() * 0.25, bubble.bottom() - 1)
    tail.lineTo(bubble.left() + bubble.width() * 0.19, bubble.bottom() + rect.height() * 0.13)
    tail.lineTo(bubble.left() + bubble.width() * 0.48, bubble.bottom() - 1)
    tail.closeSubpath()
    painter.drawPath(tail)

    font = painter.font()
    font.setFamily("Georgia")
    font.setBold(True)
    font.setPixelSize(max(10, int(rect.width() * 0.35)))
    painter.setFont(font)
    painter.setPen(QColor("#2C6FE8"))
    painter.drawText(bubble, Qt.AlignmentFlag.AlignCenter, "F")
    painter.restore()


def logo_pixmap(size: int = 64) -> QPixmap:
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    draw_logo(painter, QRectF(0, 0, size * 2, size * 2))
    painter.end()
    return pixmap
