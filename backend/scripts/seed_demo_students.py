"""Seed script to create an initial College Admin account, campus geofence, and 10 demo students.

Usage (from backend/):
    .\\venv\\Scripts\\python.exe -m scripts.seed_demo_students
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database.mongodb import mongo_manager  # noqa: E402
from app.database.seed import seed_reference_data  # noqa: E402
from app.services.badge_service import sync_student_badges  # noqa: E402
from app.utils.security import hash_password  # noqa: E402

DEFAULT_COLLEGE = {
    "college_name": "Green Valley Engineering College",
    "college_code": "GVEC-001",
    "college_email": "info@greenvalley.edu",
    "admin_name": "Dr. Kavita Menon",
    "admin_email": "admin@greenvalley.edu",
    "address": "MG Road Eco Campus, Bengaluru",
    "city": "Bengaluru",
    "state": "Karnataka",
    "latitude": 12.9716,
    "longitude": 77.5946,
    "allowed_radius_meters": 300.0,
}

DEMO_STUDENTS = [
    {"full_name": "Aarav Sharma (Demo)", "student_id": "DEMO-ECO-001", "email": "aarav.demo@greenedu.example", "department_or_class": "Environmental Engineering", "year_or_class": "3rd Year", "total_points": 1080, "completed_activities": 14},
    {"full_name": "Meera Nair (Demo)", "student_id": "DEMO-ECO-002", "email": "meera.demo@greenedu.example", "department_or_class": "Botany", "year_or_class": "2nd Year", "total_points": 845, "completed_activities": 11},
    {"full_name": "Rohan Deshmukh (Demo)", "student_id": "DEMO-ECO-003", "email": "rohan.demo@greenedu.example", "department_or_class": "Civil Engineering", "year_or_class": "3rd Year", "total_points": 690, "completed_activities": 9},
    {"full_name": "Ananya Iyer (Demo)", "student_id": "DEMO-ECO-004", "email": "ananya.demo@greenedu.example", "department_or_class": "Computer Science", "year_or_class": "4th Year", "total_points": 560, "completed_activities": 8},
    {"full_name": "Kabir Verma (Demo)", "student_id": "DEMO-ECO-005", "email": "kabir.demo@greenedu.example", "department_or_class": "Eco Club", "year_or_class": "2nd Year", "total_points": 475, "completed_activities": 7},
    {"full_name": "Priya Patel (Demo)", "student_id": "DEMO-ECO-006", "email": "priya.demo@greenedu.example", "department_or_class": "Life Sciences", "year_or_class": "1st Year", "total_points": 410, "completed_activities": 6},
    {"full_name": "Siddharth Rao (Demo)", "student_id": "DEMO-ECO-007", "email": "siddharth.demo@greenedu.example", "department_or_class": "Mechanical Engineering", "year_or_class": "2nd Year", "total_points": 325, "completed_activities": 5},
    {"full_name": "Neha Kulkarni (Demo)", "student_id": "DEMO-ECO-008", "email": "neha.demo@greenedu.example", "department_or_class": "Environmental Science", "year_or_class": "2nd Year", "total_points": 260, "completed_activities": 4},
    {"full_name": "Vikram Singh (Demo)", "student_id": "DEMO-ECO-009", "email": "vikram.demo@greenedu.example", "department_or_class": "Biotechnology", "year_or_class": "3rd Year", "total_points": 175, "completed_activities": 3},
    {"full_name": "Diya Chatterjee (Demo)", "student_id": "DEMO-ECO-010", "email": "diya.demo@greenedu.example", "department_or_class": "Geography", "year_or_class": "1st Year", "total_points": 100, "completed_activities": 1},
]


def main() -> None:
    if not mongo_manager.connect() or mongo_manager.db is None:
        print(f"ERROR: {mongo_manager.connection_error}")
        sys.exit(1)

    db = mongo_manager.db
    seed_reference_data(db)
    now = datetime.now(timezone.utc)

    # 1. Upsert initial college admin
    college = db.colleges.find_one({"college_code": DEFAULT_COLLEGE["college_code"]})
    if not college:
        res = db.colleges.insert_one(
            {
                **DEFAULT_COLLEGE,
                "password_hash": hash_password("CollegeAdmin@123"),
                "created_at": now,
                "updated_at": now,
            }
        )
        college = db.colleges.find_one({"_id": res.inserted_id})
        print(f"Created initial College Admin: {DEFAULT_COLLEGE['admin_email']}")
    else:
        print(f"Existing College Admin retained: {college['admin_email']}")

    college_id = college["_id"]

    # 2. Create/link 10 clearly tagged demo students to this college
    demo_pw_hash = hash_password("DemoStudent@123")
    created_count = 0
    for idx, item in enumerate(DEMO_STUDENTS):
        existing = db.students.find_one({"email": item["email"]})
        if existing:
            db.students.update_one(
                {"_id": existing["_id"]},
                {"$set": {"college_id": college_id, "institution_name": college["college_name"], "is_active": True}},
            )
            sync_student_badges(db, existing["_id"])
            continue

        doc = {
            "full_name": item["full_name"],
            "student_id": item["student_id"],
            "email": item["email"],
            "password_hash": demo_pw_hash,
            "college_id": college_id,
            "institution_name": college["college_name"],
            "institution_type": "College",
            "department_or_class": item["department_or_class"],
            "year_or_class": item["year_or_class"],
            "city": college["city"],
            "state": college["state"],
            "avatar_url": "",
            "total_points": item["total_points"],
            "completed_activities": item["completed_activities"],
            "is_active": True,
            "is_demo": True,
            "created_at": now - timedelta(days=30 - idx),
            "updated_at": now,
        }
        result = db.students.insert_one(doc)
        sync_student_badges(db, result.inserted_id)
        created_count += 1

    # Link any legacy students without college_id to the default college for clean consistency
    db.students.update_many(
        {"college_id": {"$exists": False}},
        {"$set": {"college_id": college_id, "institution_name": college["college_name"], "is_active": True}},
    )

    print(f"Seed complete. Created {created_count} new demo students under '{college['college_name']}'.")
    mongo_manager.close()


if __name__ == "__main__":
    main()
