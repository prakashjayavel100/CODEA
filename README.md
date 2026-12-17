# Green Education Platform — GPS-Based Environmental Activity Verification

A complete full-stack web application designed for schools and colleges where students perform real-world environmental activities, capture Before & After photographs via an in-app **GPS Camera**, validate location against their **college's 300m geofence**, receive automated evaluation from **Groq Qwen Vision (`qwen/qwen3.8-27b`)**, and earn verified points, badges, and live leaderboard rankings without manual admin approval.

---

## Core Architecture

- **Frontend**: React.js + Vite + Tailwind CSS + React Router + Axios + Lucide React + Leaflet.js (OpenStreetMap)
- **Backend**: Python + FastAPI + Pydantic + PyMongo
- **Database**: MongoDB Atlas (`colleges`, `students`, `activities`, `submissions`, `badges`, `student_badges`, `points_transactions`)
- **AI Vision**: Groq API (`qwen/qwen3.8-27b`)

---

## Project Structure

```
green-education-platform/
├── frontend/
│   ├── public/images/
│   ├── src/
│   │   ├── components/
│   │   │   ├── camera/GpsCameraCapture.jsx
│   │   │   ├── common/
│   │   │   ├── layout/
│   │   │   └── maps/CollegeMap.jsx
│   │   ├── context/AuthContext.jsx
│   │   ├── pages/
│   │   │   ├── StudentLogin.jsx
│   │   │   ├── CollegeLogin.jsx
│   │   │   ├── StudentDashboard.jsx
│   │   │   ├── CollegeDashboard.jsx
│   │   │   ├── ManageStudents.jsx
│   │   │   ├── CollegeSubmissions.jsx
│   │   │   ├── CollegeLocation.jsx
│   │   │   ├── CollegeProfile.jsx
│   │   │   ├── EcoActivities.jsx
│   │   │   ├── SubmitActivity.jsx
│   │   │   ├── Leaderboard.jsx
│   │   │   ├── History.jsx
│   │   │   ├── Badges.jsx
│   │   │   └── Profile.jsx
│   │   ├── services/api.js
│   │   ├── utils/geo.js
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── package.json
│   └── .env.example
├── backend/
│   ├── app/
│   │   ├── database/
│   │   ├── routes/
│   │   ├── schemas/
│   │   ├── services/
│   │   │   ├── auth_service.py
│   │   │   ├── college_service.py
│   │   │   ├── gps_service.py
│   │   │   ├── ai_verification_service.py
│   │   │   ├── points_service.py
│   │   │   ├── badge_service.py
│   │   │   ├── leaderboard_service.py
│   │   │   ├── history_service.py
│   │   │   └── submission_service.py
│   │   ├── utils/
│   │   ├── config.py
│   │   └── main.py
│   ├── scripts/seed_demo_students.py
│   ├── tests/test_api.py
│   ├── requirements.txt
│   └── .env.example
├── .gitignore
└── README.md
```

---

## Environment Variables

### Backend (`backend/.env`)

```env
MONGODB_URL=YOUR_MONGODB_ATLAS_CONNECTION_STRING
DATABASE_NAME=green_education
JWT_SECRET_KEY=YOUR_SECRET_KEY
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
GROQ_API_KEY=YOUR_GROQ_API_KEY
GROQ_MODEL=qwen/qwen3.8-27b
DEFAULT_GEOFENCE_RADIUS_METERS=300
SAME_LOCATION_MAX_DISTANCE_METERS=50
MAX_GPS_ACCURACY_METERS=50
MIN_CLEANING_SCORE=60
FRONTEND_URL=http://localhost:5173
```

### Frontend (`frontend/.env`)

```env
VITE_API_BASE_URL=http://localhost:8000
```

---

## Installation & Execution (Windows PowerShell)

### 1. Backend

```powershell
cd d:\Prakash_Project\CODEA\green-education-platform\backend
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m scripts.seed_demo_students
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 2. Frontend

```powershell
cd d:\Prakash_Project\CODEA\green-education-platform\frontend
npm install
npm run dev
```

### URLs

- **Frontend**: `http://localhost:5173`
- **College Admin Login**: `http://localhost:5173/college/login`
- **Backend API**: `http://localhost:8000`
- **Swagger Docs**: `http://localhost:8000/docs`

---

## Running Backend Tests

```powershell
cd d:\Prakash_Project\CODEA\green-education-platform\backend
.\venv\Scripts\python.exe -m pytest tests -v
```
