"""Build the web page in site/ from the database and the chart code.

    uv run python build_site.py

Run it after changing the data, or anything in page/ or utils/, then upload the
result with deploy/upload.sh. To look at the page first:

    uv run python -m http.server -d site

Written by this script:
- site/index.html     the page: page/page.html with the totals, charts, styles and scripts filled in
- site/og-image.png   the picture in link previews

Copied in by hand, so the page needs nothing from other sites:
- site/plotly-basic-*.min.js   the chart library, from https://cdn.plot.ly/
- site/fonts/, site/favicon.svg
"""
import base64
import hashlib
import html
import json
import re
from contextlib import closing

from PIL import Image, ImageDraw, ImageFont
from plotly.offline import get_plotlyjs_version

from utils import charts, queries
from utils import data_palette as dp
from utils.config import PROJECT_ROOT
from utils.plot_theme import phone_layout, series_colors, wide_layout

PAGE_DIR = PROJECT_ROOT / 'page'
SITE_DIR = PROJECT_ROOT / 'site'
OG_IMAGE = SITE_DIR / 'og-image.png'
# The version of the library that Python's plotly was made for, with bars and lines only.
PLOTLY_FILE = SITE_DIR / f'plotly-basic-{get_plotlyjs_version()}.min.js'

SITE_URL = 'https://eu-energy-transition.oganbayril.com/'
TITLE = 'EU Energy Transition Analysis'
DESCRIPTION = ("How the EU's energy mix changed between 2005 and 2024, on interactive charts: "
               'the renewable share nearly tripled, but import dependency barely moved.')

CHART_CONFIG = {
    'displaylogo': False,
    'responsive': True,
    'modeBarButtonsToRemove': ['select2d', 'lasso2d'],
}


# --- the data ------------------------------------------------------------------

def load_data():
    with closing(queries.connect()) as conn:
        return {
            'yoy': queries.yoy_changes(conn),
            'eu': queries.eu_trend(conn),
            'countries': queries.country_trends(conn),
            'germany': queries.germany_transition(conn),
            'scorecard': queries.country_scorecard(conn),
        }


def figures(data, theme):
    """Every chart of the page, by the name it has in page/page.html."""
    yoy, eu, countries, germany = data['yoy'], data['eu'], data['countries'], data['germany']
    dependency = eu.rename(columns={'rolling_dependency': 'rolling_avg'})
    return {
        'yoy_renewable': charts.chart_yoy_renewable_growth(
            yoy.rename(columns={'renewable_yoy_pct': 'yoy_change_pct'}), theme),
        'yoy_comparison': charts.chart_yoy_fossil_vs_renewable(yoy, theme),
        'rolling_dependency': charts.chart_rolling_dependency(dependency, theme),
        'rolling_share': charts.chart_rolling_renewable_share(
            countries, ['Germany', 'France', 'Italy', 'Denmark'], theme),
        'germany_indexed': charts.chart_germany_indexed(germany, theme),
        'germany_gap': charts.chart_germany_gap(germany, theme),
        'archetype_share': charts.chart_archetype_renewable_share(countries, theme),
        'archetype_dependency': charts.chart_archetype_dependency(countries, theme),
        'archetype_rank': charts.chart_archetype_rank(countries, theme),
        'eu_share': charts.chart_eu_renewable_share_trend(eu, theme),
        'eu_dependency': charts.chart_rolling_dependency(dependency, theme),
        'fossil_absolute': charts.chart_absolute_fossil_consumption(eu, theme),
        'scorecard': charts.chart_country_scorecard(data['scorecard'], theme),
    }


# --- parts of the page ---------------------------------------------------------

