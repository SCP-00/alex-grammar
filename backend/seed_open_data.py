#!/usr/bin/env python3
"""
Grammar App — Open Data Importer v1.1
=======================================
Downloads and imports free/libre datasets:
- Tatoeba sentence pairs (CC-BY 2.0 FR) — example sentences ES↔EN, JA↔EN, ES↔JA
- JMdict/KANJIDIC (CC-BY-SA 4.0) — Japanese dictionary, kanji readings
- OpenSLR Spanish frequency (CC-BY-SA 3.0)
- BNC/SUBTLEX frequency reference

Usage:  python3 seed_open_data.py [--download] [--import-all] [--limit N]
        --download    Force re-download of datasets
        --import-all  Force re-import even if already seeded
        --limit N     Max sentences to import from Tatoeba (default 2000, 0=unlimited)

Output: Populates word_bank, kanji, verb_conjugations, example_sentences tables.

Examples:
  python3 seed_open_data.py                      # Quick import (~2000 sentences)
  python3 seed_open_data.py --limit 50000         # Full import (~50000 sentences)
  python3 seed_open_data.py --download --limit 0  # Unlimited, force re-download
  python3 seed_open_data.py --import-all          # Re-import all data
"""


import csv
import gzip
import io
import json
import os
import sqlite3
import sys
import time
import urllib.request
import zipfile
from pathlib import Path
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# ── Paths ──
CACHE_DIR = Path(__file__).parent.parent / "data" / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = Path.home() / ".local/share/alex/data/grammar/grammar.db"

# ── Dataset URLs (open-licensed, commercially usable) ──
DATASETS = {
    # Tatoeba sentence pairs (CC-BY 2.0 FR)
    # Format: ID\tlang\ttext
    "tatoeba_sentences": {
        "url": "https://downloads.tatoeba.org/exports/sentences.csv",
        "file": "tatoeba_sentences.csv",
        "license": "CC-BY 2.0 FR",
    },
    # Tatoeba links (CC-BY 2.0 FR) — connects sentences between languages
    "tatoeba_links": {
        "url": "https://downloads.tatoeba.org/exports/links.csv",
        "file": "tatoeba_links.csv",
        "license": "CC-BY 2.0 FR",
    },
    # JMdict (CC-BY-SA 4.0) — Japanese dictionary
    "jmdict": {
        "url": "https://ftp.edrdg.org/pub/Nihongo/JMdict.gz",
        "file": "JMdict.xml",
        "license": "CC-BY-SA 4.0",
    },
    # KANJIDIC (CC-BY-SA 4.0) — kanji data
    "kanjidic": {
        "url": "https://ftp.edrdg.org/pub/Nihongo/kanjidic2.xml.gz",
        "file": "kanjidic2.xml",
        "license": "CC-BY-SA 4.0",
    },
    # OpenSLR Spanish frequency list (CC-BY-SA 3.0 US)
    "spanish_frequency": {
        "url": "https://www.openslr.org/resources/21/spanish_word_lists_10K.tar.gz",
        "file": "spanish_word_lists_10K.tar.gz",
        "license": "CC-BY-SA 3.0 US",
    },
}


def _get_limit():
    """Parse --limit N from sys.argv. Returns N, 0 = unlimited."""
    for i, arg in enumerate(sys.argv):
        if arg == "--limit" and i + 1 < len(sys.argv):
            try:
                return int(sys.argv[i + 1])
            except ValueError:
                pass
    return 2000  # default


def log(msg):
    print(f"[Seed] {msg}")


def download_dataset(name, info):
    """Download a dataset file if not cached."""
    dest = CACHE_DIR / info["file"]
    if dest.exists() and "--download" not in sys.argv:
        log(f"ℹ️  {name}: cached ({dest.stat().st_size / 1024:.0f} KB)")
        return dest
    url = info["url"]
    log(f"⬇️  Downloading {name} from {url}")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = resp.read()
        dest.write_bytes(data)
        log(f"  ✅ {len(data) / 1024:.0f} KB downloaded")
        return dest
    except Exception as e:
        log(f"  ❌ Download failed: {e}")
        return None


def get_db():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


# ── Curated fallback content (used when downloads fail) ──

