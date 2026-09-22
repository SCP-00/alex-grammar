#!/usr/bin/env python3
"""
Alex Grammar — Database Module v3.4
SQLite database with multi-language content (ES/EN/JA, 6 pairs).
Standalone — no dependencies on Alex Voice.
"""

import sqlite3
import json
from pathlib import Path
from datetime import datetime, timedelta

SHARED_ALEX = Path.home() / ".local/share/alex"
DB_PATH = SHARED_ALEX / "data" / "grammar" / "grammar.db"


def _ensure_db_dir():
    """Crea el directorio de la DB si no existe (sqlite no lo crea solo)."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)


def get_db():
    _ensure_db_dir()
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            display_name TEXT NOT NULL,
            native_lang TEXT DEFAULT 'es',
            target_lang TEXT DEFAULT 'ja',
            xp INTEGER DEFAULT 0,
            level INTEGER DEFAULT 1,
            hearts INTEGER DEFAULT 5,
            streak_days INTEGER DEFAULT 0,
            last_practice_date TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS units (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            icon TEXT DEFAULT '📚',
            color TEXT DEFAULT '#6366f1',
            sort_order INTEGER DEFAULT 0,
            required_level INTEGER DEFAULT 0,
            lang_group TEXT DEFAULT 'all',
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS lessons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            unit_id INTEGER REFERENCES units(id),
            name TEXT NOT NULL,
            description TEXT,
            sort_order INTEGER DEFAULT 0,
            xp_reward INTEGER DEFAULT 10,
            is_boss_lesson BOOLEAN DEFAULT 0,
            lang_pair TEXT DEFAULT 'es→ja',
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS exercises (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lesson_id INTEGER REFERENCES lessons(id),
            exercise_type TEXT NOT NULL,
            question TEXT NOT NULL,
            correct_answer TEXT NOT NULL,
            options TEXT,
            hint TEXT,
            explanation TEXT,
            audio_text TEXT,
            sort_order INTEGER DEFAULT 0,
            difficulty INTEGER DEFAULT 1,
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS user_progress (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER REFERENCES users(id),
            exercise_id INTEGER REFERENCES exercises(id),
            is_correct BOOLEAN NOT NULL,
            time_spent_ms INTEGER,
            attempts INTEGER DEFAULT 1,
            practiced_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS lesson_progress (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER REFERENCES users(id),
            lesson_id INTEGER REFERENCES lessons(id),
            completed BOOLEAN DEFAULT 0,
            score INTEGER DEFAULT 0,
            hearts_lost INTEGER DEFAULT 0,
            completed_at TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            UNIQUE(user_id, lesson_id)
        );

        CREATE TABLE IF NOT EXISTS streak_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER REFERENCES users(id),
            practice_date TEXT NOT NULL,
            exercises_done INTEGER DEFAULT 0,
            UNIQUE(user_id, practice_date)
        );

        CREATE TABLE IF NOT EXISTS vocabulary (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER REFERENCES users(id),
            word TEXT NOT NULL,
            translation TEXT NOT NULL,
            source_lang TEXT NOT NULL,
            target_lang TEXT NOT NULL,
            mastery_level INTEGER DEFAULT 0,
            next_review_date TEXT,
            last_reviewed TEXT,
            times_correct INTEGER DEFAULT 0,
            times_wrong INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE INDEX IF NOT EXISTS idx_exercises_lesson ON exercises(lesson_id);
        CREATE INDEX IF NOT EXISTS idx_lessons_unit ON lessons(unit_id);
        CREATE INDEX IF NOT EXISTS idx_lessons_pair ON lessons(lang_pair);
        CREATE INDEX IF NOT EXISTS idx_user_progress_user ON user_progress(user_id);
        CREATE INDEX IF NOT EXISTS idx_lesson_progress_user ON lesson_progress(user_id);
        CREATE INDEX IF NOT EXISTS idx_vocabulary_user ON vocabulary(user_id);
        CREATE TABLE IF NOT EXISTS word_bank (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            word TEXT NOT NULL,
            reading TEXT,
            translation_es TEXT,
            translation_en TEXT,
            translation_ja TEXT,
            lang TEXT NOT NULL,
            part_of_speech TEXT,
            frequency_rank INTEGER,
            jlpt_level INTEGER,
            tags TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS kanji (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            character TEXT NOT NULL UNIQUE,
            onyomi TEXT,
            kunyomi TEXT,
            meaning_en TEXT,
            meaning_es TEXT,
            stroke_count INTEGER,
            jlpt_level INTEGER,
            grade INTEGER,
            frequency_rank INTEGER,
            tags TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS verb_conjugations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            infinitive TEXT NOT NULL,
            lang TEXT NOT NULL,
            tense TEXT NOT NULL,
            form TEXT NOT NULL,
            conjugated TEXT NOT NULL,
            translation TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS example_sentences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sentence TEXT NOT NULL,
            translation TEXT NOT NULL,
            lang TEXT NOT NULL,
            translation_lang TEXT NOT NULL,
            source TEXT DEFAULT 'tatoeba',
            difficulty INTEGER DEFAULT 1,
            tags TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE INDEX IF NOT EXISTS idx_word_bank_lang ON word_bank(lang);
        CREATE INDEX IF NOT EXISTS idx_word_bank_freq ON word_bank(frequency_rank);
        CREATE INDEX IF NOT EXISTS idx_kanji_jlpt ON kanji(jlpt_level);
        CREATE INDEX IF NOT EXISTS idx_example_lang ON example_sentences(lang);
        CREATE INDEX IF NOT EXISTS idx_streak_log_user ON streak_log(user_id);
    """)
    # Migration: add lang_pair column if missing
    try:
        conn.execute("ALTER TABLE lessons ADD COLUMN lang_pair TEXT DEFAULT 'es→ja'")
        print("[GrammarDB] Migration: added lang_pair column")
    except sqlite3.OperationalError:
        pass
    try:
        conn.execute("ALTER TABLE units ADD COLUMN lang_group TEXT DEFAULT 'all'")
        print("[GrammarDB] Migration: added lang_group column")
    except sqlite3.OperationalError:
        pass
    
    conn.commit()
    conn.close()
    print(f"[GrammarDB] Database initialized at {DB_PATH}")


