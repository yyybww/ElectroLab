import {esc,format} from "./render.mjs";

const txModes={ratio:"变比实验",open:"空载实验",short:"短路实验",load:"负载特性",eff:"效率与负载率"};
const txDefaults={voltage:230,n1:1000,n2:100,rated:1,r1:45,x1:55,r2:.45,x2:.55,
    rc:46000,xm:12000,kind:"R",R:23,X:12,level:100,beta:100,pf:.8};
const txNumber=(x,digits=5)=>x==null?"—":String(Number(x.toPrecision(digits)));
const txPercent=x=>x==null?"—":txNumber(x)+"%";
const txZ=z=>z?txNumber(z.re)+(z.im?(z.im<0?" − j":" + j")+txNumber(Math.abs(z.im)):"")+" Ω":"开路";
const txAngle=z=>z.re || z.im ? txNumber(Math.atan2(z.im,z.re)*180/Math.PI,4)+"°":"—";

export function mountTransformer(root,get,send,scope,status,isAC) {
    const panel=get("#tx-lab"), settings=get("#tx-settings"), output=get("#tx-output");
    const analysis=get("#tx-analysis"), modes=get("#tx-modes"), jump=get("#tx-scope");
    const active=()=>!panel.hidden;
    let values={...txDefaults,mode:"ratio",model:"ideal"}, token, timer;
    function showMode() {
        for(const b of modes.children) b.setAttribute("aria-pressed",String(b.dataset.id===values.mode));
        controls();
        calculate();
    }
    function choose(mode,reset=false) {
        values={...(reset?txDefaults:values),mode,model:mode==="ratio"?"ideal":"real"};
        showMode();
    }
    modes.innerHTML=Object.entries(txModes).map(([k,name],i)=>
        `<button data-id="${k}"><span>0${i+1}</span>${name}</button>`).join("");
    modes.onclick=e=>{
        const b=e.target.closest("button");
        if (b && b.dataset.id!==values.mode) choose(b.dataset.id);
    };
    get("#tx-reset").onclick=()=>choose(values.mode,true);
    jump.onclick=()=>get("#scope").scrollIntoView({behavior:"smooth",block:"start"});
    function controls() {
        const {mode,model,kind}=values, short=mode==="short";
        const field=(key,title)=>`<label>${title}<input name="${key}" value="${esc(values[key])}"
            type="text" inputmode="decimal" maxlength="40" autocomplete="off"></label>`;
        const select=(key,options,disabled=false)=>`<select name="${key}" aria-label="${key==="model"?"等效模型":"负载类型"}"
            ${disabled?"disabled":""}>${Object.entries(options).map(([k,s])=>
                `<option value="${k}" ${values[key]===k?"selected":""}>${s}</option>`).join("")}</select>`;
        let load="";
        if (short) load=`<div class="tx-warn">低压短路试验 · 二次短接<br>一次电压 ≤ 10% U₁N，两侧电流均限制在额定值内。I₁N = I₂N / a。档位为允许电压的百分比。</div>
            ${field("level","低压档位 / %") }`;
        else if (mode==="open") load='<p>二次开路，测量一次电流及输入功率。</p>';
        else load=`<h3>二次负载</h3>${select("kind",{R:"电阻性",RL:"感性 · 滞后",RC:"容性 · 超前"})}
            <div class="tx-pair">${mode==="eff"?field("beta","负载率 β / %")+(kind==="R"?"":field("pf","功率因数")):
                field("R","电阻 R / Ω")+(kind==="R"?"":field("X",kind==="RL"?"感抗 XL / Ω":"容抗 |XC| / Ω"))}</div>`;
        settings.innerHTML=`<h3>模型与额定值</h3>${select("model",{ideal:"理想变压器",real:"实际变压器"},short)}
            <div class="tx-pair">${field("voltage","一次 U₁N / V")}${field("rated","二次 I₂N / A")}
            ${field("n1","一次匝数 N₁")}${field("n2","二次匝数 N₂")}</div>
            ${load}
            ${model==="real"?`<h3>绕组与励磁 <small>Ω · 各绕组本侧</small></h3>
            <div class="tx-pair">${field("r1","一次 R₁")}${field("x1","漏抗 X₁")}
            ${field("r2","二次 R₂")}${field("x2","漏抗 X₂")}
            ${field("rc","一次铁损 Rc")}${field("xm","励磁 Xm")}</div>`:""}
            <small>输入后自动计算 · 参数不写入电路存档</small>`;
    }
    function calculate(delay=0) {
        clearTimeout(timer);
        token=crypto.randomUUID();
        jump.disabled=true;
        output.innerHTML='<div class="tx-card">正在计算…</div>';
        analysis.replaceChildren();
        scope(null);
        timer=setTimeout(()=>send("transform",{token,values:{...values}}),delay);
    }
    settings.oninput=e=>{
        const el=e.target;
        values[el.name]=el.value;
        const menu=el.tagName==="SELECT";
        if (menu) controls();
        calculate(menu?0:240);
    };
    get("#tx").onclick=()=>{
        if(active()) return;
        panel.hidden=false;
        root.classList.add("tx-on");
        for (const id of ["dc","ac","tx"]) get("#"+id).setAttribute("aria-pressed",String(id==="tx"));
        status();
        showMode();
    };
    function close() {
        if(!active()) return;
        clearTimeout(timer);
        panel.hidden=true;
        send("transform",null);
        root.classList.remove("tx-on");
        get("#tx").setAttribute("aria-pressed","false");
        get("#dc").setAttribute("aria-pressed",String(!isAC()));
        get("#ac").setAttribute("aria-pressed",String(isAC()));
        status();
    }
    function receive(data) {
        if(!active() || !data || data.token!==token) return;
        token=null;
        if(data.error) {
            output.innerHTML=`<div class="tx-card"><div class="tx-warn" role="alert">${esc(data.error)}</div></div>`;
            return;
        }
        output.innerHTML=(data.beta_hint ? '<div class="tx-card">'+esc(data.beta_hint)+'</div>' : "")
            +txReadout(values,data);
        analysis.innerHTML=txPlots(values.mode,data)+txSteps(values,data);
        jump.disabled=false;
        scope(data);
    }
    return {active,close,receive};
}