CURATED_KANJI = [
    ("一", "イチ,イツ", "ひと.つ", "one", "uno", 1, 5, 1, 1, "number"),
    ("二", "ニ", "ふた.つ", "two", "dos", 2, 5, 1, 2, "number"),
    ("三", "サン", "み.つ", "three", "tres", 3, 5, 1, 3, "number"),
    ("四", "シ", "よ.つ,よん", "four", "cuatro", 5, 5, 1, 4, "number"),
    ("五", "ゴ", "いつ.つ", "five", "cinco", 4, 5, 1, 5, "number"),
    ("六", "ロク", "む.つ", "six", "seis", 4, 5, 1, 6, "number"),
    ("七", "シチ", "なな.つ,なな", "seven", "siete", 2, 5, 1, 7, "number"),
    ("八", "ハチ", "や.つ", "eight", "ocho", 2, 5, 1, 8, "number"),
    ("九", "キュウ,ク", "ここの.つ", "nine", "nueve", 2, 5, 1, 9, "number"),
    ("十", "ジュウ", "とお", "ten", "diez", 2, 5, 1, 10, "number"),
    ("日", "ニチ,ジツ", "ひ,か", "day, sun", "día, sol", 4, 4, 1, 11, "time,nature"),
    ("月", "ゲツ,ガツ", "つき", "moon, month", "luna, mes", 4, 4, 1, 12, "time,nature"),
    ("火", "カ", "ひ", "fire", "fuego", 4, 3, 2, 25, "nature"),
    ("水", "スイ", "みず", "water", "agua", 4, 3, 1, 24, "nature"),
    ("木", "ボク,モク", "き", "tree, wood", "árbol, madera", 4, 3, 1, 30, "nature"),
    ("金", "キン,コン", "かね", "gold, money", "oro, dinero", 8, 3, 1, 22, "nature,money"),
    ("土", "ド,ト", "つち", "earth, soil", "tierra, suelo", 3, 3, 1, 40, "nature"),
    ("人", "ジン,ニン", "ひと", "person", "persona", 2, 5, 1, 8, "people"),
    ("大", "ダイ,タイ", "おお.きい", "big, large", "grande", 3, 5, 1, 14, "size"),
    ("小", "ショウ", "ちい.さい,こ", "small, little", "pequeño", 3, 5, 1, 20, "size"),
    ("上", "ジョウ", "うえ,あ.げる", "up, above", "arriba, subir", 3, 5, 1, 21, "position"),
    ("下", "カ,ゲ", "した,さ.げる", "down, below", "abajo, bajar", 3, 5, 1, 23, "position"),
    ("中", "チュウ", "なか", "middle, inside", "centro, dentro", 4, 5, 1, 16, "position"),
    ("学", "ガク", "まな.ぶ", "study, learn", "estudiar, aprender", 8, 4, 1, 32, "education"),
    ("生", "セイ,ショウ", "い.きる,う.まれる", "life, birth", "vida, nacer", 5, 5, 1, 18, "life"),
    ("先", "セン", "さき", "previous, ahead", "anterior, adelante", 6, 4, 1, 45, "position,time"),
    ("年", "ネン", "とし", "year", "año", 6, 4, 1, 13, "time"),
    ("時", "ジ", "とき", "time, hour", "tiempo, hora", 10, 4, 2, 15, "time"),
    ("間", "カン,ケン", "あいだ,ま", "interval, between", "intervalo, entre", 12, 4, 2, 26, "space,time"),
    ("食", "ショク,ジキ", "た.べる,く.う", "eat, food", "comer, comida", 9, 4, 2, 35, "food"),
    ("飲", "イン", "の.む", "drink", "beber", 12, 3, 3, 60, "food"),
    ("見", "ケン", "み.る,み.せる", "see, look", "ver, mirar", 7, 4, 1, 28, "vision"),
    ("聞", "ブン,モン", "き.く,き.こえる", "hear, ask", "oír, preguntar", 14, 3, 2, 50, "hearing"),
    ("言", "ゲン,ゴン", "い.う,こと", "say, word", "decir, palabra", 7, 4, 2, 27, "speech"),
    ("読", "ドク,トク", "よ.む", "read", "leer", 14, 3, 2, 38, "reading"),
    ("書", "ショ", "か.く", "write", "escribir", 10, 3, 2, 36, "writing"),
    ("行", "コウ,ギョウ", "い.く,おこな.う", "go, carry out", "ir, realizar", 6, 5, 2, 17, "movement"),
    ("来", "ライ", "く.る,きた.る", "come", "venir", 7, 4, 1, 29, "movement"),
    ("出", "シュツ,スイ", "で.る,だ.す", "exit, put out", "salir, sacar", 5, 4, 1, 33, "movement"),
    ("入", "ニュウ", "い.る,はい.る", "enter, insert", "entrar, meter", 2, 5, 1, 34, "movement"),
    ("話", "ワ", "はな.す,はなし", "speak, story", "hablar, historia", 13, 4, 2, 37, "speech"),
    ("買", "バイ", "か.う", "buy", "comprar", 12, 3, 2, 55, "shopping"),
    ("安", "アン", "やす.い", "cheap, peaceful", "barato, pacífico", 6, 3, 3, 65, "price"),
    ("新", "シン", "あたら.しい", "new", "nuevo", 13, 4, 2, 42, "quality"),
    ("古", "コ", "ふる.い", "old", "viejo", 5, 3, 2, 70, "quality"),
    ("多", "タ", "おお.い", "many, much", "mucho, muchos", 6, 4, 2, 44, "quantity"),
    ("少", "ショウ", "すく.ない,すこ.し", "few, little", "poco, pocos", 4, 3, 2, 75, "quantity"),
    ("今", "コン,キン", "いま", "now, present", "ahora, presente", 4, 4, 2, 31, "time"),
    ("天", "テン", "あめ,あま", "heaven, sky", "cielo, paraíso", 4, 3, 1, 80, "nature"),
    ("気", "キ,ケ", "いき", "spirit, energy", "espíritu, energía", 6, 3, 1, 19, "energy"),
    ("電", "デン", "いなずま", "electricity", "electricidad", 13, 3, 2, 41, "technology"),
    ("車", "シャ", "くるま", "car, vehicle", "coche, vehículo", 7, 3, 1, 48, "transport"),
    ("道", "ドウ,トウ", "みち", "road, way", "camino, vía", 12, 3, 2, 52, "travel"),
    ("東", "トウ", "ひがし", "east", "este", 8, 3, 2, 58, "direction"),
    ("西", "セイ,サイ", "にし", "west", "oeste", 6, 3, 2, 68, "direction"),
    ("南", "ナン,ナ", "みなみ", "south", "sur", 9, 3, 2, 72, "direction"),
    ("北", "ホク", "きた", "north", "norte", 5, 3, 2, 69, "direction"),
    ("国", "コク", "くに", "country", "país", 8, 4, 2, 39, "geography"),
    ("花", "カ", "はな", "flower", "flor", 7, 3, 1, 90, "nature"),
    ("雨", "ウ", "あめ", "rain", "lluvia", 8, 3, 1, 78, "weather"),
    ("会", "カイ,エ", "あ.う", "meet, meeting", "reunión, encontrarse", 6, 3, 2, 46, "social"),
    ("社", "シャ", "やしろ", "company, society", "empresa, sociedad", 7, 3, 2, 47, "business"),
    ("校", "コウ", "", "school", "escuela", 10, 3, 1, 43, "education"),
    ("海", "カイ", "うみ", "sea, ocean", "mar, océano", 9, 3, 2, 63, "nature"),
    ("山", "サン,ザン", "やま", "mountain", "montaña", 3, 5, 1, 62, "nature"),
    ("空", "クウ", "そら,あ.く", "sky, empty", "cielo, vacío", 8, 3, 1, 61, "nature"),
    ("白", "ハク,ビャク", "しろ,しろ.い", "white", "blanco", 5, 4, 1, 85, "color"),
    ("黒", "コク", "くろ,くろ.い", "black", "negro", 11, 3, 2, 86, "color"),
    ("赤", "セキ,シャク", "あか,あか.い", "red", "rojo", 7, 3, 1, 87, "color"),
    ("青", "セイ,ショウ", "あお,あお.い", "blue", "azul", 8, 3, 1, 88, "color"),
    ("子", "シ,ス", "こ", "child", "niño, hijo", 3, 5, 1, 49, "family"),
    ("女", "ジョ,ニョ", "おんな", "woman, female", "mujer, femenino", 3, 5, 1, 56, "people"),
    ("男", "ダン,ナン", "おとこ", "man, male", "hombre, masculino", 7, 5, 1, 57, "people"),
    ("友", "ユウ", "とも", "friend", "amigo", 4, 3, 2, 76, "people"),
    ("父", "フ", "ちち", "father", "padre", 4, 3, 2, 100, "family"),
    ("母", "ボ", "はは", "mother", "madre", 5, 3, 2, 101, "family"),
    ("手", "シュ", "て", "hand", "mano", 4, 4, 1, 51, "body"),
    ("足", "ソク", "あし,た.りる", "foot, leg", "pie, pierna", 7, 3, 1, 64, "body"),
    ("目", "モク,ボク", "め", "eye", "ojo", 5, 5, 1, 54, "body"),
    ("口", "コウ,ク", "くち", "mouth", "boca", 3, 5, 1, 67, "body"),
    ("耳", "ジ", "みみ", "ear", "oreja", 6, 3, 1, 95, "body"),
    ("犬", "ケン", "いぬ", "dog", "perro", 4, 3, 1, 110, "animal"),
    ("猫", "ビョウ", "ねこ", "cat", "gato", 11, 3, 1, 111, "animal"),
    ("魚", "ギョ", "うお,さかな", "fish", "pez, pescado", 11, 3, 2, 82, "food,animal"),
    ("鳥", "チョウ", "とり", "bird", "pájaro", 11, 3, 2, 96, "animal"),
    ("肉", "ニク", "", "meat, flesh", "carne", 6, 3, 2, 83, "food"),
    ("卵", "ラン", "たまご", "egg", "huevo", 7, 3, 3, 120, "food"),
    ("牛", "ギュウ", "うし", "cow", "vaca", 4, 3, 2, 92, "animal,food"),
    ("医", "イ", "い.やす", "doctor, medicine", "médico, medicina", 7, 3, 3, 105, "health"),
    ("病", "ビョウ,ヘイ", "や.む,やまい", "ill, sick", "enfermo, enfermedad", 10, 3, 3, 84, "health"),
    ("駅", "エキ", "", "station", "estación", 14, 3, 3, 97, "transport"),
    ("銀", "ギン", "しろがね", "silver", "plata", 14, 3, 3, 108, "money"),
    ("曜", "ヨウ", "", "day of week", "día de semana", 18, 3, 2, 73, "time"),
    ("語", "ゴ", "かた.る", "language, word", "idioma, palabra", 14, 3, 2, 53, "language"),
    ("何", "カ", "なに,なん", "what, how many", "qué, cuántos", 7, 3, 2, 59, "question"),
    ("円", "エン", "まる.い", "circle, yen", "círculo, yen", 4, 3, 1, 79, "money,shape"),
    ("万", "マン,バン", "よろず", "ten thousand", "diez mil", 3, 3, 2, 91, "number"),
    ("半", "ハン", "なか.ば", "half", "mitad", 5, 3, 2, 81, "quantity"),
    ("毎", "マイ", "ごと", "every, each", "cada, todos", 6, 3, 2, 74, "time"),
    ("名前", "ナマエ", "", "name", "nombre", 0, 0, 0, 66, "people"),
]

