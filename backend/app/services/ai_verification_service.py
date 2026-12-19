from __future__ import annotations

import base64
import json
import logging
import re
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
ACCEPTABLE_EVIDENCE_QUALITIES = {"medium", "fair", "good", "high", "excellent"}

SYSTEM_PROMPT = (
    "You are a strict, fair Environmental Sustainability Verification Auditor for a college sustainability platform.\n"
    "You receive TWO real-world photographs in order: Image 1 = BEFORE Activity, Image 2 = AFTER Activity.\n"
    "You must perform TWO mandatory verification checks:\n\n"
    "CHECK A — ACTIVITY MATCHING:\n"
    "- Verify that BOTH photographs genuinely depict the SELECTED eco-activity (not merely greenery, garbage, or people).\n"
    "- Reject selfies/portraits with no environmental work, random classrooms, unrelated landscapes, or completely different activities.\n"
    "- If the student did a valid action that belongs to a DIFFERENT activity (e.g., picking up plastic from a floor without any waste segregation bins/sorting when 'Waste Segregation' was selected), set activity_match=false, identify what they actually did in detected_activity, and explain politely.\n\n"
    "CHECK B — BEFORE-AND-AFTER / EVIDENCE EVALUATION:\n"
    "- Compare Image 1 (BEFORE) and Image 2 (AFTER) carefully.\n"
    "- Check location consistency using physical anchors (floor tiles, wall textures, curbs, trees, furniture, soil, railings).\n"
    "- Reject if Image 1 and Image 2 show zero meaningful change, if AFTER is dirtier/worse than BEFORE, or if locations are completely different.\n"
    "- Ignore exaggerated student text notes; base every judgment strictly on visual evidence.\n"
)

ACTIVITY_RUBRICS = {
    "campus-cleanliness": (
        "Valid Campus Cleanliness: BEFORE shows scattered litter, wrappers, bottles, dry leaves, or cluttered waste on outdoor campus grounds OR shared indoor campus spaces (classrooms, corridors, labs, floors, common rooms). "
        "AFTER shows the same location visibly cleaner with litter removed. If all visible litter in the framed area is cleared cleanly in the AFTER photo at the same spot, score generously (75-95) and set recommendation='approve'. "
        "Invalid: selfies/portraits focused on faces, identical unchanged photos, worse/dirtier after condition, or moving personal gadgets without real waste cleanup."
    ),
    "waste-collection": (
        "Valid Waste Collection: BEFORE shows scattered garbage/waste on outdoor campus grounds OR indoor campus floors/corridors/rooms. "
        "AFTER shows the garbage collected into bags/bins and the area visibly cleaner. "
        "If visible litter has been collected and cleared cleanly from the same spot, set recommendation='approve' with a fair improvement_score (70-95)."
    ),
    "waste-segregation": (
        "Valid Waste Segregation: MUST show waste being sorted or separated into distinct categories (such as biodegradable wet/organic waste vs recyclable dry plastic/paper/metal bins, bags, or clearly separated piles). "
        "If the photos ONLY show picking up litter/plastic from a floor with NO separated categories, NO distinct/labeled bins, and NO sorted piles, set activity_match=false, set detected_activity='Plastic Collection or Campus Cleanliness', and advise the student in improvement_tips to resubmit these cleanup photos under 'Plastic Collection' or 'Campus Cleanliness' (or include two separated bins/piles for Waste Segregation)."
    ),
    "plastic-collection": (
        "Valid Plastic Collection: BEFORE shows discarded plastic bottles, wrappers, bags, or plastic litter on outdoor campus grounds OR indoor campus floors/corridors/rooms. "
        "AFTER shows the same spot cleared of plastic waste and/or the collected plastic gathered into a bag, crate, or recycling bin. "
        "Do NOT reject indoor campus floors/classrooms when GPS verifies campus location; if plastic litter was genuinely cleared from the same spot, score 75-95 and set recommendation='approve'."
    ),
    "tree-plantation": (
        "Valid Tree Plantation (non-cleaning activity): BEFORE shows a prepared soil pit or bare planting spot outdoors. "
        "AFTER shows a newly planted sapling or young tree firmly set in soil at that same spot. "
        "Reject classrooms, indoor desks, or unrelated landscapes without a planted sapling."
    ),
    "water-conservation": (
        "Valid Water Conservation (non-cleaning activity): BEFORE shows a leaking tap, dry garden bed, or unequipped downspout. "
        "AFTER shows a repaired tap, drip-watering setup, or active rainwater harvesting container at the same spot."
    ),
    "composting": (
        "Valid Composting (non-cleaning activity): BEFORE shows raw organic scraps/dry leaves or an open compost pit/bin. "
        "AFTER shows properly layered/aerated compost material in that pit or bin."
    ),
    "plant-care": (
        "Valid Plant Care (non-cleaning activity): BEFORE shows dry, weedy, or untended plants/saplings. "
        "AFTER shows the same plants watered, weeded, mulched, or tended."
    ),
    "environmental-awareness": (
        "Valid Environmental Awareness (non-cleaning activity): BEFORE shows setup/materials. "
        "AFTER shows an active environmental awareness poster display, eco-club board, or student sustainability session."
    ),
}


