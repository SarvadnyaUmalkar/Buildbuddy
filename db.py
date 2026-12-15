"""Database initialization and helpers for BuildPath AI"""
import sqlite3
import os
import secrets
from werkzeug.security import generate_password_hash

DB_PATH = os.path.join(os.path.dirname(__file__), 'buildpath.db')
INVITE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'


def generate_invite_code(conn):
    """Generate a unique 6-character alphanumeric invite code across projects and hackathons."""
    for _ in range(50):
        code = ''.join(secrets.choice(INVITE_ALPHABET) for _ in range(6))
        p_hit = conn.execute('SELECT 1 FROM projects WHERE invite_code = ?', (code,)).fetchone()
        h_hit = conn.execute('SELECT 1 FROM hackathons WHERE invite_code = ?', (code,)).fetchone()
        if not p_hit and not h_hit:
            return code
    raise RuntimeError('Unable to generate unique invite code')


def get_db():
    """Get a database connection with row factory."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

def init_db():
    """Initialize all database tables."""
    conn = get_db()
    cursor = conn.cursor()

    cursor.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mobile TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT DEFAULT '',
            email TEXT DEFAULT '',
            university TEXT DEFAULT '',
            college TEXT DEFAULT '',
            degree TEXT DEFAULT '',
            branch TEXT DEFAULT '',
            year TEXT DEFAULT '',
            currently_learning TEXT DEFAULT '',
            skills TEXT DEFAULT '',
            profile_completed INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            mode TEXT NOT NULL DEFAULT 'college',
            stage INTEGER DEFAULT 1,
            team_data TEXT DEFAULT '{}',
            project_data TEXT DEFAULT '{}',
            ai_guidance TEXT DEFAULT '',
            learning_support TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS hackathons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            stage INTEGER DEFAULT 1,
            team_data TEXT DEFAULT '{}',
            problem_data TEXT DEFAULT '{}',
            ai_guidance TEXT DEFAULT '',
            competition_prep TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS mentors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mobile TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL DEFAULT '',
            email TEXT DEFAULT '',
            designation TEXT DEFAULT 'Industry Mentor',
            domain TEXT DEFAULT '',
            skills TEXT DEFAULT '',
            bio TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS mentor_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            mentor_id INTEGER,
            mode TEXT NOT NULL,
            workspace_id INTEGER NOT NULL,
            domain TEXT DEFAULT '',
            message TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            reply TEXT DEFAULT '',
            replied_by_mentor_id INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            replied_at TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES users(id),
            FOREIGN KEY (mentor_id) REFERENCES mentors(id),
            FOREIGN KEY (replied_by_mentor_id) REFERENCES mentors(id)
        );

        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            admin_id TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS project_members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            mode TEXT NOT NULL DEFAULT 'college',
            user_id INTEGER NOT NULL,
            role_title TEXT DEFAULT 'Team Member',
            is_leader INTEGER DEFAULT 0,
            joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(project_id, mode, user_id),
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS tracker_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            mode TEXT NOT NULL DEFAULT 'college',
            assigned_to_user_id INTEGER,
            created_by_user_id INTEGER NOT NULL,
            task_title TEXT NOT NULL,
            task_description TEXT DEFAULT '',
            deadline DATETIME,
            status TEXT NOT NULL DEFAULT 'To-Do',
            error_description TEXT,
            resolution_note TEXT,
            error_logged_at TIMESTAMP,
            resolved_at TIMESTAMP,
            proof_link TEXT,
            completed_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (assigned_to_user_id) REFERENCES users(id),
            FOREIGN KEY (created_by_user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS viva_bank (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            mode TEXT NOT NULL DEFAULT 'college',
            asked_by_user_id INTEGER NOT NULL,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            depth_mode TEXT NOT NULL DEFAULT 'Basic Concept',
            pinned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (asked_by_user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS sincerity_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            mode TEXT NOT NULL DEFAULT 'college',
            generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            report_data TEXT NOT NULL
        );
    ''')

    # Safe column migrations for existing tables
    mr_cols = [r['name'] for r in cursor.execute("PRAGMA table_info(mentor_requests)").fetchall()]
    if 'domain' not in mr_cols:
        cursor.execute("ALTER TABLE mentor_requests ADD COLUMN domain TEXT DEFAULT ''")

    for tbl in ('projects', 'hackathons'):
        cols = [r['name'] for r in cursor.execute(f"PRAGMA table_info({tbl})").fetchall()]
        if 'invite_code' not in cols:
            cursor.execute(f"ALTER TABLE {tbl} ADD COLUMN invite_code TEXT")
        if 'budget' not in cols:
            cursor.execute(f"ALTER TABLE {tbl} ADD COLUMN budget TEXT DEFAULT ''")
        if 'is_zero_budget' not in cols:
            cursor.execute(f"ALTER TABLE {tbl} ADD COLUMN is_zero_budget INTEGER DEFAULT 0")
        if 'project_status' not in cols:
            cursor.execute(f"ALTER TABLE {tbl} ADD COLUMN project_status TEXT DEFAULT 'Active'")
        cursor.execute(f"CREATE UNIQUE INDEX IF NOT EXISTS idx_{tbl}_invite_code ON {tbl}(invite_code)")

    # Backfill invite_code and project_members for existing workspaces
    for tbl, mode in (('projects', 'college'), ('hackathons', 'hackathon')):
        rows = cursor.execute(f"SELECT id, user_id, invite_code FROM {tbl}").fetchall()
        for row in rows:
            if not row['invite_code']:
                code = generate_invite_code(conn)
                cursor.execute(f"UPDATE {tbl} SET invite_code = ? WHERE id = ?", (code, row['id']))
            cursor.execute(
                '''INSERT OR IGNORE INTO project_members (project_id, mode, user_id, role_title, is_leader)
                   VALUES (?, ?, ?, 'Team Leader', 1)''',
                (row['id'], mode, row['user_id'])
            )

    # Seed default admin only if no admin record exists
    admin_count = cursor.execute('SELECT COUNT(*) AS c FROM admins').fetchone()['c']
    if admin_count == 0:
        default_id = os.getenv('ADMIN_ID', 'admin')
        default_pw = os.getenv('ADMIN_PASSWORD', 'admin123')
        cursor.execute(
            'INSERT INTO admins (admin_id, password_hash) VALUES (?, ?)',
            (default_id, generate_password_hash(default_pw))
        )

    conn.commit()
    conn.close()
