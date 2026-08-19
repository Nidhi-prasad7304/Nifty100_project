import streamlit as st

st.set_page_config(
    page_title="Nifty 100 Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


st.title("Nifty 100 Analytics")

st.sidebar.title("Navigation")

st.sidebar.info("""
    Nifty 100 Analytics Dashboard

    Explore company financials, screening,
    peer comparisons, trends, sectors,
    capital allocation and reports.
    """)

st.header("Welcome to Nifty 100 Analytics")

st.write("""
    Use the pages in the sidebar to explore the Nifty 100
    companies and their financial analytics.
    """)
