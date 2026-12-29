<div align="center">

# XenoverseAI

**Asisten AI pribadi untuk WhatsApp dan Web PWA. XenoverseAI berjalan di server VM Ubuntu, PC Windows dengan Ollama, atau Android lewat Termux.**

[![Version](https://img.shields.io/badge/Version-v1.9.3.2-blue?style=for-the-badge)](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.9.3.2)
[![Next](https://img.shields.io/badge/Target-v2.0-purple?style=for-the-badge)](https://github.com/PutraBenaya/Project-XenoAi/releases)
[![WhatsApp](https://img.shields.io/badge/WhatsApp-Baileys-25D366?style=for-the-badge&logo=whatsapp&logoColor=white)](https://github.com/WhiskeySockets/Baileys)
[![Backend](https://img.shields.io/badge/Backend-Python%20Flask-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://flask.palletsprojects.com/)
[![AI](https://img.shields.io/badge/AI-Ollama%20%7C%20Gemini%20%7C%20Groq-black?style=for-the-badge)](https://ollama.com/)

</div>

---

## Tentang Proyek

Panggil asisten dengan **XenoverseAI**. Sapaan lama **Xeno** dan **XenoAi** tetap dikenali. Di grup WhatsApp, gunakan tag langsung atau balas pesan bot.

**XenoverseAI** adalah asisten AI pribadi dengan antarmuka WhatsApp dan Web PWA. Fitur utamanya mencakup analisis tautan dan gambar, balasan bilingual, *push-to-talk*, dan panel log.

**V1.9** menambahkan deployment di server XenoverseAI pada VM Ubuntu 24.04 LTS. Backend Flask dan bridge WhatsApp berjalan sebagai layanan `systemd` dan dimulai saat VM menyala. Mode PC dengan Ollama dan mode Android dengan Termux tetap tersedia.

## Arsitektur Sistem

```mermaid
flowchart LR
    WA["WhatsApp"] --> BL["Node.js (Baileys)"]
    WEB["Web PWA (PC / HP)"] -->|"POST /message (+ X-Xeno-Token)"| FL["Python Flask"]
    BL -->|"POST /message (+ lampiran)"| FL
    FL --> CORE["Role, Memory, Bahasa & Mood"]
    CORE -->|"URL di pesan"| LNK["Link Analyzer (YT/TT/IG/Web)"]
    CORE -->|"ollama / gemini / openai_compat"| AI["AI Provider (Text + Vision)"]
    CORE -->|"pencarian atau permintaan sumber"| TAV["Tavily Web Search"]
    LNK --> AI
    TAV --> AI
    AI --> FL
    FL -->|"teks atau VN"| BL
    FL -->|"{ reply }"| WEB
```

- **WhatsApp Bridge ([`XenoAi.js`](XenoAi.js))**: Bridge `baileys` untuk pesan dan lampiran. Panggilan suara ditangani oleh [`whatsapp_calls.js`](whatsapp_calls.js) lewat `baileys-voip`.
- **Link Analyzer ([`link_analyzer.py`](link_analyzer.py))**: Mengekstrak & menganalisa tautan YouTube, TikTok, Instagram, serta web umum lengkap dengan proteksi SSRF.
- **Web PWA ([`static/`](static/))**: Antarmuka chat gelap (*dark UI*), tombol **Media**, paste screenshot, dan kompresi gambar, *push-to-talk*, live log drawer (`GET /logs`), dan fallback `speechSynthesis`.
- **Backend Core ([`webhook_xeno.py`](webhook_xeno.py))**: Mengatur validasi token (`guard_remote`), perintah aplikasi PC Windows (`PC_APPS`), memory persisten thread-safe (`XenoMemory.json`), deteksi bahasa/konteks/mood, privasi owner seimbang, analisa gambar dan video multimodal, pencarian web Tavily, serta routing multi-provider AI.
- **Optional Local TTS ([`tts_server.py`](tts_server.py))**: Server suara lokal berbasis OmniVoice (port `5001`) khusus PC.

---

## V1.9.3.2 • Pemulihan dan failover WhatsApp

**Termux menjadi pengatur.** VM menjadi penjawab utama dan HP mengambil alih ketika VM tidak dapat memperbarui izin. Gunakan dua sesi perangkat tertaut yang berbeda pada akun WhatsApp yang sama. Jangan salin folder `auth_info` antarperangkat. Profil dan konteks disinkronkan saat kedua perangkat menjalankan V1.9.3.2. Panggilan berjalan dan pesan selama transisi tidak dipindahkan atau diputar ulang.

1. Siapkan VM dengan layanan yang menjalankan backend serta bridge dari versi ini. Atur backend VM dengan `XENO_REPLICA_ROLE=vm` dan `XENO_BIND_HOST=127.0.0.1`. Backend dan bridge lokal memerlukan `XENO_WA_BRIDGE_TOKEN` privat yang sama pada perangkat tersebut. Di lingkungan bridge VM, isi `XENO_ROLE=vm`, `XENO_PHONE_IP` dengan IPv4 Tailscale HP, dan `XENO_PAIR_KEY` berupa 32 karakter hex acak (16 byte). Simpan kunci di luar Git dengan izin privat. Mulai ulang kedua layanan. VM melayani secara mandiri hingga proses pemasangan pertama.
2. Aktifkan Tailscale di HP dan host VM. Izinkan VM mengakses TCP 18791 HP melalui tailnet. Tidak perlu membuka port internet. Aktifkan kedua sesi WhatsApp saat pairing pertama.
3. Di Termux ARM64, hentikan backend dan bridge lama dengan Ctrl+C. Dari folder instalasi yang berisi `.env.termux`, `webhook_xeno.py` dan `start_termux.sh`, jalankan perintah berikut. Pastikan Gemini tersedia untuk panggilan. Installer memeriksa hash ZIP, menyimpan cadangan lokal dan mempertahankan sesi, memori serta konfigurasi provider.

```bash
curl -fLsS https://github.com/PutraBenaya/Project-XenoAi/releases/download/v1.9.3.2/install-voip.sh -o ~/xeno1932.sh && bash ~/xeno1932.sh
```

4. Masukkan kode pasangan privat yang sama saat diminta. Nomor owner untuk notifikasi perpindahan bersifat opsional (format 628...). Isi kunci Tavily di HP bila tersedia. Tekan Enter untuk melewati isian opsional. Jangan mengirim kunci apa pun ke chat atau GitHub.
5. Tunggu tulisan `Xeno role phone standby`. Status `pairing` berarti koneksi pertama belum berhasil. Periksa IP, tailnet, izin port, kode, versi VM dan kesamaan akun. `active` berarti HP sedang menjawab. Untuk menyalakan ulang dari folder proyek, gunakan `bash .xeno-voip/start.sh`. Jalankan hanya satu peluncur di setiap perangkat. Biarkan proses Termux dan Tailscale tetap hidup, termasuk saat layar terkunci.

### Memori dan status V1.9.3.2

- Kirim **Xen, status sistem** dari chat pribadi owner untuk melihat peran, koneksi, provider, umur sinkronisasi, tanggal cadangan lokal dan uptime bridge. Notifikasi otomatis memakai nomor owner di Termux. Enter mempertahankan nomor sebelumnya.
- Tiap siklus sekitar 5 detik, VM memeriksa perubahan. Profil dan 10 entri konteks terakhir per sesi berpindah dalam paket AES-256-GCM. Saat pertama digabung, nilai VM menang jika kolom sama. Selanjutnya revisi terbaru per kolom atau sesi menang, termasuk penghapusan. Samakan jam perangkat. Daftar catatan dihitung sebagai satu kolom. Panggilan, lampiran mentah, indeks topik tamu dan pesan yang belum sempat direplikasi tidak ikut pindah.
- Data aktif di kedua perangkat termasuk `.xeno-revisions.json` berupa teks lokal. Jaga izin folder. Cadangan terenkripsi pertama per hari UTC saat bridge terhubung disimpan di `.xeno-backups/YYYY-MM-DD.enc` selama tujuh tanggal terakhir. Simpan kode pasangan secara privat untuk pemulihan. Cadangan menyimpan profil dan konteks, tanpa kredensial.
- Koordinator menyimpan hash ID pesan 24 jam untuk mengurangi balasan ganda. Jika izin atau konfirmasi hilang, pesan bisa terlewat. Sinkronisasi terpisah dari izin. Jika paket melebihi 8 MiB atau salah satu perangkat masih versi lama, cek umur sinkronisasi sebelum mengandalkan perpindahan.

### Perilaku saat gangguan

- Bridge memeriksa backend lokal dan memperbarui izin sekitar setiap 5 detik. VM berhenti menerima tugas baru jika izin berumur 18 detik. HP mengambil alih setelah sekitar 35 detik tanpa pembaruan. VM memperoleh prioritas kembali saat sehat. Waktu aktual bergantung pada jaringan dan penjadwalan Android.
- Setelah pairing, bila Termux mati, VM juga berhenti membalas setelah izin habis untuk mengurangi risiko dua jawaban. Hidupkan kembali pengatur. Untuk mematikan failover permanen, hentikan kedua bridge, kembalikan VM ke mode solo dengan menghapus pengaturan pasangan dan penanda `.xeno-paired` di direktori kerja VM, lalu nyalakan hanya VM. Jangan menghapus penanda ketika HP aktif.
- Izin dan sinkronisasi memakai tantangan sekali pakai. Kunci pasangan dan sesi login WhatsApp tetap lokal. Hanya tawaran panggilan baru dan pesan masuk yang dipilih berdasarkan peran. Saat kehilangan izin di tengah pemrosesan, balasan dapat terlewat.
- WhatsApp mencoba menyambung ulang dengan jeda 3 hingga 60 detik, kecuali sesi logout. Termux memulai ulang proses yang berhenti selama pengawasnya hidup. Pada VM Ubuntu, jalankan `vm-recovery.sh` melalui timer systemd sebagai salinan milik root untuk pemeriksaan backend, DNS dan sinkronisasi jam. Cek `curl http://127.0.0.1:5000/healthz` dari server untuk status lokal, latensi AI terakhir, ruang disk dan statistik CPU/RAM yang tersedia.
- Contoh pencarian teks meliputi “Xeno, coba cariin di internet tentang relativitas”, “cek di Google harga emas”, dan “mana linknya?”. Bot melampirkan URL yang dikembalikan penyedia. Saat Tavily kosong atau gagal, kueri dapat dikirim ke Wikipedia Indonesia. Jika tidak ada hasil, tautan pencarian manual diberi label. Jangan gunakan data pribadi sebagai kueri.

## Cadangan chat teks V1.9.3

Gemini tetap menjadi pilihan pertama. Aktifkan hanya jika kamu setuju Groq memproses konteks chat, termasuk pesan, riwayat, memori, kutipan dan hasil pencarian yang disertakan. Secara bawaan fitur ini mati. Tambahkan ke konfigurasi backend lokal dan mulai ulang backend. Gunakan kunci Groq terpisah dan [model yang tersedia](https://console.groq.com/docs/models).

```dotenv
XENO_AI_PROVIDER=gemini
XENO_FALLBACK_ENABLED=true
XENO_GROQ_MODEL=openai/gpt-oss-120b
XENO_GROQ_API_KEY=
```

- Isi kunci Groq secara lokal. Pertahankan kunci utama dan model Gemini. Set `XENO_FALLBACK_ENABLED=false` untuk menonaktifkan. Tanpa kunci atau model cadangan, Gemini berjalan seperti biasa.
- Untuk 503, bot mencoba lagi sekali setelah satu detik atau mengikuti Retry-After jika waktu mencukupi. Jika tetap gagal, bot mencoba Groq sekali. Untuk timeout atau 429, bot langsung mencoba Groq. Setelah 429, bot menunggu 30 detik atau mengikuti Retry-After sebelum mencoba Gemini kembali. Jeda berlaku per proses dan dibagi semua chat teks.
- Anggaran percobaan 45 detik. Setelah jeda, pesan berikutnya mencoba Gemini kembali. Status dan durasi percobaan tersedia di log backend. Kesalahan autentikasi, gambar, VN masuk, video, telepon, TTS dan provider lain tetap memakai alur semula.

### Update backend saja (arsip V1.9.3)

[Panduan Termux langkah demi langkah](XENOAI.md#menjalankan-di-hp-android-termux-tanpa-menyalakan-laptop)

Jika kembali ke tanda `$`, periksa folder instalasi dan jalankan `bash start_termux.sh` dari folder tersebut agar pesan error terlihat. Perintah update hanya memperbarui backend yang sudah punya `.env.termux` dan `webhook_xeno.py`. Konfigurasi VM terpisah dari HP. Untuk memakai Groq, masukkan kunci di HP dan pilih `openai/gpt-oss-120b` jika tersedia. Bridge WhatsApp dijalankan terpisah.

## Fitur Utama (V1.9.3.2)

| Komponen | Deskripsi |
| :--- | :--- |
| **Multi-Provider AI & Vision** | Mendukung `ollama` (`qwen3:8b`, opsional `XENO_OLLAMA_VISION_MODEL`), `gemini` (`gemini-3.5-flash-lite` multimodal), dan `openai_compat` (Groq/OpenRouter). |
| **Analisa Link** | Otomatis menganalisa link YouTube (oEmbed/metadata/transkrip), TikTok (redirect + oEmbed), Instagram (metadata publik), dan artikel web dengan SSRF guard. |
| **Analisa Gambar** | Kirim atau paste foto lewat Web UI dan WhatsApp (`imageMessage`) dengan validasi MIME/ukuran (maks. 3 gambar, 6 MB/gambar). |
| **Analisis Video** | Lampirkan satu klip MP4, WebM, MOV, atau 3GP hingga 12 MB melalui WhatsApp atau Web PWA. Gemini menganalisis visual dan audio (jika tersedia). |
| **Voice Note dan Video Note** | XenoverseAI memahami voice note OGG/Opus dan video note bulat WhatsApp hingga 12 MB. XenoverseAI bisa membalas VN dengan VN dan beralih ke teks jika pembuatan suara gagal. |
| **Tautan Sumber** | Minta tautan sumber di WhatsApp atau Web PWA. XenoverseAI mencari topiknya dengan Tavily dan mencantumkan URL dari hasil pencarian. |
| **Panggilan Suara WhatsApp** | Telepon XenoverseAI dari chat pribadi. XenoverseAI menyapa, mendengarkan ucapan, lalu menjawab dengan suara selama panggilan. |
| **Percakapan Multibahasa** | Balasan mengikuti bahasa percakapan sesuai kemampuan model, termasuk bahasa Jepang. Bahasa mikrofon Web PWA dapat dipilih berdasarkan dukungan browser. |
| **Mention di Grup WhatsApp** | Panggil XenoverseAI dengan tag @ atau reply langsung ke pesannya di grup yang diizinkan. XenoverseAI memakai kutipan sebagai konteks untuk balasan. |
| **Reply berantai dan gaya per anggota** | XenoverseAI membalas di thread WhatsApp, memakai kutipan yang dipilih sebagai konteks, dan mengikuti sapaan serta gaya anggota yang sedang mengobrol. Jika data terkini diminta dalam reply, XenoverseAI dapat mengulang pencarian Tavily untuk topiknya. |
| **Topik Guest untuk Owner** | Benaya dapat meminta topik terakhir guest melalui chat pribadi WhatsApp yang terverifikasi. Gunakan nomor WhatsApp atau label Guest 1, Guest 2, dan seterusnya pada sesi server aktif. |
| **Privasi Owner Seimbang** | `GUEST` bisa mengetahui info dasar owner seperlunya (nama & umur bila diisi), namun tetap dilarang mengakses IP, server URL, token, API key, JID/nomor, tempat kerja, kampus, maupun catatan pribadi. |
| **Web PWA + Live Log** | Dapat dipasang di HP/PC dan dipantau lewat tombol **Log** (`GET /logs`) dengan proteksi header `X-Xeno-Token`. |
| **Panggilan keluarga di WhatsApp** | XenoverseAI dapat menerima panggilan seperti Mama atau Mami dari nomor yang dikonfigurasi. Pengirim lain mendapat koreksi identitas yang sopan. |
| **Server VM Ubuntu** | Backend Flask dan bridge WhatsApp berjalan sebagai dua layanan `systemd` di VM yang sama. |
| **Termux Mobile Mode** | Siap jalan langsung di HP Android lewat [`start_termux.sh`](start_termux.sh) dan [`requirements.txt`](requirements.txt) tanpa dependensi berat. |

### Perintah Chat

- **Memory**: `Halo XenoverseAI, tolong inget nama saya Hana`, `XenoverseAI, apa yang kamu inget tentang aku?`, atau `XenoverseAI, hapus usia saya`.
- **Topik guest (WhatsApp owner)**: `XenoverseAI, 081200000042 sedang bahas apa?`, `XenoverseAI, Guest 1 lagi bahas apa?`, atau `XenoverseAI, apa topik guest lain?`.
- **Analisa Link & Gambar**: cukup kirim URL (`https://...`) atau lampirkan foto bersama pertanyaan/caption
- **Web Search**: `cari <topik>`, `search <topik>`, atau `web <topik>`
- **Buka aplikasi PC (Owner, sejak V1.8.0)**. Jalankan `XenoverseAI, buka Notepad` atau pilih Kalkulator, Paint, File Explorer, atau VS Code. Aplikasi terbuka di komputer Windows yang menjalankan backend XenoverseAI. Jika backend berjalan di VM Ubuntu, perintah akan memberi tahu bahwa fitur ini hanya tersedia di Windows. [Daftar perintah dan contoh penggunaan](XENOAI.md#perintah-pc-yang-tersedia)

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

### 1. Server XenoverseAI (VM Ubuntu)

VM menjalankan `xeno-backend.service` untuk backend Flask dan Web PWA, serta `xeno-bridge.service` untuk WhatsApp. Bridge mengakses backend melalui `127.0.0.1:5000` di dalam VM. Pada instalasi VirtualBox, host fisik dan VM perlu tetap menyala agar layanan tersedia.

Jalankan pengecekan berikut dari dalam VM.

```bash
systemctl is-active xeno-backend.service xeno-bridge.service
curl --fail --silent --output /dev/null http://127.0.0.1:5000/
```

Lihat [panduan server VM](XENOAI.md#menjalankan-di-server-vm-ubuntu) untuk akses Web PWA dan pengelolaan sesi WhatsApp.

### 2. Mode PC (Ollama Lokal)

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

### 3. Mode HP Android (Termux, tanpa menyalakan laptop)

**[VoIP WhatsApp untuk Termux ARM64](XENOAI.md#voip-whatsapp-di-termux-arm64)** tersedia sebagai [paket tambahan V1.9.3](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.9.3-termux-voip). Peluncur menjalankan backend Gemini dan WhatsApp dalam satu sesi. Hentikan kedua sesi lama sebelum pemasangan.

[Panduan Termux langkah demi langkah](XENOAI.md#menjalankan-di-hp-android-termux-tanpa-menyalakan-laptop) mencakup instalasi web, update, cara menyalakan kembali, pengecekan Groq, dan sesi WhatsApp yang sudah terpasang.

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
| **v1.8.1** | Released | Analisa link (`link_analyzer.py`), analisa gambar Web UI & WhatsApp, balasan bilingual EN/ID, privasi owner seimbang (`umur`), panel log live (`/logs`), `fetchLatestBaileysVersion`, dan 18 unit test. | [`v1.8.1`](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.8.1) • [XENOAI.md](XENOAI.md) |
| **v1.9.0** | Released | Deployment XenoverseAI di server VM Ubuntu dengan backend Flask dan bridge WhatsApp sebagai layanan `systemd`. | [`v1.9.0`](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.9.0) |
| **v1.9.1** | Released | Panggilan keluarga untuk nomor yang dikonfigurasi dalam chat pribadi WhatsApp. | [`v1.9.1`](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.9.1) |
| **v1.9.1.3** | Released | Parser memory yang lebih fleksibel, percakapan multibahasa, dan kategori topik guest untuk owner. | [`v1.9.1.3`](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.9.1.3) |
| **v1.9.1.4** | Released | Pencarian topik guest berdasarkan nomor WhatsApp untuk akun owner. | [`v1.9.1.4`](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.9.1.4) |
| **v1.9.1.5** | Released | Balasan di grup WhatsApp hanya untuk mention langsung ke akun XenoverseAI. | [`v1.9.1.5`](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.9.1.5) |
| **v1.9.1.5.1** | Released | Perbaikan tag grup. Reply perlu tag langsung ke XenoverseAI di teks atau caption pesan baru. | [`v1.9.1.5.1`](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.9.1.5.1) |
| **v1.9.1.5.2** | Released | Reply langsung ke pesan XenoverseAI di grup berfungsi tanpa tag dan membawa konteks kutipan. | [`v1.9.1.5.2`](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.9.1.5.2) |
| **v1.9.1.5.3** | Released | Reply berantai dengan pencarian terbaru, sapaan per anggota grup, dan gaya respons dinamis. | [`v1.9.1.5.3`](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.9.1.5.3) |
| **v1.9.2** | Released | Analisis video multimodal Gemini lewat WhatsApp dan Web PWA. | [`v1.9.2`](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.9.2) |
| **v1.9.2.1** | Released | Balasan teks untuk voice note dan video note WhatsApp menggunakan Gemini. | [`v1.9.2.1`](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.9.2.1) |
| **v1.9.2.3** | Included | Mengirim balasan berupa voice note (VN) di WhatsApp. | [`v1.9.2.4`](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.9.2.4) |
| **v1.9.2.4** | Released | Balasan voice note dan tautan sumber. Pembuatan gambar ditunda. | [`v1.9.2.4`](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.9.2.4) |
| **v1.9.2.5** | Released | Panggilan suara pribadi melalui WhatsApp. | [Rilis panggilan suara](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.9.2.5-voice) |
| **v1.9.2.5.1** | Released | Jawaban jam langsung dari server dalam WIB. Chat, VN, dan panggilan menerima waktu terbaru. | [Perbaikan waktu](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.9.2.5.1) |
| **v1.9.3** | Released | Failover chat Gemini ke Groq dan pembaruan backend Termux. | [Unduh V1.9.3](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.9.3) |
| **v1.9.3.2** | Latest | Sinkronisasi profil, konteks, status owner dan cadangan terenkripsi. | [Rilis](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.9.3.2) |
| **v1.9.3.1** | Stabil | Failover VM dan Termux serta tautan hasil pencarian. | [Rilis](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.9.3.1) |
| **v2.0.0** | Next | Analisa video, penyempurnaan schema memory, parser bahasa lebih fleksibel, HTTPS tepercaya untuk HP, dan perluasan integrasi perangkat. | — |

### Roadmap Menuju V2.0

- [x] Migrasi ke `@whiskeysockets/baileys`, Python Flask, dan AI lokal Ollama (`qwen3:8b`)
- [x] Structured memory (`name`, `age`, `work`, `education.campus`, `education.major`) & penghapusan field spesifik
- [x] Web PWA, *push-to-talk*, multi-provider AI, dukungan Termux Android, analisa link, analisa gambar, bilingual, & live log panel
- [x] Menjalankan XenoverseAI di server VM Ubuntu dengan layanan `systemd`
- [x] Analisis video multimodal via Gemini di WhatsApp dan Web PWA
- [ ] Memperluas schema memory (`skills`, `hobby`, `experience`, preferensi)
- [x] Melonggarkan parser perintah memory & variasi kata ganti (`halo XenoverseAI ...`, `inget`, `gue`/`gua`/`gw`/`aku`/`saya`)
- [ ] Menyediakan HTTPS tepercaya untuk akses mikrofon & PWA lintas perangkat
- [ ] Memisahkan adapter perangkat per OS serta menambahkan wake word lokal

---

<div align="center">

Dokumentasi & kode **XenoverseAI** oleh [PutraBenaya](https://github.com/PutraBenaya) — lihat semua rilis di halaman [Releases](https://github.com/PutraBenaya/Project-XenoAi/releases).

</div>

### Xenoverse Core V1.0

Relay opsional untuk satu HP owner. Secara bawaan nonaktif. Hanya VM aktif dapat meneruskan pesan pribadi bertanda tangan dari APK melalui koneksi HTTPS privat. Pesan diberi atribusi Benaya. Nomor grup tidak didukung. Jika VM siaga, pesan ditolak tanpa antrean. Simpan kredensial pairing dan kunci perangkat di luar Git. Untuk mencabut akses, nonaktifkan XC_RELAY_BIND dan restart bridge.

Core V1.1.3 menambahkan pengiriman asinkron bertanda tangan. Aplikasi hanya menanyakan status setelah pengajuan. Penerimaan oleh bridge tidak membuktikan perangkat tujuan telah menerima atau membaca pesan. ID acak berfungsi sebagai token cek status selama 24 jam. Jaga kerahasiaannya. Relay menolak ID yang sama dan menahan isi identik ke nomor yang sama selama 60 detik. Riwayat VM menyimpan waktu, status dan hash tujuan beserta isi. Entri lama dibersihkan pada pengiriman baru. Klien lama masih memakai /send.