CURATED_EN_VOCAB = [
    # (word, reading, translation_es, translation_ja, pos, freq)
    ("hello", "", "hola", "こんにちは", "greeting", 1),
    ("goodbye", "", "adiós", "さようなら", "greeting", 2),
    ("thank you", "", "gracias", "ありがとう", "greeting", 3),
    ("please", "", "por favor", "お願いします", "greeting", 4),
    ("yes", "", "sí", "はい", "particle", 5),
    ("no", "", "no", "いいえ", "particle", 6),
    ("good morning", "", "buenos días", "おはようございます", "greeting", 7),
    ("good night", "", "buenas noches", "おやすみなさい", "greeting", 8),
    ("sorry", "", "lo siento", "すみません", "greeting", 9),
    ("excuse me", "", "disculpe", "すみません", "greeting", 10),
    ("I", "", "yo", "私", "pronoun", 11),
    ("you", "", "tú, usted", "あなた", "pronoun", 12),
    ("he", "", "él", "彼", "pronoun", 13),
    ("she", "", "ella", "彼女", "pronoun", 14),
    ("we", "", "nosotros", "私たち", "pronoun", 15),
    ("they", "", "ellos", "彼ら", "pronoun", 16),
    ("my", "", "mi", "私の", "pronoun", 17),
    ("your", "", "tu, su", "あなたの", "pronoun", 18),
    ("this", "", "este, esta", "これ", "determiner", 19),
    ("that", "", "ese, esa", "それ", "determiner", 20),
    ("what", "", "qué", "何", "question", 21),
    ("who", "", "quién", "誰", "question", 22),
    ("where", "", "dónde", "どこ", "question", 23),
    ("when", "", "cuándo", "いつ", "question", 24),
    ("why", "", "por qué", "なぜ", "question", 25),
    ("how", "", "cómo", "どうやって", "question", 26),
    ("eat", "", "comer", "食べる", "verb", 27),
    ("drink", "", "beber", "飲む", "verb", 28),
    ("sleep", "", "dormir", "寝る", "verb", 29),
    ("go", "", "ir", "行く", "verb", 30),
    ("come", "", "venir", "来る", "verb", 31),
    ("see", "", "ver", "見る", "verb", 32),
    ("hear", "", "oír", "聞く", "verb", 33),
    ("speak", "", "hablar", "話す", "verb", 34),
    ("read", "", "leer", "読む", "verb", 35),
    ("write", "", "escribir", "書く", "verb", 36),
    ("buy", "", "comprar", "買う", "verb", 37),
    ("sell", "", "vender", "売る", "verb", 38),
    ("work", "", "trabajar", "働く", "verb", 39),
    ("study", "", "estudiar", "勉強する", "verb", 40),
    ("learn", "", "aprender", "学ぶ", "verb", 41),
    ("teach", "", "enseñar", "教える", "verb", 42),
    ("understand", "", "entender", "理解する", "verb", 43),
    ("think", "", "pensar", "思う", "verb", 44),
    ("know", "", "saber, conocer", "知る", "verb", 45),
    ("help", "", "ayudar", "手伝う", "verb", 46),
    ("love", "", "amar", "愛する", "verb", 47),
    ("like", "", "gustar", "好き", "verb", 48),
    ("want", "", "querer", "欲しい", "verb", 49),
    ("need", "", "necesitar", "必要", "verb", 50),
    ("big", "", "grande", "大きい", "adjective", 51),
    ("small", "", "pequeño", "小さい", "adjective", 52),
    ("good", "", "bueno", "良い", "adjective", 53),
    ("bad", "", "malo", "悪い", "adjective", 54),
    ("new", "", "nuevo", "新しい", "adjective", 55),
    ("old", "", "viejo", "古い", "adjective", 56),
    ("hot", "", "caliente", "暑い,熱い", "adjective", 57),
    ("cold", "", "frío", "寒い,冷たい", "adjective", 58),
    ("happy", "", "feliz", "幸せ", "adjective", 59),
    ("sad", "", "triste", "悲しい", "adjective", 60),
    ("hungry", "", "hambriento", "お腹が空いた", "adjective", 61),
    ("tired", "", "cansado", "疲れた", "adjective", 62),
    ("water", "", "agua", "水", "noun", 63),
    ("food", "", "comida", "食べ物", "noun", 64),
    ("house", "", "casa", "家", "noun", 65),
    ("car", "", "coche", "車", "noun", 66),
    ("school", "", "escuela", "学校", "noun", 67),
    ("book", "", "libro", "本", "noun", 68),
    ("friend", "", "amigo", "友達", "noun", 69),
    ("family", "", "familia", "家族", "noun", 70),
    ("morning", "", "mañana", "朝", "noun-time", 71),
    ("afternoon", "", "tarde", "午後", "noun-time", 72),
    ("evening", "", "noche", "晩", "noun-time", 73),
    ("today", "", "hoy", "今日", "noun-time", 74),
    ("tomorrow", "", "mañana", "明日", "noun-time", 75),
    ("yesterday", "", "ayer", "昨日", "noun-time", 76),
    ("one", "", "uno", "一", "number", 77),
    ("two", "", "dos", "二", "number", 78),
    ("three", "", "tres", "三", "number", 79),
    ("four", "", "cuatro", "四", "number", 80),
    ("five", "", "cinco", "五", "number", 81),
    ("six", "", "seis", "六", "number", 82),
    ("seven", "", "siete", "七", "number", 83),
    ("eight", "", "ocho", "八", "number", 84),
    ("nine", "", "nueve", "九", "number", 85),
    ("ten", "", "diez", "十", "number", 86),
    ("hundred", "", "cien", "百", "number", 87),
    ("thousand", "", "mil", "千", "number", 88),
    ("first", "", "primero", "一番目", "ordinal", 89),
    ("last", "", "último", "最後", "ordinal", 90),
    ("more", "", "más", "もっと", "quantity", 91),
    ("less", "", "menos", "少ない", "quantity", 92),
    ("here", "", "aquí", "ここ", "location", 93),
    ("there", "", "allí", "そこ", "location", 94),
    ("left", "", "izquierda", "左", "direction", 95),
    ("right", "", "derecha", "右", "direction", 96),
    ("up", "", "arriba", "上", "direction", 97),
    ("down", "", "abajo", "下", "direction", 98),
    ("always", "", "siempre", "いつも", "adverb", 99),
    ("never", "", "nunca", "決して", "adverb", 100),
]