def _create_lesson(conn, unit_id, name, desc, order, xp=10, is_boss=0, lang_pair="es→ja"):
    conn.execute(
        "INSERT INTO lessons (unit_id, name, description, sort_order, xp_reward, is_boss_lesson, lang_pair) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (unit_id, name, desc, order, xp, is_boss, lang_pair)
    )
    return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


def _create_exercise(conn, lesson_id, etype, question, answer, options=None, hint=None, explanation=None, audio=None, order=1, diff=1):
    conn.execute(
        "INSERT INTO exercises (lesson_id, exercise_type, question, correct_answer, options, hint, explanation, audio_text, sort_order, difficulty) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (lesson_id, etype, question, answer, json.dumps(options) if options else None, hint, explanation, audio, order, diff)
    )


def _add_japanese_content(conn):
    """Units & lessons for learning Japanese (from ES or EN)."""
    conn.execute("INSERT INTO units (name, description, icon, color, sort_order, lang_group) VALUES ('Hiragana', 'Learn the basic Japanese syllabary', 'あ', '#6366f1', 1, 'ja')")
    conn.execute("INSERT INTO units (name, description, icon, color, sort_order, lang_group) VALUES ('Katakana', 'Foreign words and emphasis', 'ア', '#8b5cf6', 2, 'ja')")
    conn.execute("INSERT INTO units (name, description, icon, color, sort_order, required_level, lang_group) VALUES ('Greetings & Politeness', 'Essential Japanese greetings with formal and casual forms', '👋', '#06b6d4', 3, 1, 'ja')")
    conn.execute("INSERT INTO units (name, description, icon, color, sort_order, required_level, lang_group) VALUES ('Self Introduction', 'Introduce yourself in Japanese', '🙋', '#10b981', 4, 2, 'ja')")
    conn.execute("INSERT INTO units (name, description, icon, color, sort_order, required_level, lang_group) VALUES ('Numbers & Counting', 'Count in Japanese with proper counters', '🔢', '#f59e0b', 5, 3, 'ja')")
    conn.execute("INSERT INTO units (name, description, icon, color, sort_order, required_level, lang_group) VALUES ('Food & Drink', 'Ordering food and talking about meals', '🍜', '#ef4444', 6, 4, 'ja')")
    conn.execute("INSERT INTO units (name, description, icon, color, sort_order, required_level, lang_group) VALUES ('Daily Life', 'Talk about your daily routine in Japanese', '📅', '#3b82f6', 7, 5, 'ja')")
    conn.execute("INSERT INTO units (name, description, icon, color, sort_order, required_level, lang_group) VALUES ('Travel & Directions', 'Ask for directions and navigate Japan', '🗾', '#ec4899', 8, 6, 'ja')")

    # ES→JA Lessons
    lid = _create_lesson(conn, 3, "Basic Greetings", "こんにちは, おはよう, こんばんは", 1, 10, 0, "es→ja")
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'Good morning' in Japanese?", "おはようございます", ["こんにちは", "おはようございます", "ありがとう", "さようなら"], "Used before 10 AM", "おはようございます (ohayou gozaimasu) is the polite morning greeting.", "おはようございます", 1, 1)
    _create_exercise(conn, lid, "fill_blank", "Complete: お___ようございます", "は", None, "The second character is 'ha' (は)", "Ohayou gozaimasu is written おはようございます in hiragana.", None, 2, 1)
    _create_exercise(conn, lid, "translate", "Translate to Japanese: 'Good evening'", "こんばんは", None, "Polite evening greeting", "こんばんは (konbanwa) is used in the evening.", None, 3, 1)
    _create_exercise(conn, lid, "multiple_choice", "When do you say おはようございます?", "Morning", ["Morning", "Afternoon", "Evening", "Night"], "Think about the sun rising", "おはよう comes from 早い (hayai = early), so it's for morning.", "おはようございます", 4, 1)
    _create_exercise(conn, lid, "word_bank", "Arrange: afternoon good hello", "こんにちは", ["こんにちは", "おはよう", "こんばんは", "さようなら"], "It's the most common daytime greeting", "こんにちは (konnichiwa) is used from late morning to evening.", None, 5, 1)
    
    lid = _create_lesson(conn, 3, "Thanks & Apologies", "ありがとう and すみません", 2, 10, 0, "es→ja")
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'Thank you' politely?", "ありがとうございます", ["ありがとう", "ありがとうございます", "すみません", "どういたしまして"], "Add ございます for polite form", "ありがとうございます is the polite form. ありがとう is casual.", "ありがとうございます", 1, 1)
    _create_exercise(conn, lid, "fill_blank", "Complete: あり___とう", "が", None, "Middle character is 'ga'", "Ari-ga-tou: the 'ga' is small and connects the sounds.", None, 2, 1)
    _create_exercise(conn, lid, "translate", "How do you say 'Excuse me / Sorry' in Japanese?", "すみません", None, "Use this for both apology and getting attention", "すみません (sumimasen) means both 'excuse me' and 'I'm sorry'.", None, 3, 1)
    _create_exercise(conn, lid, "multiple_choice", "What's the casual form of 'thank you'?", "ありがとう", ["ありがとう", "ありがとうございます", "すみません", "ごめん"], "Used with friends and family", "ありがとう (arigatou) is casual. For friends and family only.", "ありがとう", 4, 1)

    lid = _create_lesson(conn, 3, "Goodbye & See You", "さようなら, じゃあね, また明日", 3, 10, 0, "es→ja")
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'Goodbye' (formal) in Japanese?", "さようなら", ["さようなら", "じゃあね", "また明日", "バイバイ"], "Used in formal situations or when you won't see someone for a while", "さようなら (sayounara) is formal goodbye. Can sound final.", "さようなら", 1, 1)
    _create_exercise(conn, lid, "translate", "How do you say 'See you tomorrow'?", "また明日", None, "また (mata) = again, 明日 (ashita) = tomorrow", "また明日 (mata ashita) is a common casual goodbye.", None, 2, 1)
    _create_exercise(conn, lid, "fill_blank", "Complete: じゃ___ね", "あ", None, "Casual goodbye sound 'jaa ne'", "じゃあね (jaa ne) is very casual, like 'see ya!'.", None, 3, 1)
    _create_exercise(conn, lid, "word_bank", "Arrange: tomorrow see again", "また明日", ["また明日", "さようなら", "じゃあね", "おやすみ"], "Mata = again, ashita = tomorrow", "また明日 (mata ashita) is the most common 'see you tomorrow'.", None, 4, 1)

    lid = _create_lesson(conn, 4, "Introducing Yourself", "はじめまして, 名前, よろしく", 1, 10, 0, "es→ja")
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'Nice to meet you' in Japanese?", "はじめまして", ["はじめまして", "ありがとう", "こんにちは", "お元気ですか"], "First meeting phrase", "はじめまして (hajimemashite) literally means 'for the first time'.", "はじめまして", 1, 1)
    _create_exercise(conn, lid, "fill_blank", "Complete: 私の名前___田中です", "は", None, "Topic marking particle", "私の名前は田中です (watashi no namae wa Tanaka desu) = My name is Tanaka.", None, 2, 1)
    _create_exercise(conn, lid, "translate", "How do you say 'My name is Carlos' in Japanese?", "私の名前はカルロスです", None, "Use 私 (watashi) for I/me", "私の名前はカルロスです (watashi no namae wa Karrosu desu)", None, 3, 1)
    _create_exercise(conn, lid, "multiple_choice", "What does よろしくお願いします mean?", "Please treat me well / Nice to meet you", ["Goodbye", "Nice to meet you", "Thank you", "Sorry"], "Final phrase after introducing yourself", "よろしくお願いします (yoroshiku onegaishimasu) ends the introduction.", "よろしくお願いします", 4, 2)
    _create_exercise(conn, lid, "word_bank", "Arrange: pleased meet nice to you", "はじめましてよろしくお願いします", ["はじめまして", "よろしくお願いします", "ありがとう", "すみません"], "Standard introduction sequence", "はじめまして → name → よろしくお願いします is the standard flow.", None, 5, 2)

    lid = _create_lesson(conn, 4, "Where Are You From?", "出身, 国, 人", 2, 10, 0, "es→ja")
    _create_exercise(conn, lid, "multiple_choice", "How do you ask 'Where are you from?'", "出身はどこですか", ["名前は何ですか", "出身はどこですか", "国はどこですか", "どこから来ましたか"], "出身 (shusshin) = origin/hometown", "出身はどこですか (shusshin wa doko desu ka) is the standard question.", "出身はどこですか", 1, 2)
    _create_exercise(conn, lid, "fill_blank", "Complete: スペイン___来ました", "から", None, "From particle", "スペインから来ました (Supein kara kimashita) = I came from Spain.", None, 2, 2)
    _create_exercise(conn, lid, "translate", "How do you say 'I am from Mexico'?", "メキシコ出身です", None, "出身 (shusshin) means origin", "メキシコ出身です (Mekishiko shusshin desu)", None, 3, 2)
    _create_exercise(conn, lid, "multiple_choice", "What does スペイン人 mean?", "Spanish person", ["Spain country", "Spanish person", "Spanish food", "Spanish language"], "人 (jin) = person", "スペイン人 (Supein-jin) = Spanish person. 人 suffix indicates nationality.", None, 4, 2)

    lid = _create_lesson(conn, 5, "Numbers 1-10", "いち, に, さん, し/よん, ご, ろく, しち/なな, はち, きゅう, じゅう", 1, 10, 0, "es→ja")
    _create_exercise(conn, lid, "multiple_choice", "What is 3 in Japanese?", "さん", ["いち", "に", "さん", "し"], "San is the number three", "いち(1), に(2), さん(3), し/よん(4), ご(5)", None, 1, 1)
    _create_exercise(conn, lid, "fill_blank", "Complete: ___ (7) wa nan desu ka?", "なな/しち", None, "7 can be nana or shichi", "Both なな (nana) and しち (shichi) are correct for 7.", None, 2, 1)
    _create_exercise(conn, lid, "translate", "What is 10 in Japanese?", "じゅう", None, "Juu = 10", "じゅう (juu) is 10. All larger numbers are combinations of 1-10.", None, 3, 1)
    _create_exercise(conn, lid, "multiple_choice", "What is 8 in Japanese?", "はち", ["ご", "ろく", "しち", "はち"], "Hachi = 8", "はち (hachi) sounds like 'hachi' - think of a figure 8.", None, 4, 1)

    # EN→JA Lessons
    lid = _create_lesson(conn, 3, "Hello & Goodbye (EN)", "Essential Japanese greetings for English speakers", 1, 10, 0, "en→ja")
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'Good morning' in Japanese?", "おはようございます", ["こんにちは", "おはようございます", "こんばんは", "おやすみなさい"], "Use before 10 AM", "おはようございます (ohayou gozaimasu) is the polite morning greeting.", "おはようございます", 1, 1)
    _create_exercise(conn, lid, "translate", "How do you say 'Hello' in Japanese?", "こんにちは", None, "Used from late morning to evening", "こんにちは (konnichiwa) is the standard daytime greeting.", None, 2, 1)
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'Thank you very much'?", "ありがとうございます", ["ありがとう", "ありがとうございます", "どうも", "すみません"], "Polite form adds ございます", "ありがとうございます (arigatou gozaimasu) is the polite thank you.", "ありがとうございます", 3, 1)
    _create_exercise(conn, lid, "fill_blank", "Complete: Sa___nara (goodbye)", "よう", None, "Sayounara", "さようなら (sayounara) is a formal goodbye.", None, 4, 1)

    lid = _create_lesson(conn, 4, "Introduce Yourself (EN)", "はじめまして, name, from", 1, 10, 0, "en→ja")
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'Nice to meet you'?", "はじめまして", ["ありがとう", "はじめまして", "お元気ですか", "よろしく"], "First meeting phrase", "はじめまして (hajimemashite) starts every introduction.", "はじめまして", 1, 1)
    _create_exercise(conn, lid, "translate", "How do you say 'I am John' in Japanese?", "私はジョンです", None, "Watashi wa John desu", "私はジョンです (watashi wa John desu) = I am John.", None, 2, 1)
    _create_exercise(conn, lid, "fill_blank", "Complete: アメリカ___来ました", "から", None, "From particle", "アメリカから来ました (Amerika kara kimashita) = I came from America.", None, 3, 2)
    _create_exercise(conn, lid, "multiple_choice", "What does よろしくお願いします mean?", "Please treat me well", ["Hello", "Goodbye", "Thank you", "Please treat me well"], "End of introduction phrase", "よろしくお願いします (yoroshiku onegaishimasu) ends the introduction politely.", None, 4, 2)


