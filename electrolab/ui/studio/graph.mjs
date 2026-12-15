// 持久数据只记录元件、端点连线、拐点和节点名。位置相同不意味着导通。
export const GRID = 20;
export const copy = value => JSON.parse(JSON.stringify(value));
export const isDevice = p => ["R","V","AC","C","L"].includes(p.kind);
export const endpoints = p => isDevice(p) ? [p.id + ".a", p.id + ".b"] : [p.id + ".a"];
export const xy = p => ({x:p.x, y:p.y});
export const dist = (a, b) => Math.hypot(a.x-b.x, a.y-b.y);
export function blank(title="未命名电路") {
    return {format:"ElectroLab", version:2, title, parts:[], wires:[], labels:{}};
}
export function uid(items, prefix) {
    const taken = new Set(items.map(p => p.id));
    let i = 1;
    while (taken.has(prefix+i)) i++;
    return prefix+i;
}
export function pinMap(doc) {
    const pins = new Map();
    const directions = [[1,0],[0,1],[-1,0],[0,-1]];
    for (const p of doc.parts) {
        const [dx, dy] = directions[p.rot / 90];
        endpoints(p).forEach((key, i) => {
            const side = i === 0 ? -1 : 1;
            const r = isDevice(p) ? side * 60 : 0;
            pins.set(key, {
                x:p.x + r*dx, y:p.y + r*dy, key, part:p,
                dx:isDevice(p) ? dx*side : p.kind === "G" ? dy : 0,
                dy:isDevice(p) ? dy*side : p.kind === "G" ? -dx : 0,
            });
        });
    }
    return pins;
}

export function addPart(doc, kind, pos, rot=["V","AC"].includes(kind) ? 90 : 0) {
    if (doc.parts.length >= 300) throw Error("单个电路最多容纳 300 个元件和接点。");
    const part = {id:uid(doc.parts,"p"), kind, ...xy(pos), rot};
    if (isDevice(part)) {
        let n = 1;
        while (doc.parts.some(p => p.name === kind+n)) n++;
        part.name = kind+n;
        part.value = {R:"1000",V:"5",AC:"10",C:"0.1",L:"10"}[kind];
        if (kind==="AC") part.phase="0";
    }
    doc.parts.push(part);
    return part;
}
export function addWire(doc,a,b,via=[]) {
    if (a === b) throw Error("请选择另一个端点。");
    if (doc.wires.some(w => (w.a===a && w.b===b) || (w.a===b && w.b===a)))
        throw Error("这两个端点之间已经有导线。");
    if (doc.wires.length >= 600 || via.length > 64) throw Error("导线或拐点太多，请简化接线。");
    const wire = {id:uid(doc.wires,"w"),a,b,via:via.map(xy)};
    doc.wires.push(wire);
    return wire;
}

// 并查集只合并显式导线和所有接地端子，断线后重新分组。
// 旧标注只是命名偏好。分裂的两组决不能因同名而继续短接。
export function normalize(doc) {
    const parent = new Map();
    function find(k) {
        if (!parent.has(k)) throw Error("导线端点不存在。");
        while (k !== parent.get(k)) {
            parent.set(k,parent.get(parent.get(k)));
            k = parent.get(k);
        }
        return k;
    }
    const join = (a,b) => parent.set(find(a),find(b));
    let ground;
    for (const p of doc.parts) {
        for (const k of endpoints(p)) parent.set(k,k);
        if (p.kind === "G") {
            ground ??= p.id+".a";
            join(ground, p.id+".a");
        }
    }
    for (const w of doc.wires) join(w.a,w.b);
    const groups = new Map();
    for (const k of parent.keys()) {
        const r = find(k);
        if (!groups.has(r)) groups.set(r,[]);
        groups.get(r).push(k);
    }
    const used = new Set(["0"]), names = new Map();
    if (ground) names.set(find(ground),"0");
    const sorted = [...groups.entries()].sort((a,b)=>b[1].length-a[1].length);
    for (const [root, keys] of sorted) {
        if (names.has(root)) continue;
        const existing = keys.map(k=>doc.labels[k]).find(name => name && !used.has(name));
        if (existing) {
            used.add(existing);
            names.set(root,existing);
        }
    }
    let next = 0;
    doc.labels = {};
    for (const [root, keys] of groups) {
        let name = names.get(root);
        if (!name) {
            do {
                name = next < 26 ? String.fromCharCode(65+next) : "N"+(next-25);
                next++;
            } while (used.has(name));
            used.add(name);
        }
        for (const k of keys) doc.labels[k] = name;
    }
    return doc;
}
export function rowsOf(doc) {
    return doc.parts.filter(isDevice).map(p=>({
        name:p.name, kind:p.kind, value:p.value,...(p.kind==="AC"?{phase:p.phase}:{}),
        a:doc.labels[p.id+".a"], b:doc.labels[p.id+".b"]
    }));
}