def import_kanji(conn):
    """Import KANJIDIC or use curated fallback."""
    log("Importing kanji data...")
    existing = conn.execute("SELECT COUNT(*) FROM kanji").fetchone()[0]
    if existing > 0 and "--import-all" not in sys.argv:
        log(f"  ℹ️  {existing} kanji already in DB, skipping")
        return existing

    # Try to parse KANJIDIC XML
    kanji_file = download_dataset("kanjidic", DATASETS["kanjidic"])
    count = 0
    if kanji_file:
        try:
            import gzip
            import xml.etree.ElementTree as ET
            log("  Parsing KANJIDIC2 XML (gzipped)...")
            # KANJIDIC2 is gzipped: use gzip.open() for transparent decompression
            with gzip.open(kanji_file, 'rt', encoding='utf-8') as f:
                tree = ET.parse(f)
            root = tree.getroot()
            characters = root.findall(".//character")
            batch = []
            for char in characters:
                literal = char.findtext("literal", "")
                if not literal or len(literal) > 1:
                    continue
                # Readings
                reading_el = char.find("reading_meaning")
                onyomi = []
                kunyomi = []
                if reading_el is not None:
                    for rmgroup in reading_el.findall("rmgroup"):
                        for r in rmgroup.findall("reading"):
                            r_type = r.get("r_type", "")
                            val = r.text or ""
                            if r_type == "ja_on":
                                onyomi.append(val)
                            elif r_type == "ja_kun":
                                kunyomi.append(val)
                meaning_en = ""
                if reading_el is not None:
                    meanings = reading_el.findall(".//meaning")
                    for m in meanings:
                        if m.get("m_lang") is None:  # English
                            meaning_en = m.text or ""
                            break
                # Stroke count
                misc = char.find("misc")
                stroke_count = 0
                jlpt = 0
                grade = 0
                freq = 0
                if misc is not None:
                    sc = misc.find("stroke_count")
                    if sc is not None and sc.text:
                        stroke_count = int(sc.text)
                    j = misc.find("jlpt")
                    if j is not None and j.text:
                        jlpt = int(j.text)
                    g = misc.find("grade")
                    if g is not None and g.text:
                        grade = int(g.text)
                    f = misc.find("freq")
                    if f is not None and f.text:
                        freq = int(f.text)
                batch.append((
                    literal,
                    ",".join(onyomi),
                    ",".join(kunyomi),
                    meaning_en,
                    "",  # meaning_es (not in KANJIDIC)
                    stroke_count,
                    jlpt,
                    grade,
                    freq,
                    "",  # tags
                ))
                count += 1
                if len(batch) >= 500:
                    conn.executemany(
                        "INSERT OR IGNORE INTO kanji (character, onyomi, kunyomi, meaning_en, meaning_es, stroke_count, jlpt_level, grade, frequency_rank, tags) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        batch
                    )
                    conn.commit()
                    batch = []
            if batch:
                conn.executemany(
                    "INSERT OR IGNORE INTO kanji (character, onyomi, kunyomi, meaning_en, meaning_es, stroke_count, jlpt_level, grade, frequency_rank, tags) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    batch
                )
                conn.commit()
            log(f"  ✅ {count} kanji imported from KANJIDIC2")
        except Exception as e:
            log(f"  ❌ KANJIDIC parse error: {e}")
            kanji_file = None  # Fall through to curated

    if not kanji_file or count == 0:
        log("  ℹ️  Using curated kanji list (80+ characters)")
        batch = CURATED_KANJI
        conn.executemany(
            "INSERT OR IGNORE INTO kanji (character, onyomi, kunyomi, meaning_en, meaning_es, stroke_count, jlpt_level, grade, frequency_rank, tags) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            batch
        )
        conn.commit()
        count = len(batch)
        log(f"  ✅ {count} curated kanji imported")

    return count


