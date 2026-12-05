"""Shared look for every page: page header, number formatting and chart styling.
Used by both members so all pages look like one product."""
import streamlit as st

ACCENT = "#0E7C7B"
MUTED = "#5B6B76"
APP_NAME = "SupplyView"

_CSS = """
<style>
/* Narrower, centred content like a real web app */
.block-container {max-width: 1280px; padding-top: 2rem; padding-bottom: 3rem;}
/* Page header */
.sv-eyebrow {font-size: .78rem; letter-spacing: .08em; text-transform: uppercase;
             color: #5B6B76; font-weight: 600; margin-bottom: .1rem;}
.sv-title {font-family: 'Space Grotesk', sans-serif; font-size: 2.1rem; font-weight: 700;
           color: #1B2631; margin: 0; line-height: 1.15;}
.sv-subtitle {color: #5B6B76; margin: .35rem 0 1.2rem; font-size: 1rem;}
/* Chart card titles */
.sv-card-title {font-weight: 600; font-size: 1.02rem; color: #1B2631; margin-bottom: 0;}
.sv-card-note {color: #5B6B76; font-size: .86rem; margin-top: .1rem;}
/* Hide Streamlit's footer */
footer {visibility: hidden;}
</style>
"""


def page_header(title: str, subtitle: str = "", eyebrow: str = "Analyse des commandes fournisseurs"):
    """Apply the shared CSS and draw the page title block."""
    st.markdown(_CSS, unsafe_allow_html=True)
    st.markdown(
        f'<div class="sv-eyebrow">{eyebrow}</div>'
        f'<h1 class="sv-title">{title}</h1>'
        f'<p class="sv-subtitle">{subtitle}</p>',
        unsafe_allow_html=True,
    )


def card_title(title: str, note: str = ""):
    """Title and one-line explanation at the top of a chart card."""
    st.markdown(f'<p class="sv-card-title">{title}</p>'
                + (f'<p class="sv-card-note">{note}</p>' if note else ""),
                unsafe_allow_html=True)


def fmt(value: float, decimals: int = 0) -> str:
    """French-style number: 249 452 389 -> '249,5 M', 49 890 -> '49 890'."""
    if abs(value) >= 1_000_000:
        return f"{value / 1_000_000:,.1f} M".replace(",", " ").replace(".", ",")
    return f"{value:,.{decimals}f}".replace(",", " ").replace(".", ",")


def style_fig(fig, height: int = 340):
    """Same clean look for every Plotly chart."""
    fig.update_layout(
        template="plotly_white",
        height=height,
        margin=dict(l=10, r=10, t=10, b=10),
        font=dict(family="Inter, sans-serif", size=13, color="#1B2631"),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        hoverlabel=dict(bgcolor="white", font_size=13),
        showlegend=False,
        title=None,
    )
    fig.update_xaxes(showgrid=False, linecolor="#DDE3E7", title_font=dict(color=MUTED))
    fig.update_yaxes(gridcolor="#EEF1F3", zeroline=False, title_font=dict(color=MUTED))
    return fig
