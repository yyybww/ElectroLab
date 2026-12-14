import {GRID,addPart,addWire,dist,isDevice,xy} from "./graph.mjs";

export const snapPoint = (p,enabled) => enabled
    ? {x:Math.round(p.x/GRID)*GRID, y:Math.round(p.y/GRID)*GRID}
    : {x:Math.round(p.x), y:Math.round(p.y)};

function simplify(points) {
    const out=[];
    for (const p of points) {
        const b=out.at(-1), a=out.at(-2);
        if (b && dist(p,b)<.001) continue;
        if (a && ((a.x===b.x && b.x===p.x && (p.y-b.y)*(b.y-a.y)>=0) ||
                  (a.y===b.y && b.y===p.y && (p.x-b.x)*(b.x-a.x)>=0))) out.pop();
        out.push(xy(p));
    }
    return out;
}

// 同一接点的几条线尽量从不同方向引出，否则重叠线段会掩盖真实分支。
function jointExit(pin,next) {
    if (pin.part?.kind==="J" && next)
        return pin.key+":"+Math.sign(next.x-pin.x)+","+Math.sign(next.y-pin.y);
}

// 在直线、两种直角、折返和外围路径中，优先选择不穿过元件、折点少的线路。
function segment(a,b,parts,exits) {
    const stub = p=>({x:p.x + (p.dx||0)*20, y:p.y + (p.dy||0)*20});
    const s=stub(a), t=stub(b);
    const horizontal = x=>[{x,y:s.y},{x,y:t.y}];
    const vertical = y=>[{x:s.x,y},{x:t.x,y}];
    const options = [
        [{x:t.x,y:s.y}],[{x:s.x,y:t.y}],
        horizontal((s.x+t.x)/2),vertical((s.y+t.y)/2),
        horizontal(Math.min(s.x,t.x)-80),horizontal(Math.max(s.x,t.x)+80),
        vertical(Math.min(s.y,t.y)-80),vertical(Math.max(s.y,t.y)+80)
    ];
    let best=Infinity, winner;
    for (const bends of options) {
        const path=simplify([a,s,...bends,t,b]);
        let cost=path.length*16;
        if (exits?.has(jointExit(a,path[1]))) cost+=800;
        if (exits?.has(jointExit(b,path.at(-2)))) cost+=800;
        for (let i=1;i<path.length;i++) {
            const p=path[i-1], q=path[i], r=path[i-2];
            cost+=dist(p,q);
            if (r && (q.x-p.x)*(p.x-r.x)+(q.y-p.y)*(p.y-r.y)<0) cost+=3000;
            for (const part of parts) {
                if (!isDevice(part)) continue;
                const vertical=part.rot%180!==0;
                const rx=vertical ? 28 : 55, ry=vertical ? 55 : 28;
                if (!vertical && Math.min(p.x,q.x)<part.x+68 && Math.max(p.x,q.x)>part.x-68 &&
                    Math.min(p.y,q.y)<part.y+48 && Math.max(p.y,q.y)>part.y-48 &&
                    p.y===q.y && p.y!==part.y) cost+=250;
                if (Math.min(p.x,q.x)<part.x+rx && Math.max(p.x,q.x)>part.x-rx &&
                    Math.min(p.y,q.y)<part.y+ry && Math.max(p.y,q.y)>part.y-ry)
                    cost+=5000;
            }
        }
        if (cost<best) { best=cost; winner=path; }
    }
    return winner;
}

export function route(a,b,via=[],parts=[],exits) {
    const anchors=[a,...via,b];
    const path=simplify(anchors.slice(1).flatMap((p,i)=>segment(anchors[i],p,parts,exits)));
    if (exits && path.length>1) {
        if (a.part?.kind==="J") exits.add(jointExit(a,path[1]));
        if (b.part?.kind==="J") exits.add(jointExit(b,path.at(-2)));
    }
    return path;
}
export const pathData = points => points.map((p,i)=>(i?"L":"M")+p.x+" "+p.y).join(" ");

export function project(point, path) {
    let best=Infinity, match;
    for (let i=1;i<path.length;i++) {
        const a=path[i-1], b=path[i];
        const within=(v,x,y)=>Math.min(Math.max(v,Math.min(x,y)),Math.max(x,y));
        const p={x:within(point.x,a.x,b.x),y:within(point.y,a.y,b.y)};
        if (dist(p,point)<best) { best=dist(p,point); match={...p,index:i}; }
    }
    return match;
}

// 点击现有导线内部时插入真实的三通接点，保留原折线路径。
export function splitWire(doc,id,path,point) {
    const wire=doc.wires.find(w=>w.id===id);
    if (!wire) throw Error("导线已更改，请重新选择端点。");
    const q=project(point,path);
    if (!q || dist(q,path[0])<10) return wire.a;
    if (dist(q,path.at(-1))<10) return wire.b;
    const key=addPart(doc,"J",q).id+".a";
    doc.wires=doc.wires.filter(w=>w!==wire);
    addWire(doc,wire.a,key,path.slice(1,q.index).filter(p=>dist(p,q)>.1));
    addWire(doc,key,wire.b,path.slice(q.index,-1).filter(p=>dist(p,q)>.1));
    return key;
}

// 从已知支路电流按 KCL 消去叶端，绝不为并行理想导线的环流猜测方向。
// 接地元件可吸收回流，因此不从接地端开始消元。
export function wireFlows(doc,pins,currents) {
    const links=new Map(), flow=new Map(), result=new Map();
    for (const [k,pin] of pins) {
        const i=isDevice(pin.part) ? currents[pin.part.name] : 0;
        flow.set(k,k.endsWith(".a")?i:-i);
        links.set(k,new Set());
    }
    for (const w of doc.wires) {
        links.get(w.a).add(w);
        links.get(w.b).add(w);
    }
    const queue=[...pins.keys()];
    while (queue.length) {
        const key=queue.pop(), edges=links.get(key);
        if (edges.size!==1 || pins.get(key).part.kind==="G") continue;
        const w=[...edges][0], other=key===w.a ? w.b:w.a;
        const outgoing=-flow.get(key);
        result.set(w.id,key===w.a?outgoing:-outgoing);
        flow.set(other,flow.get(other)-outgoing);
        edges.delete(w);
        links.get(other).delete(w);
        queue.push(other);
    }
    // 仅有一个接地点时它只是参考电位，其唯一引线中没有净电流。
    const grounds=doc.parts.filter(p=>p.kind==="G");
    if (grounds.length===1) {
        const key=grounds[0].id+".a";
        const wires=doc.wires.filter(w=>w.a===key || w.b===key);
        if (wires.length===1) result.set(wires[0].id,0);
    }
    return result;
}
