const {
    default: makeWASocket,
    useMultiFileAuthState,
    DisconnectReason
} = require("@whiskeysockets/baileys");

const qrcode = require("qrcode-terminal");
const http = require("http");


// ==========================================
// CHAT YANG DIEXCLUDE
// ==========================================

const EXCLUDED_CHATS = [
    "120363430122534634@g.us",
    "244529684852822@lid",
    "status@broadcast"
];


// ==========================================
// KIRIM DATA KE PYTHON
// ==========================================

function sendToPython(data) {

    return new Promise((resolve, reject) => {

        const body = JSON.stringify(data);

        const req = http.request({

            hostname: "127.0.0.1",
            port: 5000,
            path: "/message",
            method: "POST",

            headers: {
                "Content-Type": "application/json",
                "Content-Length": Buffer.byteLength(body)
            }

        }, (res) => {

            let response = "";

            res.on("data", (chunk) => {
                response += chunk;
            });

            res.on("end", () => {

                try {

                    const result = JSON.parse(response);

                    resolve(result);

                } catch (error) {

                    reject(error);

                }

            });

        });


        req.on("error", (error) => {

            reject(error);

        });


        req.write(body);

        req.end();

    });

}


// ==========================================
// START XENO
// ==========================================

async function startXeno() {

    // ==========================================
    // WAKTU XENO MULAI AKTIF
    // ==========================================

    const xenoStartTime =
        Math.floor(Date.now() / 1000);


    const { state, saveCreds } =
        await useMultiFileAuthState("./auth_info");


    const sock = makeWASocket({
        auth: state
    });


    // ==========================================
    // SIMPAN SESSION WHATSAPP
    // ==========================================

    sock.ev.on(
        "creds.update",
        saveCreds
    );


    // ==========================================
    // STATUS KONEKSI
    // ==========================================

    sock.ev.on(
        "connection.update",
        ({ connection, lastDisconnect, qr }) => {

            // ==================================
            // QR CODE
            // ==================================

            if (qr) {

                console.log(
                    "\n=== SCAN QR INI DI WHATSAPP ===\n"
                );

                qrcode.generate(qr, {
                    small: true
                });

            }


            // ==================================
            // BERHASIL TERHUBUNG
            // ==================================

            if (connection === "open") {

                console.log(
                    "\nXeno berhasil terhubung ke WhatsApp!\n"
                );

                console.log(
                    "Xeno Start Time:",
                    xenoStartTime
                );

            }


            // ==================================
            // KONEKSI TERPUTUS
            // ==================================

            if (connection === "close") {

                const shouldReconnect =
                    lastDisconnect?.error?.output?.statusCode !==
                    DisconnectReason.loggedOut;


                console.log(
                    "Koneksi WhatsApp terputus."
                );


                if (shouldReconnect) {

                    console.log(
                        "Mencoba terhubung kembali..."
                    );

                    startXeno();

                } else {

                    console.log(
                        "Session logout. Scan QR lagi."
                    );

                }

            }

        }
    );


    // ==========================================
    // MENERIMA PESAN WHATSAPP
    // ==========================================

    sock.ev.on(
        "messages.upsert",
        async ({ messages, type }) => {

            // ======================================
            // ABAIKAN HISTORY / SINKRONISASI
            // ======================================

            if (type !== "notify") {

                console.log(
                    "Event bukan pesan baru, dilewati."
                );

                return;
            }


            const message = messages[0];


            // ======================================
            // ABAIKAN PESAN KOSONG
            // ======================================

            if (!message.message) {
                return;
            }


            // ======================================
            // ABAIKAN PESAN DARI XENO SENDIRI
            // ======================================

            if (message.key.fromMe) {
                return;
            }


            // ======================================
            // CEK WAKTU PESAN
            // ======================================

            const messageTime =
                Number(message.messageTimestamp);


            // Pesan yang masuk sebelum Xeno aktif
            // akan dilewati

            if (
                messageTime &&
                messageTime < xenoStartTime
            ) {

                console.log(
                    "\n=== PESAN LAMA DILEWATI ==="
                );

                console.log(
                    "Waktu pesan :",
                    messageTime
                );

                console.log(
                    "Waktu Xeno  :",
                    xenoStartTime
                );

                return;
            }


            // ======================================
            // IDENTITAS CHAT
            // ======================================

            const from =
                message.key.remoteJid;


            // ======================================
            // CEK CHAT YANG DIEXCLUDE
            // ======================================

            if (EXCLUDED_CHATS.includes(from)) {

                console.log(
                    "\n=== CHAT DIEXCLUDE ==="
                );

                console.log(
                    "Dari :",
                    from
                );

                console.log(
                    "Xeno tidak membalas chat ini."
                );

                return;
            }


            // ======================================
            // MENGAMBIL TEKS PESAN
            // ======================================

            const text =
                message.message.conversation ||
                message.message.extendedTextMessage?.text ||
                "";


            // ======================================
            // LOG PESAN
            // ======================================

            console.log(
                "\n=== PESAN MASUK ==="
            );

            console.log(
                "Dari  :",
                from
            );

            console.log(
                "Pesan :",
                text
            );


            // ======================================
            // BUKAN PESAN TEKS
            // ======================================

            if (!text.trim()) {

                console.log(
                    "Pesan bukan teks, dilewati."
                );

                return;
            }


            // ======================================
            // KIRIM KE PYTHON
            // ======================================

            try {

                console.log(
                    "Mengirim pesan ke Python..."
                );


                const result =
                    await sendToPython({

                        from: from,

                        text: text

                    });


                // ==================================
                // RESPONS PYTHON
                // ==================================

                console.log(
                    "Respons Python:",
                    result
                );


                // ==================================
                // BALAS KE WHATSAPP
                // ==================================

                if (result.reply) {

                    await sock.sendMessage(

                        from,

                        {
                            text: result.reply
                        }

                    );


                    console.log(
                        "Balasan:",
                        result.reply
                    );

                }

            } catch (error) {

                console.error(
                    "Gagal menghubungi Python:",
                    error.message
                );

            }

        }
    );

}


// ==========================================
// MENJALANKAN XENO
// ==========================================

startXeno();