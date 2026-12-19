from __future__ import annotations

from datetime import datetime, timezone
import io
import re
import threading
from typing import Any, Optional
from zoneinfo import ZoneInfo

from bson import ObjectId
import numpy as np
from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.database import Database
from pypdf import PdfReader

from app.config import get_settings
from app.utils.image_storage import _put_in_db

MAX_PDF_BYTES = 25 * 1024 * 1024  # 25 MB

_EMBEDDER_LOCK = threading.Lock()
_EMBEDDER_INSTANCE: Any = None
_EMBEDDER_MODEL_NAME: Optional[str] = None

_DAY_HEADER_RE = re.compile(r"^DAY\s+(\d{1,2})\s*[—\-:]\s*(.+)$", re.IGNORECASE)
_WEEK_HEADER_RE = re.compile(r"^WEEK\s+(\d+)\s*[:\-—]\s*(.+)$", re.IGNORECASE)
_NUMBERED_SECTION_RE = re.compile(r"^\d+\.\s+[A-Z]")
_TRAILER_STOP_MARKERS = (
    "REFERENCES AND FURTHER READING",
    "CONTENT UPDATE GUIDELINES",
)


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (value or "").strip().lower()).strip("-")
    return slug or "green-education-curriculum"


def get_embedding_model():
    """Lazily initialize singleton fastembed ONNX embedding model."""
    global _EMBEDDER_INSTANCE, _EMBEDDER_MODEL_NAME
    settings = get_settings()
    model_name = settings.QUIZ_EMBEDDING_MODEL
    if _EMBEDDER_INSTANCE is not None and _EMBEDDER_MODEL_NAME == model_name:
        return _EMBEDDER_INSTANCE

    with _EMBEDDER_LOCK:
        if _EMBEDDER_INSTANCE is None or _EMBEDDER_MODEL_NAME != model_name:
            from fastembed import TextEmbedding

            _EMBEDDER_INSTANCE = TextEmbedding(model_name=model_name)
            _EMBEDDER_MODEL_NAME = model_name
    return _EMBEDDER_INSTANCE


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Generate L2-normalized embedding vectors for a list of strings."""
    if not texts:
        return []
    model = get_embedding_model()
    vectors = list(model.embed(texts))
    normalized: list[list[float]] = []
    for vec in vectors:
        arr = np.asarray(vec, dtype=np.float32)
        norm = float(np.linalg.norm(arr))
        if norm > 1e-12:
            arr = arr / norm
        normalized.append(arr.tolist())
    return normalized


def validate_pdf_upload(filename: str, content_type: Optional[str], data: bytes) -> None:
    """Validate uploaded PDF extension, magic header, and size."""
    if not data:
        raise ValueError("Uploaded PDF file is empty.")
    if len(data) > MAX_PDF_BYTES:
        raise ValueError(f"PDF exceeds maximum allowed size of {MAX_PDF_BYTES // (1024 * 1024)} MB.")

    lower_name = (filename or "").strip().lower()
    if lower_name and not lower_name.endswith(".pdf"):
        raise ValueError("Only PDF (.pdf) documents are allowed.")

    if content_type and "pdf" not in content_type.lower() and content_type != "application/octet-stream":
        raise ValueError(f"Unsupported file content type '{content_type}'. Please upload a valid PDF.")

    if not data[:10].lstrip().startswith(b"%PDF-"):
        raise ValueError("Invalid PDF file header. Please upload a valid PDF document.")


def extract_pdf_pages(pdf_bytes: bytes) -> list[tuple[int, str]]:
    """Extract cleaned text page by page from PDF bytes."""
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
    except Exception as exc:
        raise ValueError(f"Failed to open PDF: {exc}") from exc

    pages: list[tuple[int, str]] = []
    for idx, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        cleaned_lines = []
        for raw_line in text.splitlines():
            stripped = " ".join(raw_line.split())
            if not stripped:
                cleaned_lines.append("")
                continue
            # Drop standalone page number lines (e.g. "12")
            if re.fullmatch(r"\d{1,3}", stripped):
                continue
            cleaned_lines.append(stripped)
        pages.append((idx, "\n".join(cleaned_lines).strip()))

    if not any(text for _, text in pages):
        raise ValueError("No readable text could be extracted from this PDF.")
    return pages


def parse_days_from_pages(pages: list[tuple[int, str]]) -> list[dict[str, Any]]:
    """Parse DAY 1..DAY 30 sections, topics, week numbers, and page-mapped lines."""
    days_map: dict[int, dict[str, Any]] = {}
    current_day: Optional[int] = None
    current_week: int = 1
    in_header_wrap = False

    for page_num, page_text in pages:
        for raw_line in page_text.splitlines():
            line = raw_line.strip()
            if not line:
                if current_day is not None and not in_header_wrap:
                    days_map[current_day]["lines"].append((page_num, ""))
                continue

            # Ignore top-level curriculum back-matter sections
            upper_line = line.upper()
            if any(marker in upper_line for marker in _TRAILER_STOP_MARKERS):
                current_day = None
                in_header_wrap = False
                continue

            week_match = _WEEK_HEADER_RE.match(line)
            if week_match:
                try:
                    current_week = int(week_match.group(1))
                except ValueError:
                    pass
                in_header_wrap = False
                continue

            day_match = _DAY_HEADER_RE.match(line)
            if day_match:
                day_num = int(day_match.group(1))
                topic_part = day_match.group(2).strip(" -—:")
                computed_week = current_week if current_week >= 1 else min(4, ((day_num - 1) // 7) + 1)
                days_map[day_num] = {
                    "day_number": day_num,
                    "week_number": computed_week,
                    "topic": topic_part,
                    "start_page": page_num,
                    "lines": [],
                }
                current_day = day_num
                # Only treat subsequent short uppercase lines without subheadings as wrapped topic title
                in_header_wrap = True
                continue

            if current_day is None:
                continue

            if in_header_wrap:
                if (
                    not _NUMBERED_SECTION_RE.match(line)
                    and len(line) <= 70
                    and line == line.upper()
                    and not line.endswith(".")
                ):
                    days_map[current_day]["topic"] = (
                        f"{days_map[current_day]['topic']} {line}".strip()
                    )
                    continue
                in_header_wrap = False

            days_map[current_day]["lines"].append((page_num, line))

    if not days_map:
        # Fallback: single Day 1 entry if a custom PDF has no DAY N headings
        combined_lines = []
        for page_num, page_text in pages:
            for line in page_text.splitlines():
                if line.strip():
                    combined_lines.append((page_num, line.strip()))
        return [
            {
                "day_number": 1,
                "week_number": 1,
                "topic": "Environmental Sustainability Study Material",
                "start_page": 1,
                "lines": combined_lines,
            }
        ]

    ordered = [days_map[d] for d in sorted(days_map.keys())]
    for item in ordered:
        # Format topic cleanly in Title/Sentence spacing without excess spaces
        item["topic"] = " ".join(item["topic"].split())
    return ordered


def chunk_day_content(
    day_entry: dict[str, Any],
    *,
    max_chars: int = 1000,
    overlap_chars: int = 180,
) -> list[dict[str, Any]]:
    """Split a day's text into overlapping chunks annotated with source_page."""
    lines: list[tuple[int, str]] = day_entry.get("lines") or []
    # Reconstruct text while tracking page boundaries by character offset
    paragraphs: list[tuple[int, str]] = []
    buf: list[str] = []
    buf_page: int = day_entry.get("start_page", 1)

    for page_num, line in lines:
        if not line:
            if buf:
                paragraphs.append((buf_page, " ".join(buf)))
                buf = []
            continue
        if not buf:
            buf_page = page_num
        # Treat numbered section headers or bullets as clean break points
        if _NUMBERED_SECTION_RE.match(line) and buf:
            paragraphs.append((buf_page, " ".join(buf)))
            buf = [line]
            buf_page = page_num
        else:
            buf.append(line)

    if buf:
        paragraphs.append((buf_page, " ".join(buf)))

    if not paragraphs:
        fallback_text = f"Day {day_entry['day_number']}: {day_entry['topic']}"
        return [
            {
                "chunk_index": 0,
                "source_page": day_entry.get("start_page", 1),
                "content": fallback_text,
            }
        ]

    chunks: list[dict[str, Any]] = []
    current_parts: list[str] = []
    current_len = 0
    current_page = paragraphs[0][0]

    for page_num, para in paragraphs:
        para_clean = " ".join(para.split())
        if not para_clean:
            continue

        if current_len + len(para_clean) + 1 > max_chars and current_parts:
            chunk_text = "\n\n".join(current_parts).strip()
            chunks.append(
                {
                    "chunk_index": len(chunks),
                    "source_page": current_page,
                    "content": chunk_text,
                }
            )
            # Carry trailing overlap text into next chunk
            tail = chunk_text[-overlap_chars:].strip()
            space_idx = tail.find(" ")
            if space_idx > 0:
                tail = tail[space_idx + 1 :].strip()
            current_parts = [tail] if tail else []
            current_len = len(tail)
            current_page = page_num

        if not current_parts:
            current_page = page_num
        current_parts.append(para_clean)
        current_len += len(para_clean) + 2

    if current_parts:
        chunk_text = "\n\n".join(current_parts).strip()
        if chunk_text:
            chunks.append(
                {
                    "chunk_index": len(chunks),
                    "source_page": current_page,
                    "content": chunk_text,
                }
            )

    return chunks


