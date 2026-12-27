const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");

function seal(key, context, value) {
    const iv = crypto.randomBytes(12);
    const cipher = crypto.createCipheriv("aes-256-gcm", derive(key, context), iv);
    const bytes = cipher.update(JSON.stringify(value));
    return Buffer.concat([iv, bytes, cipher.final(), cipher.getAuthTag()]).toString("base64");
}
function derive(key, context) {
    return crypto.createHmac("sha256",key).update("xeno-v2/"+context).digest();
}
function open(key, context, packet) {
    const buf = Buffer.from(packet,"base64");
    const decipher = crypto.createDecipheriv("aes-256-gcm",derive(key,context),buf.subarray(0,12));
    decipher.setAuthTag(buf.subarray(-16));
    return JSON.parse(Buffer.concat([decipher.update(buf.subarray(12,-16)),decipher.final()]));
}
function atomic(file, data) {
    fs.writeFileSync(file+".tmp", data, {mode:0o600});
    fs.renameSync(file+".tmp", file);
}
function claims(file) {
    const seen = new Map(fs.existsSync(file) ? JSON.parse(fs.readFileSync(file)) : []);
    return id => {
        const now = Date.now();
        for (const [key, at] of seen) if (now-at>86400000) seen.delete(key);
        if (seen.has(id)) return false;
        seen.set(id,now);
        atomic(file,JSON.stringify([...seen]));
        return true;
    };
}
function digest(rows) {
    return crypto.createHash("sha256").update(JSON.stringify(Object.keys(rows).sort().map(k=>[k,rows[k]]))).digest("hex");
}
function makeReplica(env, dir=".") {
    const key = env.XENO_PAIR_KEY;
    const claim = claims(path.join(dir,".xeno-claims.json"));
    const backupDir = path.join(dir,".xeno-backups");
    let lastBackup="", lastSync=0;
    async function local(payload={}) {
        const res = await fetch("http://127.0.0.1:5000/replica",{
            method:"POST", signal:AbortSignal.timeout(2500),
            headers:{"Content-Type":"application/json","X-Xeno-Bridge-Token":env.XENO_WA_BRIDGE_TOKEN||""},
            body:JSON.stringify(payload)
        });
        if (!res.ok) throw Error("backend replica unavailable");
        return res.json();
    }
    async function snapshot() {
        const {rows} = await local();
        const day = new Date().toISOString().slice(0,10);
        if (lastBackup!==day) {
            fs.mkdirSync(backupDir,{recursive:true,mode:0o700});
            const file = path.join(backupDir,day+".enc");
            if (!fs.existsSync(file)) atomic(file,seal(key,"backup/"+day,rows));
            lastBackup=day;
            const files=fs.readdirSync(backupDir).filter(f=>/^\d{4}-\d\d-\d\d\.enc$/.test(f)).sort();
            for (const old of files.slice(0,-7)) fs.unlinkSync(path.join(backupDir,old));
        }
        return rows;
    }
    async function handle(payload) {
        if (payload.claim) return {ok:claim(payload.claim)};
        if (payload.same) {
            if (digest(await snapshot())!==payload.same) return {retry:true};
            lastSync=Date.now();
            return {same:payload.same};
        }
        await snapshot();
        const data=await local({rows:payload.rows});
        lastSync=Date.now();
        return data;
    }
    return {local, snapshot, handle, claim, synced(){lastSync=Date.now();}, info:()=>({lastBackup,lastSync})};
}
module.exports={digest,makeReplica,seal,open,claims};
