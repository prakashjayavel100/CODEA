from __future__ import annotations

import base64
import json
import logging
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any, Optional

import httpx
from PIL import Image, ImageOps
from pydantic import ValidationError

from app.config import get_settings
from app.schemas.activity import CleaningAiEvaluation, GeneralActivityAiEvaluation

logger = logging.getLogger(__name__)

GROQ_CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"

SYSTEM_PROMPT = (
    "You are a senior Environmental Sustainability Auditor for a school and college verification platform.\n"
    "Your job is to inspect TWO real-world photographs (Image 1 = BEFORE, Image 2 = AFTER) objectively, "
    "assign a transparent 0-100 score using the 4-part rubric below, and produce clear, constructive feedback.\n\n"
    "CORE CALIBRATION RULES:\n"
    "1. Visual Honesty: Judge strictly by what is visible in the photos. Ignore exaggerated text claims.\n"
    "2. Location Consistency: Look for shared physical anchors (floor tiles, wall color, furniture edges, tree bark, "
    "curbs, railings, window frames, soil texture, bins). Slight camera angle shifts are normal for handheld mobile photos.\n"
    "3. Same-Photo / No-Change Detection: If Image 1 and Image 2 show zero meaningful difference, assign measurable_impact <= 5 and reject.\n"
    "4. Unrelated Selfies / Portraits: If images only show faces/people without visible environmental action or before/after change, set activity_match=false and reject.\n"
    "5. Detailed Feedback: Always explain specifically what changed (or failed to match) so the student understands the exact verdict.\n\n"
    "SCORING RUBRIC (Total = 0 to 100):\n"
    "- activity_relevance (0-25): Does the pair depict the exact selected eco-activity?\n"
    "- location_consistency (0-25): Do background landmarks confirm both photos were taken at the same spot?\n"
    "- measurable_impact (0-35): How clear is the real before-to-after environmental improvement or completion?\n"
    "- photo_clarity (0-15): Are both photos well-lit, focused, and clearly framing the subject?\n"
)

ACTIVITY_RUBRICS = {
    "campus-cleanliness": (
        "Valid Campus Cleanliness evidence includes clearing litter, wrappers, plastic bottles, dry leaves, "
        "overflowing trash, or cluttered waste from outdoor campus grounds OR shared indoor campus areas "
        "(classrooms, corridors, labs, benches, common rooms). "
        "Invalid: merely moving personal belongings (such as earbuds, phone, or books) without actual waste/litter cleanup or room tidying."
    ),
    "waste-segregation": (
        "Valid Waste Segregation evidence shows mixed/unsorted waste in BEFORE and separated biodegradable (wet/organic) "
        "vs recyclable (dry/plastic/paper) bins or piles in AFTER."
    ),
    "plastic-collection": (
        "Valid Plastic Collection evidence shows scattered plastic bottles/wrappers in BEFORE and gathered plastic waste "
        "placed in collection bags/crates or recycling drop-off in AFTER, with the area visibly clearer."
    ),
    "tree-plantation": (
        "Valid Tree Plantation evidence shows a planting pit or bare soil spot in BEFORE and a newly planted native sapling "
        "securely set in soil (ideally watered/mulched) at the same spot in AFTER."
    ),
    "water-conservation": (
        "Valid Water Conservation evidence shows a leaking tap, dry garden bed, or unequipped downspout in BEFORE and a repaired "
        "tap, drip-watering setup, or active rainwater harvesting container in AFTER."
    ),
    "composting": (
        "Valid Composting evidence shows raw organic scraps/dry leaves or an empty bin in BEFORE and a properly layered/aerated "
        "compost pile or bin in AFTER."
    ),
    "plant-care": (
        "Valid Plant Care evidence shows dry/weedy/untended plants or saplings in BEFORE and weeded, watered, mulched, or "
        "supported plants at the same spot in AFTER."
    ),
    "environmental-awareness": (
        "Valid Environmental Awareness evidence shows setup/materials in BEFORE and an active poster board, eco-club display, "
        "or student sustainability awareness session in AFTER."
    ),
}


@dataclass
class AiAnalysisOutcome:
    success: bool
    retryable: bool
    model: str
    evaluation: Optional[dict[str, Any]]
    score: Optional[int]
    passed_rules: bool
    error_message: Optional[str]


def _prepare_ai_data_url(raw_bytes: bytes, mime_type: str) -> str:
    """Fix EXIF orientation and resize large originals to <= 1280px JPEG in memory for Groq Vision."""
    try:
        with Image.open(BytesIO(raw_bytes)) as img:
            oriented = ImageOps.exif_transpose(img).convert("RGB")
            if max(oriented.size) > 1280:
                oriented.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
            buf = BytesIO()
            oriented.save(buf, format="JPEG", quality=85, optimize=True)
            encoded = base64.b64encode(buf.getvalue()).decode("ascii")
            return f"data:image/jpeg;base64,{encoded}"
    except Exception:
        encoded = base64.b64encode(raw_bytes).decode("ascii")
        return f"data:{mime_type};base64,{encoded}"


