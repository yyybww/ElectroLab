export default function ({parentElement, data}) {
    const get = selector => parentElement.querySelector(selector);
    const drawing = get("#drawing");
    const viewport = get(".viewport");
    drawing.innerHTML = data.svg;
    const svg = drawing.querySelector("svg");
    get(".canvas").classList.toggle("bus", svg.getAttribute("aria-label").includes("母线"));
    get(".canvas").classList.toggle("bridge", svg.getAttribute("aria-label").includes("电桥"));
    const box = svg.viewBox.baseVal;
    let level = 1;
    function resize() {
        const height = viewport.clientHeight - parseFloat(getComputedStyle(viewport).paddingBottom);
        const fit = Math.min((viewport.clientWidth - 16) / box.width, (height - 10) / box.height);
        const ratio = Math.max(.01, fit * level);
        drawing.style.width = box.width * ratio + "px";
        drawing.style.height = box.height * ratio + "px";
        get("#scale").textContent = Math.round(level * 100) + "%";
        get("#out").disabled = level <= .5;
        get("#in").disabled = level >= Math.max(3, 1.5 / fit);
    }
    function zoom(value) {
        const x = (viewport.scrollLeft + viewport.clientWidth / 2 - drawing.offsetLeft) / drawing.offsetWidth;
        const y = (viewport.scrollTop + viewport.clientHeight / 2 - drawing.offsetTop) / drawing.offsetHeight;
        level = value;
        resize();
        viewport.scrollLeft = x * drawing.offsetWidth - viewport.clientWidth / 2;
        viewport.scrollTop = y * drawing.offsetHeight - viewport.clientHeight / 2;
    }
    get("#in").onclick = () => zoom(level * 1.25);
    get("#out").onclick = () => zoom(Math.max(.5, level / 1.25));
    get("#scale").onclick = get("#fit").onclick = () => zoom(1);
    const observer = new ResizeObserver(resize);
    observer.observe(viewport);
    resize();
    return () => observer.disconnect();
}
