from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any, Optional

from bson import ObjectId
import httpx
from pymongo.database import Database

from app.config import get_settings
from app.schemas.quiz import GeneratedMcqItem, GeneratedQuizBatch
from app.services.ai_verification_service import GROQ_CHAT_COMPLETIONS_URL, _extract_json_object
from app.services.rag_pdf_service import retrieve_day_chunks


_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "for", "from", "how", "in", "into", "is", "it", "listed", "material",
    "mentioned", "not", "of", "on", "or", "pdf", "study", "that", "the",
    "their", "these", "this", "to", "what", "when", "where", "which", "who",
    "why", "with", "according", "example", "following", "one", "most", "best",
}


def _normalize_question_key(question_text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (question_text or "").lower()).strip()


def _content_tokens(text: str) -> set[str]:
    words = _normalize_question_key(text).split()
    return {w for w in words if w not in _STOPWORDS and (len(w) > 2 or w.isdigit())}


def _is_near_duplicate(
    question_text: str,
    correct_answer: str,
    existing_items: list[tuple[str, set[str], str]],
) -> bool:
    """Detect exact duplicates AND reworded questions testing the same concept/answer."""
    norm_q = _normalize_question_key(question_text)
    tokens_q = _content_tokens(question_text)
    norm_ans = _normalize_question_key(correct_answer)
    tokens_ans = _content_tokens(correct_answer)

    for prev_norm, prev_tokens, prev_ans in existing_items:
        if norm_q == prev_norm:
            return True
        if tokens_q and prev_tokens:
            stem_jaccard = len(tokens_q & prev_tokens) / len(tokens_q | prev_tokens)
            if stem_jaccard >= 0.88:
                return True
            if norm_ans and norm_ans == prev_ans and stem_jaccard >= 0.40:
                return True
            prev_ans_tokens = _content_tokens(prev_ans)
            if tokens_ans and prev_ans_tokens:
                ans_jaccard = len(tokens_ans & prev_ans_tokens) / len(tokens_ans | prev_ans_tokens)
                if ans_jaccard >= 0.65 and stem_jaccard >= 0.45:
                    return True
    return False


def _build_generation_prompt(
    *,
    day_number: int,
    topic: str,
    chunks: list[dict[str, Any]],
    num_questions: int,
    avoid_questions: list[str],
) -> tuple[str, str]:
    context_blocks = []
    for ch in chunks:
        context_blocks.append(
            f"[Chunk {ch['chunk_index']} | Page {ch['source_page']}]\n{ch['content']}"
        )
    context_text = "\n\n---\n\n".join(context_blocks)

    avoid_section = ""
    if avoid_questions:
        avoid_list = "\n".join(f"- {q}" for q in avoid_questions[:20])
        avoid_section = (
            "\n\nALREADY EXISTING QUESTIONS IN POOL (DO NOT REPEAT OR PARAPHRASE THESE):\n"
            + avoid_list
        )

    system_prompt = (
        "You are an environmental education assessment generator.\n"
        "CRITICAL GROUNDING RULES:\n"
        "1. Generate multiple-choice questions ONLY using facts explicitly stated in the provided PDF STUDY CONTENT below.\n"
        "2. Do NOT introduce outside environmental facts, numbers, laws, or examples not present in the PDF text.\n"
        "3. Focus strictly on the specified Day and Topic.\n"
        "4. Each question MUST have exactly 4 distinct answer choices and exactly 1 unambiguous correct answer.\n"
        "5. Do NOT use 'All of the above' or 'None of the above' unless verbatim justified.\n"
        "6. Each question must include a concise 1-2 sentence explanation directly grounded in the PDF text.\n"
        "7. Every question in your response MUST test a DIFFERENT concept, definition, fact, example, or rule from the PDF. NEVER repeat or paraphrase the same concept twice.\n"
        "8. If the provided text does not contain enough distinct facts for the requested count, output FEWER questions rather than repeating concepts or inventing facts.\n"
        "9. Output ONLY valid JSON matching the exact schema, with no markdown prose before or after."
    )

    user_prompt = (
        f"DAY: {day_number}\n"
        f"TOPIC: {topic}\n"
        f"REQUESTED NUMBER OF NEW DISTINCT QUESTIONS: up to {num_questions}\n\n"
        f"PDF STUDY CONTENT:\n{context_text}"
        f"{avoid_section}\n\n"
        "Return strict JSON in this exact format:\n"
        "{\n"
        '  "questions": [\n'
        "    {\n"
        '      "question": "Clear question strictly based on the PDF text?",\n'
        '      "options": ["Option A text", "Option B text", "Option C text", "Option D text"],\n'
        '      "correct_answer": "Exact string matching one of the 4 options",\n'
        '      "explanation": "Short explanation citing what the Day learning material says.",\n'
        '      "source_page": 1\n'
        "    }\n"
        "  ]\n"
        "}\n"
    )
    return system_prompt, user_prompt


