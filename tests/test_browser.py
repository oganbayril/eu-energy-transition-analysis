"""The built page (site/) in a real browser, without a window.

Uses choreographer and the Edge or Chrome on this computer. The page is served
from this computer, so no internet is needed.
"""
import asyncio
import functools
import http.server
import json
import re
import threading
import time

import choreographer
import pytest
from choreographer.browsers.chromium import Chromium
from choreographer.errors import ChromeNotFoundError

from build_site import SITE_DIR
from utils import data_palette as dp

DESKTOP, PHONE = (1280, 900), (390, 844)
PAGE = (SITE_DIR / "index.html").read_text(encoding="utf-8")
TOPICS = {topic: re.findall(r'id="chart-(\w+)"', section)
          for topic, section in re.findall(r'<section id="topic-(\w+)".*?>(.*?)</section>', PAGE, flags=re.DOTALL)}

# Runs before the page's own scripts, so no early error is missed.
COLLECT_ERRORS = """
window.pageErrors = [];
addEventListener("error", e => pageErrors.push(e.message || "failed to load " + e.target.src), true);
addEventListener("unhandledrejection", e => pageErrors.push(String(e.reason)));
document.addEventListener("securitypolicyviolation", e => pageErrors.push("CSP blocked " + e.blockedURI));
const consoleError = console.error;
console.error = (...args) => { pageErrors.push(args.join(" ")); consoleError(...args); };
"""


class VisitorsBrowser(Chromium):
    """Without a setting of choreographer that a visitor's browser does not have."""

    def get_cli(self):
        return [part for part in super().get_cli() if part != "--disable-web-security"]


class Server(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class Page:
    """Small synchronous wrapper around one browser tab."""

    def __init__(self, runner, tab, url):
        self.runner, self.tab, self.url = runner, tab, url

    def command(self, name, **params):
        reply = self.runner.run(asyncio.wait_for(self.tab.send_command(name, params=params), 20))
        assert "error" not in reply, reply
        return reply["result"]

    def js(self, code):
        """Run JavaScript in the page and return its value."""
        reply = self.command("Runtime.evaluate", expression=code, awaitPromise=True, returnByValue=True)
        assert "exceptionDetails" not in reply, reply
        return reply["result"].get("value")

    def wait_for(self, condition, seconds=15):
        end = time.time() + seconds
        while time.time() < end:
            if self.js(f"Boolean({condition})"):
                return
            time.sleep(0.02)
        pytest.fail(f"still not true after {seconds} s: {condition}; errors: {self.js('window.pageErrors')}")

    def resize(self, size):
        width, height = size
        self.command("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1,
                     mobile=width < 600)
        self.command("Emulation.setTouchEmulationEnabled", enabled=width < 600, maxTouchPoints=2)

    def prefer(self, theme):
        """The light or dark setting of the visitor's computer."""
        self.command("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": theme}])

    def open(self, size=DESKTOP, theme="light"):
        """Load the page with this window size and this setting on the visitor's computer."""
        self.go_to("about:blank")
        self.resize(size)
        self.prefer(theme)
        self.go_to(self.url)
        self.wait_for_topic("yoy")

    def go_to(self, url):
        self.command("Page.navigate", url=url)
        self.wait_for(f'location.href === "{url}" && document.readyState === "complete"')

    def click(self, selector):
        self.js(f"document.querySelector({json.dumps(selector)}).click()")

    def show(self, topic):
        self.click(f"[data-topic-button={topic}]")
        self.wait_for_topic(topic)

    def wait_for_topic(self, topic):
        """Every chart of the topic is drawn, and as wide as its place."""
        self.wait_for(f"""{json.dumps(TOPICS[topic])}.every(name => {{ const chart = document.getElementById("chart-" + name);
            return chart.querySelector(".cartesianlayer .trace")
                && Math.abs(chart._fullLayout.width - chart.clientWidth) <= 1; }})""")

    def mouse(self, *events):
        """Real mouse events, each a type and a place in the window."""
        for kind, x, y in events:
            self.command("Input.dispatchMouseEvent", type=kind, x=x, y=y, clickCount=1,
                         button="none" if kind == "mouseMoved" else "left")

    def zoom(self, name):
        """Drag sideways over the chart. Returns the years on it afterwards."""
        before = self.years(name)
        x, y = self.middle(name)
        self.command("Input.dispatchMouseEvent", type="mousePressed", x=x - 80, y=y, button="left", clickCount=1)
        for to in (x - 40, x, x + 40):
            self.command("Input.dispatchMouseEvent", type="mouseMoved", x=to, y=y, button="left", buttons=1)
        self.command("Input.dispatchMouseEvent", type="mouseReleased", x=x + 40, y=y, button="left", clickCount=1)
        self.wait_for(f'document.getElementById("chart-{name}")._fullLayout.xaxis.range[0] !== {before[0]}')
        return self.years(name)

    def years(self, name):
        return self.js(f'document.getElementById("chart-{name}")._fullLayout.xaxis.range')

    def middle(self, name):
        """The middle of the plot in window coordinates, after scrolling to it."""
        return self.js(f"""(() => {{ const plot = document.querySelector("#chart-{name} .nsewdrag");
            plot.scrollIntoView({{block: "center", behavior: "instant"}});
            const r = plot.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }})()""")

    def bar(self, name):
        """The middle of the fifth bar, after scrolling to the chart."""
        self.middle(name)
        return self.js(f"""(() => {{ const bars = document.querySelectorAll("#chart-{name} .bars path");
            const r = bars[4].getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }})()""")


