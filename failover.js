// A phone grants short, authenticated leases. No WhatsApp credentials cross devices.
const http = require("node:http");
const fs = require("node:fs");
const crypto = require("node:crypto");
const net = require("node:net");
const { performance } = require("node:perf_hooks");

const {digest,makeReplica,seal,open} = require("./replica");
const PORT = 18791;
const VM_MS = 18000, PHONE_MS = 35000;
const nonce = () => crypto.randomBytes(16).toString("hex");
const valid = value => /^[0-9a-f]{32}$/.test(value);
function sign(key, text) {
    return crypto.createHmac("sha256", key).update(text).digest("hex");
}
function verify(key, text, proof) {
    return typeof proof === "string" && /^[a-f0-9]{64}$/.test(proof) &&
        crypto.timingSafeEqual(Buffer.from(sign(key, text)), Buffer.from(proof));
}
function tailAddress(ip) {
    const host = ip.replace(/^::ffff:/, "");
    const [a,b] = host.split(".").map(Number);
    return net.isIPv4(host) && a === 100 && b >= 64 && b < 128;
}
function clock() { return {wall: Date.now(), mono: performance.now()}; }
function elapsed(start, end = clock()) {
    return Math.max(end.wall - start.wall, end.mono - start.mono);
}

class Lease {
    constructor(role, paired, persist, now = clock) {
        this.role = role;
        this.paired = paired;
        this.persist = persist;
        this.now = now;
        this.last = role === "phone" ? now() : null;
    }
    arm() {
        if (!this.paired) {
            this.persist();
            this.paired = true;
        }
    }
    grant(start) {
        this.arm();
        this.last = start;
    }
    active() {
        if (this.role === "solo") return true;
        if (this.role === "vm") return !this.paired || !!this.last && elapsed(this.last, this.now()) < VM_MS;
        // On restart always wait out any prior VM lease. Clock jumps cannot shorten this wait.
        return this.paired && this.now().mono - this.last.mono >= PHONE_MS;
    }
}

function coordinator(key, lease, account, allowed = ip => tailAddress(ip) || ip === "127.0.0.1", replica) {
    const challenges = new Map();
    return http.createServer({requestTimeout: 5000, headersTimeout: 5000, maxHeaderSize: 2048}, (req,res) => {
        res.setHeader("Connection","close");
        const reject = () => { res.writeHead(403); res.end(); };
        if (!allowed(req.socket.remoteAddress) || req.method !== "POST" || !account()) return reject();
        const id = req.headers["x-request"];
        const proof = req.headers["x-proof"];
        if (!valid(id)) return reject();
        const token = account() + "/" + id;
        if (req.url === "/hello" && verify(key,"hello/"+token,proof)) {
            const challenge = nonce();
            if (challenges.size >= 32) challenges.delete(challenges.keys().next().value);
            challenges.set(id,{challenge, at:clock()});
            return res.end(challenge + "." + sign(key,"ready/"+token+"/"+challenge));
        }
        const entry = challenges.get(id);
        if (replica && req.url==="/sync" && entry && elapsed(entry.at)<8000) {
            const context=token+"/"+entry.challenge;
            if (!verify(key,"sync/"+context,proof)) return reject();
            challenges.delete(id);
            let body="";
            req.setEncoding("utf8");
            req.on("error",()=>res.destroy());
            req.on("data",part=>{body+=part; if(body.length>8388608) req.destroy();});
            req.on("end",async()=>{
                try {
                    const result=await replica.handle(open(key,"push/"+context,body));
                    res.end(seal(key,"pull/"+context,result));
                } catch { res.writeHead(503); res.end(); }
            });
            return;
        }
        if (req.url !== "/lease" || !entry || elapsed(entry.at)>8000 ||
            !verify(key,"lease/"+token+"/"+entry.challenge,proof)) return reject();
        challenges.delete(id);
        lease.grant(clock());
        res.end(sign(key,"grant/"+token+"/"+entry.challenge));
    });
}

function post(host, port, path, id, proof, payload) {
    return new Promise((resolve,reject) => {
        const req = http.request({host,port,path,method:"POST",agent:false,
            headers:{"x-request":id,"x-proof":proof},signal:AbortSignal.timeout(3500)}, res=>{
            let body = "";
            res.on("error",reject);
            res.on("data",chunk=>{ body+=chunk; if(body.length>(payload?8388608:160)) res.destroy(new Error("oversized")); });
            res.on("end",()=>res.statusCode===200 ? resolve(body) : reject(new Error("pairing")));
        });
        req.on("error",reject);
        req.end(payload);
    });
}

async function renew(host, port, key, lease, account) {
    const start=clock(), id=nonce(), token=account+"/"+id;
    const [challenge, proof] = (await post(host,port,"/hello",id,sign(key,"hello/"+token))).split(".");
    if (!valid(challenge) || !verify(key,"ready/"+token+"/"+challenge,proof)) throw Error("wrong peer");
    // Persist fencing BEFORE the first grant. Reboots must never restore solo mode.
    lease.arm();
    const suffix=token+"/"+challenge;
    const grant=await post(host,port,"/lease",id,sign(key,"lease/"+suffix));
    if (!verify(key,"grant/"+suffix,grant)) throw Error("invalid grant");
    lease.grant(start);
}

