"""Black & Purple enterprise SaaS theme styling for FinOpsFlow Streamlit dashboard."""

from __future__ import annotations

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

BLACK_PURPLE_PALETTE = {
    "main_bg": "#080710",
    "sidebar_bg": "#100B20",
    "header_bg": "#0D0919",
    "kpi_card_bg": "#171027",
    "secondary_card_bg": "#1B1230",
    "primary": "#7C3AED",
    "violet": "#8B5CF6",
    "secondary_purple": "#6D28D9",
    "lavender": "#C4B5FD",
    "soft_purple": "#A78BFA",
    "text": "#F8FAFC",
    "subtext": "#B8B1CC",
    "border": "#30204A",
    "grid": "#30204A",
    "success": "#22C55E",
    "warning": "#F59E0B",
    "error": "#EF4444",
}

PURPLE_CHART_COLORWAY = [
    "#7C3AED",
    "#8B5CF6",
    "#A78BFA",
    "#C4B5FD",
    "#6D28D9",
    "#D946EF",
]


def _register_plotly_template() -> str:
    """Register the Black & Purple Plotly template built on plotly_dark."""
    template_name = "finops_black_purple"
    base_dark = pio.templates["plotly_dark"]
    tpl = go.layout.Template(base_dark)
    tpl.layout.update(
        colorway=PURPLE_CHART_COLORWAY,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(16, 11, 32, 0.55)",
        font=dict(color="#F8FAFC", family="Inter, Plus Jakarta Sans, sans-serif", size=12),
        title=dict(font=dict(color="#F8FAFC", size=15)),
        xaxis=dict(
            gridcolor="#30204A",
            linecolor="#30204A",
            zerolinecolor="#30204A",
            tickfont=dict(color="#F8FAFC"),
            title_font=dict(color="#F8FAFC"),
        ),
        yaxis=dict(
            gridcolor="#30204A",
            linecolor="#30204A",
            zerolinecolor="#30204A",
            tickfont=dict(color="#F8FAFC"),
            title_font=dict(color="#F8FAFC"),
        ),
        legend=dict(
            bgcolor="rgba(23, 16, 39, 0.72)",
            bordercolor="#30204A",
            borderwidth=1,
            font=dict(color="#C4B5FD"),
        ),
        hoverlabel=dict(
            bgcolor="#100B20",
            bordercolor="#8B5CF6",
            font=dict(color="#F8FAFC", size=12),
        ),
    )
    pio.templates[template_name] = tpl
    return template_name


