const assert = require("node:assert/strict");
const test = require("node:test");
const {once} = require("node:events");
const {Lease,coordinator,renew,tailAddress} = require("../failover");

test("VM expires before takeover, restarts fenced, failback stops phone",()=>{
    let t=0;
    const now=()=>({mono:t,wall:t});
    const vm=new Lease("vm",false,()=>{},now);
    const phone=new Lease("phone",false,()=>{},now);
    assert.ok(vm.active() && !phone.active());
    vm.arm();
    assert.ok(!vm.active());
    phone.grant(now()); vm.grant(now());
    assert.ok(vm.active() && !phone.active());
    t=19000;
    assert.ok(!vm.active() && !phone.active());
    t=35001;
    assert.ok(!vm.active() && phone.active());
    assert.ok(!new Lease("vm",true,()=>{},now).active());
    assert.ok(!new Lease("phone",true,()=>{},now).active());
    phone.grant(now()); vm.grant(now());
    assert.ok(vm.active() && !phone.active());
});

test("authenticated HTTP exchange rejects other accounts and wrong keys", async t=>{
    const key="a".repeat(32);
    const phone=new Lease("phone",false,()=>{});
    const vm=new Lease("vm",false,()=>{});
    const server=coordinator(key,phone,()=>"12345",ip=>ip==="127.0.0.1");
    server.listen(0,"127.0.0.1");
    await once(server,"listening");
    t.after(()=>server.close());
    const send=(secret,id)=>renew("127.0.0.1",server.address().port,secret,vm,id);
    await assert.rejects(send(key,"12346"));
    await assert.rejects(send("b".repeat(32),"12345"));
    assert.ok(!vm.paired && !phone.paired);
    await send(key,"12345");
    assert.ok(vm.paired && phone.paired && vm.active() && !phone.active());
    assert.ok(tailAddress("100.64.1.2") && !tailAddress("192.168.1.2"));
});

test("encrypted exchange, persistent duplicate suppression and tamper rejection", async t=>{
    const {exchange}=require("../failover");
    const {claims,seal,open}=require("../replica");
    const fs=require("node:fs"), path=require("node:path");
    const file=path.join(fs.mkdtempSync(path.join(require("node:os").tmpdir(),"xeno-")),"ids");
    const key="f".repeat(32), accept=claims(file);
    const server=coordinator(key,new Lease("phone",true,()=>{}),()=>"123",()=>true,
        {handle:async data=>data.claim?{ok:accept(data.claim)}:data});
    server.listen(0,"127.0.0.1");
    await once(server,"listening");
    t.after(()=>server.close());
    const send=data=>exchange("127.0.0.1",server.address().port,key,"123",data);
    const rows={topic:"x".repeat(3000)};
    assert.deepEqual(await send({rows}),{rows});
    assert.deepEqual(await send({claim:"one"}),{ok:true});
    assert.equal(claims(file)("one"),false);
    assert.equal((await send({claim:"one"})).ok,false);
    const backup=seal(key,"backup",rows);
    assert.deepEqual(open(key,"backup",backup),rows);
    assert.throws(()=>open(key,"other",backup));
    assert.throws(()=>open(key,"backup",backup.slice(4)));
});

test("daily backup restores and unchanged peers skip transfer",async t=>{
    const {makeReplica,digest,open}=require("../replica");
    const fs=require("node:fs"), path=require("node:path");
    const dir=fs.mkdtempSync(path.join(require("node:os").tmpdir(),"xeno-backup-"));
    const key="e".repeat(32), rows={topic:[1,"phone","test"]};
    const store=makeReplica({XENO_PAIR_KEY:key},dir);
    t.mock.method(global,"fetch",async()=>({ok:true,json:async()=>({rows})}));
    await store.snapshot();
    await store.snapshot();
    const files=fs.readdirSync(path.join(dir,".xeno-backups"));
    assert.equal(files.length,1);
    assert.deepEqual(open(key,"backup/"+files[0].slice(0,10),fs.readFileSync(path.join(dir,".xeno-backups",files[0]),"utf8")),rows);
    assert.deepEqual(await store.handle({same:digest(rows)}),{same:digest(rows)});
    assert.deepEqual(await store.handle({same:"outdated"}),{retry:true});
});
