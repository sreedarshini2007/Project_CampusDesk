import sqlite3
import uuid

import streamlit as st

import backend
import db
from ai import AIConfigurationError, AIServiceError


SOURCE_MARKER = "\n\nSources:"
COMPLAINT_CATEGORIES = [
    "Library",
    "Attendance",
    "Examination",
    "Hostel",
    "Administration",
    "Other",
]


def add_page_styles() -> None:
    st.markdown(
        """
        <style>
        :root {
            --campus-navy: #12355b;
            --campus-blue: #2563eb;
            --campus-sky: #dbeafe;
            --campus-gold: #f59e0b;
            --campus-text: #172033;
        }

        [data-testid="stAppViewContainer"] {
            background: linear-gradient(135deg, #f8fbff 0%, #eef6ff 100%);
            color: var(--campus-text);
        }

        [data-testid="stHeader"] {
            background: transparent;
        }

        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #12355b 0%, #0b2447 100%);
        }

        [data-testid="stSidebar"] * {
            color: #f8fafc;
        }

        [data-testid="stSidebar"] [data-baseweb="select"] {
            background: #ffffff;
            border-radius: 10px;
        }

        [data-testid="stSidebar"] [data-baseweb="select"] * {
            color: #172033;
        }

        [data-testid="stSidebar"] [data-testid="stButton"] button,
        [data-testid="stSidebar"] [data-testid="stButton"] button p {
            color: #172033 !important;
        }

        .hero-card {
            background: linear-gradient(120deg, #12355b 0%, #2563eb 100%);
            border-radius: 22px;
            padding: 2rem;
            margin-bottom: 1.25rem;
            box-shadow: 0 16px 36px rgba(18, 53, 91, 0.18);
            color: #ffffff;
        }

        .hero-card h1 {
            color: #ffffff;
            margin: 0 0 0.45rem 0;
            font-size: clamp(2rem, 4vw, 3.2rem);
        }

        .hero-card p {
            color: #dbeafe;
            margin: 0;
            font-size: 1.05rem;
            max-width: 760px;
        }

        .feature-card {
            background: #ffffff;
            border: 1px solid #dbe7f5;
            border-radius: 16px;
            padding: 1rem 1.15rem;
            min-height: 120px;
            box-shadow: 0 8px 24px rgba(18, 53, 91, 0.08);
        }

        .feature-card h3 {
            color: var(--campus-navy);
            font-size: 1.05rem;
            margin: 0 0 0.35rem 0;
        }

        .feature-card p {
            color: #526174;
            margin: 0;
            line-height: 1.45;
        }

        [data-testid="stChatMessage"] {
            border: 1px solid #dbe7f5;
            border-radius: 16px;
            background: #ffffff;
            padding: 0.5rem 0.75rem;
            margin-bottom: 0.7rem;
            box-shadow: 0 4px 14px rgba(18, 53, 91, 0.06);
        }

        [data-testid="stChatInput"] {
            border-radius: 14px;
        }

        [data-testid="stForm"] {
            background: #ffffff;
            border: 1px solid #dbe7f5;
            border-radius: 16px;
            padding: 1.25rem;
            box-shadow: 0 8px 24px rgba(18, 53, 91, 0.08);
        }

        [data-testid="stTabs"] {
            background: rgba(255, 255, 255, 0.72);
            border-radius: 18px;
            padding: 0.5rem 1rem 1rem 1rem;
        }

        @media (max-width: 768px) {
            .hero-card {
                padding: 1.35rem;
                border-radius: 16px;
            }

            .feature-card {
                min-height: auto;
                margin-bottom: 0.5rem;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def initialize_database() -> bool:
    try:
        db.initialize_database()
        return True
    except (sqlite3.Error, OSError):
        st.error("The chat database is unavailable. Please try again later.")
        return False


def ensure_current_session() -> bool:
    if "session_key" in st.session_state:
        return True

    st.session_state.session_key = uuid.uuid4().hex
    try:
        db.create_chat_session(st.session_state.session_key)
    except (sqlite3.Error, OSError):
        st.error("A new chat session could not be created.")
        return False
    return True


def initialize_state() -> None:
    if "pending_complaints" not in st.session_state:
        st.session_state.pending_complaints = {}
    if "complaint_confirmations" not in st.session_state:
        st.session_state.complaint_confirmations = {}


def split_answer_sources(content: str) -> tuple[str, list[str]]:
    if SOURCE_MARKER not in content:
        return content, []

    answer, source_text = content.rsplit(SOURCE_MARKER, 1)
    sources = [
        source.strip().strip("`")
        for source in source_text.split(",")
        if source.strip()
    ]
    return answer.strip(), sources


def render_chat_history() -> None:
    st.markdown("### 💬 Chat history")
    st.caption("Choose a previous conversation or start a new one.")

    if st.button("＋ New chat", use_container_width=True):
        new_session_key = uuid.uuid4().hex
        try:
            db.create_chat_session(new_session_key)
        except (sqlite3.Error, OSError):
            st.error("A new chat session could not be created.")
        else:
            st.session_state.pending_complaints.pop(
                st.session_state.session_key, None
            )
            st.session_state.session_key = new_session_key
            st.rerun()

    try:
        sessions = db.list_chat_sessions()
    except (sqlite3.Error, OSError):
        st.error("Chat history is temporarily unavailable.")
        sessions = []

    session_keys = [session["session_key"] for session in sessions]
    current_key = st.session_state.session_key
    if current_key not in session_keys:
        session_keys.insert(0, current_key)

    selected_key = st.selectbox(
        "Previous conversations",
        options=session_keys,
        index=session_keys.index(current_key),
        format_func=lambda key: f"Chat {key[:8]}",
        key=f"history-{current_key}",
    )
    if selected_key != current_key:
        st.session_state.session_key = selected_key
        st.rerun()


def render_chat_messages(session_key: str) -> None:
    try:
        messages = db.get_chat_messages(session_key)
    except (sqlite3.Error, OSError):
        st.error("This conversation could not be loaded from the database.")
        return

    if not messages:
        st.info(
            "No messages in this chat yet. Ask a college-related question below."
        )

    for message in messages:
        role = message["role"]
        content = str(message["content"])
        answer, sources = split_answer_sources(content)
        with st.chat_message(role):
            st.markdown(answer)
            if role == "assistant" and sources:
                st.caption("📄 Sources: " + ", ".join(sources))


def render_chat_tab(session_key: str) -> None:
    st.subheader("Ask Campus Desk")
    st.caption(
        "Questions are matched with fictional demonstration documents before "
        "Gemini generates a response."
    )

    render_chat_messages(session_key)

    question = st.chat_input("Ask about attendance, exams, library, or hostel")
    if question is None:
        return

    question = question.strip()
    if not question:
        st.warning("Please enter a question before submitting.")
        return

    with st.chat_message("user"):
        st.markdown(question)

    try:
        result = backend.ask_question(session_key, question)
    except AIConfigurationError as error:
        st.error(str(error))
    except AIServiceError as error:
        st.error(str(error))
    except ValueError as error:
        st.warning(str(error))
    except (sqlite3.Error, OSError) as error:
        st.error(f"The request could not be completed: {error}")
    else:
        if result.pending_complaint:
            st.session_state.pending_complaints[session_key] = (
                result.pending_complaint
            )
        with st.chat_message("assistant"):
            st.markdown(result.answer)
            if result.sources:
                st.caption("📄 Sources: " + ", ".join(result.sources))
        st.rerun()


def render_pending_complaint(session_key: str) -> None:
    pending = st.session_state.pending_complaints.get(session_key)
    if not pending:
        st.info(
            "No complaint is waiting for confirmation. "
            "Prepare one below or ask the assistant for help."
        )
        return

    st.warning("Review the complaint details before submitting.")
    st.write("**Category:**", pending["category"])
    st.write("**Description:**", pending["description"])

    confirm_column, cancel_column = st.columns(2)
    if confirm_column.button(
        "✅ Confirm and submit",
        key=f"confirm-{session_key}",
        use_container_width=True,
    ):
        try:
            complaint = backend.register_complaint(
                pending["category"],
                pending["description"],
            )
        except ValueError as error:
            st.error(str(error))
            return
        except (sqlite3.Error, OSError):
            st.error("The complaint could not be saved. Please try again later.")
            return

        history_error = False
        try:
            db.save_chat_message(
                session_key,
                "assistant",
                "Complaint registered successfully. "
                f"Your complaint ID is {complaint['complaint_id']}.",
            )
        except (sqlite3.Error, OSError):
            history_error = True

        complaint["history_error"] = history_error
        st.session_state.complaint_confirmations[session_key] = complaint
        del st.session_state.pending_complaints[session_key]
        st.rerun()

    if cancel_column.button(
        "Cancel",
        key=f"cancel-{session_key}",
        use_container_width=True,
    ):
        del st.session_state.pending_complaints[session_key]
        st.rerun()


def render_complaint_tab(session_key: str) -> None:
    st.subheader("Register a complaint")
    st.caption(
        "Prepare the details, review them, and confirm before the complaint "
        "is saved."
    )

    confirmation = st.session_state.complaint_confirmations.get(session_key)
    if confirmation:
        st.success(
            f"Complaint registered successfully. "
            f"Your complaint ID is **{confirmation['complaint_id']}**."
        )
        if confirmation.get("history_error"):
            st.warning(
                "The complaint was registered, but its confirmation could not "
                "be added to chat history."
            )

    render_pending_complaint(session_key)

    st.divider()
    st.markdown("#### Prepare a complaint")
    with st.form("complaint_form", clear_on_submit=True):
        category = st.selectbox("Category", COMPLAINT_CATEGORIES)
        description = st.text_area(
            "Complaint description",
            placeholder="Describe the college-related issue clearly.",
            max_chars=2000,
        )
        submitted = st.form_submit_button(
            "Review complaint",
            use_container_width=True,
        )

    if submitted:
        category = category.strip()
        description = description.strip()
        if not category or not description:
            st.warning("Please enter both a category and complaint description.")
        else:
            st.session_state.pending_complaints[session_key] = {
                "category": category,
                "description": description,
            }
            st.rerun()


def render_dashboard_header() -> None:
    st.markdown(
        """
        <div class="hero-card">
            <h1>🎓 Student Campus Desk</h1>
            <p>
                A modern AI-powered college helpdesk for attendance, examinations,
                library, hostel, and administrative information.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.caption(
        "Demonstration only: the included college documents are fictional "
        "and are not official institutional policies."
    )

    card_column_one, card_column_two, card_column_three = st.columns(3)
    cards = [
        (
            card_column_one,
            "📚",
            "Document-grounded answers",
            "Relevant fictional sample documents support each response.",
        ),
        (
            card_column_two,
            "💬",
            "Saved conversations",
            "Chat sessions and messages are stored in SQLite.",
        ),
        (
            card_column_three,
            "📝",
            "Confirmed complaints",
            "Complaint details are reviewed before registration.",
        ),
    ]
    for column, icon, title, description in cards:
        with column:
            st.markdown(
                f"""
                <div class="feature-card">
                    <h3>{icon} {title}</h3>
                    <p>{description}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )


def main() -> None:
    st.set_page_config(
        page_title="Student Campus Desk",
        page_icon="🎓",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    add_page_styles()
    render_dashboard_header()

    if not initialize_database() or not ensure_current_session():
        st.stop()
    initialize_state()

    with st.sidebar:
        render_chat_history()

    session_key = st.session_state.session_key
    chat_tab, complaint_tab = st.tabs(
        ["💬 Ask Campus Desk", "📝 Register Complaint"]
    )

    with chat_tab:
        render_chat_tab(session_key)
    with complaint_tab:
        render_complaint_tab(session_key)


if __name__ == "__main__":
    main()
