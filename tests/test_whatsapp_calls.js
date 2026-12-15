const assert = require("node:assert/strict");
const { EventEmitter, once } = require("node:events");
const { spawnSync } = require("node:child_process");
const { PassThrough } = require("node:stream");
const { test } = require("node:test");
const { setupVoiceCalls } = require("../whatsapp_calls");

test("a private call receives a greeting, listens for an utterance, and plays a reply", {
    timeout: 10_000,
    skip: spawnSync("ffmpeg", ["-version"]).status !== 0,
}, async () => {
    const wav = spawnSync("ffmpeg", [
        "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=16000",
        "-t", "0.36", "-ac", "1", "-f", "wav", "pipe:1",
    ]).stdout.toString("base64");
    const heard = Buffer.alloc(960 * 2 * 5);
    for (let offset = 0; offset < heard.length; offset += 2) heard.writeInt16LE(900, offset);
    const requests = [];
    const manager = setupVoiceCalls({
        ev: new EventEmitter(), signalRepository: {}, setCallStanzaHandler() {},
    }, async input => {
        requests.push(input);
        return { audio: wav, reply: "Halo dari tes." };
    }, []);
    await manager.ready;

    const call = new EventEmitter();
    call.state = { status: "active" };
    call.hangup = async () => call.emit("test-hangup");
    let played = 0;
    call.subscribe = player => {
        const sink = { ready: () => true, writeFrame: () => played++ };
        player.subscribe(sink);
        return { unsubscribe: () => player.unsubscribe(sink) };
    };
    let listened = 0;
    call.receiver = {
        subscribe() {
            const stream = new PassThrough();
            if (++listened === 1) setImmediate(() => stream.write(heard));
            else setImmediate(() => stream.end());
            return stream;
        },
    };
    try {
        const completed = once(call, "test-hangup");
        manager.emit("incoming", { accept: async () => call });
        await completed;
        assert.equal(requests.length, 2);
        assert.equal(requests[0].greeting, true);
        assert.deepEqual(Buffer.from(requests[1].pcm, "base64"), heard);
        assert.ok(played > 6);
    } finally {
        await manager.destroy();
    }
});
