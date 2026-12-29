// Optional, single-device relay. Bind only to the configured private interface.
const fs = require("node:fs");
const crypto = require("node:crypto");
const http = require("node:http");
const path = require("node:path");

function relay(dir, active, send) {
    const pub = path.join(dir,"owner.der");
    const code = path.join(dir,"pair");
    const ledger = path.join(dir,"receipts.json");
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
        if (route!=="/send" || !fs.existsSync(pub)) return 403;
        const raw = Buffer.from(input.payload,"base64");
        if (!crypto.verify("sha256",raw,{key:fs.readFileSync(pub),format:"der",type:"spki"},
            Buffer.from(input.signature,"base64"))) return 403;
        const {to,text,id,time} = JSON.parse(raw);
        const now = Date.now();
        if (typeof to!=="string" || !/^[1-9]\d{7,14}$/.test(to) ||
            typeof text!=="string" || !text.trim() || text.length>1000 ||
            typeof id!=="string" || !/^[a-f0-9]{32}$/.test(id) ||
            !Number.isSafeInteger(time) || Math.abs(now-time)>90000) return 400;
        const ids = fs.existsSync(ledger) ? JSON.parse(fs.readFileSync(ledger,"utf8")) : {};
        if (ids[id]) return 409;
        if (!active()) return 503;
        if (now-last<5000) return 429;
        for (const [k,t] of Object.entries(ids)) if (now-t>300000) delete ids[k];
        ids[id]=now;
        fs.writeFileSync(ledger+".tmp",JSON.stringify(ids),{mode:0o600});
        fs.renameSync(ledger+".tmp",ledger);
        last=now;
        try {
            await send(to+"@s.whatsapp.net",{text:"Benaya menitipkan pesan lewat XenoverseAI:\n\n"+text.trim()});
            return 200;
        } catch {return 502;}
    };
}

function start(active, send) {
    if (!process.env.XC_RELAY_BIND) return;
    const handle=relay(".xc-owner",active,send);
    const server=http.createServer({requestTimeout:10000,headersTimeout:5000},(req,res)=>{
        if (req.method==="GET" && req.url==="/health") {
            res.writeHead(active()?200:503); return res.end("XC1");
        }
        if (req.method!=="POST") {res.writeHead(405);return res.end();}
        let body="";
        req.on("error",()=>res.destroy());
        req.on("data",b=>{body+=b;if(body.length>16000)req.destroy();});
        req.on("end",async()=>{
            let status;
            try {status=await handle(req.url,JSON.parse(body));} catch {status=400;}
            res.writeHead(status);
            res.end();
        });
    });
    server.on("error",()=>console.warn("XC relay unavailable"));
    server.maxConnections=8;
    server.listen(18794,process.env.XC_RELAY_BIND);
}
module.exports={relay,start};
