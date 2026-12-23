import plotly.graph_objects as go

from .plot_theme import (
    change_colors,
    country_colors,
    reference_line,
    rgba,
    series_colors,
    single_color,
    styled,
)

# Colours come from data_palette.py through plot_theme.py; every chart takes
# theme = "light" or "dark".


# ── Section 1: YoY Changes ────────────────────────────────────────────────────

def chart_yoy_renewable_growth(df, theme="light"):
    """
    Bar chart of EU-wide year-over-year change in renewable production.

    Expected df columns: year, yoy_change_pct
    """
    df = df.dropna(subset=['yoy_change_pct'])
    change = change_colors(theme)
    colors = [change['up'] if v >= 0 else change['down'] for v in df['yoy_change_pct']]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=df['year'],
        y=df['yoy_change_pct'],
        marker_color=colors,
        name='YoY change',
    ))
    fig.add_hline(y=0, line_color=reference_line(theme), line_width=1)
    fig.update_layout(
        title='EU Renewable Production — Year-over-Year % Change',
        xaxis_title=None,
        yaxis_title='YoY Change (%)',
        showlegend=False,
    )
    return styled(fig, theme)


def chart_yoy_fossil_vs_renewable(df, theme="light"):
    """
    Side-by-side bars comparing YoY % change in fossil use vs renewable
    production at EU level — shows whether the two trends mirror each other.

    Expected df columns: year, fossil_yoy_pct, renewable_yoy_pct
    """
    COLORS = series_colors(theme)
    df = df.dropna(subset=['fossil_yoy_pct', 'renewable_yoy_pct'])

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=df['year'], y=df['fossil_yoy_pct'],
        name='Fossil fuels', marker_color=COLORS['fossil'],
    ))
    fig.add_trace(go.Bar(
        x=df['year'], y=df['renewable_yoy_pct'],
        name='Renewables', marker_color=COLORS['renewables'],
    ))
    fig.add_hline(y=0, line_color=reference_line(theme), line_width=1)
    fig.update_layout(
        title='EU Fossil vs Renewable — Year-over-Year % Change',
        xaxis_title=None,
        yaxis_title='YoY Change (%)',
        barmode='group',
        legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1),
    )
    return styled(fig, theme)


# ── Section 2: Rolling Averages ───────────────────────────────────────────────

def chart_rolling_dependency(df, theme="light"):
    """
    Line chart of the EU-wide (energy-weighted) dependency rate with a 3-year rolling average
    overlaid on the raw annual values.

    Expected df columns: year, dependency_rate, rolling_avg
    """
    COLORS = series_colors(theme)
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df['year'], y=df['dependency_rate'],
        name='Annual rate',
        line=dict(color=COLORS['dependency'], width=1, dash='dot'),
    ))
    fig.add_trace(go.Scatter(
        x=df['year'], y=df['rolling_avg'],
        name='3-year rolling avg',
        line=dict(color=COLORS['dependency'], width=3),
    ))
    fig.update_layout(
        title='EU Energy Dependency Rate',
        xaxis_title=None,
        yaxis_title='Dependency Rate (%)',
        legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1),
    )
    return styled(fig, theme)


def chart_rolling_renewable_share(df, countries, theme="light"):
    """
    Line chart of 3-year rolling average renewable share for a given list
    of countries — used to compare smoothed trajectories.

    Expected df columns: year, country, rolling_share
    countries: list of country names to include
    """
    COLORS = series_colors(theme)
    COUNTRY_COLORS = country_colors(theme)
    fig = go.Figure()
    for country in countries:
        c_df = df[df['country'] == country]
        fig.add_trace(go.Scatter(
            x=c_df['year'], y=c_df['rolling_share'],
            name=country,
            line=dict(color=COUNTRY_COLORS.get(country, COLORS['nuclear']), width=2.5),
        ))
    fig.update_layout(
        title='Renewable Share — 3-Year Rolling Average',
        xaxis_title=None,
        yaxis_title='Renewable Share (%)',
        legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1),
    )
    return styled(fig, theme)


