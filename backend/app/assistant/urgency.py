"""Keyword-based urgency detection (always runs first, before any AI).

Urgent topics per spec: a sick or injured child, safety, bullying, complaints.
The lists are deliberately broad: a false positive only means a human answers.
"""
import re
from dataclasses import dataclass
from typing import Dict, List, Optional

URGENT_KEYWORDS: Dict[str, List[str]] = {
    "medical": [
        # English
        "sick", "ill", "unwell", "fever", "injured", "injury", "hurt", "bleeding", "blood", "hospital",
        "ambulance", "accident", "vomit", "vomiting", "fainted", "faint", "unconscious", "allergic",
        "allergy reaction", "asthma attack", "seizure", "broken arm", "broken leg", "fracture", "emergency",
        # Hindi
        "बीमार", "बुखार", "चोट", "घायल", "अस्पताल", "एम्बुलेंस", "दुर्घटना", "खून", "उल्टी", "बेहोश", "आपातकाल",
        # Nepali
        "बिरामी", "ज्वरो", "घाइते", "अस्पताल", "दुर्घटना", "रगत", "बान्ता", "बेहोस", "आपतकाल", "आपतकालीन",
        # Spanish
        "enfermo", "enferma", "herido", "herida", "fiebre", "emergencia", "accidente",
    ],
    "safety": [
        "missing", "lost child", "not come home", "not home yet", "didn't come home", "kidnap", "kidnapped",
        "abduct", "abuse", "abused", "harass", "harassed", "harassment", "unsafe", "threat", "threatened",
        "violence", "violent", "weapon", "knife", "gun", "stranger", "molest", "touched inappropriately",
        "in danger", "dangerous",
        "लापता", "धमकी", "खतरा", "उत्पीड़न", "शोषण", "अपहरण",
        "हराए", "हराएको", "हरायो", "धम्की", "खतरा", "दुर्व्यवहार", "अपहरण",
        "peligro", "acoso sexual", "abuso", "desaparecido",
    ],
    "bullying": [
        "bully", "bullied", "bullying", "bullies", "ragging", "picking on", "beaten", "beat my", "hit my",
        "teasing", "mocking", "ganging up",
        "धमकाना", "धमकाते", "दादागिरी", "मारपीट", "रैगिंग",
        "हेप्ने", "हेप्छन्", "पिट्यो", "कुट्यो", "जिस्काउँछन्",
        "acoso", "intimidación", "matón",
    ],
    "complaint": [
        "complaint", "complain", "complaining", "unacceptable", "disappointed", "very unhappy", "not happy",
        "rude", "misbehaved", "misbehave", "negligence", "negligent", "report a teacher", "escalate",
        "शिकायत", "नाराज", "लापरवाही",
        "उजुरी", "गुनासो", "असन्तुष्ट", "लापरबाही",
        "queja", "reclamo", "inaceptable",
    ],
}

_DEVANAGARI = re.compile(r"[ऀ-ॿ]")


@dataclass
class UrgencyResult:
    is_urgent: bool
    category: Optional[str] = None
    matched: Optional[str] = None


def _compile() -> List[tuple]:
    patterns = []
    for category, words in URGENT_KEYWORDS.items():
        for w in words:
            if _DEVANAGARI.search(w):
                # \b does not work well for Devanagari; use plain substring matching.
                patterns.append((category, w, re.compile(re.escape(w))))
            else:
                patterns.append((category, w, re.compile(r"(?<!\w)" + re.escape(w.lower()) + r"(?!\w)")))
    return patterns


_PATTERNS = _compile()


def detect_urgency(text: str) -> UrgencyResult:
    if not text:
        return UrgencyResult(False)
    lowered = text.lower()
    for category, word, pattern in _PATTERNS:
        if pattern.search(lowered):
            return UrgencyResult(True, category, word)
    return UrgencyResult(False)