// 两侧回路隔离，励磁并联在一次串联阻抗之后。空载、短路按实际接线绘制。
export function txDiagram(v,d) {
    const real=v.model==="real", open=v.mode==="open", short=v.mode==="short";
    const coils=(x,y,sign)=>`M${x} ${y} `+`a10 10 0 0 ${sign} 0 20 `.repeat(4);
    const series=x=>`M${x} 60h22v-8h48v16h-48v-8m48 0h22 `+"a7 7 0 0 1 14 0 ".repeat(4)+"h32";
    const text=(x,y,s,c="#314969")=>`<text x="${x}" y="${y}" fill="${c}">${s}</text>`;
    const label=short?"短接":open?"开路":"ZL";
    return `<svg viewBox="0 0 820 260" role="img" aria-label="一次和二次上端同名，${label}，${real?"含绕组与并联励磁支路":"理想变压器"}">
    <g fill="none" stroke="#425978" stroke-width="2.5" stroke-linejoin="round">
      <path d="M55 115V60H110 ${real?series(110):"H290"} M290 60H400V95 ${coils(400,95,1)} M400 175V210H55V155"/>
      <circle cx="55" cy="135" r="20"/><path d="M42 135q6-16 13 0t13 0" stroke="#235deb"/>
      <path d="M450 95V60H520 ${real?series(520):"H700"} M700 60H755 M450 175V210H755 ${coils(450,95,0)}"/>
      <path d="M422 85v100M428 85v100" stroke="#8b9cb2" stroke-width="4"/>
      ${real?`<path d="M275 60v52h-9v46h18v-46h-9m0 46v52 M328 60v35 ${coils(328,95,1)} M328 175v35" stroke="#8158bf"/>
        <g fill="#425978">${[275,328].map(x=>`<circle cx="${x}" cy="60" r="3"/><circle cx="${x}" cy="210" r="3"/>`).join("")}</g>`:""}
      <path stroke="#008566" d="M755 60${open?"v46M755 164v46":short?"v150":"v49h-10v52h20v-52h-10m0 52v49"}"/>
      ${open?'<circle cx="755" cy="110" r="4"/><circle cx="755" cy="160" r="4"/>':""}
    </g>
    <g fill="#235deb"><circle cx="388" cy="89" r="5"/><circle cx="462" cy="89" r="5"/>
      <path d="M100 60l-13-6v12zM509 60l-13-6v12z"/></g>
    <g text-anchor="middle" font-size="18" font-weight="550">
      ${text(84,42,"I₁") }${text(491,42,"I₂") }${text(425,39,txNumber(d.a)+" : 1","#235deb")}
      ${real?text(156,37,"R₁")+text(230,37,"jX₁")+text(566,37,"R₂")+text(640,37,"jX₂")+
        text(241,141,"Rc","#8158bf")+text(306,141,"jXm","#8158bf"):""}
      ${text(78,96,"+")}${text(78,186,"−")}${text(730,91,"+")}${text(730,190,"−")}
      ${text(110,142,"U₁") }${text(670,142,"U₂") }${text(794,141,label,"#008566")}
      ${text(200,242,"一次侧　"+format(d.point.u1,"V"),"#235deb")}
      ${text(620,242,"二次侧　"+format(d.point.u2,"V"),"#008566")}
    </g></svg>`;
}