@dataclass
class AiAnalysisOutcome:
    success: bool
    retryable: bool
    model: str
    evaluation: Optional[dict[str, Any]]
    score: Optional[int]
    is_cleaning: bool
    passed_rules: bool
    activity_match: Optional[bool]
    same_location_match: Optional[bool]
    evidence_quality: Optional[str]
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


def _extract_json_object(raw_content: str) -> dict[str, Any]:
    """Strip Qwen <think> blocks or markdown fences before strict JSON parsing."""
    cleaned = raw_content.strip()
    cleaned = re.sub(r"<think>.*?</think>", "", cleaned, flags=re.DOTALL | re.IGNORECASE).strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def _format_yolo_context(yolo_summary: Optional[dict[str, Any]]) -> str:
    if not yolo_summary:
        return "YOLO Object Detection: Not available."
    if not yolo_summary.get("success"):
        return f"YOLO Object Detection: Unavailable ({yolo_summary.get('error_message', 'skipped')})."

    model_name = yolo_summary.get("model_name", "yolo11n.onnx")
    b_list = ", ".join(
        f"{d['label']} ({d['confidence']:.1f}%)" for d in (yolo_summary.get("before_detections") or [])[:12]
    ) or "none detected"
    a_list = ", ".join(
        f"{d['label']} ({d['confidence']:.1f}%)" for d in (yolo_summary.get("after_detections") or [])[:12]
    ) or "none detected"
    comp = yolo_summary.get("comparison") or {}
    return (
        f"YOLO Model: {model_name}\n"
        f"YOLO BEFORE Detections: [{b_list}]\n"
        f"YOLO AFTER Detections: [{a_list}]\n"
        f"YOLO Comparison Summary: {comp.get('summary', 'N/A')}\n"
        "IMPORTANT: Use YOLO detections as supporting object evidence ONLY alongside your own direct visual inspection of both images. "
        "Do NOT award high scores merely because YOLO detected objects; evaluate scene consistency, actual cleaning/eco-action, and visual changes."
    )


def compute_letter_grade(score: Optional[int]) -> str:
    if score is None:
        return "N/A"
    if score >= 90:
        return "A+"
    if score >= 80:
        return "A"
    if score >= 70:
        return "B"
    if score >= 60:
        return "C"
    if score >= 40:
        return "D"
    return "F"