@pytest.fixture(scope="module")
def tab():
    """One browser and one local web server for all tests in this file."""
    handler = functools.partial(Server, directory=str(SITE_DIR))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with asyncio.Runner() as runner:
            try:
                browser = choreographer.Browser(browser_cls=VisitorsBrowser, headless=True)
            except ChromeNotFoundError:
                pytest.skip("needs Edge or Chrome")
            runner.run(browser.open())
            try:
                page = Page(runner, runner.run(browser.create_tab("about:blank")),
                            f"http://127.0.0.1:{server.server_port}/")
                page.command("Page.enable")
                page.command("Page.addScriptToEvaluateOnNewDocument", source=COLLECT_ERRORS)
                yield page
            finally:
                runner.run(browser.close())
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture
def page(tab):
    """The page freshly loaded in light mode, with no saved choices and no error during the test."""
    tab.open()
    yield tab
    errors = tab.js("pageErrors")
    tab.js("localStorage.clear()")
    assert errors == []


# --- drawing -----------------------------------------------------------------

def test_the_page_uses_only_its_own_files(page):
    for topic in TOPICS:
        page.show(topic)
    hosts = page.js("""[...new Set(performance.getEntriesByType("resource")
                        .filter(r => r.name.startsWith("http")).map(r => new URL(r.name).hostname))]""")
    assert hosts == ["127.0.0.1"]


@pytest.mark.parametrize("width", [320, 390, 480, 600, 601, 768, 900, 980, 1280])
def test_every_topic_fits_the_window(page, width):
    """No text of a chart is cut off, on top of other text or under the toolbar, and nothing sticks out sideways."""
    page.open((width, 900))
    for topic, names in TOPICS.items():
        page.show(topic)
        assert page.js("document.documentElement.scrollWidth <= innerWidth"), topic
        for name in names:
            cut, covered = page.js(f"""(() => {{
                const chart = document.getElementById("chart-{name}"), box = chart.getBoundingClientRect();
                const texts = [...chart.querySelectorAll("svg text")].map(t => [t.textContent, t.getBoundingClientRect()])
                    .filter(([, r]) => r.width);
                const cut = texts.filter(([, r]) => r.left < box.left - 0.5 || r.right > box.right + 0.5
                    || r.top < box.top - 0.5 || r.bottom > box.bottom + 0.5);
                const buttons = [...chart.querySelectorAll(".modebar-btn")].map(b => ["button", b.getBoundingClientRect()]);
                const covered = texts.filter(([, a], i) => [...texts, ...buttons].some(([, b], j) => i < j
                    && a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 3 && b.top < a.bottom - 3));
                return [cut, covered].map(list => list.map(([text]) => text)); }})()""")
            assert (cut, covered) == ([], []), name


def test_foreign_scripts_are_blocked(tab):
    """The security policy is really in force: a script that is not part of the page does not run."""
    tab.open()
    tab.js("""(() => { const script = document.createElement("script"); script.textContent = "window.foreign = 1";
              document.body.append(script); })()""")
    assert tab.js("window.foreign") is None
    tab.wait_for('pageErrors.some(error => error.startsWith("CSP blocked"))')


# --- topics --------------------------------------------------------------------

def test_one_topic_at_a_time(page):
    visible = '[...document.querySelectorAll("main section")].filter(s => s.offsetParent).map(s => s.id)'
    pressed = '[...document.querySelectorAll("[data-topic-button][aria-pressed=true]")].map(b => b.dataset.topicButton)'
    assert (page.js(visible), page.js(pressed)) == (["topic-yoy"], ["yoy"])
    page.show("gap")
    assert (page.js(visible), page.js(pressed)) == (["topic-gap"], ["gap"])


