import re

from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import ai
import db


PROJECT_ROOT = Path(__file__).resolve().parent
DOCUMENTS_DIR = PROJECT_ROOT / "documents"
FALLBACK_ANSWER = (
    "I could not find this information in the available college documents. "
    "Please contact the college office for confirmation."
)
CHUNK_SIZE = 500
MAX_CONTEXT_CHUNKS = 4
STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "for",
    "from", "how", "i", "in", "is", "it", "me", "of", "on", "or", "the",
    "to", "what", "when", "where", "which", "who", "why", "with", "you",
}


@dataclass(frozen=True)
class DocumentChunk:
    source: str
    text: str
    score: int = 0


@dataclass(frozen=True)
class ChatResult:
    answer: str
    sources: list[str]
    pending_complaint: dict[str, str] | None = None


def initialize_database(db_path: str | Path | None = None) -> None:
    db.initialize_database(db_path)


def _validate_text(value: object, field_name: str, max_length: int) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be text.")
    value = value.strip()
    if not value:
        raise ValueError(f"{field_name} cannot be blank.")
    if len(value) > max_length:
        raise ValueError(
            f"{field_name} must be {max_length} characters or fewer."
        )
    return value


def create_chat_session(
    session_key: str,
    db_path: str | Path | None = None,
) -> int:
    session_key = _validate_text(session_key, "Chat session key", 128)
    db.initialize_database(db_path)
    return db.create_chat_session(session_key, db_path)


def get_chat_history(
    session_key: str,
    db_path: str | Path | None = None,
) -> list[dict[str, object]]:
    session_key = _validate_text(session_key, "Chat session key", 128)
    db.initialize_database(db_path)
    return db.get_chat_messages(session_key, db_path)


def get_chat_sessions(
    db_path: str | Path | None = None,
) -> list[dict[str, object]]:
    db.initialize_database(db_path)
    return db.list_chat_sessions(db_path)


def load_document_chunks(
    documents_dir: str | Path = DOCUMENTS_DIR,
    chunk_size: int = CHUNK_SIZE,
) -> list[DocumentChunk]:
    if chunk_size < 1:
        raise ValueError("Chunk size must be greater than zero.")
    if not isinstance(documents_dir, (str, Path)):
        raise ValueError("Document folder path must be text or a Path.")
    directory = Path(documents_dir)
    if not directory.is_dir():
        raise FileNotFoundError(f"Document folder not found: {directory}")

    chunks = []
    for path in sorted(directory.glob("*.txt")):
        text = path.read_text(encoding="utf-8").strip()
        if not text:
            continue
        for start in range(0, len(text), chunk_size):
            part = text[start : start + chunk_size].strip()
            if part:
                chunks.append(DocumentChunk(source=path.name, text=part))
    return chunks


def extract_keywords(question: str) -> set[str]:
    """Normalize a question and return useful search keywords."""
    question = _validate_text(question, "Question", 2000).lower()
    return {
        word
        for word in re.findall(r"[a-z0-9]+", question)
        if word not in STOP_WORDS and len(word) > 1
    }


def calculate_keyword_score(
    keywords: set[str],
    chunk: DocumentChunk,
) -> int:
    """Calculate a simple score from chunk and source filename matches."""
    chunk_words = Counter(re.findall(r"[a-z0-9]+", chunk.text.lower()))
    source_words = set(re.findall(r"[a-z0-9]+", chunk.source.lower()))
    score = sum(chunk_words[word] for word in keywords)
    score += 2 * len(keywords & source_words)
    return score


def retrieve_relevant_chunks(
    question: str,
    documents_dir: str | Path = DOCUMENTS_DIR,
    limit: int = MAX_CONTEXT_CHUNKS,
) -> list[DocumentChunk]:
    if limit < 1:
        raise ValueError("Result limit must be greater than zero.")
    keywords = extract_keywords(question)
    if not keywords:
        return []

    scored_chunks = []
    for index, chunk in enumerate(load_document_chunks(documents_dir)):
        score = calculate_keyword_score(keywords, chunk)
        if score:
            scored_chunks.append(
                (
                    score,
                    index,
                    DocumentChunk(
                        source=chunk.source,
                        text=chunk.text,
                        score=score,
                    ),
                )
            )

    scored_chunks.sort(key=lambda result: (-result[0], result[1]))
    return [chunk for _, _, chunk in scored_chunks[:limit]]


def _format_context(chunks: list[DocumentChunk]) -> str:
    return "\n\n".join(f"[{chunk.source}]\n{chunk.text}" for chunk in chunks)


def _stored_answer(answer: str, sources: list[str]) -> str:
    if not sources:
        return answer
    source_list = ", ".join(f"`{source}`" for source in sources)
    return f"{answer}\n\nSources: {source_list}"


def ask_question(
    session_key: str,
    question: str,
    db_path: str | Path | None = None,
    documents_dir: str | Path = DOCUMENTS_DIR,
) -> ChatResult:
    session_key = _validate_text(session_key, "Chat session key", 128)
    question = _validate_text(question, "Question", 2000)

    db.initialize_database(db_path)
    db.create_chat_session(session_key, db_path)
    db.save_chat_message(session_key, "user", question, db_path)
    chunks = retrieve_relevant_chunks(question, documents_dir)
    sources = list(dict.fromkeys(chunk.source for chunk in chunks))

    if not chunks:
        answer = FALLBACK_ANSWER
        pending_complaint = None
    else:
        response = ai.generate_response(question, _format_context(chunks))
        answer = response.answer
        pending_complaint = response.pending_complaint

    db.save_chat_message(
        session_key,
        "assistant",
        _stored_answer(answer, sources),
        db_path,
    )
    return ChatResult(
        answer=answer,
        sources=sources,
        pending_complaint=pending_complaint,
    )


def register_complaint(
    category: str,
    description: str,
    db_path: str | Path | None = None,
) -> dict[str, object]:
    category = _validate_text(category, "Complaint category", 100)
    description = _validate_text(
        description,
        "Complaint description",
        2000,
    )

    db.initialize_database(db_path)
    complaint = db.create_complaint(category, description, db_path)
    return {
        "success": True,
        "complaint_id": complaint["id"],
        "message": "Complaint registered successfully.",
    }
