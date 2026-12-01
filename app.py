"""Offer Reality Check — Phase 4 Streamlit application under the philldevoid design system.

Presentation layer only: all statutory tax, UIF, pension, medical credit, salary,
and post-rent calculations are delegated strictly to src/ modules.
"""

from __future__ import annotations

from decimal import Decimal
import html
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.calculations import (
    EXPLICIT_ASSUMPTIONS,
    FormulaExplanation,
    OfferComparisonResult,
    OfferEvaluationResult,
    build_comparison_dataframe,
    build_payslip_dataframe,
    compare_offers,
    evaluate_offer,
    format_signed_zar,
    format_zar,
)
from src.rent_data import (
    get_rent_estimate,
    list_johannesburg_areas,
    list_unit_types,
    load_rent_estimates,
)
from src.salary_engine import (
    annual_to_monthly,
    calculate_employee_pension,
    monthly_to_annual,
)
from src.tax_engine import calculate_medical_tax_credits, load_tax_tables
from src.validation import (
    ZERO,
    OfferParameters,
    ValidationError,
    quantize_cents,
    to_decimal,
)

AGE_CATEGORIES: tuple[tuple[str, int], ...] = (
    ("Under 65 (Primary rebate)", 30),
    ("65 to 74 (Primary + Secondary rebate)", 65),
    ("75 and older (Primary + Secondary + Tertiary rebate)", 75),
)
AGE_LABEL_TO_INT: dict[str, int] = dict(AGE_CATEGORIES)
AGE_LABELS: list[str] = [label for label, _ in AGE_CATEGORIES]

RENT_MODE_ACTUAL = "Enter actual monthly rent (User-Provided)"
RENT_MODE_ILLUSTRATIVE = "Use illustrative market estimate"


# ---------------------------------------------------------------------------
# philldevoid Design System Styles (#FFFFFF, #F5F5F5, #0A0A0A, greyscale, #0055FF)
# ---------------------------------------------------------------------------


