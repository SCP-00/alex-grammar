<div align="center">

# 🎌 Alex Grammar

**A Duolingo-style Japanese grammar trainer — structured curriculum, gamified progress, 100% offline.**

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.x-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![SQLite](https://img.shields.io/badge/DB-SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Tests](https://img.shields.io/badge/Tests-24%20%E2%9C%85-brightgreen)](tests/)

</div>

Learn Japanese grammar through a complete curriculum — hiragana, katakana, particles, verb conjugation, keigo — with gamified mechanics that keep you coming back: XP, levels, hearts, streaks, a vocabulary SRS review system and leaderboards.

## ✨ Features

- 📚 **Structured curriculum** — units → lessons → exercises, from hiragana to keigo
- 🎮 **Gamification** — XP, levels, hearts, daily streaks, per-user progress
- 🈶 **Vocabulary system** with SRS-style review and mastery tracking
- 🏆 **Leaderboards** for competitive practice
- 👤 **Multi-user with authentication** — per-user session records and progress validation (the only app in the family that needs it, because it tracks learning progress)
- 💾 SQLite storage — zero configuration, single file

## 🚀 Quick start

```bash
git clone https://github.com/SCP-00/alex-grammar.git
cd alex-grammar
./setup.sh    # venv + deps
./run.sh      # → http://localhost:3002
```

## ⚙️ Manual setup

<details>
<summary>Step by step</summary>

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python backend/app.py
# → http://localhost:3002
```

The SQLite database is created automatically on first run.
</details>

## 🔧 Configuration

| Env var | Default | Description |
|---|---|---|
| `ALEX_GRAMMAR_PORT` | `3002` | Web server port |

## 🧪 Tests

```bash
python3 -m pytest tests/ -q    # 24 tests (auth, content, vocab, static)
```

## 📜 License

MIT
