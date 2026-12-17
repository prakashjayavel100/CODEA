from __future__ import annotations

import base64
import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import httpx
from pydantic import ValidationError

from app.config import get_settings
from app.schemas.activity import CleaningAiEvaluation, GeneralActivityAiEvaluation

logger = logging.getLogger(__name__)

GROQ_CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"


@dataclass
class AiAnalysisOutcome:
    success: bool
    retryable: bool
    model: str
    evaluation: Optional[dict[str, Any]]
    score: Optional[int]
    passed_rules: bool
    error_message: Optional[str]


def _encode_image_data_url(image_path: Path) -> str:
    ext = image_path.suffix.lower()
    mime = "image/png" if ext == ".png" else "image/webp" if ext == ".webp" else "image/jpeg"
    b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _build_cleaning_prompt(
    *,
    activity: dict[str, Any],
    description: str,
    college_name: str,
    gps_summary: str,
) -> str:
    return (
        "You are an objective environmental sustainability verification evaluator for a university eco-platform.\n"
        f"College Context: {college_name}\n"
        f"Selected Activity: {activity['activity_name']}\n"
        f"Activity Description: {activity['description']}\n"
        f"Student Note: {description}\n"
        f"GPS Verification Context: {gps_summary}\n\n"
        "You are given TWO photographs in order:\n"
        "- Image 1: BEFORE Activity\n"
        "- Image 2: AFTER Activity\n\n"
        "Evaluate objectively:\n"
        "1. What is visible in the BEFORE photograph (is waste, litter, or unsorted material visible)?\n"
        "2. What is visible in the AFTER photograph?\n"
        "3. Does it visually appear to be the same general location?\n"
        "4. Is there real, visible cleaning or waste-handling improvement between Image 1 and Image 2?\n"
        "5. Is the claimed activity consistent with both images?\n\n"
        "Score scale for cleanliness_improvement_score (0-100):\n"
        "- 0-20: No meaningful visible improvement or unrelated images.\n"
        "- 21-40: Small improvement.\n"
        "- 41-60: Moderate improvement.\n"
        "- 61-80: Good improvement.\n"
        "- 81-100: Strong visible improvement.\n\n"
        "Do NOT inflate scores because the student wrote a persuasive note. Base the score strictly on visual evidence.\n"
        "Return ONLY valid JSON matching this exact schema:\n"
        "{\n"
        '  "activity_match": boolean,\n'
        '  "same_location_visual_match": boolean,\n'
        '  "before_condition": string,\n'
        '  "after_condition": string,\n'
        '  "cleanliness_improvement_score": integer (0 to 100),\n'
        '  "cleaning_summary": string,\n'
        '  "evidence_quality": "poor" | "fair" | "good" | "excellent",\n'
        '  "recommendation": "approve" | "reject" | "retry",\n'
        '  "reason": string\n'
        "}"
    )


def _build_general_activity_prompt(
    *,
    activity: dict[str, Any],
    description: str,
    college_name: str,
    gps_summary: str,
) -> str:
    return (
        "You are an objective environmental sustainability verification evaluator for a university eco-platform.\n"
        f"College Context: {college_name}\n"
        f"Selected Activity: {activity['activity_name']}\n"
        f"Expected Evidence: {activity.get('required_proof', activity['description'])}\n"
        f"Student Note: {description}\n"
        f"GPS Verification Context: {gps_summary}\n\n"
        "You are given TWO photographs in order:\n"
        "- Image 1: BEFORE Activity\n"
        "- Image 2: AFTER Activity\n\n"
        "Evaluate objectively whether Image 1 and Image 2 genuinely show the student performing "
        f"{activity['activity_name']} at the same location (for example, planting a sapling in soil, watering plants, "
        "setting up rainwater harvesting, composting organic scraps, or hosting an awareness session).\n"
        "Do NOT treat this as a trash-cleaning task; evaluate activity-specific visual evidence.\n\n"
        "Return ONLY valid JSON matching this exact schema:\n"
        "{\n"
        '  "activity_match": boolean,\n'
        '  "same_location_visual_match": boolean,\n'
        '  "before_condition": string,\n'
        '  "after_condition": string,\n'
        '  "activity_score": integer (0 to 100),\n'
        '  "activity_summary": string,\n'
        '  "evidence_quality": "poor" | "fair" | "good" | "excellent",\n'
        '  "recommendation": "approve" | "reject" | "retry",\n'
        '  "reason": string\n'
        "}"
    )


