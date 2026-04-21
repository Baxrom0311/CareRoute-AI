from __future__ import annotations

import json
import math
import re
import uuid
from copy import deepcopy
from pathlib import Path

from deepseek_triage import DeepSeekTriageClient
from google_places import fetch_google_places


DATA_DIR = Path(__file__).with_name("data")
CLINICS = json.loads((DATA_DIR / "clinics.json").read_text(encoding="utf-8"))


CATEGORY_LABELS = {
    "general": "Umumiy terapevtik holat",
    "respiratory": "Nafas yo'llari",
    "cardiac": "Yurak-qon tomir",
    "neuro": "Nevrologik",
    "gi": "Ovqat hazm qilish tizimi",
    "dental": "Tish va og'iz bo'shlig'i",
    "dermatology": "Teri va allergik alomatlar",
    "urinary": "Siydik yo'llari",
    "musculoskeletal": "Suyak-bo'g'im va jarohat",
    "mental_health": "Ruhiy salomatlik",
}


SPECIALIST_LABELS = {
    "family_physician": "Terapevt / Family doctor",
    "pulmonology": "Pulmonolog",
    "cardiology": "Kardiolog",
    "neurology": "Nevrolog",
    "gastroenterology": "Gastroenterolog",
    "dentistry": "Stomatolog",
    "dermatology": "Dermatolog",
    "otolaryngology": "LOR / ENT",
    "urology": "Urolog",
    "orthopedics": "Ortoped yoki travmatolog",
    "psychiatry": "Psixiatr yoki klinik psixolog",
    "general_surgery": "Umumiy jarroh",
    "emergency": "Shoshilinch yordam bo'limi",
    "pediatrics": "Pediatr",
}


URGENCY_META = {
    "emergency": {
        "label": "Shoshilinch yordam kerak",
        "tone": "critical",
    },
    "urgent_today": {
        "label": "Bugun ko'rik kerak",
        "tone": "high",
    },
    "doctor_24_72h": {
        "label": "24-72 soat ichida shifokor ko'rigi kerak",
        "tone": "medium",
    },
    "routine_specialist": {
        "label": "Rejalashtirilgan mutaxassis ko'rigi",
        "tone": "low",
    },
    "self_care": {
        "label": "Uy sharoitida kuzatish mumkin, ammo ehtiyot bo'ling",
        "tone": "calm",
    },
}


QUESTION_LIBRARY = {
    "duration": {
        "prompt": "Bu alomat qachondan beri davom etyapti? Masalan: 2 soat, 3 kun, 2 hafta.",
        "type": "duration",
        "label": "Davomiyligi",
    },
    "severity": {
        "prompt": "Og'riq yoki noqulaylik darajasi 0 dan 10 gacha nechchi?",
        "type": "severity",
        "label": "Kuch darajasi",
    },
    "age": {
        "prompt": "Yoshingiz nechada?",
        "type": "age",
        "label": "Yosh",
    },
    "breathing_difficulty": {
        "prompt": "Nafas olish qiyinlashganmi yoki havo yetmayotgandek bo'lyaptimi?",
        "type": "boolean",
        "label": "Nafas qisilishi",
    },
    "fever": {
        "prompt": "Isitma, titroq yoki tana harorati ko'tarilishi bo'ldimi?",
        "type": "boolean",
        "label": "Isitma",
    },
    "cough_pattern": {
        "prompt": "Yo'tal quruqmi yoki balg'am bormi? Ko'krakda siqilish ham bormi?",
        "type": "text",
        "label": "Yo'tal turi",
    },
    "sore_throat_or_runny_nose": {
        "prompt": "Tomoq og'rig'i, burun oqishi yoki bitishi ham bormi?",
        "type": "boolean",
        "label": "Shamollash alomatlari",
    },
    "wheeze_trigger": {
        "prompt": "Xirillash, chang, sovuq havo, yugurish yoki allergiyadan keyin kuchayadimi?",
        "type": "text",
        "label": "Nafas triggerlari",
    },
    "chest_pain_nature": {
        "prompt": "Ko'krak og'rig'i bosuvchi, sanchuvchi yoki chap qo'l/jag'ga tarqalayaptimi?",
        "type": "text",
        "label": "Ko'krak og'rig'i xususiyati",
    },
    "chest_pain_trigger": {
        "prompt": "Og'riq yurishda, zo'riqishda, chuqur nafasda yoki ovqatdan keyin kuchayadimi?",
        "type": "text",
        "label": "Ko'krak og'rig'i triggeri",
    },
    "sweating_or_nausea": {
        "prompt": "Ko'p terlash, ko'ngil aynishi yoki kuchli holsizlik qo'shildimi?",
        "type": "boolean",
        "label": "Qo'shimcha yurak belgisi",
    },
    "weakness_or_speech": {
        "prompt": "Bir tomonlama kuchsizlik, yuz qiyshayishi yoki gapirish qiyinlashishi bo'ldimi?",
        "type": "boolean",
        "label": "Nevrologik ogohlantirish",
    },
    "sudden_onset": {
        "prompt": "Bu holat to'satdan boshlandimi? Masalan, birdan kuchli bosh og'riq yoki bosh aylanish bo'ldimi?",
        "type": "boolean",
        "label": "To'satdan boshlanish",
    },
    "consciousness_change": {
        "prompt": "Hushdan ketish, tutqanoq yoki chalkashlik bo'ldimi?",
        "type": "boolean",
        "label": "Hush va ong holati",
    },
    "headache_features": {
        "prompt": "Bosh og'rig'i bir tomondami, urib turadigandekmi, yorug'lik yoki ovoz bezovta qilyaptimi?",
        "type": "text",
        "label": "Bosh og'rig'i xususiyati",
    },
    "pain_location": {
        "prompt": "Og'riq qayerda? O'ng past qorin, yuqori qorin, butun qorin yoki boshqa joymi?",
        "type": "text",
        "label": "Og'riq joyi",
    },
    "vomiting_or_diarrhea": {
        "prompt": "Qusish, ich ketish yoki suv icha olmay qolish bo'ldimi?",
        "type": "boolean",
        "label": "Qusish yoki ich ketish",
    },
    "blood_in_stool": {
        "prompt": "Qonda aralash qusish, qora najas yoki qon ketish bo'ldimi?",
        "type": "boolean",
        "label": "Qon ketish belgisi",
    },
    "appetite_loss": {
        "prompt": "Ishtaha yo'qolishi yoki ovqat yeganda holat yomonlashishi bormi?",
        "type": "boolean",
        "label": "Ishtaha pasayishi",
    },
    "dental_trauma": {
        "prompt": "Tish sinishi, yorilishi, qattiq narsaga urilishi yoki yaqinda stomatologik jarayon bo'lganmi?",
        "type": "boolean",
        "label": "Tish jarohati",
    },
    "dental_swelling": {
        "prompt": "Milk shishi, yuz shishi, yiring ta'mi yoki og'izni to'liq ochishda qiyinchilik bormi?",
        "type": "boolean",
        "label": "Dental shish yoki infeksiya belgisi",
    },
    "dental_hot_cold": {
        "prompt": "Issiq, sovuq yoki shirin narsada og'riq kuchayadimi, yoki o'zi puls berib turadimi?",
        "type": "text",
        "label": "Dental triggerlar",
    },
    "dental_bleeding": {
        "prompt": "Milk qonashi yoki og'iz ichida faol qon ketish bormi?",
        "type": "boolean",
        "label": "Milk qonashi",
    },
    "rash_character": {
        "prompt": "Toshma qichishyaptimi, og'riyaptimi yoki tez tarqalyaptimi?",
        "type": "text",
        "label": "Toshma tavsifi",
    },
    "swelling_breathing": {
        "prompt": "Lab, til yoki tomoq shishishi, yoki nafas qisilishi ham qo'shildimi?",
        "type": "boolean",
        "label": "Allergik xavf belgisi",
    },
    "urination_pain": {
        "prompt": "Siyganda achishish, tez-tez siyish yoki pastki qorin og'rig'i bormi?",
        "type": "boolean",
        "label": "Siydik bilan bog'liq og'riq",
    },
    "flank_pain": {
        "prompt": "Bel yonida kuchli og'riq yoki isitma bilan birga bo'lyaptimi?",
        "type": "boolean",
        "label": "Buyrak og'rig'i ehtimoli",
    },
    "injury_history": {
        "prompt": "Yaqinda yiqilish, urilish yoki sport jarohati bo'lganmi?",
        "type": "boolean",
        "label": "Jarohat tarixi",
    },
    "swelling_deformity": {
        "prompt": "Shish, qizarish yoki shakl o'zgarishi ko'rinyaptimi?",
        "type": "boolean",
        "label": "Shish yoki deformatsiya",
    },
    "weight_bearing": {
        "prompt": "Oyog'ingizga bosib yura olyapsizmi yoki qo'lni erkin harakatlantira olyapsizmi?",
        "type": "boolean",
        "label": "Harakat imkoniyati",
    },
    "stress_or_panic": {
        "prompt": "Bu holat stress, vahima, yurak urishi tezlashishi yoki kuchli xavotir bilan bog'liqdek tuyuladimi?",
        "type": "boolean",
        "label": "Stress yoki vahima belgisi",
    },
    "safety_check": {
        "prompt": "Hozir o'zingizga zarar yetkazish fikri, vahima xuruji yoki juda kuchli bezovtalik bormi?",
        "type": "boolean",
        "label": "Xavfsizlik tekshiruvi",
    },
    "sleep_or_function": {
        "prompt": "Bu holat uyquga, ishga yoki kundalik faoliyatingizga jiddiy xalaqit beryaptimi?",
        "type": "boolean",
        "label": "Kundalik hayotga ta'siri",
    },
    "chronic_conditions": {
        "prompt": "Doimiy kasalliklar, homiladorlik, allergiya yoki doim ichadigan dorilar bormi?",
        "type": "text",
        "label": "Qo'shimcha xavf omillari",
    },
}