def _build_user_prompt(
    *,
    activity: dict[str, Any],
    description: str,
    college_name: str,
    gps_summary: str,
    is_cleaning: bool,
    min_score: int,
    yolo_summary: Optional[dict[str, Any]] = None,
) -> str:
    slug = activity.get("slug", "")
    rubric_note = ACTIVITY_RUBRICS.get(slug, activity.get("required_proof", activity["description"]))
    instructions_list = activity.get("instructions") or []
    instructions_text = "\n".join(f"  - {step}" for step in instructions_list) if instructions_list else "  - Follow required proof guidelines."

    if is_cleaning:
        score_section = (
            "CLEANING IMPROVEMENT SCORE SCALE (0 to 100) & PARTIAL WORK RULES:\n"
            "- 0-20 (Grade F): No meaningful improvement, reverse/dirtier after condition, or unrelated images.\n"
            "- 21-40 (Grade D/F): Very small improvement; most litter still remains.\n"
            "- 41-59 (Grade D — REJECT): Moderate/insufficient cleanup; substantial waste remains uncleaned.\n"
            "- 60-79 (Grade B/C — PARTIAL APPROVAL): Partial cleanup! Some waste was removed (list in cleaned_items), "
            "but visible wrappers/bottles/clutter STILL remain in AFTER OR part of the messy BEFORE area was shifted/cropped out of the AFTER camera frame (list in remaining_items).\n"
            "- 80-100 (Grade A/A+ — FULL APPROVAL): Thorough, clearly visible cleanup across the ENTIRE BEFORE scene with >=85% of litter removed and matching framing.\n\n"
            "STRICT ANTI-INFLATION AUDIT RULES:\n"
            "- Inspect ALL areas (left grass, center, right corner, foreground, background) and YOLO object counts.\n"
            "- If the AFTER photo shifted/zoomed away so dirty zones from BEFORE are outside the frame, cap location_consistency <= 15 and improvement_score <= 74, and record the cropped area in remaining_items.\n"
            "- If ANY visible waste/wrappers/bottles remain in AFTER, you MUST list them in remaining_items and MUST NOT score above 75.\n"
            f"- Set recommendation='approve' ONLY if activity_match=true, same_location_visual_match=true, evidence_quality is medium/good/high/excellent, and improvement_score >= {min_score}.\n"
        )
        schema_block = (
            "{\n"
            '  "activity_match": boolean,\n'
            '  "same_location_visual_match": boolean,\n'
            '  "detected_activity": "Short name of what the images actually show",\n'
            '  "before_condition": "Detailed 1-2 sentence description of Image 1 (BEFORE)",\n'
            '  "after_condition": "Detailed 1-2 sentence description of Image 2 (AFTER)",\n'
            '  "cleaning_completion_percent": integer (0 to 100),\n'
            '  "cleaned_items": ["Specific cleaned object or area 1", "Specific cleaned item 2"],\n'
            '  "remaining_items": ["Specific remaining trash, spot, or cropped-out area (empty [] only if truly clean)"],\n'
            '  "improvement_score": integer (0 to 100, equal to sum of score_breakdown),\n'
            '  "score_breakdown": {\n'
            '    "activity_relevance": integer (0 to 25),\n'
            '    "location_consistency": integer (0 to 25),\n'
            '    "measurable_impact": integer (0 to 35),\n'
            '    "photo_clarity": integer (0 to 15)\n'
            "  },\n"
            '  "cleaning_summary": "Clear comparison of what was cleaned vs what remains",\n'
            '  "visual_evidence_details": ["Specific observation 1", "Specific observation 2", "Specific observation 3"],\n'
            '  "improvement_tips": ["Actionable tip or highlight 1", "Actionable tip 2"],\n'
            '  "evidence_quality": "low" | "medium" | "high",\n'
            '  "recommendation": "approve" | "reject" | "retry",\n'
            '  "reason": "Clear 2-3 sentence explanation citing cleaned items, remaining items, and grade reasoning"\n'
            "}"
        )
    else:
        score_section = (
            "ACTIVITY-SPECIFIC VERIFICATION (NON-CLEANING):\n"
            "- Do NOT evaluate this as a trash-cleaning task.\n"
            "- Verify that the photos genuinely fulfill the selected eco-activity's visual evidence criteria.\n"
            "- List what action/evidence was completed in cleaned_items and any missing steps/gaps in remaining_items.\n"
            f"- Set recommendation='approve' ONLY if activity_match=true, same_location_visual_match=true, evidence_quality is medium/good/high/excellent, and activity_score >= {min_score}.\n"
        )
        schema_block = (
            "{\n"
            '  "activity_match": boolean,\n'
            '  "same_location_visual_match": boolean,\n'
            '  "detected_activity": "Short name of what the images actually show",\n'
            '  "before_condition": "Detailed 1-2 sentence description of Image 1 (BEFORE)",\n'
            '  "after_condition": "Detailed 1-2 sentence description of Image 2 (AFTER)",\n'
            '  "cleaning_completion_percent": integer (0 to 100),\n'
            '  "cleaned_items": ["Completed eco-action evidence 1", "Evidence 2"],\n'
            '  "remaining_items": ["Missing step or unverified aspect if partial, else []"],\n'
            '  "activity_score": integer (0 to 100, equal to sum of score_breakdown),\n'
            '  "score_breakdown": {\n'
            '    "activity_relevance": integer (0 to 25),\n'
            '    "location_consistency": integer (0 to 25),\n'
            '    "measurable_impact": integer (0 to 35),\n'
            '    "photo_clarity": integer (0 to 15)\n'
            "  },\n"
            '  "activity_summary": "Clear summary of how the photos prove (or fail to prove) the selected eco-activity",\n'
            '  "visual_evidence_details": ["Specific observation 1", "Specific observation 2", "Specific observation 3"],\n'
            '  "improvement_tips": ["Actionable tip or highlight 1", "Actionable tip 2"],\n'
            '  "evidence_quality": "low" | "medium" | "high",\n'
            '  "recommendation": "approve" | "reject" | "retry",\n'
            '  "reason": "Clear 2-3 sentence explanation of why this passed or failed"\n'
            "}"
        )

    return (
        f"College Context: {college_name}\n"
        f"Selected Activity: {activity['activity_name']} (slug: {slug}, type: {activity.get('activity_type', 'cleaning')})\n"
        f"Activity Description: {activity['description']}\n"
        f"Verification Instructions:\n{instructions_text}\n"
        f"Required Proof: {activity.get('required_proof', activity['description'])}\n"
        f"Specific Rubric: {rubric_note}\n"
        f"Student Note: {description}\n"
        f"GPS Verification Context: {gps_summary}\n"
        f"{_format_yolo_context(yolo_summary)}\n\n"
        f"{score_section}\n"
        "Use recommendation='retry' ONLY if the images are too blurry, dark, or occluded to evaluate.\n"
        "Use recommendation='reject' if the activity does not match, locations differ, no real improvement/action is shown, or evidence is unrelated.\n\n"
        "Return ONLY valid JSON matching this exact schema:\n"
        f"{schema_block}"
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
    yolo_summary: Optional[dict[str, Any]] = None,
) -> AiAnalysisOutcome:
    """Send before/after photos to Groq Qwen vision model and validate structured JSON via Pydantic."""
    settings = get_settings()
    api_key = (settings.GROQ_API_KEY or "").strip()
    model_name = (settings.GROQ_MODEL or "qwen/qwen3.8-27b").strip()
    min_score = int(activity.get("minimum_ai_score") or settings.MIN_CLEANING_SCORE)
    is_cleaning = activity.get("activity_type", "cleaning") == "cleaning"

    if not api_key or api_key == "YOUR_GROQ_API_KEY":
        return AiAnalysisOutcome(
            success=False,
            retryable=True,
            model=model_name,
            evaluation=None,
            score=None,
            is_cleaning=is_cleaning,
            passed_rules=False,
            activity_match=None,
            same_location_match=None,
            evidence_quality=None,
            error_message="AI verification could not be completed: GROQ_API_KEY is not configured.",
        )

    if before_bytes is None and before_image_path is not None:
        before_bytes = before_image_path.read_bytes()
    if after_bytes is None and after_image_path is not None:
        after_bytes = after_image_path.read_bytes()

    if not before_bytes or (activity.get("requires_before_after", True) and not after_bytes):
        return AiAnalysisOutcome(
            success=False,
            retryable=True,
            model=model_name,
            evaluation=None,
            score=None,
            is_cleaning=is_cleaning,
            passed_rules=False,
            activity_match=None,
            same_location_match=None,
            evidence_quality=None,
            error_message="Required activity image bytes could not be loaded for AI analysis.",
        )

    prompt = _build_user_prompt(
        activity=activity,
        description=description,
        college_name=college_name,
        gps_summary=gps_summary,
        is_cleaning=is_cleaning,
        min_score=min_score,
        yolo_summary=yolo_summary,
    )

    try:
        content_parts: list[dict[str, Any]] = [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": _prepare_ai_data_url(before_bytes, before_mime)}},
        ]
        if after_bytes:
            content_parts.append(
                {"type": "image_url", "image_url": {"url": _prepare_ai_data_url(after_bytes, after_mime)}}
            )

        payload = {
            "model": model_name,
            "temperature": 0.1,
            "max_tokens": 1100,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": content_parts},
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

        if response.status_code == 429:
            logger.warning("Groq API rate limit hit (HTTP 429) for model %s.", model_name)
            return AiAnalysisOutcome(
                success=False,
                retryable=True,
                model=model_name,
                evaluation=None,
                score=None,
                is_cleaning=is_cleaning,
                passed_rules=False,
                activity_match=None,
                same_location_match=None,
                evidence_quality=None,
                error_message="AI verification service is temporarily rate-limited. Please retry in a moment.",
            )

        if response.status_code >= 400:
            logger.error("Groq API returned HTTP %s for model %s.", response.status_code, model_name)
            return AiAnalysisOutcome(
                success=False,
                retryable=True,
                model=model_name,
                evaluation=None,
                score=None,
                is_cleaning=is_cleaning,
                passed_rules=False,
                activity_match=None,
                same_location_match=None,
                evidence_quality=None,
                error_message=f"AI verification could not be completed (HTTP {response.status_code}). Saved as Pending Retry.",
            )

        data = response.json()
        raw_content = data["choices"][0]["message"]["content"]
        if not raw_content:
            raise ValueError("Empty AI response content")

        parsed_json = _extract_json_object(raw_content)

        # Normalize score field aliases cleanly before Pydantic validation
        if is_cleaning:
            if "improvement_score" not in parsed_json and "cleanliness_improvement_score" in parsed_json:
                parsed_json["improvement_score"] = parsed_json["cleanliness_improvement_score"]
            if "cleanliness_improvement_score" not in parsed_json and "improvement_score" in parsed_json:
                parsed_json["cleanliness_improvement_score"] = parsed_json["improvement_score"]
            validated = CleaningAiEvaluation.model_validate(parsed_json)
            score = validated.improvement_score
            # Prevent inflated 80-100 full scores when AI itself identifies remaining waste or <85% completion
            if validated.remaining_items:
                cap = max(60, validated.cleaning_completion_percent or 74)
                score = min(score, min(cap, 75))
            if validated.cleaning_completion_percent is not None and validated.cleaning_completion_percent < 85:
                score = min(score, max(validated.cleaning_completion_percent, 40))
            eval_dict = validated.model_dump()
            eval_dict["improvement_score"] = score
            eval_dict["cleanliness_improvement_score"] = score
            eval_dict["grade"] = compute_letter_grade(score)
        else:
            if "activity_score" not in parsed_json and "improvement_score" in parsed_json:
                parsed_json["activity_score"] = parsed_json["improvement_score"]
            validated = GeneralActivityAiEvaluation.model_validate(parsed_json)
            score = validated.activity_score
            if validated.remaining_items and validated.cleaning_completion_percent is not None and validated.cleaning_completion_percent < 85:
                score = min(score, max(validated.cleaning_completion_percent, 40))
            eval_dict = validated.model_dump()
            eval_dict["activity_score"] = score
            eval_dict["grade"] = compute_letter_grade(score)

        quality_ok = validated.evidence_quality in ACCEPTABLE_EVIDENCE_QUALITIES

        if validated.recommendation == "retry":
            return AiAnalysisOutcome(
                success=True,
                retryable=True,
                model=model_name,
                evaluation=eval_dict,
                score=score,
                is_cleaning=is_cleaning,
                passed_rules=False,
                activity_match=validated.activity_match,
                same_location_match=validated.same_location_visual_match,
                evidence_quality=validated.evidence_quality,
                error_message=f"Images are unclear or verification is uncertain: {validated.reason}",
            )

        passed_rules = (
            validated.activity_match is True
            and validated.same_location_visual_match is True
            and quality_ok
            and validated.recommendation == "approve"
            and score >= min_score
        )

        fail_reason: Optional[str] = None
        if not passed_rules:
            if not validated.activity_match:
                detected = validated.detected_activity
                prefix = f"Selected activity ({activity['activity_name']}) does not match the images"
                if detected and detected.lower() != "unknown":
                    prefix += f" (detected: {detected})"
                fail_reason = f"{prefix}. {validated.reason}"
            elif not validated.same_location_visual_match:
                fail_reason = f"Before and After images do not appear to show the same location. {validated.reason}"
            elif not quality_ok:
                fail_reason = f"Evidence quality is insufficient ({validated.evidence_quality}). {validated.reason}"
            elif score < min_score:
                fail_reason = (
                    f"{'No meaningful improvement detected' if is_cleaning else 'Activity verification score too low'} "
                    f"({score}/100; minimum required: {min_score}/100). {validated.reason}"
                )
            else:
                fail_reason = validated.reason

        return AiAnalysisOutcome(
            success=True,
            retryable=False,
            model=model_name,
            evaluation=eval_dict,
            score=score,
            is_cleaning=is_cleaning,
            passed_rules=passed_rules,
            activity_match=validated.activity_match,
            same_location_match=validated.same_location_visual_match,
            evidence_quality=validated.evidence_quality,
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
            is_cleaning=is_cleaning,
            passed_rules=False,
            activity_match=None,
            same_location_match=None,
            evidence_quality=None,
            error_message="AI verification timed out. You can safely retry verification from your history.",
        )
    except (json.JSONDecodeError, ValidationError, KeyError, IndexError, ValueError) as exc:
        logger.warning("Groq returned invalid or malformed structured JSON: %s", type(exc).__name__)
        return AiAnalysisOutcome(
            success=False,
            retryable=True,
            model=model_name,
            evaluation=None,
            score=None,
            is_cleaning=is_cleaning,
            passed_rules=False,
            activity_match=None,
            same_location_match=None,
            evidence_quality=None,
            error_message="AI verification response was invalid or incomplete. Saved as Pending Retry.",
        )
    except Exception as exc:
        logger.error("Unexpected Groq verification error (%s).", type(exc).__name__)
        return AiAnalysisOutcome(
            success=False,
            retryable=True,
            model=model_name,
            evaluation=None,
            score=None,
            is_cleaning=is_cleaning,
            passed_rules=False,
            activity_match=None,
            same_location_match=None,
            evidence_quality=None,
            error_message="AI verification could not be completed. Saved as Pending Retry.",
        )
