from pathlib import Path
import streamlit as st
from premium_core import inject_css

ROOT = Path(__file__).resolve().parent

st.set_page_config(
    page_title="AdSpend IQ Pro",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

inject_css()

with st.sidebar:
    st.markdown(
        "<div class=\"premium-brand\"><b>ADSPEND IQ PRO</b><p>UNIFIED MARKETING INTELLIGENCE</p></div>",
        unsafe_allow_html=True
    )

def add_existing(target, filename, title, icon):
    if (ROOT / filename).is_file():
        target.append(st.Page(filename, title=title, icon=icon))

project1 = [
    st.Page(
        "premium_pages/p1_sentiment.py",
        title="3D Sentiment Studio", icon="💬"
    )
]
add_existing(
    project1, "pages/7_Project_1_Connection.py",
    "Existing Sentiment Integration", "🔗"
)

project2 = [
    st.Page(
        "premium_pages/p2_advertising.py",
        title="Executive Analytics Pro", icon="📈"
    )
]
for filename, title, icon in [
    ("pages/1_Executive_Overview.py", "Executive Overview", "🏠"),
    ("pages/2_Campaign_Analytics.py", "Campaign Analytics", "📊"),
    ("pages/3_Audience_Insights.py", "Audience Insights", "👥"),
    ("pages/4_Big_Data_Benchmarks.py", "Big Data Benchmarks", "⚡"),
    ("pages/5_Budget_Optimizer.py", "Budget Optimizer", "💰"),
    ("pages/6_Reports_Export.py", "Reports & Export", "📄")
]:
    add_existing(project2, filename, title, icon)

project3 = [
    st.Page(
        "premium_pages/p3_csv_studio.py",
        title="CSV Upload & AI Studio", icon="📤"
    ),
    st.Page(
        "premium_pages/p3_social.py",
        title="Audience 3D Studio", icon="🧠"
    )
]
for filename, title, icon in [
    ("pages/8_Audience_Clustering.py", "Audience Clustering", "👥"),
    ("pages/9_Content_Intelligence.py", "Content Intelligence", "🎬"),
    ("pages/10_Anomaly_Detection.py", "Anomaly Detection", "🔎"),
    ("pages/11_Marketing_Opportunities.py", "Marketing Opportunities", "💡")
]:
    add_existing(project3, filename, title, icon)

navigation = {
    "PROJECT 1 - SENTIMENT INTELLIGENCE": project1,
    "PROJECT 2 - ADVERTISING INTELLIGENCE": project2,
    "PROJECT 3 - SOCIAL INTELLIGENCE": project3
}

navigation["Project 4"] = [
    st.Page(
        "premium_pages/p4_video_publisher.py",
        title="Video Publisher",
        url_path="video-publisher",
    )
]


page = st.navigation(
    navigation, position="sidebar", expanded=True
)
page.run()