function txReadout(v,d) {
    const p=d.point, ph=d.signals;
    const cells=items=>items.map(([title,value])=>`<div><small>${title}</small><b>${value}</b></div>`).join("");
    const row=(k,u,i,w,q)=>`<tr><th>${k}</th><td>${format(u,"V")} ∠ ${txAngle(ph[k==="一次"?0:1])}</td>
        <td>${format(i,"A")} ∠ ${txAngle(ph[k==="一次"?2:3])}</td><td>${format(w,"W")}</td><td>${format(q,"var")}</td></tr>`;
    return `<div class="tx-card">
        <div class="apart"><h2>${v.model==="real"?"稳态等效电路":"理想变压器"}</h2>
            <span class="tx-pass">功率守恒通过</span></div>
        ${d.limit?`<div class="tx-warn">低压短路　允许上限 ${format(d.limit,"V")}　·　实际施加 ${format(p.u1,"V")}</div>`:""}
        <div class="tx-paper">${txDiagram(v,d)}</div>
        <p>● 上端同名，电压上正下负。I₁ 流入、I₂ 流出同名端。以 U₁ 为 0°，读数为余弦有效值。</p>
        <div class="tx-stats">${cells([["输出电压 U₂",format(p.u2,"V")],["输出电流 I₂",format(p.i2,"A")],
            ["输出功率 P₂",format(p.p2,"W")],["效率 η",txPercent(p.eta)]])}</div>
        <div class="tx-scroll"><table><thead><tr><th>端口</th><th>电压 ∠ 相角</th><th>电流 ∠ 相角</th><th>有功</th><th>无功</th></tr></thead>
        <tbody>${row("一次",p.u1,p.i1,p.p1,d.q1)}${row("二次",p.u2,p.i2,p.p2,d.q2)}</tbody></table></div>
        <div class="tx-stats tx-minor">${cells([["铜损",format(p.copper,"W")],["铁损",format(p.iron,"W")],
            ["调整率",txPercent(d.regulation)],["负载率 β",txPercent(d.beta)],["|U₁| / |U₂|",txNumber(d.ratioU)],
            ["|I₂| / |I₁|",txNumber(d.ratioI)],["二次 ZL",txZ(d.z)],["折至一次 Z′L",txZ(d.reflected)]])}</div>
        ${d.beta>100.000001?'<div class="tx-warn">二次电流超过额定值。该工作点仅用于稳态计算，未模拟温升。</div>':""}
    </div>`;
}

const txSeries={u1:["一次电压","V"],u2:["二次电压","V"],i1:["一次电流","A"],i2:["二次电流","A"],
    p1:["输入功率","W"],p2:["输出功率","W"],eta:["效率","%"],copper:["铜损","W"],iron:["铁损","W"]};

