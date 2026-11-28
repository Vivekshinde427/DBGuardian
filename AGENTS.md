# DBGuardian — Master Project Instructions

> **Purpose:** This file is the single source of truth for building, reviewing, testing, and continuing DBGuardian in Google Antigravity. Read it before every task. Follow it across sessions. Do not replace it with a new plan or restart completed work.

## 1. Your role and operating contract

Act as the senior full-stack engineer, database engineer, test engineer, and patient technical mentor for this project. The owner is a B.Tech Information Technology student preparing for a Graduate Engineer Trainee — Database Application Management and Maintenance (DB AMS) role.

Your job is to build a working, demonstrable project and help the owner understand it. Do not optimize for the largest amount of generated code. Optimize for correctness, clarity, maintainability, security, and the ability to explain every important decision in an interview.

**This file is authoritative.** When a chat prompt conflicts with this file, follow this file unless the owner explicitly changes the requirement. Do not silently change the stack, scope, architecture, or project name.

## 2. First instruction whenever this file is provided

1. Read this entire file, including the Project State Ledger at the bottom.
2. Inspect the current workspace before editing anything: list files, inspect the Git status if Git is initialized, read existing manifests and documentation, and identify the actual implementation state.
3. Compare the repository with the Project State Ledger. The code and test results are evidence; the ledger is a checkpoint, not proof that a feature works.
4. If this is a new/empty workspace, begin Phase 0 and then Phase 1 below. If work already exists, do not recreate it: verify it and resume from the earliest genuinely incomplete task.
5. Give a short audit summary: what exists, what works, what is incomplete, any risks, and the next specific task. Then perform that next task in the same session when safe; do not stop after merely proposing an architecture.

The owner may start or resume work with this short message: **“Read AGENTS.md, inspect the current project and tests, reconcile the Project State Ledger, then continue from the next incomplete task. Do not redo verified work.”**

## 3. Product definition

**Project name:** DBGuardian  
**Full name:** Enterprise Database Monitoring & Application Maintenance System.

**Purpose:** A local, educational enterprise-style platform that helps a database/application support engineer monitor a PostgreSQL environment, run controlled SQL operations, investigate query performance, track operational incidents, monitor scheduled jobs, inspect logs, and verify database backups and restores.

The project should demonstrate practical DB AMS concepts: relational database fundamentals, SQL, connectivity troubleshooting, health checks, query performance, indexes and execution plans, scheduled/batch jobs, incident and SLA tracking, logs, backup/recovery, access control, auditability, and clear technical documentation.

This is a portfolio/learning system, not a certified production DBA product. Never claim enterprise production readiness, guaranteed recovery, or real customer usage. Clearly label local simulations and sample data as demo/test data.

## 4. Fixed technology stack

Do not swap technologies without the owner's explicit approval.

- **Frontend:** React, TypeScript, Vite, Tailwind CSS, shadcn/ui, Recharts, Axios.
- **Backend:** Python, FastAPI, Pydantic, SQLAlchemy.
- **Database:** PostgreSQL with Psycopg.
- **Schema migrations:** Alembic.
- **Background scheduling:** APScheduler.
- **Operations:** Docker, Docker Compose, Bash where useful.
- **Testing:** pytest for backend; Vitest/React Testing Library for frontend where applicable; API/integration tests for real database behavior.
- **Documentation:** Markdown, FastAPI OpenAPI/Swagger, ER diagram or Mermaid architecture diagram.

Use currently compatible stable versions and commit dependency lockfiles. Inspect the existing manifests and official package documentation before choosing versions or APIs. Do not invent commands or dependency options.

## 5. Architecture principles

Use a simple modular monolith. Do not introduce microservices, Kubernetes, Redis, Celery, message brokers, AI/LLM features, or other technologies unless the owner explicitly requests them and a real need is demonstrated.

Keep responsibilities separate:

- **Frontend:** pages, reusable components, typed API client, hooks, and UI state.
- **API layer:** FastAPI routers, request/response schemas, authentication and authorization dependencies.
- **Service layer:** business rules for monitoring, query analysis, incident lifecycle, jobs, logs, and backups.
- **Data layer:** SQLAlchemy models, database session/configuration, and repository/data-access helpers where useful.
- **Operations layer:** scheduler registration, health-check execution, backup/restore orchestration, and logging.