def _add_english_content(conn):
    conn.execute("INSERT INTO units (name, description, icon, color, sort_order, lang_group) VALUES ('English Basics', 'Essential English greetings and phrases', '🔤', '#f97316', 10, 'en')")
    conn.execute("INSERT INTO units (name, description, icon, color, sort_order, required_level, lang_group) VALUES ('Introductions', 'Introduce yourself in English', '🤝', '#84cc16', 11, 1, 'en')")
    conn.execute("INSERT INTO units (name, description, icon, color, sort_order, required_level, lang_group) VALUES ('Numbers & Time', 'Count, tell time, and make appointments', '⏰', '#14b8a6', 12, 2, 'en')")
    conn.execute("INSERT INTO units (name, description, icon, color, sort_order, required_level, lang_group) VALUES ('Food & Shopping', 'Order food and shop in English', '🛒', '#e11d48', 13, 3, 'en')")
    conn.execute("INSERT INTO units (name, description, icon, color, sort_order, required_level, lang_group) VALUES ('Travel & Directions', 'Ask for directions and travel phrases', '✈️', '#7c3aed', 14, 4, 'en')")
    conn.execute("INSERT INTO units (name, description, icon, color, sort_order, required_level, lang_group) VALUES ('Work & Business', 'Professional English for work', '💼', '#64748b', 15, 5, 'en')")

    # ES→EN Lessons
    lid = _create_lesson(conn, 9, "Basic Greetings (ES→EN)", "Hello, how are you? I'm fine", 1, 10, 0, "es→en")
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'Hola' in English?", "Hello", ["Hello", "Goodbye", "Thank you", "Please"], "The most basic greeting", "'Hello' is the standard greeting in English.", "Hello", 1, 1)
    _create_exercise(conn, lid, "translate", "How do you say '¿Cómo estás?' in English?", "How are you?", None, "Question about well-being", "'How are you?' is the standard way to ask about someone's state.", None, 2, 1)
    _create_exercise(conn, lid, "fill_blank", "Complete: I'm f___ (bien)", "ine", None, "F-i-n-e", "I'm fine = estoy bien. Also: I'm good, I'm doing well.", None, 3, 1)
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'Buenos días' in English?", "Good morning", ["Good night", "Good morning", "Good afternoon", "Hello"], "The time-specific morning greeting", "Good morning = buenos días. Good afternoon = buenas tardes.", "Good morning", 4, 1)
    _create_exercise(conn, lid, "word_bank", "Arrange: Good evening you how are", "Good evening, how are you?", ["Good evening", "how are you", "hello", "fine"], "Complete polite greeting", "Good evening, how are you? is a polite evening greeting.", None, 5, 1)

    lid = _create_lesson(conn, 9, "Polite Expressions (ES→EN)", "Please, thank you, sorry, excuse me", 2, 10, 0, "es→en")
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'Por favor' in English?", "Please", ["Please", "Thank you", "Sorry", "Excuse me"], "Essential politeness word", "'Please' is used when requesting something.", "Please", 1, 1)
    _create_exercise(conn, lid, "translate", "How do you say 'Gracias' in English?", "Thank you", None, "Basic gratitude", "'Thank you' is the standard way to express gratitude.", None, 2, 1)
    _create_exercise(conn, lid, "fill_blank", "Complete: E___use me (disculpe)", "xc", None, "Ex-c-use", "'Excuse me' is used to get attention or apologize.", None, 3, 1)
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'Lo siento' in English?", "I'm sorry", ["Thank you", "Please", "I'm sorry", "Excuse me"], "Apologizing", "'I'm sorry' is the standard apology. Also: 'I apologize' (formal).", "I'm sorry", 4, 1)

    lid = _create_lesson(conn, 9, "Introductions (ES→EN)", "My name is, I'm from, nice to meet you", 3, 10, 0, "es→en")
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'Me llamo Carlos'?", "My name is Carlos", ["I am Carlos", "My name is Carlos", "Carlos is me", "I'm called Carlos"], "Standard introduction", "'My name is + name' is the standard way to introduce yourself.", None, 1, 1)
    _create_exercise(conn, lid, "translate", "How do you say 'Soy de España'?", "I'm from Spain", None, "Country origin", "'I'm from + country' indicates your origin.", None, 2, 1)
    _create_exercise(conn, lid, "fill_blank", "Complete: Nice to m___ you", "ee", None, "M-e-e-t", "'Nice to meet you' is said when meeting someone for the first time.", None, 3, 1)
    _create_exercise(conn, lid, "multiple_choice", "How do you ask '¿De dónde eres?'?", "Where are you from?", ["What is your name", "Where are you from", "How old are you", "Where do you live"], "Asking about origin", "'Where are you from?' asks about your hometown or country.", None, 4, 1)
    _create_exercise(conn, lid, "word_bank", "Arrange: is my name Ana", "My name is Ana", ["my is", "name", "Ana", "is"], "Simple introduction order", "My name is Ana is the correct word order in English.", None, 5, 1)

    lid = _create_lesson(conn, 10, "Talking About Yourself (ES→EN)", "I am, I work, I live, I like", 1, 10, 0, "es→en")
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'Tengo 25 años'?", "I'm 25 years old", ["I have 25 years", "I'm 25 years old", "I am 25 year", "25 years I am"], "Age expression in English uses 'to be'", "In English we say 'I AM 25 years old', not 'I HAVE 25 years'.", None, 1, 2)
    _create_exercise(conn, lid, "translate", "How do you say 'Trabajo como ingeniero'?", "I work as an engineer", None, "Job description", "'I work as a/an + profession' describes your job.", None, 2, 2)
    _create_exercise(conn, lid, "fill_blank", "Complete: I l___ in Madrid", "ive", None, "L-i-v-e", "'I live in + city' says where you reside.", None, 3, 2)
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'Me gusta el café'?", "I like coffee", ["I like coffee", "I love coffee", "Coffee I like", "I am like coffee"], "Expressing preferences", "'I like + noun' expresses likes. 'I like coffee' = me gusta el café.", None, 4, 2)

    # EN→ES Lessons
    lid = _create_lesson(conn, 9, "Basic Greetings (EN→ES)", "Hola, buenos días, ¿cómo estás?", 1, 10, 0, "en→es")
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'Hello' in Spanish?", "Hola", ["Hola", "Adiós", "Gracias", "Por favor"], "The most basic Spanish greeting", "Hola (OH-lah) is the standard greeting in Spanish.", "Hola", 1, 1)
    _create_exercise(conn, lid, "translate", "How do you say 'Good morning' in Spanish?", "Buenos días", None, "Morning greeting", "Buenos días (BWEH-nos DEE-as) is used in the morning until lunchtime.", None, 2, 1)
    _create_exercise(conn, lid, "fill_blank", "Complete: Buenas t___ (good afternoon)", "ardes", None, "T-a-r-d-e-s", "Buenas tardes (BWEH-nas TAR-des) is used from lunch until evening.", None, 3, 1)
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'How are you?' (informal) in Spanish?", "¿Cómo estás?", ["¿Cómo está?", "¿Cómo estás?", "¿Qué tal?", "¿Cómo eres?"], "Tú form (informal)", "'¿Cómo estás?' is used with friends and people your age.", None, 4, 1)
    _create_exercise(conn, lid, "word_bank", "Arrange: bien gracias estoy muy", "Estoy muy bien, gracias", ["estoy", "muy", "bien", "gracias"], "Standard response to greeting", "Estoy muy bien, gracias = I'm very well, thank you.", None, 5, 1)

    lid = _create_lesson(conn, 9, "Polite Expressions (EN→ES)", "Por favor, gracias, lo siento", 2, 10, 0, "en→es")
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'Please' in Spanish?", "Por favor", ["Por favor", "Gracias", "De nada", "Perdón"], "Essential politeness", "Por favor (por fah-VOR) is used when requesting something.", "Por favor", 1, 1)
    _create_exercise(conn, lid, "translate", "How do you say 'Thank you very much' in Spanish?", "Muchas gracias", None, "Gratitude", "Muchas gracias (MOO-chas GRAH-see-as) is the standard thanks.", None, 2, 1)
    _create_exercise(conn, lid, "fill_blank", "Complete: Lo s___nto (I'm sorry)", "ie", None, "S-i-e-nto", "Lo siento (loh see-EHN-toh) is how you apologize in Spanish.", None, 3, 1)
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'You're welcome' in Spanish?", "De nada", ["Por favor", "De nada", "Gracias", "Lo siento"], "Response to thanks", "De nada (deh NAH-dah) = literally 'it's nothing', the standard 'you're welcome'.", None, 4, 1)

    lid = _create_lesson(conn, 10, "Introduce Yourself (EN→ES)", "Me llamo, soy de, mucho gusto", 1, 10, 0, "en→es")
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'My name is' in Spanish?", "Me llamo", ["Mi nombre es", "Me llamo", "Yo soy", "Me nombre"], "Standard self-introduction", "'Me llamo' (meh YAH-moh) literally 'I call myself' is the most common way to say your name.", None, 1, 1)
    _create_exercise(conn, lid, "translate", "How do you say 'I am from the United States'?", "Soy de los Estados Unidos", None, "Origin", "'Soy de + country' = I am from + country.", None, 2, 1)
    _create_exercise(conn, lid, "fill_blank", "Complete: Mucho g___to (nice to meet you)", "us", None, "G-u-s-to", "Mucho gusto (MOO-chō GOOS-toh) = pleasure to meet you.", None, 3, 1)
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'I am a teacher' in Spanish?", "Soy profesor", ["Estoy profesor", "Soy profesor", "Yo profesor", "Soy un profesor"], "Profession with 'soy'", "Use 'soy' (ser) for permanent states like profession: 'Soy profesor'.", None, 4, 2)
    _create_exercise(conn, lid, "word_bank", "Arrange: you meet nice to mucho gusto", "Mucho gusto, nice to meet you", ["Mucho gusto", "hola", "gracias", "adiós"], "Understanding bilingual greetings", "Mucho gusto is the Spanish equivalent of 'nice to meet you'.", None, 5, 1)

    lid = _create_lesson(conn, 10, "Numbers 1-20 (EN→ES)", "Uno, dos, tres... counting in Spanish", 2, 15, 0, "en→es")
    _create_exercise(conn, lid, "multiple_choice", "What is 1 in Spanish?", "Uno", ["Uno", "Dos", "Tres", "Uno/a"], "The number one", "Uno (OO-noh) = 1. Before masculine nouns, it becomes 'un'.", None, 1, 1)
    _create_exercise(conn, lid, "fill_blank", "Complete: C___tro (4)", "ua", None, "C-u-a-tro", "Cuatro = 4. C-inco = 5. S-eis = 6.", None, 2, 1)
    _create_exercise(conn, lid, "translate", "What is 15 in Spanish?", "Quince", None, "15 = quince", "Quince (KEEN-say) = 15. Diez (10) + cinco (5) = quince.", None, 3, 1)
    _create_exercise(conn, lid, "multiple_choice", "What is 20 in Spanish?", "Veinte", ["Doce", "Veinte", "Veintidós", "Diez"], "Twenty", "Veinte (BAYN-tay) = 20. Veintiuno (21), veintidós (22).", None, 4, 1)


