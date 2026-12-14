import json
import os
import time
from urllib.parse import urljoin

import requests
import streamlit as st
import streamlit.components.v1 as components

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")
REQUEST_TIMEOUT = 120
POLL_INTERVAL = 3
DONE_STATUSES = {"ready", "failed"}

# Internal prompts that should never show up in the chat
HIDDEN_PREFIXES = ("Extract these details from the website:",)
HIDDEN_MARKERS = ("Wait while we read its pages",)


# ---------------------------------------------------------------
# Page setup + styling
# ---------------------------------------------------------------

def force_light_theme():
    # Sets the light theme from code so no config.toml is needed
    options = {
        "theme.base": "light",
        "theme.primaryColor": "#416f67",
        "theme.backgroundColor": "#f6f8f7",
        "theme.secondaryBackgroundColor": "#ffffff",
        "theme.textColor": "#263633",
    }
    for key, value in options.items():
        try:
            st._config.set_option(key, value)
        except Exception:
            pass


force_light_theme()

st.set_page_config(
    page_title="Website Chatbot",
    page_icon="🌐",
    layout="wide",
    initial_sidebar_state="expanded",
)

APP_CSS = """
<style>
:root {
    --primary: #416f67;
    --primary-dark: #355d56;
    --bg: #f6f8f7;
    --border: #dfe7e4;
    --text: #263633;
    --muted: #6f807b;
    color-scheme: light;
}

html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
    color-scheme: light;
    background: var(--bg) !important;
    color: var(--text);
}
[data-testid="stHeader"] { background: transparent; }
[data-testid="stToolbar"], footer { visibility: hidden; }
.block-container { max-width: 860px; padding: 2rem 1.5rem 6rem; }

h1, h2, h3 { color: var(--text); letter-spacing: -0.02em; }
label, [data-testid="stWidgetLabel"] p { color: var(--text) !important; font-weight: 600; }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {
    color: var(--muted) !important;
}
.stApp [data-testid="stMarkdownContainer"] p,
.stApp [data-testid="stMarkdownContainer"] li,
.stApp [data-testid="stMarkdownContainer"] td,
.stApp [data-testid="stMarkdownContainer"] th { color: var(--text); }

/* Sidebar */
[data-testid="stSidebar"] {
    background: #ffffff;
    border-right: 1px solid var(--border);
}
[data-testid="stSidebar"] .block-container { padding-top: 1.5rem; }

/* Inputs */
div[data-testid="stTextInput"] [data-baseweb="input"],
div[data-testid="stTextInput"] [data-baseweb="base-input"],
div[data-testid="stTextArea"] [data-baseweb="textarea"],
div[data-testid="stTextArea"] [data-baseweb="base-input"],
div[data-testid="stSelectbox"] [data-baseweb="select"] > div {
    background: #ffffff !important;
    border: 1px solid var(--border) !important;
    border-radius: 10px !important;
    color: var(--text) !important;
}
div[data-testid="stTextInput"] input,
div[data-testid="stTextArea"] textarea {
    background: transparent !important;
    border: none !important;
    color: var(--text) !important;
    -webkit-text-fill-color: var(--text);
}
div[data-testid="stTextInput"] input::placeholder,
div[data-testid="stTextArea"] textarea::placeholder,
[data-testid="stChatInput"] textarea::placeholder {
    color: #8a9792 !important;
    -webkit-text-fill-color: #8a9792;
    opacity: 1 !important;
}
div[data-testid="stTextInput"] [data-baseweb="input"]:focus-within,
div[data-testid="stTextArea"] [data-baseweb="textarea"]:focus-within {
    border-color: var(--primary) !important;
    box-shadow: 0 0 0 1px var(--primary) !important;
}
div[data-testid="stTextInput"] button {
    background: #ffffff !important;
    color: var(--primary) !important;
    border: none !important;
}
div[data-testid="stSelectbox"] [data-baseweb="select"] span { color: var(--text) !important; }
[data-baseweb="popover"] ul, [data-baseweb="popover"] li {
    background: #ffffff !important;
    color: var(--text) !important;
}
[data-baseweb="popover"] li:hover { background: #eef3f1 !important; }

/* Chat input (the mic and send buttons live inside it) */
[data-testid="stChatInput"] {
    background: #ffffff !important;
    border: 1px solid var(--border) !important;
    border-radius: 14px !important;
    box-shadow: 0 2px 10px rgba(38, 54, 51, 0.06);
}
[data-testid="stChatInput"] textarea {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    color: var(--text) !important;
    -webkit-text-fill-color: var(--text);
}
[data-testid="stChatInput"]:focus-within { border-color: var(--primary) !important; }
[data-testid="stChatInput"] button { color: var(--primary) !important; }
[data-testid="stChatInput"] button:hover { background: #eef3f1 !important; }
[data-testid="stChatInput"] svg { fill: var(--primary); }

/* Tabs */
[role="tab"] p { color: #5f7470; font-weight: 600; }
[role="tab"][aria-selected="true"] p { color: var(--primary) !important; }
[data-baseweb="tab-border"] { background-color: var(--border) !important; }
[data-baseweb="tab-highlight"] { background-color: var(--primary) !important; height: 3px; }

/* Buttons */
div.stButton > button, div[data-testid="stFormSubmitButton"] > button {
    border-radius: 10px;
    font-weight: 600;
    min-height: 2.6rem;
}
div.stButton > button:not([kind="primary"]),
div[data-testid="stFormSubmitButton"] > button:not([kind="primary"]) {
    background: #ffffff;
    border: 1px solid var(--border);
    color: var(--text);
}
div.stButton > button[kind="primary"],
div[data-testid="stFormSubmitButton"] > button[kind="primary"],
div[data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"] {
    background: var(--primary);
    border-color: var(--primary);
    color: #ffffff;
}
div.stButton > button[kind="primary"]:hover,
div[data-testid="stFormSubmitButton"] > button[kind="primary"]:hover,
div[data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"]:hover {
    background: var(--primary-dark);
    border-color: var(--primary-dark);
}

/* Flat surfaces */
div[data-testid="stForm"] { border: none; padding: 0; }
[data-testid="stExpander"] {
    background: #ffffff;
    border: 1px solid var(--border);
    border-radius: 12px;
}
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary p {
    color: var(--text);
}
[data-testid="stChatMessage"] {
    background: transparent;
    border: none;
    padding: 0.5rem 0;
}
[data-testid="stChatMessage"] p { color: var(--text); }
[data-testid="stDataFrame"] {
    border: 1px solid var(--border);
    border-radius: 10px;
    overflow: hidden;
}
</style>
"""


