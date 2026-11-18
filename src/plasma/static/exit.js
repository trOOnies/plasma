// Changes made with a button are saved as they happen. Only an open form holds anything
// unsaved: the exit button saves it before leaving, and leaving any other way asks first.
// The exit button asks for confirmation in a dialog before stopping the app. The dialog's
// closedby="any" lets a click on the backdrop or Esc cancel it.
const exitForm = document.querySelector(".exit-form");
const exitDialog = document.querySelector(".exit-dialog");
const openForm = document.querySelector("form.stacked");

// Resolves to true when it is fine to leave, false when the open form needs fixing first.
let saveOpenForm = async () => true;

if (openForm) {
  const serialize = () => new URLSearchParams(new FormData(openForm));
  const initial = serialize().toString();
  let handled = false;

  openForm.addEventListener("submit", () => {
    handled = true;
  });

  window.addEventListener("beforeunload", (event) => {
    if (!handled && serialize().toString() !== initial) event.preventDefault();
  });

  saveOpenForm = async () => {
    handled = true;
    const body = serialize();
    if (body.toString() === initial) return true;
    try {
      const response = await fetch(openForm.action, { method: "POST", body });
      if (response.ok) return true;
    } catch {
      // Fall through and submit normally, so any problem shows on the page.
    }
    openForm.requestSubmit();
    return false;
  };
}

exitForm.addEventListener("submit", (event) => {
  event.preventDefault();
  exitDialog.returnValue = "";
  exitDialog.showModal();
});

exitDialog.addEventListener("close", async () => {
  if (exitDialog.returnValue !== "exit") return;
  if (await saveOpenForm()) exitForm.submit();
});
