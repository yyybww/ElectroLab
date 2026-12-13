import test from "node:test";
import assert from "node:assert/strict";
import {addPart,addWire,blank,copy,History,normalize,parseDocument,pinMap,removeItem,rowsOf,setNode} from "../electrolab/ui/studio/graph.mjs";
import {route,snapPoint,splitWire,wireFlows} from "../electrolab/ui/studio/routing.mjs";
import {fromRows} from "../electrolab/ui/studio/presets.mjs";

const base=[
    {kind:"V",name:"V1",a:"A",b:"0",value:"12"},
    {kind:"R",name:"R1",a:"A",b:"B",value:"1000"},
    {kind:"R",name:"R2",a:"B",b:"0",value:"1500"},
    {kind:"R",name:"R3",a:"B",b:"0",value:"3000"},
];
const sample=()=>fromRows("串并联混合电路",base);

test("端点相邻或导线交叉均不会自动短接，两处接地共用节点 0",()=>{
    const d=blank();
    for (const x of [0,200]) addPart(d,"R",{x,y:0},90);
    for (const x of [0,200]) addPart(d,"G",{x,y:60});
    addWire(d,"p1.a","p2.b");
    addWire(d,"p2.a","p1.b");
    normalize(d);
    assert.notEqual(d.labels["p1.a"],d.labels["p2.a"]);
    assert.equal(d.labels["p1.a"],d.labels["p2.b"]);
    assert.equal(d.labels["p3.a"],"0");
    assert.equal(d.labels["p4.a"],"0");
    assert.notEqual(d.labels["p2.b"],"0");
});
test("断线使同名节点拆分，移除地后不再有隐式接地",()=>{
    const d=sample();
    const w=d.wires.find(w=>w.a==="p4.a" || w.b==="p4.a");
    removeItem(d,w.id);
    normalize(d);
    assert.notEqual(d.labels["p3.a"],d.labels["p4.a"]);
    removeItem(d,d.parts.find(p=>p.kind==="G").id);
    normalize(d);
    assert.ok(!Object.values(d.labels).includes("0"));
});
test("表格改线不移动原有元件，图表可往返",()=>{
    const d=sample(), old=copy(d.parts);
    assert.deepEqual(rowsOf(d),base);
    setNode(d,"p4.a","A");
    assert.equal(rowsOf(d)[3].a,"A");
    assert.equal(rowsOf(d)[2].a,"B");
    assert.deepEqual(d.parts,old);
    setNode(d,"p4.a","B");
    assert.deepEqual(rowsOf(d),base);
    assert.deepEqual(parseDocument(JSON.stringify(d)),d);
});
test("多端分支改单个端点保留原节点上其余的连接",()=>{
    const d=blank();
    for (const x of [0,200,400]) addPart(d,"R",{x,y:0});
    addWire(d,"p1.a","p2.a");
    addWire(d,"p2.a","p3.a");
    normalize(d);
    setNode(d,"p2.a","0");
    assert.equal(d.labels["p1.a"],d.labels["p3.a"]);
    assert.equal(d.labels["p2.a"],"0");
    assert.notEqual(d.labels["p3.a"],"0");
});
test("在导线上分支、移动、旋转后拓扑不变",()=>{
    const d=blank();
    addPart(d,"V",{x:0,y:0});
    addPart(d,"R",{x:200,y:0},90);
    const w=addWire(d,"p1.a","p2.a");
    const joint=splitWire(d,w.id,[{x:0,y:-60},{x:200,y:-60}],{x:100,y:-54});
    const r=addPart(d,"R",{x:100,y:-240});
    addWire(d,joint,r.id+".a");
    normalize(d);
    const rows=rowsOf(d);
    assert.equal(rows[0].a,rows[2].a);
    r.rot=270;
    r.x=440;
    assert.deepEqual(rowsOf(normalize(d)),rows);
    assert.equal(pinMap(d).get(r.id+".a").y,-180);
    assert.deepEqual(snapPoint({x:91,y:34},true),{x:100,y:40});
});
test("撤销和重做恢复元件与导线，分叉修改清空重做",()=>{
    const h=new History(sample());
    const edited=copy(h.doc);
    removeItem(edited,"p1");
    h.commit(edited);
    assert.ok(h.undo());
    assert.deepEqual(rowsOf(h.doc),base);
    assert.ok(h.redo());
    assert.deepEqual(h.doc,edited);
    h.undo();
    h.commit(blank());
    assert.equal(h.redo(),false);
});
test("路由端点、直角和电源供电时的导线电流符号",()=>{
    const d=sample(), pins=pinMap(d);
    const currents=wireFlows(d,pins,{V1:-.006,R1:.006,R2:.004,R3:.002});
    for (const w of d.wires) {
        const line=route(pins.get(w.a),pins.get(w.b),w.via,d.parts);
        line.slice(1).forEach((p,i)=>assert.ok(p.x===line[i].x || p.y===line[i].y));
        assert.ok(currents.has(w.id));
    }
    assert.equal(currents.get(d.wires.find(w=>w.a==="p1.a").id),.006);
});
test("未知版本、悬空端点、非有限坐标与重复编号不能导入",()=>{
    for (const change of [d=>d.version=3, d=>d.wires[0].a="p999.a", d=>d.parts[0].x=Infinity,
            d=>d.parts[1].id="p1", d=>d.parts[0].kind="未知"]) {
        const d=sample();
        change(d);
        assert.throws(()=>parseDocument(JSON.stringify(d)));
    }
    assert.throws(()=>parseDocument("{"));
});
