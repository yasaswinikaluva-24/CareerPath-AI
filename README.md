
<div align="center">
  <img src="assets/logo_dark.png" alt="CareerPath AI Logo" width="96" />
  <h1>CareerPath AI</h1>
  <p><strong>An Integrated AI-Powered Career Discovery, Skill Gap, Roadmap &amp; Readiness Platform</strong></p>
</div>

---

## 🚀 Live Application

**CareerPath AI is deployed and available online.**

🌐 **Live App:** https://careerpath-ai-nkq5.onrender.com

---

## 1. Project Overview

**CareerPath AI** is a full-stack **Streamlit** web application designed to guide students, job seekers, and competitive-exam aspirants through a unified, end-to-end career development workflow. Combining a multi-vector career recommendation engine, SQLite progress tracking, interactive Plotly visualizations, PDF resume parsing, voice-enabled AI coaching, and **OpenRouter (`google/gemini-2.5-flash-lite`)** intelligence, the platform turns fragmented career planning into a measurable, trackable journey.

---

## 2. Problem Statement

Students and early-career professionals often face a fragmented career-planning experience:

- **Generic career advice** that ignores individual technical skills, cognitive traits, and work-style preferences.
- **No clear bridge between goals and action**, leaving learners unsure which skills they are missing or in what order to learn them.
- **Disconnected evaluation tools** where resume feedback, mock interviews, and learning progress live in separate places with no unified measure of job readiness.
- **Lack of persistent progress tracking**, making it hard to measure real readiness before applying for internships or full-time roles.

---

## 3. Solution

**CareerPath AI** unifies the entire career development lifecycle inside a single glassmorphic workspace centered around a **Pinned Target Career** and a transparent **Career Readiness Index (0–100)**:

1. **Discover & Calibrate:** Assess logic, creativity, communication, skills, and work preferences across **28 career tracks** (21 tech/product/business roles and 7 government/competitive/professional tracks).
2. **Pin a Target Career:** Allow the user to explicitly select and confirm a primary career goal so every relevant tool—Skill Gap, Roadmap, Resume Analyzer, Mock Interview, AI Chat, and PDF Dossier—can align to that target.
3. **Audit Skill Gaps:** See exact acquired vs. missing required skills with alias-aware matching.
4. **Execute a Personalized Roadmap:** Generate 30-, 60-, or 90-day structured weekly curricula and check off milestones persisted in SQLite.
5. **Evaluate Readiness & Export:** Run ATS PDF resume audits and 5-question AI mock interviews, monitor real progress via the **5-Stage Career Journey Tracker**, and export a complete **PDF Career Dossier**.

---

## 4. Key Features

- **AI Career Recommendations (`recommendation.py`, `career_engine.py`):** Scores 28 career tracks using 4 equally weighted vectors (Traits 25%, Hard Skills with alias matching 25%, Preference Compatibility 25%, Soft Work Preferences 25%).
- **Career Assessment (`🎯 Assessment`):** Interactive trait sliders (Logic, Creativity, Communication), skill entry, work environment, focus areas, and preference controls paired with a live Plotly radar chart.
- **Pinned Target Career:** Save the target career only after the user explicitly selects and confirms it. The application must not silently assume, automatically select, or automatically pin a career.
- **Career Readiness Index (`0–100`):** Transparent readiness score computed from persisted data:
  - **Profile & Role Alignment:** up to `25` points (`0` until profile is calibrated)
  - **Skill Coverage:** up to `25` points (`acquired_skills / required_skills`)
  - **Roadmap Execution:** up to `25` points (`completed_tasks / total_tasks`, `0` if no roadmap saved)
  - **ATS Resume Audit:** up to `12.5` points (`0` if not audited or score unavailable)
  - **Mock Interview Score:** up to `12.5` points (`0` if not completed or score unavailable)