def inject_design_system_css() -> None:
    """Apply philldevoid intentional-brutalist CSS tokens and accessible focus styling."""
    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 2rem;
            padding-bottom: 3rem;
            max-width: 1200px;
        }
        div[data-baseweb="input"] > div,
        div[data-baseweb="select"] > div,
        div[data-testid="stExpander"] details,
        div[data-testid="stDataFrame"] > div,
        button[kind="secondary"],
        button[kind="primary"] {
            border-radius: 0px !important;
            box-shadow: none !important;
        }
        button:focus-visible,
        input:focus-visible,
        select:focus-visible,
        [tabindex]:focus-visible {
            outline: 2px solid #0055FF !important;
            outline-offset: 1px !important;
        }
        button[data-baseweb="tab"] {
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace !important;
            font-size: 0.76rem !important;
            font-weight: 700 !important;
            letter-spacing: 0.08em !important;
            text-transform: uppercase !important;
            padding-top: 0.65rem !important;
            padding-bottom: 0.65rem !important;
        }
        .pdv-masthead {
            border-top: 3px solid #0A0A0A;
            border-bottom: 1px solid #0A0A0A;
            padding: 1.25rem 0;
            margin-bottom: 1.5rem;
            background: #FFFFFF;
        }
        .pdv-kicker {
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            font-size: 0.75rem;
            font-weight: 700;
            letter-spacing: 0.09em;
            text-transform: uppercase;
            color: #0055FF;
            margin-bottom: 0.35rem;
        }
        .pdv-title {
            font-size: clamp(1.75rem, 3vw, 2.125rem);
            font-weight: 800;
            letter-spacing: -0.03em;
            line-height: 1.08;
            color: #0A0A0A;
            margin: 0 0 0.4rem 0;
            text-transform: uppercase;
        }
        .pdv-subtitle {
            font-size: 0.9375rem;
            color: #525252;
            margin: 0;
            max-width: 72ch;
            line-height: 1.5;
        }
        .pdv-section-rule {
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            font-size: 0.75rem;
            font-weight: 700;
            letter-spacing: 0.09em;
            text-transform: uppercase;
            color: #0A0A0A;
            border-bottom: 1px solid #0A0A0A;
            padding-bottom: 0.35rem;
            margin: 1.25rem 0 0.85rem 0;
        }
        .pdv-position-banner {
            background: #F5F5F5;
            border-top: 1px solid #D4D4D4;
            border-right: 1px solid #D4D4D4;
            border-bottom: 1px solid #D4D4D4;
            border-left: 4px solid #0055FF;
            padding: 1rem 1.25rem;
            margin-bottom: 1.25rem;
            color: #0A0A0A;
            font-size: 0.9375rem;
            line-height: 1.55;
            font-variant-numeric: tabular-nums lining-nums;
        }
        .pdv-banner-kicker {
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.09em;
            text-transform: uppercase;
            color: #0055FF;
            margin-bottom: 0.25rem;
        }
        .pdv-metric-tile {
            background: #FFFFFF;
            border: 1px solid #0A0A0A;
            border-top: 3px solid #0A0A0A;
            padding: 0.95rem 1.05rem;
            margin-bottom: 0.85rem;
            font-variant-numeric: tabular-nums lining-nums;
        }
        .pdv-metric-tile--primary {
            border-top: 3px solid #0055FF;
        }
        .pdv-metric-label {
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            color: #525252;
            font-size: 0.7rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            margin-bottom: 0.35rem;
        }
        .pdv-metric-value {
            color: #0A0A0A;
            font-size: clamp(1.2rem, 2vw, 1.45rem);
            font-weight: 700;
            letter-spacing: -0.015em;
            line-height: 1.15;
            font-variant-numeric: tabular-nums lining-nums;
            display: flex;
            flex-wrap: wrap;
            align-items: baseline;
            gap: 0.35rem;
        }
        .pdv-metric-value--hero {
            font-size: clamp(1.5rem, 2.7vw, 1.95rem);
            font-weight: 800;
            letter-spacing: -0.02em;
            line-height: 1.1;
        }
        .pdv-metric-value--blue {
            color: #0055FF;
        }
        .pdv-metric-sub {
            color: #525252;
            font-size: 0.8rem;
            margin-top: 0.35rem;
            line-height: 1.4;
            font-variant-numeric: tabular-nums lining-nums;
        }
        .pdv-tag {
            display: inline-block;
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            padding: 0.1rem 0.42rem;
            font-size: 0.66rem;
            font-weight: 700;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            vertical-align: middle;
        }
        .pdv-tag--blue {
            background: #0055FF;
            color: #FFFFFF;
            border: 1px solid #0055FF;
        }
        .pdv-tag--outline {
            background: #FFFFFF;
            color: #0A0A0A;
            border: 1px solid #0A0A0A;
        }
        .pdv-tag--black {
            background: #0A0A0A;
            color: #FFFFFF;
            border: 1px solid #0A0A0A;
        }
        .pdv-rent-meta {
            background: #F5F5F5;
            border: 1px solid #D4D4D4;
            padding: 0.65rem 0.85rem;
            margin: 0.35rem 0 0.65rem 0;
            font-size: 0.8125rem;
            color: #0A0A0A;
            line-height: 1.45;
            font-variant-numeric: tabular-nums lining-nums;
        }
        .pdv-formula-card {
            background: #F5F5F5;
            border-top: 1px solid #D4D4D4;
            border-right: 1px solid #D4D4D4;
            border-bottom: 1px solid #D4D4D4;
            border-left: 3px solid #0A0A0A;
            padding: 0.9rem 1.1rem;
            margin-bottom: 0.75rem;
            font-variant-numeric: tabular-nums lining-nums;
        }
        .pdv-formula-expr {
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            font-size: 0.83rem;
            font-weight: 700;
            color: #0055FF;
            background: #FFFFFF;
            border: 1px solid #D4D4D4;
            padding: 0.45rem 0.65rem;
            margin: 0.45rem 0;
        }
        .pdv-state-notice {
            background: #F5F5F5;
            border: 1px solid #0A0A0A;
            border-left: 4px solid #0A0A0A;
            padding: 1rem 1.15rem;
            margin: 0.75rem 0 1.25rem 0;
            color: #0A0A0A;
            font-size: 0.9rem;
            line-height: 1.5;
        }
        .pdv-state-notice--empty {
            border: 1px dashed #737373;
            border-left: 4px solid #0A0A0A;
        }
        .pdv-chart-frame {
            border: 1px solid #0A0A0A;
            background: #FFFFFF;
            padding: 0.5rem 0.75rem 0.25rem 0.75rem;
            margin-bottom: 1rem;
        }
        @media (max-width: 767px) {
            .block-container {
                padding-top: 1.25rem;
                padding-left: 1rem;
                padding-right: 1rem;
                padding-bottom: 2rem;
            }
            .pdv-metric-tile {
                padding: 0.85rem 0.9rem;
            }
            button[kind="secondary"],
            button[kind="primary"],
            div[role="radiogroup"] label,
            div[data-baseweb="input"] input {
                min-height: 44px;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


@st.cache_data(show_spinner=False)
def get_cached_configurations() -> tuple[dict[str, Any], dict[str, Any]]:
    """Load and cache versioned SARS tax tables and Greater Johannesburg rent data."""
    return load_tax_tables(), load_rent_estimates()


# ---------------------------------------------------------------------------
# Reusable philldevoid UI Components
# ---------------------------------------------------------------------------


def render_masthead(period_label: str) -> None:
    """Render top brand masthead."""
    st.markdown(
        f"""
        <div class="pdv-masthead">
            <div class="pdv-kicker">PHILLDEVOID // PDV-OFC &middot; {html.escape(period_label)}</div>
            <h1 class="pdv-title">Offer Reality Check</h1>
            <p class="pdv-subtitle">
                South African salary, statutory tax, and Greater Johannesburg post-rent intelligence.
                Understand your actual net take-home pay and remaining disposable income without guesswork.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_section_rule(code: str, title: str) -> None:
    """Render numbered monospace section rule."""
    st.markdown(
        f'<div class="pdv-section-rule">{html.escape(code)} // {html.escape(title)}</div>',
        unsafe_allow_html=True,
    )


def render_position_banner(kicker: str, body_html: str) -> None:
    """Render plain-language position or recommendation banner."""
    st.markdown(
        f"""
        <div class="pdv-position-banner">
            <div class="pdv-banner-kicker">{html.escape(kicker)}</div>
            <div>{body_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_metric_tile(
    code: str,
    label: str,
    value_str: str,
    sublabel_str: str,
    tag_html: str = "",
    is_primary: bool = False,
    is_hero: bool = False,
    accent_value: bool = False,
) -> None:
    """Render high-contrast KPI metric tile."""
    card_cls = "pdv-metric-tile pdv-metric-tile--primary" if is_primary else "pdv-metric-tile"
    val_classes = ["pdv-metric-value"]
    if is_hero:
        val_classes.append("pdv-metric-value--hero")
    if accent_value:
        val_classes.append("pdv-metric-value--blue")

    st.markdown(
        f"""
        <div class="{card_cls}">
            <div class="pdv-metric-label">{html.escape(code)} // {html.escape(label)}</div>
            <div class="{' '.join(val_classes)}">{html.escape(value_str)}{tag_html}</div>
            <div class="pdv-metric-sub">{html.escape(sublabel_str)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_formula_card(step: FormulaExplanation) -> None:
    """Render dynamic formula explanation card populated with live Decimal values."""
    st.markdown(
        f"""
        <div class="pdv-formula-card">
            <div class="pdv-metric-label" style="color:#0A0A0A;margin-bottom:0.2rem;">
                {html.escape(step.step_code)} &mdash; {html.escape(step.title)}
            </div>
            <div class="pdv-formula-expr">{html.escape(step.formula_expression)}</div>
            <div style="font-size:0.875rem;color:#0A0A0A;line-height:1.5;">
                {html.escape(step.explanation)}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_state_notice(
    kicker: str,
    message: str,
    resolution: str = "",
    is_empty_state: bool = False,
) -> None:
    """Render deliberate empty-state or inline validation error notice."""
    cls = "pdv-state-notice pdv-state-notice--empty" if is_empty_state else "pdv-state-notice"
    res_html = (
        f'<div style="margin-top:0.4rem;color:#525252;font-size:0.84rem;"><strong>Action:</strong> {html.escape(resolution)}</div>'
        if resolution
        else ""
    )
    st.markdown(
        f"""
        <div class="{cls}">
            <div class="pdv-metric-label" style="color:#0A0A0A;">{html.escape(kicker)}</div>
            <div>{html.escape(message)}</div>
            {res_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def _rent_source_badge(is_custom_rent: bool) -> str:
    """Clearly distinguish user-provided rent from illustrative market assumptions."""
    if is_custom_rent:
        return '<span class="pdv-tag pdv-tag--blue">USER-PROVIDED RENT</span>'
    return '<span class="pdv-tag pdv-tag--outline">ILLUSTRATIVE ESTIMATE</span>'


def _affordability_tag_html(band: str, is_deficit: bool) -> str:
    """Render factual rent-to-net threshold tag strictly in blue, black, and white."""
    if is_deficit:
        return '<span class="pdv-tag pdv-tag--black">MONTHLY DEFICIT</span>'
    if band == "Comfortable":
        return '<span class="pdv-tag pdv-tag--blue">&le; 25% NET</span>'
    if band == "Manageable":
        return '<span class="pdv-tag pdv-tag--outline">&le; 30% NET</span>'
    if band == "Stretched":
        return '<span class="pdv-tag pdv-tag--outline">30–40% NET</span>'
    return '<span class="pdv-tag pdv-tag--black">&gt; 40% NET</span>'


# ---------------------------------------------------------------------------
# Functional Plotly Visualisations (All 4 Required Charts + Comparison Chart)
# ---------------------------------------------------------------------------


def build_gross_allocation_waterfall(result: OfferEvaluationResult) -> go.Figure:
    """Chart 1A: Gross salary allocation waterfall from Gross Monthly Income to Disposable Income."""
    p = result.payslip
    rent_tag = "Rent (Actual)" if result.rent.is_custom_rent else "Rent (Illustrative)"
    totals_color = "#0055FF" if result.remaining_after_rent_monthly >= ZERO else "#0A0A0A"

    measures = ["absolute", "relative", "relative", "relative", "relative", "total", "relative", "total"]
    x_labels = [
        "Gross Salary",
        "PAYE",
        "UIF",
        "Pension",
        "Medical Aid",
        "Net Take-Home",
        rent_tag,
        "Disposable",
    ]
    y_vals = [
        float(p.gross_monthly),
        float(-p.tax.net_paye_monthly),
        float(-p.tax.employee_uif_monthly),
        float(-p.employee_pension_monthly),
        float(-p.employee_medical_monthly),
        0.0,
        float(-result.rent.monthly_rent),
        0.0,
    ]
    display_vals = [
        p.gross_monthly,
        -p.tax.net_paye_monthly,
        -p.tax.employee_uif_monthly,
        -p.employee_pension_monthly,
        -p.employee_medical_monthly,
        p.net_take_home_monthly,
        -result.rent.monthly_rent,
        result.remaining_after_rent_monthly,
    ]

    fig = go.Figure(
        go.Waterfall(
            orientation="v",
            measure=measures,
            x=x_labels,
            y=y_vals,
            text=[format_zar(v, decimals=0) for v in display_vals],
            textposition="outside",
            textfont={"color": "#0A0A0A", "size": 11},
            connector={"line": {"color": "#0A0A0A", "width": 1, "dash": "dot"}},
            increasing={"marker": {"color": "#0A0A0A", "line": {"color": "#0A0A0A", "width": 1}}},
            decreasing={"marker": {"color": "#737373", "line": {"color": "#0A0A0A", "width": 1}}},
            totals={"marker": {"color": totals_color, "line": {"color": "#0A0A0A", "width": 1}}},
            hovertemplate="<b>%{x}</b><br>%{text}<extra></extra>",
        )
    )
    max_y = float(max(p.gross_monthly, abs(result.remaining_after_rent_monthly))) * 1.22
    min_y = min(0.0, float(result.remaining_after_rent_monthly) * 1.25)

    fig.update_layout(
        title={
            "text": "01 // GROSS SALARY ALLOCATION WATERFALL (MONTHLY ZAR)",
            "font": {"size": 11, "color": "#0A0A0A", "family": "monospace"},
            "x": 0.0,
        },
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font={"color": "#0A0A0A", "family": "sans-serif"},
        margin={"l": 12, "r": 12, "t": 42, "b": 22},
        height=345,
        showlegend=False,
        xaxis={
            "showline": True,
            "linecolor": "#0A0A0A",
            "linewidth": 1,
            "tickfont": {"size": 11, "color": "#0A0A0A"},
        },
        yaxis={
            "range": [min_y, max_y],
            "gridcolor": "#E5E5E5",
            "zeroline": True,
            "zerolinecolor": "#0A0A0A",
            "zerolinewidth": 1,
            "tickprefix": "R ",
            "tickformat": ",.0f",
            "tickfont": {"size": 11, "color": "#525252"},
        },
    )
    return fig


def build_gross_share_stacked_bar(result: OfferEvaluationResult) -> go.Figure:
    """Chart 1B: 100% proportional horizontal allocation bar (% of Gross Monthly Salary)."""
    fig = go.Figure()
    total_pct = sum(float(seg.share_of_gross_pct) for seg in result.allocation_segments)
    x_upper = max(100.0, total_pct)

    for seg in result.allocation_segments:
        pct_val = float(seg.share_of_gross_pct)
        text_color = "#FFFFFF" if seg.color_hex in ("#0A0A0A", "#0055FF", "#525252") else "#0A0A0A"
        bar_text = f"{seg.label} {seg.share_of_gross_pct}%" if pct_val >= 8.0 else ""

        if seg.label.startswith("Rent") and result.remaining_after_rent_monthly < ZERO:
            hover_tpl = (
                f"<b>{seg.label}</b><br>Actual rent: {format_zar(result.rent.monthly_rent)}/mo "
                f"(Deficit: -{format_zar(abs(result.remaining_after_rent_monthly))}/mo)<extra></extra>"
            )
        else:
            hover_tpl = (
                f"<b>{seg.label}</b><br>{format_zar(seg.monthly_zar)}/mo "
                f"({seg.share_of_gross_pct}% of gross)<extra></extra>"
            )

        fig.add_trace(
            go.Bar(
                name=f"{seg.label} ({seg.share_of_gross_pct}%)",
                y=["Gross"],
                x=[pct_val],
                orientation="h",
                text=[bar_text],
                textposition="inside",
                insidetextanchor="middle",
                textfont={"color": text_color, "size": 11},
                marker={"color": seg.color_hex, "line": {"color": "#0A0A0A", "width": 1}},
                hovertemplate=hover_tpl,
            )
        )

    fig.update_layout(
        barmode="stack",
        title={
            "text": "PROPORTIONAL ALLOCATION // % SHARE OF GROSS MONTHLY SALARY",
            "font": {"size": 11, "color": "#0A0A0A", "family": "monospace"},
            "x": 0.0,
        },
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font={"color": "#0A0A0A", "family": "sans-serif"},
        margin={"l": 12, "r": 12, "t": 36, "b": 34},
        height=135,
        legend={
            "orientation": "h",
            "yanchor": "top",
            "y": -0.22,
            "xanchor": "left",
            "x": 0.0,
            "font": {"size": 11, "color": "#0A0A0A"},
        },
        xaxis={
            "range": [0, x_upper],
            "ticksuffix": "%",
            "showgrid": False,
            "showline": True,
            "linecolor": "#0A0A0A",
            "tickfont": {"size": 10, "color": "#525252"},
        },
        yaxis={"visible": False},
    )
    return fig


def build_monthly_deductions_chart(result: OfferEvaluationResult) -> go.Figure:
    """Chart 2: Dedicated horizontal bar chart of monthly payroll deductions (PAYE, Pension, Medical, UIF)."""
    d = result.monthly_deductions
    items = [
        ("SARS PAYE", d.paye_monthly, "#0A0A0A"),
        ("Pension", d.employee_pension_monthly, "#525252"),
        ("Medical Aid", d.employee_medical_monthly, "#737373"),
        ("Employee UIF", d.uif_monthly, "#A3A3A3"),
    ]
    labels = [row[0] for row in reversed(items)]
    values = [float(row[1]) for row in reversed(items)]
    colors = [row[2] for row in reversed(items)]
    texts = [format_zar(row[1], decimals=2) for row in reversed(items)]
    max_x = max(values) * 1.32 if max(values) > 0 else 1000.0

    fig = go.Figure(
        go.Bar(
            orientation="h",
            y=labels,
            x=values,
            text=texts,
            textposition="outside",
            textfont={"color": "#0A0A0A", "size": 11},
            marker={"color": colors, "line": {"color": "#0A0A0A", "width": 1}},
            hovertemplate="<b>%{y}</b><br>%{text}/month<extra></extra>",
        )
    )
    fig.update_layout(
        title={
            "text": f"02 // MONTHLY DEDUCTIONS (TOTAL {format_zar(d.total)} · {result.effective_deduction_pct}% OF GROSS)",
            "font": {"size": 11, "color": "#0A0A0A", "family": "monospace"},
            "x": 0.0,
        },
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font={"color": "#0A0A0A", "family": "sans-serif"},
        margin={"l": 12, "r": 24, "t": 40, "b": 20},
        height=250,
        showlegend=False,
        xaxis={
            "range": [0, max_x],
            "gridcolor": "#E5E5E5",
            "showline": True,
            "linecolor": "#0A0A0A",
            "tickprefix": "R ",
            "tickformat": ",.0f",
            "tickfont": {"size": 10, "color": "#525252"},
        },
        yaxis={
            "showline": True,
            "linecolor": "#0A0A0A",
            "tickfont": {"size": 11, "color": "#0A0A0A"},
        },
    )
    return fig


def build_net_vs_rent_and_disposable_chart(result: OfferEvaluationResult) -> go.Figure:
    """Charts 3 & 4: Direct comparison of Net Take-Home Income, Monthly Rent, and Disposable Income."""
    net = result.payslip.net_take_home_monthly
    rent = result.rent.monthly_rent
    disp = result.remaining_after_rent_monthly
    ceiling = result.recommended_max_rent_monthly

    rent_axis = "Rent (Actual)" if result.rent.is_custom_rent else "Rent (Illustrative)"
    disp_color = "#0055FF" if disp >= ZERO else "#0A0A0A"

    categories = ["Net Take-Home", rent_axis, "Disposable Income"]
    values = [float(net), float(rent), float(disp)]
    texts = [format_zar(net, 0), format_zar(rent, 0), format_zar(disp, 0)]
    colors = ["#0A0A0A", "#737373", disp_color]

    max_y = max(float(net), float(rent), abs(float(disp)), float(ceiling)) * 1.24
    min_y = min(0.0, float(disp) * 1.28)

    fig = go.Figure(
        go.Bar(
            x=categories,
            y=values,
            text=texts,
            textposition="outside",
            textfont={"color": "#0A0A0A", "size": 11},
            marker={"color": colors, "line": {"color": "#0A0A0A", "width": 1}},
            hovertemplate="<b>%{x}</b><br>%{text}/month<extra></extra>",
        )
    )
    if ceiling > ZERO:
        fig.add_hline(
            y=float(ceiling),
            line_width=1,
            line_dash="dash",
            line_color="#0055FF",
            annotation_text=f"30% Net Guideline ({format_zar(ceiling, 0)})",
            annotation_position="top right",
            annotation_font={"size": 10, "color": "#0055FF", "family": "monospace"},
        )

    rent_pct_title = (
        "N/A (NET <= R 0)"
        if net <= ZERO
        else f"{result.rent_to_net_pct}% NET"
    )
    fig.update_layout(
        title={
            "text": f"03 & 04 // NET INCOME VS RENT ({rent_pct_title}) & DISPOSABLE INCOME",
            "font": {"size": 11, "color": "#0A0A0A", "family": "monospace"},
            "x": 0.0,
        },
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font={"color": "#0A0A0A", "family": "sans-serif"},
        margin={"l": 12, "r": 12, "t": 40, "b": 20},
        height=250,
        showlegend=False,
        xaxis={
            "showline": True,
            "linecolor": "#0A0A0A",
            "tickfont": {"size": 11, "color": "#0A0A0A"},
        },
        yaxis={
            "range": [min_y, max_y],
            "gridcolor": "#E5E5E5",
            "zeroline": True,
            "zerolinecolor": "#0A0A0A",
            "tickprefix": "R ",
            "tickformat": ",.0f",
            "tickfont": {"size": 10, "color": "#525252"},
        },
    )
    return fig


def build_comparison_bar_chart(comparison: OfferComparisonResult) -> go.Figure:
    """Grouped bar chart comparing Offer A (#0A0A0A) vs Offer B (#0055FF) across key stages."""
    a = comparison.offer_a
    b = comparison.offer_b
    stages = [
        "Gross Salary",
        "PAYE Tax",
        "Net Take-Home",
        "Monthly Rent",
        "Disposable Income",
    ]
    vals_a = [
        a.payslip.gross_monthly,
        a.payslip.tax.net_paye_monthly,
        a.payslip.net_take_home_monthly,
        a.rent.monthly_rent,
        a.remaining_after_rent_monthly,
    ]
    vals_b = [
        b.payslip.gross_monthly,
        b.payslip.tax.net_paye_monthly,
        b.payslip.net_take_home_monthly,
        b.rent.monthly_rent,
        b.remaining_after_rent_monthly,
    ]

    fig = go.Figure(
        data=[
            go.Bar(
                name=f"Offer A ({a.rent.area_name})",
                x=stages,
                y=[float(v) for v in vals_a],
                text=[format_zar(v, decimals=0) for v in vals_a],
                textposition="outside",
                marker={"color": "#0A0A0A", "line": {"color": "#0A0A0A", "width": 1}},
                hovertemplate="<b>Offer A — %{x}</b><br>%{text}/mo<extra></extra>",
            ),
            go.Bar(
                name=f"Offer B ({b.rent.area_name})",
                x=stages,
                y=[float(v) for v in vals_b],
                text=[format_zar(v, decimals=0) for v in vals_b],
                textposition="outside",
                marker={"color": "#0055FF", "line": {"color": "#0A0A0A", "width": 1}},
                hovertemplate="<b>Offer B — %{x}</b><br>%{text}/mo<extra></extra>",
            ),
        ]
    )
    peak = max(float(max(vals_a)), float(max(vals_b))) * 1.22
    trough = min(0.0, float(min(vals_a + vals_b)) * 1.25)

    fig.update_layout(
        barmode="group",
        title={
            "text": "OFFER A VS OFFER B // MONTHLY COMPARISON (GROSS, PAYE, NET, RENT & DISPOSABLE)",
            "font": {"size": 11, "color": "#0A0A0A", "family": "monospace"},
            "x": 0.0,
        },
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font={"color": "#0A0A0A", "family": "sans-serif"},
        margin={"l": 12, "r": 12, "t": 44, "b": 22},
        height=360,
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "right",
            "x": 1.0,
            "font": {"size": 11, "color": "#0A0A0A"},
        },
        xaxis={
            "showline": True,
            "linecolor": "#0A0A0A",
            "linewidth": 1,
            "tickfont": {"size": 11, "color": "#0A0A0A"},
        },
        yaxis={
            "range": [trough, peak],
            "gridcolor": "#E5E5E5",
            "zeroline": True,
            "zerolinecolor": "#0A0A0A",
            "zerolinewidth": 1,
            "tickprefix": "R ",
            "tickformat": ",.0f",
            "tickfont": {"size": 11, "color": "#525252"},
        },
    )
    return fig


# ---------------------------------------------------------------------------
# Reactive Session State Callbacks (Zero Reload Friction, Engine-Delegated Conversions)
# ---------------------------------------------------------------------------


def _init_offer_state(
    prefix: str,
    default_monthly_gross: float,
    default_area_id: str,
    default_unit_type: str = "one_bed",
    default_rent_mode: str = RENT_MODE_ILLUSTRATIVE,
    default_actual_rent: float = 6500.0,
) -> None:
    """Initialise st.session_state keys for an offer prefix cleanly."""
    defaults: dict[str, Any] = {
        f"{prefix}_freq": "Monthly",
        f"{prefix}_prev_freq": "Monthly",
        f"{prefix}_gross": float(default_monthly_gross),
        f"{prefix}_age_cat": AGE_LABELS[0],
        f"{prefix}_pen_basis": "% of Gross",
        f"{prefix}_prev_pen_basis": "% of Gross",
        f"{prefix}_pen_val": 7.5,
        f"{prefix}_ee_med": 2800.0,
        f"{prefix}_med_dependants": 1,  # Main member (1) + 1 dependant = 2 beneficiaries
        f"{prefix}_er_pen": 0.0,
        f"{prefix}_er_med": 0.0,
        f"{prefix}_area": default_area_id,
        f"{prefix}_unit": default_unit_type,
        f"{prefix}_rent_mode": default_rent_mode,
        f"{prefix}_prev_rent_mode": default_rent_mode,
        f"{prefix}_actual_rent": float(default_actual_rent),
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def _on_rent_mode_change(prefix: str, rent_data: dict[str, Any]) -> None:
    """Seed user-provided rent input from active area/unit benchmark when switching modes."""
    new_mode = st.session_state[f"{prefix}_rent_mode"]
    old_mode = st.session_state.get(f"{prefix}_prev_rent_mode", new_mode)
    if new_mode != old_mode:
        if new_mode == RENT_MODE_ACTUAL:
            area_id = st.session_state.get(f"{prefix}_area", "randburg")
            unit_type = st.session_state.get(f"{prefix}_unit", "one_bed")
            bench = get_rent_estimate(area_id=area_id, unit_type=unit_type, rent_data=rent_data)
            st.session_state[f"{prefix}_actual_rent"] = float(bench.benchmark_rent)
        st.session_state[f"{prefix}_prev_rent_mode"] = new_mode


def _on_frequency_change(prefix: str) -> None:
    """Convert gross salary cleanly via src.salary_engine helpers when switching Monthly <-> Annual."""
    new_freq = st.session_state[f"{prefix}_freq"]
    old_freq = st.session_state[f"{prefix}_prev_freq"]
    if new_freq != old_freq:
        current = to_decimal(st.session_state[f"{prefix}_gross"], "Gross salary")
        converted = (
            monthly_to_annual(current) if new_freq == "Annual" else annual_to_monthly(current)
        )
        st.session_state[f"{prefix}_gross"] = float(converted)
        st.session_state[f"{prefix}_prev_freq"] = new_freq


def _on_pension_basis_change(prefix: str) -> None:
    """Convert pension figure smoothly between % of Gross and Fixed Monthly ZAR."""
    new_basis = st.session_state[f"{prefix}_pen_basis"]
    old_basis = st.session_state[f"{prefix}_prev_pen_basis"]
    if new_basis != old_basis:
        gross_val = to_decimal(st.session_state[f"{prefix}_gross"], "Gross salary")
        freq = st.session_state[f"{prefix}_freq"]
        gross_mo = gross_val if freq == "Monthly" else annual_to_monthly(gross_val)
        cur_pen = to_decimal(st.session_state[f"{prefix}_pen_val"], "Pension")

        if new_basis == "Fixed Monthly ZAR":
            converted = (
                calculate_employee_pension(gross_mo, cur_pen, "percentage")
                if gross_mo > ZERO and cur_pen < Decimal("100")
                else ZERO
            )
            st.session_state[f"{prefix}_pen_val"] = float(converted)
        else:
            if gross_mo > ZERO:
                pct = quantize_cents((cur_pen / gross_mo) * Decimal("100"))
                st.session_state[f"{prefix}_pen_val"] = float(min(Decimal("50.00"), pct))
            else:
                st.session_state[f"{prefix}_pen_val"] = 7.5
        st.session_state[f"{prefix}_prev_pen_basis"] = new_basis


def _copy_offer_state(src_prefix: str, dst_prefix: str) -> None:
    """Copy all offer input fields from src_prefix to dst_prefix without page reload."""
    suffixes = (
        "freq",
        "prev_freq",
        "gross",
        "age_cat",
        "pen_basis",
        "prev_pen_basis",
        "pen_val",
        "ee_med",
        "med_dependants",
        "er_pen",
        "er_med",
        "area",
        "unit",
        "rent_mode",
        "prev_rent_mode",
        "actual_rent",
    )
    for sfx in suffixes:
        src_key = f"{src_prefix}_{sfx}"
        if src_key in st.session_state:
            st.session_state[f"{dst_prefix}_{sfx}"] = st.session_state[src_key]


def _set_gross_preset(prefix: str, monthly_amount: float) -> None:
    """Populate or clear gross salary respecting the active Monthly/Annual frequency."""
    freq = st.session_state.get(f"{prefix}_freq", "Monthly")
    val_dec = to_decimal(monthly_amount, "Preset gross")
    st.session_state[f"{prefix}_gross"] = (
        float(val_dec) if freq == "Monthly" else float(monthly_to_annual(val_dec))
    )


# ---------------------------------------------------------------------------
# Screen 01: Calculator Input Panel
# ---------------------------------------------------------------------------


def render_calculator_panel(
    prefix: str,
    areas: dict[str, str],
    units: dict[str, dict[str, str]],
    rent_data: dict[str, Any],
    tax_tables: dict[str, Any],
    default_monthly_gross: float = 45_000.0,
    default_area_id: str = "randburg",
    default_rent_mode: str = RENT_MODE_ILLUSTRATIVE,
    default_actual_rent: float = 6500.0,
    show_reset_controls: bool = True,
) -> tuple[OfferParameters | None, Decimal]:
    """Render structured inputs for Salary, Deductions, and Johannesburg Location & Rent."""
    _init_offer_state(
        prefix=prefix,
        default_monthly_gross=default_monthly_gross,
        default_area_id=default_area_id,
        default_rent_mode=default_rent_mode,
        default_actual_rent=default_actual_rent,
    )

    # 01 // SALARY INFORMATION
    render_section_rule("01", "SALARY INFORMATION")
    st.radio(
        "Salary Frequency",
        options=["Monthly", "Annual"],
        horizontal=True,
        key=f"{prefix}_freq",
        on_change=_on_frequency_change,
        args=(prefix,),
    )
    freq = st.session_state[f"{prefix}_freq"]
    salary_period = "monthly" if freq == "Monthly" else "annual"
    step_val = 1_000.0 if salary_period == "monthly" else 12_000.0

    gross_raw = st.number_input(
        f"Gross {'Monthly' if salary_period == 'monthly' else 'Annual'} Salary (ZAR)",
        min_value=0.0,
        max_value=50_000_000.0,
        step=step_val,
        format="%.2f",
        key=f"{prefix}_gross",
    )
    gross_dec = to_decimal(gross_raw, "Gross salary")
    gross_mo_preview = gross_dec if salary_period == "monthly" else annual_to_monthly(gross_dec)
    gross_yr_preview = gross_dec if salary_period == "annual" else monthly_to_annual(gross_dec)

    if gross_dec > ZERO:
        equiv_str = (
            f"Annual equivalent: {format_zar(gross_yr_preview)} / year"
            if salary_period == "monthly"
            else f"Monthly equivalent: {format_zar(gross_mo_preview)} / month"
        )
        st.caption(equiv_str)

    if show_reset_controls:
        b1, b2 = st.columns(2)
        with b1:
            st.button(
                "Clear to R 0",
                key=f"{prefix}_btn_clear",
                width="stretch",
                on_click=_set_gross_preset,
                args=(prefix, 0.0),
            )
        with b2:
            st.button(
                "Example (R 45k/mo)",
                key=f"{prefix}_btn_example",
                width="stretch",
                on_click=_set_gross_preset,
                args=(prefix, 45_000.0),
            )

    # 02 // EMPLOYMENT DEDUCTIONS & TAXPAYER PROFILE
    render_section_rule("02", "EMPLOYMENT DEDUCTIONS")
    age_cat_label = st.selectbox(
        "Taxpayer Age Category (SARS Section 6 Rebate)",
        options=AGE_LABELS,
        key=f"{prefix}_age_cat",
    )
    taxpayer_age = AGE_LABEL_TO_INT[age_cat_label]

    st.selectbox(
        "Pension Contribution Basis",
        options=["% of Gross", "Fixed Monthly ZAR"],
        key=f"{prefix}_pen_basis",
        on_change=_on_pension_basis_change,
        args=(prefix,),
    )
    pen_basis = st.session_state[f"{prefix}_pen_basis"]
    pension_mode = "percentage" if "%" in pen_basis else "fixed_monthly"

    if pension_mode == "percentage":
        pen_raw = st.number_input(
            "Employee Pension Contribution (%)",
            min_value=0.0,
            max_value=99.0,
            step=0.5,
            format="%.2f",
            key=f"{prefix}_pen_val",
        )
        pen_dec = to_decimal(pen_raw, "Employee pension")
        if gross_mo_preview > ZERO:
            try:
                ee_pen_preview = calculate_employee_pension(
                    gross_mo_preview, pen_dec, "percentage"
                )
                st.caption(f"Monthly pension deduction: {format_zar(ee_pen_preview)} / month")
            except ValidationError:
                pass
    else:
        pen_raw = st.number_input(
            "Employee Pension Contribution (ZAR / month)",
            min_value=0.0,
            max_value=500_000.0,
            step=250.0,
            format="%.2f",
            key=f"{prefix}_pen_val",
        )
        pen_dec = to_decimal(pen_raw, "Employee pension")

    ee_med_raw = st.number_input(
        "Employee Medical Aid Contribution (ZAR / month)",
        min_value=0.0,
        max_value=100_000.0,
        step=200.0,
        format="%.2f",
        key=f"{prefix}_ee_med",
    )
    dependants_count = st.number_input(
        "Number of Medical Scheme Dependants (excluding yourself)",
        min_value=0,
        max_value=14,
        step=1,
        key=f"{prefix}_med_dependants",
        help=(
            "Enter 0 if only you (the main member) are covered; enter 1 for spouse/child, etc. "
            "SARS Section 6A credits apply only when medical aid contributions exceed R 0.00."
        ),
    )

    with st.expander("Optional: Employer Pension & Medical Contributions", expanded=False):
        er_pen_raw = st.number_input(
            "Employer Pension Contribution (ZAR / month)",
            min_value=0.0,
            max_value=500_000.0,
            step=250.0,
            format="%.2f",
            key=f"{prefix}_er_pen",
            help="Employer contributions are Seventh Schedule fringe benefits and are not subtracted from your gross salary.",
        )
        er_med_raw = st.number_input(
            "Employer Medical Aid Subsidy (ZAR / month)",
            min_value=0.0,
            max_value=100_000.0,
            step=250.0,
            format="%.2f",
            key=f"{prefix}_er_med",
            help="Taxable fringe benefit included in gross remuneration for PAYE calculation.",
        )

    ee_med_dec = to_decimal(ee_med_raw, "Employee medical aid")
    er_med_dec = to_decimal(er_med_raw, "Employer medical subsidy")
    has_medical_scheme = (ee_med_dec + er_med_dec) > ZERO
    total_beneficiaries = (1 + int(dependants_count)) if has_medical_scheme else 0

    mtc_monthly_preview, _ = calculate_medical_tax_credits(
        total_beneficiaries,
        has_medical_contribution=has_medical_scheme,
        tax_tables=tax_tables,
    )
    if has_medical_scheme:
        st.caption(
            f"Covered members: 1 main member + {int(dependants_count)} dependant(s) "
            f"· SARS Section 6A credit: {format_zar(mtc_monthly_preview)} / month"
        )
    else:
        st.caption("No medical aid contribution entered · SARS Section 6A credit: R 0.00 / month")

    # 03 // LOCATION AND RENT (EXPLICIT USER-PROVIDED VS ILLUSTRATIVE ESTIMATE DISTINCTION)
    render_section_rule("03", "JOHANNESBURG LOCATION & RENT")
    area_keys = list(areas.keys())
    area_id = st.selectbox(
        "Johannesburg-Area Location",
        options=area_keys,
        format_func=lambda k: areas[k],
        key=f"{prefix}_area",
    )

    rent_mode = st.radio(
        "Rent Source",
        options=[RENT_MODE_ACTUAL, RENT_MODE_ILLUSTRATIVE],
        key=f"{prefix}_rent_mode",
        on_change=_on_rent_mode_change,
        args=(prefix, rent_data),
        help="Distinguishes your confirmed monthly rent from an illustrative Johannesburg market estimate.",
    )

    unit_keys = list(units.keys())
    if rent_mode == RENT_MODE_ILLUSTRATIVE:
        unit_type = st.selectbox(
            "Illustrative Unit Type",
            options=unit_keys,
            format_func=lambda k: units[k]["label"],
            key=f"{prefix}_unit",
        )
        preview_rent = get_rent_estimate(area_id=area_id, unit_type=unit_type, rent_data=rent_data)
        st.markdown(
            f"""
            <div class="pdv-rent-meta">
                <strong>ILLUSTRATIVE MARKET ESTIMATE // {html.escape(preview_rent.area_name)} ({html.escape(preview_rent.unit_label)}):</strong>
                {format_zar(preview_rent.benchmark_rent)} / month<br/>
                <span style="color:#525252;">
                    Published market range: {format_zar(preview_rent.published_range_min, 0)} &ndash;
                    {format_zar(preview_rent.published_range_max, 0)}/mo &middot;
                    Source: {html.escape(preview_rent.source_name)} (Verified {html.escape(preview_rent.retrieved_date)})
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        custom_rent_dec: Decimal | None = None
    else:
        unit_type = st.session_state.get(f"{prefix}_unit", "one_bed")
        actual_raw = st.number_input(
            "Actual Monthly Rent (ZAR — enter R 0.00 if rent-free)",
            min_value=0.0,
            max_value=250_000.0,
            step=250.0,
            format="%.2f",
            key=f"{prefix}_actual_rent",
        )
        custom_rent_dec = to_decimal(actual_raw, "Actual monthly rent")
        ref_rent = get_rent_estimate(area_id=area_id, unit_type=unit_type, rent_data=rent_data)
        st.markdown(
            f"""
            <div class="pdv-rent-meta">
                <strong>USER-PROVIDED RENT ACTIVE:</strong> {format_zar(custom_rent_dec)} / month in {html.escape(ref_rent.area_name)}<br/>
                <span style="color:#525252;">
                    Reference only (not used in calculation): {html.escape(ref_rent.area_name)} {html.escape(ref_rent.unit_label)}
                    illustrative band is {format_zar(ref_rent.published_range_min, 0)} &ndash;
                    {format_zar(ref_rent.published_range_max, 0)}/mo.
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    if gross_dec <= ZERO:
        return None, gross_dec

    params = OfferParameters(
        gross_amount=gross_dec,
        salary_period=salary_period,
        age=taxpayer_age,
        pension_mode=pension_mode,
        employee_pension_value=pen_dec,
        employer_pension_monthly=to_decimal(er_pen_raw, "Employer pension"),
        employee_medical_monthly=ee_med_dec,
        employer_medical_monthly=er_med_dec,
        medical_beneficiaries=total_beneficiaries,
        area_id=area_id,
        unit_type=unit_type,
        custom_rent_monthly=custom_rent_dec,
    )
    return params, gross_dec


# ---------------------------------------------------------------------------
# Screen 02 (Financial Results) & Screen 03 (Visualisations & Breakdown)
# ---------------------------------------------------------------------------


def render_financial_results_screen(result: OfferEvaluationResult) -> None:
    """Render all 8 required financial outputs with clear rent provenance badges."""
    p = result.payslip
    r = result.rent
    is_deficit = result.remaining_after_rent_monthly < ZERO
    rent_badge = _rent_source_badge(r.is_custom_rent)

    render_position_banner(
        "ACTUAL FINANCIAL POSITION",
        f"{rent_badge}<div style='margin-top:0.4rem;'>{html.escape(result.position_summary)}</div>",
    )

    h1, h2 = st.columns(2)
    with h1:
        render_metric_tile(
            code="01",
            label="NET TAKE-HOME SALARY",
            value_str=format_zar(p.net_take_home_monthly),
            sublabel_str=(
                f"{p.net_to_gross_pct}% of gross · "
                f"{format_zar(p.net_take_home_annual, 0)} / year · "
                f"Effective deductions: {result.effective_deduction_pct}%"
            ),
            is_primary=True,
            is_hero=True,
            accent_value=True,
        )
    with h2:
        disp_sub = (
            "Rent ratio N/A (net salary <= R 0.00)"
            if p.net_take_home_monthly <= ZERO
            else (
                f"Rent is {result.rent_to_net_pct}% of net pay "
                f"(30% guideline: {format_zar(result.recommended_max_rent_monthly, 0)}/mo)"
            )
        )
        render_metric_tile(
            code="02",
            label="REMAINING DISPOSABLE INCOME",
            value_str=format_zar(result.remaining_after_rent_monthly),
            sublabel_str=disp_sub,
            tag_html=_affordability_tag_html(result.affordability_band, is_deficit=is_deficit),
            is_primary=True,
            is_hero=True,
            accent_value=False,
        )

    render_section_rule("ITEMISED MONTHLY RESULTS", "GROSS, DEDUCTIONS & HOUSING")

    c1, c2, c3 = st.columns(3)
    with c1:
        render_metric_tile(
            code="03",
            label="GROSS SALARY",
            value_str=format_zar(p.gross_monthly),
            sublabel_str=f"{format_zar(p.gross_annual, 0)} / year gross",
        )
    with c2:
        render_metric_tile(
            code="04",
            label="PAYE ESTIMATE",
            value_str=f"-{format_zar(p.tax.net_paye_monthly)}",
            sublabel_str=(
                f"{p.tax.effective_paye_rate_pct}% effective · "
                f"{p.tax.marginal_tax_rate_pct}% marginal bracket"
            ),
        )
    with c3:
        render_metric_tile(
            code="05",
            label="UIF",
            value_str=f"-{format_zar(p.tax.employee_uif_monthly)}",
            sublabel_str="1% employee levy (capped at R 177.12/mo)",
        )

    c4, c5, c6 = st.columns(3)
    with c4:
        pen_sub = (
            f"{result.parameters.employee_pension_value}% of gross · S11F tax-deductible"
            if result.parameters.pension_mode == "percentage"
            else "Fixed monthly contribution · S11F tax-deductible"
        )
        render_metric_tile(
            code="06",
            label="PENSION",
            value_str=f"-{format_zar(p.employee_pension_monthly)}",
            sublabel_str=pen_sub,
        )
    with c5:
        render_metric_tile(
            code="07",
            label="MEDICAL AID",
            value_str=f"-{format_zar(p.employee_medical_monthly)}",
            sublabel_str=(
                f"{result.parameters.medical_beneficiaries} covered member(s) · "
                f"S6A credit {format_zar(p.tax.medical_credits_monthly, 0)}/mo"
            ),
        )
    with c6:
        rent_sub = (
            f"{r.area_name} · Actual rent entered by user"
            if r.is_custom_rent
            else f"{r.area_name} ({r.unit_label}) · Illustrative market assumption"
        )
        render_metric_tile(
            code="08",
            label="MONTHLY RENT",
            value_str=f"-{format_zar(r.monthly_rent)}",
            sublabel_str=rent_sub,
            tag_html=rent_badge,
        )

    render_section_rule("SYSTEM DIAGNOSTICS", "STATUTORY & HOUSING NOTES")
    for idx, note in enumerate(result.diagnostics):
        accent = "border-left: 3px solid #0055FF;" if idx == 0 else ""
        st.markdown(
            f'<div class="pdv-formula-card" style="{accent}padding:0.75rem 1rem;">{html.escape(note)}</div>',
            unsafe_allow_html=True,
        )


def render_visualisations_and_breakdown_screen(result: OfferEvaluationResult) -> None:
    """Render all 4 required Plotly visualisations, monthly/annual ledger, and formula cards."""
    render_section_rule("A", "GROSS SALARY ALLOCATION")
    st.markdown('<div class="pdv-chart-frame">', unsafe_allow_html=True)
    st.plotly_chart(
        build_gross_allocation_waterfall(result),
        width="stretch",
        theme=None,
        config={"displayModeBar": False},
    )
    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown('<div class="pdv-chart-frame">', unsafe_allow_html=True)
    st.plotly_chart(
        build_gross_share_stacked_bar(result),
        width="stretch",
        theme=None,
        config={"displayModeBar": False},
    )
    st.markdown("</div>", unsafe_allow_html=True)

    render_section_rule("B", "MONTHLY DEDUCTIONS & NET INCOME VS RENT / DISPOSABLE INCOME")
    v1, v2 = st.columns(2)
    with v1:
        st.markdown('<div class="pdv-chart-frame">', unsafe_allow_html=True)
        st.plotly_chart(
            build_monthly_deductions_chart(result),
            width="stretch",
            theme=None,
            config={"displayModeBar": False},
        )
        st.markdown("</div>", unsafe_allow_html=True)
    with v2:
        st.markdown('<div class="pdv-chart-frame">', unsafe_allow_html=True)
        st.plotly_chart(
            build_net_vs_rent_and_disposable_chart(result),
            width="stretch",
            theme=None,
            config={"displayModeBar": False},
        )
        st.markdown("</div>", unsafe_allow_html=True)

    render_section_rule("C", "MONTHLY VS ANNUAL COMPARISON LEDGER")
    st.dataframe(
        build_payslip_dataframe(result),
        width="stretch",
        hide_index=True,
    )

    render_section_rule("D", "STEP-BY-STEP CALCULATION EXPLANATIONS")
    for step in result.formula_explanations:
        render_formula_card(step)


def render_assumptions_and_sources(tax_tables: dict[str, Any], rent_data: dict[str, Any]) -> None:
    """Render statutory tables, illustrative rental sources, and explicit financial assumptions."""
    with st.expander("SARS 2027 Statutory Tables, Illustrative Rental Sources & Assumptions", expanded=False):
        render_section_rule("SARS 2027", str(tax_tables["period_label"]))
        c1, c2 = st.columns([1.25, 1.0])
        with c1:
            bracket_rows = [
                {
                    "Annual Taxable Income (ZAR)": (
                        f"R {int(b['min_taxable']):,} – R {int(b['max_taxable']):,}"
                        if b["max_taxable"] is not None
                        else f"R {int(b['min_taxable']):,} and above"
                    ),
                    "Base Tax": f"R {int(b['base_tax']):,}",
                    "Marginal Rate": f"{Decimal(b['marginal_rate']) * 100:.0f}%",
                }
                for b in tax_tables["brackets"]
            ]
            st.dataframe(pd.DataFrame(bracket_rows), width="stretch", hide_index=True)
        with c2:
            reb = tax_tables["rebates"]
            thr = tax_tables["thresholds"]
            mtc = tax_tables["medical_tax_credits_s6a_monthly"]
            s11f = tax_tables["retirement_deduction_s11f"]
            uif = tax_tables["uif"]
            st.markdown(
                f"- **Primary Rebate (<65):** R {int(reb['primary']):,} (Threshold: R {int(thr['under_65']):,})\n"
                f"- **Secondary Rebate (65–74):** +R {int(reb['secondary_65_plus']):,} (Threshold: R {int(thr['age_65_to_74']):,})\n"
                f"- **Tertiary Rebate (75+):** +R {int(reb['tertiary_75_plus']):,} (Threshold: R {int(thr['age_75_plus']):,})\n"
                f"- **Section 6A Credits:** R {mtc['main_member']}/mo main, R {mtc['first_dependant']}/mo 1st dependant, "
                f"R {mtc['additional_dependant']}/mo additional\n"
                f"- **Section 11F Cap:** {Decimal(s11f['max_remuneration_rate']) * 100:.1f}% up to **R {int(s11f['annual_cap']):,}/year**\n"
                f"- **UIF Ceiling:** 1% up to **R {Decimal(uif['monthly_earnings_ceiling']):,.2f}/mo** (**R {uif['max_monthly_employee_contribution']}/mo** max)"
            )
            for src in tax_tables["sources"]:
                st.caption(
                    f"{src['authority']} — [{src['title']}]({src['url']}) (Verified {src['verified_date']})"
                )

        render_section_rule("ILLUSTRATIVE JOHANNESBURG RENTS", "PUBLISHED BENCHMARKS & RANGES")
        prov = rent_data["provincial_reference"]
        st.caption(
            f"Gauteng provincial transactional reference: R {Decimal(prov['gauteng_average_monthly_rent']):,.2f}/month "
            f"({prov['source_name']}, verified {prov['retrieved_date']})."
        )
        rent_rows = []
        for area_meta in rent_data["areas"].values():
            rm = area_meta["rents_monthly"]
            r1 = area_meta["published_ranges_monthly"]["one_bed"]
            r2 = area_meta["published_ranges_monthly"]["two_bed"]
            rent_rows.append(
                {
                    "Area": area_meta["name"],
                    "Studio": f"R {Decimal(rm['studio']):,.0f}",
                    "1-Bed (Published Band)": (
                        f"R {Decimal(rm['one_bed']):,.0f} "
                        f"(R {Decimal(r1['min']):,.0f}–R {Decimal(r1['max']):,.0f})"
                    ),
                    "2-Bed (Published Band)": (
                        f"R {Decimal(rm['two_bed']):,.0f} "
                        f"(R {Decimal(r2['min']):,.0f}–R {Decimal(r2['max']):,.0f})"
                    ),
                    "Source": area_meta["source_name"],
                    "Verified": area_meta["retrieved_date"],
                }
            )
        st.dataframe(pd.DataFrame(rent_rows), width="stretch", hide_index=True)

        render_section_rule("EXPLICIT ASSUMPTIONS & EXCLUSIONS", "MODELING BOUNDARIES")
        for assumption in EXPLICIT_ASSUMPTIONS:
            st.markdown(f"- {assumption}")


# ---------------------------------------------------------------------------
# Main Application Entrypoint
# ---------------------------------------------------------------------------


def main() -> None:
    st.set_page_config(
        page_title="philldevoid // Offer Reality Check",
        layout="wide",
    )
    inject_design_system_css()

    try:
        tax_tables, rent_data = get_cached_configurations()
    except Exception as exc:  # pragma: no cover
        render_state_notice(
            kicker="SYSTEM CONFIGURATION ERROR",
            message=f"Could not load statutory tax or rental configuration: {exc}",
            resolution="Verify data/tax_tables_2027.json and data/rent_estimates.json exist and contain valid JSON.",
        )
        return

    areas = list_johannesburg_areas(rent_data)
    units = list_unit_types(rent_data)

    render_masthead(period_label=str(tax_tables["period_label"]))

    mode_single, mode_compare = st.tabs(
        [
            "MODE 01 // SINGLE OFFER ANALYSIS",
            "MODE 02 // OFFER COMPARISON (A VS B)",
        ]
    )

    # =======================================================================
    # MODE 01: Calculator + Financial Results & Visualisations/Breakdown
    # =======================================================================
    with mode_single:
        col_calc, col_stage = st.columns([1.0, 1.75], gap="large")
        with col_calc:
            single_params, single_gross = render_calculator_panel(
                prefix="single",
                areas=areas,
                units=units,
                rent_data=rent_data,
                tax_tables=tax_tables,
                default_monthly_gross=45_000.0,
                default_area_id="randburg",
                default_rent_mode=RENT_MODE_ILLUSTRATIVE,
                default_actual_rent=6_500.0,
                show_reset_controls=True,
            )

        with col_stage:
            if single_params is None or single_gross <= ZERO:
                render_state_notice(
                    kicker="STATE // AWAITING GROSS SALARY INPUT",
                    message=(
                        "Enter a gross monthly or annual salary greater than R 0.00 in the calculator "
                        "panel to calculate SARS 2027 PAYE, UIF, net take-home salary, and Greater "
                        "Johannesburg disposable income."
                    ),
                    resolution="Enter your salary on the left or click 'Example (R 45k/mo)'.",
                    is_empty_state=True,
                )
            else:
                try:
                    evaluation = evaluate_offer(
                        single_params, tax_tables=tax_tables, rent_data=rent_data
                    )
                    sub_results, sub_visuals = st.tabs(
                        [
                            "01 // FINANCIAL RESULTS",
                            "02 // VISUALISATION & BREAKDOWN",
                        ]
                    )
                    with sub_results:
                        render_financial_results_screen(evaluation)
                    with sub_visuals:
                        render_visualisations_and_breakdown_screen(evaluation)
                except ValidationError as exc:
                    render_state_notice(
                        kicker="INPUT CONSTRAINT // VALIDATION CHECK",
                        message=str(exc),
                        resolution=(
                            "Ensure monthly pension and medical aid deductions are below monthly gross "
                            "salary, and confirm whether salary was entered as Monthly or Annual."
                        ),
                    )

        st.write("")
        render_assumptions_and_sources(tax_tables=tax_tables, rent_data=rent_data)

    # =======================================================================
    # MODE 02: Offer Comparison (Offer A vs Offer B)
    # =======================================================================
    with mode_compare:
        act1, act2, _ = st.columns([1.0, 1.0, 1.5])
        with act1:
            st.button(
                "Sync Offer A from Single Offer",
                key="btn_sync_single_to_a",
                width="stretch",
                on_click=_copy_offer_state,
                args=("single", "cmp_a"),
            )
        with act2:
            st.button(
                "Copy Offer A Inputs -> Offer B",
                key="btn_copy_a_to_b",
                width="stretch",
                on_click=_copy_offer_state,
                args=("cmp_a", "cmp_b"),
            )

        col_a, col_b = st.columns(2, gap="large")
        with col_a:
            render_section_rule("OFFER A", "BASELINE OFFER")
            params_a, gross_a = render_calculator_panel(
                prefix="cmp_a",
                areas=areas,
                units=units,
                rent_data=rent_data,
                tax_tables=tax_tables,
                default_monthly_gross=45_000.0,
                default_area_id="randburg",
                default_rent_mode=RENT_MODE_ILLUSTRATIVE,
                default_actual_rent=6_500.0,
                show_reset_controls=False,
            )
        with col_b:
            render_section_rule("OFFER B", "COMPETING OFFER")
            params_b, gross_b = render_calculator_panel(
                prefix="cmp_b",
                areas=areas,
                units=units,
                rent_data=rent_data,
                tax_tables=tax_tables,
                default_monthly_gross=48_000.0,
                default_area_id="sandton",
                default_rent_mode=RENT_MODE_ILLUSTRATIVE,
                default_actual_rent=10_750.0,
                show_reset_controls=False,
            )

        st.write("")
        if params_a is None or params_b is None or gross_a <= ZERO or gross_b <= ZERO:
            render_state_notice(
                kicker="STATE // AWAITING BOTH OFFER SALARIES",
                message="Both Offer A and Offer B require a gross salary greater than R 0.00 to compute comparison differences.",
                resolution="Enter positive gross salaries for both offers above.",
                is_empty_state=True,
            )
        else:
            try:
                cmp_res = compare_offers(
                    params_a, params_b, tax_tables=tax_tables, rent_data=rent_data
                )
                rec_badge = (
                    f'<span class="pdv-tag pdv-tag--blue">RECOMMENDATION: {html.escape(cmp_res.recommended_offer)}</span>'
                    if cmp_res.recommended_offer != "Equal"
                    else '<span class="pdv-tag pdv-tag--outline">EQUAL DISPOSABLE INCOME</span>'
                )
                rent_provenance_note = (
                    f"Offer A rent: {'User-Provided' if cmp_res.offer_a.rent.is_custom_rent else 'Illustrative Estimate'} · "
                    f"Offer B rent: {'User-Provided' if cmp_res.offer_b.rent.is_custom_rent else 'Illustrative Estimate'}"
                )
                render_position_banner(
                    "FINANCIAL RECOMMENDATION (ENTERED INFORMATION ONLY)",
                    f"{rec_badge}<div style='margin-top:0.45rem;'>{html.escape(cmp_res.verdict)}</div>"
                    f"<div style='margin-top:0.35rem;font-size:0.8rem;color:#525252;'>{html.escape(rent_provenance_note)}</div>",
                )

                # Four Required Comparison Difference Cards: Gross, PAYE, Net, Disposable
                d1, d2, d3, d4 = st.columns(4)
                with d1:
                    render_metric_tile(
                        code="DIFF 01",
                        label="GROSS INCOME (B − A)",
                        value_str=f"{format_signed_zar(cmp_res.gross_monthly_delta, 0)}/mo",
                        sublabel_str=f"{format_signed_zar(cmp_res.gross_annual_delta, 0)} / year",
                    )
                with d2:
                    render_metric_tile(
                        code="DIFF 02",
                        label="PAYE ESTIMATE (B − A)",
                        value_str=f"{format_signed_zar(cmp_res.paye_monthly_delta, 0)}/mo",
                        sublabel_str=f"{format_signed_zar(cmp_res.paye_annual_delta, 0)} / year",
                    )
                with d3:
                    render_metric_tile(
                        code="DIFF 03",
                        label="NET TAKE-HOME (B − A)",
                        value_str=f"{format_signed_zar(cmp_res.net_monthly_delta, 0)}/mo",
                        sublabel_str=f"{format_signed_zar(cmp_res.net_annual_delta, 0)} / year",
                        is_primary=True,
                    )
                with d4:
                    render_metric_tile(
                        code="DIFF 04",
                        label="DISPOSABLE INCOME (B − A)",
                        value_str=f"{format_signed_zar(cmp_res.remaining_after_rent_monthly_delta, 0)}/mo",
                        sublabel_str=(
                            f"{format_signed_zar(cmp_res.remaining_after_rent_annual_delta, 0)}/yr · "
                            f"Parity gross: {format_zar(cmp_res.parity_gross_monthly_for_b, 0)}/mo"
                        ),
                        is_primary=True,
                        accent_value=True,
                    )

                st.markdown('<div class="pdv-chart-frame">', unsafe_allow_html=True)
                st.plotly_chart(
                    build_comparison_bar_chart(cmp_res),
                    width="stretch",
                    theme=None,
                    config={"displayModeBar": False},
                )
                st.markdown("</div>", unsafe_allow_html=True)

                render_section_rule("COMPARISON MATRIX", "OFFER A VS OFFER B")
                st.dataframe(
                    build_comparison_dataframe(cmp_res),
                    width="stretch",
                    hide_index=True,
                )
            except ValidationError as exc:
                render_state_notice(
                    kicker="COMPARISON INPUT CONSTRAINT",
                    message=str(exc),
                    resolution="Ensure pension and medical aid deductions remain below gross salary on both offers.",
                )

    st.markdown(
        """
        <div style="border-top:1px solid #0A0A0A;margin-top:2.5rem;padding-top:0.85rem;font-size:0.78rem;color:#525252;">
            <strong>philldevoid // Offer Reality Check</strong> &mdash; Deterministic estimates calculated using
            official SARS 2027 Tax Year (1 March 2026 &ndash; 28 February 2027) statutory tables and clearly labelled
            user-provided or illustrative Greater Johannesburg rental figures. For planning clarity only; not registered
            tax or financial advice.
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
