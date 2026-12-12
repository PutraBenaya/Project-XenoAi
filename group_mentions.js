const { isJidGroup, jidNormalizedUser } = require("@whiskeysockets/baileys");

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

    // Only inspect the current message's mention metadata, never a quoted message.
    const wasMentioned = Object.values(content).some(part => {
        const mentions = part?.contextInfo?.mentionedJid;
        return Array.isArray(mentions) && mentions.some(
            jid => typeof jid === "string" && ownJids.has(jidNormalizedUser(jid))
        );
    });
    if (!wasMentioned) {
        return null;
    }

    const ownUsers = new Set([...ownJids].map(jid => jid.split("@", 1)[0]));
    const caption = text || content.videoMessage?.caption || content.documentMessage?.caption || "";
    const addressedText = caption.replace(
        /(^|[^\w@])@(\d+)(?![\w@])/gu,
        (mention, prefix, user) => ownUsers.has(user) ? prefix : mention
    );

    // A reply can carry the bot's JID in metadata without a tag in its own text.
    if (addressedText === caption) {
        return null;
    }

    return { text: addressedText.trim(), isGroup: true };
}

module.exports = { readAddressedMessage };