CATEGORY_KEYWORDS = {
    "respiratory": ["yo'tal", "nafas", "balg'am", "tomoq", "burun", "wheez", "cough", "breath", "sore throat"],
    "cardiac": ["ko'krak", "ko'krag", "yurak", "bosim", "chap qo'l", "chest pain", "palpitation", "heart"],
    "neuro": ["bosh og'riq", "bosh aylanish", "uyush", "gapirish", "falaj", "migraine", "vision", "numb", "seizure"],
    "gi": ["qorin", "ko'ngil ayn", "qus", "ich ket", "stomach", "abdominal", "diarrhea", "constipation"],
    "dental": ["tish", "milk", "stomat", "og'iz", "jag' tish", "tooth", "gum", "dental", "cavity", "molar"],
    "dermatology": ["toshma", "rash", "qichish", "allerg", "teri", "itch", "swelling"],
    "urinary": ["siydik", "buyrak", "achi", "urination", "urine", "kidney", "flank"],
    "musculoskeletal": ["bo'g'im", "suyak", "bel", "oyoq", "qo'l", "shish", "injury", "back pain", "sprain"],
    "mental_health": ["xavotir", "vahima", "depress", "uyqu", "panic", "anxiety", "suicide", "o'zimga zarar"],
}


CONDITION_DEFS = {
    "viral_uri": {
        "label": "Virusli shamollash / yuqori nafas yo'li infeksiyasi",
        "category": "respiratory",
        "specialist": "family_physician",
        "summary": "Yo'tal, tomoq-burun alomatlari va o'rtacha isitma bilan kechadigan holatlar guruhi.",
        "question_weights": {
            "duration": 5,
            "severity": 4,
            "sore_throat_or_runny_nose": 6,
            "fever": 5,
            "breathing_difficulty": 4,
            "cough_pattern": 4,
            "age": 2,
            "chronic_conditions": 2,
        },
    },
    "pneumonia_lower_resp": {
        "label": "Pastki nafas yo'li infeksiyasi / pnevmoniya ehtimoli",
        "category": "respiratory",
        "specialist": "pulmonology",
        "summary": "Isitma, balg'amli yo'tal, nafas qisilishi yoki ko'krakdagi og'riq bilan kechishi mumkin.",
        "question_weights": {
            "duration": 5,
            "severity": 5,
            "fever": 6,
            "breathing_difficulty": 7,
            "cough_pattern": 6,
            "age": 2,
            "chronic_conditions": 3,
        },
    },
    "asthma_bronchospasm": {
        "label": "Astmatik bronxospazm / xirillash xuruji",
        "category": "respiratory",
        "specialist": "pulmonology",
        "summary": "Nafas qisishi, xirillash va triggerlar bilan bog'liq bronxlar torayishi holati.",
        "question_weights": {
            "duration": 4,
            "severity": 5,
            "breathing_difficulty": 7,
            "wheeze_trigger": 7,
            "fever": 3,
            "cough_pattern": 5,
            "chronic_conditions": 4,
        },
    },
    "acute_coronary_syndrome": {
        "label": "Yurak bilan bog'liq xavfli ko'krak og'rig'i",
        "category": "cardiac",
        "specialist": "cardiology",
        "summary": "Bosuvchi ko'krak og'rig'i, nafas qisilishi, terlash yoki qo'l-jag'ga tarqalish bilan xavfli ko'rinadi.",
        "question_weights": {
            "duration": 5,
            "severity": 6,
            "chest_pain_nature": 8,
            "chest_pain_trigger": 6,
            "breathing_difficulty": 7,
            "sweating_or_nausea": 7,
            "age": 4,
            "chronic_conditions": 4,
        },
    },
    "reflux_or_chest_wall_pain": {
        "label": "Refluks yoki mushak-devor og'rig'i",
        "category": "cardiac",
        "specialist": "family_physician",
        "summary": "Ko'krakdagi yonish yoki sanchish ko'pincha yurakdan tashqari sabablarga ham to'g'ri keladi.",
        "question_weights": {
            "duration": 4,
            "severity": 4,
            "chest_pain_nature": 7,
            "chest_pain_trigger": 7,
            "breathing_difficulty": 4,
            "sweating_or_nausea": 5,
            "age": 2,
        },
    },
    "migraine_tension": {
        "label": "Migren yoki kuchlanish tipidagi bosh og'rig'i",
        "category": "neuro",
        "specialist": "neurology",
        "summary": "Bir tomonlama, urib turadigan yoki yorug'likka sezgir bosh og'rig'i ushbu guruhga kirishi mumkin.",
        "question_weights": {
            "duration": 5,
            "severity": 5,
            "headache_features": 7,
            "sudden_onset": 5,
            "weakness_or_speech": 6,
            "consciousness_change": 5,
            "age": 2,
        },
    },
    "stroke_like_event": {
        "label": "Insultga o'xshash nevrologik holat",
        "category": "neuro",
        "specialist": "neurology",
        "summary": "To'satdan kuchsizlik, gapirish qiyinlashishi yoki yuz qiyshayishi shoshilinch ko'rik talab qiladi.",
        "question_weights": {
            "duration": 4,
            "severity": 4,
            "weakness_or_speech": 8,
            "sudden_onset": 7,
            "consciousness_change": 7,
            "age": 4,
        },
    },
    "appendicitis": {
        "label": "Appenditsit ehtimoli",
        "category": "gi",
        "specialist": "general_surgery",
        "summary": "O'ng past qorin og'rig'i, ishtaha yo'qolishi va qusish bilan birga ketsa appenditsit ehtimoli ko'riladi.",
        "question_weights": {
            "duration": 5,
            "severity": 5,
            "pain_location": 8,
            "vomiting_or_diarrhea": 5,
            "appetite_loss": 6,
            "fever": 4,
            "age": 2,
        },
    },
    "gastroenteritis": {
        "label": "Gastroenterit / oshqozon-ichak infeksiyasi",
        "category": "gi",
        "specialist": "family_physician",
        "summary": "Qusish, ich ketish, isitma va qorin noqulayligi bilan kechadigan infeksion holat.",
        "question_weights": {
            "duration": 5,
            "severity": 4,
            "pain_location": 4,
            "vomiting_or_diarrhea": 8,
            "blood_in_stool": 6,
            "fever": 5,
            "age": 2,
        },
    },
    "tooth_decay_or_pulpitis": {
        "label": "Karies yoki tish nervi yallig'lanishi ehtimoli",
        "category": "dental",
        "specialist": "dentistry",
        "summary": "Tishda kuchli og'riq, issiq-sovuq sezgirligi yoki puls berib turadigan og'riq ko'pincha tish ichki qismi zararlanishiga mos keladi.",
        "question_weights": {
            "duration": 5,
            "severity": 5,
            "dental_hot_cold": 8,
            "dental_trauma": 5,
            "dental_swelling": 6,
            "dental_bleeding": 4,
            "age": 2,
            "chronic_conditions": 2,
        },
    },
    "dental_abscess_or_infection": {
        "label": "Dental abscess yoki milk infeksiyasi ehtimoli",
        "category": "dental",
        "specialist": "dentistry",
        "summary": "Milk yoki yuz shishi, pulsatsion og'riq, isitma yoki yiring ta'mi infeksiya ehtimolini oshiradi.",
        "question_weights": {
            "duration": 5,
            "severity": 5,
            "dental_swelling": 8,
            "fever": 6,
            "dental_hot_cold": 5,
            "dental_bleeding": 4,
            "age": 2,
            "chronic_conditions": 2,
        },
    },
    "broken_tooth_or_dental_trauma": {
        "label": "Singan tish yoki dental travma",
        "category": "dental",
        "specialist": "dentistry",
        "summary": "Tish sinishi, yorilishi yoki jarohatdan keyingi o'tkir og'riq stomatolog ko'rigini talab qilishi mumkin.",
        "question_weights": {
            "duration": 4,
            "severity": 5,
            "dental_trauma": 9,
            "dental_bleeding": 6,
            "dental_swelling": 6,
            "dental_hot_cold": 4,
            "age": 2,
        },
    },
    "allergic_hives": {
        "label": "Allergik toshma / eshakemi",
        "category": "dermatology",
        "specialist": "dermatology",
        "summary": "Qichishuvchi toshma, allergen yoki shish bilan bog'liq teri reaksiyasi bo'lishi mumkin.",
        "question_weights": {
            "duration": 4,
            "severity": 4,
            "rash_character": 7,
            "swelling_breathing": 7,
            "fever": 4,
            "chronic_conditions": 3,
        },
    },
    "dermatitis_eczema": {
        "label": "Dermatit / ekzema",
        "category": "dermatology",
        "specialist": "dermatology",
        "summary": "Ko'proq uzoq davom etadigan qichishuvchi yoki qaytalanuvchi teri yallig'lanishi.",
        "question_weights": {
            "duration": 5,
            "severity": 4,
            "rash_character": 7,
            "swelling_breathing": 4,
            "fever": 3,
            "chronic_conditions": 4,
        },
    },
    "uti": {
        "label": "Siydik yo'li infeksiyasi",
        "category": "urinary",
        "specialist": "urology",
        "summary": "Siyganda achishish, tez-tez siyish va pastki qorin noqulayligi bilan kelishi mumkin.",
        "question_weights": {
            "duration": 4,
            "severity": 4,
            "urination_pain": 8,
            "flank_pain": 5,
            "fever": 4,
            "chronic_conditions": 3,
        },
    },
    "kidney_infection_or_stone": {
        "label": "Buyrak infeksiyasi yoki tosh ehtimoli",
        "category": "urinary",
        "specialist": "urology",
        "summary": "Bel yonidagi kuchli og'riq, isitma yoki siydik bilan bog'liq og'riq yuqoriroq xavfga ishora qiladi.",
        "question_weights": {
            "duration": 4,
            "severity": 5,
            "urination_pain": 5,
            "flank_pain": 8,
            "fever": 5,
            "chronic_conditions": 3,
        },
    },
    "sprain_strain": {
        "label": "Cho'zilish yoki yengil mushak-bo'g'im jarohati",
        "category": "musculoskeletal",
        "specialist": "orthopedics",
        "summary": "Jarohatdan keyingi og'riq, ammo vazn bera olish va kuchli deformatsiya bo'lmasligi bilan xarakterlanadi.",
        "question_weights": {
            "duration": 4,
            "severity": 4,
            "injury_history": 8,
            "swelling_deformity": 5,
            "weight_bearing": 7,
            "chronic_conditions": 2,
        },
    },
    "fracture_or_joint_injury": {
        "label": "Sinish yoki jiddiy bo'g'im jarohati",
        "category": "musculoskeletal",
        "specialist": "orthopedics",
        "summary": "Deformatsiya, kuchli shish yoki umuman bosib bo'lmasligi jiddiy jarohatga mos keladi.",
        "question_weights": {
            "duration": 4,
            "severity": 5,
            "injury_history": 7,
            "swelling_deformity": 8,
            "weight_bearing": 8,
        },
    },
    "panic_or_anxiety": {
        "label": "Vahima xuruji yoki tashvish holati",
        "category": "mental_health",
        "specialist": "psychiatry",
        "summary": "Stress, vahima, yurak urishi tezlashishi va funksiyaga ta'sir qilish bilan namoyon bo'lishi mumkin.",
        "question_weights": {
            "duration": 4,
            "severity": 4,
            "stress_or_panic": 8,
            "sleep_or_function": 6,
            "safety_check": 8,
            "breathing_difficulty": 4,
            "chronic_conditions": 3,
        },
    },
    "general_viral_illness": {
        "label": "Umumiy virusli holat",
        "category": "general",
        "specialist": "family_physician",
        "summary": "Isitma, holsizlik va umumiy yomon his bilan keladigan ko'plab oddiy virusli holatlar shu guruhga tushadi.",
        "question_weights": {
            "duration": 5,
            "severity": 4,
            "fever": 6,
            "age": 2,
            "chronic_conditions": 4,
        },
    },
}


