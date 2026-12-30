// Runs before the page is drawn, so it never flashes in the wrong colours.
(function () {
  let choice = "system";
  try { choice = localStorage.getItem("eu-energy-theme") || "system"; } catch (e) {}
  const dark = choice === "dark" ||
    (choice === "system" && matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.dataset.theme = dark ? "dark" : "light";
})();
