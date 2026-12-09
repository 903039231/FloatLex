from __future__ import annotations

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPixmap

from floatlex.ocr import image_to_bgr, normalize_ocr_result
from floatlex.screenshot import crop_capture


class OCRUtilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = QGuiApplication.instance() or QGuiApplication([])

    def test_image_to_bgr_preserves_pixel_order(self) -> None:
        image = QImage(2, 1, QImage.Format.Format_RGB32)
        image.setPixelColor(0, 0, QColor(10, 20, 30))
        image.setPixelColor(1, 0, QColor(40, 50, 60))

        converted = image_to_bgr(image)

        self.assertEqual(converted.shape, (1, 2, 3))
        np.testing.assert_array_equal(converted[0, 0], [30, 20, 10])
        np.testing.assert_array_equal(converted[0, 1], [60, 50, 40])

    def test_image_to_bgr_rejects_empty_image(self) -> None:
        with self.assertRaises(ValueError):
            image_to_bgr(QImage())

    def test_normalize_ocr_result_combines_lines_and_scores(self) -> None:
        result = [
            [[[0, 0], [10, 0], [10, 8], [0, 8]], " Hello ", 0.91],
            [[[0, 12], [10, 12], [10, 20], [0, 20]], "world", 0.87],
            [[[0, 24], [10, 24], [10, 32], [0, 32]], "   ", 0.99],
        ]

        parsed = normalize_ocr_result(result)

        self.assertEqual(parsed.text, "Hello\nworld")
        self.assertEqual(parsed.line_count, 2)
        self.assertAlmostEqual(parsed.confidence, 0.89)

    def test_normalize_ocr_result_handles_empty_and_invalid_values(self) -> None:
        self.assertEqual(normalize_ocr_result(None).text, "")
        parsed = normalize_ocr_result(
            [
                ["invalid"],
                [[[0, 0], [1, 0], [1, 1], [0, 1]], "Text", "not-a-number"],
                [[[0, 0], [1, 0], [1, 1], [0, 1]], "More", 1.4],
            ]
        )
        self.assertEqual(parsed.text, "Text\nMore")
        self.assertEqual(parsed.confidence, 1.0)

    def test_crop_capture_scales_high_dpi_capture(self) -> None:
        capture = QImage(400, 300, QImage.Format.Format_RGB32)
        capture.fill(QColor(0, 0, 0))
        capture.setPixelColor(20, 40, QColor(255, 0, 0))
        pixmap = QPixmap.fromImage(capture)

        cropped = crop_capture(
            pixmap,
            QRect(10, 20, 30, 40),
            QRect(0, 0, 200, 150),
        )

        self.assertEqual(cropped.size().width(), 60)
        self.assertEqual(cropped.size().height(), 80)
        self.assertEqual(cropped.pixelColor(0, 0), QColor(255, 0, 0))

    def test_crop_capture_clamps_selection_to_capture(self) -> None:
        capture = QImage(400, 300, QImage.Format.Format_RGB32)
        capture.fill(QColor(1, 2, 3))

        cropped = crop_capture(
            QPixmap.fromImage(capture),
            QRect(190, 140, 20, 20),
            QRect(0, 0, 200, 150),
        )

        self.assertEqual(cropped.size().width(), 20)
        self.assertEqual(cropped.size().height(), 20)

    def test_crop_capture_rejects_invalid_logical_rect(self) -> None:
        capture = QPixmap(10, 10)

        cropped = crop_capture(capture, QRect(1, 1, 4, 4), QRect())

        self.assertTrue(cropped.isNull())


if __name__ == "__main__":
    unittest.main()
