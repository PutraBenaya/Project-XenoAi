// Optional, single-device relay. Bind only to the configured private interface.
const fs = require("node:fs");
const crypto = require("node:crypto");
const http = require("node:http");
const path = require("node:path");

function relay(dir, active, send) {
    const pub = path.join(dir,"owner.der");
    const code = path.join(dir,"pair");
    const ledger = path.join(dir,"receipts.json");
    const load = () => fs.existsSync(ledger) ? JSON.parse(fs.readFileSync(ledger,"utf8")) : {};
    function save(ids) {
        fs.writeFileSync(ledger+".tmp",JSON.stringify(ids),{mode:0o600});
        fs.renameSync(ledger+".tmp",ledger);
    }
    function finish(id,status) {
        const ids=load();
        if (ids[id]) {
            ids[id].status=status;
            save(ids);
        }
        console.log("Core WhatsApp relay result",status);
        return status;
    }
    let last = 0;
    return async function handle(route, input) {
        if (route === "/pair") {
            if (fs.existsSync(pub) || !fs.existsSync(code)) return 403;
            if (!/^[a-f0-9]{32}$/.test(input.code) || typeof input.code !== "string" ||
                !crypto.timingSafeEqual(Buffer.from(input.code), Buffer.from(fs.readFileSync(code,"utf8").trim()))) return 403;
            const der = Buffer.from(input.key,"base64");
            const key = crypto.createPublicKey({key:der,format:"der",type:"spki"});
            if (key.asymmetricKeyType!=="ec" || key.asymmetricKeyDetails.namedCurve!=="prime256v1") return 400;
            fs.writeFileSync(pub,der,{mode:0o600,flag:"wx"});
            fs.unlinkSync(code);
            return 201;
        }
        // 128-bit random receipt acts as a capability. No phone or message is returned.
        if (route==="/receipt") {
            if (typeof input.id!=="string" || !/^[a-f0-9]{32}$/.test(input.id)) return 400;
            const row=load()[input.id];
            if (!row || typeof row!=="object" || Date.now()-row.at>86400000) return 404;
            return row.status===202 && Date.now()-row.at>60000 ? 502 : row.status;
        }
        if (!["/send","/submit"].includes(route) || !fs.existsSync(pub)) return 403;
        const raw = Buffer.from(input.payload,"base64");
        if (!crypto.verify("sha256",raw,{key:fs.readFileSync(pub),format:"der",type:"spki"},
            Buffer.from(input.signature,"base64"))) return 403;
        const {to,text,id,time} = JSON.parse(raw);
        const now = Date.now();
        if (typeof to!=="string" || !/^[1-9]\d{7,14}$/.test(to) ||
            typeof text!=="string" || !text.trim() || text.length>1000 ||
            typeof id!=="string" || !/^[a-f0-9]{32}$/.test(id) ||
            !Number.isSafeInteger(time) || Math.abs(now-time)>90000) return 400;
        const ids=load();
        if (ids[id]) return 409;
        if (!active()) return 503;
        const fingerprint=crypto.createHash("sha256").update(to+"\n"+text.trim()).digest("hex");
        for (const [k,row] of Object.entries(ids)) {
            const age=now-(row.at??row);
            if (age>86400000) delete ids[k];
            else if (row.fingerprint===fingerprint && age<60000) return 409;
        }
        if (now-last<5000) return 429;
        ids[id]={at:now,status:202,fingerprint};
        save(ids);
        last=now;
        const completion=Promise.resolve().then(()=>send(to+"@s.whatsapp.net",{
            text:"Benaya menitipkan pesan lewat XenoverseAI:\n\n"+text.trim()
        })).then(()=>finish(id,200),()=>finish(id,502)).catch(()=>502);
        // Older clients wait synchronously. New clients poll and never resend on timeout.
        return route==="/submit" ? 202 : completion;
    };
}

function start(active, send) {
    if (!process.env.XC_RELAY_BIND) return;
    const handle=relay(".xc-owner",active,send);
    const server=http.createServer({requestTimeout:10000,headersTimeout:5000},(req,res)=>{
        res.setHeader("Cache-Control","no-store");
        if (req.method==="GET" && req.url==="/health") {
            res.writeHead(active()?200:503); return res.end("XC1");
        }
        if (req.method!=="POST") {res.writeHead(405);return res.end();}
        req.setEncoding("utf8");
        let body="";
        req.on("error",()=>res.destroy());
        req.on("data",b=>{body+=b;if(body.length>16000)req.destroy();});
        req.on("end",async()=>{
            let status;
            try {status=await handle(req.url,JSON.parse(body));} catch {status=400;}
            res.setHeader("X-XC-Relay","113");
            res.writeHead(status);
            res.end();
        });
    });
    server.on("error",()=>console.warn("XC relay unavailable"));
    server.maxConnections=8;
    server.listen(18794,process.env.XC_RELAY_BIND);
}
module.exports={relay,start};