CITY_OPTIONS = [
    {"city": "Tashkent", "country": "Uzbekistan", "latitude": 41.3111, "longitude": 69.2797},
    {"city": "Samarkand", "country": "Uzbekistan", "latitude": 39.6542, "longitude": 66.9597},
    {"city": "Istanbul", "country": "Turkey", "latitude": 41.0082, "longitude": 28.9784},
    {"city": "Dubai", "country": "United Arab Emirates", "latitude": 25.2048, "longitude": 55.2708},
    {"city": "London", "country": "United Kingdom", "latitude": 51.5072, "longitude": -0.1276},
    {"city": "New York", "country": "United States", "latitude": 40.7128, "longitude": -74.0060},
    {"city": "Seoul", "country": "South Korea", "latitude": 37.5665, "longitude": 126.9780},
    {"city": "Singapore", "country": "Singapore", "latitude": 1.3521, "longitude": 103.8198},
]


STARTER_PROMPTS = [
    "3 kundan beri yo'tal, tomog'im og'riyapti va isitmam bor",
    "Ko'kragim bosib og'riyapti va nafasim qisilyapti",
    "Boshim bir tomondan qattiq og'riyapti va yorug'lik bezovta qilyapti",
    "Qornimning o'ng past tomoni og'riyapti va ko'nglim ayniyapti",
    "Tishim sinib qolgan va juda og'riyapti",
]


YES_WORDS = {"ha", "bor", "bo'ldi", "yes", "true", "qisilyapti", "qiyin", "tarqaldi", "kuchaydi"}
NO_WORDS = {"yo'q", "yoq", "emas", "none", "no", "kuzatilmagan"}


def normalize_text(text: str) -> str:
    cleaned = text.lower().replace("’", "'").strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned


def parse_yes_no(text: str):
    lowered = normalize_text(text)
    if any(word in lowered for word in YES_WORDS):
        return True
    if any(word in lowered for word in NO_WORDS):
        return False
    return None


def parse_age(text: str):
    match = re.search(r"\b(\d{1,3})\b", text)
    if not match:
        return None
    age = int(match.group(1))
    if 0 < age < 120:
        return age
    return None


def parse_severity(text: str):
    match = re.search(r"\b(10|[0-9])\b", text)
    if match:
        return int(match.group(1))

    lowered = normalize_text(text)
    if any(word in lowered for word in ["juda kuchli", "chidab bo'lmas", "severe", "terrible"]):
        return 9
    if any(word in lowered for word in ["kuchli", "strong", "bad"]):
        return 7
    if any(word in lowered for word in ["o'rtacha", "medium", "moderate"]):
        return 5
    if any(word in lowered for word in ["yengil", "mild", "sal"]):
        return 3
    return None


def parse_duration(text: str):
    lowered = normalize_text(text)
    match = re.search(r"(\d+)\s*(daqiqa|minut|soat|kun|hafta|oy|yil)", lowered)
    if match:
        amount = int(match.group(1))
        unit = match.group(2)
        unit_map = {
            "daqiqa": ("minute", amount),
            "minut": ("minute", amount),
            "soat": ("hour", amount),
            "kun": ("day", amount),
            "hafta": ("week", amount),
            "oy": ("month", amount),
            "yil": ("year", amount),
        }
        normalized_unit, normalized_amount = unit_map[unit]
        return {
            "amount": normalized_amount,
            "unit": normalized_unit,
            "label": f"{amount} {unit}",
        }

    shortcuts = {
        "bugun": {"amount": 1, "unit": "day", "label": "bugundan beri"},
        "kecha": {"amount": 2, "unit": "day", "label": "kechadan beri"},
        "bir necha kun": {"amount": 3, "unit": "day", "label": "bir necha kundan beri"},
    }
    for key, value in shortcuts.items():
        if key in lowered:
            return value
    return None


def parse_value(question_id: str, raw_text: str):
    qtype = QUESTION_LIBRARY[question_id]["type"]
    if qtype == "boolean":
        return parse_yes_no(raw_text)
    if qtype == "age":
        return parse_age(raw_text)
    if qtype == "severity":
        return parse_severity(raw_text)
    if qtype == "duration":
        return parse_duration(raw_text)
    return raw_text.strip()


def answer_value(state: dict, question_id: str):
    return state["answers"].get(question_id, {}).get("value")


def answer_raw(state: dict, question_id: str) -> str:
    return normalize_text(state["answers"].get(question_id, {}).get("raw", ""))


def answer_is_complete(state: dict, question_id: str) -> bool:
    answer = state["answers"].get(question_id)
    if not answer:
        return False
    qtype = QUESTION_LIBRARY[question_id]["type"]
    if qtype == "text":
        return bool(answer.get("raw", "").strip())
    return answer.get("value") is not None


def answered_question_ids(state: dict) -> set[str]:
    return {question_id for question_id in state["answers"] if answer_is_complete(state, question_id)}


def answered_count(state: dict) -> int:
    return len(answered_question_ids(state))


def truthy_answer(state: dict, question_id: str) -> bool:
    return answer_value(state, question_id) is True


def falsey_answer(state: dict, question_id: str) -> bool:
    return answer_value(state, question_id) is False


def age_value(state: dict):
    value = answer_value(state, "age")
    if isinstance(value, int):
        return value
    return None


def severity_value(state: dict):
    value = answer_value(state, "severity")
    if isinstance(value, int):
        return value
    return None


def duration_value(state: dict):
    value = answer_value(state, "duration")
    if isinstance(value, dict):
        return value
    return None


def duration_bucket(duration: dict | None):
    if not duration:
        return None
    unit = duration["unit"]
    amount = duration["amount"]
    if unit in {"minute", "hour"}:
        return "acute"
    if unit == "day" and amount <= 3:
        return "acute"
    if unit == "week" and amount <= 2:
        return "subacute"
    if unit in {"month", "year"} or (unit == "week" and amount > 2):
        return "chronic"
    return "subacute"


def full_user_text(state: dict) -> str:
    chunks = [item["content"] for item in state["transcript"] if item["role"] == "user"]
    return normalize_text(" ".join(chunks))