export function removeItem(doc,id) {
    doc.parts = doc.parts.filter(p=>p.id!==id);
    doc.wires = doc.wires.filter(w=>w.id!==id && ![w.a,w.b].some(k=>k.startsWith(id+".")));
    pruneJunctions(doc);
}

function pruneJunctions(doc) {
    // 两端都没有用途的支线和孤立接点不应造成伪节点。
    let unused;
    do {
        unused = new Set(doc.parts.filter(p=>p.kind==="J" &&
            doc.wires.filter(w=>w.a===p.id+".a" || w.b===p.id+".a").length<2)
            .map(p=>p.id+".a"));
        doc.parts = doc.parts.filter(p=>!unused.has(p.id+".a"));
        doc.wires = doc.wires.filter(w=>!unused.has(w.a) && !unused.has(w.b));
    } while (unused.size);
}

// 单个端子只引出一根线。多支路共享时把分叉显式移到接点，避免平行线互相遮挡。
function branchAnchor(doc,key) {
    const pins=pinMap(doc), pin=pins.get(key);
    if (pin.part.kind==="J") return key;
    const links=doc.wires.filter(w=>w.a===key || w.b===key);
    if (!links.length) return key;
    if (links.length===1 && !links[0].via.length) {
        const w=links[0], neighbor=pins.get(w.a===key?w.b:w.a);
        if (neighbor.part.kind==="J" && dist(pin,neighbor)<=60) return neighbor.key;
    }
    const joint=addPart(doc,"J",{x:pin.x+GRID*pin.dx,y:pin.y+GRID*pin.dy});
    const branch=joint.id+".a";
    doc.labels[branch]=doc.labels[key];
    for (const w of links) {
        if (w.a===key) w.a=branch;
        if (w.b===key) w.b=branch;
    }
    addWire(doc,key,branch);
    return branch;
}

export function connectPins(doc,a,b,via=[]) {
    if (a===b || doc.wires.some(w=>(w.a===a && w.b===b)||(w.a===b && w.b===a)))
        throw Error("请选择两个尚未直接相连的端点。");
    return addWire(doc,branchAnchor(doc,a),branchAnchor(doc,b),via);
}

// 表格修改一个端点时保留原网内其余成员的连接，布局和未改动的折线不变。
export function setNode(doc, key, label) {
    if (!label || label.length>16) throw Error("节点名需要 1 至 16 个字符。");
    if (doc.labels[key] === label) return;
    const pins = pinMap(doc), pin = pins.get(key);
    const other = [...pins.keys()].filter(k=>k!==key && doc.labels[k]===label)
        .sort((a,b)=>{
            const score=k=>dist(pin,pins.get(k))+(pins.get(k).part.kind==="J"?0:150);
            return score(a)-score(b);
        })[0];
    const links = doc.wires.filter(w=>w.a===key || w.b===key);
    if (links.length>1) {
        const j = addPart(doc,"J",{x:pin.x + 20*pin.dx, y:pin.y + 20*pin.dy});
        doc.labels[j.id+".a"]=doc.labels[key];
        for (const w of links) {
            if (w.a===key) w.a = j.id+".a";
            if (w.b===key) w.b = j.id+".a";
        }
    } else {
        doc.wires = doc.wires.filter(w=>!links.includes(w));
    }
    doc.labels[key] = label;
    if (other) connectPins(doc,key,other);
    else if (label==="0") {
        const g = addPart(doc,"G",{x:pin.x+pin.dx*60, y:pin.y+(pin.dy<0?-60:60)});
        addWire(doc,key,g.id+".a");
    }
    pruneJunctions(doc);
    normalize(doc);
}

export const MAX_BYTES = 1024*1024;
const byteLength = text=>new TextEncoder().encode(text).length;

// 缩进可能比电路数据本身占用更多空间。导出的文件也必须能读回。
export function documentText(doc) {
    const pretty=JSON.stringify(doc,null,2);
    if (byteLength(pretty)<=MAX_BYTES) return pretty;
    const compact=JSON.stringify(doc);
    if (byteLength(compact)>MAX_BYTES) throw Error("电路文件超过 1 MiB，请简化接线后再导出。");
    return compact;
}

