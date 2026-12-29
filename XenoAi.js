const {
    default: makeWASocket,
    useMultiFileAuthState,
    DisconnectReason,
    downloadMediaMessage,
    fetchLatestBaileysVersion
} = require("baileys");

const { familyNicknameAction, readFamilyNicknameConfig } = require("./family_nickname");
const { readAddressedMessage } = require("./group_mentions");
const { setupVoiceCalls } = require("./whatsapp_calls");

const MAX_WA_IMAGE_BYTES = 6 * 1024 * 1024;
const MAX_WA_CLIP_BYTES = 12 * 1024 * 1024;
const WA_CLIP_TYPES = {
    video: new Set(["video/mp4", "video/webm", "video/quicktime", "video/3gpp"]),
    audio: new Set(["audio/ogg", "audio/mpeg"]),
};
const familyNicknameConfig = readFamilyNicknameConfig(process.env);
const bridgeToken = process.env.XENO_WA_BRIDGE_TOKEN || "";

function unwrapMessageContent(content) {
    if (!content) return null;
    if (content.ephemeralMessage?.message) {
        return unwrapMessageContent(content.ephemeralMessage.message);
    }
    if (content.viewOnceMessage?.message) {
        return unwrapMessageContent(content.viewOnceMessage.message);
    }
    if (content.viewOnceMessageV2?.message) {
        return unwrapMessageContent(content.viewOnceMessageV2.message);
    }
    if (content.viewOnceMessageV2Extension?.message) {
        return unwrapMessageContent(content.viewOnceMessageV2Extension.message);
    }
    if (content.documentWithCaptionMessage?.message) {
        return unwrapMessageContent(content.documentWithCaptionMessage.message);
    }
    return content;
}

const qrcode = require("qrcode-terminal");
const http = require("http");
const fs = require("fs");
const zlib = require("zlib");
const QRCode = require("qrcode-terminal/vendor/QRCode");
const QRErrorCorrectLevel = require("qrcode-terminal/vendor/QRCode/QRErrorCorrectLevel");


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