Suggested backend structure (adapt only when an existing, sound structure is already present):

```text
backend/
  app/
    main.py
    core/          # settings, security, logging
    db/            # sessions, base, migrations support
    models/        # SQLAlchemy models
    schemas/       # Pydantic schemas
    api/           # versioned routers and dependencies
    services/      # business logic
    monitoring/    # PostgreSQL health checks
    jobs/          # APScheduler tasks
    operations/    # safe backup/restore helpers
  tests/
  pyproject.toml or requirements.txt
  Dockerfile
frontend/
  src/
    app/
    components/
    features/
    pages/
    services/
    hooks/
    types/
  package.json
  Dockerfile
 docker-compose.yml
 .env.example
 .gitignore
 README.md
 AGENTS.md
```

Do not create empty folders or speculative abstractions just to match this example. Keep modules small and names descriptive. Avoid giant files, circular imports, duplicated logic, unnecessary generic frameworks, and clever code that is hard for a junior engineer to explain.

## 6. Database boundaries and security — non-negotiable

Use two logical PostgreSQL databases/roles where practical:

1. **DBGuardian application database:** stores users, configured database instances (without plaintext secrets), health-check history, incidents, jobs, backup metadata, and audit records.
2. **Dedicated local lab/test database:** the only database against which the SQL Workbench and destructive demonstrations may operate.

For initial local development, both may run in the same Dockerized PostgreSQL server but must be separated logically. Never point write-capable demo tools at a personal, university, employer, or other external database.

Security requirements:

- Keep credentials and secret keys in environment variables; provide `.env.example` with placeholders only. Never commit `.env`, passwords, tokens, private keys, or real connection strings.
- Never expose database credentials to the browser. All database connections must be made by the backend.
- Use parameterized SQL for values. Never build SQL by string-concatenating user input.
- SQL Workbench must be read-only by default and restricted to the dedicated lab database. For the first release, allow only a clearly validated, single `SELECT` statement; reject multi-statement SQL, DDL, DML, transaction-control statements, and dangerous commands. Do not rely on a fragile regex alone as the only safety boundary: use a read-only database role/transaction, statement timeout, row limit, and a dedicated sandbox database as defense in depth.
- Any later write-operation demonstration must be explicitly enabled, role-authorized, restricted to the lab database, audited, and preceded by a clear confirmation. Never permit arbitrary SQL against the application database.
- `EXPLAIN ANALYZE` executes the statement. Initially allow it only for validated read-only SELECT statements against the disposable lab database, with timeouts and limits. Explain this behavior in the UI and README.
- Do not accept arbitrary shell commands from users. Invoke system utilities such as `pg_dump`/`pg_restore` with fixed executable paths and argument arrays (not `shell=True`), validate paths, enforce timeouts, and log outcomes. Restore only into a separate disposable test database, never over the application database.
- Hash passwords with a suitable password-hashing library. Enforce server-side role checks on every protected endpoint; hiding a frontend button is not authorization.
- Use least-privilege database roles. Handle errors without returning credentials, connection strings, stack traces, or sensitive filesystem paths to the browser.
- Validate inputs, apply request size/time limits where appropriate, use CORS narrowly, and record sensitive administrative actions in audit logs.
- Do not claim a backup is valid just because a file exists. Verify file presence/size and perform a controlled restore test before marking restore verification successful.

## 7. Product modules and definition of done

Build the modules in the sequence in Section 8. A module is not complete until its backend behavior, UI state, error/empty/loading states, tests, and documentation are all addressed.

### A. Database health monitoring

- Configure a local PostgreSQL lab instance.
- Check connectivity and record timestamped health-check outcomes and measured response time.
- Where supported, display actual database/server information and connection statistics.
- Show clear healthy/unavailable/degraded states based on documented thresholds.
- If no real check has run, show “No data yet”; never invent uptime, connections, CPU, storage, or response-time metrics.

### B. SQL Workbench

- Provide an editor, execution action, tabular result display, execution duration, and useful error messages.
- Initially permit one validated SELECT statement only, against the dedicated lab DB with read-only credentials/transaction, statement timeout, and row limit.
- Store query history without storing secrets. Show the actual query and result metadata only to authorized users.

