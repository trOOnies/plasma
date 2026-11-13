// The header's "New" dropdown closes on a click outside it or on Escape.
const newMenu = document.querySelector("details.add");

if (newMenu) {
  document.addEventListener("click", (event) => {
    if (newMenu.open && !newMenu.contains(event.target)) newMenu.open = false;
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && newMenu.open) {
      newMenu.open = false;
      newMenu.querySelector("summary").focus();
    }
  });
}