def call_groq_quiz_llm(
    *,
    day_number: int,
    topic: str,
    chunks: list[dict[str, Any]],
    num_questions: int,
    avoid_questions: Optional[list[str]] = None,
) -> GeneratedQuizBatch:
    """Invoke Groq with GROQ_QUIZ_MODEL to generate strictly PDF-grounded MCQs."""
    settings = get_settings()
    if not settings.GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is not configured in backend environment.")

    model_name = settings.GROQ_QUIZ_MODEL
    system_prompt, user_prompt = _build_generation_prompt(
        day_number=day_number,
        topic=topic,
        chunks=chunks,
        num_questions=num_questions,
        avoid_questions=avoid_questions or [],
    )

    headers = {
        "Authorization": f"Bearer {settings.GROQ_API_KEY}",
        "Content-Type": "application/json",
    }
    payload: dict[str, Any] = {
        "model": model_name,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.45,
        "max_tokens": 4096,
    }

    last_error: Optional[Exception] = None
    for attempt_idx in range(3):
        try:
            with httpx.Client(timeout=45.0) as client:
                response = client.post(GROQ_CHAT_COMPLETIONS_URL, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            raise RuntimeError(f"Groq quiz generation timed out: {exc}") from exc
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Network error calling Groq API: {exc}") from exc

        # Gracefully retry without response_format if a custom model rejects it
        if response.status_code == 400 and "response_format" in payload:
            payload.pop("response_format", None)
            continue
        if response.status_code == 429:
            raise RuntimeError("Groq API rate limit reached (HTTP 429). Please retry shortly.")
        if response.status_code >= 400:
            detail = response.text[:350]
            raise RuntimeError(f"Groq API error HTTP {response.status_code}: {detail}")

        data = response.json()
        choices = data.get("choices") or []
        if not choices:
            last_error = RuntimeError("Groq response contained no completion choices.")
            continue

        raw_content = choices[0].get("message", {}).get("content", "")
        if not raw_content:
            last_error = RuntimeError("Groq returned empty completion content.")
            continue

        try:
            parsed_dict = _extract_json_object(raw_content)
        except Exception as exc:
            last_error = RuntimeError(f"Groq returned non-JSON quiz output: {exc}")
            continue

        raw_items = parsed_dict.get("questions") if isinstance(parsed_dict, dict) else None
        if not isinstance(raw_items, list):
            last_error = RuntimeError("Model JSON missing 'questions' list.")
            continue

        valid_items: list[GeneratedMcqItem] = []
        valid_pages = {int(ch["source_page"]) for ch in chunks}
        default_page = int(chunks[0]["source_page"]) if chunks else 1

        for entry in raw_items:
            try:
                item = GeneratedMcqItem.model_validate(entry)
                if item.source_page not in valid_pages:
                    item.source_page = default_page
                valid_items.append(item)
            except Exception:
                continue

        if valid_items:
            return GeneratedQuizBatch(questions=valid_items)

        last_error = RuntimeError("No valid 4-option MCQs passed schema validation from model response.")

    raise last_error or RuntimeError("Failed to generate valid quiz questions from Groq.")


def generate_questions_for_day(
    db: Database,
    *,
    document_id: ObjectId,
    document_version: int,
    day_number: int,
    count: int = 10,
) -> list[dict[str, Any]]:
    """Retrieve day-specific chunks and generate validated MCQs saved to quiz_questions."""
    settings = get_settings()
    schedule = db.quiz_daily_schedule.find_one({"scope": "global"})
    topic = None
    week_number = min(4, ((day_number - 1) // 7) + 1)

    if schedule and schedule.get("document_id") == document_id and schedule.get("document_version") == document_version:
        for d in schedule.get("days", []):
            if int(d["day_number"]) == int(day_number):
                topic = d.get("topic")
                week_number = int(d.get("week_number", week_number))
                break

    existing_docs = list(
        db.quiz_questions.find(
            {
                "document_id": document_id,
                "document_version": int(document_version),
                "day_number": int(day_number),
                "is_active": True,
            }
        )
    )
    existing_items: list[tuple[str, set[str], str]] = [
        (
            _normalize_question_key(q.get("question", "")),
            _content_tokens(q.get("question", "")),
            _normalize_question_key(q.get("correct_answer", "")),
        )
        for q in existing_docs
    ]
    existing_texts = [q.get("question", "") for q in existing_docs]

    query_text = f"Day {day_number} {topic or ''} core concepts facts actions examples definitions"
    chunks = retrieve_day_chunks(
        db,
        document_id=document_id,
        document_version=int(document_version),
        day_number=int(day_number),
        query_text=query_text,
        top_k=12,
    )
    if not chunks:
        raise ValueError(f"No indexed PDF chunks found for Day {day_number} (version {document_version}).")

    if not topic:
        topic = chunks[0].get("topic") or f"Day {day_number} Environmental Learning"
        week_number = int(chunks[0].get("week_number", week_number))

    batch = call_groq_quiz_llm(
        day_number=int(day_number),
        topic=topic,
        chunks=chunks,
        num_questions=max(1, min(15, int(count))),
        avoid_questions=existing_texts,
    )

    now = datetime.now(timezone.utc)
    inserted_docs: list[dict[str, Any]] = []
    for item in batch.questions:
        if _is_near_duplicate(item.question, item.correct_answer, existing_items):
            continue
        norm_key = _normalize_question_key(item.question)
        existing_items.append(
            (
                norm_key,
                _content_tokens(item.question),
                _normalize_question_key(item.correct_answer),
            )
        )
        q_doc = {
            "document_id": document_id,
            "document_version": int(document_version),
            "day_number": int(day_number),
            "week_number": int(week_number),
            "topic": topic,
            "question": item.question,
            "question_norm": norm_key,
            "options": list(item.options),
            "correct_answer": item.correct_answer,
            "explanation": item.explanation,
            "source_page": int(item.source_page or chunks[0]["source_page"]),
            "model_used": settings.GROQ_QUIZ_MODEL,
            "is_active": True,
            "created_at": now,
        }
        res = db.quiz_questions.insert_one(q_doc)
        q_doc["_id"] = res.inserted_id
        inserted_docs.append(q_doc)

    return inserted_docs


def ensure_day_question_pool(
    db: Database,
    *,
    document_id: ObjectId,
    document_version: int,
    day_number: int,
    min_required: Optional[int] = None,
    avoid_question_ids: Optional[set[str]] = None,
) -> list[dict[str, Any]]:
    """Ensure enough unseen questions exist in quiz_questions for a personalized student quiz."""
    settings = get_settings()
    target_pool = max(
        int(min_required or settings.QUIZ_QUESTIONS_PER_ATTEMPT),
        int(settings.QUIZ_POOL_TARGET_PER_DAY),
    )
    avoid_set = avoid_question_ids or set()

    pool = list(
        db.quiz_questions.find(
            {
                "document_id": document_id,
                "document_version": int(document_version),
                "day_number": int(day_number),
                "is_active": True,
            }
        )
    )
    unseen_count = sum(1 for q in pool if str(q["_id"]) not in avoid_set)

    # Top up pool when total pool is below target OR student has exhausted unseen questions
    needed_new = 0
    if len(pool) < target_pool:
        needed_new = target_pool - len(pool)
    elif unseen_count < int(settings.QUIZ_QUESTIONS_PER_ATTEMPT):
        needed_new = int(settings.QUIZ_QUESTIONS_PER_ATTEMPT) - unseen_count

    if needed_new > 0:
        try:
            generate_questions_for_day(
                db,
                document_id=document_id,
                document_version=int(document_version),
                day_number=int(day_number),
                count=max(needed_new, settings.QUIZ_QUESTIONS_PER_ATTEMPT),
            )
            pool = list(
                db.quiz_questions.find(
                    {
                        "document_id": document_id,
                        "document_version": int(document_version),
                        "day_number": int(day_number),
                        "is_active": True,
                    }
                )
            )
        except Exception:
            # If pool already has questions usable for a quiz, degrade gracefully instead of failing student quiz
            if not pool:
                raise

    return pool