# ---------------------------------------------------------------
# API helpers
# ---------------------------------------------------------------

def api(method, path, **kwargs):
    headers = dict(kwargs.pop("headers", None) or {})
    token = st.session_state.get("token")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    kwargs.setdefault("timeout", REQUEST_TIMEOUT)
    url = urljoin(API_BASE_URL.rstrip("/") + "/", path.lstrip("/"))

    try:
        response = requests.request(method, url, headers=headers, **kwargs)
    except requests.RequestException as error:
        st.error(f"Could not reach the API: {error}")
        st.stop()

    if response.status_code == 401 and token:
        st.session_state.pop("token", None)
        st.error("Your session expired. Please sign in again.")
        st.stop()

    return response


def error_text(response):
    try:
        data = response.json()
    except ValueError:
        data = None

    if isinstance(data, dict):
        detail = data.get("detail") or data.get("message")
        if isinstance(detail, list):
            detail = "; ".join(
                str(d.get("msg", d)) if isinstance(d, dict) else str(d) for d in detail
            )
        if detail:
            return str(detail)

    body = response.text.strip()
    if body:
        return f"Request failed ({response.status_code}): {body[:500]}"
    return f"Request failed ({response.status_code})"


def fetch_items(path, key, **kwargs):
    """GET a list from the API. Shows an error and returns None on failure."""
    response = api("GET", path, **kwargs)
    if not response.ok:
        st.error(error_text(response))
        return None

    try:
        data = response.json()
    except ValueError:
        st.error(f"Invalid response for {key}.")
        return None

    if isinstance(data, dict):
        data = data.get(key)
    if not isinstance(data, list):
        st.error(f"Unexpected response format for {key}.")
        return None
    return [item for item in data if isinstance(item, dict)]


def load_sites():
    return fetch_items("/sites", "sites")


def sites_by_id(sites):
    result = {}
    for site in sites:
        try:
            result[int(site["id"])] = site
        except (KeyError, TypeError, ValueError):
            continue
    return result


def site_label(sites, site_id):
    return str(sites[site_id].get("url") or f"Site {site_id}")


# ---------------------------------------------------------------
# Chat + voice
# ---------------------------------------------------------------