def serialize_quiz_document(doc: dict[str, Any], versions: list[dict[str, Any]]) -> dict[str, Any]:
    doc_id = str(doc["_id"])
    serialized_versions = []
    for ver in versions:
        v_num = int(ver["version"])
        serialized_versions.append(
            {
                "version": v_num,
                "filename": ver.get("filename", "curriculum.pdf"),
                "title": ver.get("title", doc.get("title", "")),
                "topic": ver.get("topic", doc.get("topic", "")),
                "status": ver.get("status", "failed"),
                "is_active": bool(ver.get("is_active", False)),
                "file_size_bytes": int(ver.get("file_size_bytes", 0)),
                "page_count": int(ver.get("page_count", 0)),
                "days_detected": int(ver.get("days_detected", 0)),
                "chunks_count": int(ver.get("chunks_count", 0)),
                "error_message": ver.get("error_message"),
                "gridfs_file_id": ver.get("gridfs_file_id"),
                "preview_url": f"/api/college/quiz/documents/{doc_id}/versions/{v_num}/preview",
                "uploaded_at": ver.get("uploaded_at"),
                "indexed_at": ver.get("indexed_at"),
            }
        )

    return {
        "id": doc_id,
        "slug": doc.get("slug", ""),
        "title": doc.get("title", ""),
        "topic": doc.get("topic", ""),
        "active_version": doc.get("active_version"),
        "latest_version": int(doc.get("latest_version", 1)),
        "days_detected": int(doc.get("days_detected", 0)),
        "created_at": doc.get("created_at"),
        "updated_at": doc.get("updated_at"),
        "versions": serialized_versions,
    }


