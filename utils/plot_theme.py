"""Shared chart look for the web page (portfolio theme, light and dark).

Colours come only from data_palette.py (copied unchanged from the
typical-vs-average repo). Fonts: Inter for text, Fraunces for titles; the
browser gets them from site/fonts (page/page.css).
"""
import plotly.graph_objects as go

from . import data_palette as dp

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
    """Background and text, set on each figure as well as in the template."""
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


# --- the web page ------------------------------------------------------------------

TOOLBAR = 36  # pixels above the plot, for Plotly's toolbar


def _outside_labels(fig):
    """Bar labels drawn outside the bars (the scorecard) need room on the right."""
    return any(getattr(tr, "textposition", None) == "outside" for tr in fig.data)


def _has_legend(fig):
    return fig.layout.showlegend is not False and len(fig.data) > 1


def wide_layout(fig):
    """Copy of a chart laid out for the web page: without its title, which is text
    on the page there, and as high as the page makes it (page/page.css)."""
    fig = go.Figure(fig)
    fig.update_layout(
        title=None, height=None,
        # The left side grows to fit the labels (automargin). The legend stands
        # between the toolbar and the plot.
        margin=dict(l=8, r=(60 if _outside_labels(fig) else 16), t=TOOLBAR + (28 if _has_legend(fig) else 0), b=40),
    )
    return fig


def phone_layout(fig):
    """The same for narrow windows (600px or less, see page/page.js): the legend runs along the
    foot of the chart, clear of the x-axis years. Data and hover are untouched."""
    fig = wide_layout(fig)
    fig.update_layout(
        margin=dict(r=(60 if _outside_labels(fig) else 8), t=TOOLBAR, b=(96 if _has_legend(fig) else 40)),
        legend=dict(orientation="h", x=0, xanchor="left", y=0, yanchor="bottom", yref="container"),
    )
    return fig
