"""Custom CSS styling for a clean, modern, lightweight Streamlit interface."""

import streamlit as st


CUSTOM_CSS = """
<style>
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
        max-width: 1280px;
    }
    .email-card {
        border: 1px solid rgba(128, 128, 128, 0.22);
        border-radius: 10px;
        padding: 1rem 1.2rem;
        margin-bottom: 0.85rem;
        background-color: rgba(255, 255, 255, 0.02);
    }
    .badge {
        display: inline-block;
        padding: 0.18rem 0.6rem;
        border-radius: 999px;
        font-size: 0.76rem;
        font-weight: 600;
        margin-right: 0.4rem;
    }
    .urgency-Critical { background-color: #fde8e8; color: #9b1c1c; border: 1px solid #f8b4b4; }
    .urgency-High { background-color: #feecdc; color: #9a3412; border: 1px solid #fdba74; }
    .urgency-Medium { background-color: #fef3c7; color: #92400e; border: 1px solid #fcd34d; }
    .urgency-Low { background-color: #e5e7eb; color: #374151; border: 1px solid #d1d5db; }
    .cat-badge { background-color: #e0f2fe; color: #075985; border: 1px solid #bae6fd; }
    .unread-dot {
        display: inline-block;
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background-color: #2563eb;
        margin-right: 6px;
    }
    .muted-meta {
        color: #6b7280;
        font-size: 0.85rem;
    }
</style>
"""


def inject_styles() -> None:
    """Inject global CSS into the Streamlit app."""
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
