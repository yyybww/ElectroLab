import {format} from "./render.mjs";

// 相量为余弦有效值。cycles 是相对于 t=0 已经过的周期数。
export function instant(signal,cycles) {
    const a=2*Math.PI*cycles;
    return Math.SQRT2*(signal.re*Math.cos(a)-signal.im*Math.sin(a));
}

export function phaseDelta(first,second) {
    if (!first || !second || !(first.re || first.im) || !(second.re || second.im)) return null;
    const diff=(Math.atan2(second.im,second.re)-Math.atan2(first.im,first.re))*180/Math.PI;
    return (diff+540)%360-180;
}

export function mountScope(get) {
    const panel=get("#scope"), plot=get("#trace"), ctx=plot.getContext("2d");
    const channels=[...panel.querySelectorAll(".channel")];
    const span=get("#timebase"), pause=get("#pause"), cursor=get("#cursor");
    const colors=["#45dcff","#ffbf61","#aa99ff"];
    const positions=[.25,.5], margin=20;
    let data=null, tracks=[], origin=0, paused=false, visible=false, frame, lastTime, drag=null;
    const width=()=>plot.clientWidth-2*margin;
    const seconds=cycles=>format(cycles/data.frequency,"s");
    function measure() {
        const [a,b]=positions;
        const cycles=Number(span.value);
        get("#elapsed").textContent=cursor.checked?"Δt  "+seconds((b-a)*cycles):"";
        for (const [i,signal] of tracks.entries()) {
            const el=channels[i].querySelector("output");
            el.textContent=signal && cursor.checked ? ["A","B"].map((name,j)=>
                name+" "+format(instant(signal,origin+positions[j]*cycles),signal.unit)).join("　"):"";
        }
    }
    function draw() {
        if (!data || panel.hidden || width()<=0) return;
        const w=width(), h=plot.clientHeight, dy=(h-54)/8, mid=24+4*dy;
        const dpr=window.devicePixelRatio||1, total=plot.clientWidth;
        if (plot.width!==Math.round(total*dpr) || plot.height!==Math.round(h*dpr)) {
            plot.width=Math.round(total*dpr);
            plot.height=Math.round(h*dpr);
        }
        ctx.setTransform(dpr,0,0,dpr,0,0);
        ctx.clearRect(0,0,total,h);
        ctx.font="11px ui-monospace, monospace";
        ctx.textAlign="center";
        function line(x,y,x2,y2,color) {
            ctx.strokeStyle=color; ctx.lineWidth=1;
            ctx.beginPath(); ctx.moveTo(x,y); ctx.lineTo(x2,y2); ctx.stroke();
        }
        const cycles=Number(span.value);
        for (let i=0;i<=10;i++) {
            const x=margin+i*w/10;
            line(x,24,x,mid+4*dy,"#29405a");
            if (i%2===0 && (w>540 || i%4===0)) {
                ctx.fillStyle="#b1c3dc";
                ctx.textAlign=i===0?"left":i===10?"right":"center";
                ctx.fillText(seconds(origin+cycles*i/10),x,h-10);
            }
        }
        for (let n=-4;n<=4;n++) line(margin,mid+n*dy,margin+w,mid+n*dy,n?"#29405a":"#6883a4");
        ctx.save();
        ctx.beginPath(); ctx.rect(margin,24,w,dy*8); ctx.clip();
        for (const [i,signal] of tracks.entries()) {
            if (!signal) continue;
            ctx.beginPath();
            ctx.lineWidth=2;
            ctx.strokeStyle=colors[i];
            for(let x=0;x<=w;x++) {
                const y=mid-dy*instant(signal,origin+cycles*x/w)/signal.div;
                if (x) ctx.lineTo(margin+x,y); else ctx.moveTo(margin+x,y);
            }
            ctx.stroke();
        }
        ctx.restore();
        if (cursor.checked) positions.forEach((pos,i)=>{
            const x=margin+pos*w;
            ctx.setLineDash([5,4]);
            line(x,20,x,mid+4*dy,"#ebf2ff");
            ctx.setLineDash([]);
            ctx.textAlign="center"; ctx.fillStyle="white";
            ctx.fillText(i?"B":"A",x,15);
        });
        measure();
    }
    function animate(time) {
        if (!visible || !data || paused || !panel.isConnected) return;
        if (lastTime!=null) origin+=(time-lastTime)/5000;
        lastTime=time;
        draw();
        frame=requestAnimationFrame(animate);
    }
    function play() {
        cancelAnimationFrame(frame);
        lastTime=null;
        pause.textContent=paused?"继续":"暂停";
        if (visible && data && !paused) frame=requestAnimationFrame(animate);
        draw();
    }
    function refreshTracks() {
        if (!data) return;
        tracks=channels.map(row=>data.signals[row.querySelector("select").value]);
        const labels=[];
        for (const [i,signal] of tracks.entries()) {
            const row=channels[i], detail=row.querySelector("small"), gain=row.querySelector(".gain");
            gain.disabled=!signal;
            if (!signal) { detail.textContent=""; continue; }
            const peak=s=>Math.SQRT2*Math.hypot(s.re,s.im);
            const max=Math.max(...tracks.filter(s=>s?.unit===signal.unit).map(peak))||1;
            // 同单位的通道共用自动量程，各通道还可以单独放大。
            tracks[i]={...signal,div:max/3.4/Number(gain.value)};
            detail.textContent=format(peak(signal),signal.unit)+" 峰值　"+format(tracks[i].div,signal.unit)+"/格";
            if (i) {
                const diff=phaseDelta(tracks[0],signal);
                labels.push("CH"+(i+1)+" − CH1　"+(diff===null?"—":diff.toFixed(2)+"°"));
            }
        }
        get("#phase-diff").textContent=labels.join("　　 ");
        get("#div-time").textContent=seconds(Number(span.value)/10)+"/格";
        draw();
    }
    for (const [i,row] of channels.entries()) {
        row.style.setProperty("--ch",colors[i]);
        row.onchange=refreshTracks;
    }
    pause.onclick=()=>{ paused=!paused; play(); };
    span.onchange=refreshTracks;
    get("#zero").onclick=()=>{ origin=0; paused=true; play(); };
    cursor.onchange=()=>{ if(cursor.checked) paused=true; play(); };
    function locate(e) {
        return Math.max(0,Math.min(1,(e.clientX-plot.getBoundingClientRect().left-margin)/width()));
    }
    plot.onpointerdown=e=>{
        cursor.checked=true; paused=true;
        const x=locate(e);
        drag=Math.abs(x-positions[0])<Math.abs(x-positions[1])?0:1;
        plot.setPointerCapture(e.pointerId);
        positions[drag]=x; play();
    };
    plot.onpointermove=e=>{ if (drag!==null) {positions[drag]=locate(e); draw();} };
    plot.onlostpointercapture=()=>{drag=null;};
    const observer=new IntersectionObserver(([entry])=>{ visible=entry.isIntersecting; play(); });
    observer.observe(plot);
    new ResizeObserver(draw).observe(plot);
    get("#instruments").onclick=()=>panel.scrollIntoView({behavior:"smooth",block:"center"});
    return answer=>{
        const next=answer?.ac?answer:null;
        get("#instruments").disabled=!next;
        if (next===data) return;
        data=next; panel.hidden=!data;
        if (!data) {cancelAnimationFrame(frame);return;}
        origin=0;
        get("#scope-freq").textContent=format(data.frequency,"Hz")+"　·　T = "+seconds(1);
        channels.forEach((row,i)=>{
            const select=row.querySelector("select"), saved=select.selectedOptions[0]?.textContent;
            select.replaceChildren();
            if (i) select.add(new Option("关闭","off"));
            data.signals.forEach((s,j)=>select.add(new Option(s.name+" ("+s.unit+")",String(j))));
            const match=[...select.options].find(o=>o.textContent===saved);
            const second=data.signals.findIndex(s=>s.kind==="current");
            const fallback=i===1 && data.signals[1]?.kind==="drop" ? second:i;
            select.value=match?.value ?? (i===2?"off":String(fallback));
        });
        refreshTracks();play();
    };
}
