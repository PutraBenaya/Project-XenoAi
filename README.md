<div align="center">

# Project-XenoAi

**Personal AI Assistant untuk WhatsApp & Web PWA — berjalan lokal di PC (Ollama) maupun mandiri di HP Android (Termux + Cloud AI).**

[![Version](https://img.shields.io/badge/Version-v1.8.1-blue?style=for-the-badge)](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.8.1)
[![Next](https://img.shields.io/badge/Target-v2.0-purple?style=for-the-badge)](https://github.com/PutraBenaya/Project-XenoAi/releases)
[![WhatsApp](https://img.shields.io/badge/WhatsApp-Baileys-25D366?style=for-the-badge&logo=whatsapp&logoColor=white)](https://github.com/WhiskeySockets/Baileys)
[![Backend](https://img.shields.io/badge/Backend-Python%20Flask-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://flask.palletsprojects.com/)
[![AI](https://img.shields.io/badge/AI-Ollama%20%7C%20Gemini%20%7C%20Groq-black?style=for-the-badge)](https://ollama.com/)

</div>

---

## Tentang Proyek

**XenoAi** adalah asisten AI pribadi yang awalnya dibangun untuk WhatsApp dan kini dilengkapi antarmuka **Web PWA** (*push-to-talk*, kirim/paste gambar, & live log panel). Pada **v1.8.1**, XenoAi mendukung analisa link (YouTube, TikTok, Instagram, web), analisa gambar multimodal, balasan bilingual (Indonesia/Inggris), serta mode ganda: lokal di PC (**Ollama `qwen3:8b`**) maupun ringan di HP Android lewat **Termux** (**Gemini / OpenAI-compatible API**).

## Arsitektur Sistem (V1.8.1)

```mermaid
flowchart LR
    WA["WhatsApp"] --> BL["Node.js (Baileys)"]
    WEB["Web PWA (PC / HP)"] -->|"POST /message (+ X-Xeno-Token)"| FL["Python Flask"]
    BL -->|"POST /message (+ gambar)"| FL
    FL --> CORE["Role, Memory, Bahasa & Mood"]
    CORE -->|"URL di pesan"| LNK["Link Analyzer (YT/TT/IG/Web)"]
    CORE -->|"ollama / gemini / openai_compat"| AI["AI Provider (Text + Vision)"]
    CORE -->|"cari / search / web"| TAV["Tavily Web Search"]
    LNK --> AI
    TAV --> AI
    AI --> FL
    FL -->|"{ reply }"| BL
    FL -->|"{ reply }"| WEB
```

- **WhatsApp Bridge ([`XenoAi.js`](XenoAi.js))**: Konektor `@whiskeysockets/baileys` (`fetchLatestBaileysVersion`), filter pesan lama, daftar chat ter-exclude, dan pengunduhan gambar masuk (`imageMessage`).
- **Link Analyzer ([`link_analyzer.py`](link_analyzer.py))**: Mengekstrak & menganalisa tautan YouTube, TikTok, Instagram, serta web umum lengkap dengan proteksi SSRF.
- **Web PWA ([`static/`](static/))**: Antarmuka chat gelap (*dark UI*), tombol **Foto** + paste screenshot + kompresi gambar, *push-to-talk*, live log drawer (`GET /logs`), dan fallback `speechSynthesis`.
- **Backend Core ([`webhook_xeno.py`](webhook_xeno.py))**: Mengatur validasi token (`guard_remote`), perintah aplikasi PC Windows (`PC_APPS`), memory persisten thread-safe (`XenoMemory.json`), deteksi bahasa/konteks/mood, privasi owner seimbang, analisa gambar multimodal, pencarian web Tavily, serta routing multi-provider AI.
- **Optional Local TTS ([`tts_server.py`](tts_server.py))**: Server suara lokal berbasis OmniVoice (port `5001`) khusus PC.

---

## Fitur Utama (V1.8.1)

| Komponen | Deskripsi |
| :--- | :--- |
| **Multi-Provider AI & Vision** | Mendukung `ollama` (`qwen3:8b`, opsional `XENO_OLLAMA_VISION_MODEL`), `gemini` (`gemini-3.5-flash-lite` multimodal), dan `openai_compat` (Groq/OpenRouter). |
| **Analisa Link** | Otomatis menganalisa link YouTube (oEmbed/metadata/transkrip), TikTok (redirect + oEmbed), Instagram (metadata publik), dan artikel web dengan SSRF guard. |
| **Analisa Gambar** | Kirim atau paste foto lewat Web UI dan WhatsApp (`imageMessage`) dengan validasi MIME/ukuran (maks. 3 gambar, 6 MB/gambar). |
| **Bilingual Otomatis** | Membalas dalam bahasa Inggris bila user menulis dalam bahasa Inggris, dan bahasa Indonesia bila user memakai bahasa Indonesia. |
| **Privasi Owner Seimbang** | `GUEST` bisa mengetahui info dasar owner seperlunya (nama & umur bila diisi), namun tetap dilarang mengakses IP, server URL, token, API key, JID/nomor, tempat kerja, kampus, maupun catatan pribadi. |
| **Web PWA + Live Log** | Dapat dipasang di HP/PC dan dipantau lewat tombol **Log** (`GET /logs`) dengan proteksi header `X-Xeno-Token`. |
| **Termux Mobile Mode** | Siap jalan langsung di HP Android lewat [`start_termux.sh`](start_termux.sh) dan [`requirements.txt`](requirements.txt) tanpa dependensi berat. |

### Perintah Chat

- **Memory**: `xeno ingat ...` (termasuk `umur`), `xeno apa yang lu ingat`, `xeno lupa nama / umur / kerja / jurusan / kampus / pendidikan / catatan / semua`
- **Analisa Link & Gambar**: cukup kirim URL (`https://...`) atau lampirkan foto bersama pertanyaan/caption
- **Web Search**: `cari <topik>`, `search <topik>`, atau `web <topik>`
- **Aplikasi PC (Windows, Owner)**: `Xeno, buka Notepad / Kalkulator / Paint / File Explorer / VS Code`

---

## Struktur Repository

```text
Project-XenoAi/
├── .env.termux.example     # Template konfigurasi environment Termux/mobile
├── .gitignore
├── README.md
├── XENOAI.md               # Panduan teknis Web UI, Termux & konfigurasi env
├── XenoAi.js               # WhatsApp bridge (Node.js + Baileys)
├── link_analyzer.py        # Analisa link (YouTube, TikTok, IG, Web + SSRF guard)
├── package.json
├── package-lock.json
├── requirements.txt        # Dependensi minimal backend (flask, requests)
├── start_termux.sh         # Skrip starter untuk Termux Android
├── tts_server.py           # Server TTS opsional (OmniVoice, PC)
├── webhook_xeno.py         # Backend Flask utama & multi-provider AI
├── docs/
│   ├── Xeno AI Project Documentation v1.0.docx
│   └── XenoAi V1.7.docx
├── static/
│   ├── icon.svg
│   ├── index.html
│   ├── manifest.webmanifest
│   └── service-worker.js
└── tests/
    └── test_xeno.py        # Unit tests (unittest)
```

---

## Cara Menjalankan

### 1. Mode PC (Ollama Lokal)

```bash
pip install -r requirements.txt
npm install

# Terminal 1 - Ollama
ollama run qwen3:8b

# Terminal 2 - Backend Flask & Web UI
python webhook_xeno.py

# Terminal 3 - WhatsApp Bridge (opsional)
node XenoAi.js
```

Buka `http://127.0.0.1:5000` di browser PC.

### 2. Mode HP Android (Termux, tanpa menyalakan laptop)

```bash
pkg update && pkg upgrade -y
pkg install python nodejs unzip nano
pip install -r requirements.txt
npm install --omit=optional

cp .env.termux.example .env.termux
nano .env.termux   # isi XENO_AI_PROVIDER & XENO_AI_API_KEY

# Sesi 1 - Server AI & Web UI
bash start_termux.sh

# Sesi 2 - WhatsApp Bridge (opsional)
node XenoAi.js
```

Buka `http://127.0.0.1:5000` di Chrome HP. Untuk detail lengkap konfigurasi dan akses dari perangkat lain, lihat [XENOAI.md](XENOAI.md).

---

## Pengujian

Jalankan unit test backend (dengan AI provider, pencarian web, dan launcher aplikasi di-mock):

```bash
python -m unittest discover -s tests -v
```

---

## Evolusi Versi & Roadmap Menuju V2.0

| Versi | Status | Ringkasan | Dokumentasi / Rilis |
| :--- | :--- | :--- | :--- |
| **v1.0.0** | Released | Migrasi dari OpenWA & Gemini ke Baileys + Flask + Ollama (`qwen3:8b`), sistem `OWNER`/`GUEST`, dan filter pesan lama. | [`v1.0.0`](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.0.0) • [Doc V1.0](docs/Xeno%20AI%20Project%20Documentation%20v1.0.docx) |
| **v1.7.0** | Released | Penambahan `XenoMemory.json` terstruktur (`name`, `work`, `education`), *Context/Mood Detection*, dan perbaikan parser `.startswith()`. | [`v1.7.0`](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.7.0) • [Doc V1.7](docs/XenoAi%20V1.7.docx) |
| **v1.8.0** | Released | Web PWA (*push-to-talk* & TTS fallback), PC commands terbatas, Tavily web search, multi-provider AI (`ollama`/`gemini`/`openai_compat`), mode Termux HP, dan 12 unit test. | [`v1.8.0`](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.8.0) • [XENOAI.md](XENOAI.md) |
| **v1.8.1** | Latest | Analisa link (`link_analyzer.py`), analisa gambar Web UI & WhatsApp, balasan bilingual EN/ID, privasi owner seimbang (`umur`), panel log live (`/logs`), `fetchLatestBaileysVersion`, dan 18 unit test. | [`v1.8.1`](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.8.1) • [XENOAI.md](XENOAI.md) |
| **v2.0.0** | Next | Analisa video, penyempurnaan schema memory, parser bahasa lebih fleksibel, HTTPS tepercaya untuk HP, dan perluasan integrasi perangkat. | — |

### Roadmap Menuju V2.0

- [x] Migrasi ke `@whiskeysockets/baileys`, Python Flask, dan AI lokal Ollama (`qwen3:8b`)
- [x] Structured memory (`name`, `age`, `work`, `education.campus`, `education.major`) & penghapusan field spesifik
- [x] Web PWA, *push-to-talk*, multi-provider AI, dukungan Termux Android, analisa link, analisa gambar, bilingual, & live log panel
- [ ] Menambahkan analisa video (ekstraksi frame / multimodal video)
- [ ] Memperluas schema memory (`skills`, `hobby`, `experience`, preferensi)
- [ ] Melonggarkan parser perintah memory & variasi kata ganti (`halo xeno ...`, `inget`, `gue`/`gua`/`gw`/`aku`/`saya`)
- [ ] Menyediakan HTTPS tepercaya untuk akses mikrofon & PWA lintas perangkat
- [ ] Memisahkan adapter perangkat per OS serta menambahkan wake word lokal

---

<div align="center">

Dokumentasi & kode **Project-XenoAi** oleh [PutraBenaya](https://github.com/PutraBenaya) — lihat semua rilis di halaman [Releases](https://github.com/PutraBenaya/Project-XenoAi/releases).

</div>
