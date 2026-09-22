# 📝 Alex Grammar — Plan de Desarrollo v1.0

> ⚠️ **Documento interno.** No visible en GitHub (incluido en .gitignore).
> Fecha: Julio 2026 | Proyecto: ALEX_grammar (independiente de ALEX_voice)

---

## 📋 Estado Actual

| Componente | Estado | Score |
|:-----------|:------:|:-----:|
| **Backend Flask** (app.py + database.py) | ✅ PRODUCCIÓN | 100/100 |
| **Frontend** (HTML/CSS/JS) | ✅ PRODUCCIÓN | 95/100 |
| **Seed Data** (33 lessons, 6 pairs) | ✅ COMPLETO | 100/100 |
| **Open Data Import** (seed_open_data.py) | ✅ COMPLETO | 90/100 |
| **Setup Script** (setup.sh) | ✅ COMPLETO | 85/100 |
| **Audio Pre-generation** | 🚧 PLANIFICADO | 0/100 |
| **Semantic Equivalence** | 🚧 PLANIFICADO | 0/100 |
| **SRS Spaced Repetition** | ✅ FUNCIONAL | 90/100 |

---

## 🏗️ Arquitectura

```
ALEX_grammar/
├── backend/
│   ├── app.py               ← Flask API server (port 3004)
│   ├── database.py           ← SQLite schema + SRS logic
│   └── seed_open_data.py     ← Dataset importer (Tatoeba, JMdict, KANJIDIC)
├── frontend/
│   ├── index.html            ← Single-page app (5 screens)
│   ├── css/style.css         ← Duolingo-inspired dark theme
│   └── js/
│       ├── app.js            ← Main app logic
│       └── api.js            ← API client
├── data/                     ← SQLite DB + cache (gitignored)
├── audio_cache/              ← Pre-recorded TTS audio (gitignored)
├── setup.sh                  ← Interactive installer
├── README.md, LICENSE, DATA_SOURCES.md
└── .gitignore
```

---

## 📊 Base de Datos (12 tablas)

### Tablas Principales
| Tabla | Propósito | Filas (seed) |
|:------|:-----------|:------------:|
| `users` | Usuarios, XP, level, hearts, streak | — |
| `units` | Unidades temáticas (Hiragana, Greetings, etc.) | 24 |
| `lessons` | Lecciones con lang_pair (es→ja, en→es, etc.) | 33+ |
| `exercises` | Ejercicios con tipo, pregunta, respuesta correcta | 180+ |
| `user_progress` | Historial de respuestas por usuario | — |
| `lesson_progress` | Lecciones completadas por usuario | — |
| `streak_log` | Registro diario de práctica | — |
| `vocabulary` | Vocabulario personal con SRS | — |

### Tablas de Datos Abiertos
| Tabla | Propósito | Carga |
|:------|:-----------|:-----:|
| `word_bank` | Vocabulario EN/ES/JA con frecuencia | 180+ entries |
| `kanji` | Kanji con onyomi, kunyomi, JLPT | 100+ (13K con JMdict) |
| `verb_conjugations` | Verbos ES conjugados | 66 formas |
| `example_sentences` | Frases bilingües de Tatoeba | 1,800+ (hasta 100K) |

---

## 🚧 Roadmap

### ✅ Fase 1 — Core App (COMPLETADO)
- [x] Backend Flask con 20+ endpoints REST
- [x] Frontend SPA con login, dashboard, lecciones, perfil
- [x] Sistema de autenticación (registro, login, sesión)
- [x] 6 tipos de ejercicio: multiple_choice, fill_blank, translate, word_bank, listen_type, match
- [x] Gamificación: XP, niveles, corazones, rachas, leaderboard
- [x] Seed data: 33 lessons, 6 pares de idiomas

### ✅ Fase 2 — Multi-idioma (COMPLETADO)
- [x] 6 pares de idiomas: es→ja, en→ja, es→en, en→es, ja→es, ja→en
- [x] Filtro por lang_pair en units/lessons
- [x] Contenido japonés: Hiragana→Greetings→Introductions→Numbers→Food
- [x] Contenido inglés: Basics→Introductions→Numbers→Shopping→Travel
- [x] Contenido español: Saludos→Presentaciones→Vocabulario→Comida→Viajes
- [x] Lecciones para hispanohablantes aprendiendo inglés
- [x] Lecciones para japoneses aprendiendo español e inglés

