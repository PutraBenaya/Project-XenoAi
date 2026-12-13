const { isJidGroup, jidNormalizedUser, normalizeMessageContent } = require("@whiskeysockets/baileys");

function readAddressedMessage(chatJid, content, text, ...accounts) {
    if (!isJidGroup(chatJid)) {
        return { text, isGroup: false };
    }

    const ownJids = new Set(
        accounts.flatMap(account => [account?.id, account?.lid, account?.phoneNumber])
            .filter(jid => typeof jid === "string")
            .map(jidNormalizedUser)
            .filter(Boolean)
    );

    const contexts = Object.values(content).flatMap(part => part?.contextInfo ? [part.contextInfo] : []);
    const replyToBot = contexts.find(context =>
        context.stanzaId && context.quotedMessage &&
        (!context.remoteJid || context.remoteJid === chatJid) &&
        ownJids.has(jidNormalizedUser(context.participant))
    );
    // Only inspect the current message's mentions. A quote is separate from a tag.
    const wasMentioned = contexts.some(context => {
        const mentions = context.mentionedJid;
        return Array.isArray(mentions) && mentions.some(
            jid => typeof jid === "string" && ownJids.has(jidNormalizedUser(jid))
        );
    });
    const ownUsers = new Set([...ownJids].map(jid => jid.split("@", 1)[0]));
    const caption = text || content.videoMessage?.caption || content.documentMessage?.caption || "";
    const addressedText = wasMentioned
        ? caption.replace(/(^|[^\w@])@(\d+)(?![\w@])/gu,
            (mention, prefix, user) => ownUsers.has(user) ? prefix : mention)
        : caption;
    if (!replyToBot && addressedText === caption) {
        return null;
    }

    const quote = normalizeMessageContent(replyToBot?.quotedMessage);
    const quotedText = (
        quote?.conversation || quote?.extendedTextMessage?.text ||
        quote?.imageMessage?.caption || quote?.videoMessage?.caption || quote?.ptvMessage?.caption ||
        quote?.documentMessage?.caption || ""
    ).trim().slice(0, 4000);

    return {
        text: addressedText.trim(),
        isGroup: true,
        ...(replyToBot ? { quotedId: replyToBot.stanzaId } : {}),
        ...(quotedText ? { quotedText } : {}),
    };
}

module.exports = { readAddressedMessage };