def _add_spanish_content(conn):
    conn.execute("INSERT INTO units (name, description, icon, color, sort_order, lang_group) VALUES ('Spanish Basics', 'Essential Spanish greetings and phrases', '🟠', '#e11d48', 20, 'es')")
    conn.execute("INSERT INTO units (name, description, icon, color, sort_order, required_level, lang_group) VALUES ('Presentaciones', 'Introduce yourself in Spanish', '🤝', '#f43f5e', 21, 1, 'es')")
    conn.execute("INSERT INTO units (name, description, icon, color, sort_order, required_level, lang_group) VALUES ('Vocabulario Diario', 'Daily vocabulary and common phrases', '📖', '#a855f7', 22, 2, 'es')")
    conn.execute("INSERT INTO units (name, description, icon, color, sort_order, required_level, lang_group) VALUES ('Comida y Bebida', 'Food, drink, and restaurant phrases', '🍽️', '#ef4444', 23, 3, 'es')")
    conn.execute("INSERT INTO units (name, description, icon, color, sort_order, required_level, lang_group) VALUES ('Viajes', 'Travel and directions in Spanish', '🗺️', '#3b82f6', 24, 4, 'es')")

    lid = _create_lesson(conn, 16, "Basic Conversation (EN→ES)", "¿Qué tal?, ¿Cómo está?, regular, bien", 1, 10, 0, "en→es")
    _create_exercise(conn, lid, "multiple_choice", "How do you ask 'What's up?' informally in Spanish?", "¿Qué tal?", ["¿Cómo está?", "¿Qué tal?", "¿Qué haces?", "¿Cómo eres?"], "Very common casual greeting", "'¿Qué tal?' (keh tahl) is a very common informal greeting in Spain.", None, 1, 2)
    _create_exercise(conn, lid, "translate", "How do you say 'I'm fine, and you?' (formal)?", "Estoy bien, ¿y usted?", None, "Usted = formal you", "'Estoy bien, ¿y usted?' = I'm fine, and you? (formal).", None, 2, 2)
    _create_exercise(conn, lid, "fill_blank", "Complete: M___ o menos (so-so)", "ás", None, "M-á-s o menos", "'Más o menos' = 'more or less', used to say you're okay or average.", None, 3, 2)
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'Pleased to meet you' in Spanish?", "Mucho gusto", ["Buenos días", "Mucho gusto", "Hola", "Adiós"], "First meeting", "'Mucho gusto' (MOO-choh GOOS-toh) = pleased to meet you.", None, 4, 1)

    lid = _create_lesson(conn, 17, "Days & Months (EN→ES)", "Monday-Sunday, months of the year", 1, 10, 0, "en→es")
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'Monday' in Spanish?", "Lunes", ["Martes", "Miércoles", "Lunes", "Domingo"], "First day of the week", "Lunes = Monday, Martes = Tuesday, Miércoles = Wednesday.", None, 1, 1)
    _create_exercise(conn, lid, "translate", "How do you say 'Saturday' in Spanish?", "Sábado", None, "Weekend day", "Sábado = Saturday, Domingo = Sunday. Weekend = fin de semana.", None, 2, 1)
    _create_exercise(conn, lid, "fill_blank", "Complete: E___ro (January)", "ne", None, "E-n-e-ro", "Enero = January, Febrero = February, Marzo = March.", None, 3, 1)
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'December' in Spanish?", "Diciembre", ["Noviembre", "Diciembre", "Octubre", "Septiembre"], "Last month", "Diciembre = December. Note: months are NOT capitalized in Spanish.", None, 4, 1)

    lid = _create_lesson(conn, 18, "Ordering Food (EN→ES)", "La cuenta, por favor, quiero, necesito", 1, 10, 0, "en→es")
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'I want a coffee' in Spanish?", "Quiero un café", ["Necesito un café", "Quiero un café", "Me gusta café", "Tengo café"], "Ordering with querer", "Quiero (kee-EH-roh) = I want. Use 'quisiera' for polite 'I would like'.", None, 1, 2)
    _create_exercise(conn, lid, "translate", "How do you say 'The check, please' in Spanish?", "La cuenta, por favor", None, "At the end of a meal", "'La cuenta, por favor' = the bill/check, please.", None, 2, 2)
    _create_exercise(conn, lid, "fill_blank", "Complete: ¿Tiene menú veget___iano?", "ar", None, "V-e-g-e-t-a-r-i-a-n-o", "'¿Tiene menú vegetariano?' = Do you have a vegetarian menu?", None, 3, 2)
    _create_exercise(conn, lid, "multiple_choice", "How do you say 'Enjoy your meal' in Spanish?", "Buen provecho", ["Buen provecho", "Buen sabor", "Buena comida", "Bueno"], "Said before eating", "'Buen provecho' (bwehn proh-VEH-choh) is said before a meal, like French 'bon appétit'.", None, 4, 1)

    # JA→ES Lessons
    lid = _create_lesson(conn, 15, "挨拶 (Saludos ES)", "Hola, buenos días, ¿cómo estás?", 1, 10, 0, "ja→es")
    _create_exercise(conn, lid, "multiple_choice", "「こんにちは」はスペイン語で？", "Hola", ["Hola", "Adiós", "Gracias", "Buenos días"], "基本的な挨拶", "Hola (オーラ) はスペイン語の基本的な挨拶です。", "Hola", 1, 1)
    _create_exercise(conn, lid, "translate", "「おはようございます」はスペイン語で？", "Buenos días", None, "朝の挨拶", "Buenos días (ブエノス ディアス) = おはようございます。午前中に使います。", None, 2, 1)
    _create_exercise(conn, lid, "fill_blank", "Complete: ¿Cómo e___ás? (元気ですか？)", "st", None, "Estar 動詞の活用", "'¿Cómo estás?' = 元気ですか？'Estás' は estar の活用形。", None, 3, 1)
    _create_exercise(conn, lid, "multiple_choice", "「さようなら」はスペイン語で？", "Adiós", ["Hola", "Adiós", "Gracias", "Por favor"], "別れの挨拶", "Adiós (アディオス) = さようなら。'Hasta luego' = また後で。", None, 4, 1)
    _create_exercise(conn, lid, "word_bank", "Arrange: gracias bien muy estoy", "Estoy muy bien, gracias", ["estoy", "muy", "bien", "gracias"], "元気ですの答え方", "Estoy muy bien, gracias = とても元気です、ありがとう。", None, 5, 1)

    # JA→EN Lessons
    lid = _create_lesson(conn, 9, "Greetings (JA→EN)", "Hello, how are you? I'm fine", 1, 10, 0, "ja→en")
    _create_exercise(conn, lid, "multiple_choice", "「こんにちは」は英語で？", "Hello", ["Hello", "Goodbye", "Thank you", "How are you"], "Basic greeting", "Hello = こんにちは。Also: 'Hi' is more casual.", "Hello", 1, 1)
    _create_exercise(conn, lid, "translate", "「お元気ですか？」は英語で？", "How are you?", None, "Asking about well-being", "How are you? = お元気ですか？Answer: 'I'm fine, thank you.' = 元気です、ありがとう。", None, 2, 1)
    _create_exercise(conn, lid, "fill_blank", "Complete: Go_d morning", "o", None, "G-o-o-d", "Good morning = おはようございます。Good afternoon = こんにちは。Good evening = こんばんは。", None, 3, 1)
    _create_exercise(conn, lid, "multiple_choice", "「ありがとう」は英語で？", "Thank you", ["Please", "Thank you", "Sorry", "Welcome"], "Expressing gratitude", "Thank you = ありがとう。'Thank you very much' = どうもありがとうございます。", "Thank you", 4, 1)
    _create_exercise(conn, lid, "word_bank", "Arrange: nice meet to you", "Nice to meet you", ["Nice", "to", "meet", "you"], "初対面の挨拶", "Nice to meet you = はじめまして。'Pleased to meet you' も同じ意味。", None, 5, 1)

    lid = _create_lesson(conn, 10, "Self Introduction (JA→EN)", "My name is, I'm from, I work as", 1, 10, 0, "ja→en")
    _create_exercise(conn, lid, "multiple_choice", "「私の名前は山田です」は英語で？", "My name is Yamada", ["I am Yamada", "My name is Yamada", "Yamada is me", "This is Yamada"], "自己紹介", "My name is [name] = 私の名前は〜です。'I am [name]' もOK。", None, 1, 1)
    _create_exercise(conn, lid, "translate", "「日本から来ました」は英語で？", "I'm from Japan", None, "出身の言い方", "I'm from Japan = 日本から来ました。'I'm Japanese' = 日本人です。", None, 2, 1)
    _create_exercise(conn, lid, "fill_blank", "Complete: I'm a st___ent (学生)", "ud", None, "S-t-u-d-e-n-t", "I'm a student = 学生です。'I'm an engineer' = エンジニアです。", None, 3, 1)
    _create_exercise(conn, lid, "multiple_choice", "「よろしくお願いします」に近い英語は？", "Nice to meet you", ["Goodbye", "Nice to meet you", "I'm sorry", "Please"], "紹介の後のフレーズ", "Nice to meet you = よろしくお願いします (に近い表現)。'Pleased to meet you' も可。", None, 4, 2)


