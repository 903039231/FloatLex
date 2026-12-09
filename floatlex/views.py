from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .data import LookupResult
from .storage import Store
from .theme import COLORS, make_icon
from .widgets import (
    ClickableFrame,
    IconButton,
    SegmentedControl,
    TextIconButton,
    ToggleSwitch,
    clear_layout,
    icon_label,
    make_divider,
    make_label,
)


def _icon_bubble(name: str, color: str = COLORS["accent"], size: int = 46) -> QFrame:
    bubble = QFrame()
    bubble.setFixedSize(size, size)
    bubble.setStyleSheet(
        f"QFrame {{ background: {COLORS['accent_soft']}; border-radius: {size // 2}px; }}"
    )
    layout = QHBoxLayout(bubble)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(icon_label(name, color, max(18, size // 2)), 0, Qt.AlignmentFlag.AlignCenter)
    return bubble


def _bullet_line(text: str, index: int | None = None) -> QWidget:
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    if index is None:
        dot = make_label("•", "definition")
        dot.setStyleSheet(f"color: {COLORS['accent']}; font-size: 16px;")
    else:
        dot = make_label(f"{index:02d}", "faint")
        dot.setStyleSheet(f"color: {COLORS['faint']}; font-size: 9px; font-weight: 700;")
        dot.setFixedWidth(16)
    dot.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
    layout.addWidget(dot, 0, Qt.AlignmentFlag.AlignTop)
    body = make_label(text, "definition", wrap=True, selectable=True)
    body.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    layout.addWidget(body, 1)
    return row


def _section_heading(text: str, trailing: QWidget | None = None) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setContentsMargins(0, 2, 0, 0)
    row.addWidget(make_label(text, "sectionTitle"))
    row.addStretch(1)
    if trailing is not None:
        row.addWidget(trailing)
    return row


class SearchResultsView(QScrollArea):
    favorite_requested = Signal(object)
    copy_requested = Signal(str, str)
    speak_requested = Signal(str, str)
    query_requested = Signal(str)
    refresh_requested = Signal(str)
    back_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._content = QWidget()
        self._content.setObjectName("scrollContent")
        self.setWidget(self._content)
        self._layout = QVBoxLayout(self._content)
        self._layout.setContentsMargins(18, 8, 14, 24)
        self._layout.setSpacing(12)
        self.current_result: LookupResult | None = None

    def _start_page(self) -> None:
        clear_layout(self._layout)
        self._content.adjustSize()
        self.verticalScrollBar().setValue(0)

    def show_loading(self, query: str) -> None:
        self.current_result = None
        self._start_page()
        header = QFrame()
        header.setObjectName("resultHeader")
        layout = QVBoxLayout(header)
        layout.setContentsMargins(18, 17, 18, 17)
        layout.setSpacing(9)
        layout.addWidget(make_label("LOOKING UP  ·  正在查询", "eyebrow"))
        word = make_label(query, "wordTitle", wrap=True)
        layout.addWidget(word)
        subtitle = make_label("正在连接在线词典与翻译服务…", "muted")
        layout.addWidget(subtitle)
        progress = QProgressBar()
        progress.setObjectName("loadingBar")
        progress.setRange(0, 0)
        progress.setTextVisible(False)
        layout.addWidget(progress)
        self._layout.addWidget(header)
        self._layout.addSpacing(28)
        self._layout.addStretch(1)

    def show_error(self, query: str, message: str) -> None:
        self.current_result = None
        self._start_page()
        card = QFrame()
        card.setObjectName("emptyCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(24, 30, 24, 28)
        layout.setSpacing(11)
        layout.addWidget(_icon_bubble("search"), 0, Qt.AlignmentFlag.AlignHCenter)
        title = make_label("没有找到结果", "pageTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        query_label = make_label(f"“{query}”", "primaryTranslation", wrap=True)
        query_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(query_label)
        message_label = make_label(message, "muted", wrap=True)
        message_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(message_label)
        layout.addSpacing(4)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        retry = QPushButton("重新查询")
        retry.setObjectName("primaryButton")
        retry.setCursor(Qt.CursorShape.PointingHandCursor)
        retry.clicked.connect(lambda: self.refresh_requested.emit(query))
        buttons.addWidget(retry)
        back = QPushButton("回到首页")
        back.setObjectName("softButton")
        back.setCursor(Qt.CursorShape.PointingHandCursor)
        back.clicked.connect(self.back_requested)
        buttons.addWidget(back)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        self._layout.addWidget(card)
        self._layout.addStretch(1)

    def show_result(self, result: LookupResult, is_favorite: bool = False) -> None:
        result.is_favorite = is_favorite
        self.current_result = result
        self._start_page()
        if result.kind == "translation":
            self._build_translation(result)
        else:
            self._build_word(result)
        self._layout.addStretch(1)

    def _build_word(self, result: LookupResult) -> None:
        header = QFrame()
        header.setObjectName("resultHeader")
        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(18, 14, 16, 16)
        header_layout.setSpacing(7)

        top = QHBoxLayout()
        top.setSpacing(6)
        top.addWidget(make_label("ENGLISH DICTIONARY  ·  英汉双解", "eyebrow"))
        for exam in result.exams[:2]:
            top.addWidget(self._small_tag(exam))
        top.addStretch(1)
        copy_button = IconButton(
            "copy",
            "复制释义",
            size=27,
            icon_size=15,
            color=COLORS["muted"],
        )
        copy_button.clicked.connect(lambda: self.copy_requested.emit(result.summary, "释义"))
        top.addWidget(copy_button)
        favorite = IconButton(
            "star",
            "加入生词本" if not result.is_favorite else "移出生词本",
            size=27,
            icon_size=16,
            checkable=True,
            checked_icon="star_filled",
            checked_color=COLORS["gold"],
            color=COLORS["muted"],
        )
        favorite.setChecked(result.is_favorite)
        favorite.toggled.connect(lambda _checked: self.favorite_requested.emit(result))
        top.addWidget(favorite)
        header_layout.addLayout(top)

        word_row = QHBoxLayout()
        word_row.setContentsMargins(0, 1, 0, 0)
        word_row.addWidget(make_label(result.word, "wordTitle", wrap=True), 1)
        header_layout.addLayout(word_row)

        phonetic_parts = []
        if result.phonetic_us:
            phonetic_parts.append(f"US  /{result.phonetic_us.strip('/')}/")
        if result.phonetic_uk:
            phonetic_parts.append(f"UK  /{result.phonetic_uk.strip('/')}/")
        if phonetic_parts:
            phonetic_row = QHBoxLayout()
            phonetic_row.setSpacing(6)
            us_button = TextIconButton("US", "speaker", object_name="speakerButton")
            us_button.clicked.connect(
                lambda: self.speak_requested.emit(result.word, "us")
            )
            phonetic_row.addWidget(us_button)
            uk_button = TextIconButton("UK", "speaker", object_name="speakerButton")
            uk_button.clicked.connect(
                lambda: self.speak_requested.emit(result.word, "uk")
            )
            phonetic_row.addWidget(uk_button)
            phonetic = make_label("    ".join(phonetic_parts), "phonetic", wrap=True)
            phonetic_row.addWidget(phonetic, 1)
            header_layout.addLayout(phonetic_row)
        elif result.related:
            header_layout.addWidget(make_label("点击相关词汇继续探索", "faint"))

        translation_text = result.translation or result.summary or "暂无中文释义"
        translation = make_label(translation_text, "translationBlock", wrap=True, selectable=True)
        translation.setContentsMargins(12, 9, 12, 9)
        header_layout.addWidget(translation)

        if result.forms:
            forms_text = "   ·   ".join(f"{name} {value}" for name, value in result.forms[:6])
            header_layout.addWidget(make_label(f"变形  {forms_text}", "faint", wrap=True))

        self._layout.addWidget(header)

        if len(result.chinese_defs) > 1:
            self._layout.addLayout(
                _section_heading("中文释义", self._count_label(len(result.chinese_defs)))
            )
            defs_box = QWidget()
            defs_layout = QVBoxLayout(defs_box)
            defs_layout.setContentsMargins(2, 0, 0, 0)
            defs_layout.setSpacing(8)
            for definition in result.chinese_defs[:8]:
                defs_layout.addWidget(_bullet_line(definition))
            if len(result.chinese_defs) > 8:
                more = make_label(
                    f"另有 {len(result.chinese_defs) - 8} 条释义未展开",
                    "faint",
                )
                more.setContentsMargins(24, 0, 0, 0)
                defs_layout.addWidget(more)
            self._layout.addWidget(defs_box)

        if result.english_defs:
            self._layout.addLayout(_section_heading("英文释义", self._count_label(len(result.english_defs))))
            defs_box = QWidget()
            defs_layout = QVBoxLayout(defs_box)
            defs_layout.setContentsMargins(0, 0, 0, 0)
            defs_layout.setSpacing(9)
            for definition in result.english_defs[:4]:
                row = QHBoxLayout()
                row.setSpacing(8)
                if definition.pos:
                    pos = make_label(definition.pos, "posBadge")
                    pos.setAlignment(Qt.AlignmentFlag.AlignTop)
                    row.addWidget(pos, 0, Qt.AlignmentFlag.AlignTop)
                body = make_label(definition.text, "definition", wrap=True, selectable=True)
                row.addWidget(body, 1)
                defs_layout.addLayout(row)
            self._layout.addWidget(defs_box)

        if result.examples:
            self._layout.addLayout(_section_heading("例句", self._count_label(len(result.examples))))
            for example in result.examples[:2]:
                self._layout.addWidget(self._example_card(example.en, example.zh))

        if result.related:
            self._layout.addLayout(_section_heading("相关词汇"))
            related_host = QWidget()
            related_row = QHBoxLayout(related_host)
            related_row.setContentsMargins(0, 0, 0, 0)
            related_row.setSpacing(7)
            for index, related in enumerate(result.related[:4]):
                button = QPushButton(related.word)
                button.setObjectName("chip")
                button.setCursor(Qt.CursorShape.PointingHandCursor)
                button.setToolTip(related.translation)
                button.clicked.connect(
                    lambda _checked=False, word=related.word: self.query_requested.emit(word)
                )
                related_row.addWidget(button)
            related_row.addStretch(1)
            self._layout.addWidget(related_host)

        self._layout.addSpacing(3)
        self._layout.addWidget(self._source_row(result))

    def _example_card(self, english: str, chinese: str) -> QFrame:
        card = QFrame()
        card.setObjectName("exampleCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(13, 10, 10, 11)
        layout.setSpacing(5)
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.addWidget(make_label("EXAMPLE", "eyebrow"))
        top.addStretch(1)
        copy_button = IconButton(
            "copy",
            "复制例句",
            size=24,
            icon_size=14,
            color=COLORS["faint"],
        )
        copy_button.clicked.connect(lambda: self.copy_requested.emit(english, "例句"))
        top.addWidget(copy_button)
        layout.addLayout(top)
        en = make_label(english, "exampleEn", wrap=True, selectable=True)
        layout.addWidget(en)
        if chinese:
            zh = make_label(chinese, "exampleZh", wrap=True, selectable=True)
            layout.addWidget(zh)
        return card

    def _build_translation(self, result: LookupResult) -> None:
        card = QFrame()
        card.setObjectName("translationCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 15, 16, 17)
        layout.setSpacing(10)

        top = QHBoxLayout()
        eyebrow = (
            "DICTIONARY FALLBACK  ·  词典未收录"
            if result.fallback_from_dictionary
            else "AUTO TRANSLATION  ·  智能翻译"
        )
        top.addWidget(make_label(eyebrow, "eyebrow"))
        top.addStretch(1)
        favorite = IconButton(
            "star",
            "加入生词本" if not result.is_favorite else "移出生词本",
            size=27,
            icon_size=16,
            checkable=True,
            checked_icon="star_filled",
            checked_color=COLORS["gold"],
            color=COLORS["muted"],
        )
        favorite.setChecked(result.is_favorite)
        favorite.toggled.connect(lambda _checked: self.favorite_requested.emit(result))
        top.addWidget(favorite)
        copy_button = IconButton(
            "copy",
            "复制译文",
            size=27,
            icon_size=15,
            color=COLORS["muted"],
        )
        copy_button.clicked.connect(lambda: self.copy_requested.emit(result.translation, "译文"))
        top.addWidget(copy_button)
        layout.addLayout(top)

        if result.fallback_from_dictionary:
            note = QFrame()
            note_layout = QHBoxLayout(note)
            note_layout.setContentsMargins(10, 7, 10, 7)
            note_layout.setSpacing(7)
            note_layout.addWidget(icon_label("sparkle", COLORS["gold"], 14))
            note_layout.addWidget(
                make_label(
                    "未在词典中收录该词，以下为机器翻译结果，仅供理解参考。",
                    "faint",
                    wrap=True,
                ),
                1,
            )
            note.setStyleSheet(
                f"QFrame {{ background: {COLORS['gold_soft']}; border-radius: 8px; }}"
            )
            layout.addWidget(note)

        source_caption = make_label("原文", "eyebrow")
        layout.addWidget(source_caption)
        original = make_label(result.query, "bodyText", wrap=True, selectable=True)
        original.setContentsMargins(10, 8, 10, 8)
        original.setStyleSheet(
            f"color: {COLORS['text_soft']}; background: rgba(255,255,255,150);"
            "border-radius: 8px; font-size: 12px;"
        )
        layout.addWidget(original)
        layout.addWidget(make_divider())
        layout.addWidget(make_label("译文", "eyebrow"))
        translated = make_label(result.translation, "translationBig", wrap=True, selectable=True)
        layout.addWidget(translated)

        footer = QHBoxLayout()
        footer.addWidget(icon_label("globe", COLORS["faint"], 14))
        source = " · ".join(result.sources) if result.sources else "在线翻译"
        footer.addWidget(make_label(source, "faint"))
        footer.addStretch(1)
        direction = "ZH → EN" if any("\u3400" <= char <= "\u9fff" for char in result.query) else "EN → 中"
        footer.addWidget(make_label(direction, "sourceBadge"))
        layout.addLayout(footer)
        self._layout.addWidget(card)

        if not result.fallback_from_dictionary:
            tip = QFrame()
            tip_layout = QHBoxLayout(tip)
            tip_layout.setContentsMargins(12, 8, 12, 8)
            tip_layout.setSpacing(7)
            tip_layout.addWidget(icon_label("sparkle", COLORS["accent"], 15))
            tip_layout.addWidget(
                make_label("翻译服务为在线回退方案；单词查询会优先展示权威词典释义。", "faint", wrap=True),
                1,
            )
            tip.setStyleSheet(
                f"QFrame {{ background: {COLORS['accent_soft']}; border-radius: 10px; }}"
            )
            self._layout.addWidget(tip)

    def _source_row(self, result: LookupResult) -> QWidget:
        host = QWidget()
        row = QHBoxLayout(host)
        row.setContentsMargins(1, 0, 1, 0)
        row.setSpacing(6)
        row.addWidget(icon_label("globe", COLORS["faint"], 14))
        source = "来源  " + (" · ".join(result.sources) if result.sources else "在线词典")
        row.addWidget(make_label(source, "faint", wrap=False))
        row.addStretch(1)
        refresh = IconButton(
            "refresh",
            "刷新结果",
            size=25,
            icon_size=14,
            color=COLORS["faint"],
        )
        refresh.clicked.connect(lambda: self.refresh_requested.emit(result.query))
        row.addWidget(refresh)
        return host

    @staticmethod
    def _small_tag(text: str) -> QLabel:
        label = make_label(text, "tag")
        label.setStyleSheet(
            f"color: {COLORS['accent']}; background: {COLORS['accent_soft']};"
            "border-radius: 6px; padding: 2px 6px; font-size: 9px; font-weight: 700;"
        )
        return label

    @staticmethod
    def _count_label(count: int) -> QLabel:
        return make_label(str(count), "countBadge")


class ScreenshotPreview(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._image = QImage()
        self.setMinimumHeight(104)
        self.setMaximumHeight(146)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_image(self, image: QImage) -> None:
        self._image = image
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(360, 122)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        clip = QPainterPath()
        clip.addRoundedRect(rect, 12, 12)
        painter.setClipPath(clip)
        painter.fillRect(rect, QColor("#0B1728"))
        if self._image.isNull():
            painter.setPen(QColor(162, 189, 208))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "截图预览")
        else:
            target = self._image.size().scaled(
                int(rect.width()) - 14,
                int(rect.height()) - 14,
                Qt.AspectRatioMode.KeepAspectRatio,
            )
            x = rect.left() + (rect.width() - target.width()) / 2
            y = rect.top() + (rect.height() - target.height()) / 2
            painter.drawImage(
                QRectF(x, y, target.width(), target.height()),
                self._image,
            )
        painter.setClipping(False)
        painter.setPen(QColor(91, 157, 201, 115))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(rect, 12, 12)


class ScreenshotTranslationView(QScrollArea):
    scan_requested = Signal()
    back_requested = Signal()
    copy_requested = Signal(str, str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._content = QWidget()
        self._content.setObjectName("scrollContent")
        self.setWidget(self._content)
        self._layout = QVBoxLayout(self._content)
        self._layout.setContentsMargins(18, 8, 14, 24)
        self._layout.setSpacing(11)
        self.current_image = QImage()
        self.current_text = ""
        self.current_translation = ""

    def _start_page(self) -> None:
        clear_layout(self._layout)
        self.verticalScrollBar().setValue(0)

    def _header(self, title: str, subtitle: str, eyebrow: str) -> None:
        header = QFrame()
        header.setObjectName("screenshotHeader")
        layout = QVBoxLayout(header)
        layout.setContentsMargins(17, 14, 16, 15)
        layout.setSpacing(5)
        top = QHBoxLayout()
        top.setSpacing(7)
        top.addWidget(icon_label("scan", "#75E2F2", 18))
        top.addWidget(make_label(eyebrow, "screenshotEyebrow"))
        top.addStretch(1)
        top.addWidget(make_label("OFFLINE OCR", "screenshotBadge"))
        layout.addLayout(top)
        layout.addWidget(make_label(title, "screenshotTitle", wrap=True))
        layout.addWidget(make_label(subtitle, "screenshotSubtitle", wrap=True))
        self._layout.addWidget(header)

    def _preview(self, image: QImage) -> None:
        self.current_image = image
        preview = ScreenshotPreview()
        preview.set_image(image)
        self._layout.addWidget(preview)

    def _progress(self, text: str) -> None:
        progress = QProgressBar()
        progress.setObjectName("loadingBar")
        progress.setRange(0, 0)
        progress.setTextVisible(False)
        self._layout.addWidget(progress)
        hint = make_label(text, "faint", wrap=True)
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._layout.addWidget(hint)
        cancel = QPushButton("取消并返回")
        cancel.setObjectName("softButton")
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.clicked.connect(self.back_requested)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(cancel)
        row.addStretch(1)
        self._layout.addLayout(row)

    def show_ocr_loading(self, image: QImage) -> None:
        self._start_page()
        self.current_text = ""
        self.current_translation = ""
        self._header(
            "正在识别截图文字",
            "框选区域已截取，离线 OCR 正在分析中。",
            "SCREENSHOT TRANSLATION · 截图翻译",
        )
        self._preview(image)
        self._progress("首次识别会加载本地模型，请稍候…")
        self._layout.addStretch(1)

    def show_translation_loading(self, image: QImage, text: str) -> None:
        self._start_page()
        self.current_text = text
        self.current_translation = ""
        self._header(
            "文字已识别，正在翻译",
            "识别结果来自本地 OCR，译文由在线服务生成。",
            "TRANSLATING · 正在翻译",
        )
        self._preview(image)
        self._recognized_card(text)
        self._progress("正在请求在线翻译服务…")
        self._layout.addStretch(1)

    def show_result(
        self,
        image: QImage,
        text: str,
        translation: str,
        provider: str,
        confidence: float = 0.0,
    ) -> None:
        self._start_page()
        self.current_text = text
        self.current_translation = translation
        self._header(
            "截图翻译完成",
            "已识别框选区域，并自动翻译为目标语言。",
            "SCREENSHOT TRANSLATION · 截图翻译",
        )
        self._preview(image)

        card = QFrame()
        card.setObjectName("translationCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(17, 14, 15, 16)
        layout.setSpacing(9)
        top = QHBoxLayout()
        top.addWidget(make_label("TRANSLATION · 译文", "eyebrow"))
        top.addStretch(1)
        copy_button = IconButton(
            "copy",
            "复制译文",
            size=27,
            icon_size=15,
            color=COLORS["muted"],
        )
        copy_button.clicked.connect(
            lambda: self.copy_requested.emit(translation, "译文")
        )
        top.addWidget(copy_button)
        layout.addLayout(top)
        translated = make_label(translation, "translationBig", wrap=True, selectable=True)
        layout.addWidget(translated)
        footer = QHBoxLayout()
        footer.addWidget(icon_label("globe", COLORS["faint"], 14))
        footer.addWidget(make_label(provider, "faint"))
        footer.addStretch(1)
        target = "中文 → EN" if self._has_chinese(text) else "EN → 中文"
        footer.addWidget(make_label(target, "sourceBadge"))
        layout.addLayout(footer)
        self._layout.addWidget(card)

        self._recognized_card(text, confidence)
        self._actions("重新框选")
        tip = make_label(
            "截图识别在本机离线完成；仅识别后的文字会发送给在线翻译服务。",
            "faint",
            wrap=True,
        )
        self._layout.addWidget(tip)
        self._layout.addStretch(1)

    def show_error(self, image: QImage, message: str, text: str = "") -> None:
        self._start_page()
        self.current_text = text
        self.current_translation = ""
        self._header(
            "这次没有完成截图翻译",
            "可以检查选区或网络状态，再试一次。",
            "SCREENSHOT TRANSLATION · 截图翻译",
        )
        self._preview(image)
        card = QFrame()
        card.setObjectName("emptyCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(8)
        layout.addWidget(_icon_bubble("scan"), 0, Qt.AlignmentFlag.AlignHCenter)
        title = make_label("无法完成识别或翻译", "primaryTranslation", wrap=True)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        detail = make_label(message, "muted", wrap=True)
        detail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(detail)
        self._layout.addWidget(card)
        if text:
            self._recognized_card(text)
        self._actions("重新截图")
        self._layout.addStretch(1)

    def _recognized_card(self, text: str, confidence: float = 0.0) -> None:
        card = QFrame()
        card.setObjectName("ocrCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 11, 12, 12)
        layout.setSpacing(7)
        top = QHBoxLayout()
        top.addWidget(make_label("RECOGNIZED TEXT · 识别文本", "eyebrow"))
        top.addStretch(1)
        if confidence > 0:
            top.addWidget(make_label(f"{round(confidence * 100)}%", "ocrConfidence"))
        copy_button = IconButton(
            "copy",
            "复制识别文本",
            size=25,
            icon_size=14,
            color=COLORS["faint"],
        )
        copy_button.clicked.connect(
            lambda: self.copy_requested.emit(text, "识别文本")
        )
        top.addWidget(copy_button)
        layout.addLayout(top)
        body = make_label(text, "bodyText", wrap=True, selectable=True)
        layout.addWidget(body)
        self._layout.addWidget(card)

    def _actions(self, scan_label: str) -> None:
        row = QHBoxLayout()
        row.setSpacing(8)
        scan = QPushButton(scan_label)
        scan.setObjectName("primaryButton")
        scan.setCursor(Qt.CursorShape.PointingHandCursor)
        scan.setIcon(make_icon("scan", COLORS["white"], 15))
        scan.setIconSize(QSize(15, 15))
        scan.clicked.connect(self.scan_requested)
        row.addWidget(scan)
        back = QPushButton("回到查词")
        back.setObjectName("softButton")
        back.setCursor(Qt.CursorShape.PointingHandCursor)
        back.clicked.connect(self.back_requested)
        row.addWidget(back)
        row.addStretch(1)
        self._layout.addLayout(row)

    @staticmethod
    def _has_chinese(text: str) -> bool:
        return any("\u3400" <= char <= "\u9fff" for char in text)


class LibraryRow(ClickableFrame):
    remove_requested = Signal()

    def __init__(self, entry: dict[str, Any], kind: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("listRow")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 9, 7, 9)
        layout.setSpacing(8)

        text_col = QVBoxLayout()
        text_col.setSpacing(1)
        word = str(entry.get("word") or entry.get("query") or "")
        summary = str(entry.get("translation") or "点击查看释义")
        text_col.addWidget(make_label(word, "recentWord"))
        text_col.addWidget(
            make_label(summary if len(summary) <= 52 else summary[:51] + "…", "faint")
        )
        meta = self._format_time(str(entry.get("time") or ""))
        if meta:
            text_col.addWidget(make_label(meta, "faint"))
        layout.addLayout(text_col, 1)

        if kind == "favorites":
            star = icon_label("star_filled", COLORS["gold"], 14)
            layout.addWidget(star)
        remove = IconButton(
            "trash",
            "移除",
            size=26,
            icon_size=14,
            color=COLORS["faint"],
        )
        remove.clicked.connect(self.remove_requested)
        layout.addWidget(remove)
        layout.addWidget(icon_label("chevron_right", COLORS["faint"], 14))

    @staticmethod
    def _format_time(value: str) -> str:
        try:
            stamp = datetime.fromisoformat(value)
        except (ValueError, TypeError):
            return ""
        today = datetime.now().date()
        if stamp.date() == today:
            return f"今天 {stamp:%H:%M}"
        if stamp.date() == today - timedelta(days=1):
            return f"昨天 {stamp:%H:%M}"
        return f"{stamp:%m月%d日}"


class LibraryView(QWidget):
    query_requested = Signal(str)
    remove_requested = Signal(str, str)

    def __init__(self, store: Store, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.store = store
        self._tab = "favorites"
        self.setObjectName("page")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 6, 14, 12)
        layout.setSpacing(10)

        title_row = QHBoxLayout()
        title_row.addWidget(make_label("词汇库", "pageTitle"))
        title_row.addStretch(1)
        self.count_label = make_label("", "countBadge")
        title_row.addWidget(self.count_label)
        layout.addLayout(title_row)
        self.subtitle = make_label("把想记住的词，放在触手可及的地方。", "pageSubtitle")
        layout.addWidget(self.subtitle)

        self.segmented = SegmentedControl(
            (("favorites", "生词本"), ("history", "查询历史")),
            "favorites",
        )
        self.segmented.changed.connect(self._switch_tab)
        layout.addWidget(self.segmented, 0, Qt.AlignmentFlag.AlignLeft)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_content = QWidget()
        self.scroll_content.setObjectName("scrollContent")
        self.scroll.setWidget(self.scroll_content)
        self.list_layout = QVBoxLayout(self.scroll_content)
        self.list_layout.setContentsMargins(0, 3, 0, 20)
        self.list_layout.setSpacing(10)
        layout.addWidget(self.scroll, 1)

        self.refresh()

    def _switch_tab(self, tab: str) -> None:
        self._tab = tab
        self.refresh()

    def refresh(self) -> None:
        clear_layout(self.list_layout)
        entries = self.store.favorites if self._tab == "favorites" else self.store.history
        label = "个生词" if self._tab == "favorites" else "条记录"
        self.count_label.setText(f"{len(entries)} {label}")
        if not entries:
            self._show_empty()
        else:
            card = QFrame()
            card.setObjectName("listCard")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(4, 4, 4, 4)
            card_layout.setSpacing(0)
            for index, entry in enumerate(entries):
                row = LibraryRow(entry, self._tab)
                query = str(entry.get("query") or entry.get("word") or "")
                row.clicked.connect(lambda q=query: self.query_requested.emit(q))
                row.remove_requested.connect(
                    lambda q=query, kind=self._tab: self.remove_requested.emit(kind, q)
                )
                card_layout.addWidget(row)
                if index < len(entries) - 1:
                    card_layout.addWidget(make_divider())
            self.list_layout.addWidget(card)
        self.list_layout.addStretch(1)

    def _show_empty(self) -> None:
        card = QFrame()
        card.setObjectName("emptyCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(24, 34, 24, 32)
        layout.setSpacing(10)
        if self._tab == "favorites":
            icon_name = "star"
            title = "还没有收藏的单词"
            subtitle = "查词时点击右上角的星标，就能把词汇收进这里。"
        else:
            icon_name = "clock"
            title = "查询历史还是空的"
            subtitle = "成功查过的词语会自动保存在本机，方便随时回顾。"
        layout.addWidget(_icon_bubble(icon_name, COLORS["gold"] if self._tab == "favorites" else COLORS["accent"]), 0, Qt.AlignmentFlag.AlignHCenter)
        title_label = make_label(title, "primaryTranslation")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title_label)
        subtitle_label = make_label(subtitle, "muted", wrap=True)
        subtitle_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(subtitle_label)
        self.list_layout.addWidget(card)


class _SettingsRow(QWidget):
    def __init__(
        self,
        title: str,
        caption: str,
        control: QWidget | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(13, 9, 12, 9)
        layout.setSpacing(10)
        text = QVBoxLayout()
        text.setSpacing(2)
        text.addWidget(make_label(title, "settingsTitle"))
        if caption:
            text.addWidget(make_label(caption, "settingsCaption", wrap=True))
        layout.addLayout(text, 1)
        if control is not None:
            layout.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)


class SettingsView(QScrollArea):
    dock_side_changed = Signal(str)
    auto_hide_changed = Signal(bool)
    startup_changed = Signal(bool)
    clear_history_requested = Signal()
    clear_favorites_requested = Signal()
    open_data_requested = Signal()

    def __init__(
        self,
        store: Store,
        startup_active: bool = False,
        hotkey_active: bool = True,
        hotkey_text: str = "Ctrl + Alt + Space",
        screenshot_hotkey_active: bool = True,
        screenshot_hotkey_text: str = "Ctrl + Alt + S",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.store = store
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._content = QWidget()
        self._content.setObjectName("scrollContent")
        self.setWidget(self._content)
        layout = QVBoxLayout(self._content)
        layout.setContentsMargins(18, 6, 14, 25)
        layout.setSpacing(10)

        layout.addWidget(make_label("偏好设置", "pageTitle"))
        layout.addWidget(make_label("让浮词以你习惯的方式，安静地陪在屏幕边缘。", "pageSubtitle"))
        layout.addSpacing(2)

        layout.addWidget(make_label("贴边与显示", "sectionTitle"))
        display_card = self._new_card()
        display_layout = display_card.layout()
        display_layout.addWidget(
            _SettingsRow("贴边位置", "选择悬浮窗停靠的一侧", self._side_control())
        )
        display_layout.addWidget(make_divider())
        self.auto_switch = ToggleSwitch()
        self.auto_switch.setChecked(bool(store.get_setting("auto_hide", True)))
        self.auto_switch.toggled.connect(self.auto_hide_changed)
        display_layout.addWidget(
            _SettingsRow("边缘自动隐藏", "鼠标移开后自动缩回屏幕边缘", self.auto_switch)
        )
        display_layout.addWidget(make_divider())
        self.animate_switch = ToggleSwitch()
        self.animate_switch.setChecked(bool(store.get_setting("animate", True)))
        self.animate_switch.toggled.connect(
            lambda checked: self.store.set_setting("animate", checked)
        )
        display_layout.addWidget(
            _SettingsRow("滑动动画", "展开与收起时显示平滑过渡", self.animate_switch)
        )
        layout.addWidget(display_card)

        layout.addWidget(make_label("启动与快捷键", "sectionTitle"))
        startup_card = self._new_card()
        startup_layout = startup_card.layout()
        self.startup_switch = ToggleSwitch()
        self.startup_switch.setChecked(startup_active)
        self.startup_switch.toggled.connect(self.startup_changed)
        startup_layout.addWidget(
            _SettingsRow("开机自动启动", "登录 Windows 后在屏幕边缘待命", self.startup_switch)
        )
        startup_layout.addWidget(make_divider())
        hotkey_row = QWidget()
        hotkey_layout = QHBoxLayout(hotkey_row)
        hotkey_layout.setContentsMargins(13, 10, 12, 10)
        hotkey_layout.setSpacing(9)
        hotkey_layout.addWidget(icon_label("keyboard", COLORS["accent"], 17))
        text = QVBoxLayout()
        text.setSpacing(2)
        text.addWidget(make_label("全局唤醒", "settingsTitle"))
        status_text = "已全局启用，随时展开或收起" if hotkey_active else "快捷键被占用，请检查其他应用"
        text.addWidget(make_label(status_text, "settingsCaption"))
        hotkey_layout.addLayout(text, 1)
        keys = [part.strip() for part in hotkey_text.split("+") if part.strip()]
        for index, key in enumerate(keys):
            keycap = make_label(key, "keycap")
            hotkey_layout.addWidget(keycap)
            if index < len(keys) - 1:
                hotkey_layout.addWidget(make_label("+", "faint"))
        startup_layout.addWidget(hotkey_row)
        startup_layout.addWidget(make_divider())
        screenshot_hotkey_row = QWidget()
        screenshot_hotkey_layout = QHBoxLayout(screenshot_hotkey_row)
        screenshot_hotkey_layout.setContentsMargins(13, 10, 12, 10)
        screenshot_hotkey_layout.setSpacing(9)
        screenshot_hotkey_layout.addWidget(icon_label("scan", COLORS["accent"], 17))
        screenshot_text = QVBoxLayout()
        screenshot_text.setSpacing(2)
        screenshot_text.addWidget(make_label("截图翻译", "settingsTitle"))
        screenshot_status = (
            "已全局启用，按一次即可框选屏幕"
            if screenshot_hotkey_active
            else "快捷键被占用，可从搜索框或托盘启动"
        )
        screenshot_text.addWidget(make_label(screenshot_status, "settingsCaption"))
        screenshot_hotkey_layout.addLayout(screenshot_text, 1)
        screenshot_keys = [
            part.strip() for part in screenshot_hotkey_text.split("+") if part.strip()
        ]
        for index, key in enumerate(screenshot_keys):
            keycap = make_label(key, "keycap")
            screenshot_hotkey_layout.addWidget(keycap)
            if index < len(screenshot_keys) - 1:
                screenshot_hotkey_layout.addWidget(make_label("+", "faint"))
        startup_layout.addWidget(screenshot_hotkey_row)
        layout.addWidget(startup_card)

        layout.addWidget(make_label("数据与隐私", "sectionTitle"))
        data_card = self._new_card()
        data_layout = data_card.layout()
        self.history_count = make_label("", "faint")
        history_row = self._data_row("查询历史", self.history_count)
        clear_history = QPushButton("清空")
        clear_history.setObjectName("dangerText")
        clear_history.setCursor(Qt.CursorShape.PointingHandCursor)
        clear_history.clicked.connect(self.clear_history_requested)
        history_row.layout().addWidget(clear_history)
        data_layout.addWidget(history_row)
        data_layout.addWidget(make_divider())
        self.favorite_count = make_label("", "faint")
        fav_row = self._data_row("生词本", self.favorite_count)
        clear_fav = QPushButton("清空")
        clear_fav.setObjectName("dangerText")
        clear_fav.setCursor(Qt.CursorShape.PointingHandCursor)
        clear_fav.clicked.connect(self.clear_favorites_requested)
        fav_row.layout().addWidget(clear_fav)
        data_layout.addWidget(fav_row)
        data_layout.addWidget(make_divider())
        open_data = QPushButton("打开数据目录")
        open_data.setObjectName("softButton")
        open_data.setCursor(Qt.CursorShape.PointingHandCursor)
        open_data.clicked.connect(self.open_data_requested)
        data_layout.addWidget(
            _SettingsRow("本地数据", "历史与生词仅保存在这台电脑", open_data)
        )
        layout.addWidget(data_card)
        layout.addWidget(
            make_label(
                "提示：在线释义来自公开词典与翻译服务；断网时仍可浏览已保存的生词和历史。",
                "faint",
                wrap=True,
            )
        )

        layout.addWidget(make_label("关于", "sectionTitle"))
        about_card = self._new_card()
        about_layout = about_card.layout()
        about_row = QWidget()
        row_layout = QHBoxLayout(about_row)
        row_layout.setContentsMargins(13, 11, 13, 11)
        row_layout.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(make_icon("sparkle", COLORS["accent"], 24).pixmap(24, 24))
        logo.setStyleSheet(
            f"background: {COLORS['accent_soft']}; border-radius: 9px; padding: 7px;"
        )
        row_layout.addWidget(logo)
        about_text = QVBoxLayout()
        about_text.setSpacing(2)
        about_text.addWidget(make_label("浮词 FloatLex", "settingsTitle"))
        about_text.addWidget(make_label("版本 1.1.0  ·  为 Windows 打造", "settingsCaption"))
        row_layout.addLayout(about_text, 1)
        about_layout.addWidget(about_row)
        layout.addWidget(about_card)
        layout.addWidget(
            make_label(
                "词典数据版权归原服务商所有。本应用用于个人学习与效率场景。",
                "faint",
                wrap=True,
            )
        )
        layout.addStretch(1)
        self.refresh_counts()

    def _new_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("settingsCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(0)
        return card

    def _side_control(self) -> SegmentedControl:
        current = str(self.store.get_setting("dock_side", "right"))
        self.side_control = SegmentedControl(
            (("left", "左侧"), ("right", "右侧")),
            current,
        )
        self.side_control.changed.connect(self.dock_side_changed)
        return self.side_control

    def _data_row(self, title: str, count_label: QLabel) -> QWidget:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(13, 10, 12, 10)
        layout.setSpacing(8)
        layout.addWidget(make_label(title, "settingsTitle"))
        layout.addWidget(count_label)
        layout.addStretch(1)
        return row

    def refresh_counts(self) -> None:
        self.history_count.setText(f"{len(self.store.history)} 条")
        self.favorite_count.setText(f"{len(self.store.favorites)} 个")

    def set_startup_state(self, active: bool) -> None:
        self.startup_switch.blockSignals(True)
        self.startup_switch.setChecked(active)
        self.startup_switch.blockSignals(False)

    def set_dock_side(self, side: str) -> None:
        self.side_control.blockSignals(True)
        self.side_control.set_value(side)
        self.side_control.blockSignals(False)
