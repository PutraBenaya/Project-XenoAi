# XenoverseAI V1.9.3.2

XenoverseAI memakai Flask untuk backend dan menyediakan antarmuka WhatsApp serta Web PWA. Mode PC mendukung Ollama. Server VM dan Termux dapat memakai provider AI cloud. Pasangan VM dan Termux menyinkronkan profil dan konteks lewat `replica.js` dan `unified_memory.py`. Data memory disimpan di `XenoMemory.json` pada mesin yang menjalankan backend.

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

Untuk V1.9.3.2 dengan pasangan VM, ikuti [panduan failover dan pemasangan Termux](README.md#v1932--pemulihan-dan-failover-whatsapp). Petunjuk V1.9.3 berikut hanya untuk instalasi mandiri.

## Menjalankan di HP Android (Termux, tanpa menyalakan laptop)

### Kalau langsung kembali ke tanda $

Perintah update V1.9.3 ditujukan untuk backend yang sudah terpasang. Jika layar kembali ke prompt `$`, proses di sesi itu sudah selesai atau berhenti. Backend lain mungkin masih berjalan. Buka [halaman lokal](http://127.0.0.1:5000) di HP yang sama. Jika halaman terbuka, kirim pertanyaan teks lewat web untuk memastikan server benar-benar menjawab.

**Cari folder instalasi di Termux.** Jalankan dari sesi yang sudah kembali ke prompt.

```bash
find "$HOME" -maxdepth 4 -type f -name webhook_xeno.py ! -path '*/.xeno-backup-*/*'
```

Jika hasilnya berakhir dengan `/XenoverseAI/webhook_xeno.py`, gunakan `~/XenoverseAI`. Kalau berakhir dengan `/xenoai/webhook_xeno.py`, gunakan `~/xenoai`. Huruf besar dan kecil berpengaruh. Jangan pilih folder cadangan. Jika tidak ada hasil, cek lokasi lain tempat kamu menyimpan proyek atau ikuti bagian instalasi baru.

**Masuk ke folder tersebut.** Ganti nama folder pada contoh sesuai hasil tadi. Jalankan tiap blok secara terpisah.

```bash
cd ~/XenoverseAI && pwd && ls -a .env.termux webhook_xeno.py start_termux.sh text_failover.py
```

Kalau semua file ada, jalankan backend langsung. Perhatikan baris terakhir jika kembali ke prompt.

```bash
bash start_termux.sh
```

| Yang terlihat | Langkah berikutnya |
|---|---|
| `Running on ...:5000` dan tidak ada prompt | Biarkan sesi ini terbuka. Lanjutkan ke pengujian chat. |
| `Address already in use` | Uji server yang sudah aktif. Jika ingin memperbaruinya, hentikan proses lama dengan Ctrl+C di sesi asal. |
| `Tentukan satu folder instalasi lama` | Pilih folder yang berisi `.env.termux` dan `webhook_xeno.py`, lalu gunakan perintah update di bawah. |
| `No such file or directory` | Periksa nama folder dan file yang hilang. Jika hanya `text_failover.py` atau `start_termux.sh` belum ada, jalankan update. |
| `ModuleNotFoundError` untuk Flask atau Requests | Dari folder proyek jalankan `python -m pip install -r requirements.txt` lalu mulai lagi. |
| `curl: command not found` atau `python: command not found` | Jalankan `pkg install curl python coreutils` lalu ulangi. |
| `package.zip: OK` | Unduhan lolos verifikasi. Tunggu prompt konfigurasi atau pesan berikutnya. |
| `Provider : gemini` | Ini normal saat Groq menjadi cadangan. Uji dengan chat teks. |

### Update backend yang sudah terpasang

1. Di sesi backend, tekan Ctrl+C **hanya jika backend masih berjalan**. Biarkan sesi WhatsApp yang sudah terhubung tetap berjalan.
2. Masuk ke folder yang benar seperti langkah sebelumnya. Perintah berikut memilih folder aktif secara eksplisit dan berhenti jika dua file prasyarat belum ada.

```bash
if [ -f .env.termux ] && [ -f webhook_xeno.py ]; then
  export XENO_DIR="$PWD"
  curl -fLsS https://github.com/PutraBenaya/Project-XenoAi/releases/download/v1.9.3/termux-update.sh -o ~/termux-update.sh && bash ~/termux-update.sh
else
  echo "Periksa folder proyek dan file .env.termux"
fi
```

3. Jika muncul permintaan kunci Groq, tempel kunci di Termux lalu tekan Enter. Karakter memang disembunyikan. Enter tanpa kunci mempertahankan konfigurasi sebelumnya. Kunci di VM tidak tersalin ke HP. Saat failover aktif, Groq dapat memproses riwayat, memori dan konteks chat.
4. Saat diminta model Groq, ketik `openai/gpt-oss-120b` jika tersedia di akunmu. Menekan Enter memilih model Llama bawaan paket lama. Jika prompt kunci tidak muncul, pastikan ada satu baris aktif `XENO_AI_PROVIDER=gemini` di `.env.termux`. Pertahankan kunci dan model Gemini di variabel utama.
5. Skrip menyimpan cadangan privat di sebelah folder proyek dan menjalankan backend di sesi ini. Untuk menyalakannya lagi setelah ditutup, cukup masuk ke folder proyek dan jalankan `bash start_termux.sh`. Tidak perlu mengunduh ulang.

### Uji chat dan WhatsApp

Buka http://127.0.0.1:5000 di HP lalu kirim “Jelaskan fotosintesis dalam satu kalimat.” Pertanyaan jam dapat dijawab tanpa memanggil model. Jika muncul `AI provider=gemini` dengan `status=200`, jalur utama berfungsi. Baris `AI provider=groq` dengan `status=200` menunjukkan Groq benar-benar menjawab saat failover. Berhasil memakai Gemini saja belum membuktikan kunci Groq valid.

Jika web menjawab dan WhatsApp diam, cek sesi kedua. Paket update hanya memuat backend. Untuk instalasi yang sudah memiliki bridge beserta dependensinya, buka sesi Termux baru dan masuk ke folder yang berisi `XenoAi.js` serta sesi WhatsApp lama. Jalankan ini hanya jika bridge belum aktif.

```bash
cd ~/XenoverseAI && node XenoAi.js
```

Sesuaikan nama folder. Tunggu `Xeno berhasil terhubung ke WhatsApp!`. Jangan menjalankan salinan kedua dari sesi yang sama. Jika QR muncul, pastikan folder sesi sudah benar sebelum menautkan ulang. Jangan menghapus `auth_info`. Bridge memakai port 5000. Jika sebelumnya memakai konfigurasi token bridge, pertahankan cara menjalankan bridge dengan token yang sama.

### Instalasi baru untuk web

Jika belum ada salinan proyek, jalankan langkah ini di folder baru. Jika sudah ada folder dengan nama tersebut, periksa dulu isinya. Hindari menimpa konfigurasi lama.

```bash
pkg install git python curl coreutils nano
git clone https://github.com/PutraBenaya/Project-XenoAi.git ~/XenoverseAI
cd ~/XenoverseAI && python -m pip install -r requirements.txt
cp -n .env.termux.example .env.termux
chmod 600 .env.termux
nano .env.termux
```

Isi `XENO_AI_API_KEY` dengan kunci Gemini milikmu. Untuk cadangan, isi `XENO_GROQ_API_KEY` dengan kunci terpisah, pilih `XENO_GROQ_MODEL=openai/gpt-oss-120b` dan set `XENO_FALLBACK_ENABLED=true`. Simpan dengan Ctrl+O, Enter, lalu Ctrl+X. Jalankan `bash start_termux.sh`. Instalasi web ini belum menyiapkan WhatsApp.

Jika masih gagal, catat baris error terakhir. Jangan bagikan isi `.env.termux`, API key, QR, atau riwayat chat.

## VoIP WhatsApp di Termux ARM64

Paket tambahan untuk backend XenoverseAI V1.9.3. Satu sesi menjalankan backend dan satu bridge WhatsApp. Bot otomatis menjawab satu panggilan suara pribadi pada satu waktu. Panggilan video dan grup diabaikan. Audio penelepon dikirim ke Gemini untuk ditanggapi. Groq hanya menjadi cadangan chat teks.

### Pemasangan pertama

1. Siapkan instalasi V1.9.3 di penyimpanan privat Termux dengan `.env.termux`, `webhook_xeno.py`, `text_failover.py`, dan `start_termux.sh`. Pilih `XENO_AI_PROVIDER=gemini`, isi kunci Gemini untuk akses audio dan TTS, dan gunakan port 5000. Pastikan folder itu juga berisi `auth_info` jika ingin memakai sesi WhatsApp lama.
2. Tekan Ctrl+C di kedua sesi Termux lama (Python dan Node). Hindari dua bridge aktif untuk akun yang sama, termasuk pada VM.
3. Jalankan perintah berikut di Termux. Jika ada beberapa instalasi, masuk ke folder yang benar lebih dahulu. Installer memerlukan internet dan memasang Node.js LTS, npm, FFmpeg serta dependensi bridge yang belum tersedia.

```bash
curl -fsSL https://github.com/PutraBenaya/Project-XenoAi/releases/download/v1.9.3-termux-voip/install-voip.sh -o ~/install-voip.sh && bash ~/install-voip.sh
```

4. Periksa nama folder. Installer memverifikasi SHA-256 paket dan menguji audio dengan panggilan simulasi. HTTP 400 pada tes awal memang diharapkan karena pemeriksaan mengirim audio tidak valid. Tunggu sampai tes lulus dan muncul `Xeno berhasil terhubung ke WhatsApp!`. Jika QR muncul, pastikan lokasinya benar sebelum menautkan perangkat. Jangan kirim QR atau kunci ke chat.
5. Telepon dari nomor lain lewat panggilan suara WhatsApp pribadi. Setelah sapaan, ucapkan satu pertanyaan singkat lalu beri jeda. Tes simulasi tidak memeriksa kuota Gemini atau koneksi media WhatsApp yang sebenarnya.

### Menyalakan kembali

Dari folder proyek, jalankan `bash .xeno-voip/start.sh`. Biarkan sesi terbuka. Gunakan Ctrl+C untuk menghentikan keduanya. Peluncur membuat token bridge sementara dan memakai konfigurasi, memori, serta sesi WhatsApp lokal. File bridge tambahan berada di `.xeno-voip`. Instalasi ulang menyimpan versi sebelumnya dalam folder `.voip-backup-*`.

### Jika gagal

- `Port 5000 dipakai` berarti backend lama masih berjalan. Hentikan di sesi asal.
- `Cannot find module` atau kegagalan `node-datachannel` perlu diperiksa dengan `node -p "process.platform + ' ' + process.arch"`. Paket ini menargetkan `android arm64`. Gunakan Node.js LTS terbaru dan sertakan dependensi opsional.
- Untuk menguji ulang tanpa membuka WhatsApp, hentikan kedua layanan lalu jalankan `bash .xeno-voip/start.sh --check` dari folder proyek.
- Untuk kembali ke mode lama, hentikan peluncur lalu jalankan perintah lama di sesi masing-masing. Jangan hapus `auth_info`.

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
