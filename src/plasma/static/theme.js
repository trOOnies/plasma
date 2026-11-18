// The header's sun/moon button switches between dark and light mode. The choice is saved
// right away without reloading, so anything typed into an open form stays where it is.
// Switching back to the system's own mode forgets the choice, so the app follows the system
// again; a saved choice is never dropped any other way, even when the system later matches.
const themeForm = document.querySelector(".theme-form");

if (themeForm) {
  const root = document.documentElement;
  const meta = document.querySelector('meta[name="color-scheme"]');
  const systemDark = matchMedia("(prefers-color-scheme: dark)");
  const system = () => (systemDark.matches ? "dark" : "light");
  const current = () => root.dataset.theme || system();

  themeForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const target = current() === "dark" ? "light" : "dark";
    const theme = target === system() ? "system" : target;
    if (theme === "system") delete root.dataset.theme;
    else root.dataset.theme = theme;
    if (meta) meta.content = theme === "system" ? "light dark" : theme;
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
