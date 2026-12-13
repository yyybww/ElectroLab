export default function ({parentElement}) {
    const dialog = parentElement.querySelector("dialog");
    parentElement.querySelector("#guide").onclick = () => dialog.showModal();
    parentElement.querySelector("#close").onclick = () => dialog.close();
    dialog.onclick = event => {
        const bounds = dialog.getBoundingClientRect();
        if (event.clientX < bounds.left || event.clientX > bounds.right ||
            event.clientY < bounds.top || event.clientY > bounds.bottom) dialog.close();
    };
}
