"""Answer engines.

* ``KeywordEngine`` - no API key needed. Scores FAQs by weighted word overlap and
  returns the approved answer verbatim. Used in mock mode and as a fallback.
* ``OpenAIEngine``  - uses OpenAI to understand the question (any language,
  follow-ups, typos) but may ONLY use the supplied FAQ entries. The response is
  validated: an "answered" result must cite FAQ ids we actually sent.
"""
import json
import logging
import math
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from ..kidzcorner.schemas import FaqItem, SchoolContext

log = logging.getLogger(__name__)

LANGUAGE_NAMES = {
    "en": "English", "hi": "Hindi", "ne": "Nepali", "es": "Spanish", "fr": "French", "ar": "Arabic",
    "bn": "Bengali", "ur": "Urdu", "zh": "Chinese", "pt": "Portuguese", "de": "German", "ta": "Tamil",
}


@dataclass
class AnswerResult:
    intent: str  # faq | greeting | thanks | other
    answered: bool
    answer: str = ""
    faq_ids: List[str] = field(default_factory=list)
    topic: Optional[str] = None
    language: str = "en"
    urgent: bool = False
    urgent_category: Optional[str] = None
    engine: str = "keyword"
    score: float = 0.0


# --------------------------------------------------------------------------
# Language detection (lightweight, used by the keyword engine)
# --------------------------------------------------------------------------
_DEVANAGARI = re.compile(r"[ऀ-ॿ]")
_NEPALI_MARKERS = ("छ", "हो", "कहिले", "गर्नु", "हुन्छ", "कति", "मेरो", "तपाईं", "छैन", "को लागि")
_HINDI_MARKERS = ("है", "क्या", "कब", "कैसे", "मेरा", "मेरी", "आप", "नहीं", "के लिए", "हैं")
_SPANISH_MARKERS = ("¿", "cuándo", "cuanto", "cuánto", "hola", "gracias", "escuela", "qué", "dónde", "horario")


def detect_language(text: str, allowed: Sequence[str], default: str) -> str:
    lang = "en"
    if _DEVANAGARI.search(text or ""):
        ne = sum(text.count(m) for m in _NEPALI_MARKERS)
        hi = sum(text.count(m) for m in _HINDI_MARKERS)
        if ne > hi:
            lang = "ne"
        elif hi > ne:
            lang = "hi"
        else:
            lang = "ne" if "ne" in allowed else "hi"
    elif any(m in (text or "").lower() for m in _SPANISH_MARKERS):
        lang = "es"
    return lang if lang in allowed else default


# --------------------------------------------------------------------------
# Keyword engine
# --------------------------------------------------------------------------
_STOPWORDS = set(
    """a an the is are was were be been am i me my we our you your he she it its they them their this that these
    those of to in on at for from by with about as and or but if then so do does did can could would should will
    shall may might what when where which who whom why how there here please tell know want need any some much many
    hi hello hey sir madam mam maam dear ok okay school child son daughter kid kids"""
    .split()
)
_TOKEN = re.compile(r"[\wऀ-ॿ]+", re.UNICODE)

GREETING_WORDS = {"hi", "hello", "hey", "hii", "namaste", "namaskar", "नमस्ते", "नमस्कार", "hola", "good", "morning",
                  "afternoon", "evening", "greetings", "there", "sir", "madam", "dear"}
THANKS_WORDS = {"thanks", "thank", "you", "thx", "ty", "ok", "okay", "great", "dhanyabad", "dhanyawad", "धन्यवाद",
                "शुक्रिया", "gracias", "much", "so", "very", "noted", "got", "it", "👍", "🙏"}


def _stem(tok: str) -> str:
    if _DEVANAGARI.search(tok) or len(tok) <= 3:
        return tok
    for suf in ("ing", "es", "ed", "s"):
        if tok.endswith(suf) and len(tok) - len(suf) >= 3:
            return tok[: -len(suf)]
    return tok


def tokenize(text: str, keep_stopwords: bool = False) -> List[str]:
    toks = [t.lower() for t in _TOKEN.findall(text or "")]
    if not keep_stopwords:
        toks = [t for t in toks if t not in _STOPWORDS]
    return [_stem(t) for t in toks]


def classify_smalltalk(text: str) -> Optional[str]:
    raw = [t.lower() for t in _TOKEN.findall(text or "")]
    if not raw:
        return None
    if all(t in GREETING_WORDS for t in raw):
        return "greeting"
    if all(t in THANKS_WORDS for t in raw) and any(t in {"thanks", "thank", "thx", "ty", "dhanyabad", "dhanyawad", "धन्यवाद", "शुक्रिया", "gracias"} for t in raw):
        return "thanks"
    return None