def import_word_bank(conn):
    """Import vocabulary with frequency data, or use curated."""
    log("Importing word bank...")
    existing = conn.execute("SELECT COUNT(*) FROM word_bank").fetchone()[0]
    if existing > 0 and "--import-all" not in sys.argv:
        log(f"  ℹ️  {existing} words already in DB, skipping")
        return existing

    # Import curated EN vocabulary (100 essential words with translations)
    count = 0
    batch = []
    for word, reading, trans_es, trans_ja, pos, freq in CURATED_EN_VOCAB:
        batch.append((word, reading, trans_es, "", trans_ja, "en", pos, freq, 0, ""))
        count += 1
        if len(batch) >= 100:
            conn.executemany(
                "INSERT OR IGNORE INTO word_bank (word, reading, translation_es, translation_en, translation_ja, lang, part_of_speech, frequency_rank, jlpt_level, tags) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                batch
            )
            batch = []
    if batch:
        conn.executemany(
            "INSERT OR IGNORE INTO word_bank (word, reading, translation_es, translation_en, translation_ja, lang, part_of_speech, frequency_rank, jlpt_level, tags) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            batch
        )
    conn.commit()
    log(f"  ✅ {count} English vocabulary entries")

    # Try to import Spanish frequency list
    spanish_file = download_dataset("spanish_frequency", DATASETS["spanish_frequency"])
    es_count = 0
    if spanish_file:
        try:
            import tarfile
            log("  Parsing Spanish frequency list...")
            with tarfile.open(spanish_file, "r:gz") as tar:
                for member in tar.getmembers():
                    if member.name.endswith(".csv") or member.name.endswith(".txt"):
                        f = tar.extractfile(member)
                        if f is None:
                            continue
                        content = f.read().decode("utf-8", errors="replace")
                        lines = content.strip().split("\n")
                        batch_es = []
                        for i, line in enumerate(lines):
                            if i >= 500:  # Limit to top 500
                                break
                            parts = line.strip().split()
                            if len(parts) >= 2:
                                word = parts[-1].strip('",').lower()
                                if word and len(word) > 1:
                                    batch_es.append((word, "", "", "", "", "es", "", i + 1, 0, ""))
                                    es_count += 1
                        if batch_es:
                            conn.executemany(
                                "INSERT OR IGNORE INTO word_bank (word, reading, translation_es, translation_en, translation_ja, lang, part_of_speech, frequency_rank, jlpt_level, tags) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                batch_es
                            )
                        conn.commit()
                        log(f"  ✅ {es_count} Spanish words imported from OpenSLR")
                        break
        except Exception as e:
            log(f"  ❌ Spanish frequency parse error: {e}")

    if es_count == 0:
        # Curated Spanish vocabulary — columns: (word, reading, translation_en, translation_ja, lang, pos, freq)
        # Note: translation_es is always "" for lang='es' entries (same language)
        #        translation_en has the English translation
        #        translation_ja has the Japanese translation
        curated_es = [
            ("hola", "", "", "hello", "こんにちは", "es", "greeting", 1, 0, ""),
            ("adiós", "", "", "goodbye", "さようなら", "es", "greeting", 2, 0, ""),
            ("gracias", "", "", "thank you", "ありがとう", "es", "greeting", 3, 0, ""),
            ("por favor", "", "", "please", "お願いします", "es", "greeting", 4, 0, ""),
            ("sí", "", "", "yes", "はい", "es", "particle", 5, 0, ""),
            ("no", "", "", "no", "いいえ", "es", "particle", 6, 0, ""),
            ("bueno", "", "", "good", "良い", "es", "adjective", 7, 0, ""),
            ("malo", "", "", "bad", "悪い", "es", "adjective", 8, 0, ""),
            ("grande", "", "", "big", "大きい", "es", "adjective", 9, 0, ""),
            ("pequeño", "", "", "small", "小さい", "es", "adjective", 10, 0, ""),
            ("hombre", "", "", "man", "男", "es", "noun", 11, 0, ""),
            ("mujer", "", "", "woman", "女", "es", "noun", 12, 0, ""),
            ("niño", "", "", "child", "子", "es", "noun", 13, 0, ""),
            ("casa", "", "", "house", "家", "es", "noun", 14, 0, ""),
            ("agua", "", "", "water", "水", "es", "noun", 15, 0, ""),
            ("comida", "", "", "food", "食べ物", "es", "noun", 16, 0, ""),
            ("amigo", "", "", "friend", "友達", "es", "noun", 17, 0, ""),
            ("familia", "", "", "family", "家族", "es", "noun", 18, 0, ""),
            ("escuela", "", "", "school", "学校", "es", "noun", 19, 0, ""),
            ("coche", "", "", "car", "車", "es", "noun", 20, 0, ""),
            ("comer", "", "", "eat", "食べる", "es", "verb", 21, 0, ""),
            ("beber", "", "", "drink", "飲む", "es", "verb", 22, 0, ""),
            ("dormir", "", "", "sleep", "寝る", "es", "verb", 23, 0, ""),
            ("hablar", "", "", "speak", "話す", "es", "verb", 24, 0, ""),
            ("leer", "", "", "read", "読む", "es", "verb", 25, 0, ""),
            ("comprar", "", "", "buy", "買う", "es", "verb", 26, 0, ""),
            ("trabajar", "", "", "work", "働く", "es", "verb", 27, 0, ""),
            ("estudiar", "", "", "study", "勉強する", "es", "verb", 28, 0, ""),
            ("aprender", "", "", "learn", "学ぶ", "es", "verb", 29, 0, ""),
            ("entender", "", "", "understand", "理解する", "es", "verb", 30, 0, ""),
            ("ayer", "", "", "yesterday", "昨日", "es", "noun-time", 31, 0, ""),
            ("hoy", "", "", "today", "今日", "es", "noun-time", 32, 0, ""),
            ("mañana", "", "", "tomorrow/morning", "朝/明日", "es", "noun-time", 33, 0, ""),
            ("noche", "", "", "night", "夜", "es", "noun-time", 34, 0, ""),
            ("día", "", "", "day", "日", "es", "noun-time", 35, 0, ""),
            ("uno", "", "", "one", "一", "es", "number", 36, 0, ""),
            ("dos", "", "", "two", "二", "es", "number", 37, 0, ""),
            ("tres", "", "", "three", "三", "es", "number", 38, 0, ""),
            ("mucho", "", "", "much/many", "多い", "es", "adjective", 39, 0, ""),
            ("poco", "", "", "few/little", "少ない", "es", "adjective", 40, 0, ""),
        ]
        conn.executemany(
            "INSERT OR IGNORE INTO word_bank (word, reading, translation_es, translation_en, translation_ja, lang, part_of_speech, frequency_rank, jlpt_level, tags) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            curated_es
        )
        conn.commit()
        es_count = len(curated_es)
        log(f"  ✅ {es_count} curated Spanish words imported")

    # Import curated Japanese vocabulary (fix: translation_ja is empty for same-lang)
    curated_ja = [
        ("こんにちは", "konnichiwa", "", "hello", "", "ja", "greeting", 1, 5, ""),
        ("おはようございます", "ohayou gozaimasu", "", "good morning", "", "ja", "greeting", 2, 5, ""),
        ("こんばんは", "konbanwa", "", "good evening", "", "ja", "greeting", 3, 5, ""),
        ("さようなら", "sayounara", "", "goodbye", "", "ja", "greeting", 4, 5, ""),
        ("ありがとう", "arigatou", "", "thank you", "", "ja", "greeting", 5, 5, ""),
        ("すみません", "sumimasen", "", "excuse me/sorry", "", "ja", "greeting", 6, 5, ""),
        ("はい", "hai", "", "yes", "", "ja", "particle", 7, 5, ""),
        ("いいえ", "iie", "", "no", "", "ja", "particle", 8, 5, ""),
        ("私", "watashi", "", "I/me", "", "ja", "pronoun", 9, 5, ""),
        ("あなた", "anata", "", "you", "", "ja", "pronoun", 10, 5, ""),
        ("食べる", "taberu", "", "eat", "", "ja", "verb", 11, 4, ""),
        ("飲む", "nomu", "", "drink", "", "ja", "verb", 12, 4, ""),
        ("寝る", "neru", "", "sleep", "", "ja", "verb", 13, 4, ""),
        ("行く", "iku", "", "go", "", "ja", "verb", 14, 5, ""),
        ("来る", "kuru", "", "come", "", "ja", "verb", 15, 4, ""),
        ("見る", "miru", "", "see/look", "", "ja", "verb", 16, 5, ""),
        ("聞く", "kiku", "", "hear/ask", "", "ja", "verb", 17, 4, ""),
        ("話す", "hanasu", "", "speak", "", "ja", "verb", 18, 4, ""),
        ("読む", "yomu", "", "read", "", "ja", "verb", 19, 4, ""),
        ("書く", "kaku", "", "write", "", "ja", "verb", 20, 4, ""),
        ("買う", "kau", "", "buy", "", "ja", "verb", 21, 4, ""),
        ("勉強する", "benkyou suru", "", "study", "", "ja", "verb", 22, 4, ""),
        ("大きい", "ookii", "", "big", "", "ja", "adjective", 23, 5, ""),
        ("小さい", "chiisai", "", "small", "", "ja", "adjective", 24, 5, ""),
        ("新しい", "atarashii", "", "new", "", "ja", "adjective", 25, 4, ""),
        ("古い", "furui", "", "old", "", "ja", "adjective", 26, 4, ""),
        ("良い", "yoi/ii", "", "good", "", "ja", "adjective", 27, 5, ""),
        ("悪い", "warui", "", "bad", "", "ja", "adjective", 28, 4, ""),
        ("水", "mizu", "", "water", "", "ja", "noun", 29, 5, ""),
        ("食べ物", "tabemono", "", "food", "", "ja", "noun", 30, 4, ""),
        ("家", "ie", "", "house/home", "", "ja", "noun", 31, 5, ""),
        ("学校", "gakkou", "", "school", "", "ja", "noun", 32, 4, ""),
        ("友達", "tomodachi", "", "friend", "", "ja", "noun", 33, 4, ""),
        ("家族", "kazoku", "", "family", "", "ja", "noun", 34, 4, ""),
        ("今日", "kyou", "", "today", "", "ja", "noun-time", 35, 5, ""),
        ("明日", "ashita", "", "tomorrow", "", "ja", "noun-time", 36, 5, ""),
        ("昨日", "kinou", "", "yesterday", "", "ja", "noun-time", 37, 5, ""),
        ("本", "hon", "", "book", "", "ja", "noun", 38, 5, ""),
        ("先生", "sensei", "", "teacher", "", "ja", "noun", 39, 5, ""),
        ("学生", "gakusei", "", "student", "", "ja", "noun", 40, 5, ""),
    ]
    conn.executemany(
        "INSERT OR IGNORE INTO word_bank (word, reading, translation_es, translation_en, translation_ja, lang, part_of_speech, frequency_rank, jlpt_level, tags) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        curated_ja
    )
    conn.commit()
    log(f"  ✅ {len(curated_ja)} Japanese vocabulary entries")

    ja_count = len(curated_ja)
    return count + es_count + ja_count


