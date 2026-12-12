const assert = require("node:assert/strict");
const { test } = require("node:test");
const { proto } = require("@whiskeysockets/baileys");
const { readAddressedMessage } = require("../group_mentions");

const group = "10000123456@g.us";
const bot = { id: "12025550123:4@s.whatsapp.net", lid: "99999999999:4@lid" };
const extended = (text, contextInfo) => proto.Message.fromObject({
    extendedTextMessage: { text, contextInfo }
});

test("direct chats keep their original text without a WhatsApp mention", () => {
    const direct = "12025550124@s.whatsapp.net";
    assert.deepEqual(readAddressedMessage(direct, { conversation: "Halo" }, "Halo", bot), {
        text: "Halo", isGroup: false
    });
});

test("plain names, typed numbers and tags to someone else do not activate group replies", () => {
    const text = "Halo Xeno dan @12025550123";
    assert.equal(readAddressedMessage(group, { conversation: text }, text, bot), null);
    assert.equal(readAddressedMessage(
        group, extended(text, { mentionedJid: ["12025550124@s.whatsapp.net"] }), text, bot
    ), null);
    assert.equal(readAddressedMessage(
        group, extended(text, { mentionedJid: ["12025550123@lid"] }), text, bot
    ), null);
});

test("a quoted message with its own mention does not activate a reply", () => {
    const text = "Terima kasih";
    const content = extended(text, {
        participant: "12025550123@s.whatsapp.net",
        quotedMessage: extended("Halo @12025550123", {
            mentionedJid: ["12025550123@s.whatsapp.net"]
        })
    });
    assert.equal(readAddressedMessage(group, content, text, bot), null);
});

test("a real tag can match the bot's phone or LID without its device suffix", () => {
    for (const [id, user] of [
        ["12025550123@s.whatsapp.net", "12025550123"],
        ["99999999999:7@lid", "99999999999"]
    ]) {
        const text = "@"+ user + " jelaskan ini";
        assert.deepEqual(readAddressedMessage(group, extended(text, { mentionedJid: [id] }), text, bot), {
            text: "jelaskan ini", isGroup: true
        });
    }
});

test("a bare tag or a media caption can address the bot", () => {
    const contextInfo = { mentionedJid: ["99999999999@lid"] };
    assert.deepEqual(readAddressedMessage(group, extended("@99999999999", contextInfo), "@99999999999", bot), {
        text: "", isGroup: true
    });
    const caption = "@99999999999 lihat ini";
    const media = proto.Message.fromObject({ videoMessage: { caption, contextInfo } });
    assert.deepEqual(readAddressedMessage(group, media, "", bot), {
        text: "lihat ini", isGroup: true
    });
});
