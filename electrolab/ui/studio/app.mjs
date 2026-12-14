import {blank,copy,documentText,History,isDevice,MAX_BYTES,normalize,parseDocument,removeItem,rowsOf,setNode,uid} from "./graph.mjs";
import {fromRows} from "./presets.mjs";
import {partLabel,titles,esc} from "./render.mjs";
import {mountCanvas} from "./canvas.mjs";

// 只接受最后一次选择的文件。手动编辑或关闭窗口后，旧的异步读取结果失效。
export function bindJsonFile(get,modalError) {
    const input=get("#file-input"), source=get("#source"), submit=get("#import"), note=get("#file-note");
    let revision=0;
    function update() {
        revision++;
        submit.disabled=!source.value.trim();
        note.textContent="";
        modalError("");
    }
    source.oninput=update;
    get("#modal").addEventListener("close",()=>{ revision++; });
    get("#browse").onclick=()=>input.click();
    input.onchange=async()=>{
        const file=input.files[0];
        if (!file) return;
        input.value="";
        source.value="";
        update();
        const pending=revision;
        note.textContent="正在读取文件…";
        try {
            if (file.size>MAX_BYTES) throw Error("文件不能超过 1 MiB。");
            const text=await file.text();
            if (pending!==revision) return;
            parseDocument(text);
            source.value=text;
            update();
            note.textContent="已读取「"+file.name+"」，点击「导入画布」应用。";
        } catch(error) {
            if (pending!==revision) return;
            note.textContent="";
            modalError(error.message);
        }
    };
    return text=>{ source.value=text; update(); };
}

