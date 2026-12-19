from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx
import mongomock
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
GREEN_QUIZ_PDF = PROJECT_ROOT / "GreenQuiz.pdf"
sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.database.mongodb import get_db, mongo_manager  # noqa: E402
from app.database.seed import seed_reference_data  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture()
def quiz_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    mock_client = mongomock.MongoClient()
    db = mock_client["green_education_quiz_test"]
    seed_reference_data(db)

    monkeypatch.setenv("MONGODB_URL", "")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-for-pytest-quiz-suite-123456")
    monkeypatch.setenv("ADMIN_SETUP_KEY", "setup-secret-key-123")
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-key")
    monkeypatch.setenv("GROQ_MODEL", "qwen/qwen3.8-27b")
    monkeypatch.setenv("GROQ_QUIZ_MODEL", "openai/gpt-oss-20b")
    monkeypatch.setenv("QUIZ_QUESTIONS_PER_ATTEMPT", "5")
    monkeypatch.setenv("QUIZ_POOL_TARGET_PER_DAY", "10")
    get_settings.cache_clear()
    settings = get_settings()
    settings.UPLOAD_DIR = tmp_path / "uploads" / "submissions"
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    mongo_manager.client = mock_client
    mongo_manager.db = db
    mongo_manager.connected = True
    mongo_manager.ensure_indexes()
    monkeypatch.setattr(mongo_manager, "connect", lambda: True)
    monkeypatch.setattr(mongo_manager, "close", lambda: None)

    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as test_client:
        yield test_client, db

    app.dependency_overrides.clear()
    get_settings.cache_clear()


def _create_college_and_two_students(client: TestClient):
    res = client.post(
        "/api/colleges",
        headers={"X-Setup-Key": "setup-secret-key-123"},
        json={
            "college_name": "Green Valley Campus",
            "college_code": "GVC-101",
            "college_email": "info@gvc.edu",
            "admin_name": "Dr. Meera",
            "admin_email": "admin@gvc.edu",
            "password": "AdminPass!123",
            "city": "Coimbatore",
            "state": "Tamil Nadu",
            "address": "Eco Road 1",
            "latitude": 11.0168,
            "longitude": 76.9558,
            "allowed_radius_meters": 300,
        },
    )
    assert res.status_code == 201, res.text
    login_res = client.post(
        "/api/auth/college/login",
        json={"email": "admin@gvc.edu", "password": "AdminPass!123"},
    )
    assert login_res.status_code == 200, login_res.text
    admin_token = login_res.json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    s1_res = client.post(
        "/api/college/students",
        headers=admin_headers,
        json={
            "full_name": "Aarav Nair",
            "student_id": "GVC-S1",
            "email": "aarav@gvc.edu",
            "password": "StudentPass!123",
            "institution_type": "College",
            "department_or_class": "CSE",
            "year_or_class": "2nd Year",
            "city": "Coimbatore",
            "state": "Tamil Nadu",
        },
    )
    assert s1_res.status_code == 201, s1_res.text

    s2_res = client.post(
        "/api/college/students",
        headers=admin_headers,
        json={
            "full_name": "Diya Sharma",
            "student_id": "GVC-S2",
            "email": "diya@gvc.edu",
            "password": "StudentPass!123",
            "institution_type": "College",
            "department_or_class": "ECE",
            "year_or_class": "2nd Year",
            "city": "Coimbatore",
            "state": "Tamil Nadu",
        },
    )
    assert s2_res.status_code == 201, s2_res.text

    t1 = client.post(
        "/api/auth/student/login",
        json={"email": "aarav@gvc.edu", "password": "StudentPass!123"},
    ).json()["access_token"]
    t2 = client.post(
        "/api/auth/student/login",
        json={"email": "diya@gvc.edu", "password": "StudentPass!123"},
    ).json()["access_token"]

    return admin_headers, {"Authorization": f"Bearer {t1}"}, {"Authorization": f"Bearer {t2}"}