def contains_any(text: str, patterns: list[str]):
    return any(pattern in text for pattern in patterns)


def detect_primary_category(text: str):
    lowered = normalize_text(text)
    scores = {category: 0 for category in CATEGORY_KEYWORDS}

    for category, keywords in CATEGORY_KEYWORDS.items():
        for keyword in keywords:
            if keyword in lowered:
                scores[category] += 1

    if ("ko'krak" in lowered or "ko'krag" in lowered) and "nafas" in lowered:
        scores["cardiac"] += 2
        scores["respiratory"] += 1
    if "bosh og'riq" in lowered and "ko'ngil ayn" in lowered:
        scores["neuro"] += 2
    if "toshma" in lowered and "nafas" in lowered:
        scores["dermatology"] += 2
    if "tish" in lowered or "milk" in lowered or "dent" in lowered:
        scores["dental"] += 3

    category, score = max(scores.items(), key=lambda item: item[1])
    return category if score > 0 else "general"


def haversine_km(lat1, lon1, lat2, lon2):
    radius_km = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return radius_km * c


def clinic_matches_specialist(clinic: dict, specialist_key: str):
    if specialist_key in clinic["specialties"]:
        return True
    if specialist_key == "family_physician":
        return "family_physician" in clinic["specialties"]
    fallback_map = {
        "pulmonology": ["family_physician"],
        "cardiology": ["family_physician", "emergency"],
        "neurology": ["family_physician", "emergency"],
        "gastroenterology": ["family_physician"],
        "dentistry": ["family_physician"],
        "dermatology": ["family_physician"],
        "otolaryngology": ["family_physician"],
        "urology": ["family_physician"],
        "orthopedics": ["family_physician", "emergency"],
        "psychiatry": ["family_physician"],
        "general_surgery": ["emergency", "family_physician"],
        "pediatrics": ["family_physician"],
        "emergency": ["emergency"],
    }
    return any(fallback in clinic["specialties"] for fallback in fallback_map.get(specialist_key, []))


def recommend_clinics(location: dict, specialist_key: str, urgency: str):
    google_places = fetch_google_places(location, specialist_key, urgency, limit=3)
    if google_places:
        return google_places

    ranked = []
    location_data = location or {}
    city = location_data.get("city")
    country = location_data.get("country")
    latitude = location_data.get("latitude")
    longitude = location_data.get("longitude")

    if location_data.get("mode") == "browser" and latitude is not None and longitude is not None:
        city = None
        country = None

    for clinic in deepcopy(CLINICS):
        score = clinic["rating"]
        if clinic_matches_specialist(clinic, specialist_key):
            score += 3.0
        if urgency == "emergency" and "emergency" in clinic["specialties"]:
            score += 3.0
        if city and clinic["city"].lower() == city.lower():
            score += 2.0
        if country and clinic["country"].lower() == country.lower():
            score += 1.0
        if latitude is not None and longitude is not None:
            distance_km = haversine_km(latitude, longitude, clinic["latitude"], clinic["longitude"])
            clinic["distance_km"] = round(distance_km, 1)
            score += max(0.0, 4.0 - (distance_km / 10.0))
        else:
            clinic["distance_km"] = None

        clinic["score"] = round(score, 2)
        clinic["specialty_labels"] = [SPECIALIST_LABELS.get(item, item) for item in clinic["specialties"]]
        clinic["source"] = "demo_dataset"
        clinic["maps_url"] = (
            "https://www.google.com/maps/search/?api=1&query="
            f"{clinic['name'].replace(' ', '+')}+{clinic['city'].replace(' ', '+')}"
        )
        ranked.append(clinic)

    ranked.sort(key=lambda item: (-item["score"], item["distance_km"] if item["distance_km"] is not None else 99999))

    chosen = []
    for clinic in ranked:
        if clinic_matches_specialist(clinic, specialist_key) or urgency == "emergency":
            chosen.append(clinic)
        if len(chosen) == 3:
            break

    if len(chosen) < 3:
        for clinic in ranked:
            if clinic["id"] not in {picked["id"] for picked in chosen}:
                chosen.append(clinic)
            if len(chosen) == 3:
                break

    return chosen


def detect_emergency(state: dict):
    text = full_user_text(state)
    severity = severity_value(state) or 0
    reasons = []

    stroke_terms = ["yuz qiyshay", "gapirish qiyin", "bir tomon", "uyush", "seizure", "falaj"]
    cardiac_terms = ["ko'krak", "ko'krag", "chest pain", "bosim", "chap qo'l", "jag'"]
    breathing_terms = ["nafas qis", "qisil", "havo yetmay", "breath", "qiyin nafas"]
    mental_terms = ["o'zimga zarar", "suicide", "self harm"]
    bleeding_terms = ["qon qus", "qora najas", "ko'p qon", "vomit blood"]

    if any(term in text for term in stroke_terms) or truthy_answer(state, "weakness_or_speech"):
        reasons.append("insult yoki og'ir nevrologik holat ehtimoli")
    if any(term in text for term in cardiac_terms) and (
        any(term in text for term in breathing_terms)
        or truthy_answer(state, "breathing_difficulty")
        or truthy_answer(state, "sweating_or_nausea")
    ):
        reasons.append("yurak bilan bog'liq shoshilinch belgilar")
    if truthy_answer(state, "consciousness_change"):
        reasons.append("hush yoki ong o'zgarishi")
    if truthy_answer(state, "swelling_breathing"):
        reasons.append("allergik reaksiya yoki nafas yo'li shishi ehtimoli")
    if truthy_answer(state, "blood_in_stool") or any(term in text for term in bleeding_terms):
        reasons.append("qon ketish belgisi")
    if any(term in text for term in mental_terms) or truthy_answer(state, "safety_check"):
        reasons.append("ruhiy salomatlik bo'yicha xavfsizlik xatari")
    if truthy_answer(state, "breathing_difficulty") and severity >= 8:
        reasons.append("og'ir nafas qisilishi")

    return reasons


def score_from_keywords(text: str, patterns: list[str], cap: float = 3.0):
    hits = [pattern for pattern in patterns if pattern in text]
    return min(cap, len(hits) * 0.9), hits


