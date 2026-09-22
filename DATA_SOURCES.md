# 📚 Alex Voice — Open Data Sources

> This document lists all third-party datasets used by Alex Voice.
> All are free/libre and commercially usable with proper attribution.

---

## 1. 🗾 Japanese — JMdict + KANJIDIC

| Property | Value |
|:---------|:-------|
| **Source** | Electronic Dictionary Research and Development Group (EDRDG) |
| **License** | [CC-BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| **Commercial use** | ✅ Yes (with attribution) |
| **Share-alike** | ⚠️ Modified data files must be shared under same license |
| **Download** | [JMdict_e.gz](http://ftp.edrdg.org/pub/Nihongo/JMdict_e.gz) ~20MB |
| **Download** | [KANJIDIC2](http://ftp.edrdg.org/pub/Nihongo/kanjidic2.xml.gz) ~5MB |
| **Website** | https://www.edrdg.org/jmdict/edict.html |

**Attribution:** "Uses data from JMdict/KANJIDIC, © The Electronic Dictionary Research and Development Group, https://www.edrdg.org/"

---

## 2. 🌐 Tatoeba — Example Sentences

| Property | Value |
|:---------|:-------|
| **Source** | Tatoeba Project (community-contributed) |
| **License** | [CC-BY 2.0 FR](https://creativecommons.org/licenses/by/2.0/fr/) |
| **Commercial use** | ✅ Yes (with attribution) |
| **Download** | [sentences.csv](https://downloads.tatoeba.org/exports/sentences.csv) ~150MB |
| **Download** | [links.csv](https://downloads.tatoeba.org/exports/links.csv) ~25MB |
| **Full dumps** | [sentences.tar.bz2](https://downloads.tatoeba.org/exports/sentences.tar.bz2) ~200MB |
| **Website** | https://tatoeba.org/en/downloads |

**Attribution:** "Includes data from Tatoeba.org (CC-BY 2.0 FR), https://tatoeba.org/"

**Quality filtering recommended:**
- Use the `links.csv` to find bilingual sentence pairs
- Filter out sentences tagged as "archaic" or "vulgar" (in metadata)
- Prefer sentences rated as "OK" by the community

---

## 3. 🇪🇸 Spanish — Frequency Lists

| Property | Value |
|:---------|:-------|
| **Source** | OpenSLR / Spanish Gigaword |
| **License** | [CC-BY-SA 3.0 US](https://creativecommons.org/licenses/by-sa/3.0/us/) |
| **Commercial use** | ✅ Yes (with attribution) |
| **Download** | [es_wordlist.json](https://www.openslr.org/resources/21/es_wordlist.json.tgz) ~22MB |
| **Website** | https://www.openslr.org/21/ |

---

## 4. 🇬🇧 English — Word Frequency

| Property | Value |
|:---------|:-------|
| **Source** | wordfreq (Python library, aggregates SUBTLEX, BNC, Wikipedia) |
| **License** | [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0) |
| **Commercial use** | ✅ Yes |
| **Install** | `pip install wordfreq` (auto-downloads ~200MB on first use) |
| **GitHub** | https://github.com/rspeer/wordfreq |
| **Alternate** | [BNC Frequency Lists](https://ucrel.lancs.ac.uk/bncfreq/) (CC-BY-SA 2.0 UK) |

---

## 5. 🗾 Japanese — WordNet

| Property | Value |
|:---------|:-------|
| **Source** | NICT Japanese WordNet |
| **License** | WordNet License (BSD-style, very permissive) |
| **Commercial use** | ✅ Yes |
| **Website** | https://nlpwww.nict.go.jp/wn-ja/ |

---

## 6. 🗾 Japanese — Frequency & Kanji Stats

| Property | Value |
|:---------|:-------|
| **Source** | Kanji Usage Frequency (Dmitry Shpika) |
| **License** | [CC-BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| **Commercial use** | ✅ Yes (with attribution) |
| **Website** | https://scriptin.github.io/kanji-frequency/ |

---

## 📋 Aggregated Attribution

When distributing Alex Voice, include the following in your credits/attribution page:

```
Alex Voice uses data from:

- JMdict/KANJIDIC (CC-BY-SA 4.0) — © Electronic Dictionary Research 
  and Development Group (EDRDG). https://www.edrdg.org/
  
- Tatoeba Project (CC-BY 2.0 FR) — Community-contributed example 
  sentences. https://tatoeba.org/

- OpenSLR Spanish Word Lists (CC-BY-SA 3.0 US) — Derived from 
  Spanish Gigaword corpus. https://www.openslr.org/21/

- wordfreq (Apache 2.0) — Word frequency data aggregated from 
  SUBTLEX, BNC, Wikipedia, and other corpora.
  https://github.com/rspeer/wordfreq
```

---

## 🔗 Download Scripts

All datasets can be downloaded and imported automatically:

```bash
# Full import (all datasets, ~500MB download, ~2GB processed)
cd grammar_app/backend
python3 seed_open_data.py --download --import-all --limit 100000

# Selective import (just Japanese)
python3 seed_open_data.py --datasets ja

# Just re-import existing cached data
python3 seed_open_data.py --import-all
```

Or via the setup script:

```bash
./setup.sh --datasets    # Download all language datasets
./setup.sh --all         # Full installation
```