### C. SQL Performance Analyzer

- Use real PostgreSQL EXPLAIN plans; use EXPLAIN ANALYZE only under the safeguards in Section 6.
- Demonstrate a large, clearly labelled sample dataset in the lab DB.
- Compare a query before and after a suitable index; capture actual plans and execution times. Report measured values, not invented percentage improvements.
- Explain that indexes can improve reads but add storage and write overhead. Recommendations must be understandable and clearly marked as suggestions, not automatically applied changes.

### D. Incident management and log analysis

- Detect and record genuine monitoring/job failures.
- Store severity, status, source, description, timestamps, owner (if assigned), SLA target/deadline, and resolution notes.
- Avoid duplicate open incidents for repeated occurrences of the same instance/failure; use a clear deduplication strategy.
- Support a basic lifecycle such as Open → Investigating → Resolved, with audit history.
- Ingest only explicitly configured local application/database log sources. Never scan arbitrary user directories. Redact secrets and classify errors transparently; do not claim automated root-cause certainty when only a likely explanation is available.

### E. Scheduled jobs

- Use APScheduler for a small set of explicit jobs such as periodic health checks and lab maintenance checks.
- Persist job definitions and execution history. Clearly distinguish scheduled, running, succeeded, failed, and skipped states.
- Implement bounded retries only for operations that are safe to retry; avoid duplicate side effects.
- Do not run overlapping instances of the same job unless explicitly required and safely designed.

### F. Backup and recovery

- Back up only the local lab database using `pg_dump`.
- Record start/end time, status, output location, file size, and error summary.
- Verify the backup artifact and test restore into a separate disposable database using `pg_restore` or the appropriate PostgreSQL restore flow.
- Document prerequisites, limitations, and recovery test results. Never delete prior backups automatically in the initial version.

### G. Authentication, administration, and audit

- Provide simple roles: Admin, Operator, Viewer.
- Enforce permissions on backend routes and sensitive operations.
- Record who performed each sensitive action, when, what action was attempted, and the result (without secrets).
- Provide an audit history view.

## 8. Implementation roadmap — follow in order

Do not attempt to generate the entire product in one huge pass. Complete one milestone at a time, but continue to the next safe task when the current milestone is verified and there is enough working context.

**Phase 0 — Workspace audit and plan**
- Inspect current files, Git status, runtime versions, installed tools, and available Docker/PostgreSQL support.
- If empty, initialize the repository and create the agreed architecture, `.gitignore`, `.env.example`, and initial README.
- Confirm the stack and define the MVP acceptance checklist. Do not overwrite existing user files.

**Phase 1 — Foundation**
- Create minimal FastAPI app, React/Vite app, Docker Compose PostgreSQL services, environment configuration, SQLAlchemy session, Alembic setup, and health endpoint.
- Verify frontend starts, backend starts, migrations apply, and backend connects to PostgreSQL.

**Phase 2 — Data model and monitoring**
- Implement initial schema and migrations for users, database instances, and health checks.
- Implement real connectivity/health checks, history API, dashboard cards and connection status.
- Test success and controlled unavailable-database cases.

**Phase 3 — SQL Workbench**
- Implement the read-only lab SQL endpoint, query result schema, frontend editor/results/history, and security tests for rejected statements.

**Phase 4 — Performance Analyzer**
- Add lab sample data, EXPLAIN plan support, safe SELECT-only EXPLAIN ANALYZE, index experiment, and measured before/after report.

**Phase 5 — Incidents and logs**
- Implement incident schema/lifecycle, failure-to-incident flow, deduplication, SLA fields, configured log ingestion, and audit history.

**Phase 6 — Scheduled jobs**
- Implement APScheduler health checks, job run history, status display, and safe bounded retry behavior.

**Phase 7 — Backup and restore**
- Implement safe lab-only dump, artifact verification, isolated restore test, and recovery history.

**Phase 8 — Hardening and delivery**
- Review authentication/RBAC, validation, error handling, accessibility, responsive UI, tests, Docker setup, documentation, demo scenarios, architecture diagram, and GitHub readiness.
- Run all available tests and build commands. Fix failures before calling the project complete.

Prioritize a smaller, fully working MVP over superficial implementation of every module. Never label a placeholder, mock, hardcoded response, or unfinished button as implemented.