async function exchange(host,port,key,account,data) {
    const id=nonce(), token=account+"/"+id;
    const [challenge,proof]=(await post(host,port,"/hello",id,sign(key,"hello/"+token))).split(".");
    const ctx=token+"/"+challenge;
    if (!valid(challenge) || !verify(key,"ready/"+ctx,proof)) throw Error("wrong peer");
    const response=await post(host,port,"/sync",id,sign(key,"sync/"+ctx),seal(key,"push/"+ctx,data));
    return open(key,"pull/"+ctx,response);
}

function createGate(env = process.env) {
    const role = env.XENO_ROLE || "solo";
    const key = env.XENO_PAIR_KEY || "";
    const host = env.XENO_PHONE_IP || "";
    const marker = ".xeno-paired";
    const paired = fs.existsSync(marker);
    if (!["solo","vm","phone"].includes(role) || (role==="solo" && paired) ||
        (role!=="solo" && !valid(key)) || (role==="vm" && !tailAddress(host))) {
        throw Error("Konfigurasi failover tidak valid");
    }
    const lease = new Lease(role,paired,()=>fs.writeFileSync(marker,role,{mode:0o600}));
    const replica=makeReplica(env);
    let upgraded=false, confirmed="";
    let account="", knownAccount="", healthy=false, busy=false, last="", errors=0;
    let notify, lastNotice = 0, previous = "";
    const alert = env.XENO_ALERT_JID || "";
    function report(state) {
        if (state === last) return;
        console.log("Xeno role",role,state);
        if (role==="phone" && lease.paired && ["active","standby"].includes(state)) {
            if (previous && state!==previous && notify && /^\d{8,15}@s\.whatsapp\.net$/.test(alert)
                && Date.now()-lastNotice>5000) {
                lastNotice=Date.now();
                void notify(alert,{text:state==="active" ?
                    "XenoverseAI: koneksi VM terhenti, Termux mengambil alih." :
                    "XenoverseAI: VM kembali aktif, Termux siaga."}).catch(()=>console.warn("Notifikasi gagal"));
            }
            previous=state;
        }
        last=state;
    }
    if (role==="phone") {
        const server=coordinator(key,lease,()=>knownAccount,undefined,replica);
        server.maxConnections=12;
        server.listen(PORT,"0.0.0.0");
    }
    let lastHealth=clock();
    const active=()=>!!account && healthy && elapsed(lastHealth)<20000 && lease.active();
    async function tick() {
        if (busy || !account) return;
        busy=true;
        try {
            const result=await fetch("http://127.0.0.1:5000/healthz",{signal:AbortSignal.timeout(3000)});
            const data=await result.json();
            healthy=result.ok && data.service==="xeno";
            if (!healthy) throw Error("backend");
            lastHealth=clock();
            errors=0;
            if (role==="phone") await replica.snapshot().catch(()=>{});
            if (role==="vm") {
                try {
                    const rows=await replica.snapshot();
                    const hash=digest(rows);
                    const send=data=>exchange(host,PORT,key,account,data);
                    let response=confirmed===hash ? await send({same:hash}) : await send({rows});
                    if (response.retry) response=await send({rows});
                    if (response.same===hash) replica.synced();
                    else {
                        await replica.handle(response);
                        confirmed=digest(response.rows);
                    }
                    if (!upgraded) console.log("Xeno memory sync ready");
                    upgraded=true;
                } catch { /* older phones still support the lease protocol */ }
                try { await renew(host,PORT,key,lease,account); }
                catch { /* only a signed lease can extend the deadline */ }
            }
        } catch {
            if (++errors>=2) healthy=false;
        } finally {
            busy=false;
            const state=!healthy ? "backend unavailable" : active() ? "active" : lease.paired ? "standby" : "pairing";
            report(state);
        }
    }
    setInterval(tick,5000).unref();
    return {active,
    async claim(id) {
        const hash=crypto.createHash("sha256").update(account+"/"+id).digest("hex");
        if (role==="vm" && upgraded) {
            const result=await exchange(host,PORT,key,account,{claim:hash});
            return result.ok && active();
        }
        return replica.claim(hash) && active();
    },
    async status(owner) {
        const data=await replica.local({owner});
        if (!data.owner) return null;
        const {lastSync,lastBackup}=replica.info();
        const age=lastSync ? Math.floor((Date.now()-lastSync)/1000) : null;
        return ["XenoverseAI V"+data.version,"Aktif: "+({vm:"VM Ubuntu",phone:"Termux",solo:"Mandiri"})[role],
            "WhatsApp: tersambung","Provider utama: "+data.provider,
            "AI cadangan: "+(data.fallback?"Groq dikonfigurasi":"tidak aktif"),
            role==="vm"?"Termux: "+(lease.paired?"koordinator terhubung":"belum dipasangkan"):
                role==="phone"?"VM: izin tidak aktif":"Mode mandiri",
            "Sinkronisasi: "+(age===null?"belum terverifikasi":age+" detik lalu"),
            "Backup lokal (UTC): "+(lastBackup||"belum tersedia"),
            "Uptime bridge: "+Math.floor(process.uptime()/60)+" menit",
            "Backend: "+(active()?"sehat":"periksa")].join("\n");
    }, online(jid, sendAlert) {
        notify=sendAlert;
        account=String(jid||"").split(/[:@]/)[0];
        knownAccount=account;
        lastHealth=clock();
        if (role==="solo" || role==="vm" && !lease.paired) healthy=true;
        void tick();
    }, offline(){account=""; healthy=false; notify=null;}};
}
module.exports={exchange,Lease,coordinator,renew,createGate,tailAddress};
