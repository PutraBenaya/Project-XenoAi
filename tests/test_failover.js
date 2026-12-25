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