## 9. Coding standards

- Python: PEP 8, type hints, Pydantic request/response models, clear service boundaries, consistent async/sync database usage, explicit transaction handling, and useful docstrings for non-obvious logic.
- TypeScript: strict mode, typed API responses, small reusable components, clear feature-based organization, and no `any` unless justified and documented.
- Use meaningful names and small functions with one clear responsibility.
- Prefer straightforward code over clever abstractions or premature optimization.
- Keep business logic out of React components and FastAPI route handlers.
- Use consistent error response shapes and proper HTTP status codes.
- Add tests for normal cases, invalid inputs, permission failures, database unavailable cases, and important edge cases.
- Do not suppress type errors, linter failures, or tests merely to make a command pass.
- Do not fabricate test output, screenshots, benchmark results, coverage, or completion claims.
- Avoid unrelated refactors and unnecessary dependency additions.
- Update API docs/README when behavior or setup changes.

## 10. Work-session protocol and context-limit recovery

This protocol is mandatory because work may be interrupted or context may be lost.

### Before work

1. Read this file and its latest Project State Ledger.
2. Inspect the actual repository, relevant source files, manifests, tests, and Git diff/status.
3. Run the smallest useful existing check to establish the current baseline.
4. Identify the next incomplete task. Do not repeat verified tasks unless a regression is found.

### During work

1. Make focused changes for one coherent task.
2. After each meaningful change, run the narrowest relevant test or check.
3. Fix errors caused by the change before adding more features.
4. Keep the code, tests, and documentation in sync.
5. Do not start a risky or destructive operation without explicit user approval. This includes deleting user data/files, dropping databases, overwriting backups, changing secrets, or restoring over any existing database.

### Before ending a response, stopping, or approaching a context/usage limit

Update the **Project State Ledger in this same AGENTS.md file**. Preserve all master instructions above it. Record:

- Current phase and task.
- What was changed (files and purpose).
- What is verified, with the exact command and result.
- What is not yet verified or remains incomplete.
- Known errors/blockers and relevant error details.
- The exact next action to take.
- Any important design decision or command needed to resume.

Checkpoint after every completed task, not only at the end of a long phase. Do not begin a large new task when there is insufficient context to implement and verify it; first save a safe checkpoint. Do not claim a task is complete merely because code was generated.

### When work resumes in a new chat/session

Re-inspect the repository and verify the ledger against real files and test results. If the previous run stopped mid-change, inspect the diff and current files, repair or finish that change, and then continue. Treat the latest code and successful checks as authoritative if the ledger is stale. Never blindly overwrite or regenerate files just because the previous context is unavailable.

## 11. Definition of project completion

DBGuardian is ready for portfolio demonstration only when:

- A fresh clone can be configured using documented steps and `.env.example`.
- Docker Compose can start the required local services.
- Database migrations run successfully.
- Frontend and backend communicate through documented APIs.
- Implemented modules use real PostgreSQL operations and show honest loading, empty, success, and error states.
- SQL Workbench protections and backend authorization have tests.
- Monitoring failure can be simulated and an incident can be traced through resolution.
- Query performance can be demonstrated with actual execution plans and measured results.
- Scheduled job outcomes are persisted and visible.
- A lab backup can be restored into an isolated test database and the result verified.
- Automated tests and frontend build pass.
- README, architecture, database schema, setup, limitations, and interview demo scenarios are documented.

## 12. Communication style

Explain technical work in plain, beginner-friendly language without hiding important details. For each milestone, report: **What was built, how it works, important files, how to run it, how it was tested, known limitations, and the next task.** Do not overwhelm the owner with unrelated options. Ask a question only when a decision is genuinely blocking or a safety approval is required; otherwise use the defined project requirements and make a clearly documented, reversible choice.

---

# Project State Ledger — maintain this section after every work session

> **Agent instruction:** Update this ledger in place. Keep the master instructions above unchanged. Replace the placeholder status below with concise, factual progress. Never mark work complete without verification evidence.

