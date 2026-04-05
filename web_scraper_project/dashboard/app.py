"""
dashboard/app.py
─────────────────────────────────────────────────────────────────
Streamlit dashboard for visualising scraped data.
Run with:  streamlit run dashboard/app.py

Features:
  • Live data from SQLite DB
  • Interactive filters (author, tags, rating, price)
  • Plotly charts: bar, scatter, pie, histogram
  • Data table with search
  • Export to CSV from UI
  • Trigger scraper from sidebar
"""
from __future__ import annotations

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from database.db_manager import SQLDatabase

# ── Page Config ───────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Web Scraper Dashboard",
    page_icon="🕷️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────

st.markdown("""
<style>
    .metric-card {
        background: linear-gradient(135deg, #1a1a2e, #16213e);
        border-radius: 12px;
        padding: 20px;
        border-left: 4px solid #e94560;
        color: white;
    }
    .stMetric { background: #0f3460; border-radius: 8px; padding: 12px; }
</style>
""", unsafe_allow_html=True)

# ── DB Connection ─────────────────────────────────────────────────────────────

@st.cache_resource
def get_db():
    return SQLDatabase("sqlite")

@st.cache_data(ttl=30)
def load_quotes():
    db = get_db()
    try:
        rows = db.fetch_all("quotes")
        return pd.DataFrame(rows) if rows else pd.DataFrame()
    except Exception:
        return pd.DataFrame()

@st.cache_data(ttl=30)
def load_books():
    db = get_db()
    try:
        rows = db.fetch_all("books")
        return pd.DataFrame(rows) if rows else pd.DataFrame()
    except Exception:
        return pd.DataFrame()

# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.title("🕷️ Scraper Dashboard")
    st.divider()

    section = st.radio("View", ["📊 Overview", "💬 Quotes", "📚 Books", "🚀 Run Scraper"])
    st.divider()

    st.caption("Auto-refresh every 30s")
    if st.button("🔄 Refresh Data"):
        st.cache_data.clear()
        st.rerun()

# ── Load Data ─────────────────────────────────────────────────────────────────

quotes_df = load_quotes()
books_df  = load_books()

# ── Overview ──────────────────────────────────────────────────────────────────

if section == "📊 Overview":
    st.title("📊 Scraper Overview")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Quotes",  len(quotes_df) if not quotes_df.empty else 0)
    c2.metric("Unique Authors", quotes_df["author"].nunique() if not quotes_df.empty else 0)
    c3.metric("Total Books",   len(books_df)  if not books_df.empty else 0)
    c4.metric("Avg Book Price (£)",
              f"{books_df['price_gbp'].mean():.2f}" if not books_df.empty and "price_gbp" in books_df else "N/A")

    st.divider()
    col_left, col_right = st.columns(2)

    with col_left:
        st.subheader("Top 10 Authors by Quotes")
        if not quotes_df.empty:
            top_authors = quotes_df["author"].value_counts().head(10).reset_index()
            top_authors.columns = ["Author", "Quotes"]
            fig = px.bar(top_authors, x="Quotes", y="Author", orientation="h",
                         color="Quotes", color_continuous_scale="reds")
            fig.update_layout(showlegend=False, height=350)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No quotes data yet. Run the scraper first.")

    with col_right:
        st.subheader("Books by Rating")
        if not books_df.empty and "rating" in books_df.columns:
            rc = books_df["rating"].value_counts().sort_index().reset_index()
            rc.columns = ["Rating", "Count"]
            fig2 = px.pie(rc, values="Count", names="Rating",
                          color_discrete_sequence=px.colors.sequential.RdBu)
            fig2.update_layout(height=350)
            st.plotly_chart(fig2, use_container_width=True)
        else:
            st.info("No books data yet.")

    if not books_df.empty and "price_gbp" in books_df.columns and "rating" in books_df.columns:
        st.subheader("Price vs Rating (Books)")
        fig3 = px.scatter(
            books_df, x="rating", y="price_gbp",
            hover_data=["title"] if "title" in books_df.columns else None,
            color="rating", color_continuous_scale="viridis",
            labels={"price_gbp": "Price (£)", "rating": "Rating (stars)"},
        )
        st.plotly_chart(fig3, use_container_width=True)

# ── Quotes ────────────────────────────────────────────────────────────────────

