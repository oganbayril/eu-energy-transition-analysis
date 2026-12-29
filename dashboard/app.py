import json
import sys
from contextlib import closing
from pathlib import Path

import streamlit as st

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Streamlit Cloud swaps in new files without restarting the server. If nobody has the
# page open at that moment, Python keeps the old utils modules in memory, and this file
# can crash against them. So forget them whenever a file has changed.
files = [*project_root.glob('utils/*.py'), *project_root.glob('database/energy.db')]
version = tuple(sorted((str(file), file.stat().st_mtime_ns) for file in files))
if getattr(sys.modules.get('utils'), 'version', None) != version:
    for name in [name for name in sys.modules if name.split('.')[0] == 'utils']:
        sys.modules.pop(name, None)
    import utils
    utils.version = version

from utils.charts import (
    chart_yoy_renewable_growth,
    chart_yoy_fossil_vs_renewable,
    chart_rolling_dependency,
    chart_rolling_renewable_share,
    chart_germany_indexed,
    chart_germany_gap,
    chart_archetype_renewable_share,
    chart_archetype_dependency,
    chart_archetype_rank,
    chart_eu_renewable_share_trend,
    chart_absolute_fossil_consumption,
    chart_country_scorecard,
)
from utils import data_palette as dp
from utils import queries
from utils.plot_theme import THEMES, variants

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="EU Energy Transition",
    page_icon=str(Path(__file__).parent / 'static' / 'favicon.png'),  # source: static/favicon.svg
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Light or dark, as chosen in the app settings. `theme` is the server's guess
# for the first paint; after that the watcher at the end of the page keeps the
# charts in step with the page in the browser, without a rerun.
theme = st.context.theme.type or 'light'

# Invisible watcher (no network, no rerun, no visible output). On every
# animation frame it reads the page background and the window width, marks
# <html data-chart-theme="light|dark"> for the CSS rules below, and swaps any
# chart that is not in the matching version (light/dark x wide/phone) with
# Plotly.react. uirevision keeps zoom and legend clicks across the swap.
_THEME_WATCH_JS = """
export default function(component) {
    const figures = component.data.figures;
    const root = document.documentElement;
    const page = () => document.querySelector('.stApp') || document.body;
    const luminance = css => {
        const [r, g, b] = css.match(/[\\d.]+/g).map(Number);
        return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    let frame;
    const tick = () => {
        const now = luminance(getComputedStyle(page()).backgroundColor) < 128 ? 'dark' : 'light';
        if (root.dataset.chartTheme !== now) root.dataset.chartTheme = now;
        const want = now + (window.innerWidth <= 480 ? '_phone' : '_wide');
        if (window.Plotly) {
            for (const gd of document.querySelectorAll('.js-plotly-plot')) {
                const meta = gd.layout && gd.layout.meta;
                if (!meta || !figures[meta.chart] || meta.variant === want || gd._themeBusy) continue;
                const fig = figures[meta.chart][want];
                const layout = structuredClone(fig.layout);
                if (layout.width === undefined && gd.layout.width) layout.width = gd.layout.width;
                if (layout.height === undefined && gd.layout.height) layout.height = gd.layout.height;
                gd._themeBusy = true;
                Promise.resolve(window.Plotly.react(gd, structuredClone(fig.data), layout, gd._context))
                    .catch(() => {})
                    .finally(() => { gd._themeBusy = false; });
            }
        }
        frame = requestAnimationFrame(tick);
    };
    tick();
    return () => cancelAnimationFrame(frame);
}
"""
_theme_watch = st.components.v2.component('theme_watch', js=_THEME_WATCH_JS)
_figures = {}


def show_chart(key, build, *args):
    """One chart: drawn for the server's theme guess, with all four versions
    (light/dark x wide/phone) handed to the watcher."""
    figs = variants(build, *args, chart=key)
    _figures[key] = {name: json.loads(fig.to_json()) for name, fig in figs.items()}
    st.plotly_chart(figs[f'{theme}_wide'], width='stretch', theme=None, key=key)


# - Big numbers in the heading font (Fraunces), as on oganbayril.com.
# - The footer link is quiet: muted text, accent on hover.
_muted = {t: dp.TOKENS[t]['muted'] for t in THEMES}
_accent = {t: dp.TOKENS[t]['accent'] for t in THEMES}
st.markdown(
    f"""<style>
    [data-testid='stMetricValue'] {{ font-family: Fraunces, serif; }}
    .site-link {{ font-size: 0.875rem; margin: 0; }}
    .site-link a, .site-link a:visited {{ color: {_muted[theme]}; }}
    html[data-chart-theme='light'] .site-link a {{ color: {_muted['light']}; }}
    html[data-chart-theme='dark'] .site-link a {{ color: {_muted['dark']}; }}
    html[data-chart-theme='light'] .site-link a:hover {{ color: {_accent['light']}; }}
    html[data-chart-theme='dark'] .site-link a:hover {{ color: {_accent['dark']}; }}
    </style>""",
    unsafe_allow_html=True,
)