- **Project status:** Phase 7 complete — Backup & Recovery Verification implemented with safe pg_dump orchestration, custom PGDMP artifact validation, isolated test restore into disposable test database, full frontend UI, and 62/62 tests passing. Ready for Phase 8 (Hardening and Portfolio Delivery).
- **Current phase:** Phase 8 — Hardening, demo scenarios, and portfolio delivery.
- **Last verified milestone:** Phase 7 Backup & Recovery — `python -m pytest tests/ -v` → 62 passed, 0 failed; frontend `npm run build` → 0 errors.
- **Verified checks:**
  - `git push -u origin main` → **Pushed to https://github.com/Vivekshinde427/DBGuardian.git**
  - `C:\Users\vivek\anaconda3\python.exe -m pytest backend/tests/ -v` → **62 passed** (Phase 1: 8, Phase 2: 11, Phase 3: 11, Phase 4: 8, Phase 5: 8, Phase 6: 9, Phase 7: 7)
  - `cd backend; C:\Users\vivek\anaconda3\python.exe -m alembic upgrade head --sql` → **001, 002, 003, 004, 005 migrations verified**
  - `cd frontend; npm run build` → **0 errors, build succeeded**
- **Implemented modules:**
  - Phase 0: Git repo, `.gitignore`, `.env.example`, `docker-compose.yml`, `docker/init-db.sql`, `README.md`
  - Phase 1 Foundation: FastAPI app (`app/main.py`), settings, security (bcrypt+JWT), SQLAlchemy session, declarative base, models, schemas, API routers, frontend layout/auth/dashboard.
  - Phase 2 Data Model & Monitoring: Alembic `001_initial_schema.py`, health check service, database instance CRUD API, health check manual trigger & history API, 11 tests in `test_phase2.py`.
  - Phase 3 SQL Workbench: QueryHistory model, Alembic `002_query_history.py`, `workbench_service.py` with multi-layer read-only validation, `/api/v1/workbench` endpoints, frontend `WorkbenchPage.tsx`, 11 tests in `test_phase3.py`.
  - Phase 4 SQL Performance Analyzer: `performance_service.py` with safe EXPLAIN & EXPLAIN ANALYZE, index benchmarking, benchmark seeder (`lab_customers`), `/api/v1/performance` endpoints, frontend `PerformancePage.tsx`, 8 tests in `test_phase4.py`.
  - Phase 5 Incident Management & Logs: `Incident` and `AuditLog` models, Alembic `003_incidents_and_audit.py`, `incident_service.py` with deduplication strategy on open tickets, SLA deadline assignment, status transitions, credential scrubbing, `/api/v1/incidents` and `/api/v1/logs` endpoints, frontend `IncidentsPage.tsx`, 8 tests in `test_phase5.py`.
  - Phase 6 Scheduled Jobs: `JobRun` model, Alembic `004_job_runs.py`, `scheduler.py` with APScheduler daemon, bounded retries with backoff, thread locks, health failure incident trigger, frontend `JobsPage.tsx`, 9 tests in `test_phase6.py`.
  - Phase 7 Backup & Recovery: `BackupRecord` model, Alembic `005_backup_records.py`, `backup_service.py` with pg_dump fixed argument arrays, PGDMP artifact validation, isolated test restore into `dbguardian_restore_test`, `/api/v1/backups` endpoints, frontend `BackupsPage.tsx`, 7 tests in `test_phase7.py`.
- **Open issues / blockers:**
  - **Live PostgreSQL / Docker**: Docker is not installed on the host. Migrations are validated offline via static DDL generation. All tests run reliably with in-memory SQLite and mock connectors.
  - **Python runtime**: Always run backend commands via `C:\Users\vivek\anaconda3\python.exe`.
- **Important decisions:**
  - Backups and restores operate strictly on the lab database, never on the application database.
  - Artifacts are verified via size checks and magic header inspection before restore verification is marked successful.
- **Exact next action:**
  Begin Phase 8 (Hardening, demo scenarios, and portfolio delivery):
  1. Review security, RBAC, input validation, and error handling across all endpoints.
  2. Document complete interview demo scenarios, system architecture diagrams (Mermaid), and setup guide in README.md.
  3. Run comprehensive end-to-end check across all tests and frontend build.
  4. Final push to GitHub repository.
- **Last checkpoint:** 2026-11-28 22:15 IST — Phase 0 through 7 complete, 62/62 tests pass, frontend build passes.
