const { once } = require("node:events");
const { Readable } = require("node:stream");
const {
    AudioPlayerStatus, CallStatus, createAudioPlayer, createAudioResource, createCallManager, entersState
} = require("baileys-voip");

const MAX_TURN_BYTES = 16_000 * 2 * 12;
const MIN_TURN_BYTES = 16_000 * 2 / 5;
let callInProgress = false;
let greetingAudio;

function containsSpeech(chunk) {
    let squared = 0;
    const samples = Math.floor(chunk.length / 2);
    for (let i = 0; i < samples; i++) {
        const sample = chunk.readInt16LE(i * 2);
        squared += sample * sample;
    }
    return samples > 0 && squared / samples > 250 ** 2;
}

function readTurn(call, signal) {
    if (signal.aborted) return Promise.resolve(null);

    return new Promise((resolve, reject) => {
        const stream = call.receiver.subscribe();
        const chunks = [];
        let size = 0;
        let silence;
        const idle = setTimeout(() => finish(null), 30_000);

        function finish(error, audio = null) {
            clearTimeout(idle);
            clearTimeout(silence);
            signal.removeEventListener("abort", stop);
            stream.destroy();
            if (error) reject(error);
            else resolve(audio);
        }

        function stop() {
            finish(null);
        }

        function finishSpeech() {
            if (size >= MIN_TURN_BYTES) {
                finish(null, Buffer.concat(chunks, size));
            } else {
                chunks.length = 0;
                size = 0;
            }
        }

        stream.on("data", chunk => {
            const voiced = containsSpeech(chunk);
            if (!voiced && size === 0) return;
            if (voiced) {
                clearTimeout(silence);
                silence = setTimeout(finishSpeech, 800);
            }
            const frame = chunk.subarray(0, MAX_TURN_BYTES - size);
            chunks.push(frame);
            size += frame.length;
            if (size >= MAX_TURN_BYTES) finishSpeech();
        });
        stream.once("end", stop);
        stream.once("error", error => finish(error));
        signal.addEventListener("abort", stop, { once: true });
    });
}

async function playWav(player, encoded, signal) {
    const wav = Buffer.from(encoded || "", "base64");
    if (wav.toString("ascii", 0, 4) !== "RIFF") throw new Error("Invalid call audio");
    const resource = createAudioResource(Readable.from([wav]));
    const timeout = AbortSignal.any([signal, AbortSignal.timeout(30_000)]);
    try {
        player.play(resource);
        if (player.state.status !== AudioPlayerStatus.Idle) {
            await once(player, AudioPlayerStatus.Idle, { signal: timeout });
        }
        if (resource.error || !resource.playbackDuration) throw new Error("Call audio failed");
    } finally {
        player.stop();
    }
}

async function talk(call, requestAudio) {
    const controller = new AbortController();
    const end = () => controller.abort();
    call.once(CallStatus.Ended, end);
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(5 * 60_000)]);
    const player = createAudioPlayer({ behaviors: { noSubscriber: "stop" } });
    const subscription = call.subscribe(player);
    const history = [];
    const ask = payload => requestAudio(payload, AbortSignal.any([signal, AbortSignal.timeout(35_000)]));

    try {
        if (!greetingAudio) {
            const greeting = await ask({ greeting: true });
            await playWav(player, greeting.audio, signal);
            greetingAudio = greeting.audio;
        } else {
            await playWav(player, greetingAudio, signal);
        }
        for (let turn = 0; turn < 20 && !signal.aborted; turn++) {
            const pcm = await readTurn(call, signal);
            if (!pcm || signal.aborted) return;
            const result = await ask({ pcm: pcm.toString("base64"), history: history.slice(-3) });
            if (signal.aborted) return;
            await playWav(player, result.audio, signal);
            if (typeof result.reply === "string") history.push(result.reply);
        }
    } finally {
        player.stop();
        subscription.unsubscribe();
        call.off(CallStatus.Ended, end);
    }
}

function setupVoiceCalls(socket, requestAudio, excludedChats, active = () => true) {
    const manager = createCallManager(socket);
    manager.on("error", error => console.warn("Gangguan panggilan WhatsApp:", error.name));
    manager.on("incoming", async offer => {
        if (!active() || offer.isGroup || offer.isVideo || callInProgress ||
            excludedChats.includes(offer.caller) || excludedChats.includes(offer.callerPn)) return;

        callInProgress = true;
        let call;
        try {
            call = await offer.accept();
            await entersState(call, CallStatus.Active, 25_000);
            console.log("Panggilan suara XenoAI tersambung.");
            await talk(call, requestAudio);
        } catch (error) {
            if (error.name !== "AbortError") console.warn("Panggilan suara XenoAI terganggu:", error.name);
        } finally {
            try {
                if (call && call.status !== CallStatus.Ended) await call.hangup();
            } catch (error) {
                console.warn("Panggilan suara XenoAI gagal diakhiri:", error.name);
            } finally {
                callInProgress = false;
            }
        }
    });
    return manager;
}

module.exports = { setupVoiceCalls };
