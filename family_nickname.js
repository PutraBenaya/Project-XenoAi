const NICKNAME = "(?:mama(?:h)?|mami|mam|ma(?:h)?|mim|mih|mom(?:my)?|mummy|bunda|bun|ibu|ummi|umi)";
const LEADING_NICKNAME = new RegExp(
    "^\\s*(?:(?:halo|hai|hei|hi|hey|selamat (?:pagi|siang|sore|malam))[\\s,.!]+)?(" +
        NICKNAME + ")(?=$|[\\s,.!?])",
    "iu"
);
const TRAILING_NICKNAME = new RegExp("[,;]\\s*(" + NICKNAME + ")[\\s.!?]*$", "iu");
const GREETING_NICKNAME = new RegExp(
    "^\\s*(?:apa kabar|terima kasih|makasih)\\s+(" + NICKNAME + ")[\\s.!?]*$",
    "iu"
);
const PHONE_JID = /^(\d{8,15})(?::\d+)?@s\.whatsapp\.net$/;
const LID_JID = /^\d+(?::\d+)?@lid$/;

function normalizePhone(value) {
    const digits = value.replace(/[+\s().-]/g, "");
    const phone = digits.startsWith("0") ? "62" + digits.slice(1) : digits;
    return /^\d{8,15}$/.test(phone) ? phone : null;
}

function readFamilyNicknameConfig(env) {
    const phones = new Set(
        (env.XENO_FAMILY_NICKNAME_NUMBERS || "").split(",").map(normalizePhone).filter(Boolean)
    );
    const correction = env.XENO_FAMILY_NICKNAME_CORRECTION?.trim().replace(/\bxeno(?:ai)?\b/gi, "XenoverseAI") ||
        "Aku XenoverseAI.";
    return { phones, correction };
}

function phoneFromJid(jid) {
    const match = PHONE_JID.exec(jid || "");
    return match ? normalizePhone(match[1]) : null;
}

async function familyNicknameAction(text, key, config, lidMapping) {
    if (!config.phones.size || !(phoneFromJid(key.remoteJid) || LID_JID.test(key.remoteJid))) {
        return null;
    }

    const leading = LEADING_NICKNAME.exec(text);
    const trailing = leading ? null : TRAILING_NICKNAME.exec(text) || GREETING_NICKNAME.exec(text);
    const match = leading || trailing;
    if (!match) return null;

    let phone = phoneFromJid(key.remoteJid) || phoneFromJid(key.remoteJidAlt);
    if (!phone && lidMapping) {
        try {
            phone = phoneFromJid(await lidMapping.getPNForLID(key.remoteJid));
        } catch {
            // An unresolved LID must not be treated as a trusted phone number.
        }
    }
    if (!config.phones.has(phone)) {
        return { correction: config.correction };
    }

    const alias = match[1];
    const displayAlias = alias[0].toUpperCase() + alias.slice(1).toLowerCase();
    const remainder = leading
        ? text.slice(leading[0].length).replace(/^[\s,.!?]+/, "").trim()
        : text.slice(0, trailing.index).trim();
    return {
        text: remainder,
        greeting: "Boleh kok panggil aku " + displayAlias + ". Aku XenoverseAI. Ada yang bisa kubantu?"
    };
}

module.exports = { familyNicknameAction, readFamilyNicknameConfig };