# ── Data loading (cached) ─────────────────────────────────────────────────────
@st.cache_data(max_entries=1)
def load_all(version):  # a new version means new files, so the data is read again
    with closing(queries.connect()) as conn:
        return {
            'yoy':       queries.yoy_changes(conn),
            'eu':        queries.eu_trend(conn),
            'countries': queries.country_trends(conn),
            'germany':   queries.germany_transition(conn),
            'scorecard': queries.country_scorecard(conn),
        }


try:
    data = load_all(version)
except FileNotFoundError as error:
    st.error(str(error))
    st.stop()

# ── Header ────────────────────────────────────────────────────────────────────
st.title("EU Energy Transition Analysis")
st.markdown(
    "Exploring how the European Union's energy mix has shifted between 2005 and 2024 "
    "using Eurostat data across 27 member states. "
    "Data source: [Eurostat](https://ec.europa.eu/eurostat)."
)
st.divider()

# ── KPI row ───────────────────────────────────────────────────────────────────
first, last = data['eu'].iloc[0], data['eu'].iloc[-1]
first_year, last_year = int(first['year']), int(last['year'])
period = f"{first_year} → {last_year}"
energy_change = (last['energy_gwh_m'] / first['energy_gwh_m'] - 1) * 100
# From the totals: subtracting the two rounded rates would show -1.0 instead of -1.1.
dependency_change = (last['net_imports_gwh_m'] / last['energy_gwh_m'] - first['net_imports_gwh_m'] / first['energy_gwh_m']) * 100
share_change = last['renewable_share'] - first['renewable_share']

k1, k2, k3, k4 = st.columns(4)
k1.metric("EU energy consumption", f"{energy_change:+.0f}%".replace('-', '−'), period, delta_color="off", delta_arrow="off")  # neutral
# The deltas keep an ASCII hyphen, so Streamlit reads them as negative.
k2.metric(f"Import dependency ({last_year})", f"{last['dependency_rate']:.1f}%", f"{dependency_change:+.1f}pp vs {first_year}", delta_color="inverse")  # falling is good
k3.metric(f"EU renewable share ({last_year})", f"{last['renewable_share']:.1f}%", f"{share_change:+.1f}pp vs {first_year}",
          help="Share of all energy available in the EU. The EU's official figure (25.2% in 2024) is higher because it is measured against final energy consumption only.")
k4.metric("Wind production growth", f"{last['wind_gwh_m'] / first['wind_gwh_m']:.0f}×", period)

st.divider()

# The dependency chart (tabs 2 and 6) expects the rolling column to be called rolling_avg.
eu_dependency = data['eu'].rename(columns={'rolling_dependency': 'rolling_avg'})

# ── Tabs ──────────────────────────────────────────────────────────────────────
tabs = st.tabs([
    "1 · Year-over-Year",
    "2 · Rolling Averages",
    "3 · Germany: Phaseout",
    "4 · Germany: The Gap",
    "5 · Country Archetypes",
    "6 · Reality Check",
])

# ── Tab 1: YoY ────────────────────────────────────────────────────────────────
with tabs[0]:
    st.subheader("Year-over-Year Changes")
    st.markdown(
        "EU renewable production grew in 16 of 19 years. "
        "The only contractions were 2011 (−2.0%), 2014 (−0.1%), and 2022 (−0.7%). "
        "Fossil fuel consumption has been on a structural decline since 2008."
    )
    col1, col2 = st.columns(2)
    with col1:
        show_chart('yoy_renewable', chart_yoy_renewable_growth,
                   data['yoy'].rename(columns={'renewable_yoy_pct': 'yoy_change_pct'}))
    with col2:
        show_chart('yoy_comparison', chart_yoy_fossil_vs_renewable, data['yoy'])

# ── Tab 2: Rolling averages ───────────────────────────────────────────────────
with tabs[1]:
    st.subheader("Rolling Averages")
    st.markdown(
        "A 3-year rolling average smooths out single-year shocks (COVID 2020, gas crisis 2022) "
        "to reveal the underlying trend. "
        "EU dependency peaked at 62.5% during the 2022 energy crisis before partially recovering -- "
        "but even post-crisis it sits only about 1 point below its 2005 level. "
        "Denmark stands out: its renewable share grew fastest of the four archetypes, "
        "yet its dependency story is far more complicated than the headline suggests (see tab 5)."
    )
    col1, col2 = st.columns(2)
    with col1:
        show_chart('rolling_dep', chart_rolling_dependency, eu_dependency)
    with col2:
        show_chart(
            'rolling_share', chart_rolling_renewable_share,
            data['countries'], ['Germany', 'France', 'Italy', 'Denmark'],
        )

# ── Tab 3: Germany indexed ────────────────────────────────────────────────────
with tabs[2]:
    st.subheader("Germany: The Nuclear Phaseout in Context")
    st.markdown(
        "All metrics indexed to 2005 = 100, so they can be compared on the same scale. "
        "Nuclear reached zero by 2024, renewables grew to ~2.9× their 2005 level, "
        "fossil fuel use declined to ~70% — yet the dependency rate ended 10% *above* 2005, "
        "so Germany is more reliant on imports than it was at the start."
    )
    show_chart('germany_indexed', chart_germany_indexed, data['germany'])