def upload_and_index_quiz_pdf(
    db: Database,
    *,
    filename: str,
    content_type: Optional[str],
    pdf_bytes: bytes,
    title: str,
    topic: str,
    uploaded_by_admin_oid: ObjectId,
    target_document_id: Optional[str] = None,
) -> dict[str, Any]:
    """Store, parse, chunk, embed, and version-activate an uploaded environmental PDF."""
    validate_pdf_upload(filename, content_type, pdf_bytes)

    now = datetime.now(timezone.utc)
    clean_title = " ".join((title or filename.rsplit(".", 1)[0]).strip().split())
    clean_topic = " ".join((topic or "Daily Green Education Curriculum").strip().split())
    slug = _slugify(clean_title)

    # Locate target document for versioning, or find existing active/same-slug document
    existing_doc: Optional[dict[str, Any]] = None
    if target_document_id:
        try:
            existing_doc = db.quiz_documents.find_one({"_id": ObjectId(target_document_id)})
        except Exception:
            existing_doc = None
        if existing_doc is None:
            raise ValueError("Target document to replace was not found.")
    else:
        existing_doc = db.quiz_documents.find_one({"slug": slug})

    if existing_doc is None:
        doc_res = db.quiz_documents.insert_one(
            {
                "slug": slug,
                "title": clean_title,
                "topic": clean_topic,
                "active_version": None,
                "latest_version": 1,
                "days_detected": 0,
                "created_at": now,
                "updated_at": now,
            }
        )
        doc_oid = doc_res.inserted_id
        version_num = 1
    else:
        doc_oid = existing_doc["_id"]
        updated_doc = db.quiz_documents.find_one_and_update(
            {"_id": doc_oid},
            {
                "$inc": {"latest_version": 1},
                "$set": {"updated_at": now},
            },
            return_document=ReturnDocument.AFTER,
        )
        version_num = int(updated_doc["latest_version"])

    # Store raw PDF in GridFS so preview works reliably across web/mobile/deployments
    gridfs_id = _put_in_db(
        db,
        data=pdf_bytes,
        filename=filename or f"{slug}-v{version_num}.pdf",
        content_type="application/pdf",
        metadata={
            "asset_type": "quiz_pdf",
            "document_id": str(doc_oid),
            "version": version_num,
        },
    )

    version_doc = {
        "document_id": doc_oid,
        "version": version_num,
        "filename": filename or "curriculum.pdf",
        "title": clean_title,
        "topic": clean_topic,
        "status": "processing",
        "is_active": False,
        "file_size_bytes": len(pdf_bytes),
        "page_count": 0,
        "days_detected": 0,
        "chunks_count": 0,
        "error_message": None,
        "gridfs_file_id": gridfs_id,
        "uploaded_by_admin_id": uploaded_by_admin_oid,
        "uploaded_at": now,
        "indexed_at": None,
    }
    db.quiz_document_versions.insert_one(version_doc)

    try:
        pages = extract_pdf_pages(pdf_bytes)
        day_entries = parse_days_from_pages(pages)
        if not day_entries:
            raise ValueError("Could not detect any daily learning topics inside the uploaded PDF.")

        chunk_records: list[dict[str, Any]] = []
        texts_to_embed: list[str] = []
        day_topics_summary: list[dict[str, Any]] = []

        for day_entry in day_entries:
            day_chunks = chunk_day_content(day_entry)
            day_topics_summary.append(
                {
                    "day_number": day_entry["day_number"],
                    "week_number": day_entry["week_number"],
                    "topic": day_entry["topic"],
                    "chunk_count": len(day_chunks),
                }
            )
            for chunk in day_chunks:
                text_for_embed = f"Day {day_entry['day_number']} - {day_entry['topic']}\n{chunk['content']}"
                texts_to_embed.append(text_for_embed)
                chunk_records.append(
                    {
                        "document_id": doc_oid,
                        "document_version": version_num,
                        "day_number": int(day_entry["day_number"]),
                        "week_number": int(day_entry["week_number"]),
                        "topic": day_entry["topic"],
                        "chunk_index": int(chunk["chunk_index"]),
                        "source_page": int(chunk["source_page"]),
                        "content": chunk["content"],
                        "created_at": now,
                    }
                )

        vectors = embed_texts(texts_to_embed)
        for rec, vec in zip(chunk_records, vectors):
            rec["embedding"] = vec

        if chunk_records:
            db.quiz_chunks.insert_many(chunk_records)

        # Promote newly indexed version only after chunks + embeddings succeeded
        db.quiz_document_versions.update_many(
            {"is_active": True},
            {"$set": {"is_active": False}},
        )
        indexed_at = datetime.now(timezone.utc)
        db.quiz_document_versions.update_one(
            {"document_id": doc_oid, "version": version_num},
            {
                "$set": {
                    "status": "indexed",
                    "is_active": True,
                    "page_count": len(pages),
                    "days_detected": len(day_entries),
                    "chunks_count": len(chunk_records),
                    "indexed_at": indexed_at,
                }
            },
        )
        db.quiz_documents.update_one(
            {"_id": doc_oid},
            {
                "$set": {
                    "title": clean_title,
                    "topic": clean_topic,
                    "active_version": version_num,
                    "days_detected": len(day_entries),
                    "updated_at": indexed_at,
                }
            },
        )

        # Automatically start Day 1 on upload date and advance daily through Day 30
        tz = ZoneInfo(get_settings().STREAK_TIMEZONE)
        start_date_str = indexed_at.astimezone(tz).date().isoformat()
        sorted_day_nums = sorted(d["day_number"] for d in day_topics_summary)
        first_day = int(sorted_day_nums[0]) if sorted_day_nums else 1

        db.quiz_daily_schedule.update_one(
            {"scope": "global"},
            {
                "$set": {
                    "scope": "global",
                    "active_day": first_day,
                    "auto_advance": True,
                    "schedule_start_date": start_date_str,
                    "document_id": doc_oid,
                    "document_title": clean_title,
                    "document_version": version_num,
                    "days": day_topics_summary,
                    "updated_at": indexed_at,
                }
            },
            upsert=True,
        )
    except Exception as exc:
        # Clean up partial chunks and mark version failed without disturbing previous active version
        db.quiz_chunks.delete_many({"document_id": doc_oid, "document_version": version_num})
        db.quiz_document_versions.update_one(
            {"document_id": doc_oid, "version": version_num},
            {
                "$set": {
                    "status": "failed",
                    "is_active": False,
                    "error_message": str(exc),
                }
            },
        )
        raise

    doc = db.quiz_documents.find_one({"_id": doc_oid})
    versions = list(db.quiz_document_versions.find({"document_id": doc_oid}).sort("version", DESCENDING))
    return serialize_quiz_document(doc, versions)


