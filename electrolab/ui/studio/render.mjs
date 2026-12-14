import {labelLayout} from "./labels.mjs";
import {isDevice,pinMap} from "./graph.mjs";
import {route,pathData,wireFlows} from "./routing.mjs";

export const esc = value => String(value).replaceAll("&","&amp;").replaceAll("<","&lt;")
    .replaceAll(">","&gt;").replaceAll('"',"&quot;").replaceAll("'","&#39;");
export const titles={R:"电阻", V:"直流电压源",AC:"正弦交流电压源",C:"电容",L:"电感", G:"接地", J:"接点"};
export function format(value,unit) {
    const n=Number(value);
    if (!Number.isFinite(n)) return String(value);
    const e=n ? Math.floor(Math.log10(Math.abs(n))/3)*3 : 0;
    const prefix={"-12":"p","-9":"n","-6":"μ","-3":"m",0:"",3:"k",6:"M",9:"G"}[e];
    const scaled=prefix===undefined ? n : n/10**e;
    return Number(scaled.toPrecision(5)) + " " + (prefix || "") + unit;
}
export const units={R:"Ω",V:"V",AC:"V",C:"μF",L:"mH"};
function componentValue(p) {
    if (p.kind==="C" || p.kind==="L") return p.value+" "+units[p.kind];
    return format(p.value,units[p.kind])+(p.kind==="AC"?" ∠"+p.phase+"°":"");
}
export function partLabel(p) {
    return isDevice(p) ? p.name+"  "+componentValue(p) : titles[p.kind];
}
function label(x,y,text,cls="",align="middle") {
    return `<text x="${x}" y="${y}" text-anchor="${align}" class="${cls}">${esc(text)}</text>`;
}
function dots(path,i) {
    return i ? `<path class="dots ${i<0?"back":""}" d="${path}"/>` : "";
}
function shape(p,answer,chosen,left) {
    let body,annotation="";
    const current=answer?.currents?.[p.name];
    const vertical=p.rot%180!==0;
    const transform=`rotate(${p.rot})`;
    const selected=chosen===p.id;
    if (p.kind==="G") {
        body=`<g transform="${transform}"><rect x="-25" y="0" width="50" height="42" rx="6" class="${selected?"selection":""}" fill="transparent"/>
            <path d="M0 0v18M-16 18h32M-10 25h20M-5 32h10" class="element"/></g>`;
        annotation=label(p.rot===90?-50:p.rot===270?50:30,p.rot===180?-15:24,"0","value");
    } else if (p.kind==="J") {
        return selected ? `<circle class="selection" cx="${p.x}" cy="${p.y}" r="12"/>` : "";
    } else {
        const source=p.kind==="V" || p.kind==="AC", length=source?26:p.kind==="C"?7:p.kind==="L"?30:32;
        const symbol=p.kind==="AC" ?
            '<circle r="26" class="source"/><path transform="rotate('+(-p.rot)+')" d="M-16 0q8-20 16 0t16 0" class="element"/><path d="M-39 -13h10m-5 -5v10" class="element"/>' :
            p.kind==="C" ? '<path class="element" d="M-7 -19v38M7 -19v38"/>' :
            p.kind==="L" ? '<path class="element" d="M-30 0a10 14 0 0 1 20 0 10 14 0 0 1 20 0 10 14 0 0 1 20 0"/>' :
            source ?
            `<circle r="26" class="source"/><path class="source" stroke-linecap="round" d="M-16 0h10M-11 -5v10${vertical?"M11 -5v10":"M6 0h10"}"/>` :
            '<path class="element" d="M-32 0l5 -11 11 22 11 -22 10 22 11 -22 11 22 5 -11"/>';
        const arrow=current && !answer.ac ? `<path class="flow" d="M-6 -5L6 0L-6 5Z" transform="translate(-45 0) rotate(${current<0?180:0})"/>` : "";
        const leads=`M-60 0H${-length}M${length} 0H60`;
        body=`<g transform="${transform}"><rect x="-57" y="-32" width="114" height="64" rx="9" fill="transparent" class="${selected?"selection":""}"/>
            <path class="lead" d="${leads}"/>${dots(leads,answer?.ac?0:current)}${symbol}${arrow}</g>`;
        const reading=current===undefined ? "" : format(Math.abs(current),"A");
        const value=componentValue(p);
        if (vertical) {
            const pos=(left?-1:1)*(source?40:31), align=left?"end":"start";
            annotation=label(pos,-11,p.name,"",align)+label(pos,10,value,"value",align)
                +label(pos,31,reading,"current",align);
        } else {
            annotation=label(0,source?-39:-26,p.name+"  "+value)
                +label(0,source?49:38,reading,"current");
        }
    }
    return `<g class="device" data-part="${p.id}" transform="translate(${p.x} ${p.y})" aria-label="${esc(partLabel(p))}">
        <title>${esc(partLabel(p))}${isDevice(p)?" · 双击编辑":""}</title>${body}${annotation}</g>`;
}

function nodeLabels(nodes) {
    let html="";
    for (const {x,y,name,value,textWidth} of nodes) {
        const voltage=value===undefined?"":format(value,"V");
        function tag(withValue) {
            const width=textWidth+20+(withValue?voltage.length*8+15:0);
            const rect=`<rect class="tag" width="${width}" x="${-width/2}" y="-14" height="28" rx="7"/>`;
            const title=label(10-width/2,5,name,"node","start");
            const reading=withValue ? label(width/2-10,5,voltage,"node voltage","end") : "";
            return `<g class="${withValue?"with-volts":voltage?"name-only":""}">${rect}${title}${reading}</g>`;
        }
        html+=`<g transform="translate(${x} ${y})">${tag(false)}${voltage?tag(true):""}</g>`;
    }
    return `<g pointer-events="none">${html}</g>`;
}

export function drawScene(doc,answer,selection,start) {
    const pins=pinMap(doc), paths=new Map(), exits=new Set();
    const readings=answer?.currents ? answer:null;
    const currents=readings && !readings.ac?wireFlows(doc,pins,answer.currents):new Map();
    let html="";
    for (const w of doc.wires) {
        const path=route(pins.get(w.a),pins.get(w.b),w.via,doc.parts,exits);
        paths.set(w.id,path);
        const d=pathData(path);
        html+=`<g data-wire="${w.id}" class="link ${selection===w.id?"selected":""}">
            <path class="wire-back" d="${d}"/><path class="wire" d="${d}"/>
            ${dots(d,currents.get(w.id))}<path class="wire-hit" d="${d}"/></g>`;
    }
    const {nodes,leftLabels}=labelLayout(doc,pins,paths,readings?.voltages);
    for (const p of doc.parts) html+=shape(p,readings,selection,leftLabels.has(p.id));
    html+=nodeLabels(nodes);
    const busy=new Set(doc.wires.flatMap(w=>[w.a,w.b]));
    for (const [k,pin] of pins) {
        const joint=pin.part.kind==="J", node=doc.labels[k];
        const label=`${pin.part.name||titles[pin.part.kind]} ${k.endsWith(".a")?"起点":"终点"} · 节点 ${node}`;
        html+=`<g class="pin ${k===start?"active":""}" data-pin="${k}" transform="translate(${pin.x} ${pin.y})" aria-label="${esc(label)}">
            <title>${esc(label)}</title><circle r="12"/>
            <circle r="${joint?4.9:busy.has(k)?3.7:5.4}" class="${joint?"joint":"terminal"}"/></g>`;
    }
    return {html,pins,paths};
}
