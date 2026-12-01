import os
import time
from typing import Any
from urllib.parse import urljoin

import requests
import streamlit as st

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")
REQUEST_TIMEOUT_SECONDS = 120
POLL_INTERVAL_SECONDS = 3
TERMINAL_STATUSES = {"ready", "failed"}

# Internal prompts / onboarding text that should never show up in the chat.
HIDDEN_MESSAGE_PREFIXES = ("Extract these details from the website:",)
HIDDEN_MESSAGE_MARKERS = ("Wait while we read its pages",)


def _force_light_theme() -> None:
    """Set the light theme from code so no config.toml is needed."""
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


_force_light_theme()

st.set_page_config(
    page_title="Website Chatbot",
    page_icon="🌐",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --------------------------------------------------------------------------
# Styling (kept deliberately small: one accent color, white surfaces)
# --------------------------------------------------------------------------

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

/* Chat input */
[data-testid="stChatInput"] {
    background: #ffffff !important;
    border: 1px solid var(--border) !important;
    border-radius: 14px !important;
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

/* Flat surfaces instead of nested cards */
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


def _apply_styles() -> None:
    st.markdown(APP_CSS, unsafe_allow_html=True)


# --------------------------------------------------------------------------
# API helpers
# --------------------------------------------------------------------------


def api(method: str, path: str, **kwargs: Any) -> requests.Response:
    headers = dict(kwargs.pop("headers", {}) or {})
    token = st.session_state.get("token")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    kwargs.setdefault("timeout", REQUEST_TIMEOUT_SECONDS)
    url = urljoin(f"{API_BASE_URL.rstrip('/')}/", path.lstrip("/"))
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


def error_text(response: requests.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        payload = None

    if isinstance(payload, dict):
        detail = payload.get("detail") or payload.get("message")
        if isinstance(detail, list):
            detail = "; ".join(
                str(item.get("msg", item)) if isinstance(item, dict) else str(item)
                for item in detail
            )
        if detail:
            return str(detail)

    body = response.text.strip()
    if body:
        return f"Request failed ({response.status_code}): {body[:500]}"
    return f"Request failed ({response.status_code}): {response.reason or 'Unknown error'}"


def _items_from_response(
    response: requests.Response,
    collection_name: str,
    label: str,
) -> list[dict[str, object]]:
    try:
        payload = response.json()
    except ValueError as error:
        raise ValueError(f"The {label} response was not valid JSON.") from error

    if isinstance(payload, list):
        items = payload
    elif isinstance(payload, dict) and isinstance(payload.get(collection_name), list):
        items = payload[collection_name]
    else:
        raise ValueError(f"The {label} response had an unexpected format.")
    return [item for item in items if isinstance(item, dict)]


def _fetch_items(
    path: str,
    collection_name: str,
    label: str,
    **kwargs: Any,
) -> list[dict[str, object]] | None:
    response = api("GET", path, **kwargs)
    if not response.ok:
        st.error(error_text(response))
        return None
    try:
        return _items_from_response(response, collection_name, label)
    except ValueError as error:
        st.error(str(error))
        return None


def _load_sites() -> list[dict[str, object]] | None:
    return _fetch_items("/sites", "sites", "sites")


def _sites_by_id(items: list[dict[str, object]]) -> dict[int, dict[str, object]]:
    result: dict[int, dict[str, object]] = {}
    for item in items:
        try:
            result[int(item["id"])] = item  # type: ignore[arg-type]
        except (KeyError, TypeError, ValueError):
            continue
    return result


def _site_label(sites: dict[int, dict[str, object]], site_id: int) -> str:
    return str(sites[site_id].get("url") or f"Site {site_id}")


def _ask(site_id: int, question: str) -> bool:
    with st.spinner("Thinking..."):
        response = api(
            "POST",
            "/chat",
            json={"site_id": site_id, "question": question},
        )
    if not response.ok:
        st.error(error_text(response))
        return False
    return True


# --------------------------------------------------------------------------
# Authentication
# --------------------------------------------------------------------------


def _login_form() -> None:
    with st.form("login_form"):
        email = st.text_input("Email", key="login_email")
        password = st.text_input("Password", type="password", key="login_password")
        submitted = st.form_submit_button(
            "Log in", type="primary", use_container_width=True
        )
    if not submitted:
        return

    response = api("POST", "/login", json={"email": email, "password": password})
    if not response.ok:
        st.error(error_text(response))
        return

    try:
        payload = response.json()
    except ValueError:
        payload = None
    token = payload.get("access_token") if isinstance(payload, dict) else None
    if not token:
        st.error("The login response did not contain an access token.")
        return

    st.session_state["token"] = token
    st.rerun()


def _signup_form() -> None:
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


def _show_authentication() -> None:
    _, center, _ = st.columns([1, 1.6, 1])
    with center:
        st.markdown("## 🌐 Website Chatbot")
        st.caption("Sign in to chat with your websites.")
        login_tab, signup_tab = st.tabs(["Login", "Sign-up"])
        with login_tab:
            _login_form()
        with signup_tab:
            _signup_form()


# --------------------------------------------------------------------------
# Sidebar: websites
# --------------------------------------------------------------------------


def _wait_for_crawl(site_id: object) -> tuple[str, dict[str, object], bool]:
    status = ""
    details: dict[str, object] = {}
    with st.spinner("Reading the website..."):
        while status not in TERMINAL_STATUSES:
            current = _load_sites()
            if current is None:
                return status, details, True
            details = next(
                (item for item in current if str(item.get("id")) == str(site_id)),
                {},
            )
            status = str(details.get("status", "")).lower()
            if status not in TERMINAL_STATUSES:
                time.sleep(POLL_INTERVAL_SECONDS)
    return status, details, False


def _add_site_form(expanded: bool) -> None:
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
            payload = response.json()
        except ValueError:
            payload = None
        site_id = payload.get("site_id") if isinstance(payload, dict) else None
        if site_id is None:
            st.error("The scraper response did not contain a site ID.")
            return

        status, details, poll_error = _wait_for_crawl(site_id)
        if status == "ready":
            try:
                st.session_state["_pending_site"] = int(site_id)
            except (TypeError, ValueError):
                pass
            st.toast(f"Ready - {details.get('pages_count', 0)} pages indexed.")
            st.rerun()
        elif status == "failed":
            st.error(str(details.get("error") or "Scraping failed."))
        elif not poll_error:
            st.error("Could not determine the scraping status.")


def _show_page_index(site_id: int) -> None:
    pages = _fetch_items(f"/sites/{site_id}/pages", "pages", "page metadata")
    if pages is None:
        return
    if not pages:
        st.caption("No pages indexed yet.")
        return
    st.dataframe(
        [
            {"Page": page.get("title") or page.get("url", "(untitled)")}
            for page in pages
        ],
        width="stretch",
        height=240,
        hide_index=True,
    )


def _show_sidebar(sites: list[dict[str, object]]) -> int | None:
    sites_by_id = _sites_by_id(sites)
    active_site_id: int | None = None

    with st.sidebar:
        st.markdown("### 🌐 Website Chatbot")

        pending = st.session_state.pop("_pending_site", None)
        if pending in sites_by_id:
            st.session_state["workspace_site_id"] = pending

        if sites_by_id:
            active_site_id = st.selectbox(
                "Website",
                options=list(sites_by_id),
                format_func=lambda selected_id: _site_label(sites_by_id, selected_id),
                key="workspace_site_id",
            )
            details = sites_by_id[active_site_id]
            status = str(details.get("status", "unknown")).title()
            st.caption(f"{status} · {details.get('pages_count', 0)} pages")
            if details.get("error"):
                st.warning(str(details["error"]))

        _add_site_form(expanded=not sites_by_id)

        if active_site_id is not None:
            with st.expander("Indexed pages"):
                _show_page_index(active_site_id)

        st.divider()
        if st.button("Log out", use_container_width=True):
            for key in ("token", "workspace_site_id", "requested_details"):
                st.session_state.pop(key, None)
            st.rerun()

    return active_site_id


# --------------------------------------------------------------------------
# Chat
# --------------------------------------------------------------------------


def _is_hidden_message(role: str, content: str) -> bool:
    text = content.strip()
    if role == "user" and text.startswith(HIDDEN_MESSAGE_PREFIXES):
        return True
    return any(marker in text for marker in HIDDEN_MESSAGE_MARKERS)


def _visible_messages(messages: list[dict[str, object]]) -> list[dict[str, object]]:
    visible = []
    hide_extraction_answer = False
    for message in messages:
        role = str(message.get("role", ""))
        content = str(message.get("content", ""))
        if role == "user" and content.strip().startswith(HIDDEN_MESSAGE_PREFIXES):
            hide_extraction_answer = True
            continue
        if role == "assistant" and hide_extraction_answer:
            hide_extraction_answer = False
            continue
        if _is_hidden_message(role, content):
            continue
        visible.append(message)
    return visible


def _render_message(message: dict[str, object]) -> None:
    role = str(message.get("role", "assistant"))
    if role not in {"user", "assistant"}:
        return
    content = str(message.get("content", ""))
    if _is_hidden_message(role, content):
        return
    with st.chat_message(role):
        st.markdown(content)
        sources = message.get("sources")
        if role == "assistant" and isinstance(sources, list) and sources:
            with st.expander("Sources"):
                for source in sources:
                    st.write(source)


def _parse_details(raw: str) -> list[str]:
    normalized = raw.replace(";", ",").replace("\n", ",")
    return [part.strip() for part in normalized.split(",") if part.strip()]


def _render_metadata_table(metadata: dict[str, object]) -> None:
    st.table(
        [
            {
                "Detail": detail,
                "Extracted value": "null" if value is None else value,
            }
            for detail, value in metadata.items()
        ]
    )


def _show_extraction(site_id: int, site: dict[str, object]) -> None:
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
            details = _parse_details(requested)
            if not details:
                st.error("Enter at least one detail to extract.")
            else:
                with st.spinner("Extracting and saving metadata..."):
                    response = api(
                        "POST",
                        f"/sites/{site_id}/metadata/extract",
                        json={"details": details},
                    )
                if not response.ok:
                    st.error(error_text(response))
                else:
                    try:
                        payload = response.json()
                    except ValueError:
                        st.error("The server returned an invalid metadata response.")
                    else:
                        metadata = (
                            payload.get("metadata")
                            if isinstance(payload, dict)
                            else None
                        )
                        if not isinstance(metadata, dict):
                            st.error("The server response did not contain metadata.")
                        else:
                            st.success("Metadata saved.")
                            _render_metadata_table(metadata)

    stored_metadata = site.get("metadata")
    if isinstance(stored_metadata, dict) and stored_metadata:
        with st.expander("Stored website metadata"):
            _render_metadata_table(stored_metadata)


def _show_chat(sites: list[dict[str, object]], site_id: int | None) -> None:
    sites_by_id = _sites_by_id(sites)
    if site_id is None or site_id not in sites_by_id:
        st.markdown("## Chat with any website")
        st.caption("Add a website in the sidebar to get started.")
        return

    site = sites_by_id[site_id]
    st.markdown(f"### {_site_label(sites_by_id, site_id)}")

    if str(site.get("status", "")).lower() != "ready":
        st.info("Chat is available once this website finishes crawling.")
        return

    _show_extraction(site_id, site)

    messages = _fetch_items(
        "/history",
        "messages",
        "chat history",
        params={"site_id": site_id, "limit": 50, "offset": 0},
    )
    if messages is None:
        return

    visible = _visible_messages(messages)
    if not visible:
        st.caption("Ask your first question below.")
    for message in visible:
        _render_message(message)

    question = st.chat_input("Ask a question about this website")
    if question and _ask(site_id, question):
        st.rerun()


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------


def main() -> None:
    _apply_styles()

    if not st.session_state.get("token"):
        _show_authentication()
        st.stop()

    sites = _load_sites()
    if sites is None:
        st.stop()

    active_site_id = _show_sidebar(sites)
    _show_chat(sites, active_site_id)


main()