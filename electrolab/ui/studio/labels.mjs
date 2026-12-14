// 在邻近空白区放置电压标签。按与元件、读数、其他标签和导线的相交情况选位置。
export function labelLayout(doc,pins,paths,voltages) {
    const anchors=new Map(), boxes=[];
    for (const [key,pin] of pins) {
        const name=doc.labels[key];
        if (name==="0") continue;
        const prev=anchors.get(name);
        if (!prev || (pin.part.kind==="J" && prev.part.kind!=="J")) anchors.set(name,pin);
    }
    const wires=[];
    for (const points of paths.values()) {
        for (let i=1;i<points.length;i++) {
            const a=points[i-1], b=points[i];
            wires.push([Math.min(a.x,b.x),Math.min(a.y,b.y),Math.max(a.x,b.x),Math.max(a.y,b.y)]);
        }
    }
    const leftLabels=new Set();
    for (const p of doc.parts) {
        if (p.kind==="J") continue;
        if (p.kind==="G") boxes.push([p.x-22,p.y-10,p.x+40,p.y+38]);
        else if (p.rot%180!==0) {
            boxes.push([p.x-26,p.y-60,p.x+26,p.y+60]);
            // 竖直元件旁有导线挡住读数时，优先使用空闲的另一侧。
            const blocked=left=>{
                const x=p.x+(left?-66:66);
                return wires.some(([l,t,r,b])=>l<x+38 && r>x-38 && t<p.y+38 && b>p.y-28)
                    || doc.parts.some(q=>q!==p && q.kind!=="J" && Math.abs(q.x-x)<94 &&
                        Math.abs(q.y-p.y)<(q.rot%180 ? 98:78));
            };
            let left=p.kind==="V" || p.kind==="AC";
            if (blocked(left) && !blocked(!left)) left=!left;
            if (left) leftLabels.add(p.id);
            boxes.push([p.x-(left?113:0),p.y-28,p.x+(left?0:105),p.y+38]);
        } else boxes.push([p.x-56,p.y-46,p.x+56,p.y+44]);
    }
    const placed=[];
    for (const [name,pin] of anchors) {
        const {x,y,part}=pin;
        const joint=part.kind==="J";
        const value=voltages?.[name];
        const textWidth=[...name].reduce((w,c)=>w+(c.charCodeAt(0)>255?16:10),0);
        const half=(textWidth+(value===undefined?0:62)+20)/2;
        const side=half+18;
        const up=[0,joint?-29:-47], down=[0,joint?29:47], left=[-side,0], right=[side,0];
        const candidates=[...(pin.dy>0 ? [down,up]:[up,down]),left,right,
            [-side,-24],[side,-24],[-side,24],[side,24],[0,-75],[0,75]];
        let best=Infinity, position;
        for (const [i,[dx,dy]] of candidates.entries()) {
            const cx=x+dx, cy=y+dy;
            const overlaps=([l,t,r,b])=>l<cx+half+4 && r>cx-half-4 && t<cy+17 && b>cy-17;
            const cost=i+boxes.filter(overlaps).length*50+wires.filter(overlaps).length*12;
            if (cost<best) { best=cost; position={x:cx,y:cy}; }
            if (best===0) break;
        }
        const c=position;
        boxes.push([c.x-half,c.y-14,c.x+half,c.y+14]);
        placed.push({...c,name,value,textWidth});
    }
    return {nodes:placed,leftLabels};
}
