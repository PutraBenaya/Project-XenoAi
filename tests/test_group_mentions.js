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

test("a reply to another member cannot be activated by mention metadata alone", () => {
    const contextInfo = {
        stanzaId: "previous-message",
        participant: "12025550124@s.whatsapp.net",
        mentionedJid: ["12025550123@s.whatsapp.net", "12025550124@s.whatsapp.net"],
        quotedMessage: { conversation: "Pesan sebelumnya" }
    };
    for (const text of ["Terima kasih", "Terima kasih @12025550124"]) {
        assert.equal(readAddressedMessage(group, extended(text, contextInfo), text, bot), null);
    }
});

test("a direct quoted reply to the bot works without a tag and supplies its quoted text", () => {
    const text = "really?";
    const content = extended(text, {
        stanzaId: "own-message",
        participant: "99999999999:5@lid",
        quotedMessage: { conversation: "Aliran energi dalam ekosistem dimulai dari matahari." }
    });
    assert.deepEqual(readAddressedMessage(group, content, text, bot), {
        text, isGroup: true, quotedId: "own-message",
        quotedText: "Aliran energi dalam ekosistem dimulai dari matahari."
    });

    content.extendedTextMessage.contextInfo.remoteJid = "20000123456@g.us";
    assert.equal(readAddressedMessage(group, content, text, bot), null);
});

test("a reply containing an explicit tag to the bot is processed", () => {
    const text = "@99999999999 boleh jelaskan lagi?";
    const content = extended(text, {
        stanzaId: "previous-message",
        participant: "12025550124@s.whatsapp.net",
        mentionedJid: ["99999999999@lid"],
        quotedMessage: { conversation: "Pesan sebelumnya" }
    });
    assert.deepEqual(readAddressedMessage(group, content, text, bot), {
        text: "boleh jelaskan lagi?", isGroup: true
    });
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

test("voice and video notes in groups are addressed when they reply to the bot", () => {
    for (const type of ["audioMessage", "ptvMessage"]) {
        const note = proto.Message.fromObject({ [type]: {} });
        assert.equal(readAddressedMessage(group, note, "", bot), null);

        const reply = proto.Message.fromObject({
            [type]: { contextInfo: {
                stanzaId: "own-message",
                participant: "99999999999@lid",
                quotedMessage: { conversation: "Apa pertanyaanmu?" }
            }}
        });
        assert.deepEqual(readAddressedMessage(group, reply, "", bot), {
            text: "", isGroup: true, quotedId: "own-message", quotedText: "Apa pertanyaanmu?"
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
