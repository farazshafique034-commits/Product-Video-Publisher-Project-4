from urllib.error import URLError
from urllib.request import urlopen

import streamlit as st
from streamlit.components.v1 import iframe as legacy_iframe

PUBLISHER_URL = "http://127.0.0.1:8010"
SCREENS = {
    "Products & videos": "/products/",
    "Schedule & upload status": "/schedule/",
    "Campaign Insights": "/insights/",
    "YouTube": "/youtube/",
}

st.title("Project 4 · Product Video Publisher")

try:
    with urlopen(f"{PUBLISHER_URL}/", timeout=2) as response:
        policy = response.headers.get("Content-Security-Policy", "")
        if "frame-ancestors http://127.0.0.1:8510" not in policy:
            st.error("Start the combined dashboard using run-all-projects.py.")
            st.stop()
except (URLError, OSError):
    st.error("The video publisher is offline. Start it using run-all-projects.py.")
    st.stop()

screen = st.radio("Publisher section", list(SCREENS), horizontal=True)
if screen == "YouTube":
    st.markdown(f"[Open Google authorization in a separate tab]({PUBLISHER_URL}/youtube/)")

render_frame = getattr(st, "iframe", legacy_iframe)
render_frame(f"{PUBLISHER_URL}{SCREENS[screen]}", height=900)