def apply_theme(mode: str = "Light") -> str:
    """Inject Black & Purple enterprise CSS and return the matching Plotly template."""
    p = BLACK_PURPLE_PALETTE
    is_deep = mode.lower() == "dark"
    main_bg = "#06050D" if is_deep else p["main_bg"]

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
            font-family: 'Inter', 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
            background-color: {main_bg};
            color: {p["text"]};
        }}
        header[data-testid="stHeader"] {{
            background-color: {p["header_bg"]};
            border-bottom: 1px solid {p["border"]};
        }}

        /* Headings & Typography */
        .stApp h1, .stApp h2, .stApp h3, .stApp h4 {{
            color: {p["text"]} !important;
            font-weight: 700;
            letter-spacing: -0.015em;
        }}
        .stApp p, .stApp li, .stApp label, .stApp [data-testid="stCaptionContainer"] {{
            color: {p["subtext"]};
        }}
        .stApp hr {{
            border-color: {p["border"]};
        }}

        /* Top Application Header Banner */
        .finops-app-header {{
            background: linear-gradient(135deg, {p["header_bg"]} 0%, {p["secondary_card_bg"]} 65%, rgba(124, 58, 237, 0.22) 100%);
            border: 1px solid {p["border"]};
            border-radius: 14px;
            padding: 16px 22px;
            margin-bottom: 18px;
            box-shadow: 0 8px 24px rgba(8, 7, 16, 0.45);
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 12px;
        }}
        .finops-header-left {{
            display: flex;
            align-items: center;
            gap: 14px;
        }}
        .finops-logo-badge {{
            width: 42px;
            height: 42px;
            border-radius: 11px;
            background: linear-gradient(135deg, {p["primary"]} 0%, {p["violet"]} 100%);
            display: flex;
            align-items: center;
            justify-content: center;
            color: #FFFFFF;
            font-weight: 800;
            font-size: 1.1rem;
            box-shadow: 0 4px 14px rgba(124, 58, 237, 0.35);
            flex-shrink: 0;
        }}
        .finops-header-title {{
            color: {p["text"]};
            font-size: 1.28rem;
            font-weight: 700;
            line-height: 1.2;
            margin: 0;
        }}
        .finops-header-subtitle {{
            color: {p["lavender"]};
            font-size: 0.84rem;
            margin: 2px 0 0 0;
        }}
        .finops-header-pills {{
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 8px;
        }}
        .finops-pill {{
            background-color: {p["kpi_card_bg"]};
            border: 1px solid {p["border"]};
            color: {p["lavender"]};
            border-radius: 999px;
            padding: 5px 12px;
            font-size: 0.78rem;
            font-weight: 500;
        }}

        /* Sidebar Navigation */
        section[data-testid="stSidebar"] {{
            background-color: {p["sidebar_bg"]};
            border-right: 1px solid {p["border"]};
        }}
        section[data-testid="stSidebar"] h1,
        section[data-testid="stSidebar"] h2,
        section[data-testid="stSidebar"] h3,
        section[data-testid="stSidebar"] label,
        section[data-testid="stSidebar"] p,
        section[data-testid="stSidebar"] span {{
            color: {p["text"]} !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] {{
            color: {p["subtext"]} !important;
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] > label {{
            border-radius: 10px;
            padding: 7px 11px;
            margin-bottom: 4px;
            border: 1px solid transparent;
            transition: background-color 0.15s ease, border-color 0.15s ease;
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] > label:hover {{
            background-color: rgba(124, 58, 237, 0.16);
            border-color: {p["border"]};
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) {{
            background: linear-gradient(90deg, {p["primary"]} 0%, {p["secondary_purple"]} 100%);
            border-color: {p["violet"]};
            box-shadow: 0 4px 14px rgba(124, 58, 237, 0.30);
        }}

        /* Inputs, Selectboxes & Date Filters */
        section[data-testid="stSidebar"] input,
        section[data-testid="stSidebar"] div[data-baseweb="select"] > div,
        .stApp input,
        .stApp div[data-baseweb="select"] > div {{
            background-color: {p["kpi_card_bg"]} !important;
            color: {p["text"]} !important;
            border: 1px solid {p["border"]} !important;
            border-radius: 8px !important;
        }}
        div[data-baseweb="popover"],
        ul[data-baseweb="menu"] {{
            background-color: {p["sidebar_bg"]} !important;
            border: 1px solid {p["border"]} !important;
        }}
        ul[data-baseweb="menu"] li {{
            color: {p["text"]} !important;
        }}
        ul[data-baseweb="menu"] li:hover {{
            background-color: rgba(124, 58, 237, 0.28) !important;
        }}

        /* KPI Cards */
        div[data-testid="stMetric"] {{
            background: linear-gradient(180deg, {p["kpi_card_bg"]} 0%, {p["secondary_card_bg"]} 100%);
            border: 1px solid {p["border"]};
            border-top: 3px solid {p["violet"]};
            border-radius: 12px;
            padding: 14px 16px;
            box-shadow: 0 4px 16px rgba(8, 7, 16, 0.35);
        }}
        div[data-testid="stMetric"] label,
        div[data-testid="stMetric"] [data-testid="stMetricLabel"] p {{
            color: {p["lavender"]} !important;
            font-size: 0.82rem !important;
            font-weight: 600 !important;
        }}
        div[data-testid="stMetric"] div[data-testid="stMetricValue"] {{
            color: {p["text"]} !important;
            font-size: 1.45rem !important;
            font-weight: 700 !important;
        }}

        /* Dashboard Cards & Containers */
        .finops-card {{
            background-color: {p["kpi_card_bg"]};
            border: 1px solid {p["border"]};
            border-radius: 12px;
            padding: 16px 18px;
            margin-bottom: 12px;
            box-shadow: 0 4px 16px rgba(8, 7, 16, 0.32);
        }}
        .finops-card-title {{
            color: {p["text"]};
            font-size: 1.02rem;
            font-weight: 700;
            margin-bottom: 10px;
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        .finops-insight-item {{
            background-color: {p["secondary_card_bg"]};
            border: 1px solid {p["border"]};
            border-radius: 9px;
            padding: 10px 12px;
            margin-bottom: 8px;
            font-size: 0.86rem;
            color: {p["text"]};
        }}

        /* Tabs */
        button[data-baseweb="tab"] {{
            color: {p["subtext"]} !important;
            background-color: transparent !important;
        }}
        button[data-baseweb="tab"][aria-selected="true"] {{
            color: {p["lavender"]} !important;
            border-bottom-color: {p["violet"]} !important;
            font-weight: 600 !important;
        }}
        div[data-baseweb="tab-border"] {{
            background-color: {p["border"]} !important;
        }}

        /* Buttons */
        button[kind="primary"],
        div[data-testid="stDownloadButton"] > button {{
            background: linear-gradient(90deg, {p["primary"]} 0%, {p["secondary_purple"]} 100%) !important;
            color: {p["text"]} !important;
            border: 1px solid {p["violet"]} !important;
            border-radius: 8px !important;
            font-weight: 600 !important;
        }}
        button[kind="primary"]:hover,
        div[data-testid="stDownloadButton"] > button:hover {{
            background: linear-gradient(90deg, {p["violet"]} 0%, {p["primary"]} 100%) !important;
            border-color: {p["lavender"]} !important;
        }}
        button[kind="secondary"] {{
            background-color: {p["secondary_card_bg"]} !important;
            color: {p["text"]} !important;
            border: 1px solid {p["border"]} !important;
            border-radius: 8px !important;
        }}

        /* Expanders, DataFrames, Plotly Containers & Alerts */
        div[data-testid="stExpander"] {{
            background-color: {p["kpi_card_bg"]};
            border: 1px solid {p["border"]};
            border-radius: 12px;
        }}
        div[data-testid="stDataFrame"] {{
            background-color: {p["kpi_card_bg"]};
            border: 1px solid {p["border"]};
            border-radius: 12px;
            padding: 4px;
        }}
        div[data-testid="stPlotlyChart"] {{
            background-color: {p["kpi_card_bg"]};
            border: 1px solid {p["border"]};
            border-radius: 12px;
            padding: 6px;
            overflow: hidden;
        }}
        div[data-testid="stAlert"] {{
            background-color: {p["secondary_card_bg"]};
            border: 1px solid {p["border"]};
            border-radius: 10px;
            color: {p["text"]};
        }}
        div[data-testid="stAlert"] p {{
            color: {p["text"]} !important;
        }}
        .finops-banner {{
            background-color: {p["secondary_card_bg"]};
            border: 1px solid {p["border"]};
            border-left: 4px solid {p["violet"]};
            border-radius: 10px;
            padding: 10px 14px;
            margin-bottom: 12px;
            font-size: 0.88rem;
            color: {p["text"]};
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )
    return _register_plotly_template()