function sendToPython(data, { path = "/message", signal } = {}) {

    return new Promise((resolve, reject) => {

        const body = JSON.stringify(data);

        const req = http.request({

            hostname: "127.0.0.1",
            port: 5000,
            path,
            signal,
            method: "POST",

            headers: {
                "Content-Type": "application/json",
                "Content-Length": Buffer.byteLength(body),
                ...(bridgeToken ? { "X-Xeno-Bridge-Token": bridgeToken } : {})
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


        req.setTimeout(120000, () => req.destroy(new Error("Backend timeout")));
        req.write(body);

        req.end();

    });

}


async function downloadClipPayload(message, media, kind) {
    const defaultMime = kind === "audio" ? "audio/ogg" : "video/mp4";
    let mime_type = (media.mimetype || defaultMime).split(";", 1)[0].trim().toLowerCase();
    if (mime_type === "audio/opus") mime_type = "audio/ogg";
    if (mime_type === "audio/mp3") mime_type = "audio/mpeg";
    if (!WA_CLIP_TYPES[kind].has(mime_type)) {
        return { error: kind === "audio"
            ? "Kirim voice note WhatsApp atau audio berformat OGG atau MP3."
            : "Pilih video berformat MP4, WebM, MOV, atau 3GP." };
    }
    const oversized = { error: "Ukuran " + kind + " terlalu besar. Maksimal 12 MB per pesan." };
    if (Number(media.fileLength) > MAX_WA_CLIP_BYTES) {
        return oversized;
    }

    const stream = await downloadMediaMessage(message, "stream", {});
    const chunks = [];
    let size = 0;
    for await (const chunk of stream) {
        size += chunk.length;
        if (size > MAX_WA_CLIP_BYTES) {
            return oversized;
        }
        chunks.push(chunk);
    }
    if (!size) {
        return { error: "File " + kind + " kosong." };
    }
    return { clip: { mime_type, data: Buffer.concat(chunks, size).toString("base64") } };
}


function writeQrPng(qrText, outPath) {
    const qr = new QRCode(-1, QRErrorCorrectLevel.L);
    qr.addData(qrText);
    qr.make();
    const count = qr.getModuleCount();
    const scale = 10;
    const border = 4;
    const size = (count + border * 2) * scale;

    const raw = Buffer.alloc((1 + size) * size);
    for (let y = 0; y < size; y++) {
        const rowStart = y * (1 + size);
        raw[rowStart] = 0;
        const modY = Math.floor(y / scale) - border;
        for (let x = 0; x < size; x++) {
            const modX = Math.floor(x / scale) - border;
            const dark =
                modX >= 0 && modX < count &&
                modY >= 0 && modY < count &&
                qr.isDark(modY, modX);
            raw[rowStart + 1 + x] = dark ? 0 : 255;
        }
    }

    function crc32(buf) {
        let c = 0xffffffff;
        for (let i = 0; i < buf.length; i++) {
            c ^= buf[i];
            for (let k = 0; k < 8; k++) {
                c = (c >>> 1) ^ (c & 1 ? 0xedb88320 : 0);
            }
        }
        return (c ^ 0xffffffff) >>> 0;
    }

    function chunk(type, data) {
        const len = Buffer.alloc(4);
        len.writeUInt32BE(data.length, 0);
        const typeBuf = Buffer.from(type, "ascii");
        const crcBuf = Buffer.alloc(4);
        crcBuf.writeUInt32BE(crc32(Buffer.concat([typeBuf, data])), 0);
        return Buffer.concat([len, typeBuf, data, crcBuf]);
    }

    const ihdr = Buffer.alloc(13);
    ihdr.writeUInt32BE(size, 0);
    ihdr.writeUInt32BE(size, 4);
    ihdr[8] = 8;
    ihdr[9] = 0;
    const idat = zlib.deflateSync(raw);

    const png = Buffer.concat([
        Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
        chunk("IHDR", ihdr),
        chunk("IDAT", idat),
        chunk("IEND", Buffer.alloc(0))
    ]);
    fs.writeFileSync(outPath, png);
}


// ==========================================
// START XENO
// ==========================================

const gate = require("./failover").createGate();
let ownerSend;
if (process.env.XC_RELAY_BIND) {
    require("./core_relay").start(() => Boolean(ownerSend) && gate.active(),
        (...args) => ownerSend(...args));
}
let reconnects = 0;
let retryTimer;
function reconnect() {
    if (retryTimer) return;
    const delay = Math.min(60000, 3000 * 2 ** Math.min(5, reconnects++));
    console.log("WhatsApp reconnect dalam", delay / 1000, "detik");
    retryTimer = setTimeout(() => {
        retryTimer = null;
        startXeno().catch(reconnect);
    }, delay);
}

async function startXeno() {

    // ==========================================
    // WAKTU XENO MULAI AKTIF
    // ==========================================

    const xenoStartTime =
        Math.floor(Date.now() / 1000);


    const { state, saveCreds } =
        await useMultiFileAuthState("./auth_info");

    let version = [2, 3000, 1058029178];
    try {
        const fetched = await fetchLatestBaileysVersion();
        if (fetched?.version) {
            version = fetched.version;
        }
    } catch (e) {
        console.log("Pakai versi WA default:", version.join("."));
    }

    const sock = makeWASocket({
        auth: state,
        version
    });
    let closed = false;
    const active = () => !closed && gate.active();
    const send = (...args) => {
        if (!active()) throw new Error("Standby");
        return sock.sendMessage(...args);
    };
    const quotedSearches = new Map();
    const calls = bridgeToken ? setupVoiceCalls(sock, (data, signal) =>
        sendToPython(data, { path: "/call-audio", signal }), EXCLUDED_CHATS, active
    ) : null;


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

                if (process.env.XENO_QR_PNG_PATH) {
                    try {
                        writeQrPng(qr, process.env.XENO_QR_PNG_PATH);
                        console.log("QR PNG saved:", process.env.XENO_QR_PNG_PATH);
                    } catch (qrErr) {
                        console.error("Gagal simpan QR PNG:", qrErr.message);
                    }
                }

            }


            // ==================================
            // BERHASIL TERHUBUNG
            // ==================================

            if (closed) return;
            if (connection === "open") {
                reconnects = 0;
                ownerSend = send;
                gate.online(sock.user?.id, (jid, body) => sock.sendMessage(jid, body));
                const lidMapping = sock.signalRepository?.lidMapping;
                if (familyNicknameConfig.phones.size && lidMapping?.getLIDsForPNs) {
                    const phoneJids = Array.from(familyNicknameConfig.phones, phone => phone + "@s.whatsapp.net");
                    void lidMapping.getLIDsForPNs(phoneJids).catch(() => {
                        console.warn("Pemetaan nomor WhatsApp untuk panggilan keluarga belum tersedia.");
                    });
                }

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
                closed = true;
                if (ownerSend === send) ownerSend = null;
                gate.offline();
                void calls?.destroy().catch(error => console.warn("Penutupan panggilan gagal:", error.name));

                const statusCode =
                    lastDisconnect?.error?.output?.statusCode;

                const shouldReconnect =
                    statusCode !== DisconnectReason.loggedOut;


                console.log(
                    "Koneksi WhatsApp terputus.",
                    statusCode ? `(code ${statusCode})` : ""
                );


                if (shouldReconnect) {

                    reconnect();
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

    sock.ev.on("messages.upsert", async ({ messages, type }) => {
        if (type !== "notify") {
            return;
        }

        for (const message of messages) {

            // ======================================
            // ABAIKAN PESAN KOSONG
            // ======================================

            if (!active() || !message?.message || !message.key?.remoteJid) {
                continue;
            }


            // ======================================
            // ABAIKAN PESAN DARI XENO SENDIRI
            // ======================================

            if (message.key.fromMe) {
                continue;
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

                continue;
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

                continue;
            }


            // ======================================
            // MENGAMBIL TEKS & GAMBAR PESAN
            // ======================================

            const content =
                unwrapMessageContent(message.message) || {};

            const imageMsg = content.imageMessage;
            const videoMsg = content.videoMessage || content.ptvMessage ||
                (content.documentMessage?.mimetype?.startsWith("video/") ? content.documentMessage : null);
            const audioMsg = content.audioMessage;

            const directText =
                content.conversation ||
                content.extendedTextMessage?.text ||
                imageMsg?.caption ||
                videoMsg?.caption ||
                "";

            const addressed = readAddressedMessage(
                from, content, directText, sock.user, state.creds.me
            );
            if (!addressed) {
                continue;
            }

            const { text, isGroup } = addressed;
            try {
                if (message.key.id && !await gate.claim(message.key.id)) continue;
                if (!isGroup && /^(?:(?:xen(?:o(?:verseai)?)?)[,\s]+)?status sistem[?.! ]*$/i.test(text.trim())) {
                    const status = await gate.status([from, message.key.remoteJidAlt]);
                    if (status && active()) await send(from, {text:status});
                    continue;
                }
            } catch {
                console.warn("Koordinator belum siap, pesan tidak diproses dua kali.");
                continue;
            }
            const images = [];

            if (imageMsg) {
                try {
                    const imgBuffer = await downloadMediaMessage(
                        message,
                        "buffer",
                        {}
                    );

                    if (imgBuffer.length > MAX_WA_IMAGE_BYTES) {
                        await send(from, {
                            text: "Ukuran gambar terlalu besar (maksimal 6 MB)."
                        });
                        continue;
                    }

                    images.push({
                        mime_type: imageMsg.mimetype || "image/jpeg",
                        data: imgBuffer.toString("base64")
                    });
                } catch (imgErr) {
                    console.error(
                        "Gagal mengunduh gambar WhatsApp:",
                        imgErr.message
                    );
                    await send(from, {
                        text: "Maaf, XenoverseAI gagal mengunduh gambar tersebut."
                    });
                    continue;
                }
            }


            const clipKind = videoMsg ? "video" : "audio";
            const clipMessage = videoMsg || audioMsg;
            let clip;
            if (clipMessage) {
                let result;
                try {
                    result = await downloadClipPayload(message, clipMessage, clipKind);
                } catch (error) {
                    console.error("Gagal mengunduh " + clipKind + " WhatsApp:", error.message);
                    result = { error: "Gagal mengunduh " + clipKind + ". Coba kirim ulang." };
                }
                if (result.error) {
                    await send(from, { text: result.error }, isGroup ? { quoted: message } : undefined);
                    continue;
                }
                clip = result.clip;
            }
            const hasMedia = images.length > 0 || Boolean(clip);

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

            if (images.length > 0) {
                console.log(
                    "Gambar:",
                    images[0].mime_type
                );
            }


            // ======================================
            // BUKAN PESAN TEKS ATAU GAMBAR
            // ======================================

            if (!isGroup && !text.trim() && !hasMedia) {

                console.log(
                    "Pesan tanpa teks atau lampiran, dilewati."
                );

                continue;
            }


            // ======================================
            // KIRIM KE PYTHON
            // ======================================

            try {
                if (isGroup && /^[\s,.;:!?-]*$/u.test(text) && !hasMedia) {
                    await send(from, { text: "Aku di sini. Ada yang bisa kubantu?" }, { quoted: message });
                    continue;
                }

                console.log(
                    "Mengirim pesan ke Python..."
                );


                const nickname = await familyNicknameAction(
                    text, message.key, familyNicknameConfig, sock.signalRepository?.lidMapping
                );
                const nicknameReply = nickname?.correction ||
                    (!nickname?.text && !hasMedia ? nickname?.greeting : null);
                if (nicknameReply) {
                    await send(from, { text: nicknameReply });
                    continue;
                }

                const payload = {
                    from: from,
                    wa_sender_alt: message.key.remoteJidAlt,
                    wa_topic_lookup: true,
                    wa_quoted_text: addressed.quotedText,
                    wa_previous_query: addressed.quotedId
                        ? quotedSearches.get(from + "/" + addressed.quotedId)
                        : undefined,
                    ...(isGroup ? {
                        wa_group_member: message.key.participant,
                        wa_group_member_alt: message.key.participantAlt,
                        wa_group_name: message.pushName,
                    } : {}),
                    text: nickname?.text ?? text
                };

                if (images.length > 0) {
                    payload.images = images;
                }
                if (clip) {
                    payload[clipKind] = clip;
                }

                let result = await sendToPython(payload);
                if (result.lookup_phone) {
                    let guestLid = null;
                    try {
                        const mapping = await sock.signalRepository?.lidMapping?.getLIDsForPNs?.([result.lookup_phone]);
                        guestLid = mapping?.[0]?.lid ?? null;
                    } catch {
                        // The backend gives the same no-activity response for an unavailable mapping.
                    }
                    result = await sendToPython({
                        ...payload,
                        wa_topic_lookup: false,
                        wa_topic_lid: guestLid
                    });
                }


                // ==================================
                // RESPONS PYTHON
                // ==================================

                console.log("Respons Python:", result.media?.kind || "text");


                // ==================================
                // BALAS KE WHATSAPP
                // ==================================

                if (result.reply) {
                    const options = isGroup ? { quoted: message } : undefined;
                    let sent;
                    const media = result.media;
                    if (media?.kind === "voice" && media.data) {
                        const bytes = Buffer.from(media.data, "base64");
                        try {
                            sent = await send(from, {
                                audio: bytes, mimetype: media.mime_type, ptt: true
                            }, options);
                        } catch (error) {
                            console.warn("Pengiriman media gagal:", error.name);
                        }
                    }
                    if (!sent) {
                        sent = await send(from, { text: result.reply }, options);
                    }
                    if (isGroup && result.search_query && sent?.key?.id) {
                        quotedSearches.set(from + "/" + sent.key.id, result.search_query);
                        if (quotedSearches.size > 200) {
                            quotedSearches.delete(quotedSearches.keys().next().value);
                        }
                    }


                    console.log("Balasan terkirim.");

                }

            } catch (error) {

                console.error(
                    "Gagal menghubungi Python:",
                    error.message
                );

            }

        }
    });

}


// ==========================================
// MENJALANKAN XENO
// ==========================================

startXeno().catch(reconnect);
