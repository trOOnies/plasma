// Changes made with a button are saved as they happen. Only an open form holds anything
// unsaved: the exit button saves it before leaving, and leaving any other way asks first.
// The exit button asks for confirmation in a dialog before stopping the app.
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

// Clicking the dimmed backdrop around the dialog cancels.
exitDialog.addEventListener("click", (event) => {
  const box = exitDialog.getBoundingClientRect();
  const outside = event.clientX < box.left || event.clientX > box.right
    || event.clientY < box.top || event.clientY > box.bottom;
  if (event.target === exitDialog && outside) exitDialog.close();
});

exitDialog.addEventListener("close", async () => {
  if (exitDialog.returnValue !== "exit") return;
  if (await saveOpenForm()) exitForm.submit();
});