def ask(site_id, question):
    """Send the question and wait for the job to finish."""
    with st.spinner("Thinking..."):
        response = api("POST", "/chat", json={"site_id": site_id, "question": question})
        if not response.ok:
            st.error(error_text(response))
            return None

        try:
            job_id = response.json().get("job_id")
        except (ValueError, AttributeError):
            job_id = None
        if not isinstance(job_id, int):
            st.error("The chat response did not contain a valid job ID.")
            return None

        deadline = time.monotonic() + REQUEST_TIMEOUT
        while time.monotonic() < deadline:
            status_response = api("GET", f"/chat/jobs/{job_id}")
            if not status_response.ok:
                st.error(error_text(status_response))
                return None

            try:
                job = status_response.json()
            except ValueError:
                st.error("The chat status response was not valid JSON.")
                return None

            status = job.get("status") if isinstance(job, dict) else None
            if status == "completed":
                answer = job.get("answer")
                if isinstance(answer, str):
                    return answer
                st.error("The completed job did not contain an answer.")
                return None
            if status == "failed":
                st.error(str(job.get("error") or "The chat request failed."))
                return None
            if status not in ("pending", "processing"):
                st.error("Unknown job status.")
                return None

            time.sleep(POLL_INTERVAL)

    st.error("The chat request timed out. Please try again.")
    return None