def condition_score(state: dict, condition_id: str, current_category: str):
    text = full_user_text(state)
    severity = severity_value(state) or 0
    age = age_value(state)
    duration = duration_bucket(duration_value(state))
    evidence = []
    score = 0.4
    condition = CONDITION_DEFS[condition_id]

    if condition["category"] == current_category:
        score += 1.0
        evidence.append(f"{CATEGORY_LABELS[current_category]} yo'nalishiga yaqin")

    def add_points(points: float, reason: str):
        nonlocal score
        if points <= 0:
            return
        score += points
        if reason not in evidence:
            evidence.append(reason)

    def mention_in(question_id: str, patterns: list[str]):
        raw = answer_raw(state, question_id)
        return contains_any(raw, patterns)

    if condition_id == "viral_uri":
        keyword_score, _ = score_from_keywords(text, ["yo'tal", "tomoq", "burun", "shamoll", "sovuq"])
        add_points(keyword_score, "yo'tal yoki shamollashga o'xshash alomatlar bor")
        if truthy_answer(state, "sore_throat_or_runny_nose") or contains_any(text, ["tomoq", "burun", "bitib"]):
            add_points(2.5, "tomoq yoki burun alomatlari bor")
        if truthy_answer(state, "fever"):
            add_points(1.4, "isitma hamrohlik qilmoqda")
        if falsey_answer(state, "breathing_difficulty"):
            add_points(1.0, "og'ir nafas qisilishi yo'q")
        if duration in {"acute", "subacute"}:
            add_points(1.0, "holat yangi boshlangan")
        if severity and severity <= 5:
            add_points(0.8, "simptom kuchi hozircha yengil yoki o'rtacha")

    elif condition_id == "pneumonia_lower_resp":
        keyword_score, _ = score_from_keywords(text, ["yo'tal", "isitma", "nafas", "balg'am", "ko'krak"])
        add_points(keyword_score, "pastki nafas yo'liga mos simptomlar bor")
        if truthy_answer(state, "fever"):
            add_points(2.0, "isitma mavjud")
        if truthy_answer(state, "breathing_difficulty"):
            add_points(2.8, "nafas qisilishi mavjud")
        if mention_in("cough_pattern", ["balg'am", "ko'krak", "siqil"]):
            add_points(1.8, "yo'tal turi pastki nafas yo'lini ko'rsatmoqda")
        if severity >= 6:
            add_points(1.4, "simptom kuchi yuqori")
        if duration in {"acute", "subacute"}:
            add_points(1.0, "holat faol kechmoqda")
        if contains_any(answer_raw(state, "chronic_conditions"), ["astma", "copd", "diabet"]):
            add_points(0.6, "qo'shimcha xavf omili bor")

    elif condition_id == "asthma_bronchospasm":
        keyword_score, _ = score_from_keywords(text, ["nafas", "xirill", "wheez", "allerg", "astma"])
        add_points(keyword_score, "nafas yo'li torayishiga o'xshash signal bor")
        if truthy_answer(state, "breathing_difficulty"):
            add_points(3.0, "nafas qisilishi bor")
        if mention_in("wheeze_trigger", ["chang", "sovuq", "allerg", "yugur", "kechasi", "xirill"]):
            add_points(2.2, "trigger yoki xirillash tasvirlandi")
        if falsey_answer(state, "fever"):
            add_points(0.9, "isitma yo'qligi infeksiyadan ko'ra bronxospazmga yaqin")
        if mention_in("cough_pattern", ["quruq", "xirill", "siqil"]):
            add_points(1.2, "yo'tal tavsifi mos keladi")
        if contains_any(answer_raw(state, "chronic_conditions"), ["astma", "allerg"]):
            add_points(1.1, "oldingi allergik yoki astmatik fon bor")

    elif condition_id == "acute_coronary_syndrome":
        keyword_score, _ = score_from_keywords(text, ["ko'krak", "ko'krag", "bosim", "chap qo'l", "jag'", "yurak"])
        add_points(keyword_score, "yurak bilan bog'liq ko'krak og'rig'i signalini berdi")
        if mention_in("chest_pain_nature", ["bosuv", "chap qo'l", "jag'", "siqil", "ezil"]):
            add_points(3.2, "ko'krak og'rig'i xususiyati xavfli ko'rinmoqda")
        if truthy_answer(state, "breathing_difficulty"):
            add_points(1.8, "nafas qisilishi qo'shilgan")
        if truthy_answer(state, "sweating_or_nausea"):
            add_points(2.2, "sovuq terlash yoki ko'ngil aynish bor")
        if severity >= 7:
            add_points(2.0, "simptom kuchli")
        if age and age >= 40:
            add_points(1.0, "yosh xavf profilini oshiradi")

    elif condition_id == "reflux_or_chest_wall_pain":
        keyword_score, _ = score_from_keywords(text, ["ko'krak", "ko'krag", "yonish", "sanch", "heartburn"])
        add_points(keyword_score, "ko'krakdagi yurakdan tashqari sabab bo'lishi mumkin")
        if mention_in("chest_pain_trigger", ["ovqat", "yon", "nafas olganda", "bosganda", "harakat", "burilganda"]):
            add_points(2.6, "trigger yurakdan tashqari sababga yaqin")
        if falsey_answer(state, "breathing_difficulty"):
            add_points(1.0, "nafas qisilishi yo'qligi yurak xavfini pasaytiradi")
        if falsey_answer(state, "sweating_or_nausea"):
            add_points(0.8, "qo'shimcha yurak belgisi yo'q")
        if severity and severity <= 5:
            add_points(0.8, "kuch darajasi nisbatan past")

    elif condition_id == "migraine_tension":
        keyword_score, _ = score_from_keywords(text, ["bosh og'riq", "migren", "yorug'lik", "ko'ngil ayn"])
        add_points(keyword_score, "bosh og'rig'iga xos alomatlar bor")
        if mention_in("headache_features", ["bir tomon", "urib", "puls", "yorug'lik", "ovoz"]):
            add_points(2.6, "migren yoki kuchlanish tipiga mos tavsif berildi")
        if falsey_answer(state, "weakness_or_speech"):
            add_points(1.1, "og'ir nevrologik deficit aytilmadi")
        if falsey_answer(state, "sudden_onset"):
            add_points(1.1, "to'satdan falokatga o'xshash boshlanish yo'q")
        if falsey_answer(state, "consciousness_change"):
            add_points(1.0, "hush va ongda og'ish yo'q")
        if severity >= 5:
            add_points(1.0, "og'riq sezilarli")

    elif condition_id == "stroke_like_event":
        keyword_score, _ = score_from_keywords(text, ["gapirish", "bir tomon", "uyush", "falaj", "yuz"])
        add_points(keyword_score, "nevrologik xavf belgisi tilga olingan")
        if truthy_answer(state, "weakness_or_speech"):
            add_points(4.0, "bir tomonlama kuchsizlik yoki nutq o'zgarishi bor")
        if truthy_answer(state, "sudden_onset"):
            add_points(2.8, "to'satdan boshlangan")
        if truthy_answer(state, "consciousness_change"):
            add_points(3.0, "ong yoki hush o'zgarishi bo'lgan")
        if age and age >= 50:
            add_points(0.8, "yosh xavf omili mavjud")

    elif condition_id == "appendicitis":
        keyword_score, _ = score_from_keywords(text, ["o'ng past", "append", "qorin", "ko'ngil ayn"])
        add_points(keyword_score, "appenditsitga mos qorin belgisi bor")
        if mention_in("pain_location", ["o'ng past", "right lower", "pastki o'ng"]):
            add_points(3.2, "og'riq joyi appenditsitga yaqin")
        if truthy_answer(state, "vomiting_or_diarrhea"):
            add_points(1.4, "ko'ngil aynishi yoki qusish qo'shilgan")
        if truthy_answer(state, "appetite_loss"):
            add_points(1.6, "ishtaha pasaygan")
        if truthy_answer(state, "fever"):
            add_points(0.9, "isitma bo'lishi mumkin")
        if severity >= 7:
            add_points(1.1, "og'riq kuchli")
        if duration == "acute":
            add_points(0.9, "holat yaqinda boshlangan")

    elif condition_id == "gastroenteritis":
        keyword_score, _ = score_from_keywords(text, ["qus", "ich ket", "qorin", "ko'ngil ayn"])
        add_points(keyword_score, "oshqozon-ichak infeksiyasiga o'xshash simptomlar bor")
        if truthy_answer(state, "vomiting_or_diarrhea"):
            add_points(3.0, "qusish yoki ich ketish mavjud")
        if truthy_answer(state, "fever"):
            add_points(1.2, "isitma bor")
        if mention_in("pain_location", ["butun", "hamma joy", "tarqal", "stomach"]):
            add_points(1.0, "og'riq diffuz ko'rinadi")
        if duration == "acute":
            add_points(1.0, "o'tkir boshlangan")
        if falsey_answer(state, "blood_in_stool"):
            add_points(0.6, "qon ketish belgisi yo'q")

    elif condition_id == "tooth_decay_or_pulpitis":
        keyword_score, _ = score_from_keywords(text, ["tish", "og'iz", "tooth", "cavity", "sovuq", "issiq"])
        add_points(keyword_score, "tish og'rig'iga xos signal bor")
        if mention_in("dental_hot_cold", ["sovuq", "issiq", "shirin", "puls", "chaynag", "bosganda"]):
            add_points(2.6, "trigger tavsifi tish nervi yoki kariesga yaqin")
        if falsey_answer(state, "dental_swelling"):
            add_points(0.8, "katta shish yoki abscess belgisi aytilmadi")
        if falsey_answer(state, "fever"):
            add_points(0.8, "isitma yo'qligi lokal dental muammoga yaqin")
        if severity >= 5:
            add_points(1.1, "og'riq sezilarli")
        if duration in {"acute", "subacute"}:
            add_points(0.8, "so'nggi kunlarda boshlangan")

    elif condition_id == "dental_abscess_or_infection":
        keyword_score, _ = score_from_keywords(text, ["tish", "milk", "shish", "yiring", "gum", "abscess", "jag'"])
        add_points(keyword_score, "dental infeksiya yoki shishga o'xshash signal bor")
        if truthy_answer(state, "dental_swelling"):
            add_points(3.0, "milk yoki yuz shishi aytildi")
        if truthy_answer(state, "fever"):
            add_points(1.8, "isitma infeksiya xavfini oshiradi")
        if truthy_answer(state, "dental_bleeding"):
            add_points(0.9, "milk qonashi qo'shilgan")
        if mention_in("dental_hot_cold", ["puls", "doimiy", "uyg'ot", "throb"]):
            add_points(1.4, "pulsatsion og'riq infeksiyaga mos")
        if severity >= 6:
            add_points(1.2, "og'riq kuchli")

    elif condition_id == "broken_tooth_or_dental_trauma":
        keyword_score, _ = score_from_keywords(text, ["tish", "sinib", "singan", "sind", "yoril", "chip", "broke", "crack"])
        add_points(keyword_score, "singan yoki yorilgan tishga o'xshash signal bor")
        if contains_any(text, ["sinib", "singan", "sind", "yoril", "chip", "broke", "crack"]):
            add_points(2.4, "matnda tish sinishi yoki yorilishi to'g'ridan-to'g'ri aytildi")
        if truthy_answer(state, "dental_trauma"):
            add_points(3.4, "tish jarohati tasdiqlandi")
        if truthy_answer(state, "dental_bleeding"):
            add_points(1.2, "qonash travma bilan mos")
        if mention_in("dental_hot_cold", ["chaynag", "bosganda", "sovuq", "issiq"]):
            add_points(1.6, "sinishdan keyingi sezgirlik yoki bosim og'rig'i bor")
        if severity >= 6:
            add_points(1.2, "og'riq kuchli")
        if duration == "acute":
            add_points(1.0, "yaqinda sodir bo'lgan")

    elif condition_id == "allergic_hives":
        keyword_score, _ = score_from_keywords(text, ["toshma", "qichish", "allerg", "eshakemi", "rash"])
        add_points(keyword_score, "allergik toshmaga o'xshash alomatlar bor")
        if mention_in("rash_character", ["qichish", "tarqal", "allerg"]):
            add_points(2.0, "toshma tavsifi allergik ko'rinadi")
        if truthy_answer(state, "swelling_breathing"):
            add_points(2.6, "shish yoki nafas bilan bog'liq xavf bor")
        if falsey_answer(state, "fever"):
            add_points(0.8, "isitma yo'qligi allergik sababga yaqin")
        if duration in {"acute", "subacute"}:
            add_points(0.9, "tez rivojlangan")

    elif condition_id == "dermatitis_eczema":
        keyword_score, _ = score_from_keywords(text, ["toshma", "qichish", "ekzema", "dermatit"])
        add_points(keyword_score, "uzoqroq davom etuvchi teri muammosiga o'xshash")
        if mention_in("rash_character", ["qichish", "quruq", "qaytalan"]):
            add_points(1.8, "toshma tavsifi dermatitga yaqin")
        if duration == "chronic":
            add_points(1.8, "holat uzoq davom etgan")
        if falsey_answer(state, "fever"):
            add_points(0.8, "infeksion signal kuchli emas")
        if falsey_answer(state, "swelling_breathing"):
            add_points(0.6, "og'ir allergik reaksiyaga o'xshamayapti")

    elif condition_id == "uti":
        keyword_score, _ = score_from_keywords(text, ["siydik", "achi", "tez-tez", "urination"])
        add_points(keyword_score, "siydik yo'li infeksiyasiga mos alomat bor")
        if truthy_answer(state, "urination_pain"):
            add_points(3.0, "siyganda og'riq bor")
        if falsey_answer(state, "flank_pain"):
            add_points(0.7, "buyrak og'rig'i yo'qligi pastki siydik yo'liga yaqin")
        if truthy_answer(state, "fever"):
            add_points(0.7, "isitma qo'shilgan bo'lishi mumkin")
        if severity >= 4:
            add_points(0.6, "noqulaylik sezilarli")

    elif condition_id == "kidney_infection_or_stone":
        keyword_score, _ = score_from_keywords(text, ["bel", "flank", "buyrak", "siydik"])
        add_points(keyword_score, "buyrak bilan bog'liq og'riq signalini berdi")
        if truthy_answer(state, "flank_pain"):
            add_points(3.0, "bel yonidagi og'riq mavjud")
        if truthy_answer(state, "fever"):
            add_points(1.4, "isitma yuqoriroq xavfni ko'rsatadi")
        if truthy_answer(state, "urination_pain"):
            add_points(1.0, "siydik alomati ham bor")
        if severity >= 7:
            add_points(1.6, "og'riq kuchli")

    elif condition_id == "sprain_strain":
        keyword_score, _ = score_from_keywords(text, ["burilib", "cho'zilib", "urilib", "sprain", "mushak"])
        add_points(keyword_score, "yengilroq mushak-bo'g'im jarohatiga o'xshaydi")
        if truthy_answer(state, "injury_history"):
            add_points(2.6, "jarohat tarixi bor")
        if falsey_answer(state, "weight_bearing"):
            add_points(0.0, "")
        if truthy_answer(state, "weight_bearing"):
            add_points(1.2, "harakat qisman saqlangan")
        if severity and severity <= 6:
            add_points(0.8, "og'riq juda ekstremal emas")
        if falsey_answer(state, "swelling_deformity"):
            add_points(0.7, "deformatsiya aytilmadi")

    elif condition_id == "fracture_or_joint_injury":
        keyword_score, _ = score_from_keywords(text, ["sindim", "chiqdi", "sinib", "fracture", "deformatsiya"])
        add_points(keyword_score, "jiddiy jarohatga o'xshash signal bor")
        if truthy_answer(state, "injury_history"):
            add_points(2.0, "jarohat bo'lgan")
        if truthy_answer(state, "swelling_deformity"):
            add_points(2.8, "shish yoki deformatsiya mavjud")
        if falsey_answer(state, "weight_bearing"):
            add_points(2.0, "oyoq-qo'lga bosib bo'lmayapti")
        if severity >= 7:
            add_points(1.6, "og'riq kuchli")

    elif condition_id == "panic_or_anxiety":
        keyword_score, _ = score_from_keywords(text, ["vahima", "xavotir", "panic", "stress", "anxiety"])
        add_points(keyword_score, "stress yoki vahima bilan bog'liq simptomlar bor")
        if truthy_answer(state, "stress_or_panic"):
            add_points(2.8, "simptomlar stress yoki vahima bilan bog'lanmoqda")
        if truthy_answer(state, "sleep_or_function"):
            add_points(1.6, "kundalik faoliyatga ta'sir kuchli")
        if truthy_answer(state, "breathing_difficulty"):
            add_points(0.8, "nafas qisilishi tashvish bilan ham bo'lishi mumkin")
        if falsey_answer(state, "fever"):
            add_points(0.6, "infeksiya belgisi kuchli emas")

    elif condition_id == "general_viral_illness":
        keyword_score, _ = score_from_keywords(text, ["isitma", "holsizlik", "og'riq", "virus"])
        add_points(keyword_score, "umumiy virusli holatga o'xshash signal bor")
        if truthy_answer(state, "fever"):
            add_points(1.7, "isitma bor")
        if duration in {"acute", "subacute"}:
            add_points(1.0, "holat yaqinda boshlangan")
        if contains_any(answer_raw(state, "chronic_conditions"), ["diabet", "astma", "homilador"]):
            add_points(0.8, "qo'shimcha xavf omili bor")

    return score, evidence[:4]