function startEditor(root,initial,send) {
    const get=selector=>root.querySelector(selector);
    const cases=initial.cases, first=Object.keys(cases)[0];
    const h=new History(fromRows(first,cases[first]));
    const modal=get("#modal"), chooser=get("#case");
    const fingerprint=()=>JSON.stringify(rowsOf(h.doc));
    let last={fingerprint:fingerprint(),...initial.answer};
    let waiting=null, processed=null, noticeTimer, editing=null, savedTitle;
    const api={root,get,history:h,selection:null,select,notice,commit,refresh,edit,
        reading:()=>last?.fingerprint===fingerprint()?last:null,
        attachGround:(doc,p)=>{ normalize(doc); setNode(doc,p.id+".b","0"); }};
    const cv=mountCanvas(api);
    const selected=()=>h.doc.parts.find(p=>p.id===api.selection);
    function notice(message,error=false) {
        const el=get("#notice");
        clearTimeout(noticeTimer);
        el.hidden=false;
        el.textContent=message;
        el.classList.toggle("fail",error);
        noticeTimer=setTimeout(()=>{el.hidden=true;},error?5000:2400);
    }
    function popup(id,title) {
        get("#modal-title").textContent=title;
        for (const panel of modal.querySelectorAll(":scope > section,:scope > form"))
            panel.hidden=panel.id!==id;
        modal.querySelector(".modal-error").textContent="";
        if (!modal.open) modal.showModal();
    }
    function modalError(message) {
        modal.querySelector(".modal-error").textContent=message;
    }
    modal.querySelector(".dismiss").onclick=()=>modal.close();
    modal.onclose=()=>root.focus({preventScroll:true});
    get("#help").onclick=()=>popup("guide","使用指南");

    function status() {
        const answer=api.reading(), el=get("#status");
        const running=waiting && waiting.fingerprint===fingerprint();
        const dirty=!answer || running;
        // 同步隐藏旧的 Python 表格与图表，避免把前一次读数当成本次结果。
        const host=root.getRootNode().host || root;
        host.toggleAttribute("data-electrolab-draft",!!dirty);
        el.className=dirty?"":answer.error?"error":"ok";
        el.textContent=running?"正在求解":!h.doc.parts.length?"空白电路":
            !answer?"待仿真":answer.error?"检查接线":"仿真完成";
        el.title=answer?.error || "";
        get("#run").disabled=!!running;
    }
    function refresh() {
        const item=selected(), has=!!item, wire=h.doc.wires.find(w=>w.id===api.selection);
        const device=has && isDevice(item);
        get("#rotate").disabled=!has || item.kind==="J";
        get("#duplicate").disabled=get("#rotate").disabled;
        get("#delete").disabled=!has && !wire;
        get("#undo").disabled=!h.past.length;
        get("#redo").disabled=!h.future.length;
        get("#tips").hidden=has || !!wire;
        get("#picked").hidden=!get("#tips").hidden;
        get("#edit").hidden=!device;
        if (has || wire) {
            const node=k=>h.doc.labels[k];
            get("#item-title").textContent=wire?"导线":partLabel(item);
            get("#item-detail").textContent=wire ? "节点 "+node(wire.a)+" · 按删除键断开":
                device ? "参考方向　"+node(item.id+".a")+" → "+node(item.id+".b"):
                item.kind==="G"?"参考节点 0 · 0 V":"节点 "+node(item.id+".a");
        }
        const custom=chooser.querySelector("option[value='']");
        if (custom) {
            custom.textContent=h.doc.title;
            custom.hidden=Object.hasOwn(cases,h.doc.title);
            chooser.value=custom.hidden?h.doc.title:"";
        }
        chooser.title=h.doc.title;
        get("#reset").disabled=!chooser.value;
        get("#reset-table").disabled=!chooser.value;
        status();
        renderTable();
        cv.paint();
    }
    function select(id) { api.selection=id; refresh(); }
    function commit(doc,id=null) {
        get("#notice").hidden=true;
        try {
            h.commit(doc);
            select(id);
        } catch (error) { notice(error.message,true); }
    }
    function change(fn,id=api.selection) {
        cv.cancel();
        const doc=copy(h.doc);
        try { fn(doc); commit(doc,id); }
        catch (error) { notice(error.message,true); refresh(); }
    }
    function swap(doc,run=true) {
        cv.tool("select");
        commit(doc);
        cv.fit();
        if (run) simulate();
    }
    function back(forward) {
        get("#notice").hidden=true;
        cv.cancel();
        if (forward?h.redo():h.undo()) {
            select(null);
            cv.fit();
        }
    }
    function remove(id) {
        if (!id) return;
        change(d=>removeItem(d,id),null);
    }
    function duplicate() {
        const item=selected();
        if (!item || item.kind==="J") return;
        const doc=copy(h.doc);
        const p={...item};
        // 始终分配独立标识符和名称，副本不带原有导线。
        p.id=uid(doc.parts,"p");
        if (isDevice(p)) {
            let n=1;
            while (doc.parts.some(q=>q.name===p.kind+n)) n++;
            p.name=p.kind+n;
        }
        do {
            p.x+=p.rot%180?140:40;
            p.y+=p.rot%180?40:140;
        } while (doc.parts.some(q=>Math.hypot(q.x-p.x,q.y-p.y)<95));
        if (doc.parts.length>=300) return notice("已到元件数量上限。",true);
        doc.parts.push(p);
        cv.cancel();
        commit(doc,p.id);
        cv.fit();
    }
    function rotate() {
        if (!selected() || selected().kind==="J") return;
        change(doc=>{
            const p=doc.parts.find(q=>q.id===api.selection);
            p.rot=(p.rot+90)%360;
        });
    }
    function edit(id) {
        const p=h.doc.parts.find(p=>p.id===id);
        if (!p || !isDevice(p)) return;
        editing=id;
        get("#name").value=p.name;
        get("#value").value=p.value;
        get("#unit").textContent=p.kind==="R"?"阻值（Ω）":"电压（V）";
        get("#direction").textContent="参考方向　"+h.doc.labels[id+".a"]+" → "+h.doc.labels[id+".b"]+
            (p.kind==="R"?"　1 kΩ 填写 1000":"　起点为正参考端");
        popup("params","编辑"+titles[p.kind]);
        get("#value").focus();
        get("#value").select();
    }
    get("#params").onsubmit=e=>{
        e.preventDefault();
        const name=get("#name").value.trim(), value=get("#value").value.trim();
        if (!name || !value) return modalError("请输入名称和数值。");
        if (h.doc.parts.some(p=>p.name===name && p.id!==editing))
            return modalError("该元件名已经使用。");
        change(doc=>Object.assign(doc.parts.find(p=>p.id===editing),{name,value}),editing);
        modal.close();
    };
    function renderTable() {
        if (get("#table-panel").hidden) return;
        const list=get("#rows"), parts=h.doc.parts.filter(isDevice);
        get("#count").textContent=String(parts.length);
        const ids=parts.map(p=>p.id+p.kind).join(".");
        if (list.dataset.ids!==ids) {
            list.dataset.ids=ids;
            list.innerHTML=parts.map(p=>`<div class="fields" data-row="${p.id}">
                <div><span class="symbol ${p.kind}">${initial.symbols[p.kind]}</span><input data-field="name" maxlength="16"></div>
                <input data-field="a" maxlength="16"><input data-field="b" maxlength="16">
                <div><input data-field="value" maxlength="40"><small>${p.kind==="V"?"V":"Ω"}</small></div>
                <button title="删除元件">${initial.symbols.trash}</button></div>`).join("");
        }
        const rows=rowsOf(h.doc);
        [...list.children].forEach((row,i)=>{
            const data=rows[i], labels={name:"元件名",a:"起点",b:"终点",value:"数值"};
            for (const input of row.querySelectorAll("input")) {
                input.setAttribute("aria-label",data.name+" "+labels[input.dataset.field]);
                input.value=data[input.dataset.field];
                input.title=input.value;
            }
            row.querySelector("button").setAttribute("aria-label","删除 "+data.name);
        });
    }
    get("#rows").onchange=e=>{
        const id=e.target.closest("[data-row]").dataset.row;
        const field=e.target.dataset.field, value=e.target.value.trim();
        if (!value) { notice("内容不能为空，已还原。",true); renderTable(); return; }
        change(doc=>{
            if (field==="a" || field==="b") setNode(doc,id+"."+field,value);
            else doc.parts.find(p=>p.id===id)[field]=value;
        },id);
    };
    get("#rows").onclick=e=>{
        if (e.target.closest("button")) remove(e.target.closest("[data-row]").dataset.row);
    };
    get("#rows").onkeydown=e=>{
        if (e.key==="Enter" && !e.isComposing && e.target.tagName==="INPUT") {
            e.target.blur(); simulate();
        }
    };
    function showTable(table) {
        get("#table-panel").hidden=!table;
        get("#library-panel").hidden=table;
        root.classList.toggle("table-view",table);
        get("#table").setAttribute("aria-pressed",String(table));
        get("#library").setAttribute("aria-pressed",String(!table));
        renderTable();
    }
    get("#library").onclick=()=>showTable(false);
    get("#table").onclick=()=>showTable(true);
    get("#add-r").onclick=()=>cv.create("R",null,true);
    get("#add-v").onclick=()=>cv.create("V",null,true);

    chooser.add(new Option("自定义电路",""));
    for (const title of Object.keys(cases)) chooser.add(new Option(title,title));
    function reset() {
        if (chooser.value) swap(fromRows(chooser.value,cases[chooser.value]));
    }
    chooser.onchange=reset;
    get("#reset").onclick=get("#reset-table").onclick=reset;
    get("#new").onclick=()=>swap(blank(),false);
    get("#redo").onclick=()=>back(true);
    get("#undo").onclick=()=>back(false);
    get("#duplicate").onclick=duplicate;
    get("#rotate").onclick=rotate;
    get("#delete").onclick=()=>remove(api.selection);
    get("#edit").onclick=()=>edit(api.selection);
    get("#unselect").onclick=()=>{cv.cancel();select(null);};
    root.onkeydown=e=>{
        if (modal.open || e.isComposing || ["INPUT","TEXTAREA","SELECT"].includes(e.target.tagName)) return;
        const key=e.key.toLowerCase(), cmd=e.metaKey||e.ctrlKey;
        if (cmd && key==="z") back(e.shiftKey);
        else if (cmd && key==="y") back(true);
        else if (cmd && key==="d") duplicate();
        else if (cmd && key==="s") get("#save").click();
        else if (cmd || e.altKey) return;
        else if (key==="r") rotate();
        else if (key==="w") cv.tool("wire");
        else if (key==="h") cv.tool("pan");
        else if (key==="delete" || key==="backspace") remove(api.selection);
        else if (key==="escape") cv.escape();
        else return;
        e.preventDefault();
        e.stopPropagation();
    };

    function request(op,payload={}) {
        const token=crypto.randomUUID();
        send("request",{op,token,...payload});
        return token;
    }
    function simulate() {
        get("#notice").hidden=true;
        cv.cancel();
        const token=request("run",{rows:rowsOf(h.doc),title:h.doc.title});
        waiting={token,fingerprint:fingerprint()};
        status();
    }
    get("#run").onclick=simulate;
    get("#save").onclick=()=>{
        get("#title").value=h.doc.title;
        popup("save-form","保存电路");
        get("#title").select();
    };
    get("#save-form").onsubmit=e=>{
        e.preventDefault();
        const title=get("#title").value.trim();
        if (!title) return modalError("请输入电路名称。");
        savedTitle=title;
        request("save",{document:{...h.doc,title}});
    };
    get("#open").onclick=()=>{
        get("#files").textContent="正在读取存档…";
        popup("files","打开电路");
        request("list");
    };
    function listFiles(items) {
        const files=get("#files");
        files.replaceChildren();
        if (!items.length) files.textContent="还没有存档。点击「保存」记录当前电路。";
        for (const file of items) {
            const b=document.createElement("button");
            b.innerHTML=`<span>${esc(file.title)}</span><small>${esc(file.time)}</small>`;
            b.onclick=()=>request("load",{id:file.id});
            files.append(b);
        }
    }
    const setSource=bindJsonFile(get,modalError);
    get("#json").onclick=()=>{
        popup("json-panel","导入与导出 JSON");
        try {
            setSource(documentText(h.doc));
            get("#download").disabled=false;
        } catch(error) {
            setSource("");
            get("#download").disabled=true;
            modalError(error.message);
        }
    };
    get("#download").onclick=()=>{
        const contents=documentText(h.doc);
        const url=URL.createObjectURL(new Blob([contents],{type:"application/json"}));
        const a=document.createElement("a");
        a.href=url;
        a.download=h.doc.title.replace(/[\\/:*?"<>|]/g,"_")+".json";
        root.append(a); a.click(); a.remove();
        setTimeout(()=>URL.revokeObjectURL(url),30000);
    };
    function load(text) {
        try {
            const doc=parseDocument(text);
            modal.close();
            swap(doc);
        } catch(error) { modalError(error.message); }
    }
    get("#import").onclick=()=>load(get("#source").value);
    function update(data) {
        const answer=data.answer, reply=data.reply;
        if (waiting && answer.token===waiting.token) {
            last={...answer,fingerprint:waiting.fingerprint};
            waiting=null;
            refresh();
            if (answer.error && api.reading()) notice(answer.error,true);
        }
        if (!reply || processed===reply.token) return;
        processed=reply.token;
        if (reply.error) {
            if (modal.open) modalError(reply.error);
            else notice(reply.error,true);
        } else if (reply.op==="save") {
            modal.close();
            if (savedTitle && savedTitle!==h.doc.title) {
                h.doc={...h.doc,title:savedTitle};
                refresh();
            }
            notice("电路已保存，可通过「打开」读取");
        } else if (reply.op==="list") listFiles(reply.items);
        else if (reply.op==="load") load(JSON.stringify(reply.document));
    }
    refresh();
    cv.fit();
    return update;
}

// Streamlit 每次回传求解结果都会调用入口。复用当前画布、选择、视口与撤销栈。
export default function ({parentElement,data,setStateValue}) {
    const root=parentElement.querySelector("#studio");
    if (!root.receive) root.receive=startEditor(root,data,setStateValue);
    else root.receive(data);
}
