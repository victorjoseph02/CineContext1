"""
app.py — CineContext FINAL
Run: streamlit run app.py
"""

import os
import re
import json
import time
import streamlit as st
import streamlit.components.v1 as components
from streamlit_autorefresh import st_autorefresh
from streamlit_js_eval import streamlit_js_eval

from scene_state import build_scene_state, strip_spoiler_fields
from response_logger import build_response_entry, save_response
from web import build_agent


# ─────────────────────────────────────────────
# PAGE CONFIG
# ─────────────────────────────────────────────
st.set_page_config(page_title="CineContext", page_icon="🎬", layout="wide")

st.markdown("""
<style>
    /* Prevent dimming */
    div[data-stale="true"] {
        opacity: 1 !important;
    }
    div[data-testid="stStatusWidget"] {
        visibility: hidden;
    }

    /* Loading bar */
    .loading-bar {
        position: fixed;
        bottom: 80px;
        left: 50%;
        transform: translateX(-50%);
        background: #1e1e1e;
        border: 1px solid #ff4b4b;
        border-radius: 8px;
        padding: 12px 24px;
        display: flex;
        align-items: center;
        gap: 12px;
        z-index: 9999;
        box-shadow: 0 4px 12px rgba(0,0,0,0.5);
    }
    .loading-spinner {
        width: 20px;
        height: 20px;
        border: 3px solid #333;
        border-top: 3px solid #ff4b4b;
        border-radius: 50%;
        animation: spin 1s linear infinite;
    }
    @keyframes spin {
        0% { transform: rotate(0deg); }
        100% { transform: rotate(360deg); }
    }

    /* Scrollable chat container */
    .chat-scroll-container {
        max-height: 400px;
        overflow-y: auto;
        border: 1px solid #333;
        border-radius: 8px;
        padding: 16px;
        margin-bottom: 10px;
        background: #0e1117;
    }
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────
# SRT → VTT
# ─────────────────────────────────────────────
def convert_srt_to_vtt(srt_path, vtt_path):
    if os.path.exists(vtt_path):
        return
    with open(srt_path, "r", encoding="utf-8") as f:
        content = f.read()
    vtt = "WEBVTT\n\n" + re.sub(r"(\d{2}:\d{2}:\d{2}),(\d{3})", r"\1.\2", content)
    with open(vtt_path, "w", encoding="utf-8") as f:
        f.write(vtt)

convert_srt_to_vtt("static/darknight_interrogation.srt",
                    "static/darknight_interrogation.vtt")


# ─────────────────────────────────────────────
# LOAD SCENE
# ─────────────────────────────────────────────
@st.cache_resource
def load_scene():
    with open("data/clip1_darknight_interrogation_scene.json", "r") as f:
        return strip_spoiler_fields(json.load(f))

scene_data = load_scene()


# ─────────────────────────────────────────────
# SESSION STATE
# ─────────────────────────────────────────────
defaults = {
    "messages":       [],
    "agent":          None,
    "agent_built":    False,
    "ask_mode":       False,
    "captured_ts":    None,
    "last_ts":        "00:00:00",
    "thread_id":      "cinecontext-streamlit",
    "pending_query":  None,
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v


# ─────────────────────────────────────────────
# AUTOREFRESH
# ─────────────────────────────────────────────
if not st.session_state.ask_mode and st.session_state.pending_query is None:
    st_autorefresh(interval=10000, key="char_refresh")


# ─────────────────────────────────────────────
# READ TIMESTAMP
# ─────────────────────────────────────────────
raw_ts = streamlit_js_eval(
    js_expressions="window.parent.sessionStorage.getItem('cinecontext_ts')",
    key=f"get_video_ts_{int(time.time())}"
)

if raw_ts and isinstance(raw_ts, str):
    raw_ts = raw_ts.strip()
    if re.fullmatch(r"\d{2}:\d{2}:\d{2}", raw_ts):
        st.session_state.last_ts = raw_ts

current_ts = st.session_state.last_ts


# ─────────────────────────────────────────────
# SCENE STATE + AGENT
# ─────────────────────────────────────────────
current_scene_state = build_scene_state(scene_data, current_ts)

if not st.session_state.agent_built:
    try:
        st.session_state.agent = build_agent(
            build_scene_state(scene_data, "00:00:00"), "00:00:00"
        )
        st.session_state.agent_built = True
    except Exception as e:
        st.error(f"Agent build failed: {e}")


# ═════════════════════════════════════════════
# HEADER ROW — Title + Characters on same line
# ═════════════════════════════════════════════
col_title, col_chars = st.columns([3, 1])

with col_title:
    st.title("🎬 CineContext")
    st.caption(
        f"{scene_data['film']} ({scene_data['year']}) — "
        f"{scene_data['scene_title']}"
    )

with col_chars:
    st.markdown("### 🎭 Characters")
    chars = current_scene_state.get("characters_present", [])
    if not chars:
        st.caption("No characters yet")
    else:
        char_text = " · ".join(
            [f"**{c.get('name','')}** ({c.get('played_by','')})" for c in chars]
        )
        st.markdown(char_text)
    st.markdown(f"⏱ `{current_ts}`")


# ═════════════════════════════════════════════
# VIDEO SECTION (stays at top)
# ═════════════════════════════════════════════
VIDEO_SRC = "/app/static/darknight_interrogation.mp4"
VTT_SRC = "/app/static/darknight_interrogation.vtt"

source_tag = "<" + 'source src="' + VIDEO_SRC + '" type="video/mp4"' + ">"
track_tag = "<" + 'track kind="subtitles" src="' + VTT_SRC + '" srclang="en" label="English" default' + ">"

video_player = (
    "<style>"
    "* {margin:0;padding:0;box-sizing:border-box;}"
    "body {background:#000;}"
    "video {width:100%;height:400px;border-radius:8px;background:#000;display:block;}"
    "</style>"
    '<video id="player" controls>'
    + source_tag
    + track_tag
    + "</video>"
    "<script>"
    "(function(){"
    'const video = document.getElementById("player");'
    "const PARENT = window.parent.sessionStorage;"
    "let positionRestored = false;"

    "function writeTS(){"
    "if (!positionRestored) return;"
    "try{"
    "const t = video.currentTime;"
    'PARENT.setItem("cinecontext_raw_t", t.toString());'
    "const h = String(Math.floor(t/3600)).padStart(2,'0');"
    "const m = String(Math.floor((t%3600)/60)).padStart(2,'0');"
    "const s = String(Math.floor(t%60)).padStart(2,'0');"
    'PARENT.setItem("cinecontext_ts", h+":"+m+":"+s);'
    "}catch(e){}"
    "}"

    "function restorePosition(){"
    "try{"
    'const saved = parseFloat(PARENT.getItem("cinecontext_raw_t")||"0");'
    "if (saved > 0.5) video.currentTime = saved;"
    "}catch(e){}"
    "positionRestored = true;"
    "}"

    "if (video.readyState >= 1){restorePosition();}"
    'else{video.addEventListener("loadedmetadata", restorePosition, {once:true});}'

    "setInterval(writeTS, 500);"
    'video.addEventListener("pause", function(){if(positionRestored) writeTS();});'
    'video.addEventListener("seeked", function(){if(positionRestored) writeTS();});'

    "})();"
    "</script>"
)

components.html(video_player, height=420)

st.divider()


# ═════════════════════════════════════════════
# CHAT SECTION (scrollable container)
# ═════════════════════════════════════════════

# Build chat HTML
chat_html = ""
for msg in st.session_state.messages:
    if msg["role"] == "user":
        chat_html += (
            '<div style="background:#1a1a2e;padding:10px 14px;border-radius:8px;'
            'margin-bottom:8px;border-left:3px solid #ff4b4b;">'
            f'<strong>You:</strong> {msg["content"]}'
            '</div>'
        )
    else:
        badge = ""
        if msg.get("asked_at_ts"):
            badge += f'⏱ {msg["asked_at_ts"]}'
        source = msg.get("source", "")
        if source == "scene_context":
            badge += " · 🟢 scene"
        elif source == "web_search":
            badge += " · 🔵 web"
        elif msg.get("spoiler_blocked"):
            badge += " · 🔴 spoiler blocked"

        chat_html += (
            '<div style="background:#16213e;padding:10px 14px;border-radius:8px;'
            'margin-bottom:8px;border-left:3px solid #4ecca3;">'
            f'<strong>🎭 CineContext:</strong> {msg["content"]}'
        )
        if badge:
            chat_html += f'<br><small style="color:#888;">{badge}</small>'

        # Sources
        sources = msg.get("sources")
        if sources:
            chat_html += '<br><small style="color:#666;">Sources: '
            for s in sources:
                url = s.get("url", "")
                if url:
                    chat_html += f'<a href="{url}" target="_blank" style="color:#4ecca3;">{url}</a> '
            chat_html += '</small>'

        chat_html += '</div>'

if not chat_html:
    chat_html = '<p style="color:#666;text-align:center;">No messages yet. Pause the video and click Ask!</p>'

# Render scrollable chat
st.markdown(
    f'<div class="chat-scroll-container">{chat_html}</div>',
    unsafe_allow_html=True
)


# ═════════════════════════════════════════════
# ASK BUTTON / INPUT
# ═════════════════════════════════════════════

if not st.session_state.ask_mode:

    col_btn, col_hint = st.columns([1, 3])
    with col_btn:
        if st.button("🎤  Ask", type="primary", use_container_width=True):
            st.session_state.ask_mode = True
            st.session_state.captured_ts = current_ts
            st.rerun()

    with col_hint:
        st.caption("Pause the video at any moment, then click Ask.")

else:

    ts = st.session_state.captured_ts

    st.info(f"📍 Asking about **{ts}** — type your question below")

    user_query = st.chat_input("Ask anything about what you're watching...")

    if user_query:
        st.session_state.messages.append({"role": "user", "content": user_query})
        st.session_state.pending_query = user_query
        st.rerun()

    else:
        if st.button("✕  Cancel", type="secondary"):
            st.session_state.ask_mode = False
            st.session_state.captured_ts = None
            st.rerun()


# ═════════════════════════════════════════════
# ✅ PROCESS PENDING QUERY (AFTER UI RENDERS)
# ═════════════════════════════════════════════
if st.session_state.pending_query is not None:

    st.markdown("""
    <div class="loading-bar">
        <div class="loading-spinner"></div>
        <span style="color:#ccc;">🎭 CineContext is thinking...</span>
    </div>
    """, unsafe_allow_html=True)

    query = st.session_state.pending_query
    ts = st.session_state.captured_ts
    scene_at_ts = build_scene_state(scene_data, ts)

    scene_context_block = (
        f"[CURRENT SCENE CONTEXT — Viewer at {ts}]\n"
        f"{json.dumps(scene_at_ts, indent=2)}\n\n"
        f"QUESTION: {query}"
    )

    response_text = None
    tool_name = None
    tool_messages = []

    try:
        response = st.session_state.agent.invoke(
            {"messages": [{"role": "user", "content": scene_context_block}]},
            config={"configurable": {"thread_id": st.session_state.thread_id}}
        )
        response_text = response["messages"][-1].content
        tool_messages = [m for m in response["messages"] if m.type == "tool"]
        tool_name = tool_messages[-1].name if tool_messages else None

    except Exception as e:
        response_text = f"Something went wrong: {e}"

    if response_text:

        source = (
            "web_search" if tool_name == "web_search"
            else "scene_context" if not tool_name
            else "unknown"
        )
        sources = []
        if tool_name == "web_search":
            try:
                raw = tool_messages[-1].content
                parsed = json.loads(raw) if isinstance(raw, str) else raw
                sources = parsed.get("sources", [])
            except:
                sources = []

        spoiler_blocked = any(p in response_text.lower() for p in [
            "hasn't been revealed", "not been revealed",
            "that information", "cannot reveal"
        ])

        st.session_state.messages.append({
            "role": "assistant",
            "content": response_text,
            "source": source,
            "sources": sources or None,
            "spoiler_blocked": spoiler_blocked,
            "asked_at_ts": ts,
        })

        save_response(build_response_entry(
            session_id=st.session_state.thread_id,
            viewer_timestamp=ts,
            query=query,
            source=source,
            tool_called=tool_name,
            response_text=response_text,
            spoiler_blocked=spoiler_blocked
        ))

    st.session_state.pending_query = None
    st.rerun()