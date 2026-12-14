import test from "node:test";
import assert from "node:assert/strict";
import {mountTransformer,txDiagram,txPlots} from "../electrolab/ui/studio/transformer.mjs";

test("变压器回路区分开路、低压短路和带载，理想模式隐藏励磁支路",()=>{
    const d={a:10,point:{u1:230,u2:23}};
    const draw=(mode,model="real")=>txDiagram({mode,model},d);
    assert.match(draw("open"),/开路/);
    assert.match(draw("short"),/短接/);
    assert.match(draw("load"),/ZL/);
    assert.match(draw("load"),/jXm/);
    assert.doesNotMatch(draw("ratio","ideal"),/jXm|Rc|R₁/);
});

test("恒值曲线和无定义效率不产生无效 SVG 坐标",()=>{
    const point={x:100,u2:23,i2:1,p2:23,eta:100};
    const samples=[{x:0,u2:23,i2:0,p2:0,eta:null},point];
    const html=txPlots("load",{samples,point,axis:"导纳"});
    assert.doesNotMatch(html,/NaN|Infinity|undefined/);
    assert.match(html,/无定义/);
    assert.equal(html.match(/<polyline/g).length,3);
});

test("晚到的实验错误不可覆盖新输入，切回画布清除请求",async()=>{
    const elements=new Map(), requests=[];
    const get=id=>{
        if (!elements.has(id)) elements.set(id,{children:[],setAttribute(){},replaceChildren(){}});
        return elements.get(id);
    };
    get("#tx-lab").hidden=true;
    const noop=()=>{};
    const lab=mountTransformer({classList:{add:noop,remove:noop}},get,(_,p)=>requests.push(p),
        noop,noop,()=>false);
    get("#tx").onclick();
    await new Promise(resolve=>setTimeout(resolve,5));
    get("#tx-reset").onclick();
    await new Promise(resolve=>setTimeout(resolve,5));
    lab.receive({...requests[0],error:"过期"});
    assert.doesNotMatch(get("#tx-output").innerHTML,/过期/);
    lab.receive({...requests[1],error:"最新"});
    assert.match(get("#tx-output").innerHTML,/最新/);
    lab.close();
    assert.equal(requests.at(-1),null);
    assert.equal(lab.active(),false);
});