# ── Section 3: Germany Nuclear Phaseout ──────────────────────────────────────

def chart_germany_indexed(df, theme="light"):
    """
    Line chart with all metrics indexed to 2005 = 100, so nuclear decline
    and renewable growth are on the same scale.

    Expected df columns: year, nuclear_idx, renewable_idx, fossil_idx, dependency_idx
    """
    COLORS = series_colors(theme)
    traces = [
        ('nuclear_idx',     'Nuclear',          COLORS['nuclear']),
        ('renewable_idx',   'Renewables',       COLORS['renewables']),
        ('fossil_idx',      'Fossil fuels',     COLORS['fossil']),
        ('dependency_idx',  'Dependency rate',  COLORS['dependency']),
    ]

    fig = go.Figure()
    for col, label, color in traces:
        fig.add_trace(go.Scatter(
            x=df['year'], y=df[col],
            name=label,
            line=dict(color=color, width=2.5),
        ))
    fig.add_hline(y=100, line_color=reference_line(theme), line_width=1, line_dash='dash')
    fig.update_layout(
        title='Germany Energy Mix — Indexed to 2005 = 100',
        xaxis_title=None,
        yaxis_title='Index (2005 = 100)',
        legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1),
    )
    return styled(fig, theme)


def chart_germany_gap(df, theme="light"):
    """
    Area chart showing the cumulative nuclear loss vs cumulative renewable
    gain from 2005 baseline — visualises how much of the gap was filled.

    Expected df columns: year, nuclear_loss_cumulative, renewable_gain_cumulative
    """
    COLORS = series_colors(theme)
    # nuclear_loss_cumulative is negative (nuclear declined); flip the sign for display.
    # Not abs(): nuclear rose slightly in 2006, which must not show as a loss.
    nuclear_loss = -df['nuclear_loss_cumulative']

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df['year'], y=nuclear_loss,
        name='Cumulative nuclear loss',
        fill='tozeroy',
        line=dict(color=COLORS['nuclear'], width=2),
        fillcolor=rgba(COLORS['nuclear'], 0.25),
    ))
    fig.add_trace(go.Scatter(
        x=df['year'], y=df['renewable_gain_cumulative'],
        name='Cumulative renewable gain',
        fill='tozeroy',
        line=dict(color=COLORS['renewables'], width=2),
        fillcolor=rgba(COLORS['renewables'], 0.25),
    ))
    fig.update_layout(
        title='Germany: Did Renewables Cover the Nuclear Gap?',
        xaxis_title=None,
        yaxis_title='Cumulative Change (million GWh)',
        legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1),
    )
    return styled(fig, theme)


# ── Section 4: Four Country Archetypes ───────────────────────────────────────

def chart_archetype_renewable_share(df, theme="light"):
    """
    Line chart comparing renewable share over time for Germany, Italy,
    France, and Denmark — four different nuclear/renewable policy paths.

    Expected df columns: year, country, renewable_share
    """
    COUNTRY_COLORS = country_colors(theme)
    fig = go.Figure()
    for country, color in COUNTRY_COLORS.items():
        c_df = df[df['country'] == country]
        fig.add_trace(go.Scatter(
            x=c_df['year'], y=c_df['renewable_share'],
            name=country,
            line=dict(color=color, width=2.5),
        ))
    fig.update_layout(
        title='Renewable Share — Four Country Archetypes',
        xaxis_title=None,
        yaxis_title='Renewable Share (%)',
        legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1),
    )
    return styled(fig, theme)


def chart_archetype_dependency(df, theme="light"):
    """
    Line chart comparing energy dependency rate over time for the same
    four countries.

    Expected df columns: year, country, dependency_rate
    """
    COUNTRY_COLORS = country_colors(theme)
    fig = go.Figure()
    for country, color in COUNTRY_COLORS.items():
        c_df = df[df['country'] == country]
        fig.add_trace(go.Scatter(
            x=c_df['year'], y=c_df['dependency_rate'],
            name=country,
            line=dict(color=color, width=2.5),
        ))
    fig.update_layout(
        title='Energy Dependency Rate — Four Country Archetypes',
        xaxis_title=None,
        yaxis_title='Dependency Rate (%)',
        legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1),
    )
    return styled(fig, theme)


