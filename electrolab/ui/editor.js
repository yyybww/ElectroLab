// 表格草稿仅在本页保留。切换案例、重置或运行时才提交整张表。
export default function ({parentElement, data, setStateValue}) {
    const get = selector => parentElement.querySelector(selector);
    const panel = get(".editor");
    if (panel.dataset.ready) return;
    panel.dataset.ready = "true";
    const chooser = get("#case");
    const rows = get("#rows");
    const dirty = () => { get("#dirty").textContent = "已修改，请运行仿真"; };
    const updateCount = () => { get("#count").textContent = rows.children.length; };

    function append({kind, name, a, b, value}) {
        const row = get("#part").content.firstElementChild.cloneNode(true);
        row.dataset.kind = kind;
        const symbol = row.querySelector(".symbol");
        symbol.classList.add(kind);
        symbol.innerHTML = data.symbols[kind];
        symbol.title = kind === "V" ? "直流电压源" : "电阻";
        row.querySelector(".unit").textContent = kind === "V" ? "V" : "Ω";
        row.querySelectorAll("input").forEach((field, i) => {
            field.value = [name, a, b, value][i];
            field.setAttribute("aria-label", name + " " + field.getAttribute("aria-label"));
            field.oninput = dirty;
            field.onkeydown = event => {
                if (event.key === "Enter" && !event.isComposing) submit();
            };
        });
        const remove = row.querySelector(".delete");
        remove.setAttribute("aria-label", "删除 " + name);
        remove.onclick = () => { row.remove(); updateCount(); dirty(); };
        rows.append(row);
        updateCount();
    }
    function render(parts) {
        rows.replaceChildren();
        parts.forEach(append);
        updateCount();
    }
    function readRows() {
        return [...rows.children].map(row => {
            const [name, a, b, value] = [...row.querySelectorAll("input")].map(field => field.value.trim());
            return {kind: row.dataset.kind, name, a, b, value};
        });
    }
    function add(kind) {
        const names = readRows().map(p => p.name);
        let i = 1;
        while (names.includes(kind + i)) i++;
        append({kind, name: kind + i, a: "", b: "0", value: kind === "R" ? 1000 : 5});
        rows.lastElementChild.querySelectorAll("input")[1].focus();
        dirty();
    }
    function submit() {
        get("#dirty").textContent = "";
        setStateValue("netlist", {title: chooser.value, rows: readRows(), time: Date.now()});
    }
    function reset() { render(data.cases[chooser.value]); submit(); }

    Object.keys(data.cases).forEach(title => chooser.add(new Option(title, title)));
    chooser.value = data.initial.title;
    render(data.initial.rows);
    chooser.onchange = reset;
    get("#reset").onclick = reset;
    get("#add-r").onclick = () => add("R");
    get("#add-v").onclick = () => add("V");
    get("#run").onclick = submit;
}