def render_voice_interaction(site_id):
    """Live voice chat through LiveKit (Deepgram STT/TTS + Groq + RAG agent)."""
    config = json.dumps(
        {
            "apiBaseUrl": API_BASE_URL.rstrip("/"),
            "siteId": site_id,
            "token": st.session_state.get("token"),
        }
    ).replace("<", "\\u003c")
    html = """
    <style>
      .voice-app { font-family: sans-serif; color: #263633; }
      .row { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
      button.main {
        width: 68px; height: 68px; border: 0; border-radius: 50%;
        color: #fff; font-size: 25px; cursor: pointer; background: #858b8a;
      }
      button.main.connecting { background: #e2ad00; }
      button.main.listening { background: #d93025; animation: pulse 1.2s infinite; }
      button.main.thinking { background: #e2ad00; }
      button.main.speaking { background: #1877d2; }
      button.main:disabled { cursor: wait; opacity: .8; }
      button.sub {
        padding: 8px 12px; border: 1px solid #dfe7e4; border-radius: 8px;
        background: #fff; cursor: pointer;
      }
      @keyframes pulse { 50% { box-shadow: 0 0 0 10px rgba(217, 48, 37, .2); } }
      #err { color: #b42318; min-height: 1.4em; margin: 8px 0; }
      #log {
        height: 210px; overflow-y: auto; padding: 8px;
        border: 1px solid #dfe7e4; border-radius: 8px;
      }
      .msg { margin: 6px 0; white-space: pre-wrap; }
    </style>

    <div class="voice-app">
      <div class="row">
        <button id="main" class="main" type="button">🎙️</button>
        <span id="label">Tap to start voice chat</span>
        <button id="mute" class="sub" type="button" style="display:none">Mute mic</button>
      </div>
      <div id="err" role="alert"></div>
      <div id="log" aria-live="polite"></div>
    </div>

    <script src="https://cdn.jsdelivr.net/npm/livekit-client@2.15.4/dist/livekit-client.umd.js"></script>
    <script>
      const config = __VOICE_CONFIG__;
      const mainBtn = document.getElementById("main");
      const muteBtn = document.getElementById("mute");
      const label = document.getElementById("label");
      const errBox = document.getElementById("err");
      const logBox = document.getElementById("log");
      const segments = new Map();
      let room = null;
      let connected = false;
      let micOn = false;
      let microphoneUpdate = Promise.resolve();

      function setState(state, text) {
        mainBtn.className = "main " + state;
        label.textContent = text;
        muteBtn.disabled = state !== "listening";
      }

      function showError(message) {
        errBox.textContent = message || "";
      }

      function setMicrophoneEnabled(enabled) {
        microphoneUpdate = microphoneUpdate.then(async () => {
          if (!room || micOn === enabled) return;
          const activeRoom = room;
          await activeRoom.localParticipant.setMicrophoneEnabled(enabled);
          if (room !== activeRoom) return;
          micOn = enabled;
          muteBtn.textContent = micOn ? "Mute mic" : "Unmute mic";
        }).catch((error) => {
          if (room) {
            showError(`Could not turn the microphone ${enabled ? "on" : "off"}: ${error.message || error}`);
          }
        });
        return microphoneUpdate;
      }

      function handleAgentState(agentState) {
        if (agentState === "listening") {
          setState("listening", "Your turn — speak now");
          setMicrophoneEnabled(true);
        } else if (agentState === "thinking") {
          setState("thinking", "Processing your speech...");
          setMicrophoneEnabled(false);
        } else if (agentState === "speaking") {
          setState("speaking", "Assistant speaking — microphone paused");
          setMicrophoneEnabled(false);
        }
      }

      function upsertMessage(id, who, text) {
        let el = segments.get(id);
        if (!el) {
          el = document.createElement("div");
          el.className = "msg";
          segments.set(id, el);
          logBox.appendChild(el);
        }
        el.textContent = (who === "user" ? "You: " : "Assistant: ") + text;
        logBox.scrollTop = logBox.scrollHeight;
      }

      async function fetchSession() {
        const res = await fetch(config.apiBaseUrl + "/voice/session", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + config.token,
          },
          body: JSON.stringify({ site_id: config.siteId }),
        });
        if (!res.ok) {
          let detail = "";
          try { detail = (await res.json()).detail; } catch (e) {}
          throw new Error(detail || "Token request failed (" + res.status + ")");
        }
        return res.json();
      }

      async function connect() {
        if (typeof LivekitClient === "undefined") {
          showError("LiveKit client failed to load. Check your internet connection.");
          return;
        }
        showError("");
        setState("connecting", "Connecting...");
        mainBtn.disabled = true;

        try {
          const { url, token } = await fetchSession();
          const { Room, RoomEvent, Track } = LivekitClient;

          room = new Room({
            audioCaptureDefaults: {
              echoCancellation: true,
              noiseSuppression: true,
              autoGainControl: true,
            },
          });

          room.on(RoomEvent.TrackSubscribed, (track) => {
            if (track.kind === Track.Kind.Audio) {
              document.body.appendChild(track.attach());
            }
          });
          room.on(RoomEvent.TrackUnsubscribed, (track) => {
            track.detach().forEach((el) => el.remove());
          });
          room.on(RoomEvent.ParticipantAttributesChanged, (_changed, participant) => {
            const agentState = participant.attributes && participant.attributes["lk.agent.state"];
            handleAgentState(agentState);
          });
          room.on(RoomEvent.Disconnected, cleanup);

          room.registerTextStreamHandler("lk.transcription", async (reader) => {
            const attrs = (reader.info && reader.info.attributes) || {};
            const isUser = !!attrs["lk.transcribed_track_id"];
            const id = attrs["lk.segment_id"] || reader.info.id;
            const text = await reader.readAll();
            if (text && text.trim()) upsertMessage(id, isUser ? "user" : "assistant", text);
          });

          await room.connect(url, token);
          await room.startAudio();
          await room.localParticipant.setMicrophoneEnabled(true);

          connected = true;
          micOn = true;
          muteBtn.style.display = "inline-block";
          muteBtn.textContent = "Mute mic";
          mainBtn.disabled = false;
          setState("listening", "Connected. Waiting for the assistant...");
          for (const participant of room.remoteParticipants.values()) {
            const agentState = participant.attributes && participant.attributes["lk.agent.state"];
            if (agentState) handleAgentState(agentState);
          }
        } catch (error) {
          console.error("Voice error:", error);
          showError(
            error.name === "NotAllowedError"
              ? "Microphone permission was denied. Allow it in your browser."
              : "Could not start voice chat: " + (error.message || error)
          );
          if (room) { try { await room.disconnect(); } catch (e) {} }
          cleanup();
        }
      }

      async function disconnect() {
        if (room) await room.disconnect();
        cleanup();
      }

      function cleanup() {
        connected = false;
        room = null;
        micOn = false;
        mainBtn.disabled = false;
        muteBtn.style.display = "none";
        setState("idle", "Tap to start voice chat");
      }

      mainBtn.addEventListener("click", () => (connected ? disconnect() : connect()));

      muteBtn.addEventListener("click", async () => {
        if (!room) return;
        await setMicrophoneEnabled(!micOn);
      });

      window.addEventListener("pagehide", () => {
        if (room) room.disconnect();
      });
    </script>
    """.replace("__VOICE_CONFIG__", config)
    components.html(html, height=400)