def test_quick_clicks_end_at_the_last_topic(page):
    page.js('for (const button of document.querySelectorAll("[data-topic-button]")) button.click()')
    page.wait_for_topic("reality")
    assert page.js('document.getElementById("topic-reality").hidden') is False


def test_a_hidden_chart_follows_the_window_when_it_is_shown_again(page):
    page.show("gap")
    page.resize((900, 900))
    page.show("yoy")  # waits until the charts are as wide as their places
    page.show("gap")


# --- values, zoom and scrolling ------------------------------------------------

def test_hover_shows_the_value(page):
    x, y = page.bar("yoy_renewable")
    page.mouse(("mouseMoved", x - 3, y), ("mouseMoved", x, y))
    page.wait_for('document.querySelector("#chart-yoy_renewable .hoverlayer .hovertext")')
    assert "2010" in page.js('document.querySelector("#chart-yoy_renewable .hoverlayer").textContent')


def test_the_wheel_scrolls_the_page(page):
    x, y = page.middle("yoy_renewable")
    before, years = page.js("scrollY"), page.years("yoy_renewable")
    page.command("Input.dispatchMouseEvent", type="mouseWheel", x=x, y=y, deltaX=0, deltaY=-200)
    page.wait_for(f"scrollY < {before}")
    assert page.years("yoy_renewable") == years


def test_one_finger_scrolls_the_page_and_a_tap_shows_the_value(page):
    page.open(PHONE)
    x, y = page.middle("yoy_renewable")
    before, years = page.js("scrollY"), page.years("yoy_renewable")
    page.command("Input.dispatchTouchEvent", type="touchStart", touchPoints=[{"x": x, "y": y}])
    for step in range(1, 11):
        page.command("Input.dispatchTouchEvent", type="touchMove", touchPoints=[{"x": x, "y": y + 20 * step}])
    page.command("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[])
    page.wait_for(f"scrollY < {before} - 100")
    assert page.years("yoy_renewable") == years

    x, y = page.bar("yoy_renewable")
    page.command("Input.synthesizeTapGesture", x=x, y=y)
    page.wait_for('document.querySelector("#chart-yoy_renewable .hoverlayer .hovertext")')


# --- theme and layout ----------------------------------------------------------

def chart_is(name, theme):
    """In this theme's colours: the page, and the lines or bars."""
    return (f'(() => {{ const chart = document.getElementById("chart-{name}"); '
            f'return chart._fullLayout.paper_bgcolor === "{dp.TOKENS[theme]["paper"]}" '
            f'&& chart._fullData.some(trace => trace.line?.color === "{dp.categorical(theme)[0]}"); }})()')


def test_theme_switch_keeps_the_zoom_and_the_hidden_lines(page):
    page.show("rolling")
    years = page.zoom("rolling_share")
    france = """[...document.querySelectorAll("#chart-rolling_share .legendtoggle")][1]"""
    x, y = page.js(f"(() => {{ const r = {france}.getBoundingClientRect(); return [r.x + 10, r.y + r.height / 2]; }})()")
    page.mouse(("mouseMoved", x, y), ("mousePressed", x, y), ("mouseReleased", x, y))
    hidden = """(document.getElementById("chart-rolling_share")._fullData[1].visible === "legendonly")"""
    page.wait_for(hidden)
    page.click("[data-theme-button=dark]")
    page.wait_for(chart_is("rolling_share", "dark"))
    assert page.years("rolling_share") == years
    assert page.js(hidden)


def test_theme_reaches_a_hidden_chart_when_it_is_shown(page):
    page.show("phaseout")
    page.wait_for(chart_is("germany_indexed", "light"))
    page.show("yoy")
    page.click("[data-theme-button=dark]")
    page.show("phaseout")
    page.wait_for(chart_is("germany_indexed", "dark"))


def test_theme_choice_is_remembered_and_system_follows_the_computer(page):
    page.click("[data-theme-button=dark]")
    page.open()
    assert page.js("document.documentElement.dataset.theme") == "dark"
    page.show("phaseout")
    page.wait_for(chart_is("germany_indexed", "dark"))
    page.click("[data-theme-button=system]")
    page.wait_for(chart_is("germany_indexed", "light"))
    page.prefer("dark")
    page.wait_for(chart_is("germany_indexed", "dark"))


def test_turning_the_phone_changes_the_layout(page):
    """Upright, the legend lies at the foot of the chart."""
    at_the_foot = '(document.getElementById("chart-germany_indexed")._fullLayout.legend.yref === "container")'
    page.open(PHONE)
    page.show("phaseout")
    assert page.js(at_the_foot)
    page.resize((844, 390))
    page.wait_for(f"!{at_the_foot}")
    page.resize(PHONE)
    page.wait_for(at_the_foot)
