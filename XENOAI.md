# XenoverseAI V1.9.3

XenoverseAI memakai Flask untuk backend dan menyediakan antarmuka WhatsApp serta Web PWA. Mode PC mendukung Ollama. Server VM dan Termux dapat memakai provider AI cloud. Data memory disimpan di `XenoMemory.json` pada mesin yang menjalankan backend.

Lihat [pengaturan failover Gemini dan Groq serta pembaruan Termux](README.md#cadangan-chat-teks-v193). Sertakan `text_failover.py` dalam instalasi manual.

## Waktu WIB

Untuk pertanyaan seperti “XenoverseAI, sekarang jam berapa?”, bot membaca jam server dalam WIB (UTC+7) tanpa memanggil model atau pencarian web. Untuk percakapan lain, termasuk VN dan panggilan, model menerima tanggal dan jam WIB terbaru pada setiap giliran.

## Perintah PC yang tersedia

Fitur ini tersedia sejak [V1.8.0](https://github.com/PutraBenaya/Project-XenoAi/releases/tag/v1.8.0). **Aplikasi terbuka di komputer Windows yang menjalankan backend XenoverseAI.** Kalau kamu mengirim perintah dari HP ke Web PWA yang tersambung ke backend di laptop Windows, aplikasi terbuka di laptop itu.

Kalau backend berjalan di VM Ubuntu, perintah akan memberi tahu bahwa fitur ini hanya tersedia di Windows. Ini juga berlaku saat VirtualBox berjalan di laptop Windows karena backend berada di dalam VM.

Kirim perintah dari Web PWA yang diizinkan atau dari chat WhatsApp pribadi dengan akun Owner yang terverifikasi. Ketik satu perintah untuk satu aplikasi.

| Perintah | Aplikasi yang dibuka di Windows |
| :--- | :--- |
| `XenoverseAI, buka Notepad` | Notepad bawaan Windows (`notepad.exe`) |
| `XenoverseAI, buka Kalkulator` | Windows Calculator (`calc.exe`) |
| `XenoverseAI, buka Paint` | Microsoft Paint (`mspaint.exe`) |
| `XenoverseAI, buka File Explorer` | File Explorer (`explorer.exe`) |
| `XenoverseAI, buka VS Code` | Visual Studio Code. VS Code harus terpasang dan perintah `code` tersedia di PATH backend Windows. |

Backend hanya membuka lima aplikasi yang tercantum di tabel.

## Menjalankan di server VM Ubuntu

Server XenoverseAI menggunakan Ubuntu 24.04 LTS. Layanan `xeno-backend.service` menjalankan Flask dan Web PWA. Layanan `xeno-bridge.service` menjalankan bridge WhatsApp di VM yang sama. Keduanya dikelola `systemd` dan dikonfigurasi untuk mulai saat VM menyala.

```bash
systemctl is-active xeno-backend.service xeno-bridge.service
curl --fail --silent --output /dev/null http://127.0.0.1:5000/
```

Backend mendengarkan di loopback VM pada `127.0.0.1:5000`. Gunakan SSH tunnel yang sudah diotorisasi untuk membuka Web PWA dari luar VM. Jika akun WhatsApp perlu ditautkan ulang, gunakan QR dari bridge dan pindai lewat menu **Perangkat tertaut**. Simpan konfigurasi, data memory, dan sesi WhatsApp di VM.

## Memanggil XenoverseAI di grup WhatsApp

Di grup yang diizinkan, panggil XenoverseAI lewat tag @ atau gunakan Reply pada pesan yang ditulis XenoverseAI. Kutipan dari pesan XenoverseAI menjadi konteks untuk pertanyaan lanjutan. Saat membalas pesan anggota lain, sertakan tag @XenoverseAI jika ingin mengajaknya menjawab. Jika pesan hanya berisi tag, XenoverseAI akan menyapa. Chat pribadi dapat langsung mengirim pertanyaan atau foto.

### Reply berantai dan gaya respons

Di grup, XenoverseAI mengutip pesan yang sedang dijawab. Pertanyaan lanjutan memakai kutipan yang dipilih sebagai referensi. Jika kamu meminta data terbaru, XenoverseAI menggunakan topik yang disebutkan dalam pertanyaan atau mengulang kueri dari balasan pencarian yang dikutip. Pencarian langsung memerlukan `TAVILY_API_KEY`. Kueri untuk balasan grup hanya disimpan dalam sesi bridge aktif.

Sapaan dan riwayat grup ditangani per anggota. XenoverseAI dapat menyesuaikan kata ganti, slang, dan candaan dengan pesan terbaru, sambil menjaga nada yang sesuai saat pembicaraan serius.

## Analisis video

Kirim satu klip MP4, WebM, MOV, atau 3GP hingga 12 MB. Di WhatsApp, tambahkan pertanyaan di caption jika ada. Jika di grup, gunakan tag @XenoverseAI atau reply ke pesannya seperti biasa. Di Web PWA, buka **Media** untuk memilih klip dan tekan **Kirim**.

Analisis memakai Gemini (`XENO_AI_PROVIDER=gemini`) untuk membaca visual dan audio yang tersedia. Kamu bisa meminta ringkasan, bertanya tentang adegan tertentu, atau meminta perkiraan waktu suatu kejadian. Jika video terlalu panjang atau besar, potong ke bagian yang ingin ditanyakan.

## Voice note dan video note di WhatsApp

Rekam voice note atau video note bulat dan kirim lewat WhatsApp. XenoverseAI mengikuti bahasa yang diucapkan. Untuk grup, kirim note dengan Reply pada pesan XenoverseAI, atau sertakan tag langsung jika pesan mendukung caption.

Batasnya satu note hingga 12 MB. Voice note OGG/Opus diproses langsung oleh Gemini, begitu pula audio dan visual dari video note. Audio asli atau base64-nya tidak masuk riwayat percakapan.

Sejak V1.9.2.3, XenoverseAI bisa menjawab voice note dengan voice note. Kamu juga bisa menulis “jawab pakai VN”. Backend membuat suara dengan Gemini dan memakai FFmpeg dengan encoder Opus untuk menyiapkan file WhatsApp. Jika suara gagal dibuat atau dikirim, XenoverseAI mengirim balasan teks. Video note secara default dijawab dengan teks.

## Meminta tautan sumber

Tulis “Jelaskan kenapa langit biru dan sertakan sumber” atau lanjutkan obrolan dengan “Link sumbernya mana?” di WhatsApp atau Web PWA. XenoverseAI memakai Tavily dan mencantumkan URL dari hasil pencarian. Jika topik belum jelas, XenoverseAI meminta topiknya. Tautan dikirim lewat teks agar bisa dibuka.

Untuk langsung menerima daftar URL, tulis “kirim gua link soal pembahasan teori relativitas”. Pesan lanjutan “link” atau “linknya” memakai topik percakapan terakhir yang tersedia.

Pembuatan gambar dari deskripsi masih ditunda.

## Telepon XenoverseAI di WhatsApp

Dari chat pribadi, tekan ikon telepon suara. Tunggu XenoverseAI menyapa, bicara, lalu beri jeda supaya XenoverseAI bisa menjawab. Percakapan berjalan bergantian. Saat satu panggilan aktif, tunggu hingga panggilan itu selesai. Panggilan berakhir setelah lima menit atau 20 giliran.

Jalankan bridge dengan Node.js 24, dependensi dari `npm ci`, dan FFmpeg di PATH. Panggilan memerlukan `XENO_WA_BRIDGE_TOKEN` yang sama pada backend dan bridge, serta provider Gemini pada backend untuk memahami audio dan membuat jawaban bersuara. Endpoint `/call-audio` hanya menerima permintaan lokal dari bridge terautentikasi. Potongan suara diproses di memori dan dikirim ke Gemini untuk dijawab.

## Panggilan keluarga di WhatsApp

Atur `XENO_FAMILY_NICKNAME_NUMBERS` sebagai daftar nomor yang dipisah koma di konfigurasi privat yang dimuat bridge WhatsApp. Gunakan `XENO_FAMILY_NICKNAME_CORRECTION` untuk pesan koreksi pengirim lain. Aturan ini berlaku untuk chat pribadi. Nomor yang dikenali boleh memanggil XenoverseAI dengan panggilan keluarga sambil melanjutkan percakapan seperti biasa.

Muat ulang `xeno-bridge.service` setelah memperbarui pengaturan. Tes aturan dengan `node --test tests/test_family_nickname.js`.

## Memory, bahasa, dan topik guest

Perintah memory menerima sapaan, imbuhan seperti `ingetin` dan `lupain`, serta kata ganti `gue`, `gua`, `gw`, `aku`, dan `saya`. Coba `Halo XenoverseAI, tolong inget ya nama saya Hana`.

XenoverseAI mengikuti bahasa pesan sesuai kemampuan model yang aktif. Pilih **Bahasa mikrofon** sebelum bicara di Web PWA. Transkripsi suara memakai kemampuan browser.

Untuk membuka ringkasan guest, gunakan akun WhatsApp owner di chat pribadi. Gunakan nomor, misalnya `XenoverseAI, 081200000042 sedang bahas apa?`, atau label seperti `XenoverseAI, Guest 1 lagi bahas apa?`. Untuk nomor Indonesia, format `08...`, `628...`, dan `+628...` didukung. XenoverseAI menyimpan kategori terakhir di RAM selama sesi server, dengan label sesuai urutan guest yang masuk. Data ringkasan berisi kategori topik, tanpa nomor atau isi percakapan.

Pada VM, atur `XENO_WA_BRIDGE_TOKEN` dengan nilai acak yang sama untuk backend dan bridge. `XENO_OWNER_NUMBER` menentukan JID akun owner. Bila owner memiliki identitas nomor alternatif yang terverifikasi, atur `XENO_OWNER_WHATSAPP_PN` dengan JID nomornya. Restart kedua layanan setelah memperbarui konfigurasi.

## Menjalankan di PC Windows

1. Jalankan Ollama dan pastikan model yang ditentukan di `webhook_xeno.py` sudah tersedia.
2. Dari folder proyek, aktifkan environment Python yang memiliki dependensi backend, lalu jalankan `python webhook_xeno.py`.
3. Buka `http://127.0.0.1:5000` di PC. Pasang XenoverseAI lewat tombol **Pasang** jika browser menawarkannya.
4. Untuk mengakses dari HP di jaringan Wi-Fi yang sama, buka `http://IP-PC:5000` dan berikan token `XENO_WEB_TOKEN` yang sama di browser HP.

Jangan membuka port server langsung ke internet. Akses mikrofon dan pemasangan PWA dari perangkat lain memerlukan origin HTTPS yang dipercaya browser. Pada iPhone, tambahkan situs ke Home Screen melalui menu berbagi browser. Speech recognition bergantung pada dukungan browser dan bahasa perangkat.

## Menjalankan di HP Android (Termux, tanpa menyalakan laptop)

Untuk menjalankan server sementara langsung dari HP Android:

1. Pasang Termux dan instal Python + dependensi minimal:
   `pkg update && pkg install python`
   `pip install -r requirements.txt`
2. Salin folder Project-XenoAi (`webhook_xeno.py`, `static/`, `requirements.txt`, `start_termux.sh`, dan opsional `XenoMemory.json`) ke Termux.
3. Pilih provider AI cloud (karena `qwen3:8b` dan `tts_server.py` terlalu berat untuk HP; suara balasan di browser HP otomatis memakai `speechSynthesis` bawaan browser):
   - **Gemini**:
     `export XENO_AI_PROVIDER=gemini`
     `export XENO_AI_API_KEY="isi-api-key-kamu"`
     `export XENO_AI_MODEL="gemini-3.5-flash-lite"` *(opsional)*
   - **OpenAI-compatible (Groq / OpenRouter / dll.)**:
     `export XENO_AI_PROVIDER=openai_compat`
     `export XENO_OPENAI_BASE_URL="https://api.groq.com/openai/v1/chat/completions"`
     `export XENO_AI_API_KEY="isi-api-key-kamu"`
     `export XENO_AI_MODEL="llama-3.3-70b-versatile"`
   *(Atau simpan variabel di atas ke file `.env.termux` agar tidak perlu mengetik ulang.)*
4. Jalankan `bash start_termux.sh` (atau `python webhook_xeno.py`), lalu buka `http://127.0.0.1:5000` di Chrome HP.

## Konfigurasi

- `XENO_AI_PROVIDER`: `ollama` (default PC), `gemini`, atau `openai_compat`.
- `XENO_AI_API_KEY` (atau `GEMINI_API_KEY`): API key untuk provider `gemini` / `openai_compat`.
- `XENO_AI_MODEL`: nama model override (default: `qwen3:8b` untuk `ollama`, `gemini-3.5-flash-lite` untuk `gemini`, `llama-3.3-70b-versatile` untuk `openai_compat`).
- `XENO_OPENAI_BASE_URL`: endpoint OpenAI-compatible untuk `openai_compat`.
- `XENO_PORT`: port server Flask (default `5000`).
- `XENO_WEB_TOKEN`: token acak panjang untuk akses dari perangkat selain PC/HP lokal.
- `TAVILY_API_KEY`: opsional, untuk pencarian web.
- `GEMINI_API_KEY`: diperlukan untuk balasan suara saat provider chat bukan Gemini. Jika provider chat Gemini, backend juga dapat memakai kredensial Gemini dari `XENO_AI_API_KEY`.
- `XENO_TTS_MODEL` dan `XENO_TTS_VOICE`: model Gemini TTS yang menghasilkan WAV serta nama suara (default `gemini-3.8-flash-lite-tts` dan `Kore`). Sediakan FFmpeg dengan encoder `libopus` di PATH layanan backend.
- `OLLAMA_URL`, `OLLAMA_MODEL`, dan `XENO_OWNER_NUMBER` juga dapat diatur lewat environment variable atau default di `webhook_xeno.py`.

Jangan menaruh token atau API key di source code, panduan, chat, maupun repository. Jika sebuah key pernah tertulis terang di file atau percakapan, cabut/rotasi key itu di penyedianya dan buat yang baru.

## Langkah pengembangan berikutnya

1. Uji alur lokal push-to-talk dan perintah PC pada Windows.
2. Sediakan HTTPS yang dipercaya untuk penggunaan HP, lalu rapikan autentikasi dan manajemen perangkat.
3. Pisahkan integrasi perangkat ke adapter per OS dan Android companion app.
4. Tambahkan wake word lokal setelah alur push-to-talk stabil.