- **5-Stage Career Journey Tracker:** Visualizes live status (`Done`, `In Progress`, `Pending`) across *1. Career Discovery → 2. Skill Gap Audit → 3. Learning Roadmap → 4. Readiness Evaluation → 5. Action & Dossier* with one-click next-step navigation.
- **Skill Gap Analysis (`🧠 Skill Gap`):** Displays acquired vs. missing skills for any role and lets users mark acquired skills or add custom skills directly to their profile.
- **AI Learning Roadmaps (`📚 Roadmap`):** Generates structured 30/60/90-day JSON roadmaps when requested by the user (weekly Study, Practice, Assignment, and Project tasks, plus a Capstone Project and Revision Plan), tracks checkbox completion in SQLite, and exports to Markdown or JSON. Roadmap generation is user-triggered.
- **Resume ATS Analyzer (`📄 Resume Analyzer`):** Extracts text from uploaded PDFs via `pypdf`, evaluates ATS compatibility (`0–100`), identifies missing keywords and formatting gaps, recommends role-specific projects, and persists audit history in SQLite (`resume_audits`).
- **Mock Interviews (`🎤 Mock Interview`):** Runs a 5-question interview with 4 selectable personas (`Standard Recruiter`, `Strict Tech Lead`, `Friendly HR Recruiter`, `Fast-Paced Startup Founder`), speaks questions aloud via browser Text-to-Speech, computes local verbal filler-word fluency metrics, and parses/persists the evaluated `Overall Score`.
- **Career Comparison (`⚖️ Career Comparison`):** Compares any two careers side-by-side (salary, growth, demand, work style), renders a 3-way Plotly radar chart against user traits, and breaks down unique vs. shared skills.
- **Government & Competitive Exams Hub (`🏛️ Govt & Competitive Exams`):** Covers 6 major exam tracks (**UPSC CSE**, **SSC CGL**, **Bank PO & RBI Grade B**, **UGC NET / CTET**, **NDA / CDS / AFCAT**, and **ICAI CA**) with exam stages, syllabus highlights, 12-month phased roadmaps, official portals, and AI subjective answer grading.
- **Jobs & Internships (`💼 Jobs & Internships`):** Fetches AI-curated internship and full-time listings in INR (with built-in fallback listings), filterable by opportunity type and workplace mode, with direct links to Internshala, Unstop, LinkedIn, and Indeed.
- **AI Career Chat (`💬 AI Career Chat` & Dashboard Widget):** Stateful multi-turn chat stored in SQLite (`chat_history`), aware of the user's traits, skills, and target career, with custom Web Speech API voice dictation (`voice_component/index.html`) and browser TTS playback.
- **PDF Career Dossier (`report_generator.py`):** Generates a dark-themed multi-page PDF via `fpdf2` populated with the user's actual traits, target track, Career Readiness Index, skill gap, saved roadmap progress, recommended courses, and persisted ATS/interview scores.
- **User Dashboard & Progress Tracking (`🏠 Dashboard`, `👤 Profile & Settings`):** Displays 5 real-time KPI cards, Quick Action navigation, Primary Match Circle, top 5 career bars, clickable course links, rotating career quotes, and XP/level progression.

---

## 5. Technology Stack

| Layer | Technology |
| :--- | :--- |
| **Frontend & UI** | Streamlit (`wide` layout), Custom Glassmorphism CSS (`styles.py`), HTML/JS Web Speech Component |
| **Backend & Language** | Python 3.x |
| **LLM & AI API** | OpenAI Python SDK configured for **OpenRouter** (`google/gemini-2.5-flash-lite`) |
| **Database** | SQLite (`career_data.db` — local relational database; deployment persistence depends on hosting storage configuration) |
| **Data & Visualization** | Plotly (`plotly.graph_objects`), Matplotlib, Pandas, NumPy |
| **Document Processing** | `pypdf` (PDF resume extraction), `fpdf2` (PDF dossier generation) |
| **Voice I/O** | Browser `SpeechRecognition` / `webkitSpeechRecognition` (STT) & `window.speechSynthesis` (TTS) |
| **Configuration** | `python-dotenv` (`.env`) |

---

## 6. AI Integration & Model Details