export function txPlots(mode,d) {
    const keys={open:["u2","i1","p1","iron"],short:["i1","i2","p1","copper"],
        eff:["eta","p2","copper","iron"]}[mode]||["u2","i2","p2","eta"];
    const colors=["#235deb","#008566","#c57312","#8056c1"];
    function chart(key,i) {
        const [name,unit]=txSeries[key], color=colors[i];
        const points=d.samples.filter(p=>p[key]!=null);
        const label=`<h3 style="color:${color}">${name} / ${unit}</h3>`;
        if(points.length<2) return `<div>${label}<p>有效采样点不足或该量无定义</p></div>`;
        const end=d.samples.at(-1).x, vals=points.map(p=>p[key]);
        const high=Math.max(...vals), low=Math.min(...vals);
        const spread=high-low, pad=spread>1e-10*high?spread*.14:high*.1||1;
        const bottom=Math.max(0,low-pad), top=high+pad;
        const x=p=>58+236*p.x/end, y=p=>137-116*(p[key]-bottom)/(top-bottom);
        const tick=(x,y,v,anchor)=>`<text x="${x}" y="${y}" text-anchor="${anchor}">${txNumber(v,4)}</text>`;
        const mark=d.point;
        return `<div>${label}<svg viewBox="0 0 312 172" role="img" aria-label="${name}随${d.axis}变化">
            <g stroke="#dce5f1"><path d="M58 21H294M58 79H294M58 137H294M58 21V137"/></g>
            <g font-size="12" fill="#687b94">${tick(53,25,top,"end")}${tick(53,83,(top+bottom)/2,"end")}
            ${tick(53,141,bottom,"end")}${tick(58,157,0,"middle")}${tick(176,157,end/2,"middle")}${tick(294,157,end,"end")}</g>
            <polyline fill="none" stroke="${color}" stroke-width="2.4" points="${points.map(p=>x(p)+","+y(p)).join(" ")}"/>
            ${mark[key]!=null && mark.x<=end?`<circle cx="${x(mark)}" cy="${y(mark)}" r="4.5" stroke="white" stroke-width="1.5" fill="${color}"/>`:""}
            ${points.map(p=>`<rect x="${x(p)-2}" y="20" width="4" height="119" fill="transparent"><title>${d.axis}　${txNumber(p.x)}&#10;${name}　${txNumber(p[key])} ${unit}</title></rect>`).join("")}
        </svg></div>`;
    }
    const best=mode==="eff"?d.samples.filter(p=>p.eta!=null).sort((a,b)=>b.eta-a.eta)[0]:null;
    return `<div class="tx-card"><div class="apart"><h2>实验曲线</h2><small>横轴　${d.axis}　·　圆点为当前值</small></div>
        <div class="tx-charts">${keys.map(chart).join("")}</div>
        ${best?`<p>采样最高效率 ${txPercent(best.eta)}，对应负载率 ${txPercent(best.x)}。峰值精度受采样间隔限制。</p>`:""}
        ${d.warning?`<div class="tx-warn">${esc(d.warning)}</div>`:""}</div>`;
}

function txSteps(v,d) {
    const p=d.point, mag=k=>Math.hypot(d.signals[k].re,d.signals[k].im);
    const intro={
        ratio:"保持匝数和负载不变，逐步升高一次电压。理想时电压比与反向电流比都等于匝数比，实际时励磁电流和绕组压降会改变端口比值。",
        open:"二次开路，I₂ = 0。一次电流只供给励磁支路，空载输入功率等于铁损与一次铜损之和。",
        short:"二次短接，U₂ = 0。由单位电压下两侧电流反算限流电压，取两者和 10% U₁N 中的最小值。输入功率以铜损为主时可近似估计铜损，本实验仍按内部电压计入铁损。",
        load:"固定一次电压和阻抗角，负载导纳从零扫到设定值的 150%。100% 对应输入的阻抗，导纳百分比与实际负载率不同。容性负载可能使端电压升高，调整率为负。",
        eff:"固定功率因数，按 β = |I₂| / I₂N 扫描。由 |U₂ + Zout I₂| = |U₂₀| 反求较高的端电压解和对应负载，再逐点求解。轻载时铁损占比较大，电流增加会使铜损增大。"
    };
    const theory=v.model==="real"?"Zout = Z₂ + (Z₁ ∥ Rc ∥ jXm) / a²。":"Zout = 0 Ω。";
    return `<div class="tx-card tx-steps"><h2>计算过程与原理</h2>
        <p>${intro[v.mode]}${v.mode==="eff"?theory:""}</p>
        <p>① a = N₁ / N₂ = ${txNumber(d.a)}。Z′L = a² ZL = ${txZ(d.reflected)}。${v.model==="ideal"?
        "U₂ = U₁ / a，I₁ = I₂ / a，无励磁电流与损耗。":
        "一次串联 Z₁ = R₁ + jX₁，二次 Z₂ = R₂ + jX₂ 折至一次为 a² Z₂。Rc ∥ jXm 接在内部电压 E₁ 两端。交流节点法求解 E₁ = U₁ − I₁Z₁，I₀ = E₁(1/Rc − j/Xm)，I₁ = I₀ + I₂/a，U₂ = E₁/a − I₂Z₂。"}</p>
        <p>② |E₁| = ${format(mag(5),"V")}，|I₀| = ${format(mag(4),"A")}。S = UI*，有功取实部，无功取虚部。铜损 ${v.model==="real"?"|I₁|²R₁ + |I₂|²R₂ = ":""}${format(p.copper,"W")}，铁损 ${v.model==="real"?"|E₁|²/Rc = ":""}${format(p.iron,"W")}。</p>
        <p>③ P₁ = P₂ + 铜损 + 铁损 ≈ ${txNumber(p.p2)} + ${txNumber(p.copper)} + ${txNumber(p.iron)} = ${txNumber(p.p1)} W（分项已舍入）。η = P₂ / P₁ = ${txPercent(p.eta)}。复功率残差 ${txNumber(d.balance,3)} VA。</p>
        <p>④ 同一输入电压下，空载 |U₂₀| = ${format(d.u20,"V")}。调整率 = (|U₂₀| − |U₂|) / |U₂| = ${txPercent(d.regulation)}。零幅值无相角，分母为零时显示 —。</p></div>`;
}