# ---------------------------------------------------------------
# Login / signup
# ---------------------------------------------------------------

def login_form():
    with st.form("login_form"):
        email = st.text_input("Email", key="login_email")
        password = st.text_input("Password", type="password", key="login_password")
        submitted = st.form_submit_button("Log in", type="primary", use_container_width=True)

    if not submitted:
        return

    response = api("POST", "/login", json={"email": email, "password": password})
    if not response.ok:
        st.error(error_text(response))
        return

    try:
        token = response.json().get("access_token")
    except (ValueError, AttributeError):
        token = None

    if not token:
        st.error("The login response did not contain an access token.")
        return

    st.session_state["token"] = token
    st.rerun()


def signup_form():
    with st.form("signup_form"):
        username = st.text_input("Username", key="signup_username")
        email = st.text_input("Email", key="signup_email")
        password = st.text_input("Password", type="password", key="signup_password")
        submitted = st.form_submit_button(
            "Create account", type="primary", use_container_width=True
        )

    if not submitted:
        return

    response = api(
        "POST",
        "/signup",
        json={"username": username, "email": email, "password": password},
    )
    if response.ok:
        st.success("Account created. You can now log in.")
    else:
        st.error(error_text(response))


def show_authentication():
    _, center, _ = st.columns([1, 1.6, 1])
    with center:
        st.markdown("## 🌐 Website Chatbot")
        st.caption("Sign in to chat with your websites.")
        login_tab, signup_tab = st.tabs(["Login", "Sign-up"])
        with login_tab:
            login_form()
        with signup_tab:
            signup_form()


# ---------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------

def wait_for_crawl(site_id):
    """Poll until the crawl finishes. Returns (status, details, had_error)."""
    status = ""
    details = {}
    with st.spinner("Reading the website..."):
        while status not in DONE_STATUSES:
            sites = load_sites()
            if sites is None:
                return status, details, True
            details = next((s for s in sites if str(s.get("id")) == str(site_id)), {})
            status = str(details.get("status", "")).lower()
            if status not in DONE_STATUSES:
                time.sleep(POLL_INTERVAL)
    return status, details, False


def add_site_form(expanded):
    with st.expander("➕ Add a website", expanded=expanded):
        with st.form("scrape_form"):
            url = st.text_input("Website URL", placeholder="https://example.com")
            submitted = st.form_submit_button(
                "Add & crawl", type="primary", use_container_width=True
            )

        if not submitted:
            return
        if not url.strip():
            st.error("Enter a website URL.")
            return

        response = api("POST", "/scraper", json={"url": url.strip(), "mode": "whole"})
        if not response.ok:
            st.error(error_text(response))
            return

        try:
            site_id = response.json().get("site_id")
        except (ValueError, AttributeError):
            site_id = None
        if site_id is None:
            st.error("The scraper response did not contain a site ID.")
            return

        status, details, had_error = wait_for_crawl(site_id)
        if status == "ready":
            try:
                st.session_state["_pending_site"] = int(site_id)
            except (TypeError, ValueError):
                pass
            st.toast(f"Ready - {details.get('pages_count', 0)} pages indexed.")
            st.rerun()
        elif status == "failed":
            st.error(str(details.get("error") or "Scraping failed."))
        elif not had_error:
            st.error("Could not determine the scraping status.")


def show_page_index(site_id):
    pages = fetch_items(f"/sites/{site_id}/pages", "pages")
    if pages is None:
        return
    if not pages:
        st.caption("No pages indexed yet.")
        return

    st.dataframe(
        [{"Page": p.get("title") or p.get("url", "(untitled)")} for p in pages],
        width="stretch",
        height=240,
        hide_index=True,
    )


def show_sidebar(sites):
    by_id = sites_by_id(sites)
    active_site_id = None

    with st.sidebar:
        st.markdown("### 🌐 Website Chatbot")

        # If a site was just added, select it
        pending = st.session_state.pop("_pending_site", None)
        if pending in by_id:
            st.session_state["workspace_site_id"] = pending

        if by_id:
            active_site_id = st.selectbox(
                "Website",
                options=list(by_id),
                format_func=lambda sid: site_label(by_id, sid),
                key="workspace_site_id",
            )
            details = by_id[active_site_id]
            status = str(details.get("status", "unknown")).title()
            st.caption(f"{status} · {details.get('pages_count', 0)} pages")
            if details.get("error"):
                st.warning(str(details["error"]))

        add_site_form(expanded=not by_id)

        if active_site_id is not None:
            with st.expander("Indexed pages"):
                show_page_index(active_site_id)

        st.divider()
        if st.button("Log out", use_container_width=True):
            for key in ("token", "workspace_site_id", "requested_details", "voice_session"):
                st.session_state.pop(key, None)
            st.rerun()

    return active_site_id