def list_quiz_documents(db: Database) -> list[dict[str, Any]]:
    docs = list(db.quiz_documents.find({}).sort("updated_at", DESCENDING))
    results: list[dict[str, Any]] = []
    for doc in docs:
        versions = list(
            db.quiz_document_versions.find({"document_id": doc["_id"]}).sort("version", DESCENDING)
        )
        results.append(serialize_quiz_document(doc, versions))
    return results


def get_active_curriculum_version(db: Database) -> Optional[dict[str, Any]]:
    return db.quiz_document_versions.find_one(
        {"is_active": True, "status": "indexed"},
        sort=[("indexed_at", DESCENDING)],
    )


def retrieve_day_chunks(
    db: Database,
    *,
    document_id: ObjectId,
    document_version: int,
    day_number: int,
    query_text: Optional[str] = None,
    top_k: int = 8,
) -> list[dict[str, Any]]:
    """Retrieve chunks strictly scoped to (document_id, document_version, day_number) ranked by cosine similarity."""
    day_chunks = list(
        db.quiz_chunks.find(
            {
                "document_id": document_id,
                "document_version": int(document_version),
                "day_number": int(day_number),
            }
        ).sort("chunk_index", ASCENDING)
    )
    if not day_chunks:
        return []

    if len(day_chunks) <= top_k or not query_text:
        return day_chunks[:top_k]

    query_vecs = embed_texts([query_text])
    if not query_vecs:
        return day_chunks[:top_k]

    q_vec = np.asarray(query_vecs[0], dtype=np.float32)
    scored: list[tuple[float, dict[str, Any]]] = []
    for ch in day_chunks:
        emb = ch.get("embedding")
        if emb and len(emb) == len(q_vec):
            score = float(np.dot(np.asarray(emb, dtype=np.float32), q_vec))
        else:
            score = 0.0
        scored.append((score, ch))

    scored.sort(key=lambda pair: (-pair[0], pair[1].get("chunk_index", 0)))
    selected = [pair[1] for pair in scored[:top_k]]
    # Preserve natural reading order of selected chunks for coherent LLM prompt context
    selected.sort(key=lambda ch: ch.get("chunk_index", 0))
    return selected