def seed_default_data():
    conn = get_db()
    count = conn.execute("SELECT COUNT(*) FROM lessons").fetchone()[0]
    if count > 0:
        conn.close()
        print(f"[GrammarDB] Content already seeded ({count} lessons), skipping.")
        return

    _add_japanese_content(conn)
    _add_english_content(conn)
    _add_spanish_content(conn)
    conn.commit()
    
    pairs = conn.execute("SELECT lang_pair, COUNT(*) as cnt FROM lessons GROUP BY lang_pair ORDER BY lang_pair").fetchall()
    print(f"[GrammarDB] Multi-language data seeded: {len(pairs)} language pairs")
    for p in pairs:
        print(f"  {p['lang_pair']}: {p['cnt']} lessons")
    assert len(pairs) >= 5, f"Expected 6 language pairs, got {len(pairs)}"
    conn.close()


# ── User Operations ─────────────────────────────────────
def create_user(username, display_name, native_lang='es', target_lang='ja'):
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO users (username, display_name, native_lang, target_lang) VALUES (?, ?, ?, ?)",
            (username, display_name, native_lang, target_lang)
        )
        conn.commit()
        user_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        return user_id
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()


def get_user(user_id):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return dict(user) if user else None


def get_user_by_username(username):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    conn.close()
    return dict(user) if user else None