# ---------------------------------------------------------------
# Chat page
# ---------------------------------------------------------------

def is_hidden(role, content):
    text = content.strip()
    if role == "user" and text.startswith(HIDDEN_PREFIXES):
        return True
    return any(marker in text for marker in HIDDEN_MARKERS)


def visible_messages(messages):
    visible = []
    skip_next_answer = False

    for message in messages:
        role = str(message.get("role", ""))
        content = str(message.get("content", ""))

        # Hide the extraction question and its answer
        if role == "user" and content.strip().startswith(HIDDEN_PREFIXES):
            skip_next_answer = True
            continue
        if role == "assistant" and skip_next_answer:
            skip_next_answer = False
            continue

        if is_hidden(role, content):
            continue
        visible.append(message)

    return visible


def render_message(message):
    role = str(message.get("role", "assistant"))
    if role not in ("user", "assistant"):
        return

    with st.chat_message(role):
        st.markdown(str(message.get("content", "")))
        sources = message.get("sources")
        if role == "assistant" and isinstance(sources, list) and sources:
            with st.expander("Sources"):
                for source in sources:
                    st.write(source)


def parse_details(raw):
    cleaned = raw.replace(";", ",").replace("\n", ",")
    return [part.strip() for part in cleaned.split(",") if part.strip()]


def render_metadata_table(metadata):
    st.table(
        [
            {"Detail": name, "Extracted value": "null" if value is None else value}
            for name, value in metadata.items()
        ]
    )


def run_extraction(site_id, requested):
    details = parse_details(requested)
    if not details:
        st.error("Enter at least one detail to extract.")
        return

    with st.spinner("Extracting and saving metadata..."):
        response = api(
            "POST", f"/sites/{site_id}/metadata/extract", json={"details": details}
        )

    if not response.ok:
        st.error(error_text(response))
        return

    try:
        metadata = response.json().get("metadata")
    except (ValueError, AttributeError):
        st.error("The server returned an invalid metadata response.")
        return

    if not isinstance(metadata, dict):
        st.error("The server response did not contain metadata.")
        return

    st.success("Metadata saved.")
    render_metadata_table(metadata)


def show_extraction(site_id, site):
    with st.expander("Extract specific details"):
        with st.form("extract_details_form"):
            requested = st.text_area(
                "What details do you want?",
                placeholder="For example: price, contact email, and return policy",
                key="requested_details",
            )
            submitted = st.form_submit_button(
                "Extract", type="primary", use_container_width=True
            )
        if submitted:
            run_extraction(site_id, requested)

    stored = site.get("metadata")
    if isinstance(stored, dict) and stored:
        with st.expander("Stored website metadata"):
            render_metadata_table(stored)


def show_chat(sites, site_id):
    by_id = sites_by_id(sites)

    if site_id is None or site_id not in by_id:
        st.markdown("## Chat with any website")
        st.caption("Add a website in the sidebar to get started.")
        return

    site = by_id[site_id]
    st.markdown(f"### {site_label(by_id, site_id)}")

    if str(site.get("status", "")).lower() != "ready":
        st.info("Chat is available once this website finishes crawling.")
        return

    show_extraction(site_id, site)

    messages = fetch_items(
        "/history", "messages", params={"site_id": site_id, "limit": 50, "offset": 0}
    )
    if messages is None:
        return

    visible = visible_messages(messages)
    if not visible:
        st.caption("Ask your first question below.")
    for message in visible:
        render_message(message)

    st.markdown("#### Voice interaction")
    render_voice_interaction(site_id)
    question = st.chat_input("Ask a question about this website")
    if question and ask(site_id, question) is not None:
        st.rerun()


# ---------------------------------------------------------------
# Main
# ---------------------------------------------------------------

def main():
    st.markdown(APP_CSS, unsafe_allow_html=True)

    if not st.session_state.get("token"):
        show_authentication()
        st.stop()

    sites = load_sites()
    if sites is None:
        st.stop()

    active_site_id = show_sidebar(sites)
    show_chat(sites, active_site_id)


main()