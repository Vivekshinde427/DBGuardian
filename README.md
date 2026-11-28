# DBGuardian
## Enterprise Database Monitoring & Application Maintenance System

A local, educational enterprise-style platform for monitoring PostgreSQL, running controlled SQL operations, investigating query performance, tracking incidents, monitoring scheduled jobs, and verifying database backups.

---

## 🏗️ Architecture

```
frontend/     React + TypeScript + Vite + Tailwind CSS + Recharts
backend/      Python + FastAPI + SQLAlchemy + Alembic + APScheduler
database/     PostgreSQL (app DB + lab/sandbox DB)
docker/       Docker Compose orchestration
```

## 🚀 Quick Start

### Prerequisites
- Python 3.12+ and pip
- Node.js 18+ and npm
- PostgreSQL 14+ (or Docker + Docker Compose)

### 1. Environment Setup
```bash
cp .env.example .env
# Edit .env and fill in real passwords
```

### 2. Database Setup
With Docker:
```bash
docker-compose up -d postgres
```

Without Docker — create the databases manually:
```sql
-- Connect as postgres superuser
CREATE USER dbguardian_user WITH PASSWORD 'your_password';
CREATE DATABASE dbguardian_app OWNER dbguardian_user;
CREATE DATABASE dbguardian_lab;
CREATE USER dbguardian_lab_readonly WITH PASSWORD 'your_lab_password';
GRANT CONNECT ON DATABASE dbguardian_lab TO dbguardian_lab_readonly;
```

### 3. Backend
```bash
cd backend
pip install -r requirements.txt
# Run migrations
python -m alembic upgrade head
# Start server
uvicorn app.main:app --reload
```

### 4. Frontend
```bash
cd frontend
npm install
npm run dev
```

Frontend runs at http://localhost:5173  
Backend API at http://localhost:8000  
API docs at http://localhost:8000/api/docs

---

## 🧪 Running Tests

```bash
cd backend
python -m pytest tests/ -v
```

---

## 📁 Project Structure

```
backend/app/
  main.py          FastAPI application entry
  core/            Settings, security (JWT + bcrypt)
  db/              SQLAlchemy session, declarative base
  models/          User, DatabaseInstance, HealthCheck
  schemas/         Pydantic request/response models
  api/v1/          Routers and endpoint handlers
  services/        Business logic (health checks)

frontend/src/
  App.tsx          React Router setup
  pages/           LoginPage, DashboardPage
  components/      Layout (sidebar navigation)
  features/auth/   AuthContext (JWT), ProtectedRoute
  services/        Typed API client (axios)
```

---

## 🔒 Security Notes

- Database credentials are stored in `.env` only — never committed
- SQL Workbench (Phase 3) is read-only by default, restricted to lab DB
- All DB connections are made server-side only
- Passwords are hashed with bcrypt
- JWT tokens expire after 60 minutes (configurable)
- Role-based access: Admin, Operator, Viewer

---

## 📋 Implementation Status

| Phase | Module | Status |
|-------|--------|--------|
| 0 | Workspace audit & structure | ✅ Complete |
| 1 | Foundation (FastAPI + React + DB + Alembic) | ✅ Complete |
| 2 | Data model & monitoring | 🚧 Next |
| 3 | SQL Workbench | ⬜ Pending |
| 4 | Performance Analyzer | ⬜ Pending |
| 5 | Incidents & Log Analysis | ⬜ Pending |
| 6 | Scheduled Jobs | ⬜ Pending |
| 7 | Backup & Recovery | ⬜ Pending |
| 8 | Hardening & Delivery | ⬜ Pending |

---

## ⚠️ Limitations (by design)

- This is a **local educational system** — not for production use
- SQL Workbench only runs SELECT statements against a disposable lab database
- Backup/restore targets only the lab database, not the application database
- Sample data is clearly labeled as demo/test data