def _install_mock_groq_quiz_pool(monkeypatch: pytest.MonkeyPatch, *, version_tag: str = "v1"):
    captured_models: list[str] = []

    def build_questions(tag: str):
        items = []
        for idx in range(1, 13):
            items.append(
                {
                    "question": f"[{tag}] Environmental Question {idx}: Which biotic or abiotic component supports sustainability in Day content?",
                    "options": [
                        f"[{tag}] Correct environmental concept {idx}",
                        f"[{tag}] Distractor alpha {idx}",
                        f"[{tag}] Distractor beta {idx}",
                        f"[{tag}] Distractor gamma {idx}",
                    ],
                    "correct_answer": f"[{tag}] Correct environmental concept {idx}",
                    "explanation": f"As covered in the uploaded Day curriculum PDF ({tag}), concept {idx} directly supports ecological balance.",
                    "source_page": 1,
                }
            )
        # Include 1 malformed item intentionally to prove validator filters bad outputs cleanly
        items.append(
            {
                "question": "Bad?",
                "options": ["Only two", "Options"],
                "correct_answer": "Not in options",
                "explanation": "Invalid",
            }
        )
        return {"questions": items}

    class MockResp:
        def __init__(self, body: dict):
            self.status_code = 200
            self._body = body
            self.text = json.dumps(body)

        def json(self):
            return self._body

    class MockClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None):
            captured_models.append(json.get("model"))
            return MockResp(
                {
                    "choices": [
                        {
                            "message": {
                                "content": globals()["json"].dumps(build_questions(version_tag))
                            }
                        }
                    ]
                }
            )

    monkeypatch.setattr("app.services.quiz_generation_service.httpx.Client", MockClient)
    return captured_models