def chart_archetype_rank(df, theme="light"):
    """
    Line chart showing each archetype country's EU rank by renewable share
    per year — reveals whether their position improved or worsened relative
    to the rest of the EU.

    Expected df columns: year, country, rank
    """
    COUNTRY_COLORS = country_colors(theme)
    fig = go.Figure()
    for country, color in COUNTRY_COLORS.items():
        c_df = df[df['country'] == country]
        fig.add_trace(go.Scatter(
            x=c_df['year'], y=c_df['rank'],
            name=country,
            line=dict(color=color, width=2.5),
            mode='lines+markers',
            marker=dict(size=5),
        ))
    fig.update_layout(
        title='EU Rank by Renewable Share — Four Country Archetypes',
        xaxis_title=None,
        yaxis_title='EU Rank (1 = highest renewable share)',
        yaxis=dict(autorange='reversed'),
        legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1),
    )
    return styled(fig, theme)


# ── Section 5: EU Green Energy Reality Check ─────────────────────────────────

def chart_eu_renewable_share_trend(df, theme="light"):
    """
    Line chart of EU-wide renewable share (% of gross available energy)
    with a 3-year rolling average — the headline "is it actually growing?"
    answer.

    Expected df columns: year, renewable_share, rolling_share
    """
    COLORS = series_colors(theme)
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df['year'], y=df['renewable_share'],
        name='Annual share',
        line=dict(color=COLORS['renewables'], width=1, dash='dot'),
    ))
    fig.add_trace(go.Scatter(
        x=df['year'], y=df['rolling_share'],
        name='3-year rolling avg',
        line=dict(color=COLORS['renewables'], width=3),
    ))
    fig.update_layout(
        title='EU Renewable Share of Gross Available Energy',
        xaxis_title=None,
        yaxis_title='Renewable Share (%)',
        yaxis=dict(range=[5, 22]),
        legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1),
    )
    return styled(fig, theme)


def chart_absolute_fossil_consumption(df, theme="light"):
    """
    Line chart of absolute EU fossil fuel consumption in million GWh —
    separate from share, to show whether fossil use is declining in real
    terms or just being diluted by growth in total energy.

    Expected df columns: year, fossil_gwh_m
    """
    COLORS = series_colors(theme)
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df['year'], y=df['fossil_gwh_m'],
        name='Fossil consumption',
        line=dict(color=COLORS['fossil'], width=3),
        fill='tozeroy',
        fillcolor=rgba(COLORS['fossil'], 0.15),
    ))
    fig.update_layout(
        title='EU Absolute Fossil Fuel Consumption',
        xaxis_title=None,
        yaxis_title='Gross Available Energy (million GWh)',
        showlegend=False,
    )
    return styled(fig, theme)


def chart_country_scorecard(df, theme="light"):
    """
    Horizontal bar chart ranking all 27 countries by total renewable share
    growth from 2005 to 2024 — the "who actually moved" scorecard.

    Expected df columns: country, share_2005, share_2024, growth
    """
    df = df.sort_values('growth')
    colors = single_color(theme)

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=df['growth'],
        y=df['country'],
        orientation='h',
        marker_color=colors,
        text=df['growth'].apply(lambda x: f"+{x:.1f}pp" if x >= 0 else f"{x:.1f}pp"),
        textposition='outside',
        cliponaxis=False,  # the longest label (+33.1pp) may reach past the plot edge
    ))
    fig.update_layout(
        title='Renewable Share Growth by Country (2005 → 2024)',
        xaxis_title='Growth (percentage points)',
        yaxis_title=None,
        showlegend=False,
        height=700,
        margin=dict(l=120),
    )
    return styled(fig, theme)