def import_tatoeba(conn):
    """Import example sentences from Tatoeba (CC-BY 2.0 FR)."""
    log("Importing Tatoeba example sentences...")
    existing = conn.execute("SELECT COUNT(*) FROM example_sentences").fetchone()[0]
    if existing > 100 and "--import-all" not in sys.argv:
        log(f"  ℹ️  {existing} sentences already in DB, skipping")
        return existing

    sentences_file = download_dataset("tatoeba_sentences", DATASETS["tatoeba_sentences"])
    links_file = download_dataset("tatoeba_links", DATASETS["tatoeba_links"])

    if not sentences_file or not links_file:
        log("  ℹ️  Using curated example sentences")
        return _import_curated_sentences(conn)

    try:
        log("  Loading sentences into memory...")
        sentences = {}
        with open(sentences_file, "r", encoding="utf-8", errors="replace") as f:
            reader = csv.reader(f, delimiter="\t")
            for row in reader:
                if len(row) >= 3:
                    sid = row[0].strip()
                    lang = row[1].strip()
                    text = row[2].strip()
                    if lang in ("eng", "spa", "jpn") and text:
                        sentences[sid] = {"lang": lang, "text": text}

        log(f"  Loaded {len(sentences)} filtered sentences")

        log("  Building translations map...")
        # Language pairs we want: eng↔spa, eng↔jpn, spa↔jpn
        lang_map = {"eng": "en", "spa": "es", "jpn": "ja"}
        pairs_found = set()
        translations = {}  # (sid_a, sid_b) -> (lang_a, lang_b)

        with open(links_file, "r", encoding="utf-8", errors="replace") as f:
            reader = csv.reader(f, delimiter="\t")
            for row in reader:
                if len(row) >= 2:
                    sid_a = row[0].strip()
                    sid_b = row[1].strip()
                    if sid_a in sentences and sid_b in sentences:
                        lang_a = sentences[sid_a]["lang"]
                        lang_b = sentences[sid_b]["lang"]
                        if (lang_a, lang_b) in [
                            ("eng", "spa"), ("spa", "eng"),
                            ("eng", "jpn"), ("jpn", "eng"),
                            ("spa", "jpn"), ("jpn", "spa"),
                        ]:
                            pair = (sid_a, sid_b) if sid_a < sid_b else (sid_b, sid_a)
                            if pair not in translations:
                                translations[pair] = (lang_a, lang_b)
                                pairs_found.add((lang_a, lang_b))

        log(f"  Found {len(translations)} bilingual pairs: {pairs_found}")

        # Insert into database (limit to 2000 total for performance)
        batch = []
        limit_per_pair = 300
        count_per_pair = {}
        inserted = 0

        for (sid_a, sid_b), (lang_a, lang_b) in translations.items():
            a_info = sentences[sid_a]
            b_info = sentences[sid_b]

            # Determine source -> target
            text_a = a_info["text"]
            text_b = b_info["text"]
            lang_a_short = lang_map[lang_a]
            lang_b_short = lang_map[lang_b]

            # Insert (lang_a -> lang_b) if both texts have reasonable length
            pair_key = f"{lang_a_short}->{lang_b_short}"
            c = count_per_pair.get(pair_key, 0)
            if c < limit_per_pair and 10 < len(text_a) < 200 and 10 < len(text_b) < 200:
                batch.append((text_a, text_b, lang_a_short, lang_b_short, "tatoeba", 1, ""))
                count_per_pair[pair_key] = c + 1
                inserted += 1

            # Insert (lang_b -> lang_a)
            pair_key_rev = f"{lang_b_short}->{lang_a_short}"
            c = count_per_pair.get(pair_key_rev, 0)
            if c < limit_per_pair and 10 < len(text_a) < 200 and 10 < len(text_b) < 200:
                batch.append((text_b, text_a, lang_b_short, lang_a_short, "tatoeba", 1, ""))
                count_per_pair[pair_key_rev] = c + 1
                inserted += 1

            max_total = _get_limit()
            if max_total > 0 and inserted >= max_total:
                break

        if batch:
            conn.executemany(
                "INSERT INTO example_sentences (sentence, translation, lang, translation_lang, source, difficulty, tags) VALUES (?, ?, ?, ?, ?, ?, ?)",
                batch
            )
            conn.commit()

        log(f"  ✅ {inserted} example sentences imported from Tatoeba")
        for pair_key, c in sorted(count_per_pair.items()):
            log(f"    {pair_key}: {c} sentences")

        return inserted

    except Exception as e:
        log(f"  ❌ Tatoeba import error: {e}")
        return _import_curated_sentences(conn)