def stats(eu):
    """The four numbers under Quick Stats: label, value, change, and whether the change is good or bad."""
    first, last = eu.iloc[0], eu.iloc[-1]
    first_year, last_year = int(first['year']), int(last['year'])
    period = f'{first_year} → {last_year}'
    energy_change = (last['energy_gwh_m'] / first['energy_gwh_m'] - 1) * 100
    # From the totals: subtracting the two rounded rates would show -1.0 instead of -1.1.
    dependency_change = (last['net_imports_gwh_m'] / last['energy_gwh_m']
                         - first['net_imports_gwh_m'] / first['energy_gwh_m']) * 100
    share_change = last['renewable_share'] - first['renewable_share']
    rows = [
        ('EU energy consumption', f'{energy_change:+.0f}%', period, ''),
        (f'Import dependency ({last_year})', f"{last['dependency_rate']:.1f}%",
         f'{dependency_change:+.1f}pp vs {first_year}', 'good' if dependency_change < 0 else 'bad'),
        (f'EU renewable share ({last_year})', f"{last['renewable_share']:.1f}%",
         f'{share_change:+.1f}pp vs {first_year}', 'good' if share_change > 0 else 'bad'),
        ('Wind production growth', f"{last['wind_gwh_m'] / first['wind_gwh_m']:.0f}×", period, ''),
    ]
    return [(label, value.replace('-', '−'), change.replace('-', '−'), kind) for label, value, change, kind in rows]


def stats_html(eu):
    return '\n'.join(f'<div><dt>{label}</dt><dd>{value}</dd><dd class="{f"change {kind}".strip()}">{change}</dd></div>'
                     for label, value, change, kind in stats(eu))


def chart_data(figs):
    """Everything page.js needs to draw the charts."""
    result = {}
    for name in figs['light']:
        data, layouts = {}, {}
        for theme in dp.THEMES:
            # uirevision: a chart keeps its zoom and hidden lines when the theme or the layout changes.
            wide, phone = (json.loads(layout(figs[theme][name]).update_layout(uirevision=name).to_json())
                           for layout in (wide_layout, phone_layout))
            data[theme] = wide['data']
            layouts[theme] = {'wide': wide['layout'], 'phone': phone['layout']}
        result[name] = {'data': data, 'layouts': layouts}
    return {'charts': result, 'config': CHART_CONFIG}


def chart_html(name, fig):
    """The place of one chart, with the figure's title as text above it."""
    # The years stay on one line.
    title = re.sub(r'\(\d{4} → \d{4}\)', r'<span class="years">\g<0></span>', html.escape(fig.layout.title.text))
    return (f'<div>\n<h4 id="title-{name}">{title}</h4>\n'
            f'<div class="chart" id="chart-{name}" role="group" aria-labelledby="title-{name}"></div>\n</div>')


def file_version(path):
    """Added to a link, so that browsers fetch a changed file instead of using the old one."""
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]


def share_tags():
    """What link previews show. Their addresses have to be complete ones."""
    with Image.open(OG_IMAGE) as image:
        width, height = image.size
    tags = [
        ('name', 'description', DESCRIPTION),
        ('property', 'og:type', 'website'),
        ('property', 'og:url', SITE_URL),
        ('property', 'og:title', TITLE),
        ('property', 'og:description', DESCRIPTION),
        ('property', 'og:image', f'{SITE_URL}{OG_IMAGE.name}?v={file_version(OG_IMAGE)}'),
        ('property', 'og:image:width', width),
        ('property', 'og:image:height', height),
        ('property', 'og:image:alt', OG_ALT),
        ('name', 'twitter:card', 'summary_large_image'),
    ]
    return '\n'.join(f'<meta {kind}="{key}" content="{html.escape(str(value))}">' for kind, key, value in tags)


def css():
    """page.css, with the colours of data_palette.py as variables."""
    rules = []
    for theme in dp.THEMES:
        selector = ':root' if theme == 'light' else ':root[data-theme="dark"]'
        good, *_, bad = dp.diverging(theme)
        colours = {name: dp.TOKENS[theme][name] for name in ('paper', 'wash', 'ink', 'body', 'muted', 'rule', 'accent')}
        colours |= {'good': good, 'bad': bad}
        variables = ' '.join(f'--{name}: {colour};' for name, colour in colours.items())
        rules.append(f'{selector} {{ {variables} color-scheme: {theme}; }}')
    return '\n'.join(rules + [read('page.css')])


def read(name):
    return (PAGE_DIR / name).read_text(encoding='utf-8').rstrip('\n')


# --- the page ------------------------------------------------------------------

def security_policy(page):
    """Only files from this site, and only the scripts written in this page (by their hash)."""
    scripts = re.findall(r'<script>(.*?)</script>', page, flags=re.DOTALL)
    hashes = ' '.join(f"'sha256-{base64.b64encode(hashlib.sha256(s.encode()).digest()).decode()}'" for s in scripts)
    return (f"default-src 'none'; script-src 'self' {hashes}; style-src 'unsafe-inline'; img-src 'self' blob: data:; "
            "font-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'")


