<div align="center">

# Project-XenoAi

**Personal WhatsApp AI Assistant berbasis AI lokal, Node.js (Baileys), dan Python Flask.**

[![Baseline](https://img.shields.io/badge/Baseline-v1.7.0-blue?style=for-the-badge)](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.7.0)
[![Target](https://img.shields.io/badge/Next-v2.0-purple?style=for-the-badge)](https://github.com/PutraBenaya/Project-XenoAi/releases)
[![WhatsApp](https://img.shields.io/badge/WhatsApp-Baileys-25D366?style=for-the-badge&logo=whatsapp&logoColor=white)](https://github.com/WhiskeySockets/Baileys)
[![Backend](https://img.shields.io/badge/Backend-Python%20Flask-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://flask.palletsprojects.com/)
[![AI Runtime](https://img.shields.io/badge/Local%20AI-Ollama%20%7C%20Qwen3%208B-black?style=for-the-badge)](https://ollama.com/)

</div>

---

## Tentang Proyek

**XenoAi** adalah asisten AI pribadi yang berjalan di WhatsApp dan diproses secara lokal di PC. Proyek ini mendokumentasikan perjalanan pengembangan bot bernama **Xeno**, mulai dari eksperimen awal dengan OpenWA dan Gemini API hingga bermigrasi ke arsitektur Baileys + Python Flask + Ollama lokal dengan *structured memory*.

## Arsitektur Sistem

```mermaid
flowchart LR
    WA["WhatsApp"] --> BL["Node.js (Baileys)"]
    BL -->|"POST /message (port 5000)"| FL["Python Flask"]
    FL --> MEM["Role, Memory & Mood Detection"]
    MEM --> AI["Ollama (Qwen3 8B)"]
    AI --> FL
    FL -->|"{ reply }"| BL
    BL --> WA
```

- **WhatsApp Client (`Node.js` + `@whiskeysockets/baileys`)**: Menangani koneksi WhatsApp, menyaring sinkronisasi pesan lama, dan meneruskan pesan masuk ke backend.
- **Backend Core (`Python Flask`)**: Mengatur deteksi role (`OWNER` / `GUEST`), pembacaan dan penyimpanan memory, *context/mood detection*, serta komunikasi ke runtime AI.
- **Local AI Runtime (`Ollama` + `qwen3:8b`)**: Menghasilkan respons secara lokal tanpa ketergantungan kuota API cloud.

---

## Fitur Utama (Baseline V1.7)

| Komponen | Deskripsi |
| :--- | :--- |
| **Filter Pesan Lama** | Menyaring `messages.upsert` (`type === 'notify'`) berdasarkan timestamp startup agar bot hanya merespons pesan baru. |
| **Role Detection** | Membedakan `OWNER` dan `GUEST` berdasarkan JID pengirim untuk menyesuaikan gaya bahasa dan akses. |
| **Persistent Memory** | Menyimpan data pengguna di `XenoMemory.json` secara terstruktur (`name`, `notes`, `work`, `education`). |
| **Context & Mood Detection** | Memproses konteks percakapan (`MAX_HISTORY = 10`) dan mood sebelum menghasilkan respons AI. |
| **Natural Personality** | Gaya bicara santai, singkat untuk pertanyaan sederhana, dan menghindari template kaku ala customer service. |

### Perintah Memory

Bot mengenali perintah bahasa natural melalui chat WhatsApp:

- **Simpan data**: `xeno ingat nama ...`, `xeno ingat ... kerja di ...`, `xeno ingat ... kuliah di ...`, `xeno ingat ... ambil jurusan ...`
- **Lihat memory**: `xeno apa yang lu ingat`
- **Hapus memory**: `xeno lupa nama / kerja / pendidikan / semua`

---

## Cara Menjalankan

Jalankan tiga komponen utama pada terminal terpisah:

```bash
# Terminal 1 - Jalankan model AI lokal
ollama run qwen3:8b

# Terminal 2 - Jalankan backend Flask
python webhook_xeno.py

# Terminal 3 - Jalankan konektor WhatsApp Baileys
node XenoAi.js
```

---

## Evolusi Versi & Dokumentasi

| Versi | Status | Ringkasan | Dokumen |
| :--- | :--- | :--- | :--- |
| **v1.0.0** | Released | Migrasi dari OpenWA & Gemini API ke Baileys + Flask + Ollama (`qwen3:8b`), sistem `OWNER`/`GUEST`, dan filter pesan lama. | [`Xeno AI Project Documentation v1.0.docx`](Xeno%20AI%20Project%20Documentation%20v1.0.docx) |
| **v1.7.0** | Latest Baseline | Penambahan `XenoMemory.json` terstruktur (`name`, `work`, `education`), *Context/Mood Detection*, dan perbaikan parser `.startswith()`. | [`XenoAi V1.7.docx`](XenoAi%20V1.7.docx) |
| **v2.0.0** | In Development | Penyempurnaan reliabilitas backend, perluasan schema memory, variasi parser bahasa, dan automated testing. | — |

---

## Roadmap Menuju V2.0

- [x] Migrasi ke `@whiskeysockets/baileys` dan Python Flask
- [x] Migrasi AI lokal menggunakan Ollama (`qwen3:8b`)
- [x] Implementasi `OWNER` / `GUEST` role detection
- [x] Implementasi structured memory (`name`, `work`, `education.campus`, `education.major`)
- [ ] Merapikan schema memory dan menambah kategori (`skills`, `hobby`, `experience`, preferensi)
- [ ] Menghapus field memory secara spesifik (contoh: `xeno lupa jurusan` hanya menghapus `major`)
- [ ] Memperkuat parser variasi kata ganti (`gue`, `gua`, `gw`, `aku`, `saya`)
- [ ] Memperketat validasi input agar error tidak memicu `HTTP 500` di Flask
- [ ] Mengoptimalkan pemanfaatan memory dalam prompt AI dan merapikan logging
- [ ] Menambahkan pengujian terstruktur untuk setiap fitur memory

---

<div align="center">

Dokumentasi perjalanan **Project-XenoAi** oleh [PutraBenaya](https://github.com/PutraBenaya) — lihat semua rilis di halaman [Releases](https://github.com/PutraBenaya/Project-XenoAi/releases).

</div>