def analyze_before_after_images(
    *,
    before_image_path: Path,
    after_image_path: Path,
    activity: dict[str, Any],
    description: str,
    college_name: str,
    gps_summary: str,
) -> AiAnalysisOutcome:
    """Send before/after photos to Groq Qwen vision model and validate JSON via Pydantic."""
    settings = get_settings()
    api_key = (settings.GROQ_API_KEY or "").strip()
    model_name = (settings.GROQ_MODEL or "qwen/qwen3.8-27b").strip()
    min_score = int(activity.get("minimum_ai_score") or settings.MIN_CLEANING_SCORE)
    is_cleaning = activity.get("activity_type") == "cleaning"

    if not api_key or api_key == "YOUR_GROQ_API_KEY":
        return AiAnalysisOutcome(
            success=False,
            retryable=True,
            model=model_name,
            evaluation=None,
            score=None,
            passed_rules=False,
            error_message="Groq API key is not configured on the server. Saved as Pending Retry.",
        )

    prompt = (
        _build_cleaning_prompt(
            activity=activity,
            description=description,
            college_name=college_name,
            gps_summary=gps_summary,
        )
        if is_cleaning
        else _build_general_activity_prompt(
            activity=activity,
            description=description,
            college_name=college_name,
            gps_summary=gps_summary,
        )
    )

    try:
        before_data_url = _encode_image_data_url(before_image_path)
        after_data_url = _encode_image_data_url(after_image_path)

        payload = {
            "model": model_name,
            "temperature": 0.1,
            "max_tokens": 900,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": before_data_url}},
                        {"type": "image_url", "image_url": {"url": after_data_url}},
                    ],
                }
            ],
        }

        with httpx.Client(timeout=45.0) as client:
            response = client.post(
                GROQ_CHAT_COMPLETIONS_URL,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )

        if response.status_code >= 400:
            logger.error("Groq API returned HTTP %s for model %s.", response.status_code, model_name)
            return AiAnalysisOutcome(
                success=False,
                retryable=True,
                model=model_name,
                evaluation=None,
                score=None,
                passed_rules=False,
                error_message=f"AI verification service returned HTTP {response.status_code}. Saved as Pending Retry.",
            )

        data = response.json()
        raw_content = data["choices"][0]["message"]["content"]
        parsed_json = json.loads(raw_content)

        if is_cleaning:
            validated = CleaningAiEvaluation.model_validate(parsed_json)
            score = validated.cleanliness_improvement_score
            eval_dict = validated.model_dump()
        else:
            validated = GeneralActivityAiEvaluation.model_validate(parsed_json)
            score = validated.activity_score
            eval_dict = validated.model_dump()

        if validated.recommendation == "retry":
            return AiAnalysisOutcome(
                success=True,
                retryable=True,
                model=model_name,
                evaluation=eval_dict,
                score=score,
                passed_rules=False,
                error_message=validated.reason,
            )

        passed_rules = (
            validated.activity_match is True
            and validated.same_location_visual_match is True
            and validated.recommendation == "approve"
            and score >= min_score
        )

        return AiAnalysisOutcome(
            success=True,
            retryable=False,
            model=model_name,
            evaluation=eval_dict,
            score=score,
            passed_rules=passed_rules,
            error_message=None if passed_rules else validated.reason,
        )

    except httpx.TimeoutException:
        logger.warning("Groq vision request timed out for model %s.", model_name)
        return AiAnalysisOutcome(
            success=False,
            retryable=True,
            model=model_name,
            evaluation=None,
            score=None,
            passed_rules=False,
            error_message="AI verification timed out. You can safely retry verification from your history.",
        )
    except (json.JSONDecodeError, ValidationError, KeyError, IndexError) as exc:
        logger.warning("Groq returned invalid or malformed structured JSON: %s", type(exc).__name__)
        return AiAnalysisOutcome(
            success=False,
            retryable=True,
            model=model_name,
            evaluation=None,
            score=None,
            passed_rules=False,
            error_message="AI verification response could not be validated. Saved as Pending Retry.",
        )
    except Exception as exc:
        logger.error("Unexpected Groq verification error (%s).", type(exc).__name__)
        return AiAnalysisOutcome(
            success=False,
            retryable=True,
            model=model_name,
            evaluation=None,
            score=None,
            passed_rules=False,
            error_message="AI verification service is temporarily unavailable. Saved as Pending Retry.",
        )