class KeywordEngine:
    name = "keyword"
    THRESHOLD = 0.45

    def rank(self, question: str, faqs: Sequence[FaqItem]) -> List[tuple]:
        q_tokens = set(tokenize(question))
        if not q_tokens or not faqs:
            return []
        docs = []
        for f in faqs:
            q_part = set(tokenize(f.question))
            kw_part = set()
            for k in f.keywords:
                kw_part.update(tokenize(k))
            docs.append((f, q_part, kw_part))
        n = len(docs)
        df: Dict[str, int] = {}
        for _f, qp, kp in docs:
            for t in qp | kp:
                df[t] = df.get(t, 0) + 1

        def idf(t: str) -> float:
            return math.log((n + 1) / (df.get(t, 0) + 1)) + 1.0

        q_weight = sum(idf(t) for t in q_tokens)
        lowered = question.lower()
        ranked = []
        for f, qp, kp in docs:
            hit = 0.0
            for t in q_tokens:
                if t in kp:
                    hit += idf(t) * 1.3
                elif t in qp:
                    hit += idf(t)
            # Whole keyword phrase present in the message is a strong signal.
            phrase_bonus = 0.25 if any(len(k) > 3 and k.lower() in lowered for k in f.keywords) else 0.0
            score = min(1.0, hit / q_weight + phrase_bonus) if q_weight else 0.0
            ranked.append((score, f))
        ranked.sort(key=lambda x: x[0], reverse=True)
        return ranked

    def answer(self, question: str, school: SchoolContext, history: Optional[List[Dict]] = None) -> AnswerResult:
        lang = detect_language(question, school.languages, school.default_language)
        small = classify_smalltalk(question)
        if small:
            return AnswerResult(intent=small, answered=True, language=lang, engine=self.name, topic=small)
        ranked = self.rank(question, school.faqs)
        if ranked and ranked[0][0] >= self.THRESHOLD:
            score, best = ranked[0]
            return AnswerResult(
                intent="faq", answered=True, answer=best.answer, faq_ids=[best.id], topic=best.topic,
                language=lang, engine=self.name, score=round(score, 3),
            )
        top = ranked[0] if ranked else None
        return AnswerResult(
            intent="faq", answered=False, language=lang, engine=self.name,
            topic=top[1].topic if top and top[0] > 0.2 else None, score=round(top[0], 3) if top else 0.0,
        )

    def translate(self, text: str, lang: str) -> str:
        return text


# --------------------------------------------------------------------------
# OpenAI engine
# --------------------------------------------------------------------------
SYSTEM_PROMPT = """You are the official WhatsApp assistant of "{school_name}". You reply to parents.

STRICT RULES
1. Answer ONLY with information contained in the APPROVED FAQ entries provided. Do not use outside knowledge.
   Never guess or invent dates, times, fees, names, phone numbers, policies or any other detail.
2. If the FAQs do not clearly answer the question, set "answered": false and leave "answer" empty.
   Partial matches that do not answer what was asked count as NOT answered.
3. Urgent messages must NOT be answered: a sick or injured child, a child's safety (missing, abuse, threats,
   danger), bullying, or any complaint. For these set "urgent": true with a category
   ("medical", "safety", "bullying" or "complaint") and set "answered": false.
4. Detect the parent's language. Reply in that language if it is one of: {languages}.
   Otherwise reply in {default_language}. Translate FAQ content faithfully without adding facts.
5. Tone: {tone}. Keep replies short and suitable for WhatsApp (no markdown headings, no tables).
6. Pure greetings -> intent "greeting"; pure thanks/acknowledgements -> intent "thanks"; both with answered true and
   an empty answer (the system sends a fixed reply).
7. Earlier conversation messages are context only (to understand follow-up questions). They are not a source of facts.

Respond with a single JSON object:
{{"intent": "faq|greeting|thanks|other", "answered": true|false, "answer": "<reply text or empty>",
  "faq_ids": ["<ids of FAQ entries used>"], "topic": "<one or two word topic, e.g. fees, holidays, transport>",
  "language": "<ISO 639-1 code of your reply>", "urgent": true|false, "urgent_category": "<category or null>"}}"""


