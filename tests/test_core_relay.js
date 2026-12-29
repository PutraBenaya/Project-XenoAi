const {test}=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs"), crypto=require("node:crypto");
const {relay}=require("../core_relay");
test("pair once, verify signature, expiry, direct recipient and durable replay guard",async()=>{
 const dir=fs.mkdtempSync(require("node:path").join(require("node:os").tmpdir(),"xc-"));
 const code="c".repeat(32);
 fs.writeFileSync(dir+"/pair",code);
 const {privateKey,publicKey}=crypto.generateKeyPairSync("ec",{namedCurve:"prime256v1"});
 const key=publicKey.export({format:"der",type:"spki"}).toString("base64");
 const sent=[];
 let online=false;
 const handler=()=>relay(dir,()=>online,(...args)=>sent.push(args));
 const handle=handler();
 assert.equal(await handle("/pair",{code:"d".repeat(32),key}),403);
 assert.equal(await handle("/pair",{code,key}),201);
 assert.equal(await handle("/pair",{code,key}),403);
 function packet(extra={}) {
   const bytes=Buffer.from(JSON.stringify({to:"628000000000",text:"test",id:"a".repeat(32),time:Date.now(),...extra}));
   return {payload:bytes.toString("base64"),signature:crypto.sign("sha256",bytes,privateKey).toString("base64")};
 }
 const p=packet();
 assert.equal(await handle("/send",p),503);
 online=true;
 assert.equal(await handle("/send",{...p,signature:"AAAA"}),403);
 assert.equal(await handle("/send",packet({time:1})),400);
 assert.equal(await handle("/send",packet({to:"group@g.us"})),400);
 assert.equal(await handle("/send",p),200);
 assert.equal(await handler()("/send",p),409);
 assert.equal(sent.length,1);
 assert.match(sent[0][1].text,/Benaya menitipkan/);
});