- **Provider & Endpoint:** OpenRouter API (`https://openrouter.ai/api/v1`) accessed through the `openai` Python client in [ai_chat.py](ai_chat.py) and configured in [config.py](config.py).
- **Configured Model:** `google/gemini-2.5-flash-lite`
- **Prompt Management:** All core LLM system and task templates are centralized in [prompts.py](prompts.py):
  - `CHAT_SYSTEM_PROMPT` — Context-aware career mentoring
  - `ROADMAP_PROMPT` — Structured JSON curriculum generation with fallback structure in [roadmap.py](roadmap.py)
  - `RESUME_ANALYZER_PROMPT` — Structured ATS scoring and audit report
  - `MOCK_INTERVIEW_EVAL_PROMPT` — 4-dimension scorecard and constructive feedback
  - `INTERVIEW_PREP_PROMPT` — Technical/HR question preparation template
- **Deterministic Non-AI Scoring:** Career matching (`recommendation.py`), Career Readiness Index calculations, speech filler-word metrics (`interview.py`), and roadmap progress tracking are computed deterministically in Python/SQLite without relying on LLM guesses.

---

## 7. Architecture Overview

```text
┌───────────────────────────────────────────────────────────────────────┐
│                         Streamlit UI (app.py)                         │
│  Auth Gate (auth.py) • Top Search • Sidebar Nav • 10 Feature Pages    │
│  Glassmorphic Theme (styles.py) • Voice Widget (voice_component/)     │
└───────────────────────────────┬───────────────────────────────────────┘
                                │
       ┌────────────────────────┼────────────────────────┐
       ▼                        ▼                        ▼
┌───────────────┐     ┌──────────────────┐    ┌─────────────────────────┐
│ Core Engines  │     │  AI & Evaluators │    │  Outputs & Charts       │
│ • career_     │     │ • ai_chat.py     │    │ • dashboard.py (Plotly/ │
│   engine.py   │     │ • prompts.py     │    │   Matplotlib)           │
│ • recommend-  │     │ • resume_        │    │ • report_generator.py   │
│   ation.py    │     │   analyzer.py    │    │   (FPDF2 PDF Dossier)   │
│ • roadmap.py  │     │ • interview.py   │    │ • utils.py (Courses,    │
│ • govt_exams  │     │   (OpenRouter)   │    │   PDF Parse, Jobs)      │
└───────┬───────┘     └────────┬─────────┘    └────────────┬────────────┘
        └──────────────────────┼───────────────────────────┘
                               ▼
                ┌───────────────────────────┐
                │  SQLite (database.py)     │
                │  users • chat_history     │
                │  career_results           │
                │  mock_interviews          │
                │  resume_audits            │
                └───────────────────────────┘
```

---

## 8. Installation & Execution Instructions

