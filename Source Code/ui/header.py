"""The bar at the top of every page: app title on the left, current date and time (IST) on the right.

Streamlit has no built-in header with our own content, so the bar is a small piece of HTML fixed to
the top of the window. The clock is a few lines of JavaScript that run in the browser. That way it
keeps ticking without asking the server anything, and it uses the standard "Asia/Kolkata" time zone
(IST, UTC+5:30) whatever the time zone of the learner's computer is.
"""

import streamlit as st

HEADER_HTML = """
<style>
.app-header {
    position: fixed; top: 0; left: 0; right: 0; height: 3.75rem; z-index: 1000000;
    display: flex; align-items: center; justify-content: space-between;
    padding: 0 2rem; background: white; border-bottom: 3px solid #262730;
}
.app-header .app-title { font-size: 1.6rem; font-weight: 700; color: #262730; }
.app-header .app-clock { font-size: 0.95rem; font-weight: 600; color: #262730; }
</style>
<div class="app-header">
    <span class="app-title">\U0001F393 Personalized Tutor</span>
    <span class="app-clock" id="ist-clock"></span>
</div>
<script>
// Streamlit draws the page again after every click, which runs this script again: stop the old timer first.
clearInterval(window.istClockTimer);
function showTime() {
    const clock = document.getElementById("ist-clock");
    if (!clock) { return; }
    clock.textContent = new Date().toLocaleString("en-IN", {
        timeZone: "Asia/Kolkata", weekday: "short", day: "2-digit", month: "short", year: "numeric",
        hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: true,
    }) + " IST";
}
showTime();
window.istClockTimer = setInterval(showTime, 1000);
</script>
"""


def show_header() -> None:
    """Draw the header bar."""
    st.html(HEADER_HTML, unsafe_allow_javascript=True)
