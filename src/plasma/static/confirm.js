// A form with data-confirm asks first in a dialog, like "Delete this plan? Its titles stay
// in your library." The question becomes the heading and the rest the text below it. The
// confirm button repeats the label of the button that sent the form.
const confirmDialog = document.querySelector(".confirm-dialog");
let pending = null;

document.addEventListener("submit", (event) => {
  const form = event.target;
  if (!form.matches("form[data-confirm]")) return;
  if (pending?.confirmed && pending.form === form) {
    pending = null;
    return;
  }
  event.preventDefault();
  const [question, ...rest] = form.dataset.confirm.split(/(?<=\?)\s+/);
  confirmDialog.querySelector("h2").textContent = question;
  confirmDialog.querySelector("p").textContent = rest.join(" ");
  confirmDialog.querySelector("p").hidden = rest.length === 0;
  confirmDialog.querySelector('[value="confirm"]').textContent =
    event.submitter?.textContent.trim() || "Confirm";
  pending = { form, submitter: event.submitter, confirmed: false };
  confirmDialog.returnValue = "";
  confirmDialog.showModal();
});

confirmDialog.addEventListener("close", () => {
  if (!pending) return;
  if (confirmDialog.returnValue !== "confirm") {
    pending = null;
    return;
  }
  pending.confirmed = true;
  pending.form.requestSubmit(pending.submitter);
});

// closedby="any" (a click outside closes the dialog) for browsers without it (Safari). The press
// has to start outside too, so selecting text past the edge doesn't close it.
if (!("closedBy" in HTMLDialogElement.prototype)) {
  const outside = (event) => {
    const dialog = event.target;
    if (!(dialog instanceof HTMLDialogElement) || dialog.getAttribute("closedby") !== "any") return false;
    const box = dialog.getBoundingClientRect(); // a click on the backdrop targets the dialog too
    return event.clientX < box.left || event.clientX > box.right
      || event.clientY < box.top || event.clientY > box.bottom;
  };
  let pressedOutside = false;
  document.addEventListener("pointerdown", (event) => { pressedOutside = outside(event); });
  document.addEventListener("click", (event) => {
    if (pressedOutside && outside(event)) event.target.close();
  });
}
