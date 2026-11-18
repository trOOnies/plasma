// The header's "New" menu is a popover: the browser opens it from the button and closes it
// on an outside click or Esc. This keeps aria-expanded in step, which the button's open
// style uses, and places the menu where CSS anchor positioning isn't supported.
const addMenu = document.getElementById("add-menu");
const addTrigger = document.querySelector(".add-trigger");

if (addMenu && addTrigger) {
  addMenu.addEventListener("beforetoggle", (event) => {
    if (event.newState !== "open" || CSS.supports("position-area", "block-end")) return;
    // Below the button with right edges lined up, measured on the page so it scrolls with it.
    const box = addTrigger.getBoundingClientRect();
    addMenu.style.position = "absolute";
    addMenu.style.top = `${box.bottom + scrollY + 6}px`;
    addMenu.style.right = `${document.documentElement.clientWidth - box.right - scrollX}px`;
  });

  addMenu.addEventListener("toggle", (event) => {
    addTrigger.setAttribute("aria-expanded", String(event.newState === "open"));
  });
}
