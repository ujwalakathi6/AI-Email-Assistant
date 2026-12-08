import sqlite3

DB_NAME = "email_history.db"


# ==================================================
# DATABASE CONNECTION
# ==================================================

def get_connection():
    return sqlite3.connect(DB_NAME)


# ==================================================
# CREATE DATABASE TABLES
# ==================================================

def create_table():

    with get_connection() as conn:

        cur = conn.cursor()

        # Email history table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS emails (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recipient TEXT NOT NULL,
                subject TEXT,
                body TEXT,
                status TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # User registration table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Password reset table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS password_reset_codes (
                email TEXT PRIMARY KEY,
                code_hash TEXT NOT NULL,
                expires_at TEXT NOT NULL
            )
        """)

        # Add owner_username to older email databases if missing
        cur.execute("PRAGMA table_info(emails)")

        columns = [row[1] for row in cur.fetchall()]

        if "owner_username" not in columns:

            cur.execute("""
                ALTER TABLE emails
                ADD COLUMN owner_username TEXT NOT NULL DEFAULT ''
            """)

        conn.commit()


# ==================================================
# CREATE USER ACCOUNT
# ==================================================

def create_user(username, email, password_hash):

    with get_connection() as conn:

        cur = conn.cursor()

        cur.execute("""
            INSERT INTO users
            (username, email, password_hash)
            VALUES (?, ?, ?)
        """, (username, email, password_hash))

        # Assign old unowned email records to the first account
        cur.execute("""
            UPDATE emails
            SET owner_username = ?
            WHERE owner_username = ''
        """, (username,))

        conn.commit()


# ==================================================
# GET USER BY USERNAME
# ==================================================

def get_user_by_username(username):

    with get_connection() as conn:

        cur = conn.cursor()

        cur.execute("""
            SELECT username, email, password_hash
            FROM users
            WHERE username = ?
        """, (username,))

        return cur.fetchone()


# ==================================================
# GET USER BY EMAIL
# ==================================================

def get_user_by_email(email):

    with get_connection() as conn:

        cur = conn.cursor()

        cur.execute("""
            SELECT username, email, password_hash
            FROM users
            WHERE email = ?
        """, (email,))

        return cur.fetchone()


# ==================================================
# UPDATE PASSWORD
# ==================================================

def update_password(email, password_hash):

    with get_connection() as conn:

        cur = conn.cursor()

        cur.execute("""
            UPDATE users
            SET password_hash = ?
            WHERE email = ?
        """, (password_hash, email))

        conn.commit()


# ==================================================
# SAVE PASSWORD RESET CODE
# ==================================================

def set_reset_code(email, code_hash, expires_at):

    with get_connection() as conn:

        cur = conn.cursor()

        cur.execute("""
            INSERT OR REPLACE INTO password_reset_codes
            (email, code_hash, expires_at)
            VALUES (?, ?, ?)
        """, (email, code_hash, expires_at))

        conn.commit()


# ==================================================
# GET PASSWORD RESET CODE
# ==================================================

def get_reset_code(email):

    with get_connection() as conn:

        cur = conn.cursor()

        cur.execute("""
            SELECT code_hash, expires_at
            FROM password_reset_codes
            WHERE email = ?
        """, (email,))

        return cur.fetchone()


# ==================================================
# DELETE PASSWORD RESET CODE
# ==================================================

def delete_reset_code(email):

    with get_connection() as conn:

        cur = conn.cursor()

        cur.execute("""
            DELETE FROM password_reset_codes
            WHERE email = ?
        """, (email,))

        conn.commit()


# ==================================================
# SAVE EMAIL
# ==================================================

def save_email(
    recipient,
    subject,
    body,
    status,
    owner_username=""
):

    with get_connection() as conn:

        cur = conn.cursor()

        cur.execute("""
            INSERT INTO emails
            (
                recipient,
                subject,
                body,
                status,
                owner_username
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            recipient,
            subject,
            body,
            status,
            owner_username
        ))

        conn.commit()


# ==================================================
# GET EMAIL HISTORY
# ==================================================

def get_emails(owner_username=None):

    with get_connection() as conn:

        cur = conn.cursor()

        if owner_username:

            cur.execute("""
                SELECT
                    id,
                    recipient,
                    subject,
                    body,
                    status,
                    created_at
                FROM emails
                WHERE owner_username = ?
                ORDER BY id DESC
            """, (owner_username,))

        else:

            cur.execute("""
                SELECT
                    id,
                    recipient,
                    subject,
                    body,
                    status,
                    created_at
                FROM emails
                ORDER BY id DESC
            """)

        return cur.fetchall()


# ==================================================
# TEST DATABASE
# ==================================================

if __name__ == "__main__":

    try:

        create_table()

        print("Database connected successfully!")

        print("All tables created successfully!")

    except sqlite3.Error as error:

        print("Database error:", error)