def compute_hypotheses(state: dict):
    if not state["started"]:
        return []

    current_category = detect_primary_category(full_user_text(state))
    hypotheses = []
    for condition_id in CONDITION_DEFS:
        score, evidence = condition_score(state, condition_id, current_category)
        hypotheses.append(
            {
                "id": condition_id,
                "label": CONDITION_DEFS[condition_id]["label"],
                "summary": CONDITION_DEFS[condition_id]["summary"],
                "category": CONDITION_DEFS[condition_id]["category"],
                "specialist": CONDITION_DEFS[condition_id]["specialist"],
                "score": round(score, 2),
                "evidence": evidence,
            }
        )

    hypotheses.sort(key=lambda item: item["score"], reverse=True)
    top_scores = [item["score"] for item in hypotheses[:6]]
    if top_scores:
        max_score = max(top_scores)
        exp_scores = [math.exp(score - max_score) for score in top_scores]
        total = sum(exp_scores) or 1.0
        for hypothesis, exp_score in zip(hypotheses[:6], exp_scores):
            hypothesis["confidence_percent"] = int(round((exp_score / total) * 100))
    for hypothesis in hypotheses[6:]:
        hypothesis["confidence_percent"] = 0
    return hypotheses


def estimate_total_questions(state: dict):
    candidate = {"duration", "severity", "age"}
    for hypothesis in state.get("hypotheses", [])[:3]:
        candidate.update(CONDITION_DEFS[hypothesis["id"]]["question_weights"].keys())
    if answered_count(state) >= 3:
        candidate.add("chronic_conditions")
    return max(5, min(8, len(candidate)))


def rank_question_candidates(state: dict):
    complete_answers = answered_question_ids(state)
    for question_id in ["duration", "severity"]:
        if question_id not in complete_answers:
            return [question_id]

    full_text = full_user_text(state)
    if state.get("category") == "dental":
        if "dental_trauma" not in complete_answers and contains_any(full_text, ["sinib", "singan", "sind", "yoril", "chip", "broke", "crack"]):
            return ["dental_trauma"]
        if "dental_swelling" not in complete_answers and contains_any(full_text, ["shish", "milk", "yiring", "gum", "abscess"]):
            return ["dental_swelling"]

    weighted_questions = {}
    for hypothesis in state.get("hypotheses", [])[:3]:
        hyp_weight = max(1.0, hypothesis["score"])
        for question_id, question_weight in CONDITION_DEFS[hypothesis["id"]]["question_weights"].items():
            if question_id in complete_answers:
                continue
            weighted_questions[question_id] = weighted_questions.get(question_id, 0.0) + (hyp_weight * question_weight)

    if answered_count(state) >= 2 and "age" not in complete_answers:
        weighted_questions["age"] = weighted_questions.get("age", 0.0) + 2.5

    if answered_count(state) >= 4 and "chronic_conditions" not in complete_answers:
        weighted_questions["chronic_conditions"] = weighted_questions.get("chronic_conditions", 0.0) + 8.0

    ranked = sorted(weighted_questions.items(), key=lambda item: item[1], reverse=True)
    return [question_id for question_id, _ in ranked[:6]]


def select_next_question(state: dict):
    candidates = rank_question_candidates(state)
    return candidates[0] if candidates else None


def should_finalize(state: dict):
    if detect_emergency(state):
        return True

    answered = answered_count(state)
    hypotheses = state.get("hypotheses", [])
    if answered < 4 or not hypotheses:
        return False

    top = hypotheses[0]
    second = hypotheses[1] if len(hypotheses) > 1 else {"score": 0.0, "confidence_percent": 0}
    confidence_gap = top["score"] - second["score"]

    if answered >= 7:
        return True
    if answered >= 5 and top["confidence_percent"] >= 45 and confidence_gap >= 1.8:
        return True
    if answered >= 6 and "chronic_conditions" in state["answers"]:
        return True
    return False


def specialist_for_result(state: dict, urgency: str, top_hypothesis: dict):
    age = age_value(state)
    if age and age < 16:
        return "pediatrics"
    if urgency == "emergency":
        return "emergency"
    return top_hypothesis["specialist"]