# ── Tab 4: Germany gap ────────────────────────────────────────────────────────
with tabs[3]:
    st.subheader("Germany: Did Renewables Cover the Nuclear Gap?")
    st.markdown(
        "Cumulative change from the 2005 baseline. "
        "Renewable gains exceeded nuclear losses in most years, but the gap reopened in 2022–2024 "
        "as the final reactors shut down. By 2024: +0.39M GWh renewable gain vs −0.49M GWh nuclear loss."
    )
    st.info(
        "**Measured as electricity, the answer is yes.** This chart uses primary energy, which counts nuclear as the heat "
        "a reactor produces, about three times the electricity that comes out. Wind and solar are counted as electricity. "
        "Comparing electricity only, renewables had gained 0.22M GWh by 2024 while nuclear had lost 0.16M GWh, "
        "and renewables were ahead in every year since 2006."
    )
    show_chart('germany_gap', chart_germany_gap, data['germany'])

# ── Tab 5: Archetypes ─────────────────────────────────────────────────────────
with tabs[4]:
    st.subheader("Four Country Archetypes")
    st.markdown(
        "Germany (nuclear phaseout), France (nuclear retained), "
        "Italy (no nuclear since 1990), Denmark (wind pioneer). "
        "France's EU rank by renewable share declined from 14th in 2005 to 19th in 2024, after falling as low as 21st, as other countries built out renewables while France held steady."
    )
    st.info(
        "**The Denmark paradox.** Denmark is Europe's most celebrated wind success story -- "
        "and the renewable share chart confirms it grew fastest of these four countries. "
        "But look at the dependency chart: Denmark flipped from −51% in 2005 (a massive net *exporter*) "
        "to +39% in 2024 (a net *importer*) -- an 89 percentage point reversal. "
        "The driver is the decline of North Sea oil and gas production: Denmark once exported enormous "
        "quantities of fossil energy, and as those reserves depleted, net export position collapsed. "
        "Wind couldn't offset this directly -- electricity and oil/gas serve partly different end uses "
        "(transport, heating, export revenue). The lesson: a country can lead on renewable electricity "
        "and still become more import-dependent if its legacy fossil exports disappear underneath it."
    )
    col1, col2 = st.columns(2)
    with col1:
        show_chart('archetype_share', chart_archetype_renewable_share, data['countries'])
        show_chart('archetype_rank', chart_archetype_rank, data['countries'])
    with col2:
        show_chart('archetype_dep', chart_archetype_dependency, data['countries'])

# ── Tab 6: Reality check ──────────────────────────────────────────────────────
with tabs[5]:
    st.subheader("EU Green Energy Reality Check")
    st.markdown(
        "The EU nearly tripled its renewable share from 7.2% to 19.8% of all available energy over 19 years "
        "(the EU's official figure, 25.2%, is measured against final consumption only) -- "
        "and absolute fossil consumption fell from ~15M to ~10.4M GWh. "
        "Total energy use also fell, by 3.5M GWh, so not all of that drop is renewables replacing fossil fuels. "
        "But look at both charts below together: while renewable share climbed steadily, "
        "EU import dependency went from 57.8% in 2005 to 56.8% in 2024 -- "
        "a reduction of only about **1 percentage point** after nearly two decades of investment. "
        "Import dependency is shaped by far more than renewable share alone -- "
        "domestic fossil production, nuclear policy, total demand, and trade patterns all move it. "
        "Several countries that built renewables aggressively also closed nuclear plants over the same period, "
        "which pushed dependency in the opposite direction. "
        "What the data can say: renewables grew substantially and fossil consumption fell in real terms. "
        "What it cannot say: whether a different mix of investments would have reduced dependency more significantly."
    )
    col1, col2 = st.columns(2)
    with col1:
        show_chart('eu_share_trend', chart_eu_renewable_share_trend, data['eu'])
    with col2:
        show_chart('rolling_dep_tab6', chart_rolling_dependency, eu_dependency)
    show_chart('fossil_absolute', chart_absolute_fossil_consumption, data['eu'])
    st.markdown(
        "**Who actually moved?** Estonia (+33pp) and Latvia (+32pp) lead the EU scorecard -- "
        "Baltic states, not the large western economies that dominate the policy narrative. "
        "Germany ranks 9th despite being the most discussed case. "
        "The ranking counts renewable energy where it is produced, including exports. "
        "Counting what is available for use in each country instead, Denmark leads (+28pp), ahead of Estonia (+25pp)."
    )
    show_chart('scorecard', chart_country_scorecard, data['scorecard'])

# ── Footer ────────────────────────────────────────────────────────────────────
st.divider()
st.markdown(
    "<p class='site-link'><a href='https://oganbayril.com/projects' target='_blank'>"
    "Part of oganbayril.com</a></p>",
    unsafe_allow_html=True,
)

_theme_watch(key='theme_watch', height=0, data={'figures': _figures})