class OpenAIEngine:
    name = "openai"
    MAX_FAQS_IN_PROMPT = 40

    def __init__(self, api_key: str, model: str, transcribe_model: str = "whisper-1", client=None):
        if client is None:
            from openai import OpenAI

            client = OpenAI(api_key=api_key, timeout=30.0, max_retries=2)
        self.client = client
        self.model = model
        self.transcribe_model = transcribe_model
        self._fallback = KeywordEngine()

    def _select_faqs(self, question: str, history: Optional[List[Dict]], faqs: Sequence[FaqItem]) -> List[FaqItem]:
        if len(faqs) <= self.MAX_FAQS_IN_PROMPT:
            return list(faqs)
        context = question + " " + " ".join(h["body"] for h in (history or [])[-2:])
        ranked = self._fallback.rank(context, faqs)
        return [f for _s, f in ranked[: self.MAX_FAQS_IN_PROMPT]]

    def answer(self, question: str, school: SchoolContext, history: Optional[List[Dict]] = None) -> AnswerResult:
        faqs = self._select_faqs(question, history, school.faqs)
        allowed_ids = {f.id for f in faqs}
        langs = ", ".join(f"{LANGUAGE_NAMES.get(l, l)} ({l})" for l in school.languages)
        system = SYSTEM_PROMPT.format(
            school_name=school.name,
            languages=langs,
            default_language=f"{LANGUAGE_NAMES.get(school.default_language, school.default_language)} ({school.default_language})",
            tone="formal and polite" if school.tone == "formal" else "warm and friendly",
        )
        faq_block = json.dumps(
            [{"id": f.id, "question": f.question, "answer": f.answer, "topic": f.topic} for f in faqs], ensure_ascii=False
        )
        messages = [{"role": "system", "content": system}, {"role": "system", "content": f"APPROVED FAQ ENTRIES:\n{faq_block}"}]
        for h in (history or [])[-6:]:
            role = "user" if h["sender"] == "parent" else "assistant"
            messages.append({"role": role, "content": h["body"][:1000]})
        messages.append({"role": "user", "content": question[:2000]})

        try:
            resp = self.client.chat.completions.create(
                model=self.model, messages=messages, temperature=0, response_format={"type": "json_object"}
            )
            data = json.loads(resp.choices[0].message.content or "{}")
        except Exception as exc:  # network, auth, bad JSON...
            log.exception("OpenAI answer failed, falling back to keyword engine: %s", exc)
            result = self._fallback.answer(question, school, history)
            result.engine = "keyword-fallback"
            return result

        lang = str(data.get("language") or school.default_language)[:8]
        if lang not in school.languages:
            lang = school.default_language
        intent = data.get("intent") if data.get("intent") in ("faq", "greeting", "thanks", "other") else "faq"
        urgent = bool(data.get("urgent"))
        cited = [i for i in (data.get("faq_ids") or []) if i in allowed_ids]
        answer = (data.get("answer") or "").strip()
        answered = bool(data.get("answered")) and not urgent

        if intent in ("greeting", "thanks"):
            answered, answer, cited = True, "", []
        elif answered and (not cited or not answer):
            # Guardrail: an answer that does not cite an approved FAQ is treated as unanswered.
            log.warning("OpenAI returned an answer without valid FAQ citations; handing off")
            answered, answer = False, ""

        return AnswerResult(
            intent=intent, answered=answered, answer=answer if answered else "", faq_ids=cited,
            topic=(data.get("topic") or None), language=lang, urgent=urgent,
            urgent_category=data.get("urgent_category") if urgent else None, engine=self.name,
        )

    def translate(self, text: str, lang: str) -> str:
        if lang == "en" or not text:
            return text
        try:
            resp = self.client.chat.completions.create(
                model=self.model,
                temperature=0,
                messages=[
                    {"role": "system", "content": "Translate the user's text faithfully. Output only the translation."},
                    {"role": "user", "content": f"Target language: {LANGUAGE_NAMES.get(lang, lang)}\n\n{text}"},
                ],
            )
            return (resp.choices[0].message.content or text).strip()
        except Exception:
            log.exception("Translation failed")
            return text

    def transcribe(self, audio: bytes, mime: str) -> str:
        ext = {"audio/ogg": "ogg", "audio/webm": "webm", "audio/mpeg": "mp3", "audio/mp4": "m4a",
               "audio/wav": "wav", "audio/x-m4a": "m4a", "audio/aac": "m4a", "audio/amr": "amr"}.get(
            (mime or "").split(";")[0].strip(), "ogg")
        result = self.client.audio.transcriptions.create(model=self.transcribe_model, file=(f"voice.{ext}", audio))
        return (getattr(result, "text", "") or "").strip()


def get_engine():
    from ..platform import get_platform_settings

    settings = get_platform_settings()
    if settings["openai_api_key"]:
        return OpenAIEngine(settings["openai_api_key"], settings["openai_model"], settings["openai_transcribe_model"])
    return KeywordEngine()
