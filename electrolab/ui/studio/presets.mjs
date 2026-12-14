import {addPart,addWire,blank,dist,endpoints,normalize,pinMap} from "./graph.mjs";

// 布局提示只控制图形坐标。电路的连接关系来自 Python 提供的同一份元件表。
const bridge = {
    pos:[[0,0,90],[280,-80,90],[280,80,90],[560,-80,90],[560,80,90],[420,0]],
    joints:[["A",0,-180],["A",280,-180],["B",280,0],["C",560,0],["0",280,180]],
    ground:[280,220],
};
const layouts = {
    "串并联混合电路":{
        pos:[[0,0,90],[140,-120],[300,0,90],[540,0,90]],
        joints:[["A",0,-120],["B",300,-120],["0",300,120]], ground:[300,160],
    },
    "串联分压电路":{
        pos:[[0,0,90],[200,-120],[400,0,90]],
        joints:[["A",0,-120],["B",400,-120],["0",200,120]],ground:[200,160],
    },
    "并联分流电路":{
        pos:[[0,0,90],[260,0,90],[520,0,90]],
        joints:[["A",0,-120],["A",260,-120],["0",260,120]],ground:[260,160],
    },
    "非平衡电桥":bridge, "惠斯通电桥（平衡）":bridge,
    "双电源供电":{
        pos:[[0,0,90],[140,-120],[300,0,90],[460,-120,180],[600,0,90]],
        joints:[["A",0,-120],["B",300,-120],["C",600,-120],["0",300,120]],
        ground:[300,160],
    },
    "开路支路":{pos:[[0,0,90],[200,-100]],joints:[["A",0,-100]],ground:[0,120]},
    "故障 · 悬浮节点":{
        pos:[[0,0,90],[240,0,90],[480,0,90]],
        joints:[["A",0,-120],["A",240,-120],["0",240,120]],ground:[240,160],
    },
    "故障 · 电源短路":{
        pos:[[0,0,90],[300,0,90]],joints:[["0",0,-120],["0",180,-120],["0",180,120]],
        ground:[180,160],
    },
    "故障 · 电源冲突":{
        pos:[[0,0,90],[320,0,90]],joints:[["A",0,-120],["A",320,-120],["0",160,120]],
        ground:[160,160],
    },
};

layouts["RC 低通滤波"]=layouts["RL 高通滤波"]=layouts["串联分压电路"];
layouts["阻容感混联"]=layouts["串并联混合电路"];
layouts["纯电阻交流"]={pos:[[0,0,90],[360,0,90]],joints:[["A",0,-120],["0",180,120]],ground:[180,160]};
layouts["RLC 串联谐振"]={
    pos:[[0,0,90],[140,-120],[400,-120],[540,0,90]],
    joints:[["A",0,-120],["C",540,-120],["0",270,120]],ground:[270,160],
};
layouts["RLC 并联谐振"]={
    pos:[[0,0,90],[210,0,90],[420,0,90],[630,0,90]],
    joints:[["A",0,-120],["A",210,-120],["A",420,-120],["0",210,120],["0",420,120]],ground:[210,160],
};

export function fromRows(title,rows) {
    const doc = blank(title);
    if (rows.some(r=>r.kind==="AC")) Object.assign(doc,{version:3,mode:"ac",frequency:"1000"});
    const layout = Object.hasOwn(layouts, title) ? layouts[title] : {};
    const nets = new Map();
    function remember(k,node) {
        doc.labels[k]=node;
        if (!nets.has(node)) nets.set(node,[]);
        nets.get(node).push(k);
    }
    rows.forEach((row,i)=>{
        const [x,y,rot=0] = layout.pos?.[i] ?? [(i%5)*200, Math.floor(i/5)*260, 90];
        const p = addPart(doc,row.kind,{x,y},rot);
        if (p.kind==="AC") p.phase=String(row.phase??0);
        p.name=row.name;
        p.value=String(row.value);
        const [a,b]=endpoints(p);
        remember(a,row.a);
        remember(b,row.b);
    });
    for (const [node,x,y] of layout.joints || []) {
        if (nets.has(node)) remember(addPart(doc,"J",{x,y}).id+".a",node);
    }
    if (nets.has("0")) {
        const [x,y]=layout.ground || [0,140];
        remember(addPart(doc,"G",{x,y}).id+".a","0");
    }
    // 每个节点独立生成一棵短接线树，避免无意义的闭合导线。
    const pins=pinMap(doc);
    for (const keys of nets.values()) {
        const linked=[keys[0]], rest=new Set(keys.slice(1));
        while (rest.size) {
            let best=Infinity, start, end;
            for (const a of linked) for (const b of rest) {
                const u=pins.get(a), v=pins.get(b);
                // 优先以专用接点为分叉点，避免重复线段盖住端子。
                const length=dist(u,v) + (u.part.kind==="J" ? 0 : 1000)
                    + (v.part.kind==="J" ? 0 : 1000);
                if (length<best) { best=length; start=a; end=b; }
            }
            addWire(doc,start,end);
            linked.push(end);
            rest.delete(end);
        }
    }
    return normalize(doc);
}
