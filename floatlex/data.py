from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from urllib.parse import quote, quote_plus

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 FloatLex/1.1"
)
YOUDao_DICT_URL = "https://dict.youdao.com/jsonapi"
YOUDao_SUGGEST_URL = "https://dict.youdao.com/suggest"
YOUDao_VOICE_URL = "https://dict.youdao.com/dictvoice"
MYMEMORY_URL = "https://api.mymemory.translated.net/get"
GOOGLE_TRANSLATE_URL = "https://translate.googleapis.com/translate_a/single"


@dataclass
class Definition:
    pos: str
    text: str


@dataclass
class Example:
    en: str
    zh: str = ""


@dataclass
class RelatedWord:
    word: str
    translation: str = ""


@dataclass
class LookupResult:
    query: str
    word: str
    kind: str = "word"
    translation: str = ""
    detected_language: str = ""
    phonetic_us: str = ""
    phonetic_uk: str = ""
    chinese_defs: list[str] = field(default_factory=list)
    english_defs: list[Definition] = field(default_factory=list)
    examples: list[Example] = field(default_factory=list)
    related: list[RelatedWord] = field(default_factory=list)
    forms: list[tuple[str, str]] = field(default_factory=list)
    exams: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    is_favorite: bool = False
    fallback_from_dictionary: bool = False

    @property
    def summary(self) -> str:
        if self.translation:
            return self.translation
        if self.chinese_defs:
            return self.chinese_defs[0]
        if self.english_defs:
            return self.english_defs[0].text
        return ""

    @property
    def is_translation(self) -> bool:
        return self.kind == "translation"

    def audio_url(self, accent: str = "us") -> str:
        dialect = "1" if accent == "uk" else "2"
        return f"{YOUDao_VOICE_URL}?audio={quote_plus(self.word)}&type={dialect}"

    def to_history_entry(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "word": self.word,
            "kind": self.kind,
            "translation": self.summary,
            "time": self.timestamp,
        }


def strip_html(value: str) -> str:
    value = re.sub(r"<br\s*/?>", " ", value, flags=re.IGNORECASE)
    value = re.sub(r"<[^>]+>", "", value)
    value = html.unescape(value)
    return re.sub(r"\s+", " ", value).strip()


