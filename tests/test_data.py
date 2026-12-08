from __future__ import annotations

import unittest

from floatlex.data import (
    clean_translation,
    contains_chinese,
    looks_like_sentence,
    parse_google_translation,
    parse_mymemory,
    parse_suggestions,
    parse_youdao,
    strip_html,
)

YOUDao_SAMPLE = {
    "ec": {
        "exam_type": ["GRE", "SAT"],
        "word": [
            {
                "usphone": "ˌserənˈdɪpəti",
                "ukphone": "ˌserənˈdɪpəti",
                "trs": [{"tr": [{"l": {"i": ["n. 意外发现美好事物的运气，机缘巧合"]}}]}],
                "return-phrase": "serendipity",
            }
        ],
    },
    "expand_ec": {
        "word": [
            {
                "transList": [
                    {
                        "content": {"detailPos": "n."},
                        "trans": "意外发现美好事物的运气，机缘巧合",
                    }
                ]
            }
        ]
    },
    "simple": {
        "word": [
            {
                "usphone": "ˌserənˈdɪpəti",
                "ukphone": "ˌserənˈdɪpəti",
                "return-phrase": "serendipity",
            }
        ]
    },
    "ee": {
        "word": {
            "trs": [
                {
                    "pos": "n.",
                    "tr": [
                        {
                            "l": {
                                "i": "good luck in making unexpected and fortunate discoveries"
                            }
                        }
                    ],
                }
            ]
        }
    },
    "blng_sents_part": {
        "sentence-pair": [
            {
                "sentence": "Some of the best effects in my garden have been the result of <b>serendipity</b>.",
                "sentence-translation": "我花园里最珍贵的几件物品是机缘巧合之下意外所得。",
            }
        ]
    },
    "rel_word": {
        "rels": [
            {
                "rel": {
                    "words": [{"word": "serendipitous", "tran": "偶然发现的"}]
                }
            }
        ]
    },
}


class ParserTests(unittest.TestCase):
    def test_strip_html(self):
        self.assertEqual(
            strip_html("A <b>bright</b>\n word &amp; more"),
            "A bright word & more",
        )

    def test_parse_youdao_word(self):
        result = parse_youdao(YOUDao_SAMPLE, "serendipity")
        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(result.word, "serendipity")
        self.assertEqual(result.chinese_defs[0], "n. 意外发现美好事物的运气，机缘巧合")
        self.assertIn("WordNet", result.sources)
        self.assertEqual(result.related[0].word, "serendipitous")
        self.assertEqual(result.exams[:2], ["GRE", "SAT"])
        self.assertEqual(len(result.examples), 1)

    def test_parse_suggestions(self):
        payload = {
            "data": {
                "entries": [
                    {
                        "entry": "serene",
                        "explain": "adj. 平静的，安详的；清澈的",
                    }
                ]
            }
        }
        self.assertEqual(
            parse_suggestions(payload),
            [{"word": "serene", "explain": "adj. 平静的，安详的；清澈的"}],
        )

    def test_sentence_detection(self):
        self.assertTrue(looks_like_sentence("The early bird catches the worm."))
        self.assertTrue(looks_like_sentence("one two three four five"))
        self.assertFalse(looks_like_sentence("take off"))
        self.assertTrue(contains_chinese("生活不止眼前的苟且"))

    def test_translation_parsing_and_cleanup(self):
        self.assertEqual(
            parse_google_translation(
                [[["早起的鸟儿有虫吃。", "The early bird catches the worm."]], None, "en"]
            ),
            ("早起的鸟儿有虫吃。", "en"),
        )
        self.assertEqual(
            parse_mymemory(
                {
                    "responseData": {"translatedText": "Hello world"},
                    "responseStatus": 200,
                }
            ),
            "Hello world",
        )
        self.assertEqual(
            clean_translation(
                "谚）早起的鸟儿有虫吃，捷足者可先得;",
                "The early bird catches the worm.",
                "zh-CN",
            ),
            "【谚语】早起的鸟儿有虫吃，捷足者可先得。",
        )
        self.assertEqual(
            clean_translation("Hello world", "你好世界", "en"),
            "Hello world",
        )


if __name__ == "__main__":
    unittest.main()