### ✅ Fase 3 — Open Data (COMPLETADO)
- [x] seed_open_data.py con flag --limit (default 2000, configurable)
- [x] Importación de Tatoeba (CC-BY 2.0 FR) — sentences bilingües
- [x] Importación de KANJIDIC2 (CC-BY-SA 4.0) — kanji con readings
- [x] Importación de JMdict (CC-BY-SA 4.0) — vocabulario japonés
- [x] Fallback a contenido curado cuando downloads fallan
- [x] 5 endpoints API: /api/word-bank, /api/kanji, /api/sentences, /api/conjugations, /api/data/stats

### ✅ Fase 4 — Setup & Documentación (COMPLETADO)
- [x] setup.sh interactivo con 3 modos (quick, datasets, all)
- [x] Data sources documentados (licencias, atribución)
- [x] .gitignore consolidado
- [x] README profesional con badges y tablas de requisitos
- [x] Separación completa del repo ALEX_voice

### 🚧 Fase 5 — Audio Pre-generation (PLANIFICADO)
- [ ] Script `scripts/pregenerate_audio.py` con Qwen3-TTS
- [ ] Sistema de checkpoints (reanudable)
- [ ] Batch processing (batch size 4 para RTX 3050)
- [ ] Almacenamiento en OPUS para ahorrar espacio
- [ ] Cache híbrido: audio pre-grabado → Kokoro fallback
- [ ] Vector DB (ChromaDB/FAISS) para búsqueda semántica de audio
- [ ] Embeddings CLAP para matching texto→audio

### 🚧 Fase 6 — Semantic Equivalence (PLANIFICADO)
- [ ] Capa 1: Normalización + token overlap (0 costo)
- [ ] Capa 2: Embeddings e5-base (bajo costo)
- [ ] Capa 3: LLM Judge (opcional, solo si el usuario tiene GPU)
- [ ] Tests con casos problemáticos: sinónimos, orden de palabras, sujeto tácito

---

## 🧪 Tests

### Tests Unitarios
```bash
cd backend
python3 -c "from database import init_db, seed_default_data; init_db(); seed_default_data()"
```

### Tests de API
```bash
# Iniciar servidor
python3 app.py --port 3004 &

# Probar endpoints
curl http://localhost:3004/api/units
curl http://localhost:3004/api/data/stats
```

### Tests E2E (heredados de ALEX_voice)
```bash
python3 tests/e2e/test_grammar.py  # 35 tests
```

---

## 📊 Almacenamiento

| Componente | Tamaño | Notas |
|:-----------|:------:|:------|
| Código fuente | ~250 KB | ~2,500 líneas |
| Seed data (SQLite) | ~500 KB | 33 lessons + 180 exercises |
| Datasets completos | ~2 GB | Tatoeba+JMdict+KANJIDIC+OpenSLR |
| Audio pre-grabado (OPUS) | ~900 MB | 50K words + 30K sentences |
| Vector DB (ChromaDB) | ~400 MB | Embeddings CLAP 768d |

---

## 📐 Decisiones de Arquitectura

### ¿Por qué SQLite y no PostgreSQL?
- El dataset completo cabe en ~2 GB
- Sin servidor de base de datos → 0 configuración
- Portable: un solo archivo .db
- WAL mode permite lecturas concurrentes

### ¿Por qué Flask y no FastAPI?
- Sin necesidad de async (operaciones síncronas SQLite)
- Menos dependencias
- Compatibilidad con el ecosistema ALEX_voice

### ¿Por qué separado de ALEX_voice?
- Propósito diferente: LMS vs pipeline TTS/LLM
- Dependencias distintas: Flask vs Ollama/Whisper/Kokoro
- Usuarios distintos: puede usarse sin GPU
- CI/CD separado: tests rápidos (SQLite) vs tests con GPU

---

## 📜 Licencias de Datos

| Dataset | Licencia | Comercial | Atribución |
|:--------|:---------|:---------:|:-----------|
| Tatoeba | CC-BY 2.0 FR | ✅ | "Includes data from Tatoeba.org" |
| JMdict/KANJIDIC | CC-BY-SA 4.0 | ✅ | "Uses data from JMdict/KANJIDIC, © EDRDG" |
| OpenSLR ES | CC-BY-SA 3.0 US | ✅ | "OpenSLR Spanish Word Lists" |

Ver [DATA_SOURCES.md](DATA_SOURCES.md) para atribución completa.

---

*Plan actualizado: Julio 2026 · ALEX_grammar v1.0*
