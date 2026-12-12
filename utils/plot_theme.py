"""Shared chart look for the dashboard (portfolio theme, light and dark).

Colours come only from data_palette.py (copied unchanged from the
typical-vs-average repo). Fonts: Inter for text, Fraunces for titles; the
browser gets them from the app's self-hosted @font-face rules
(.streamlit/config.toml).
"""
import plotly.graph_objects as go

from . import data_palette as dp

THEMES = dp.THEMES
TEXT_FONT = "Inter, sans-serif"
TITLE_FONT = "Fraunces, serif"


def series_colors(theme="light"):
    """One colour per measure, the same on every chart.

    Renewables and dependency (the pair the dashboard compares) get blue and
    ochre, the categorical pair that stays furthest apart under colour
    blindness. Fossil is plum, nuclear grey.
    """
    blue, ochre, _teal, plum, grey = dp.categorical(theme)
    return {"renewables": blue, "dependency": ochre, "fossil": plum, "nuclear": grey}


def country_colors(theme="light"):
    """The four archetype countries, in the palette's categorical order."""
    blue, ochre, teal, plum, _grey = dp.categorical(theme)
    return {"Germany": blue, "France": ochre, "Italy": teal, "Denmark": plum}


def change_colors(theme="light"):
    """Year-over-year bars: growth blue, decline orange (the diverging ramp's
    second step from each end; the neutral middle is the zero line)."""
    ramp = dp.diverging(theme, 7)
    return {"up": ramp[1], "down": ramp[5]}


def single_color(theme="light"):
    """Ranked bars: one blue."""
    return dp.categorical(theme)[0]


def reference_line(theme="light"):
    """Zero / baseline lines."""
    return dp.TOKENS[theme]["muted"]


def rgba(hex_colour, alpha):
    """A palette hex colour at the given opacity (area fills)."""
    r, g, b = (int(hex_colour.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


def page_layout(theme="light"):
    """Background and text, set on each figure as well as in the template.

    Streamlit's chart wrapper fills paper_bgcolor, plot_bgcolor and font from
    the page's *current* theme whenever the figure leaves them unset (a
    template value does not count).
    """
    t = dp.TOKENS[theme]
    return dict(
        paper_bgcolor=t["paper"],
        plot_bgcolor=t["paper"],
        font=dict(family=TEXT_FONT, color=t["body"], size=13),
    )


def _axis(theme):
    t = dp.TOKENS[theme]
    return dict(
        # Margins stay at Plotly's defaults (same plot size, so the same axis
        # ticks as before); automargin only grows them if a label would clip.
        automargin=True,
        gridcolor=t["rule"],
        linecolor=t["rule"],
        zerolinecolor=t["rule"],
        tickcolor=t["rule"],
        tickfont=dict(color=t["muted"]),
        # A few px between tick labels and the axis, so the first x and y
        # labels do not touch in the bottom-left corner.
        ticklabelstandoff=6,
        title=dict(font=dict(color=t["body"])),
    )


def template(theme="light"):
    """Plotly template: fonts, backgrounds, text, axes, hover label, legend."""
    t = dp.TOKENS[theme]
    return go.layout.Template(
        layout=dict(
            **page_layout(theme),
            title=dict(font=dict(family=TITLE_FONT, color=t["ink"], size=20), x=0.01, xanchor="left"),
            colorway=dp.categorical(theme),
            xaxis=_axis(theme),
            yaxis=_axis(theme),
            hoverlabel=dict(
                bgcolor=t["paper"],
                bordercolor=t["ink"],
                font=dict(family=TEXT_FONT, color=t["ink"], size=13),
            ),
            legend=dict(bgcolor=t["legend_bg"], borderwidth=0, font=dict(color=t["body"])),
        ),
    )


def styled(fig, theme="light"):
    """Apply the template and the page colours to a figure."""
    fig.update_layout(template=template(theme), **page_layout(theme))
    return fig


# --- phones (about 480px wide or less) ---------------------------------------------

def _wrap_title(text):
    """Break a one-line title at the space nearest its middle (same words, two lines)."""
    if not text or "<br>" in text or " " not in text:
        return text
    middle = len(text) / 2
    cut = min((i for i, ch in enumerate(text) if ch == " "), key=lambda i: abs(i - middle))
    return text[:cut] + "<br>" + text[cut + 1:]


def phone_layout(fig):
    """Copy of a chart laid out for phones: the title wraps onto two lines at a
    smaller size, and the legend runs horizontally under the plot. Data and
    hover are untouched."""
    fig = go.Figure(fig)
    has_legend = fig.layout.showlegend is not False and len(fig.data) > 1
    # Bar labels drawn outside the bars (the scorecard) need room on the right.
    outside_labels = any(getattr(tr, "textposition", None) == "outside" for tr in fig.data)
    fig.update_layout(
        # The title starts below a 36px strip that Streamlit's chart toolbar covers.
        title=dict(text=_wrap_title(fig.layout.title.text), font=dict(size=16), x=0.02,
                   y=1, yanchor="top", yref="container", pad=dict(t=36)),
        margin=dict(t=112, r=(60 if outside_labels else 8), b=(96 if has_legend else 40)),
        # Legend at the foot of the chart, clear of the x-axis years.
        legend=dict(orientation="h", x=0, xanchor="left", y=0, yanchor="bottom", yref="container"),
    )
    return fig


def variants(build, *args, chart):
    """The four versions of one chart (light/dark x wide/phone), each tagged in
    layout.meta so the page's theme watcher can swap between them in place."""
    out = {}
    for theme in THEMES:
        wide = build(*args, theme=theme)
        for size, fig in (("wide", wide), ("phone", phone_layout(wide))):
            key = f"{theme}_{size}"
            fig.update_layout(meta=dict(chart=chart, variant=key), uirevision=chart)
            out[key] = fig
    return out