def build_page():
    """The finished index.html. The preview picture must exist already."""
    if not PLOTLY_FILE.exists():
        raise FileNotFoundError(f'Download https://cdn.plot.ly/{PLOTLY_FILE.name} to site/ and delete the old version')
    data = load_data()
    figs = {theme: figures(data, theme) for theme in dp.THEMES}
    values = {
        '__TITLE__': TITLE,
        '__SHARE_TAGS__': share_tags(),
        '__EARLY_THEME__': read('early_theme.js'),
        '__PLOTLY__': PLOTLY_FILE.name,
        '__CSS__': css(),
        '__STATS__': stats_html(data['eu']),
        **{f'__CHART_{name}__': chart_html(name, fig) for name, fig in figs['light'].items()},
        # "</" would end the script element early.
        '__CHART_DATA__': json.dumps(chart_data(figs), ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/'),
        '__SCRIPT__': read('page.js'),
    }
    # In one pass, so that nothing inside a value is taken for a placeholder.
    page = re.sub(r'__[A-Z_]+?(?:_[a-z_]+)?__', lambda match: values[match[0]], read('page.html'))
    return page.replace(
        '<head>\n', f'<head>\n<meta http-equiv="Content-Security-Policy" content="{security_policy(page)}">\n', 1) + '\n'


# --- the picture for link previews ---------------------------------------------

OG_ALT = ('Line chart of the EU, 2005 to 2024: import dependency stays near 57%, '
          'while the renewable share climbs from 7% to 20%.')


def save_og_image():
    """The two headline lines, with the title above them."""
    eu = load_data()['eu']
    width, height, scale = 1200, 630, 2
    left, right, top, bottom = 48, 880, 180, 570  # the plot
    colours, lines = dp.TOKENS['light'], series_colors('light')
    card = Image.new('RGB', (width * scale, height * scale), colours['paper'])
    write = ImageDraw.Draw(card)

    def font(name, size, *axes):
        result = ImageFont.truetype(SITE_DIR / 'fonts' / f'{name}-latin.woff2', size * scale)
        result.set_variation_by_axes(list(axes))
        return result

    def text(x, y, words, colour, typeface, anchor='la'):
        write.text((x * scale, y * scale), words, colour, typeface, anchor)

    first_year, last_year = int(eu['year'].min()), int(eu['year'].max())

    def point(year, percent):
        x = left + (right - left) * (year - first_year) / (last_year - first_year)
        y = bottom - (bottom - top) * percent / 70
        return x * scale, y * scale

    label, small = font('Inter', 26, 500), font('Inter', 20, 400)
    text(left, 28, TITLE, colours['ink'], font('Fraunces', 56, 24, 500))
    text(left, 104, f'Percent of all energy available in the EU, {first_year} to {last_year}', colours['body'],
         font('Inter', 26, 400))
    for percent in (0, 20, 40, 60):
        write.line([point(first_year, percent), point(last_year, percent)], colours['rule'], 2 * scale)
    for column, name in (('dependency_rate', 'dependency'), ('renewable_share', 'renewables')):
        points = [point(year, value) for year, value in zip(eu['year'], eu[column])]
        write.line(points, lines[name], 6 * scale, joint='curve')
        value = eu[column].iloc[-1]
        y = points[-1][1] / scale
        text(right + 20, y - 16, f'{value:.1f}%', lines[name], font('Inter', 40, 600), 'lm')
        text(right + 20, y + 20, {'dependency': 'Import dependency', 'renewables': 'Renewable share'}[name],
             colours['body'], label, 'lm')
    text(left, bottom + 12, str(first_year), colours['muted'], small)
    text(right, bottom + 12, str(last_year), colours['muted'], small, 'ra')
    card.quantize(256, dither=Image.Dither.NONE).save(OG_IMAGE, optimize=True)


def main():
    dp.check()
    save_og_image()
    (SITE_DIR / 'index.html').write_text(build_page(), encoding='utf-8', newline='\n')
    size = sum(path.stat().st_size for path in SITE_DIR.rglob('*') if path.is_file())
    print(f'Built site/ ({size / 1e6:.1f} MB)')


if __name__ == '__main__':
    main()