def update_user_xp(user_id, xp_gain):
    conn = get_db()
    conn.execute("UPDATE users SET xp = xp + ?, level = ((xp + ?) / 100) + 1, updated_at = datetime('now') WHERE id = ?", (xp_gain, xp_gain, user_id))
    conn.commit()
    conn.close()


def use_heart(user_id):
    conn = get_db()
    user = conn.execute("SELECT hearts FROM users WHERE id = ?", (user_id,)).fetchone()
    if not user or user['hearts'] <= 0:
        conn.close()
        return False
    conn.execute("UPDATE users SET hearts = hearts - 1 WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()
    return True


def recharge_hearts(user_id, amount=5):
    conn = get_db()
    conn.execute("UPDATE users SET hearts = MIN(hearts + ?, 5) WHERE id = ?", (amount, user_id))
    conn.commit()
    conn.close()


# ── Streak Operations ───────────────────────────────────
def update_streak(user_id):
    conn = get_db()
    today = datetime.now().strftime('%Y-%m-%d')
    yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
    
    existing = conn.execute("SELECT id FROM streak_log WHERE user_id = ? AND practice_date = ?", (user_id, today)).fetchone()
    if existing:
        conn.close()
        user = get_user(user_id)
        return user['streak_days'] if user else 0
    
    yesterday_log = conn.execute("SELECT id FROM streak_log WHERE user_id = ? AND practice_date = ?", (user_id, yesterday)).fetchone()
    
    if yesterday_log:
        conn.execute("UPDATE users SET streak_days = streak_days + 1, last_practice_date = ? WHERE id = ?", (today, user_id))
    else:
        conn.execute("UPDATE users SET streak_days = 1, last_practice_date = ? WHERE id = ?", (today, user_id))
    
    conn.execute("INSERT INTO streak_log (user_id, practice_date, exercises_done) VALUES (?, ?, 1)", (user_id, today))
    conn.commit()
    user = get_user(user_id)
    conn.close()
    return user['streak_days'] if user else 0


# ── Progress Operations ─────────────────────────────────
def record_exercise_result(user_id, exercise_id, is_correct, time_spent_ms=0):
    conn = get_db()
    conn.execute(
        "INSERT INTO user_progress (user_id, exercise_id, is_correct, time_spent_ms) VALUES (?, ?, ?, ?)",
        (user_id, exercise_id, is_correct, time_spent_ms)
    )
    if is_correct:
        conn.execute("UPDATE users SET xp = xp + 10, level = ((xp + 10) / 100) + 1, updated_at = datetime('now') WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()


def get_lesson_exercises(lesson_id):
    conn = get_db()
    exercises = conn.execute("SELECT * FROM exercises WHERE lesson_id = ? ORDER BY sort_order", (lesson_id,)).fetchall()
    conn.close()
    return [dict(e) for e in exercises]


def get_units_by_pair(user_id):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not user:
        conn.close()
        return []
    pair = f"{user['native_lang']}→{user['target_lang']}"
    units = conn.execute("""
        SELECT DISTINCT u.* FROM units u
        JOIN lessons l ON l.unit_id = u.id
        WHERE l.lang_pair = ?
        ORDER BY u.sort_order
    """, (pair,)).fetchall()
    conn.close()
    return [dict(u) for u in units]


def get_user_stats(user_id):
    conn = get_db()
    stats = {}
    
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if user:
        stats['user'] = dict(user)
    
    total = conn.execute("SELECT COUNT(*) FROM user_progress WHERE user_id = ?", (user_id,)).fetchone()[0]
    correct = conn.execute("SELECT COUNT(*) FROM user_progress WHERE user_id = ? AND is_correct = 1", (user_id,)).fetchone()[0]
    stats['total_exercises'] = total
    stats['correct_exercises'] = correct
    stats['accuracy'] = round(correct / total * 100, 1) if total > 0 else 0
    
    stats['lessons_completed'] = conn.execute(
        "SELECT COUNT(*) FROM lesson_progress WHERE user_id = ? AND completed = 1", (user_id,)
    ).fetchone()[0]
    
    stats['vocabulary_count'] = conn.execute(
        "SELECT COUNT(*) FROM vocabulary WHERE user_id = ?", (user_id,)
    ).fetchone()[0]
    
    week_ago = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')
    stats['weekly_practice'] = conn.execute(
        "SELECT SUM(exercises_done) FROM streak_log WHERE user_id = ? AND practice_date >= ?",
        (user_id, week_ago)
    ).fetchone()[0] or 0
    
    conn.close()
    return stats


# ── Vocabulary Operations (SRS) ────────────────────────
def add_vocabulary(user_id, word, translation, source_lang, target_lang):
    conn = get_db()
    conn.execute(
        "INSERT INTO vocabulary (user_id, word, translation, source_lang, target_lang, next_review_date) VALUES (?, ?, ?, ?, ?, date('now'))",
        (user_id, word, translation, source_lang, target_lang)
    )
    conn.commit()
    conn.close()


def get_review_vocab(user_id, limit=10):
    conn = get_db()
    today = datetime.now().strftime('%Y-%m-%d')
    vocab = conn.execute(
        "SELECT * FROM vocabulary WHERE user_id = ? AND next_review_date <= ? ORDER BY next_review_date LIMIT ?",
        (user_id, today, limit)
    ).fetchall()
    conn.close()
    return [dict(v) for v in vocab]


def update_vocab_mastery(vocab_id, correct):
    conn = get_db()
    if correct:
        conn.execute("""
            UPDATE vocabulary SET 
                mastery_level = MIN(mastery_level + 1, 5),
                times_correct = times_correct + 1,
                next_review_date = date('now', '+' || (mastery_level * 2) || ' days'),
                last_reviewed = datetime('now')
            WHERE id = ?
        """, (vocab_id,))
    else:
        conn.execute("""
            UPDATE vocabulary SET 
                mastery_level = MAX(mastery_level - 1, 0),
                times_wrong = times_wrong + 1,
                next_review_date = date('now', '+1 day'),
                last_reviewed = datetime('now')
            WHERE id = ?
        """, (vocab_id,))
    conn.commit()
    conn.close()


# ── Leaderboard ─────────────────────────────────────────
def get_leaderboard(limit=10):
    conn = get_db()
    users = conn.execute(
        "SELECT id, username, display_name, xp, level, streak_days FROM users ORDER BY xp DESC LIMIT ?",
        (limit,)
    ).fetchall()
    conn.close()
    return [dict(u) for u in users]


if __name__ == "__main__":
    init_db()
    seed_default_data()
    pair_counts = get_db().execute("SELECT lang_pair, COUNT(*) as cnt FROM lessons GROUP BY lang_pair ORDER BY lang_pair").fetchall()
    total = sum(r['cnt'] for r in pair_counts)
    print(f"[GrammarDB] Ready! {total} exercises across {len(pair_counts)} language pairs")
    for r in pair_counts:
        print(f"  {r['lang_pair']}: {r['cnt']} lessons")