def _import_curated_sentences(conn):
    """Fallback curated example sentences."""
    sentences = [
        # EN → ES
        ("Hello, how are you?", "Hola, ¿cómo estás?", "en", "es", 1),
        ("Good morning, my friend.", "Buenos días, mi amigo.", "en", "es", 1),
        ("Thank you very much.", "Muchas gracias.", "en", "es", 1),
        ("I am from Spain.", "Soy de España.", "en", "es", 1),
        ("What is your name?", "¿Cómo te llamas?", "en", "es", 1),
        ("Nice to meet you.", "Mucho gusto.", "en", "es", 1),
        ("Where is the bathroom?", "¿Dónde está el baño?", "en", "es", 1),
        ("How much does this cost?", "¿Cuánto cuesta esto?", "en", "es", 1),
        ("I don't understand.", "No entiendo.", "en", "es", 1),
        ("Could you repeat that?", "¿Podría repetir eso?", "en", "es", 1),
        ("I like coffee.", "Me gusta el café.", "en", "es", 2),
        ("Where are you from?", "¿De dónde eres?", "en", "es", 1),
        ("I need a doctor.", "Necesito un médico.", "en", "es", 1),
        ("What time is it?", "¿Qué hora es?", "en", "es", 1),
        ("I love you.", "Te amo / Te quiero.", "en", "es", 1),
        # ES → EN
        ("Hola, ¿cómo estás?", "Hello, how are you?", "es", "en", 1),
        ("Buenos días a todos.", "Good morning everyone.", "es", "en", 1),
        ("Mucho gusto en conocerte.", "Nice to meet you.", "es", "en", 1),
        ("¿Dónde está la estación?", "Where is the station?", "es", "en", 2),
        ("No hablo inglés muy bien.", "I don't speak English very well.", "es", "en", 2),
        ("La comida está deliciosa.", "The food is delicious.", "es", "en", 2),
        # EN → JA
        ("Good morning.", "おはようございます。", "en", "ja", 1),
        ("Thank you.", "ありがとうございます。", "en", "ja", 1),
        ("My name is John.", "私の名前はジョンです。", "en", "ja", 1),
        ("Nice to meet you.", "はじめまして、よろしくお願いします。", "en", "ja", 1),
        ("I am from America.", "アメリカから来ました。", "en", "ja", 1),
        ("Where is the station?", "駅はどこですか？", "en", "ja", 2),
        ("How much is this?", "これはいくらですか？", "en", "ja", 2),
        ("I like Japanese food.", "日本食が好きです。", "en", "ja", 2),
        ("Please speak slowly.", "ゆっくり話してください。", "en", "ja", 2),
        ("I don't understand.", "わかりません。", "en", "ja", 1),
        # JA → EN
        ("おはようございます。", "Good morning.", "ja", "en", 1),
        ("ありがとうございます。", "Thank you very much.", "ja", "en", 1),
        ("すみません。", "Excuse me / I'm sorry.", "ja", "en", 1),
        ("はい、そうです。", "Yes, that's right.", "ja", "en", 1),
        ("いただきます。", "Bon appetit (before eating).", "ja", "en", 2),
        ("お願いします。", "Please.", "ja", "en", 1),
        # ES → JA
        ("Buenos días.", "おはようございます。", "es", "ja", 1),
        ("Gracias.", "ありがとうございます。", "es", "ja", 1),
        ("¿Cómo te llamas?", "お名前は何ですか？", "es", "ja", 1),
        ("Soy de España.", "スペインから来ました。", "es", "ja", 1),
        ("No entiendo.", "わかりません。", "es", "ja", 1),
        ("Mucho gusto.", "はじめまして。", "es", "ja", 1),
        # JA → ES
        ("おはようございます。", "Buenos días.", "ja", "es", 1),
        ("ありがとうございます。", "Muchas gracias.", "ja", "es", 1),
        ("すみません。", "Disculpe / Lo siento.", "ja", "es", 1),
        ("はい", "Sí.", "ja", "es", 1),
        ("お願いします。", "Por favor.", "ja", "es", 1),
        ("いただきます。", "Buen provecho.", "ja", "es", 2),
    ]

    conn.executemany(
        "INSERT INTO example_sentences (sentence, translation, lang, translation_lang, source, difficulty, tags) VALUES (?, ?, ?, ?, 'curated', ?, '')",
        [(s, t, fl, tl, d) for s, t, fl, tl, d in sentences]
    )
    conn.commit()
    log(f"  ✅ {len(sentences)} curated sentences imported")
    return len(sentences)