### Prerequisites
- Python 3.10+ installed
- An OpenRouter API key ([openrouter.ai](https://openrouter.ai))

### 1. Clone the Repository

```bash
git clone https://github.com/yasaswinikaluva-24/CareerPath-AI.git
cd CareerPath-AI
```

### 2. Create & Activate a Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**Windows (Command Prompt):**
```cmd
python -m venv venv
.\venv\Scripts\activate.bat
```

**macOS / Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Copy `.env.example` to `.env` in the project root and add your OpenRouter API key:

```env
OPENROUTER_API_KEY=your_openrouter_api_key_here
```

### 5. Run the Application

```bash
streamlit run app.py
```

Open `http://localhost:8501` in your browser, create an account, calibrate your assessment, select and confirm a target career, and track your readiness journey.

---

## 9. Screenshots

Add genuine screenshots captured from the running application in this section. Suggested screenshots:

- Dashboard and Career Journey Tracker
- Career Assessment and recommendation results
- Explicit target-career selection and confirmation
- Skill Gap Analysis
- Personalized Learning Roadmap
- AI Career Chat
- Resume ATS Analyzer and Mock Interview

> *Screenshots are pending capture. No placeholder or illustrative image is presented as an actual application screenshot.*

---

## 10. Project Preview & Demo Video

### Animated Project Preview

A recorded interface preview (`careerpath_demo.webp`, not a full narrated video) is included in the repository:

![CareerPath AI Project Preview](careerpath_demo.webp)

### Demo Video

- **Demo Video Link:** https://youtu.be/xydJrkcxhLg

---

## 11. Database, User Data Isolation & Security

- **Canonical database:** The application uses `career_data.db` as its SQLite database.
- **Data preservation:** Database changes must be non-destructive. Do not drop, wipe, or reset existing user data as part of normal startup or deployment.
- **Safe migrations:** Schema migrations should be safe and idempotent so that running the application repeatedly does not repeatedly alter or erase existing data.
- **New-user initialization:** A newly registered account should start with its own clean profile and should not inherit another user's assessment, target career, roadmap, chat history, resume audits, interview results, or progress.
- **User isolation:** User-specific reads and writes must be scoped to the authenticated user's ID. Account switching must not expose another user's session or records.
- **Career selection:** Do not assume a career, skills, or progress for a user. A target career must be explicitly selected and confirmed by that user; it must not be automatically pinned.
- **Roadmap generation:** Roadmaps should be generated only after an explicit user action. Existing roadmap data should be preserved when creating or updating roadmap versions.
- **Password Hashing:** User credentials in `database.py` use `hashlib.pbkdf2_hmac('sha256', ..., salt, 100000)` with a unique 16-byte random salt per user (`salt$hash`), with automatic upgrade from legacy SHA-256 hashes on login.
- **Secret Isolation:** API keys are loaded via `python-dotenv` in `config.py` for local development. `.env`, actual secret files, database files, uploads, reports, and virtual environments must not be committed.
- **Safe Template:** `.env.example` contains placeholder values only and is safe to commit.
- **Render configuration:** Set `OPENROUTER_API_KEY` as a private environment variable in the Render service dashboard. Never put the real key in the README or source control.
- **SQLite deployment note:** The current deployment uses SQLite. A free Render instance's local filesystem should not be treated as durable storage; data may not survive service replacement, redeploys, or filesystem resets. Use persistent storage or an external database before relying on durable production user records.

---

## 12. Testing & Verification

The project testing results reported during development include:

- `python -m py_compile app.py recommendation.py styles.py` — passed.
- `test_mvp.py` — 6/6 tests passed.
- `test_connected_journey.py` — 7/7 tests passed, including simulated API-connection failure handling.

These are development test results, not a guarantee that every live third-party integration or browser feature has been manually verified. Manual verification should include:

1. Register a new account and confirm that its profile and progress start clean.
2. Create two test accounts (User A and User B) and verify that neither can see or modify the other's records.
3. Complete the user journey: assessment → explicit target-career selection and confirmation → skill-gap review → user-triggered roadmap → readiness evaluation.
4. Verify existing database records remain intact after application startup and migration.
5. Test account switching, navigation, AI responses, PDF resume upload, dossier generation, and mock-interview evaluation.
6. Verify the deployed application after a Render restart or redeploy, keeping the SQLite persistence limitation in mind.

Do not describe a manual test as passed unless it has actually been performed.

---

## 13. Project Directory Structure

```text
career/
├── assets/
│   ├── logo_dark.png           # App icon and auth/sidebar branding
│   └── logo_transparent.png    # Transparent brand logo
├── voice_component/
│   └── index.html              # Browser Web Speech API dictation component
├── .env.example                # Environment variable template
├── .gitignore                  # Excludes .env, *.db, venv/, __pycache__/
├── README.md                   # Project documentation
├── requirements.txt            # Python dependencies
├── app.py                      # Main Streamlit application & page routing
├── auth.py                     # Sign In, Create Account & Password Recovery UI
├── config.py                   # Environment & directory configuration
├── database.py                 # SQLite schema, migrations & persistence helpers
├── career_engine.py            # 28-career catalog & baseline matcher
├── recommendation.py           # 4-vector matcher, target pinning & Readiness Index
├── roadmap.py                  # 30/60/90-day JSON roadmap & progress tracker
├── ai_chat.py                  # OpenRouter client & AI feature wrappers
├── prompts.py                  # Centralized LLM prompt templates
├── resume_analyzer.py          # PDF resume ATS scoring & evaluation
├── interview.py                # Mock interview flow, score parser & speech metrics
├── govt_exams.py               # 6 competitive exam blueprints & AI evaluator
├── dashboard.py                # Plotly & Matplotlib chart generators
├── report_generator.py         # FPDF2 Career Dossier PDF builder
├── utils.py                    # Course catalog, PDF extraction, quotes & job listings
└── careerpath_demo.webp        # Animated UI preview
```