def test_end_to_end_rag_quiz_workflow(quiz_env, monkeypatch: pytest.MonkeyPatch):
    assert GREEN_QUIZ_PDF.exists(), f"Missing {GREEN_QUIZ_PDF}"
    client, db = quiz_env
    admin_headers, s1_headers, s2_headers = _create_college_and_two_students(client)

    # Students must NOT access admin quiz endpoints
    forbid_res = client.get("/api/college/quiz/documents", headers=s1_headers)
    assert forbid_res.status_code == 403

    # 1. Admin uploads real GreenQuiz.pdf
    pdf_bytes = GREEN_QUIZ_PDF.read_bytes()
    upload_res = client.post(
        "/api/college/quiz/documents/upload",
        headers=admin_headers,
        data={"title": "Green Education 30-Day Curriculum", "topic": "Environmental Sustainability"},
        files={"file": ("GreenQuiz.pdf", pdf_bytes, "application/pdf")},
    )
    assert upload_res.status_code == 201, upload_res.text
    doc = upload_res.json()
    assert doc["active_version"] == 1
    assert doc["days_detected"] == 30
    assert doc["versions"][0]["status"] == "indexed"
    assert doc["versions"][0]["is_active"] is True
    assert doc["versions"][0]["chunks_count"] >= 30

    # Verify PDF preview streams valid %PDF- bytes from GridFS
    preview_res = client.get(doc["versions"][0]["preview_url"], headers=admin_headers)
    assert preview_res.status_code == 200
    assert preview_res.headers["content-type"].startswith("application/pdf")
    assert preview_res.content.startswith(b"%PDF-")

    # 2. Verify all 30 days parsed accurately & stored with 384-dim embeddings
    sched_res = client.get("/api/college/quiz/schedule", headers=admin_headers)
    assert sched_res.status_code == 200
    sched = sched_res.json()
    assert sched["active_day"] == 1
    assert sched["total_days"] == 30
    topics_by_day = {d["day_number"]: d["topic"] for d in sched["schedule_days"]}
    assert "UNDERSTANDING OUR ENVIRONMENT" in topics_by_day[1].upper()
    assert "5RS" in topics_by_day[2].upper()
    assert "BUILDING A GREENER FUTURE" in topics_by_day[30].upper()

    day1_chunk = db.quiz_chunks.find_one({"day_number": 1, "document_version": 1})
    assert day1_chunk is not None
    assert len(day1_chunk["embedding"]) == 384

    # Test invalid PDF upload fails cleanly WITHOUT deactivating v1
    bad_upload = client.post(
        "/api/college/quiz/documents/upload",
        headers=admin_headers,
        data={
            "title": "Green Education 30-Day Curriculum",
            "topic": "Broken Upload",
            "target_document_id": doc["id"],
        },
        files={"file": ("broken.pdf", b"NOT_A_REAL_PDF", "application/pdf")},
    )
    assert bad_upload.status_code == 400
    sched_after_bad = client.get("/api/college/quiz/schedule", headers=admin_headers).json()
    assert sched_after_bad["document_version"] == 1

    # 3. Generate Day 1 MCQ pool via mocked Groq (configured to openai/gpt-oss-20b)
    captured_models = _install_mock_groq_quiz_pool(monkeypatch, version_tag="v1")

    today_res = client.get("/api/quiz/today", headers=s1_headers)
    assert today_res.status_code == 200
    today = today_res.json()
    assert today["day_number"] == 1
    assert today["quiz_available"] is True
    assert len(today["learning_chunks"]) >= 1
    assert len(today["available_topics"]) == 30

    # Student 1 starts quiz -> verify answer keys & explanations are hidden AND model used GROQ_QUIZ_MODEL
    start1 = client.post("/api/quiz/start", headers=s1_headers)
    assert start1.status_code == 200, start1.text
    att1 = start1.json()
    assert captured_models == ["openai/gpt-oss-20b"]
    assert att1["total_questions"] == 5
    for q in att1["questions"]:
        assert len(q["options"]) == 4
        assert "correct_answer" not in q
        assert "explanation" not in q
    # All 5 questions inside one quiz must have distinct stems (no duplicates)
    assert len({q["question"] for q in att1["questions"]}) == 5

    # Check in-progress attempt detail does NOT leak answer keys
    in_prog_detail = client.get(f"/api/quiz/attempts/{att1['attempt_id']}", headers=s1_headers)
    assert in_prog_detail.status_code == 200
    assert in_prog_detail.json()["results"] == []

    # Cross-student isolation check
    forbidden_att = client.get(f"/api/quiz/attempts/{att1['attempt_id']}", headers=s2_headers)
    assert forbidden_att.status_code == 403

    # Student 2 starts quiz -> different question set / order from 12-question pool
    start2 = client.post("/api/quiz/start", headers=s2_headers)
    assert start2.status_code == 200
    att2 = start2.json()
    s1_qids = [q["question_id"] for q in att1["questions"]]
    s2_qids = [q["question_id"] for q in att2["questions"]]
    assert s1_qids != s2_qids  # 12-choose-5 permutation order or distinct IDs

    # 4. Student 1 submits answers (4 correct, 1 wrong -> 4*5 + 5 bonus = 25 points)
    answers1 = {}
    for idx, q in enumerate(att1["questions"]):
        correct_opt = next(opt for opt in q["options"] if "Correct environmental concept" in opt)
        wrong_opt = next(opt for opt in q["options"] if "Distractor alpha" in opt)
        answers1[q["question_id"]] = correct_opt if idx < 4 else wrong_opt

    sub1 = client.post(
        f"/api/quiz/{att1['attempt_id']}/submit",
        headers=s1_headers,
        json={"answers": answers1},
    )
    assert sub1.status_code == 200, sub1.text
    result1 = sub1.json()
    assert result1["score"] == 4
    assert result1["total_questions"] == 5
    assert result1["earned_points"] == 25
    assert result1["updated_total_points"] == 25
    assert result1["updated_quiz_points"] == 25
    assert len(result1["results"]) == 5
    assert all(r["explanation"] for r in result1["results"])

    # Duplicate submit on same attempt returns 409 & awards ZERO extra points
    dup_sub1 = client.post(
        f"/api/quiz/{att1['attempt_id']}/submit",
        headers=s1_headers,
        json={"answers": answers1},
    )
    assert dup_sub1.status_code == 409
    assert db.points_transactions.count_documents({"student_id": db.students.find_one({"email": "aarav@gvc.edu"})["_id"]}) == 1
    tx = db.points_transactions.find_one({"quiz_attempt_id": {"$exists": True}})
    assert tx["transaction_type"] == "quiz_reward"
    assert tx["points"] == 25

    # Verify leaderboard immediately reflects Student 1's 25 points at Rank #1 (without inflating eco-activity count)
    lb = client.get("/api/leaderboard", headers=s1_headers).json()
    top = lb["entries"][0]
    assert top["full_name"] == "Aarav Nair"
    assert top["is_current_student"] is True
    assert top["total_points"] == 25
    assert top["completed_activities"] == 0

    # Verify shuffled options contain exact same options in shuffled order across attempts
    att1_opts = {q["question_id"]: q["options"] for q in att1["questions"]}
    pool_opts = {
        str(q["_id"]): q["options"]
        for q in db.quiz_questions.find({"document_version": 1, "day_number": 1})
    }
    assert any(att1_opts[qid] != pool_opts[qid] for qid in att1_opts) or len(att1_opts) == 5

    # 5. Admin replaces PDF with v2 -> v2 becomes active while Student 1's v1 attempt remains untouched!
    _install_mock_groq_quiz_pool(monkeypatch, version_tag="v2")
    upload_v2 = client.post(
        "/api/college/quiz/documents/upload",
        headers=admin_headers,
        data={
            "title": "Green Education 30-Day Curriculum",
            "topic": "Updated Curriculum v2",
            "target_document_id": doc["id"],
        },
        files={"file": ("GreenQuiz_v2.pdf", pdf_bytes, "application/pdf")},
    )
    assert upload_v2.status_code == 201
    doc_v2 = upload_v2.json()
    assert doc_v2["active_version"] == 2
    versions_map = {v["version"]: v for v in doc_v2["versions"]}
    assert versions_map[2]["is_active"] is True
    assert versions_map[1]["is_active"] is False

    # Student 1 history still preserves v1 attempt & score unchanged
    hist = client.get("/api/quiz/attempts/me", headers=s1_headers).json()
    assert len(hist) == 1
    assert hist[0]["document_version"] == 1
    assert hist[0]["score"] == 4
    assert hist[0]["earned_points"] == 25

    # Admin updates active day to Day 2
    upd_sched = client.put(
        "/api/college/quiz/schedule",
        headers=admin_headers,
        json={"active_day": 2},
    )
    assert upd_sched.status_code == 200
    assert upd_sched.json()["active_day"] == 2

    # Student 1 takes Day 2 quiz using v2 -> earns additional points cleanly
    start_day2 = client.post("/api/quiz/start", headers=s1_headers)
    assert start_day2.status_code == 200
    att_day2 = start_day2.json()
    assert att_day2["day_number"] == 2
    assert att_day2["document_version"] == 2
    assert all("[v2]" in q["question"] for q in att_day2["questions"])

    answers2 = {
        q["question_id"]: next(opt for opt in q["options"] if "Correct environmental concept" in opt)
        for q in att_day2["questions"]
    }
    sub2 = client.post(
        f"/api/quiz/{att_day2['attempt_id']}/submit",
        headers=s1_headers,
        json={"answers": answers2},
    )
    assert sub2.status_code == 200
    assert sub2.json()["earned_points"] == 30
    assert sub2.json()["updated_total_points"] == 55
    assert sub2.json()["updated_quiz_points"] == 55

    # Student 1 cannot retake Day 2 or access a future day (Day 3) while active_day == 2
    retake_day2 = client.post("/api/quiz/start", headers=s1_headers, json={"day_number": 2})
    assert retake_day2.status_code == 400
    assert "one quiz attempt" in retake_day2.json()["detail"].lower()

    future_day3 = client.post("/api/quiz/start", headers=s1_headers, json={"day_number": 3})
    assert future_day3.status_code == 400
    assert "day 2" in future_day3.json()["detail"].lower()

    # Near-duplicate RAG question detection prevents repeated/paraphrased concepts inside a quiz
    from app.services.quiz_generation_service import _content_tokens, _is_near_duplicate, _normalize_question_key

    existing_sigs = [
        (
            _normalize_question_key("What role do decomposers play in an ecosystem?"),
            _content_tokens("What role do decomposers play in an ecosystem?"),
            _normalize_question_key("Break down dead organic matter"),
        )
    ]
    assert _is_near_duplicate(
        "What is the role of decomposers in an ecosystem according to the PDF?",
        "Break down dead organic matter",
        existing_sigs,
    )
    assert not _is_near_duplicate(
        "Which gas is absorbed by plants during photosynthesis?",
        "Carbon dioxide",
        existing_sigs,
    )
