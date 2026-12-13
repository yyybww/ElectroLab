import {addPart,connectPins,copy,dist,GRID,isDevice,xy} from "./graph.mjs";
import {pathData,project,route,snapPoint,splitWire} from "./routing.mjs";
import {drawScene} from "./render.mjs";

// 指针、视口和 SVG 均在浏览器内处理。拖动过程只生成预览，抬起后入历史一次。
export function mountCanvas(api) {
    const {get,root,history:h,notice,commit,select,edit}=api;
    const canvas=get("#canvas"), board=get("#surface"), scene=get("#scene"), preview=get("#preview");
    const view={x:0,y:0,base:1,zoom:1};
    const scale=()=>view.base*view.zoom;
    let rendered, mode="select", drag=null, draft=null, snapping=true, lastTap=null;
    const relative=e=>{
        const b=canvas.getBoundingClientRect();
        return {x:e.clientX-b.left,y:e.clientY-b.top};
    };
    const world=p=>({x:(p.x-view.x)/scale(),y:(p.y-view.y)/scale()});
    const point=e=>world(relative(e));
    const aligned=p=>snapPoint(p,snapping);
    const center=()=>({x:canvas.clientWidth/2,y:canvas.clientHeight/2});
    const currentDoc=()=>drag?.preview || h.doc;
    function applyView() {
        get("#world").setAttribute("transform",`translate(${view.x} ${view.y}) scale(${scale()})`);
        const grid=GRID*scale()*(scale()<.4 ? Math.ceil(.4/scale()) : 1);
        board.style.backgroundSize=`${grid}px ${grid}px`;
        board.style.backgroundPosition=`${view.x-1}px ${view.y-1}px`;
        get("#scale").textContent=Math.round(view.zoom*100)+"%";
        get("#minus").disabled=view.zoom<=.2;
        get("#plus").disabled=view.zoom>=maxZoom();
    }
    const maxZoom=()=>Math.max(5,2/view.base);
    function zoom(level,pos=center()) {
        const at=world(pos);
        view.zoom=Math.max(.2,Math.min(maxZoom(),level));
        view.x=pos.x-at.x*scale();
        view.y=pos.y-at.y*scale();
        applyView();
    }
    function fit() {
        const {x,y}=center();
        if (!x || !y || !rendered) return;
        const box=scene.getBBox();
        const width=box.width+70, height=box.height+14;
        view.base=h.doc.parts.length ? Math.max(.0001,Math.min(1.35,(x*2-20)/width,(y*2-(x>370?78:102))/height)) : 1;
        view.zoom=1;
        view.x=x-(box.x+box.width/2)*view.base;
        view.y=y+6-(box.y+box.height/2)*view.base;
        applyView();
    }
    function paint() {
        root.classList.toggle("complex",h.doc.parts.filter(isDevice).length>=6);
        rendered=drawScene(currentDoc(),api.reading(),api.selection,draft?.start.key);
        scene.innerHTML=rendered.html;
        get("#empty").hidden=h.doc.parts.length!==0;
        canvas.classList.toggle("wiring",!!draft);
        get("#instruction").hidden=!draft;
        if (!draft) preview.replaceChildren();
    }
    function cancel() {
        draft=null;
        drag=null;
        lastTap=null;
        get("#ghost").hidden=true;
        canvas.classList.remove("dragging");
        paint();
    }
    function tool(next) {
        cancel();
        mode=next;
        canvas.dataset.tool=mode;
        for (const button of root.querySelectorAll("[data-mode]"))
            button.setAttribute("aria-pressed",String(button.dataset.mode===mode));
    }
    function hit(p,allowWire=true) {
        let nearest, distance=14;
        for (const pin of rendered.pins.values()) {
            const d=dist(p,pin)*scale();
            if (d<distance) { nearest=pin; distance=d; }
        }
        if (nearest) return {key:nearest.key, pos:nearest};
        if (!allowWire) return;
        let best;
        distance=8;
        for (const [id,path] of rendered.paths) {
            const q=project(p,path);
            if (!q) continue;
            const d=dist(q,p)*scale();
            if (d<distance) {
                distance=d;
                best={wire:id, path, pos:project(aligned(q),path)};
            }
        }
        return best;
    }
    function guide(p) {
        const target=hit(p), dest=target?.pos || aligned(p);
        const path=route(draft.start.pos,dest,draft.via);
        preview.innerHTML=`<path d="${pathData(path)}" stroke="#2664ef" stroke-width="2.7" stroke-dasharray="7 5" fill="none"/>
            <circle cx="${dest.x}" cy="${dest.y}" r="7" fill="${target?"#00a481":"#245fea"}" stroke="white" stroke-width="2"/>`;
    }
    function connect(target) {
        const {start,via}=draft;
        if ((start.key && start.key===target.key) || (start.wire && start.wire===target.wire)) {
            cancel();
            return;
        }
        const doc=copy(h.doc);
        const resolve=t=>t.key || splitWire(doc,t.wire,t.path,t.pos);
        try {
            const a=resolve(start), b=resolve(target);
            const w=connectPins(doc,a,b,via);
            draft=null;
            commit(doc,w.id);
        } catch (error) { cancel(); notice(error.message,true); }
    }
    function down(e) {
        if (drag || e.button>1) return;
        e.preventDefault();
        root.focus({preventScroll:true});
        const p=point(e), origin=relative(e);
        const element=e.target.closest("[data-part]")?.dataset.part;
        const wire=e.target.closest("[data-wire]")?.dataset.wire;
        const hitPoint=hit(p,!element);
        const pinPart=hitPoint?.key && rendered.pins.get(hitPoint.key).part;
        if (mode==="pan" || e.button===1) {
            drag={type:"pan",from:xy(view)};
        } else if (draft) {
            drag={type:"finish"};
        } else if (pinPart?.kind==="J" && mode==="select") {
            drag={type:"joint",id:pinPart.id,target:hitPoint};
        } else if (hitPoint?.key || (mode==="wire" && hitPoint?.wire)) {
            draft={start:hitPoint,via:[]};
            drag={type:"start"};
            select(null);
            guide(p);
        } else if (element && mode==="select") {
            drag={type:"move",id:element};
        } else if (wire && mode==="select") {
            drag={type:"wire",id:wire};
        } else {
            drag={type:"pan",from:xy(view)};
        }
        Object.assign(drag,{origin,p,identifier:e.pointerId});
        canvas.setPointerCapture(e.pointerId);
    }
    function move(e) {
        const p=point(e);
        if (draft) guide(p);
        if (!drag || drag.identifier!==e.pointerId) return;
        const rel=relative(e);
        if (!drag.moved && dist(rel,drag.origin)<3) return;
        drag.moved=true;
        if (drag.type==="pan") {
            canvas.classList.add("dragging");
            view.x=drag.from.x+rel.x-drag.origin.x;
            view.y=drag.from.y+rel.y-drag.origin.y;
            applyView();
        } else if (drag.type==="move" || drag.type==="joint") {
            canvas.classList.add("dragging");
            drag.preview=copy(h.doc);
            const part=drag.preview.parts.find(p=>p.id===drag.id);
            Object.assign(part,aligned({x:part.x+p.x-drag.p.x,y:part.y+p.y-drag.p.y}));
            api.selection=part.id;
            paint();
        }
    }
    function up(e) {
        if (!drag || drag.identifier!==e.pointerId) return;
        if (dist(relative(e),drag.origin)>=3) move(e);
        const d=drag, p=point(e);
        drag=null;
        canvas.classList.remove("dragging");
        if (canvas.hasPointerCapture(e.pointerId)) canvas.releasePointerCapture(e.pointerId);
        if (d.preview) {
            lastTap=null;
            commit(d.preview,d.id);
        } else if (d.type==="joint") {
            draft={start:d.target,via:[]};
            select(d.id);
            guide(p);
        } else if (d.type==="start" || d.type==="finish") {
            if (d.type==="start" && !d.moved) return;
            const target=hit(p);
            if (target) connect(target);
            else if (draft.via.length<64) { draft.via.push(aligned(p)); guide(p); }
            else notice("拐点太多，请分段绘制。",true);
        } else if (d.type==="move" || d.type==="wire") {
            select(d.id);
            const time=performance.now();
            if (d.type==="move" && lastTap?.id===d.id && time-lastTap.time<480) {
                lastTap=null;
                edit(d.id);
            } else lastTap={id:d.id,time};
        } else if (!d.moved && d.type==="pan") select(null);
    }

    canvas.onpointerdown=down;
    canvas.onpointermove=move;
    canvas.onpointerup=up;
    canvas.onpointercancel=()=>{ cancel(); api.refresh(); };
    canvas.oncontextmenu=e=>{ e.preventDefault(); cancel(); };
    canvas.addEventListener("wheel",e=>{
        e.preventDefault();
        if (drag) return;
        const delta=e.deltaY*(e.deltaMode===1?16:1);
        zoom(view.zoom*Math.exp(-Math.min(180,Math.max(-180,delta))*.0025),relative(e));
        if (draft) guide(point(e));
    },{passive:false});
    for (const b of root.querySelectorAll("[data-mode]")) b.onclick=()=>tool(b.dataset.mode);
    get("#plus").onclick=()=>zoom(view.zoom*1.25);
    get("#minus").onclick=()=>zoom(view.zoom/1.25);
    get("#fit").onclick=fit;
    get("#scale").onclick=()=>zoom(1);
    get("#snap").onclick=()=>{
        snapping=!snapping;
        get("#snap").setAttribute("aria-pressed",String(snapping));
    };
    for (const [id,cls] of [["volts","no-volts"],["amps","no-amps"],["motion","no-animation"]]) {
        get("#"+id).onchange=e=>canvas.classList.toggle(cls,!e.target.checked);
    }
    function expanded(on) {
        root.classList.toggle("expanded",on);
        get("#full").title=on?"退出全屏":"切换全屏";
        requestAnimationFrame(fit);
    }
    get("#full").onclick=async()=>{
        if (root.classList.contains("expanded")) {
            if (document.fullscreenElement) await document.exitFullscreen();
            expanded(false);
        } else {
            expanded(true);
            try { await root.requestFullscreen?.(); } catch { /* 不支持原生全屏时填满工作区 */ }
        }
    };
    root.onfullscreenchange=()=>expanded(!!document.fullscreenElement);
    function freeSpot() {
        const c=world(center());
        for (let i=0;i<=h.doc.parts.length+2;i++) {
            const ring=Math.floor(i/5);
            const pos=aligned({x:c.x+[0,1,-1,2,-2][i%5]*200,
                y:c.y+Math.ceil(ring/2)*(ring%2?200:-200)});
            if (!h.doc.parts.some(p=>dist(p,pos)<132)) return pos;
        }
        return aligned(c);
    }
    function create(kind,pos,table=false) {
        tool("select");
        const d=copy(h.doc);
        try {
            if (table) {
                const devices=d.parts.filter(isDevice);
                const right=Math.max(...devices.map(p=>p.x));
                pos=devices.length && right<1600 ? {x:right+240,y:devices[0].y} : freeSpot();
            }
            const part=addPart(d,kind,pos||freeSpot(),table ? 90 : undefined);
            if (table) api.attachGround(d,part);
            commit(d,part.id);
            const c=center(), sx=part.x*scale()+view.x, sy=part.y*scale()+view.y;
            if (table || sx<70 || sx>c.x*2-70 || sy<90 || sy>c.y*2-90) fit();
        } catch (error) { notice(error.message,true); }
    }
    for (const b of root.querySelectorAll("[data-kind]")) {
        const ghost=get("#ghost");
        let start;
        b.onpointerdown=e=>{
            if (e.button!==0) return;
            e.preventDefault();
            start={x:e.clientX,y:e.clientY};
            b.setPointerCapture(e.pointerId);
        };
        b.onpointermove=e=>{
            if (!start || dist(start,{x:e.clientX,y:e.clientY})<4) return;
            ghost.innerHTML=b.innerHTML;
            ghost.hidden=false;
            ghost.style.left=e.clientX+10+"px";
            ghost.style.top=e.clientY+10+"px";
        };
        b.onpointerup=e=>{
            if (!start) return;
            const moved=dist(start,{x:e.clientX,y:e.clientY})>=4;
            start=null;
            ghost.hidden=true;
            const box=canvas.getBoundingClientRect();
            if (!moved) create(b.dataset.kind);
            else if (e.clientX>=box.left && e.clientX<=box.right && e.clientY>=box.top && e.clientY<=box.bottom)
                create(b.dataset.kind,aligned(point(e)));
            root.focus({preventScroll:true});
        };
        b.onpointercancel=()=>{start=null;ghost.hidden=true;};
        b.onclick=e=>{ if (!e.detail) create(b.dataset.kind); };
    }
    const observer=new ResizeObserver(()=>{ if (root.isConnected) fit(); else observer.disconnect(); });
    observer.observe(canvas);
    return {paint,fit,cancel,tool,create,
        escape:()=>{
            if (draft || drag || mode!=="select") tool("select");
            else if (root.classList.contains("expanded")) get("#full").click();
            else select(null);
        }
    };
}