def _listify(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _extract_i_strings(node: Any) -> list[str]:
    results: list[str] = []
    if isinstance(node, str):
        cleaned = strip_html(node)
        if cleaned:
            results.append(cleaned)
    elif isinstance(node, list):
        for item in node:
            results.extend(_extract_i_strings(item))
    elif isinstance(node, dict):
        if "i" in node:
            results.extend(_extract_i_strings(node["i"]))
        elif "l" in node:
            results.extend(_extract_i_strings(node["l"]))
    return results


def _dedupe(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        key = value.strip().lower()
        if key and key not in seen:
            seen.add(key)
            result.append(value.strip())
    return result


def _pick_english_definitions(obj: dict[str, Any]) -> list[Definition]:
    definitions: list[Definition] = []
    ee = obj.get("ee") or {}
    word_nodes = _listify(ee.get("word"))
    for word_node in word_nodes:
        if not isinstance(word_node, dict):
            continue
        for trs in _listify(word_node.get("trs")):
            if not isinstance(trs, dict):
                continue
            pos = strip_html(str(trs.get("pos") or "")).strip()
            for meaning in _extract_i_strings(trs.get("tr")):
                definitions.append(Definition(pos=pos, text=meaning))
    return definitions


def _pick_examples(obj: dict[str, Any]) -> list[Example]:
    examples: list[Example] = []
    seen: set[str] = set()

    def add(en: str, zh: str = "") -> None:
        en_clean = strip_html(en)
        zh_clean = strip_html(zh)
        key = en_clean.lower()
        if en_clean and key not in seen:
            seen.add(key)
            examples.append(Example(en=en_clean, zh=zh_clean))

    part = obj.get("blng_sents_part") or {}
    for pair in _listify(part.get("sentence-pair")):
        if isinstance(pair, dict):
            add(
                str(pair.get("sentence") or pair.get("sentence-eng") or ""),
                str(pair.get("sentence-translation") or ""),
            )

    expand = obj.get("expand_ec") or {}
    for word_node in _listify(expand.get("word")):
        if not isinstance(word_node, dict):
            continue
        for trans in _listify(word_node.get("transList")):
            if not isinstance(trans, dict):
                continue
            content = trans.get("content") or {}
            for sent in _listify(content.get("sents")):
                if isinstance(sent, dict):
                    add(str(sent.get("sentOrig") or ""), str(sent.get("sentTrans") or ""))

    collins = obj.get("collins") or {}
    for collins_entry in _listify(collins.get("collins_entries")):
        if not isinstance(collins_entry, dict):
            continue
        entries = collins_entry.get("entries") or {}
        for entry in _listify(entries.get("entry")):
            if not isinstance(entry, dict):
                continue
            for tran_entry in _listify(entry.get("tran_entry")):
                if not isinstance(tran_entry, dict):
                    continue
                exam_sents = tran_entry.get("exam_sents") or {}
                for sent in _listify(exam_sents.get("sent")):
                    if isinstance(sent, dict):
                        add(str(sent.get("eng_sent") or ""), str(sent.get("chn_sent") or ""))

    return examples


def _pick_related(obj: dict[str, Any]) -> list[RelatedWord]:
    related: list[RelatedWord] = []
    seen: set[str] = set()
    rel_word = obj.get("rel_word") or {}
    for rel_item in _listify(rel_word.get("rels")):
        if not isinstance(rel_item, dict):
            continue
        rel = rel_item.get("rel") or {}
        for word in _listify(rel.get("words")):
            if not isinstance(word, dict):
                continue
            value = strip_html(str(word.get("word") or ""))
            translation = strip_html(str(word.get("tran") or ""))
            key = value.lower()
            if value and key not in seen:
                seen.add(key)
                related.append(RelatedWord(word=value, translation=translation))
    return related


def _pick_forms(obj: dict[str, Any]) -> list[tuple[str, str]]:
    forms: list[tuple[str, str]] = []
    candidates: list[Any] = []
    ec = obj.get("ec") or {}
    for word_node in _listify(ec.get("word")):
        if isinstance(word_node, dict):
            candidates.append(word_node.get("wfs"))
    expand = obj.get("expand_ec") or {}
    for word_node in _listify(expand.get("word")):
        if isinstance(word_node, dict):
            candidates.append(word_node.get("wfs"))

    seen: set[tuple[str, str]] = set()
    for candidate in candidates:
        for wf_node in _listify(candidate):
            if not isinstance(wf_node, dict):
                continue
            wf = wf_node.get("wf") or {}
            name = strip_html(str(wf.get("name") or "")).strip()
            value = strip_html(str(wf.get("value") or "")).strip()
            key = (name, value)
            if name and value and key not in seen:
                seen.add(key)
                forms.append((name, value))
    return forms


def _pick_chinese_definitions(obj: dict[str, Any], word_node: dict[str, Any]) -> list[str]:
    definitions: list[str] = []
    expand = obj.get("expand_ec") or {}
    for word in _listify(expand.get("word")):
        if not isinstance(word, dict):
            continue
        for trans in _listify(word.get("transList")):
            if not isinstance(trans, dict):
                continue
            value = strip_html(str(trans.get("trans") or ""))
            if not value:
                continue
            content = trans.get("content") or {}
            pos = strip_html(str(content.get("detailPos") or "")).strip()
            if pos and not value.startswith(pos):
                value = f"{pos} {value}"
            definitions.append(value)

    if not definitions:
        for trs in _listify(word_node.get("trs")):
            if not isinstance(trs, dict):
                continue
            for tr in _listify(trs.get("tr")):
                if isinstance(tr, dict):
                    definitions.extend(_extract_i_strings(tr.get("l")))
    return _dedupe(definitions)


def parse_youdao(obj: dict[str, Any], query: str) -> LookupResult | None:
    ec = obj.get("ec") or {}
    simple = obj.get("simple") or {}
    simple_words = _listify(simple.get("word"))
    ec_words = _listify(ec.get("word"))
    word_node = next((item for item in ec_words if isinstance(item, dict)), {})
    simple_node = next((item for item in simple_words if isinstance(item, dict)), {})

    word = (
        strip_html(str(simple_node.get("return-phrase") or ""))
        or strip_html(str(word_node.get("return-phrase") or ""))
        or query
    )
    phonetic_us = strip_html(str(simple_node.get("usphone") or word_node.get("usphone") or ""))
    phonetic_uk = strip_html(str(simple_node.get("ukphone") or word_node.get("ukphone") or ""))

    chinese_defs = _pick_chinese_definitions(obj, word_node)

    english_defs = _pick_english_definitions(obj)
    examples = _pick_examples(obj)
    related = _pick_related(obj)
    forms = _pick_forms(obj)

    exams: list[str] = []
    for exam in _listify(ec.get("exam_type")):
        if isinstance(exam, str):
            exams.append(strip_html(exam))
        elif isinstance(exam, dict):
            label = exam.get("en") or exam.get("zh")
            if label:
                exams.append(strip_html(str(label)))
    exams = _dedupe(exams)

    sources: list[str] = []
    if chinese_defs or examples or exams:
        sources.append("有道词典")
    if english_defs:
        sources.append("WordNet")

    translation = chinese_defs[0] if chinese_defs else ""
    if not translation:
        web_trans = obj.get("web_trans") or {}
        for web in _listify(web_trans.get("web-translation")):
            if not isinstance(web, dict):
                continue
            for item in _listify(web.get("trans")):
                if isinstance(item, dict) and item.get("value"):
                    translation = strip_html(str(item["value"]))
                    break
            if translation:
                break

    if not any([chinese_defs, english_defs, examples, related, translation]):
        return None

    return LookupResult(
        query=query,
        word=word,
        kind="word",
        translation=translation,
        phonetic_us=phonetic_us,
        phonetic_uk=phonetic_uk,
        chinese_defs=chinese_defs,
        english_defs=english_defs,
        examples=examples,
        related=related,
        forms=forms,
        exams=exams,
        sources=sources,
    )


def parse_suggestions(obj: dict[str, Any]) -> list[dict[str, str]]:
    data = obj.get("data") or {}
    results: list[dict[str, str]] = []
    for entry in _listify(data.get("entries")):
        if not isinstance(entry, dict):
            continue
        word = strip_html(str(entry.get("entry") or ""))
        explain = strip_html(str(entry.get("explain") or ""))
        if word:
            results.append({"word": word, "explain": explain})
    return results


def looks_like_sentence(query: str) -> bool:
    query = query.strip()
    if not query:
        return False
    if len(query) > 42:
        return True
    if len(query.split()) > 4:
        return True
    return bool(re.search(r"[.!?;。！？；]", query))


def contains_chinese(query: str) -> bool:
    return bool(re.search(r"[\u3400-\u9fff]", query))


def parse_google_translation(obj: list[Any]) -> tuple[str, str]:
    if not obj or not isinstance(obj[0], list):
        return "", ""
    translated = "".join(
        str(segment[0])
        for segment in obj[0]
        if isinstance(segment, list) and segment and segment[0]
    )
    detected = str(obj[2]) if len(obj) > 2 and obj[2] else ""
    return translated.strip(), detected


def parse_mymemory(obj: dict[str, Any]) -> str:
    data = obj.get("responseData") or {}
    text = html.unescape(str(data.get("translatedText") or ""))
    if obj.get("responseStatus") not in (None, 200, "200"):
        return ""
    return re.sub(r"\s+", " ", text).strip()


def clean_translation(text: str, query: str, target: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"^[（(]?\s*谚\s*[）)]\s*", "【谚语】", text)
    text = re.sub(r"^[（(]([^（）()]{1,8})[）)]\s*", r"【\1】", text)
    text = re.sub(r"[\s;；]+$", "", text)
    if not text:
        return text
    likely_sentence = looks_like_sentence(query) or (contains_chinese(query) and len(query) > 10)
    if likely_sentence:
        if target == "zh-CN" and text[-1] not in "。！？…”』」":
            text += "。"
        elif target == "en" and text[-1] not in ".!?":
            text += "."
    return text


class DictionaryService(QObject):
    lookup_ready = Signal(object)
    lookup_failed = Signal(str)
    suggestions_ready = Signal(str, list)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._manager = QNetworkAccessManager(self)
        self._lookup_serial = 0
        self._suggest_serial = 0
        self._active_lookup = ""
        self._active_suggest = ""
        self._pending: dict[str, dict[str, Any]] = {}

    def lookup(self, raw_query: str) -> str:
        query = re.sub(r"\s+", " ", raw_query).strip()
        if not query:
            return ""
        self._lookup_serial += 1
        token = str(self._lookup_serial)
        self._active_lookup = token
        self._pending.clear()
        self._pending[token] = {"query": query, "stage": "dictionary"}

        if contains_chinese(query) or looks_like_sentence(query) or len(query.split()) > 4:
            self._start_translation_race(token, query)
        else:
            self._request_dictionary(token, query)
        return token

    def suggest(self, raw_query: str) -> None:
        query = raw_query.strip()
        if len(query) < 2 or not re.search(r"[A-Za-z\u3400-\u9fff]", query):
            return
        if not re.fullmatch(r"[A-Za-z\u3400-\u9fff'’ -]{2,44}", query):
            return
        self._suggest_serial += 1
        token = str(self._suggest_serial)
        self._active_suggest = token
        url = QUrl(YOUDao_SUGGEST_URL)
        query_params = {
            "num": "5",
            "ver": "3.0",
            "doctype": "json",
            "cache": "false",
            "le": "en",
            "q": query,
        }
        url.setQuery("&".join(f"{key}={quote(str(value))}" for key, value in query_params.items()))
        self._get(url, {"kind": "suggest", "token": token, "query": query}, timeout=6000)

    def _request_dictionary(self, token: str, query: str) -> None:
        url = QUrl(YOUDao_DICT_URL)
        url.setQuery(f"q={quote(query)}")
        self._get(url, {"kind": "dictionary", "token": token, "query": query})

    def _request_translation(self, token: str, query: str, provider: str) -> None:
        target = "en" if contains_chinese(query) else "zh-CN"
        source = "zh-CN" if contains_chinese(query) else "en"
        if provider == "mymemory":
            url = QUrl(MYMEMORY_URL)
            url.setQuery(
                f"q={quote(query)}&langpair={quote(source + '|' + target)}"
            )
            self._get(
                url,
                {
                    "kind": "translation",
                    "provider": "mymemory",
                    "token": token,
                    "query": query,
                    "target": target,
                },
                timeout=8000,
            )
        else:
            url = QUrl(GOOGLE_TRANSLATE_URL)
            url.setQuery(
                "client=gtx&sl=auto&tl="
                + quote(target)
                + "&dt=t&q="
                + quote(query)
            )
            self._get(
                url,
                {
                    "kind": "translation",
                    "provider": "google",
                    "token": token,
                    "query": query,
                    "target": target,
                },
                timeout=8000,
            )

    def _start_translation_race(self, token: str, query: str) -> None:
        pending = self._pending.get(token)
        if pending is None:
            return
        pending["translation_state"] = {
            "mymemory": "",
            "google": "",
            "failed": set(),
        }
        self._request_translation(token, query, "mymemory")
        self._request_translation(token, query, "google")

    def _get(self, url: QUrl, context: dict[str, Any], timeout: int = 9000) -> None:
        request = QNetworkRequest(url)
        request.setRawHeader(b"User-Agent", USER_AGENT.encode())
        request.setRawHeader(b"Accept", b"application/json,text/plain,*/*")
        request.setRawHeader(b"Accept-Language", b"zh-CN,zh;q=0.9,en;q=0.8")
        request.setTransferTimeout(timeout)
        reply = self._manager.get(request)
        reply.setProperty("floatlex_context", context)
        reply.finished.connect(lambda r=reply: self._handle_reply(r))

    def _handle_reply(self, reply: QNetworkReply) -> None:
        context = reply.property("floatlex_context") or {}
        reply.deleteLater()
        try:
            raw = bytes(reply.readAll())
        except RuntimeError:
            return
        kind = context.get("kind")
        token = str(context.get("token") or "")
        query = str(context.get("query") or "")

        if kind == "suggest":
            if token != self._active_suggest:
                return
            data: Any = None
            try:
                data = json.loads(raw.decode("utf-8", "replace"))
            except (ValueError, UnicodeDecodeError):
                data = None
            suggestions = parse_suggestions(data) if isinstance(data, dict) else []
            self.suggestions_ready.emit(query, suggestions)
            return

        if token != self._active_lookup:
            return
        pending = self._pending.get(token)
        if pending is None:
            return

        if kind == "dictionary":
            data = None
            if reply.error() == QNetworkReply.NetworkError.NoError:
                try:
                    data = json.loads(raw.decode("utf-8", "replace"))
                except (ValueError, UnicodeDecodeError):
                    data = None
            parsed = parse_youdao(data, query) if isinstance(data, dict) else None
            if parsed is not None:
                parsed.is_favorite = False
                self._pending.pop(token, None)
                self.lookup_ready.emit(parsed)
                return
            pending["from_dictionary"] = True
            self._start_translation_race(token, query)
            return

        if kind == "translation":
            provider = context.get("provider")
            state = pending.setdefault(
                "translation_state",
                {"mymemory": "", "google": "", "failed": set()},
            )
            translated = ""
            detected = ""
            if reply.error() == QNetworkReply.NetworkError.NoError:
                try:
                    data = json.loads(raw.decode("utf-8", "replace"))
                except (ValueError, UnicodeDecodeError):
                    data = None
                if provider == "mymemory" and isinstance(data, dict):
                    translated = parse_mymemory(data)
                elif provider == "google" and isinstance(data, list):
                    translated, detected = parse_google_translation(data)

            if translated and translated.strip().casefold() != query.strip().casefold():
                translated = clean_translation(
                    translated,
                    query,
                    str(context.get("target") or "zh-CN"),
                )
                state[provider] = translated
                if provider == "google":
                    self._emit_translation_result(token, translated, detected, "google")
                elif "google" in state["failed"]:
                    self._emit_translation_result(token, translated, detected, "mymemory")
                else:
                    QTimer.singleShot(
                        1150,
                        lambda: self._emit_mymemory_fallback(token, detected),
                    )
                return

            state["failed"].add(provider)
            if provider == "mymemory" and state["google"]:
                self._emit_translation_result(token, state["google"], detected, "google")
            elif provider == "google" and state["mymemory"]:
                self._emit_translation_result(
                    token, state["mymemory"], detected, "mymemory"
                )
            elif {"google", "mymemory"}.issubset(state["failed"]):
                self._pending.pop(token, None)
                if not contains_chinese(query) and not looks_like_sentence(query):
                    message = "没有找到这个词，试试检查拼写，或查询一条完整句子。"
                else:
                    message = "暂时无法完成翻译，请检查网络连接后重试。"
                self.lookup_failed.emit(message)

    def _emit_mymemory_fallback(self, token: str, _detected: str) -> None:
        pending = self._pending.get(token)
        if pending is None or token != self._active_lookup:
            return
        state = pending.get("translation_state") or {}
        if state.get("google"):
            return
        text = state.get("mymemory") or ""
        if text:
            self._emit_translation_result(token, text, "", "mymemory")

    def _emit_translation_result(
        self,
        token: str,
        text: str,
        detected: str,
        provider: str,
    ) -> None:
        pending = self._pending.get(token)
        if pending is None or token != self._active_lookup:
            return
        query = str(pending.get("query") or "")
        result = LookupResult(
            query=query,
            word=query,
            kind="translation",
            translation=text,
            detected_language=detected,
            sources=["MyMemory 翻译"] if provider == "mymemory" else ["Google 翻译"],
            fallback_from_dictionary=bool(pending.get("from_dictionary")),
        )
        self._pending.pop(token, None)
        self.lookup_ready.emit(result)


class TextTranslationService(QObject):
    translated = Signal(int, str, str)
    failed = Signal(int, str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._manager = QNetworkAccessManager(self)
        self._serial = 0
        self._pending: dict[int, dict[str, Any]] = {}

    def translate(self, raw_text: str) -> int:
        text = re.sub(r"\s+", " ", raw_text).strip()
        self._serial += 1
        token = self._serial
        if not text:
            QTimer.singleShot(0, lambda t=token: self.failed.emit(t, "没有可翻译的文字"))
            return token
        target = "en" if contains_chinese(text) else "zh-CN"
        self._pending[token] = {
            "query": text,
            "target": target,
            "google": "",
            "mymemory": "",
            "failed": set(),
        }
        self._request(token, "google")
        self._request(token, "mymemory")
        return token

    def _request(self, token: int, provider: str) -> None:
        pending = self._pending.get(token)
        if pending is None:
            return
        query = str(pending["query"])
        target = str(pending["target"])
        if provider == "mymemory":
            source = "zh-CN" if target == "en" else "en"
            url = QUrl(MYMEMORY_URL)
            url.setQuery(f"q={quote(query)}&langpair={quote(source + '|' + target)}")
        else:
            url = QUrl(GOOGLE_TRANSLATE_URL)
            url.setQuery(
                "client=gtx&sl=auto&tl="
                + quote(target)
                + "&dt=t&q="
                + quote(query)
            )
        request = QNetworkRequest(url)
        request.setRawHeader(b"User-Agent", USER_AGENT.encode())
        request.setRawHeader(b"Accept", b"application/json,text/plain,*/*")
        request.setRawHeader(b"Accept-Language", b"zh-CN,zh;q=0.9,en;q=0.8")
        request.setTransferTimeout(8000)
        reply = self._manager.get(request)
        reply.setProperty(
            "floatlex_quick_translation",
            {"token": token, "provider": provider},
        )
        reply.finished.connect(lambda r=reply: self._handle_reply(r))

    def _handle_reply(self, reply: QNetworkReply) -> None:
        context = reply.property("floatlex_quick_translation") or {}
        reply.deleteLater()
        token = int(context.get("token") or 0)
        provider = str(context.get("provider") or "")
        pending = self._pending.get(token)
        if pending is None:
            return
        try:
            raw = bytes(reply.readAll())
        except RuntimeError:
            return
        translated = ""
        if reply.error() == QNetworkReply.NetworkError.NoError:
            try:
                data: Any = json.loads(raw.decode("utf-8", "replace"))
            except (ValueError, UnicodeDecodeError):
                data = None
            if provider == "mymemory" and isinstance(data, dict):
                translated = parse_mymemory(data)
            elif provider == "google" and isinstance(data, list):
                translated, _detected = parse_google_translation(data)

        if translated and translated.strip().casefold() != str(pending["query"]).casefold():
            translated = clean_translation(
                translated,
                str(pending["query"]),
                str(pending["target"]),
            )
            pending[provider] = translated
            if provider == "google" or "google" in pending["failed"]:
                self._finish(token, translated, provider)
            else:
                QTimer.singleShot(
                    1150,
                    lambda t=token: self._mymemory_fallback(t),
                )
            return

        pending["failed"].add(provider)
        if provider == "mymemory" and pending.get("google"):
            self._finish(token, str(pending["google"]), "google")
        elif provider == "google" and pending.get("mymemory"):
            self._finish(token, str(pending["mymemory"]), "mymemory")
        elif {"google", "mymemory"}.issubset(pending["failed"]):
            self._pending.pop(token, None)
            self.failed.emit(token, "翻译服务暂时不可用，请检查网络后重试。")

    def _mymemory_fallback(self, token: int) -> None:
        pending = self._pending.get(token)
        if pending is None or not pending.get("mymemory"):
            return
        self._finish(token, str(pending["mymemory"]), "mymemory")

    def _finish(self, token: int, text: str, provider: str) -> None:
        if self._pending.pop(token, None) is None:
            return
        label = "Google 翻译" if provider == "google" else "MyMemory 翻译"
        self.translated.emit(token, text, label)