export function underflows(text) {
    return Number(text)===0 && /[1-9]/.test(text.split(/[eE]/,1)[0]);
}

export function parseDocument(raw) {
    const bad = (condition,message="文件结构有误，原电路已保留。") => {
        if (!condition) throw Error(message);
    };
    bad(typeof raw==="string" && byteLength(raw)<=MAX_BYTES, "文件不能超过 1 MiB。");
    let d;
    try { d = JSON.parse(raw); } catch { throw Error("JSON 语法有误，请检查文件。"); }
    // JSON.parse 已验证语法。复核未加引号的数字，跳过字符串及其中的转义引号。
    for (const [token] of raw.matchAll(/"(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?(?:[Ee][+-]?\d+)?/g)) {
        if (token[0]!=='"' && underflows(token)) throw Error("存档中的非零数值过小，无法可靠表示。");
    }
    bad(d?.format==="ElectroLab" && [2,3].includes(d.version),"请选择 ElectroLab 第 2 或 3 版电路 JSON。");
    const text = (v,n)=>typeof v==="string" && !!v.trim() && v.length<=n;
    const position = pt=>pt && [pt.x,pt.y].every(v=>Number.isFinite(v) && Math.abs(v)<=100000);
    bad(text(d.title,60) && Array.isArray(d.parts) && d.parts.length<=300 &&
        Array.isArray(d.wires) && d.wires.length<=600 && d.labels &&
        typeof d.labels==="object" && !Array.isArray(d.labels));
    const result = blank(d.title), ids = new Set();
    const ac=d.version===3;
    if (ac) {
        bad(d.mode==="ac" && text(d.frequency,40),"交流文档缺少模式或频率。");
        Object.assign(result,{version:3,mode:"ac",frequency:d.frequency});
    }
    const kinds=ac?["AC","R","L","C","G","J"]:["V","R","G","J"];
    function checkId(id,pattern) {
        bad(text(id,24) && pattern.test(id) && !ids.has(id),"元件或导线编号无效。");
        ids.add(id);
    }
    for (const p of d.parts) {
        bad(position(p) && kinds.includes(p.kind) && [0,90,180,270].includes(p.rot));
        checkId(p.id,/^p[0-9]+$/);
        const part = {id:p.id, kind:p.kind, ...xy(p), rot:p.rot};
        if (isDevice(p)) {
            bad(text(p.name,16) && (text(p.value,40) || Number.isFinite(p.value)),
                "元件名称或数值格式有误。");
            if (p.kind==="AC") {
                bad(text(p.phase,40),"交流源缺少初相。");
                part.phase=p.phase;
            }
            part.name=p.name.trim();
            part.value=String(p.value).trim();
        }
        result.parts.push(part);
    }
    const pins = pinMap(result);
    for (const w of d.wires) {
        bad(w && pins.has(w.a) && pins.has(w.b) && w.a!==w.b,"导线端点不存在。");
        checkId(w.id,/^w[0-9]+$/);
        bad(Array.isArray(w.via) && w.via.length<=64 && w.via.every(position));
        result.wires.push({id:w.id, a:w.a, b:w.b, via:w.via.map(xy)});
    }
    for (const [k,label] of Object.entries(d.labels)) {
        bad(pins.has(k) && text(label,16),"节点标注无效。");
        result.labels[k]=label.trim();
    }
    return normalize(result);
}

export class History {
    constructor(doc) { this.doc=doc; this.past=[]; this.future=[]; }
    commit(doc) {
        const outside=p=>Math.max(Math.abs(p.x),Math.abs(p.y))>100000;
        if (doc.parts.some(outside) || doc.wires.some(w=>w.via.some(outside)))
            throw Error("坐标超出画布范围，请点击「适应画布」后继续。");
        normalize(doc);
        if (JSON.stringify(doc)===JSON.stringify(this.doc)) return false;
        this.past.push(this.doc);
        if (this.past.length>100) this.past.shift();
        this.doc=doc;
        this.future=[];
        return true;
    }
    undo() {
        if (!this.past.length) return false;
        this.future.push(this.doc);
        this.doc=this.past.pop();
        return true;
    }
    redo() {
        if (!this.future.length) return false;
        this.past.push(this.doc);
        this.doc=this.future.pop();
        return true;
    }
}
