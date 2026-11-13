// The header's sun/moon button switches between dark and light mode. The choice is saved
// right away without reloading, so anything typed into an open form stays where it is.
const themeForm = document.querySelector(".theme-form");

if (themeForm) {
  const root = document.documentElement;
  const current = () => root.dataset.theme
    || (matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark");

  themeForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const theme = current() === "dark" ? "light" : "dark";
    root.dataset.theme = theme;
    try {
      const response = await fetch(themeForm.action, {
        method: "POST",
        body: new URLSearchParams({ theme }),
        redirect: "manual",
      });
      // A redirect comes back as an opaque response, which still means it was saved.
      if (response.ok || response.type === "opaqueredirect") return;
    } catch {
      // Fall through and post the form normally, so the choice is still saved.
    }
    themeForm.elements.theme.value = theme;
    themeForm.submit();
  });
}
