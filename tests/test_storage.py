from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from floatlex.data import LookupResult
from floatlex.storage import Store


def make_result(query: str = "serendipity") -> LookupResult:
    return LookupResult(
        query=query,
        word=query,
        translation="n. 意外发现美好事物的运气",
    )


class StoreTests(unittest.TestCase):
    def test_persistence_and_favorites(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = Store(Path(temp_dir))
            result = make_result()
            store.add_history(result)
            self.assertTrue(store.toggle_favorite(result))
            self.assertTrue(store.is_favorite("SERENDIPITY"))
            self.assertEqual(len(store.favorites), 1)

            reloaded = Store(Path(temp_dir))
            self.assertEqual(len(reloaded.history), 1)
            self.assertEqual(reloaded.history[0]["query"], "serendipity")
            self.assertTrue(reloaded.is_favorite("serendipity"))
            self.assertFalse(reloaded.toggle_favorite(result))
            self.assertEqual(reloaded.favorites, [])

    def test_history_deduplication_and_limits(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = Store(Path(temp_dir))
            for index in range(5):
                store.add_history(make_result(f"word{index}"))
            store.add_history(make_result("WORD3"))
            self.assertEqual(store.history[0]["query"], "WORD3")
            self.assertEqual(
                sum(1 for item in store.history if item["query"].casefold() == "word3"),
                1,
            )
            store.clear_history()
            self.assertEqual(store.history, [])


if __name__ == "__main__":
    unittest.main()