def import_verb_conjugations(conn):
    """Import Spanish verb conjugations."""
    log("Importing verb conjugations...")
    existing = conn.execute("SELECT COUNT(*) FROM verb_conjugations").fetchone()[0]
    if existing > 0 and "--import-all" not in sys.argv:
        log(f"  ℹ️  {existing} conjugations already in DB, skipping")
        return existing

    # Curated Spanish verb conjugations for top verbs
    verbs = {
        "hablar": {
            "en": "to speak",
            "present": {
                "yo": "hablo",
                "tú": "hablas",
                "él/ella/usted": "habla",
                "nosotros": "hablamos",
                "vosotros": "habláis",
                "ellos/ellas/ustedes": "hablan",
            },
            "preterite": {
                "yo": "hablé",
                "tú": "hablaste",
                "él/ella/usted": "habló",
                "nosotros": "hablamos",
                "vosotros": "hablasteis",
                "ellos/ellas/ustedes": "hablaron",
            },
        },
        "comer": {
            "en": "to eat",
            "present": {
                "yo": "como",
                "tú": "comes",
                "él/ella/usted": "come",
                "nosotros": "comemos",
                "vosotros": "coméis",
                "ellos/ellas/ustedes": "comen",
            },
            "preterite": {
                "yo": "comí",
                "tú": "comiste",
                "él/ella/usted": "comió",
                "nosotros": "comimos",
                "vosotros": "comisteis",
                "ellos/ellas/ustedes": "comieron",
            },
        },
        "vivir": {
            "en": "to live",
            "present": {
                "yo": "vivo",
                "tú": "vives",
                "él/ella/usted": "vive",
                "nosotros": "vivimos",
                "vosotros": "vivís",
                "ellos/ellas/ustedes": "viven",
            },
            "preterite": {
                "yo": "viví",
                "tú": "viviste",
                "él/ella/usted": "vivió",
                "nosotros": "vivimos",
                "vosotros": "vivisteis",
                "ellos/ellas/ustedes": "vivieron",
            },
        },
        "ser": {
            "en": "to be (permanent)",
            "present": {
                "yo": "soy",
                "tú": "eres",
                "él/ella/usted": "es",
                "nosotros": "somos",
                "vosotros": "sois",
                "ellos/ellas/ustedes": "son",
            },
        },
        "estar": {
            "en": "to be (temporary)",
            "present": {
                "yo": "estoy",
                "tú": "estás",
                "él/ella/usted": "está",
                "nosotros": "estamos",
                "vosotros": "estáis",
                "ellos/ellas/ustedes": "están",
            },
        },
        "tener": {
            "en": "to have",
            "present": {
                "yo": "tengo",
                "tú": "tienes",
                "él/ella/usted": "tiene",
                "nosotros": "tenemos",
                "vosotros": "tenéis",
                "ellos/ellas/ustedes": "tienen",
            },
        },
        "ir": {
            "en": "to go",
            "present": {
                "yo": "voy",
                "tú": "vas",
                "él/ella/usted": "va",
                "nosotros": "vamos",
                "vosotros": "vais",
                "ellos/ellas/ustedes": "van",
            },
        },
        "hacer": {
            "en": "to do/make",
            "present": {
                "yo": "hago",
                "tú": "haces",
                "él/ella/usted": "hace",
                "nosotros": "hacemos",
                "vosotros": "hacéis",
                "ellos/ellas/ustedes": "hacen",
            },
        },
    }

    count = 0
    batch = []
    for infinitive, data in verbs.items():
        trans = data["en"]
        for tense, forms in data.items():
            if tense == "en":
                continue
            for form, conjugated in forms.items():
                batch.append((infinitive, "es", tense, form, conjugated, trans))
                count += 1
                if len(batch) >= 50:
                    conn.executemany(
                        "INSERT INTO verb_conjugations (infinitive, lang, tense, form, conjugated, translation) VALUES (?, ?, ?, ?, ?, ?)",
                        batch
                    )
                    batch = []
    if batch:
        conn.executemany(
            "INSERT INTO verb_conjugations (infinitive, lang, tense, form, conjugated, translation) VALUES (?, ?, ?, ?, ?, ?)",
            batch
        )
    conn.commit()
    log(f"  ✅ {count} Spanish verb conjugations imported")
    return count


def main():
    log("=" * 50)
    log("  Grammar App — Open Data Importer v1.0")
    log("  Datasets marked with [ℹ️] are cached")
    log("=" * 50)

    # Ensure database + new tables exist
    from database import init_db
    init_db()

    conn = get_db()
    t0 = time.time()

    # Run imports sequentially
    kanji = import_kanji(conn)
    vocab = import_word_bank(conn)
    sentences = import_tatoeba(conn)
    conjugations = import_verb_conjugations(conn)

    # Summary
    elapsed = int((time.time() - t0) * 1000)
    log("\n" + "=" * 50)
    log("  📊 IMPORT SUMMARY")
    log("=" * 50)
    log(f"  Kanji characters:     {conn.execute('SELECT COUNT(*) FROM kanji').fetchone()[0]}")
    log(f"  Word bank entries:    {conn.execute('SELECT COUNT(*) FROM word_bank').fetchone()[0]}")
    log(f"  Example sentences:    {conn.execute('SELECT COUNT(*) FROM example_sentences').fetchone()[0]}")
    log(f"  Verb conjugations:    {conn.execute('SELECT COUNT(*) FROM verb_conjugations').fetchone()[0]}")
    log(f"  Total time:           {elapsed}ms")
    log(f"  License:              Tatoeba CC-BY 2.0 FR, EDRDG CC-BY-SA 4.0, OpenSLR CC-BY-SA 3.0")
    log(f"  Attribution:          Includes data from Tatoeba.org (CC-BY 2.0 FR),")
    log(f"                        EDRDG JMdict/KANJIDIC (CC-BY-SA 4.0)")
    log("=" * 50)

    conn.close()


if __name__ == "__main__":
    main()
