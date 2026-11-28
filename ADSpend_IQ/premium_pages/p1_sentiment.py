import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from premium_core import heading, plot, sankey, text_3d, auto_csv, demo_sentiment

heading(
    "PROJECT 01 / NLP INTELLIGENCE",
    "Sentiment Intelligence Studio",
    "Explore customer opinions, discussion patterns and 3D text relationships."
)

uploaded = st.file_uploader(
    "Optional: Upload Project 1 analyzed comments CSV",
    type=["csv"], key="pro_sentiment_upload"
)

if uploaded is not None:
    df = pd.read_csv(uploaded)
    source = "Uploaded CSV"
else:
    df, source = auto_csv({"sentiment"})
    if df is None:
        df = demo_sentiment()
        source = "Synthetic demo"

df.columns = [str(c).strip().lower() for c in df.columns]
if "sentiment" not in df.columns:
    st.error("CSV needs a sentiment column.")
    st.stop()

df["sentiment"] = df["sentiment"].fillna("Unknown").astype(str).str.title()
if "video_title" not in df.columns:
    df["video_title"] = "Imported discussion"
df["video_title"] = df["video_title"].fillna("Unknown video")

if source == "Synthetic demo":
    st.warning("SYNTHETIC DEMO: Upload Project 1 CSV for actual results.")
else:
    st.caption("Data source: " + str(source))

total = len(df)
positive = int(df["sentiment"].eq("Positive").sum())
negative = int(df["sentiment"].eq("Negative").sum())
neutral = int(df["sentiment"].eq("Neutral").sum())

c1, c2, c3, c4 = st.columns(4)
c1.metric("Analyzed Comments", f"{total:,}")
c2.metric("Positive", f"{positive:,}")
c3.metric("Negative", f"{negative:,}")
c4.metric("Neutral", f"{neutral:,}")

videos = sorted(df["video_title"].astype(str).unique())
selected = st.multiselect(
    "Video / Content Filter", videos, default=videos
)
filtered = df[df["video_title"].isin(selected)].copy()
if filtered.empty:
    st.info("Select at least one source.")
    st.stop()

left, right = st.columns(2)
with left:
    counts = filtered["sentiment"].value_counts().reset_index()
    counts.columns = ["sentiment", "count"]
    fig = px.pie(
        counts, names="sentiment", values="count", hole=0.64,
        title="Sentiment Distribution"
    )
    plot(fig)

with right:
    breakdown = filtered.groupby(
        ["video_title", "sentiment"], as_index=False
    ).size().rename(columns={"size": "count"})
    fig = px.treemap(
        breakdown, path=["video_title", "sentiment"],
        values="count", color="sentiment",
        title="Sentiment Treemap by Content"
    )
    plot(fig)

st.subheader("Interactive Source-to-Sentiment Flow")
plot(sankey(
    breakdown, "video_title", "sentiment", "count",
    "Sankey: Content Source to Customer Sentiment"
), height=480)

text_column = None
for candidate in ["clean_text", "comment_text", "text"]:
    if candidate in filtered.columns:
        text_column = candidate
        break

if text_column:
    st.subheader("3D Text Similarity Projection")
    try:
        fig = text_3d(
            filtered, text_column, "sentiment",
            "TF-IDF + TruncatedSVD (3D)"
        )
        if fig is not None:
            plot(fig, height=620)
            st.caption(
                "3D axes are unsupervised text projections, not sentiment probabilities."
            )
        else:
            st.info("Not enough distinct text features for 3D projection.")
    except ValueError as exc:
        st.info("3D projection unavailable: " + str(exc))

st.subheader("Sentiment Data Explorer")
display_columns = [
    c for c in ["comment_text", "clean_text", "sentiment", "video_title"]
    if c in filtered.columns
]
st.dataframe(filtered[display_columns].head(500), use_container_width=True)
st.download_button(
    "Download filtered sentiment CSV",
    filtered.to_csv(index=False).encode("utf-8-sig"),
    "sentiment_intelligence.csv", "text/csv"
)
