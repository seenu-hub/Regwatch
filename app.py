import pandas as pd
import streamlit as st

from regwatch import db, health
from regwatch.cli import load_sources

st.set_page_config(page_title="Regulatory Watch", layout="wide")
con = db.connect()
df = pd.read_sql("SELECT * FROM items ORDER BY first_seen DESC", con)

st.title("Indian Regulatory Updates")
tab1, tab2 = st.tabs(["Updates", "Source health"])

with tab1:
    if df.empty:
        st.info("No data yet. Run `python -m regwatch run` first.")
    else:
        c1, c2, c3, c4 = st.columns(4)
        regs = c1.multiselect("Regulator", sorted(df["regulator"].unique()))
        all_tags = sorted({t.strip() for s in df["tags"] for t in s.split(",") if t.strip()})
        tags = c2.multiselect("Topic", all_tags)
        q = c3.text_input("Search title / summary")
        only_new = c4.checkbox("Hide first-load backlog", value=True)
        view = df.copy()
        if regs:
            view = view[view["regulator"].isin(regs)]
        if tags:
            view = view[view["tags"].apply(lambda s: any(t in s for t in tags))]
        if q:
            m = view["title"].str.contains(q, case=False) | view["summary"].str.contains(q, case=False)
            view = view[m]
        if only_new:
            view = view[view["baseline"] == 0]
        view = view.assign(flag=view["priority"].map({1: "🔴", 0: ""}))
        st.caption(f"{len(view)} items")
        st.dataframe(
            view[["flag", "first_seen", "published", "regulator", "title", "tags", "summary", "url"]],
            column_config={"url": st.column_config.LinkColumn("Link", display_text="open"),
                           "first_seen": "Detected", "published": "Published"},
            hide_index=True, use_container_width=True)

with tab2:
    runs = pd.read_sql("SELECT source, MAX(run_at) last_run, "
                       "SUM(ok) ok_runs, COUNT(*) total_runs FROM runs GROUP BY source", con)
    st.dataframe(runs, hide_index=True, use_container_width=True)
    for w in health.warnings(con, load_sources()):
        st.warning(w)
