const assert = require("node:assert/strict");
const { test } = require("node:test");
const { familyNicknameAction, readFamilyNicknameConfig } = require("../family_nickname");

const config = readFamilyNicknameConfig({
    XENO_FAMILY_NICKNAME_NUMBERS: "+1 (202) 555-0123, +62 811 0000 0000, bad",
    XENO_FAMILY_NICKNAME_CORRECTION: "Aku XenoAI. Ini keterangan keluarga dari konfigurasi."
});

test("updates the old name in configured greetings", () => {
    assert.equal(config.correction, "Aku XenoverseAI. Ini keterangan keluarga dari konfigurasi.");
});

test("accepts a standalone nickname from a listed phone", async () => {
    const result = await familyNicknameAction("Halo, Mami!", {
        remoteJid: "12025550123:5@s.whatsapp.net"
    }, config);

    assert.equal(result.text, "");
    assert.match(result.greeting, /panggil aku Mami\. Aku XenoverseAI/);
});

test("keeps the request after an accepted nickname and resolves alternate phone JIDs", async () => {
    const result = await familyNicknameAction("Mamah, tolong jelaskan ini.", {
        remoteJid: "99999999999@lid",
        remoteJidAlt: "6281100000000@s.whatsapp.net"
    }, config);

    assert.equal(result.text, "tolong jelaskan ini.");
});

test("accepts a terminal nickname and uses the persisted phone mapping for LIDs", async () => {
    const result = await familyNicknameAction("Tolong jelaskan, Mama.", {
        remoteJid: "99999999999@lid"
    }, config, {
        getPNForLID: async () => "12025550123@s.whatsapp.net"
    });

    assert.equal(result.text, "Tolong jelaskan");
});

test("corrects an unlisted phone and never considers numeric LID digits a phone number", async () => {
    for (const remoteJid of ["12025550124@s.whatsapp.net", "12025550123@lid"]) {
        const result = await familyNicknameAction("Mama, tolong bantu.", { remoteJid }, config);
        assert.deepEqual(result, { correction: config.correction });
    }
});

test("leaves group chats, indirect references and disabled configuration alone", async () => {
    const direct = { remoteJid: "12025550124@s.whatsapp.net" };
    assert.equal(await familyNicknameAction("Aku kangen mama.", direct, config), null);
    assert.equal(await familyNicknameAction("Halo Mama", {
        remoteJid: "123456789@g.us",
        participant: "12025550123@s.whatsapp.net"
    }, config), null);
    assert.equal(await familyNicknameAction("Mama", direct, readFamilyNicknameConfig({})), null);
});
