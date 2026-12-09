from __future__ import annotations

import threading
import time
from dataclasses import dataclass

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QImage


@dataclass(frozen=True)
class OCRText:
    text: str
    confidence: float
    elapsed_ms: int
    line_count: int


def image_to_bgr(image: QImage):
    import numpy as np

    rgba = image.convertToFormat(QImage.Format.Format_RGBA8888)
    width = rgba.width()
    height = rgba.height()
    if width <= 0 or height <= 0:
        raise ValueError("截图区域为空")
    row_bytes = rgba.bytesPerLine()
    raw = np.frombuffer(rgba.constBits(), dtype=np.uint8)
    expected = row_bytes * height
    if raw.size < expected:
        raise ValueError("无法读取截图数据")
    rows = raw[:expected].reshape(height, row_bytes)
    pixels = rows[:, : width * 4].reshape(height, width, 4)
    return np.ascontiguousarray(pixels[:, :, [2, 1, 0]])


def normalize_ocr_result(result) -> OCRText:
    lines: list[str] = []
    scores: list[float] = []
    for item in result or []:
        if not isinstance(item, (list, tuple)) or len(item) < 2:
            continue
        text = str(item[1] or "").strip()
        if not text:
            continue
        lines.append(text)
        if len(item) > 2:
            try:
                scores.append(float(item[2]))
            except (TypeError, ValueError):
                pass
    text = "\n".join(lines).strip()
    confidence = sum(scores) / len(scores) if scores else 0.0
    return OCRText(
        text=text,
        confidence=max(0.0, min(1.0, confidence)),
        elapsed_ms=0,
        line_count=len(lines),
    )


class OCRService(QObject):
    recognized = Signal(int, object)
    failed = Signal(int, str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._serial = 0
        self._engine = None
        self._engine_lock = threading.Lock()
        self._closed = False

    def request(self, image: QImage) -> int:
        self._serial += 1
        request_id = self._serial
        worker = threading.Thread(
            target=self._process,
            args=(request_id, image.copy()),
            name=f"FloatLexOCR-{request_id}",
            daemon=True,
        )
        worker.start()
        return request_id

    def _process(self, request_id: int, image: QImage) -> None:
        started = time.perf_counter()
        try:
            with self._engine_lock:
                if self._closed:
                    return
                if self._engine is None:
                    from rapidocr_onnxruntime import RapidOCR

                    self._engine = RapidOCR()
                result, _timings = self._engine(image_to_bgr(image))
            if self._closed:
                return
            parsed = normalize_ocr_result(result)
            elapsed_ms = round((time.perf_counter() - started) * 1000)
            parsed = OCRText(
                text=parsed.text,
                confidence=parsed.confidence,
                elapsed_ms=elapsed_ms,
                line_count=parsed.line_count,
            )
            self.recognized.emit(request_id, parsed)
        except Exception as exc:  # noqa: BLE001 - native OCR errors are inconsistent.
            if self._closed:
                return
            message = str(exc).strip() or "截图文字识别失败"
            try:
                self.failed.emit(request_id, message)
            except RuntimeError:
                pass

    def shutdown(self) -> None:
        if self._closed:
            return
        self._closed = True
