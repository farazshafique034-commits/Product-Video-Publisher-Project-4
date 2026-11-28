import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from premium_core import heading, plot, sankey, auto_csv, demo_ads

heading(
    "PROJECT 02 / ADVERTISING ANALYTICS",
    "Advertising Performance Command Center",
    "3D campaign intelligence, conversion funnels and performance comparisons."
)

uploaded = st.file_uploader(
    "Optional: Upload Project 2 marketing campaign CSV",
    type=["csv"], key="pro_ads_upload"
)

if uploaded is not None:
    df = pd.read_csv(uploaded)
    source = "Uploaded CSV"
else:
    df, source = auto_csv({"platform", "spend", "revenue", "conversions"})
    if df is None:
        df = demo_ads()
        source = "Synthetic demo"

df.columns = [str(c).strip().lower() for c in df.columns]
required = {"platform", "spend", "revenue", "conversions"}
if not required.issubset(df.columns):
    st.error("CSV requires platform, spend, revenue and conversions.")
    st.stop()

for name in ["spend", "revenue", "conversions", "impressions", "clicks"]:
    if name not in df.columns:
        df[name] = 0
    df[name] = pd.to_numeric(df[name], errors="coerce").fillna(0)
if "campaign" not in df.columns:
    df["campaign"] = "General campaign"
df["platform"] = df["platform"].fillna("Unknown").astype(str)
df["campaign"] = df["campaign"].fillna("Unknown").astype(str)

if source == "Synthetic demo":
    st.warning("SYNTHETIC DEMO: Upload campaign data to analyze real results.")
else:
    st.caption("Data source: " + str(source))

options = sorted(df["platform"].unique())
selected = st.multiselect("Platforms", options, default=options)
data = df[df["platform"].isin(selected)].copy()
if data.empty:
    st.info("Select at least one platform.")
    st.stop()

spend = data["spend"].sum()
revenue = data["revenue"].sum()
conversions = int(data["conversions"].sum())
roas = revenue / spend if spend > 0 else 0

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Spend (PKR)", f"{spend:,.0f}")
c2.metric("Revenue (PKR)", f"{revenue:,.0f}")
c3.metric("Conversions", f"{conversions:,}")
c4.metric("ROAS", f"{roas:.2f}x")

left, right = st.columns(2)
with left:
    sample = data.sample(min(len(data), 900), random_state=42)
    fig = px.scatter_3d(
        sample, x="spend", y="conversions", z="revenue",
        color="platform", hover_data=["campaign"],
        opacity=0.72,
        title="3D Campaign Performance: Spend / Conversions / Revenue"
    )
    fig.update_traces(marker=dict(size=4))
    plot(fig, height=550)

with right:
    fig = px.treemap(
        data, path=["platform", "campaign"], values="spend",
        color="platform", title="Campaign Investment Treemap"
    )
    plot(fig, height=550)

st.subheader("Campaign Investment Flow")
plot(sankey(
    data, "platform", "campaign", "spend",
    "Advertising Spend: Platform to Campaign"
), height=470)

group = data.groupby("platform", as_index=False)[[
    "spend", "revenue", "conversions", "impressions", "clicks"
]].sum()
group["CTR"] = np.where(
    group["impressions"] > 0,
    group["clicks"] / group["impressions"] * 100, 0
)
group["CVR"] = np.where(
    group["clicks"] > 0,
    group["conversions"] / group["clicks"] * 100, 0
)
group["ROAS"] = np.where(
    group["spend"] > 0, group["revenue"] / group["spend"], 0
)

left, right = st.columns(2)
with left:
    fig = go.Figure()
    metrics = ["CTR", "CVR", "ROAS"]
    maxima = {m: max(float(group[m].max()), 0.000001) for m in metrics}
    for _, row in group.iterrows():
        values = [100 * float(row[m]) / maxima[m] for m in metrics]
        fig.add_trace(go.Scatterpolar(
            r=values + values[:1],
            theta=metrics + metrics[:1],
            fill="toself", name=row["platform"]
        ))
    fig.update_layout(
        title="Relative Platform Performance Radar",
        polar=dict(radialaxis=dict(range=[0, 100], visible=True))
    )
    plot(fig)
    st.caption("Each radar metric is normalized to the best platform.")

with right:
    fig = px.bar(
        group, x="platform", y="ROAS", color="platform",
        title="Return on Ad Spend by Platform", text_auto=".2f"
    )
    plot(fig)

if "date" in data.columns:
    data["date"] = pd.to_datetime(data["date"], errors="coerce")
    dated = data.dropna(subset=["date"])
    if not dated.empty:
        weekly = (
            dated.set_index("date")[["spend", "revenue"]]
            .resample("W").sum().reset_index()
        )
        st.subheader("Revenue and Spend Over Time")
        fig = px.line(
            weekly, x="date", y=["spend", "revenue"],
            markers=True, title="Weekly Advertising Performance"
        )
        plot(fig)

st.subheader("Platform KPI Comparison")
st.dataframe(group, use_container_width=True, hide_index=True)
st.download_button(
    "Download advertising KPI report",
    group.to_csv(index=False).encode("utf-8-sig"),
    "advertising_kpi_report.csv", "text/csv"
)
