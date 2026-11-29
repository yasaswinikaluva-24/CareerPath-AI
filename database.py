import hashlib
import json
import os
import sqlite3
import config

# Canonical database path anchored to project root (never OneDrive conflict copies)
DB_FILE = os.path.join(config.BASE_DIR, "career_data.db")


def get_connection():
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _column_exists(cursor, table_name, column_name):
    cursor.execute(f"PRAGMA table_info({table_name})")
    return any(row[1] == column_name for row in cursor.fetchall())


def _resolve_user_id(cursor, username):
    if not username:
        return None
    cursor.execute("SELECT user_id FROM users WHERE username = ?", (username,))
    row = cursor.fetchone()
    return row[0] if row else None


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    # Core tables (created non-destructively if absent)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        username TEXT PRIMARY KEY,
        password_hash TEXT NOT NULL,
        name TEXT,
        skills TEXT,
        logic INTEGER DEFAULT 5,
        creativity INTEGER DEFAULT 5,
        communication INTEGER DEFAULT 5,
        preferences TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS chat_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        role TEXT,
        content TEXT,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (username) REFERENCES users(username)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS career_results (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        career_name TEXT,
        match_percentage REAL,
        skills_gap TEXT,
        roadmap TEXT,
        courses TEXT,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (username) REFERENCES users(username)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS mock_interviews (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        career_name TEXT,
        feedback TEXT,
        score REAL,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (username) REFERENCES users(username)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS resume_audits (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        target_career TEXT,
        score REAL,
        feedback TEXT,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (username) REFERENCES users(username)
    )
    """)

    # Idempotent column migrations on existing tables (checked via PRAGMA table_info)
    user_migrations = [
        ("xp", "INTEGER DEFAULT 0"),
        ("badges", "TEXT DEFAULT '[]'"),
        ("is_pro", "INTEGER DEFAULT 0"),
        ("user_id", "INTEGER"),
        ("education_level", "TEXT DEFAULT ''"),
        ("career_goals", "TEXT DEFAULT ''"),
        ("weekly_hours", "INTEGER"),
        ("learning_style", "TEXT DEFAULT ''"),
        ("journey_started", "INTEGER DEFAULT 0"),
    ]
    for col, col_def in user_migrations:
        if not _column_exists(cursor, "users", col):
            cursor.execute(f"ALTER TABLE users ADD COLUMN {col} {col_def}")

    if not _column_exists(cursor, "career_results", "roadmap_progress"):
        cursor.execute("ALTER TABLE career_results ADD COLUMN roadmap_progress TEXT DEFAULT '[]'")

    for tbl in ("chat_history", "career_results", "mock_interviews", "resume_audits"):
        if not _column_exists(cursor, tbl, "user_id"):
            cursor.execute(f"ALTER TABLE {tbl} ADD COLUMN user_id INTEGER")

    if not _column_exists(cursor, "mock_interviews", "persona"):
        cursor.execute("ALTER TABLE mock_interviews ADD COLUMN persona TEXT DEFAULT ''")
    if not _column_exists(cursor, "mock_interviews", "transcript_json"):
        cursor.execute("ALTER TABLE mock_interviews ADD COLUMN transcript_json TEXT DEFAULT '[]'")

    # Backfill user_id deterministically for any existing users & child rows
    cursor.execute("UPDATE users SET user_id = rowid WHERE user_id IS NULL")
    cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_user_id ON users(user_id)")

    for tbl in ("chat_history", "career_results", "mock_interviews", "resume_audits"):
        cursor.execute(f"""
            UPDATE {tbl}
            SET user_id = (SELECT u.user_id FROM users u WHERE u.username = {tbl}.username)
            WHERE user_id IS NULL AND username IS NOT NULL
        """)

    # Mark existing users with saved progress as journey_started = 1 (without touching fresh empty accounts)
    cursor.execute("""
        UPDATE users
        SET journey_started = 1
        WHERE (journey_started IS NULL OR journey_started = 0)
          AND (
              (skills IS NOT NULL AND TRIM(skills) != '')
              OR (preferences IS NOT NULL AND TRIM(preferences) != '' AND TRIM(preferences) != '{}')
              OR EXISTS (SELECT 1 FROM career_results cr WHERE cr.username = users.username)
              OR EXISTS (SELECT 1 FROM chat_history ch WHERE ch.username = users.username)
              OR EXISTS (SELECT 1 FROM mock_interviews mi WHERE mi.username = users.username)
              OR EXISTS (SELECT 1 FROM resume_audits ra WHERE ra.username = users.username)
          )
    """)

    # New user-scoped tables for full connected career journey
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS assessments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        username TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'in_progress',
        current_step INTEGER NOT NULL DEFAULT 1,
        answers_json TEXT NOT NULL DEFAULT '{}',
        computed_matches_json TEXT DEFAULT '[]',
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        completed_at DATETIME,
        FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
        FOREIGN KEY (username) REFERENCES users(username) ON DELETE CASCADE
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS roadmaps (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        username TEXT NOT NULL,
        career_name TEXT NOT NULL,
        version INTEGER NOT NULL DEFAULT 1,
        duration_days INTEGER NOT NULL DEFAULT 60,
        weekly_hours INTEGER,
        learning_style TEXT DEFAULT '',
        roadmap_json TEXT NOT NULL,
        courses_text TEXT DEFAULT '',
        is_active INTEGER NOT NULL DEFAULT 1,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
        FOREIGN KEY (username) REFERENCES users(username) ON DELETE CASCADE
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS roadmap_tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        roadmap_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        username TEXT NOT NULL,
        career_name TEXT NOT NULL,
        task_id TEXT NOT NULL,
        is_completed INTEGER NOT NULL DEFAULT 0,
        completed_at DATETIME,
        FOREIGN KEY (roadmap_id) REFERENCES roadmaps(id) ON DELETE CASCADE,
        FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
        FOREIGN KEY (username) REFERENCES users(username) ON DELETE CASCADE
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS uploaded_resumes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        username TEXT NOT NULL,
        target_career TEXT NOT NULL,
        file_name TEXT NOT NULL,
        file_size INTEGER DEFAULT 0,
        char_count INTEGER DEFAULT 0,
        uploaded_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
        FOREIGN KEY (username) REFERENCES users(username) ON DELETE CASCADE
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS career_comparisons (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        username TEXT NOT NULL,
        role_a TEXT NOT NULL,
        role_b TEXT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
        FOREIGN KEY (username) REFERENCES users(username) ON DELETE CASCADE
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS job_applications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        username TEXT NOT NULL,
        career_name TEXT NOT NULL,
        company TEXT NOT NULL,
        role_title TEXT NOT NULL,
        platform TEXT DEFAULT 'External',
        job_url TEXT DEFAULT '',
        status TEXT NOT NULL DEFAULT 'Saved',
        notes TEXT DEFAULT '',
        applied_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
        FOREIGN KEY (username) REFERENCES users(username) ON DELETE CASCADE
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS readiness_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        username TEXT NOT NULL,
        career_name TEXT NOT NULL,
        readiness_score REAL NOT NULL,
        breakdown_json TEXT DEFAULT '{}',
        recorded_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
        FOREIGN KEY (username) REFERENCES users(username) ON DELETE CASCADE
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS govt_exam_progress (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        username TEXT NOT NULL,
        exam_key TEXT NOT NULL,
        completed_goals_json TEXT NOT NULL DEFAULT '[]',
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
        FOREIGN KEY (username) REFERENCES users(username) ON DELETE CASCADE
    )
    """)

    # Performance & isolation indexes
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_chat_user ON chat_history(user_id, timestamp)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_career_results_user ON career_results(user_id, career_name, timestamp)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_mock_user ON mock_interviews(user_id, career_name, timestamp)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_resume_audits_user ON resume_audits(user_id, target_career, timestamp)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_assessments_user ON assessments(user_id, status, updated_at)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_roadmaps_user_career ON roadmaps(user_id, career_name, is_active, version)")
    cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_roadmap_tasks_unique ON roadmap_tasks(roadmap_id, task_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_roadmap_tasks_user ON roadmap_tasks(user_id, roadmap_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_uploaded_resumes_user ON uploaded_resumes(user_id, target_career, uploaded_at)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_comparisons_user ON career_comparisons(user_id, created_at)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_job_apps_user ON job_applications(user_id, career_name, updated_at)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_readiness_user ON readiness_history(user_id, career_name, recorded_at)")
    cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_govt_prog_unique ON govt_exam_progress(user_id, exam_key)")

    # One-time non-destructive backfill of legacy career_results roadmaps into versioned roadmaps table
    cursor.execute("""
        SELECT cr.user_id, cr.username, cr.career_name, cr.roadmap, cr.courses, cr.roadmap_progress, cr.timestamp
        FROM career_results cr
        WHERE cr.user_id IS NOT NULL
          AND cr.roadmap IS NOT NULL
          AND TRIM(cr.roadmap) != ''
          AND NOT EXISTS (
              SELECT 1 FROM roadmaps r
              WHERE r.user_id = cr.user_id AND r.career_name = cr.career_name
          )
        ORDER BY cr.timestamp ASC, cr.id ASC
    """)
    legacy_rows = cursor.fetchall()
    seen_pairs = set()
    for l_uid, l_uname, l_career, l_rm, l_courses, l_prog, l_ts in legacy_rows:
        pair = (l_uid, l_career)
        if pair in seen_pairs:
            continue
        seen_pairs.add(pair)
        # Pick the latest legacy row for this user & career
        cursor.execute("""
            SELECT roadmap, courses, roadmap_progress, timestamp
            FROM career_results
            WHERE user_id = ? AND career_name = ? AND roadmap IS NOT NULL AND TRIM(roadmap) != ''
            ORDER BY timestamp DESC, id DESC LIMIT 1
        """, (l_uid, l_career))
        latest_l = cursor.fetchone()
        if not latest_l:
            continue
        rm_text, crs_text, prog_json, ts_val = latest_l
        cursor.execute("""
            INSERT INTO roadmaps (user_id, username, career_name, version, duration_days, roadmap_json, courses_text, is_active, created_at)
            VALUES (?, ?, ?, 1, 60, ?, ?, 1, ?)
        """, (l_uid, l_uname, l_career, rm_text, crs_text or "", ts_val))
        new_rm_id = cursor.lastrowid
        try:
            done_ids = json.loads(prog_json) if prog_json else []
        except Exception:
            done_ids = []
        for tid in done_ids:
            cursor.execute("""
                INSERT OR IGNORE INTO roadmap_tasks (roadmap_id, user_id, username, career_name, task_id, is_completed, completed_at)
                VALUES (?, ?, ?, ?, ?, 1, ?)
            """, (new_rm_id, l_uid, l_uname, l_career, tid, ts_val))

    conn.commit()
    conn.close()


def hash_password(password, salt=None):
    """Generates a PBKDF2 hash of a password using a unique salt."""
    if salt is None:
        salt = os.urandom(16)
    elif isinstance(salt, str):
        salt = bytes.fromhex(salt)

    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100000)
    return f"{salt.hex()}${dk.hex()}"


def register_user(username, password, name):
    """Registers a new user with a clean profile state (no prefilled traits, skills, or career)."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cursor.execute("SELECT COALESCE(MAX(user_id), 0) + 1 FROM users")
        next_user_id = cursor.fetchone()[0]
        pw_hash = hash_password(password)
        cursor.execute(
            """
            INSERT INTO users (
                user_id, username, password_hash, name,
                skills, logic, creativity, communication, preferences,
                education_level, career_goals, weekly_hours, learning_style, journey_started
            )
            VALUES (?, ?, ?, ?, NULL, NULL, NULL, NULL, '{}', '', '', NULL, '', 0)
            """,
            (next_user_id, username, pw_hash, name),
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        conn.rollback()
        return False
    finally:
        conn.close()


def verify_user(username, password):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT name, password_hash FROM users WHERE username = ?",
        (username,),
    )
    row = cursor.fetchone()
    conn.close()

    if not row:
        return None

    name, stored_hash = row

    if "$" in stored_hash:
        try:
            salt_hex, hash_hex = stored_hash.split("$")
            salt = bytes.fromhex(salt_hex)
            dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100000)
            if dk.hex() == hash_hex:
                return name
        except Exception:
            pass
    else:
        legacy_hash = hashlib.sha256(password.encode()).hexdigest()
        if legacy_hash == stored_hash:
            try:
                new_hash = hash_password(password)
                conn = get_connection()
                with conn:
                    conn.execute(
                        "UPDATE users SET password_hash = ? WHERE username = ?",
                        (new_hash, username),
                    )
                conn.close()
            except Exception:
                pass
            return name

    return None


def reset_user_password(username, full_name, new_password):
    """Verifies username + registered full name before resetting password in a transaction."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT name FROM users WHERE username = ?", (username,))
        row = cursor.fetchone()
        if not row:
            return False, "Username not found."
        stored_name = (row[0] or "").strip().lower()
        if stored_name != (full_name or "").strip().lower():
            return False, "Full Name does not match the registered account."
        pw_hash = hash_password(new_password)
        with conn:
            conn.execute(
                "UPDATE users SET password_hash = ? WHERE username = ?",
                (pw_hash, username),
            )
        return True, "Password reset successfully! Proceed to Sign In."
    finally:
        conn.close()


def get_user_profile(username):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT user_id, name, skills, logic, creativity, communication, preferences,
               education_level, career_goals, weekly_hours, learning_style, journey_started
        FROM users WHERE username = ?
        """,
        (username,),
    )
    row = cursor.fetchone()
    conn.close()

    if row:
        try:
            prefs = json.loads(row[6]) if row[6] else {}
            if not isinstance(prefs, dict):
                prefs = {}
        except Exception:
            prefs = {}
        return {
            "user_id": row[0],
            "username": username,
            "name": row[1],
            "skills": row[2] if row[2] else "",
            "logic": row[3],
            "creativity": row[4],
            "communication": row[5],
            "preferences": prefs,
            "education_level": row[7] or "",
            "career_goals": row[8] or "",
            "weekly_hours": row[9],
            "learning_style": row[10] or "",
            "journey_started": bool(row[11]),
        }
    return None


def set_journey_started(username, started=True):
    conn = get_connection()
    with conn:
        conn.execute(
            "UPDATE users SET journey_started = ? WHERE username = ?",
            (1 if started else 0, username),
        )
    conn.close()


def update_user_profile(
    username,
    name,
    skills,
    logic,
    creativity,
    communication,
    preferences,
    education_level=None,
    career_goals=None,
    weekly_hours=None,
    learning_style=None,
):
    conn = get_connection()
    cursor = conn.cursor()

    pref_str = json.dumps(preferences or {})
    try:
        with conn:
            cursor.execute(
                """
                UPDATE users
                SET name = ?,
                    skills = ?,
                    logic = ?,
                    creativity = ?,
                    communication = ?,
                    preferences = ?,
                    education_level = COALESCE(?, education_level),
                    career_goals = COALESCE(?, career_goals),
                    weekly_hours = CASE WHEN ? IS NOT NULL THEN ? ELSE weekly_hours END,
                    learning_style = COALESCE(?, learning_style),
                    journey_started = 1
                WHERE username = ?
                """,
                (
                    name,
                    skills,
                    logic,
                    creativity,
                    communication,
                    pref_str,
                    education_level,
                    career_goals,
                    weekly_hours,
                    weekly_hours,
                    learning_style,
                    username,
                ),
            )
    finally:
        conn.close()


def update_user_preferences(username, updates):
    """Merges key-value updates into the user's persisted preferences JSON inside a transaction."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cursor.execute("SELECT preferences FROM users WHERE username = ?", (username,))
        row = cursor.fetchone()
        prefs = {}
        if row and row[0]:
            try:
                prefs = json.loads(row[0])
                if not isinstance(prefs, dict):
                    prefs = {}
            except Exception:
                prefs = {}
        prefs.update(updates)
        cursor.execute("UPDATE users SET preferences = ? WHERE username = ?", (json.dumps(prefs), username))
        conn.commit()
        return prefs
    finally:
        conn.close()


def set_pinned_target_career(username, career_name):
    """Persists or clears the user's pinned target career in preferences."""
    return update_user_preferences(username, {"target_career": career_name if career_name else ""})


def get_pinned_target_career(username):
    """Returns the user's pinned target career if set, otherwise None."""
    profile = get_user_profile(username)
    if not profile:
        return None
    target = profile.get("preferences", {}).get("target_career", "")
    return target.strip() if isinstance(target, str) and target.strip() else None


# ---------------------------------------------------------
# Chat History (strictly scoped by user_id)
# ---------------------------------------------------------
def save_chat_message(username, role, content):
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return
    with conn:
        cursor.execute(
            "INSERT INTO chat_history (user_id, username, role, content) VALUES (?, ?, ?, ?)",
            (user_id, username, role, content),
        )
    conn.close()


def get_chat_history(username):
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return []
    cursor.execute(
        "SELECT role, content FROM chat_history WHERE user_id = ? ORDER BY timestamp ASC, id ASC",
        (user_id,),
    )
    rows = cursor.fetchall()
    conn.close()
    return [{"role": row[0], "content": row[1]} for row in rows]


def clear_chat_history(username):
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is not None:
        with conn:
            cursor.execute("DELETE FROM chat_history WHERE user_id = ?", (user_id,))
    conn.close()


# ---------------------------------------------------------
# Assessments (Progressive, Resumable, User-Scoped)
# ---------------------------------------------------------
def save_assessment_state(username, current_step, answers_dict, status="in_progress", computed_matches=None):
    """Saves or updates the user's active assessment draft, or records a completed assessment."""
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return None

    answers_str = json.dumps(answers_dict or {})
    matches_str = json.dumps(computed_matches or [])

    try:
        conn.execute("BEGIN IMMEDIATE")
        cursor.execute(
            """
            SELECT id FROM assessments
            WHERE user_id = ? AND status = 'in_progress'
            ORDER BY updated_at DESC, id DESC LIMIT 1
            """,
            (user_id,),
        )
        draft = cursor.fetchone()

        if status == "completed":
            if draft:
                cursor.execute(
                    """
                    UPDATE assessments
                    SET status = 'completed',
                        current_step = ?,
                        answers_json = ?,
                        computed_matches_json = ?,
                        updated_at = CURRENT_TIMESTAMP,
                        completed_at = CURRENT_TIMESTAMP
                    WHERE id = ? AND user_id = ?
                    """,
                    (current_step, answers_str, matches_str, draft[0], user_id),
                )
                assessment_id = draft[0]
            else:
                cursor.execute(
                    """
                    INSERT INTO assessments (user_id, username, status, current_step, answers_json, computed_matches_json, completed_at)
                    VALUES (?, ?, 'completed', ?, ?, ?, CURRENT_TIMESTAMP)
                    """,
                    (user_id, username, current_step, answers_str, matches_str),
                )
                assessment_id = cursor.lastrowid
        else:
            if draft:
                cursor.execute(
                    """
                    UPDATE assessments
                    SET current_step = ?,
                        answers_json = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ? AND user_id = ?
                    """,
                    (current_step, answers_str, draft[0], user_id),
                )
                assessment_id = draft[0]
            else:
                cursor.execute(
                    """
                    INSERT INTO assessments (user_id, username, status, current_step, answers_json)
                    VALUES (?, ?, 'in_progress', ?, ?)
                    """,
                    (user_id, username, current_step, answers_str),
                )
                assessment_id = cursor.lastrowid
        conn.commit()
        return assessment_id
    finally:
        conn.close()


def get_latest_assessment(username, status=None):
    """Gets the user's latest assessment (filtered by status if provided)."""
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return None
    if status:
        cursor.execute(
            """
            SELECT id, status, current_step, answers_json, computed_matches_json, updated_at, completed_at
            FROM assessments
            WHERE user_id = ? AND status = ?
            ORDER BY updated_at DESC, id DESC LIMIT 1
            """,
            (user_id, status),
        )
    else:
        cursor.execute(
            """
            SELECT id, status, current_step, answers_json, computed_matches_json, updated_at, completed_at
            FROM assessments
            WHERE user_id = ?
            ORDER BY updated_at DESC, id DESC LIMIT 1
            """,
            (user_id,),
        )
    row = cursor.fetchone()
    conn.close()
    if not row:
        return None
    try:
        answers = json.loads(row[3]) if row[3] else {}
    except Exception:
        answers = {}
    try:
        matches = json.loads(row[4]) if row[4] else []
    except Exception:
        matches = []
    return {
        "id": row[0],
        "status": row[1],
        "current_step": row[2],
        "answers": answers,
        "computed_matches": matches,
        "updated_at": row[5],
        "completed_at": row[6],
    }


# ---------------------------------------------------------
# Career Results & Versioned Roadmaps
# ---------------------------------------------------------
def save_career_result(username, career_name, match_percentage, skills_gap, roadmap, courses):
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return
    gap_str = json.dumps(skills_gap or {})
    with conn:
        cursor.execute(
            """
            INSERT INTO career_results (user_id, username, career_name, match_percentage, skills_gap, roadmap, courses)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, username, career_name, match_percentage, gap_str, roadmap, courses),
        )
    conn.close()


def get_career_history(username):
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return []
    cursor.execute(
        """
        SELECT career_name, match_percentage, skills_gap, roadmap, courses, timestamp
        FROM career_results WHERE user_id = ? ORDER BY timestamp DESC, id DESC
        """,
        (user_id,),
    )
    rows = cursor.fetchall()
    conn.close()

    results = []
    for r in rows:
        results.append({
            "career_name": r[0],
            "match_percentage": r[1],
            "skills_gap": json.loads(r[2]) if r[2] else {},
            "roadmap": r[3],
            "courses": r[4],
            "timestamp": r[5],
        })
    return results


def get_latest_career_result(username, career_name=None):
    """Fetches the latest saved career result (preferring active versioned roadmap when available)."""
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return None

    # Prefer active roadmap from roadmaps table if available
    if career_name:
        cursor.execute(
            """
            SELECT id, career_name, version, duration_days, weekly_hours, learning_style, roadmap_json, courses_text, created_at
            FROM roadmaps
            WHERE user_id = ? AND career_name = ? AND is_active = 1
            ORDER BY version DESC, id DESC LIMIT 1
            """,
            (user_id, career_name),
        )
    else:
        cursor.execute(
            """
            SELECT id, career_name, version, duration_days, weekly_hours, learning_style, roadmap_json, courses_text, created_at
            FROM roadmaps
            WHERE user_id = ? AND is_active = 1
            ORDER BY created_at DESC, id DESC LIMIT 1
            """,
            (user_id,),
        )
    rm_row = cursor.fetchone()

    if rm_row:
        rm_id = rm_row[0]
        cursor.execute(
            "SELECT task_id FROM roadmap_tasks WHERE roadmap_id = ? AND user_id = ? AND is_completed = 1",
            (rm_id, user_id),
        )
        done_tasks = [r[0] for r in cursor.fetchall()]

        cursor.execute(
            """
            SELECT match_percentage, skills_gap FROM career_results
            WHERE user_id = ? AND career_name = ?
            ORDER BY timestamp DESC, id DESC LIMIT 1
            """,
            (user_id, rm_row[1]),
        )
        cr_meta = cursor.fetchone()
        conn.close()
        try:
            gap = json.loads(cr_meta[1]) if (cr_meta and cr_meta[1]) else {}
        except Exception:
            gap = {}
        return {
            "roadmap_id": rm_id,
            "career_name": rm_row[1],
            "version": rm_row[2],
            "duration_days": rm_row[3],
            "weekly_hours": rm_row[4],
            "learning_style": rm_row[5],
            "match_percentage": cr_meta[0] if cr_meta else None,
            "skills_gap": gap,
            "roadmap": rm_row[6],
            "courses": rm_row[7],
            "roadmap_progress": done_tasks,
            "timestamp": rm_row[8],
        }

    # Legacy fallback if no roadmaps row exists
    if career_name:
        cursor.execute(
            """
            SELECT career_name, match_percentage, skills_gap, roadmap, courses, roadmap_progress, timestamp
            FROM career_results
            WHERE user_id = ? AND career_name = ?
            ORDER BY timestamp DESC, id DESC LIMIT 1
            """,
            (user_id, career_name),
        )
    else:
        cursor.execute(
            """
            SELECT career_name, match_percentage, skills_gap, roadmap, courses, roadmap_progress, timestamp
            FROM career_results
            WHERE user_id = ?
            ORDER BY timestamp DESC, id DESC LIMIT 1
            """,
            (user_id,),
        )
    row = cursor.fetchone()
    conn.close()
    if not row:
        return None
    try:
        gap = json.loads(row[2]) if row[2] else {}
    except Exception:
        gap = {}
    try:
        progress = json.loads(row[5]) if row[5] else []
    except Exception:
        progress = []
    return {
        "roadmap_id": None,
        "career_name": row[0],
        "version": 1,
        "duration_days": 60,
        "weekly_hours": None,
        "learning_style": "",
        "match_percentage": row[1],
        "skills_gap": gap,
        "roadmap": row[3],
        "courses": row[4],
        "roadmap_progress": progress,
        "timestamp": row[6],
    }


def create_versioned_roadmap(
    username,
    career_name,
    duration_days,
    weekly_hours,
    learning_style,
    roadmap_json,
    courses_text="",
    match_percentage=0.0,
    skills_gap=None,
):
    """Archives existing active roadmap versions for (user_id, career_name) and creates a new version."""
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return None
    try:
        conn.execute("BEGIN IMMEDIATE")
        cursor.execute(
            "SELECT COALESCE(MAX(version), 0) FROM roadmaps WHERE user_id = ? AND career_name = ?",
            (user_id, career_name),
        )
        next_version = cursor.fetchone()[0] + 1
        cursor.execute(
            "UPDATE roadmaps SET is_active = 0 WHERE user_id = ? AND career_name = ?",
            (user_id, career_name),
        )
        cursor.execute(
            """
            INSERT INTO roadmaps (
                user_id, username, career_name, version, duration_days,
                weekly_hours, learning_style, roadmap_json, courses_text, is_active
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
            """,
            (
                user_id,
                username,
                career_name,
                next_version,
                duration_days,
                weekly_hours,
                learning_style or "",
                roadmap_json,
                courses_text or "",
            ),
        )
        new_roadmap_id = cursor.lastrowid

        gap_str = json.dumps(skills_gap or {})
        cursor.execute(
            """
            INSERT INTO career_results (user_id, username, career_name, match_percentage, skills_gap, roadmap, courses, roadmap_progress)
            VALUES (?, ?, ?, ?, ?, ?, ?, '[]')
            """,
            (user_id, username, career_name, match_percentage, gap_str, roadmap_json, courses_text or ""),
        )
        conn.commit()
        return new_roadmap_id
    finally:
        conn.close()


def get_roadmaps_for_career(username, career_name):
    """Returns all saved roadmap versions for the user and career ordered newest version first."""
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return []
    cursor.execute(
        """
        SELECT id, version, duration_days, weekly_hours, learning_style, roadmap_json, courses_text, is_active, created_at
        FROM roadmaps
        WHERE user_id = ? AND career_name = ?
        ORDER BY version DESC, id DESC
        """,
        (user_id, career_name),
    )
    rows = cursor.fetchall()
    conn.close()
    return [
        {
            "id": r[0],
            "version": r[1],
            "duration_days": r[2],
            "weekly_hours": r[3],
            "learning_style": r[4],
            "roadmap_json": r[5],
            "courses_text": r[6],
            "is_active": bool(r[7]),
            "created_at": r[8],
        }
        for r in rows
    ]


def set_active_roadmap_version(username, career_name, roadmap_id):
    """Activates a preserved roadmap version for the user without deleting others."""
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return False
    try:
        conn.execute("BEGIN IMMEDIATE")
        cursor.execute(
            "SELECT id FROM roadmaps WHERE id = ? AND user_id = ? AND career_name = ?",
            (roadmap_id, user_id, career_name),
        )
        if not cursor.fetchone():
            conn.rollback()
            return False
        cursor.execute(
            "UPDATE roadmaps SET is_active = 0 WHERE user_id = ? AND career_name = ?",
            (user_id, career_name),
        )
        cursor.execute(
            "UPDATE roadmaps SET is_active = 1 WHERE id = ? AND user_id = ?",
            (roadmap_id, user_id),
        )
        conn.commit()
        return True
    finally:
        conn.close()


def set_roadmap_task_status(username, roadmap_id, career_name, task_id, is_completed):
    """Persists individual task completion for a user's roadmap version."""
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return []
    try:
        conn.execute("BEGIN IMMEDIATE")
        if roadmap_id is not None:
            cursor.execute(
                """
                INSERT INTO roadmap_tasks (roadmap_id, user_id, username, career_name, task_id, is_completed, completed_at)
                VALUES (?, ?, ?, ?, ?, ?, CASE WHEN ? = 1 THEN CURRENT_TIMESTAMP ELSE NULL END)
                ON CONFLICT(roadmap_id, task_id) DO UPDATE SET
                    is_completed = excluded.is_completed,
                    completed_at = excluded.completed_at
                """,
                (roadmap_id, user_id, username, career_name, task_id, 1 if is_completed else 0, 1 if is_completed else 0),
            )
            cursor.execute(
                "SELECT task_id FROM roadmap_tasks WHERE roadmap_id = ? AND user_id = ? AND is_completed = 1",
                (roadmap_id, user_id),
            )
            completed_list = [r[0] for r in cursor.fetchall()]
        else:
            completed_list = []

        cursor.execute(
            """
            SELECT id FROM career_results
            WHERE user_id = ? AND career_name = ?
            ORDER BY timestamp DESC, id DESC LIMIT 1
            """,
            (user_id, career_name),
        )
        cr_row = cursor.fetchone()
        if cr_row:
            cursor.execute(
                "UPDATE career_results SET roadmap_progress = ? WHERE id = ? AND user_id = ?",
                (json.dumps(completed_list), cr_row[0], user_id),
            )
        conn.commit()
        return completed_list
    finally:
        conn.close()


def update_roadmap_progress(username, career_name, completed_tasks_list):
    """Updates task roadmap progress for the user's active roadmap and latest career_results row."""
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return

    try:
        conn.execute("BEGIN IMMEDIATE")
        cursor.execute(
            """
            SELECT id FROM roadmaps
            WHERE user_id = ? AND career_name = ? AND is_active = 1
            ORDER BY version DESC, id DESC LIMIT 1
            """,
            (user_id, career_name),
        )
        rm_row = cursor.fetchone()
        if rm_row:
            rm_id = rm_row[0]
            cursor.execute(
                "UPDATE roadmap_tasks SET is_completed = 0, completed_at = NULL WHERE roadmap_id = ? AND user_id = ?",
                (rm_id, user_id),
            )
            for tid in completed_tasks_list:
                cursor.execute(
                    """
                    INSERT INTO roadmap_tasks (roadmap_id, user_id, username, career_name, task_id, is_completed, completed_at)
                    VALUES (?, ?, ?, ?, ?, 1, CURRENT_TIMESTAMP)
                    ON CONFLICT(roadmap_id, task_id) DO UPDATE SET
                        is_completed = 1,
                        completed_at = CURRENT_TIMESTAMP
                    """,
                    (rm_id, user_id, username, career_name, tid),
                )

        cursor.execute(
            """
            SELECT id FROM career_results
            WHERE user_id = ? AND career_name = ?
            ORDER BY timestamp DESC, id DESC LIMIT 1
            """,
            (user_id, career_name),
        )
        row = cursor.fetchone()
        if row:
            cursor.execute(
                "UPDATE career_results SET roadmap_progress = ? WHERE id = ? AND user_id = ?",
                (json.dumps(list(completed_tasks_list)), row[0], user_id),
            )
        conn.commit()
    finally:
        conn.close()


def get_roadmap_progress(username, career_name, roadmap_id=None):
    """Gets completed task IDs for the user's active (or specified) roadmap."""
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return []

    if roadmap_id is None:
        cursor.execute(
            """
            SELECT id FROM roadmaps
            WHERE user_id = ? AND career_name = ? AND is_active = 1
            ORDER BY version DESC, id DESC LIMIT 1
            """,
            (user_id, career_name),
        )
        rm_row = cursor.fetchone()
        roadmap_id = rm_row[0] if rm_row else None

    if roadmap_id is not None:
        cursor.execute(
            "SELECT task_id FROM roadmap_tasks WHERE roadmap_id = ? AND user_id = ? AND is_completed = 1",
            (roadmap_id, user_id),
        )
        rows = cursor.fetchall()
        conn.close()
        return [r[0] for r in rows]

    cursor.execute(
        """
        SELECT roadmap_progress FROM career_results
        WHERE user_id = ? AND career_name = ?
        ORDER BY timestamp DESC, id DESC LIMIT 1
        """,
        (user_id, career_name),
    )
    row = cursor.fetchone()
    conn.close()

    if row and row[0]:
        try:
            return json.loads(row[0])
        except Exception:
            pass
    return []


# ---------------------------------------------------------
# Mock Interviews & Resume Audits (Scoped by user_id)
# ---------------------------------------------------------
def save_mock_interview(username, career_name, feedback, score, persona="", transcript=None):
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return
    transcript_str = json.dumps(transcript or [])
    with conn:
        cursor.execute(
            """
            INSERT INTO mock_interviews (user_id, username, career_name, feedback, score, persona, transcript_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, username, career_name, feedback, score, persona or "", transcript_str),
        )
    conn.close()


def get_mock_interview_history(username, career_name=None):
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return []
    if career_name:
        cursor.execute(
            """
            SELECT career_name, feedback, score, timestamp, persona, transcript_json
            FROM mock_interviews
            WHERE user_id = ? AND career_name = ?
            ORDER BY timestamp DESC, id DESC
            """,
            (user_id, career_name),
        )
    else:
        cursor.execute(
            """
            SELECT career_name, feedback, score, timestamp, persona, transcript_json
            FROM mock_interviews
            WHERE user_id = ?
            ORDER BY timestamp DESC, id DESC
            """,
            (user_id,),
        )
    rows = cursor.fetchall()
    conn.close()

    results = []
    for r in rows:
        try:
            transcript = json.loads(r[5]) if r[5] else []
        except Exception:
            transcript = []
        results.append({
            "career_name": r[0],
            "feedback": r[1],
            "score": r[2],
            "timestamp": r[3],
            "persona": r[4] or "",
            "transcript": transcript,
        })
    return results


def save_uploaded_resume_meta(username, target_career, file_name, file_size, char_count):
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return
    with conn:
        cursor.execute(
            """
            INSERT INTO uploaded_resumes (user_id, username, target_career, file_name, file_size, char_count)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, username, target_career, file_name, file_size, char_count),
        )
    conn.close()


def get_uploaded_resumes(username, target_career=None):
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return []
    if target_career:
        cursor.execute(
            """
            SELECT target_career, file_name, file_size, char_count, uploaded_at
            FROM uploaded_resumes
            WHERE user_id = ? AND target_career = ?
            ORDER BY uploaded_at DESC, id DESC
            """,
            (user_id, target_career),
        )
    else:
        cursor.execute(
            """
            SELECT target_career, file_name, file_size, char_count, uploaded_at
            FROM uploaded_resumes
            WHERE user_id = ?
            ORDER BY uploaded_at DESC, id DESC
            """,
            (user_id,),
        )
    rows = cursor.fetchall()
    conn.close()
    return [
        {
            "target_career": r[0],
            "file_name": r[1],
            "file_size": r[2],
            "char_count": r[3],
            "uploaded_at": r[4],
        }
        for r in rows
    ]


def save_resume_audit(username, target_career, score, feedback):
    """Persists an ATS resume audit result (score may be None if unparseable)."""
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return
    with conn:
        cursor.execute(
            """
            INSERT INTO resume_audits (user_id, username, target_career, score, feedback)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, username, target_career, score, feedback),
        )
    conn.close()


def get_resume_audits(username, target_career=None):
    """Returns persisted ATS resume audits ordered newest first for this user."""
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return []
    if target_career:
        cursor.execute(
            """
            SELECT target_career, score, feedback, timestamp
            FROM resume_audits
            WHERE user_id = ? AND target_career = ?
            ORDER BY timestamp DESC, id DESC
            """,
            (user_id, target_career),
        )
    else:
        cursor.execute(
            """
            SELECT target_career, score, feedback, timestamp
            FROM resume_audits
            WHERE user_id = ?
            ORDER BY timestamp DESC, id DESC
            """,
            (user_id,),
        )
    rows = cursor.fetchall()
    conn.close()
    return [
        {
            "target_career": r[0],
            "score": r[1],
            "feedback": r[2],
            "timestamp": r[3],
        }
        for r in rows
    ]


def get_latest_resume_audit(username, target_career=None):
    """Returns the most recent persisted ATS resume audit for this user, or None."""
    audits = get_resume_audits(username, target_career=target_career)
    return audits[0] if audits else None


# ---------------------------------------------------------
# Comparisons, Job Applications, Readiness & Govt Progress
# ---------------------------------------------------------
def save_career_comparison(username, role_a, role_b):
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return
    with conn:
        cursor.execute(
            "INSERT INTO career_comparisons (user_id, username, role_a, role_b) VALUES (?, ?, ?, ?)",
            (user_id, username, role_a, role_b),
        )
    conn.close()


def get_career_comparisons(username):
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return []
    cursor.execute(
        "SELECT role_a, role_b, created_at FROM career_comparisons WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT 10",
        (user_id,),
    )
    rows = cursor.fetchall()
    conn.close()
    return [{"role_a": r[0], "role_b": r[1], "created_at": r[2]} for r in rows]


def save_job_application(username, career_name, company, role_title, platform="External", job_url="", status="Saved", notes=""):
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return None
    with conn:
        cursor.execute(
            """
            INSERT INTO job_applications (user_id, username, career_name, company, role_title, platform, job_url, status, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, username, career_name, company, role_title, platform, job_url, status, notes),
        )
        app_id = cursor.lastrowid
    conn.close()
    return app_id


def get_job_applications(username, career_name=None):
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return []
    if career_name:
        cursor.execute(
            """
            SELECT id, career_name, company, role_title, platform, job_url, status, notes, applied_at, updated_at
            FROM job_applications
            WHERE user_id = ? AND career_name = ?
            ORDER BY updated_at DESC, id DESC
            """,
            (user_id, career_name),
        )
    else:
        cursor.execute(
            """
            SELECT id, career_name, company, role_title, platform, job_url, status, notes, applied_at, updated_at
            FROM job_applications
            WHERE user_id = ?
            ORDER BY updated_at DESC, id DESC
            """,
            (user_id,),
        )
    rows = cursor.fetchall()
    conn.close()
    return [
        {
            "id": r[0],
            "career_name": r[1],
            "company": r[2],
            "role_title": r[3],
            "platform": r[4],
            "job_url": r[5],
            "status": r[6],
            "notes": r[7],
            "applied_at": r[8],
            "updated_at": r[9],
        }
        for r in rows
    ]


def update_job_application_status(username, app_id, status, notes=None):
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return False
    with conn:
        if notes is not None:
            cursor.execute(
                """
                UPDATE job_applications
                SET status = ?, notes = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND user_id = ?
                """,
                (status, notes, app_id, user_id),
            )
        else:
            cursor.execute(
                """
                UPDATE job_applications
                SET status = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND user_id = ?
                """,
                (status, app_id, user_id),
            )
        updated = cursor.rowcount > 0
    conn.close()
    return updated


def delete_job_application(username, app_id):
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return False
    with conn:
        cursor.execute("DELETE FROM job_applications WHERE id = ? AND user_id = ?", (app_id, user_id))
        deleted = cursor.rowcount > 0
    conn.close()
    return deleted


def save_readiness_snapshot(username, career_name, readiness_score, breakdown_dict):
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return
    with conn:
        cursor.execute(
            """
            INSERT INTO readiness_history (user_id, username, career_name, readiness_score, breakdown_json)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, username, career_name, readiness_score, json.dumps(breakdown_dict or {})),
        )
    conn.close()


def get_readiness_history(username, career_name=None):
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return []
    if career_name:
        cursor.execute(
            """
            SELECT career_name, readiness_score, breakdown_json, recorded_at
            FROM readiness_history
            WHERE user_id = ? AND career_name = ?
            ORDER BY recorded_at DESC, id DESC
            """,
            (user_id, career_name),
        )
    else:
        cursor.execute(
            """
            SELECT career_name, readiness_score, breakdown_json, recorded_at
            FROM readiness_history
            WHERE user_id = ?
            ORDER BY recorded_at DESC, id DESC
            """,
            (user_id,),
        )
    rows = cursor.fetchall()
    conn.close()
    return [
        {
            "career_name": r[0],
            "readiness_score": r[1],
            "breakdown": json.loads(r[2]) if r[2] else {},
            "recorded_at": r[3],
        }
        for r in rows
    ]


def save_govt_exam_progress(username, exam_key, completed_goals_list):
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return
    with conn:
        cursor.execute(
            """
            INSERT INTO govt_exam_progress (user_id, username, exam_key, completed_goals_json, updated_at)
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(user_id, exam_key) DO UPDATE SET
                completed_goals_json = excluded.completed_goals_json,
                updated_at = CURRENT_TIMESTAMP
            """,
            (user_id, username, exam_key, json.dumps(list(completed_goals_list))),
        )
    conn.close()


def get_govt_exam_progress(username, exam_key):
    conn = get_connection()
    cursor = conn.cursor()
    user_id = _resolve_user_id(cursor, username)
    if user_id is None:
        conn.close()
        return []
    cursor.execute(
        "SELECT completed_goals_json FROM govt_exam_progress WHERE user_id = ? AND exam_key = ?",
        (user_id, exam_key),
    )
    row = cursor.fetchone()
    conn.close()
    if row and row[0]:
        try:
            return json.loads(row[0])
        except Exception:
            pass
    return []


# ---------------------------------------------------------
# Gamification & Membership (Scoped by user_id)
# ---------------------------------------------------------
def add_user_xp(username, xp_to_add):
    """Adds XP points to user and returns the new XP, level, and whether a new level was unlocked."""
    conn = get_connection()
    cursor = conn.cursor()
    with conn:
        cursor.execute("SELECT xp FROM users WHERE username = ?", (username,))
        row = cursor.fetchone()
        old_xp = row[0] if (row and row[0] is not None) else 0
        new_xp = old_xp + xp_to_add
        cursor.execute("UPDATE users SET xp = ? WHERE username = ?", (new_xp, username))
    conn.close()

    old_level = old_xp // 100 + 1
    new_level = new_xp // 100 + 1
    leveled_up = new_level > old_level

    if leveled_up and new_level == 2:
        unlock_user_badge(username, "Level 2 Achiever")

    return new_xp, new_level, leveled_up


def unlock_user_badge(username, badge_name):
    """Unlocks a badge for the user if not already unlocked."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cursor.execute("SELECT badges FROM users WHERE username = ?", (username,))
        row = cursor.fetchone()
        badges = []
        if row and row[0]:
            try:
                badges = json.loads(row[0])
            except Exception:
                badges = []

        if badge_name not in badges:
            badges.append(badge_name)
            cursor.execute("UPDATE users SET badges = ? WHERE username = ?", (json.dumps(badges), username))
        conn.commit()
    finally:
        conn.close()


def get_user_gamification(username):
    """Gets user's current XP and unlocked badges."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT xp, badges FROM users WHERE username = ?", (username,))
    row = cursor.fetchone()
    conn.close()

    xp = 0
    badges = []
    if row:
        xp = row[0] if row[0] is not None else 0
        if row[1]:
            try:
                badges = json.loads(row[1])
            except Exception:
                pass
    return {"xp": xp, "badges": badges}


def get_user_subscription(username):
    """Checks if the user has an active Pro membership."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT is_pro FROM users WHERE username = ?", (username,))
        row = cursor.fetchone()
        if row and row[0] == 1:
            return True
    except Exception:
        pass
    finally:
        conn.close()
    return False


def upgrade_to_pro(username):
    """Upgrades user to Pro membership in the database."""
    conn = get_connection()
    try:
        with conn:
            conn.execute("UPDATE users SET is_pro = 1 WHERE username = ?", (username,))
        return True
    except Exception:
        return False
    finally:
        conn.close()


def cancel_pro_subscription(username):
    """Reverts user subscription to Free tier."""
    conn = get_connection()
    try:
        with conn:
            conn.execute("UPDATE users SET is_pro = 0 WHERE username = ?", (username,))
        return True
    except Exception:
        return False
    finally:
        conn.close()
