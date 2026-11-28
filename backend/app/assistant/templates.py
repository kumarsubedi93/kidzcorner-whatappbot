"""Fixed (non-AI) replies. These are never generated, so they can't invent facts."""
from typing import Dict

TEMPLATES: Dict[str, Dict[str, str]] = {
    "handoff": {
        "en": "I've passed your question to the school office. A staff member will reply here soon.",
        "hi": "मैंने आपका प्रश्न स्कूल कार्यालय को भेज दिया है। स्टाफ का कोई सदस्य जल्द ही यहाँ जवाब देगा।",
        "ne": "मैले तपाईंको प्रश्न विद्यालयको कार्यालयमा पठाएको छु। कर्मचारीले छिट्टै यहीँ जवाफ दिनुहुनेछ।",
        "es": "He enviado tu pregunta a la oficina de la escuela. Un miembro del personal responderá aquí pronto.",
    },
    "handoff_closed": {
        "en": "I've passed your question to the school office. The office is closed right now, so you can expect a reply {when}.",
        "hi": "मैंने आपका प्रश्न स्कूल कार्यालय को भेज दिया है। कार्यालय अभी बंद है, आपको जवाब {when} तक मिलेगा।",
        "ne": "मैले तपाईंको प्रश्न विद्यालयको कार्यालयमा पठाएको छु। कार्यालय अहिले बन्द छ, जवाफ {when} सम्म आउनेछ।",
        "es": "He enviado tu pregunta a la oficina de la escuela. La oficina está cerrada ahora; recibirás respuesta {when}.",
    },
    "urgent": {
        "en": "This sounds important, so I've passed it to the school staff right away. If a child is in immediate danger, please call the school or emergency services directly.",
        "hi": "यह महत्वपूर्ण लगता है, इसलिए मैंने इसे तुरंत स्कूल स्टाफ को भेज दिया है। यदि कोई बच्चा तत्काल खतरे में है, तो कृपया सीधे स्कूल या आपातकालीन सेवाओं को कॉल करें।",
        "ne": "यो महत्वपूर्ण देखिन्छ, त्यसैले मैले तुरुन्तै विद्यालयका कर्मचारीलाई पठाएको छु। बच्चा तत्काल खतरामा भए कृपया सिधै विद्यालय वा आपतकालीन सेवामा फोन गर्नुहोस्।",
        "es": "Esto parece importante, así que lo he enviado al personal de la escuela de inmediato. Si un niño está en peligro inmediato, llama directamente a la escuela o a emergencias.",
    },
    "unsupported": {
        "en": "Sorry, I can only read text messages and voice notes. I've passed your message to the school office.",
        "hi": "क्षमा करें, मैं केवल टेक्स्ट संदेश और वॉइस नोट पढ़ सकता हूँ। मैंने आपका संदेश स्कूल कार्यालय को भेज दिया है।",
        "ne": "माफ गर्नुहोस्, म टेक्स्ट सन्देश र भ्वाइस नोट मात्र बुझ्न सक्छु। मैले तपाईंको सन्देश विद्यालयको कार्यालयमा पठाएको छु।",
        "es": "Lo siento, solo puedo leer mensajes de texto y notas de voz. He enviado tu mensaje a la oficina de la escuela.",
    },
    "voice_failed": {
        "en": "Sorry, I couldn't understand that voice note. I've passed it to the school office.",
        "hi": "क्षमा करें, मैं वह वॉइस नोट समझ नहीं सका। मैंने इसे स्कूल कार्यालय को भेज दिया है।",
        "ne": "माफ गर्नुहोस्, मैले त्यो भ्वाइस नोट बुझ्न सकिनँ। मैले यसलाई विद्यालयको कार्यालयमा पठाएको छु।",
        "es": "Lo siento, no pude entender esa nota de voz. La he enviado a la oficina de la escuela.",
    },
    "thanks": {
        "en": "You're welcome! Feel free to ask if you have any other questions.",
        "hi": "आपका स्वागत है! कोई और प्रश्न हो तो पूछें।",
        "ne": "स्वागत छ! अरू कुनै प्रश्न भए सोध्नुहोस्।",
        "es": "¡De nada! Si tienes otra pregunta, aquí estoy.",
    },
}

FORMAL_EN_OVERRIDES = {
    "thanks": "You are most welcome. Please let us know if you have any further questions.",
}


def render(key: str, lang: str, tone: str = "friendly", **kwargs) -> str:
    """Return the template in ``lang`` (falls back to English)."""
    options = TEMPLATES[key]
    if lang == "en" and tone == "formal" and key in FORMAL_EN_OVERRIDES:
        text = FORMAL_EN_OVERRIDES[key]
    else:
        text = options.get(lang) or options["en"]
    return text.format(**kwargs) if kwargs else text


def has_language(key: str, lang: str) -> bool:
    return lang in TEMPLATES[key]