elif section == "💬 Quotes":
    st.title("💬 Quotes Explorer")

    if quotes_df.empty:
        st.warning("No quotes found. Run the scraper to populate data.")
    else:
        col1, col2 = st.columns([2, 1])
        with col1:
            author_filter = st.multiselect(
                "Filter by Author",
                options=sorted(quotes_df["author"].unique()),
                default=[],
            )
        with col2:
            search = st.text_input("Search text")

        filtered = quotes_df.copy()
        if author_filter:
            filtered = filtered[filtered["author"].isin(author_filter)]
        if search:
            filtered = filtered[filtered["text"].str.contains(search, case=False, na=False)]

        st.info(f"Showing {len(filtered)} / {len(quotes_df)} quotes")
        st.dataframe(
            filtered[["author", "text", "tags", "born_location"]].rename(columns={
                "author": "Author", "text": "Quote", "tags": "Tags", "born_location": "Born In"
            }),
            use_container_width=True, height=400,
        )

        # Tag distribution
        if "tags" in filtered.columns:
            all_tags = ", ".join(filtered["tags"].dropna()).split(", ")
            tag_series = pd.Series(all_tags).value_counts().head(15)
            if not tag_series.empty:
                st.subheader("Top Tags")
                fig = px.bar(tag_series, color=tag_series.values,
                             color_continuous_scale="plasma",
                             labels={"index": "Tag", "value": "Count"})
                st.plotly_chart(fig, use_container_width=True)

        csv = filtered.to_csv(index=False).encode("utf-8")
        st.download_button("⬇️ Download CSV", csv, "quotes.csv", "text/csv")

# ── Books ─────────────────────────────────────────────────────────────────────

elif section == "📚 Books":
    st.title("📚 Books Explorer")

    if books_df.empty:
        st.warning("No books found. Run the scraper to populate data.")
    else:
        c1, c2 = st.columns(2)
        min_rating = c1.slider("Min Rating ⭐", 1, 5, 1)
        max_price  = c2.slider("Max Price £",  0.0, 60.0, 60.0, 0.5)

        filtered = books_df[
            (books_df["rating"] >= min_rating) &
            (books_df["price_gbp"] <= max_price)
        ]
        st.info(f"Showing {len(filtered)} / {len(books_df)} books")

        display_cols = [c for c in ["title", "rating", "price_gbp", "availability"] if c in filtered.columns]
        st.dataframe(filtered[display_cols], use_container_width=True, height=400)

        col_a, col_b = st.columns(2)
        with col_a:
            st.subheader("Price Distribution")
            fig = px.histogram(filtered, x="price_gbp", nbins=20,
                               color_discrete_sequence=["#e94560"])
            st.plotly_chart(fig, use_container_width=True)
        with col_b:
            st.subheader("Avg Price by Rating")
            avg = filtered.groupby("rating")["price_gbp"].mean().reset_index()
            fig2 = px.bar(avg, x="rating", y="price_gbp",
                          color="price_gbp", color_continuous_scale="teal")
            st.plotly_chart(fig2, use_container_width=True)

        csv = filtered.to_csv(index=False).encode("utf-8")
        st.download_button("⬇️ Download CSV", csv, "books.csv", "text/csv")

# ── Run Scraper ───────────────────────────────────────────────────────────────

elif section == "🚀 Run Scraper":
    st.title("🚀 Run Scraper")

    with st.form("scrape_form"):
        scraper   = st.selectbox("Scraper", ["quotes", "books"])
        max_pages = st.slider("Max Pages", 1, 10, 3)
        submit    = st.form_submit_button("▶ Start Scraping")

    if submit:
        with st.spinner(f"Scraping {scraper} ({max_pages} pages)…"):
            try:
                if scraper == "quotes":
                    from scraper.quotes_scraper import QuotesScraper
                    from scraper.data_processor import DataProcessor
                    s = QuotesScraper(max_pages=max_pages)
                    records = s.run()
                    dp = DataProcessor(records).clean().extract_word_count()
                    dp.export_all("quotes")
                    db_inst = get_db()
                    db_inst.save_quotes(dp.df.to_dict("records"))
                    st.success(f"✅ Scraped {len(records)} quotes!")
                else:
                    from scraper.books_scraper import BooksScraper
                    from scraper.data_processor import DataProcessor
                    s = BooksScraper(max_pages=max_pages)
                    records = s.run()
                    dp = DataProcessor(records).clean()
                    dp.export_all("books")
                    db_inst = get_db()
                    db_inst.save_books(dp.df.to_dict("records"))
                    st.success(f"✅ Scraped {len(records)} books!")

                st.cache_data.clear()
                st.rerun()
            except Exception as exc:
                st.error(f"Scraping failed: {exc}")