def warning_signs_for_category(category: str):
    warnings = {
        "respiratory": [
            "nafas qisilishi kuchaysa",
            "lab yoki barmoqlar ko'karib qolsa",
            "38.5+ isitma saqlanib qolsa",
        ],
        "cardiac": [
            "ko'krak og'rig'i kuchaysa yoki chap qo'lga tarqalsa",
            "nafas qisilishi yoki sovuq terlash boshlansa",
            "hushdan ketish bo'lsa",
        ],
        "neuro": [
            "gapirish qiyinlashsa",
            "qo'l-oyoqda bir tomonlama kuchsizlik bo'lsa",
            "eng kuchli bosh og'riq to'satdan boshlangan bo'lsa",
        ],
        "gi": [
            "qusishda yoki najasda qon bo'lsa",
            "suv icha olmay qolsangiz",
            "qorin og'rig'i tez kuchaysa",
        ],
        "dental": [
            "yuz yoki jag' shishi tez kattalashsa",
            "isitma bilan og'izni ochish yoki yutish qiyinlashsa",
            "qon ketish to'xtamasa",
        ],
        "dermatology": [
            "toshma bilan birga nafas qisilishi bo'lsa",
            "lab, til yoki ko'z atrofi shishsa",
            "yuqori isitma qo'shilsa",
        ],
        "urinary": [
            "isitma va bel og'rig'i birga bo'lsa",
            "siydik chiqmay qolsa",
            "qonda aralash siydik bo'lsa",
        ],
        "musculoskeletal": [
            "oyoq-qo'lga umuman bosib bo'lmasa",
            "deformatsiya yoki kuchli shish paydo bo'lsa",
            "uyushish yoki rang o'zgarishi bo'lsa",
        ],
        "mental_health": [
            "o'zingizga zarar yetkazish fikri paydo bo'lsa",
            "vahima xuruji nazoratdan chiqsa",
            "uyqu va kundalik faoliyat butunlay izdan chiqsa",
        ],
        "general": [
            "simptomlar tez yomonlashsa",
            "kuchli holsizlik yoki hushdan ketish bo'lsa",
            "yangi og'ir alomatlar qo'shilsa",
        ],
    }
    return warnings.get(category, warnings["general"])


def summarize_answers(state: dict):
    summary = []
    ordered_questions = ["duration", "severity", "age"] + [question_id for question_id in state["answers"] if question_id not in {"duration", "severity", "age"}]
    seen = set()
    for question_id in ordered_questions:
        if question_id in seen:
            continue
        seen.add(question_id)
        answer = state["answers"].get(question_id)
        if not answer:
            continue
        value = answer["value"]
        label = QUESTION_LIBRARY[question_id]["label"]
        if isinstance(value, dict):
            display_value = value["label"]
        elif value is True:
            display_value = "Ha"
        elif value is False:
            display_value = "Yo'q"
        elif value is None:
            display_value = answer["raw"]
        else:
            display_value = str(value)
        summary.append({"label": label, "value": display_value})
    return summary


def build_possible_conditions(hypotheses: list[dict]):
    possible = []
    for hypothesis in hypotheses[:3]:
        possible.append(
            {
                "label": hypothesis["label"],
                "confidence_percent": hypothesis["confidence_percent"],
                "summary": hypothesis["summary"],
                "evidence": hypothesis["evidence"][:3],
                "specialist_label": SPECIALIST_LABELS[hypothesis["specialist"]],
            }
        )
    return possible


def build_follow_up_fallback(state: dict, question_id: str):
    question_prompt = QUESTION_LIBRARY[question_id]["prompt"]
    top_labels = ", ".join(hypothesis["label"] for hypothesis in state["hypotheses"][:3])

    if answered_count(state) == 0:
        return (
            f"Asosiy simptom sifatida `{state['chief_complaint']}` ni oldim.\n"
            f"Hozircha eng yaqin taxminlar: {top_labels}.\n\n"
            f"Ularni bir-biridan ajratish uchun birinchi savol:\n\n{question_prompt}"
        )

    return (
        f"Hozir men asosan `{state['hypotheses'][0]['label']}` va unga yaqin holatlarni tekshiryapman.\n\n"
        f"Aniqlashtiruvchi savol:\n\n{question_prompt}"
    )


def build_follow_up_context(state: dict, candidate_question_ids: list[str]):
    return {
        "chief_complaint": state["chief_complaint"],
        "captured_facts": summarize_answers(state),
        "conversation_messages": state["transcript"][-6:],
        "top_hypotheses": [
            {
                "id": hypothesis["id"],
                "label": hypothesis["label"],
                "summary": hypothesis["summary"],
                "confidence_percent": hypothesis["confidence_percent"],
                "evidence": hypothesis["evidence"][:3],
            }
            for hypothesis in state["hypotheses"][:5]
        ],
        "allowed_questions": [
            {
                "id": question_id,
                "label": QUESTION_LIBRARY[question_id]["label"],
                "prompt": QUESTION_LIBRARY[question_id]["prompt"],
            }
            for question_id in candidate_question_ids
        ],
    }


def build_final_summary_context(state: dict, triage: dict):
    return {
        "chief_complaint": state["chief_complaint"],
        "captured_facts": summarize_answers(state),
        "top_hypotheses": triage["possible_conditions"][:3],
        "triage": {
            "urgency_label": triage["urgency_label"],
            "specialist_label": triage["specialist_label"],
            "doctor_explanation": triage["doctor_explanation"],
            "visit_recommendation": triage["visit_recommendation"],
            "reasons": triage["reasons"],
            "warning_signs": triage["warning_signs"][:3],
        },
        "nearby_clinics": [
            {
                "name": clinic["name"],
                "address": clinic["address"],
                "distance_km": clinic["distance_km"],
                "source": clinic["source"],
            }
            for clinic in triage["clinics"][:3]
        ],
    }


def analyze_triage(state: dict, location: dict):
    emergency_reasons = detect_emergency(state)
    hypotheses = state["hypotheses"]
    top_hypothesis = hypotheses[0]
    category = top_hypothesis["category"]
    severity = severity_value(state) or 0
    duration = duration_bucket(duration_value(state))
    reasons = []

    if emergency_reasons:
        urgency = "emergency"
        reasons.extend(emergency_reasons)
    else:
        score = 0
        if severity >= 8:
            score += 3
            reasons.append("simptom kuchi juda yuqori")
        elif severity >= 5:
            score += 1
            reasons.append("simptom o'rtacha yoki kuchli")

        if duration == "acute":
            score += 1
            reasons.append("holat yaqinda boshlangan")
        elif duration == "chronic" and severity <= 3:
            reasons.append("holat uzoq davom etgan, lekin hozircha barqarorroq")

        if top_hypothesis["id"] in {"pneumonia_lower_resp", "appendicitis", "kidney_infection_or_stone", "fracture_or_joint_injury", "dental_abscess_or_infection"}:
            score += 2
            reasons.append("eng yuqori ehtimolli holat tez ko'rik talab qilishi mumkin")
        if top_hypothesis["id"] in {"viral_uri", "gastroenteritis", "dermatitis_eczema", "general_viral_illness", "tooth_decay_or_pulpitis"}:
            score += 0
        if top_hypothesis["id"] == "broken_tooth_or_dental_trauma":
            score += 1
            reasons.append("tish sinishi yoki jarohati stomatolog ko'rigini talab qilishi mumkin")
        if top_hypothesis["id"] in {"acute_coronary_syndrome", "stroke_like_event"}:
            score += 3
            reasons.append("eng yuqori ehtimol xavfli toifaga kiradi")
        if truthy_answer(state, "breathing_difficulty"):
            score += 2
            reasons.append("nafas qisilishi bor")
        if truthy_answer(state, "fever"):
            score += 1
            reasons.append("isitma yoki infeksiya ehtimoli bor")
        if truthy_answer(state, "vomiting_or_diarrhea"):
            score += 1
            reasons.append("suyuqlik yo'qotish xavfi bor")
        if truthy_answer(state, "flank_pain"):
            score += 1
            reasons.append("bel yonidagi og'riq xavfni oshiradi")
        if truthy_answer(state, "swelling_deformity"):
            score += 1
            reasons.append("shish yoki deformatsiya bor")
        if truthy_answer(state, "dental_swelling"):
            score += 2
            reasons.append("yuz yoki milk shishi dental infeksiya xavfini oshiradi")
        if truthy_answer(state, "dental_bleeding"):
            score += 1
            reasons.append("qonash mavjud")
        if truthy_answer(state, "sleep_or_function"):
            score += 1
            reasons.append("kundalik faoliyat jiddiy buzilgan")

        if score >= 6:
            urgency = "urgent_today"
        elif score >= 3:
            urgency = "doctor_24_72h"
        elif duration == "chronic":
            urgency = "routine_specialist"
        else:
            urgency = "self_care"

    specialist_key = specialist_for_result(state, urgency, top_hypothesis)
    specialist_label = SPECIALIST_LABELS[specialist_key]
    possible_conditions = build_possible_conditions(hypotheses)
    reasons = list(dict.fromkeys(reasons + top_hypothesis["evidence"]))[:4]

    doctor_explanation = (
        f"{specialist_label} tanlandi, chunki eng yuqori ehtimolli holat "
        f"`{top_hypothesis['label']}` bo'lib, bu yo'nalish shu simptomlarni chuqurroq tekshiradi."
    )

    visit_recommendations = {
        "emergency": f"Hozirning o'zida {specialist_label.lower()} yoki shoshilinch yordam bo'limiga boring.",
        "urgent_today": f"Bugunning o'zida {specialist_label.lower()} ko'rigiga harakat qiling.",
        "doctor_24_72h": f"24-72 soat ichida {specialist_label.lower()} ko'rigiga yoziling.",
        "routine_specialist": f"Rejalashtirilgan tarzda {specialist_label.lower()} ko'rigiga yoziling.",
        "self_care": "Hozircha kuzatish mumkin, ammo alomatlar yomonlashsa ko'rikni tezlashtiring.",
    }

    next_steps = {
        "emergency": [
            "Chatni to'xtatib, yaqin shoshilinch yordam bo'limiga boring",
            "Yolg'iz bo'lsangiz yaqin inson yoki tez yordam bilan bog'laning",
            "Og'irlashuvchi belgilarni kutib o'tirmang",
        ],
        "urgent_today": [
            "Bugun shifokor ko'rigiga yoziling",
            "Agar simptom kuchaysa, shoshilinch yordamga o'ting",
            "Yangi belgilarni eslab qolish uchun vaqtini yozib boring",
        ],
        "doctor_24_72h": [
            "24-72 soat ichida mos mutaxassisga boring",
            "Yangi xavfli belgi paydo bo'lsa tezroq murojaat qiling",
            "Savollaringizni va simptom vaqtini yozib boring",
        ],
        "routine_specialist": [
            "Rejalashtirilgan tarzda mutaxassis ko'rigiga yoziling",
            "Simptomlar kundalik hayotga ta'sir qilsa muddatni tezlashtiring",
            "Tahlillar yoki avvalgi hujjatlarni tayyorlab boring",
        ],
        "self_care": [
            "Hozircha kuzatish mumkin, ammo o'zingizni nazorat qiling",
            "Suyuqlik, dam olish va simptom yozuvini saqlang",
            "Og'irlashuvchi belgilarda shifokorga murojaat qiling",
        ],
    }

    clinics = recommend_clinics(location, specialist_key, urgency)

    return {
        "urgency": urgency,
        "urgency_label": URGENCY_META[urgency]["label"],
        "urgency_tone": URGENCY_META[urgency]["tone"],
        "category": category,
        "category_label": CATEGORY_LABELS[category],
        "specialist_key": specialist_key,
        "specialist_label": specialist_label,
        "doctor_explanation": doctor_explanation,
        "visit_recommendation": visit_recommendations[urgency],
        "reasons": reasons,
        "next_steps": next_steps[urgency],
        "warning_signs": warning_signs_for_category(category),
        "possible_conditions": possible_conditions,
        "captured_facts": summarize_answers(state),
        "clinics": clinics,
    }