def _build_user_prompt(
    *,
    activity: dict[str, Any],
    description: str,
    college_name: str,
    gps_summary: str,
    is_cleaning: bool,
) -> str:
    slug = activity.get("slug", "")
    rubric_note = ACTIVITY_RUBRICS.get(slug, activity.get("required_proof", activity["description"]))
    score_key = "cleanliness_improvement_score" if is_cleaning else "activity_score"
    summary_key = "cleaning_summary" if is_cleaning else "activity_summary"

    return (
        f"College Context: {college_name}\n"
        f"Selected Activity: {activity['activity_name']} (slug: {slug})\n"
        f"Activity Rubric: {rubric_note}\n"
        f"Student Note: {description}\n"
        f"GPS Verification Context: {gps_summary}\n\n"
        "Compare Image 1 (BEFORE) and Image 2 (AFTER) carefully.\n"
        "Keep recommendation='approve' ONLY if activity_match=true, same_location_visual_match=true, and total score >= 60.\n"
        "Use recommendation='retry' ONLY when the photos are too blurry/dark to judge.\n"
        "Use recommendation='reject' when the images do not show valid evidence, show different locations, show no real change, or depict unrelated scenes.\n\n"
        "Return ONLY valid JSON matching this exact schema:\n"
        "{\n"
        '  "activity_match": boolean,\n'
        '  "same_location_visual_match": boolean,\n'
        '  "before_condition": "Detailed 1-2 sentence description of Image 1",\n'
        '  "after_condition": "Detailed 1-2 sentence description of Image 2",\n'
        f'  "{score_key}": integer (0 to 100, equal to sum of score_breakdown),\n'
        '  "score_breakdown": {\n'
        '    "activity_relevance": integer (0 to 25),\n'
        '    "location_consistency": integer (0 to 25),\n'
        '    "measurable_impact": integer (0 to 35),\n'
        '    "photo_clarity": integer (0 to 15)\n'
        "  },\n"
        f'  "{summary_key}": "Clear comparison of before vs after evidence",\n'
        '  "visual_evidence_details": ["Specific observation 1", "Specific observation 2", "Specific observation 3"],\n'
        '  "improvement_tips": ["Actionable tip or highlight 1", "Actionable tip 2"],\n'
        '  "evidence_quality": "poor" | "fair" | "good" | "excellent",\n'
        '  "recommendation": "approve" | "reject" | "retry",\n'
        '  "reason": "Thorough 2-3 sentence explanation of why this submission passed or failed"\n'
        "}"
    )


def analyze_before_after_images(
    *,
    before_bytes: Optional[bytes] = None,
    after_bytes: Optional[bytes] = None,
    before_mime: str = "image/jpeg",
    after_mime: str = "image/jpeg",
    before_image_path: Optional[Path] = None,
    after_image_path: Optional[Path] = None,
    activity: dict[str, Any],
    description: str,
    college_name: str,
    gps_summary: str,
) -> AiAnalysisOutcome:
    """Send before/after photos to Groq Qwen vision model and validate structured JSON via Pydantic."""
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

    if before_bytes is None and before_image_path is not None:
        before_bytes = before_image_path.read_bytes()
    if after_bytes is None and after_image_path is not None:
        after_bytes = after_image_path.read_bytes()

    if not before_bytes or not after_bytes:
        return AiAnalysisOutcome(
            success=False,
            retryable=True,
            model=model_name,
            evaluation=None,
            score=None,
            passed_rules=False,
            error_message="Before or After image bytes could not be loaded for AI analysis.",
        )

    prompt = _build_user_prompt(
        activity=activity,
        description=description,
        college_name=college_name,
        gps_summary=gps_summary,
        is_cleaning=is_cleaning,
    )

    try:
        before_data_url = _prepare_ai_data_url(before_bytes, before_mime)
        after_data_url = _prepare_ai_data_url(after_bytes, after_mime)

        payload = {
            "model": model_name,
            "temperature": 0.1,
            "max_tokens": 1100,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": before_data_url}},
                        {"type": "image_url", "image_url": {"url": after_data_url}},
                    ],
                },
            ],
        }

        with httpx.Client(timeout=50.0) as client:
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

        fail_reason = None
        if not passed_rules:
            if score < min_score and validated.recommendation == "approve":
                fail_reason = (
                    f"AI score {score}/100 is below the required threshold of {min_score}/100. {validated.reason}"
                )
            else:
                fail_reason = validated.reason

        return AiAnalysisOutcome(
            success=True,
            retryable=False,
            model=model_name,
            evaluation=eval_dict,
            score=score,
            passed_rules=passed_rules,
            error_message=fail_reason,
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
