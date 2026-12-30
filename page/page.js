// The charts by topic, and the colour theme. build_site.py puts the figures in #chart-data.
(function () {
  "use strict";
  const { charts, config } = JSON.parse(document.getElementById("chart-data").textContent);
  const THEME_KEY = "eu-energy-theme";
  const root = document.documentElement;
  const darkQuery = matchMedia("(prefers-color-scheme: dark)");
  const phoneQuery = matchMedia("(max-width: 600px)");
  const touchQuery = matchMedia("(pointer: coarse)");

  // ---- charts -------------------------------------------------------------
  let shown = document.querySelector("[data-topic-button][aria-pressed=true]").dataset.topicButton;
  const drawn = {};  // for each chart on the page: its theme and layout

  async function draw(gd, name, theme, size) {
    const { data, layouts } = charts[name];
    // Plotly changes what it is given, so it gets copies.
    const figure = structuredClone({ data: data[theme], layout: layouts[theme][size], config });
    if (touchQuery.matches) {
      // One finger scrolls the page instead of zooming the chart. A tap still shows the values.
      figure.layout.dragmode = false;
      for (const axis of ["xaxis", "yaxis"]) figure.layout[axis] = { ...figure.layout[axis], fixedrange: true };
    }
    // On a chart that is there already, this keeps the zoom and the lines hidden in the legend (uirevision).
    await Plotly.react(gd, figure);
  }

  // Bring the charts on screen up to date. The hidden ones wait until they are shown.
  async function refresh() {
    const theme = root.dataset.theme;
    const size = phoneQuery.matches ? "phone" : "wide";
    for (const gd of document.querySelectorAll(`#topic-${shown} .chart`)) {
      const name = gd.id.replace("chart-", "");
      const version = `${theme} ${size}`;
      try {
        if (drawn[name] !== version) {
          await draw(gd, name, theme, size);
          drawn[name] = version;
        } else if (Math.abs(gd._fullLayout.width - gd.clientWidth) > 1) {
          await Plotly.Plots.resize(gd);  // the window changed while this chart was hidden
        }
      } catch (error) {
        console.error(error);
        if (!drawn[name]) gd.textContent = "The chart could not be loaded. Please reload the page.";
      }
    }
  }
  // One change at a time, also when someone clicks quickly.
  let queue = Promise.resolve();
  function scheduleRefresh() {
    queue = queue.then(refresh).catch(error => console.error(error));
  }

  function showTopic(topic) {
    shown = topic;
    for (const button of document.querySelectorAll("[data-topic-button]")) {
      const chosen = button.dataset.topicButton === topic;
      button.setAttribute("aria-pressed", String(chosen));
      document.getElementById("topic-" + button.dataset.topicButton).hidden = !chosen;
    }
    scheduleRefresh();
  }

  // ---- theme --------------------------------------------------------------
  function storedChoice() {
    try { return localStorage.getItem(THEME_KEY) || "system"; } catch (e) { return "system"; }
  }
  function applyTheme(choice) {
    const dark = choice === "dark" || (choice === "system" && darkQuery.matches);
    root.dataset.theme = dark ? "dark" : "light";
    for (const button of document.querySelectorAll("[data-theme-button]")) {
      button.setAttribute("aria-pressed", String(button.dataset.themeButton === choice));
    }
    scheduleRefresh();
  }

  // ---- start --------------------------------------------------------------
  for (const button of document.querySelectorAll("[data-theme-button]")) {
    button.addEventListener("click", () => {
      try { localStorage.setItem(THEME_KEY, button.dataset.themeButton); } catch (e) {}
      applyTheme(button.dataset.themeButton);
    });
  }
  for (const button of document.querySelectorAll("[data-topic-button]")) {
    button.addEventListener("click", () => showTopic(button.dataset.topicButton));
  }
  darkQuery.addEventListener("change", () => applyTheme(storedChoice()));
  phoneQuery.addEventListener("change", scheduleRefresh);

  // Plotly is a deferred script, so it is ready at this event. It measures its
  // text when it draws, so the fonts have to be there first.
  addEventListener("DOMContentLoaded", () => {
    queue = document.fonts.load("13px Inter").catch(() => {});
    applyTheme(storedChoice());
  });
})();