def hypothesis_preview(state: dict):
    preview = []
    for hypothesis in state.get("hypotheses", [])[:3]:
        preview.append(
            {
                "label": hypothesis["label"],
                "confidence_percent": hypothesis["confidence_percent"],
                "summary": hypothesis["summary"],
            }
        )
    return preview


class TriageEngine:
    def __init__(self):
        self.llm_client = DeepSeekTriageClient()

    def create_session(self, location: dict | None = None):
        state = {
            "session_id": str(uuid.uuid4()),
            "started": False,
            "chief_complaint": "",
            "category": "general",
            "answers": {},
            "pending_question_id": None,
            "transcript": [],
            "location": location or {},
            "triage": None,
            "hypotheses": [],
        }

        payload = {
            "session_id": state["session_id"],
            "assistant_message": (
                "Salom. Men CareRoute AI triage navigatoriman. Men yakuniy diagnoz qo'ymayman, "
                "lekin simptomlaringizga qarab bir nechta ehtimoliy holatlarni saralayman, "
                "sizga aniqroq savollar beraman va mos doktorga yo'naltiraman.\n\n"
                "Agar ko'krak og'rig'i, nafas qisilishi, hushdan ketish, insult belgisi yoki "
                "kuchli qon ketish bo'lsa, chatni kutmasdan shoshilinch yordamga murojaat qiling.\n\n"
                "Avval sizni eng ko'p bezovta qilayotgan alomatni yozing."
            ),
            "triage": None,
            "snapshot": self.snapshot(state),
            "starter_prompts": STARTER_PROMPTS,
            "city_options": CITY_OPTIONS,
            "llm_status": self.llm_client.status(),
        }
        return state, payload

    def process_message(self, state: dict, message: str, location: dict | None = None):
        message = message.strip()
        if not message:
            return {
                "session_id": state["session_id"],
                "assistant_message": "Xabar bo'sh. Iltimos, alomatingizni yoki savolga javobingizni yozing.",
                "triage": state["triage"],
                "snapshot": self.snapshot(state),
                "starter_prompts": STARTER_PROMPTS,
                "llm_status": self.llm_client.status(),
            }

        if location:
            state["location"] = {**state.get("location", {}), **location}

        state["transcript"].append({"role": "user", "content": message})

        if not state["started"]:
            state["started"] = True
            state["chief_complaint"] = message
        elif state["pending_question_id"]:
            question_id = state["pending_question_id"]
            state["answers"][question_id] = {
                "raw": message,
                "value": parse_value(question_id, message),
            }
            state["pending_question_id"] = None
        else:
            state["chief_complaint"] = f"{state['chief_complaint']} | {message}"

        state["hypotheses"] = compute_hypotheses(state)
        if state["hypotheses"]:
            state["category"] = state["hypotheses"][0]["category"]

        if detect_emergency(state):
            state["triage"] = analyze_triage(state, state["location"])
            assistant_message = self.final_message(state, state["triage"])
            state["transcript"].append({"role": "assistant", "content": assistant_message})
            return {
                "session_id": state["session_id"],
                "assistant_message": assistant_message,
                "triage": state["triage"],
                "snapshot": self.snapshot(state),
                "starter_prompts": [],
                "llm_status": self.llm_client.status(),
            }

        if should_finalize(state):
            state["triage"] = analyze_triage(state, state["location"])
            assistant_message = self.final_message(state, state["triage"])
            state["transcript"].append({"role": "assistant", "content": assistant_message})
            return {
                "session_id": state["session_id"],
                "assistant_message": assistant_message,
                "triage": state["triage"],
                "snapshot": self.snapshot(state),
                "starter_prompts": [],
                "llm_status": self.llm_client.status(),
            }

        candidate_question_ids = rank_question_candidates(state)
        if not candidate_question_ids:
            state["triage"] = analyze_triage(state, state["location"])
            assistant_message = self.final_message(state, state["triage"])
            state["transcript"].append({"role": "assistant", "content": assistant_message})
            return {
                "session_id": state["session_id"],
                "assistant_message": assistant_message,
                "triage": state["triage"],
                "snapshot": self.snapshot(state),
                "starter_prompts": [],
                "llm_status": self.llm_client.status(),
            }

        next_question_id, assistant_message = self.follow_up_message(state, candidate_question_ids)
        state["pending_question_id"] = next_question_id

        state["transcript"].append({"role": "assistant", "content": assistant_message})
        return {
            "session_id": state["session_id"],
            "assistant_message": assistant_message,
            "triage": None,
            "snapshot": self.snapshot(state),
            "starter_prompts": [],
            "llm_status": self.llm_client.status(),
        }

    def follow_up_message(self, state: dict, candidate_question_ids: list[str]):
        fallback_question_id = candidate_question_ids[0]
        fallback_message = build_follow_up_fallback(state, fallback_question_id)

        if not self.llm_client.enabled:
            return fallback_question_id, fallback_message

        llm_result = self.llm_client.plan_follow_up(build_follow_up_context(state, candidate_question_ids))
        if not llm_result:
            return fallback_question_id, fallback_message

        question_id = llm_result["question_id"]
        assistant_message = llm_result["assistant_message"]
        if question_id not in candidate_question_ids or not assistant_message:
            return fallback_question_id, fallback_message
        return question_id, assistant_message

    def final_message(self, state: dict, triage: dict):
        if self.llm_client.enabled:
            llm_message = self.llm_client.draft_final_summary(build_final_summary_context(state, triage))
            if llm_message:
                return llm_message

        top_condition = triage["possible_conditions"][0]
        alternatives = ", ".join(item["label"] for item in triage["possible_conditions"][1:3])
        warning_signs = ", ".join(triage["warning_signs"][:3])
        return (
            f"Tahlil yakuni: {triage['urgency_label']}.\n\n"
            f"Eng ehtimolli holat: {top_condition['label']} ({top_condition['confidence_percent']}%).\n"
            f"Yaqin alternativalar: {alternatives or 'hozircha yo\'q'}.\n"
            f"Eng mos doktor: {triage['specialist_label']}.\n"
            f"Nima uchun: {'; '.join(triage['reasons'])}.\n\n"
            f"Bu chatbot yakuniy diagnoz qo'ymaydi. U taxminiy holatlarni saralaydi va yo'naltirish beradi.\n"
            f"Agar quyidagi belgilar paydo bo'lsa, darhol shoshilinch yordamga murojaat qiling: {warning_signs}."
        )

    def snapshot(self, state: dict):
        total = estimate_total_questions(state)
        answered = answered_count(state)
        return {
            "chief_complaint": state["chief_complaint"],
            "category_label": CATEGORY_LABELS.get(state["category"], CATEGORY_LABELS["general"]),
            "progress": {
                "answered": answered,
                "total": total,
                "percent": int((answered / total) * 100) if total else 0,
            },
            "facts": summarize_answers(state),
            "active_hypotheses": hypothesis_preview(state),
        }
