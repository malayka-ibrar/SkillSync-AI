"""Creates the SkillSync database + a dedicated PostgreSQL user, and writes backend/.env.

Usage (from backend folder, venv active):   python scripts\\setup_db.py
It asks for your PostgreSQL *admin* ('postgres') password - the one you chose when installing PostgreSQL.
Nothing is sent anywhere; the admin password is not stored.
"""
import argparse
import getpass
import re
import secrets
import sys
from pathlib import Path
import psycopg2
from psycopg2 import sql

ROOT = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", type=int, default=5432)
    ap.add_argument("--admin-user", default="postgres")
    ap.add_argument("--admin-password", default=None)
    ap.add_argument("--db-name", default="skillsync")
    ap.add_argument("--db-user", default="skillsync_user")
    ap.add_argument("--db-password", default=None, help="default: randomly generated")
    ap.add_argument("--env-file", default=str(ROOT / ".env"))
    a = ap.parse_args()
    admin_pw = a.admin_password if a.admin_password is not None else getpass.getpass(f"Password for PostgreSQL user '{a.admin_user}': ")
    app_pw = a.db_password or secrets.token_urlsafe(18)
    try:
        conn = psycopg2.connect(host=a.host, port=a.port, user=a.admin_user, password=admin_pw, dbname="postgres")
    except psycopg2.OperationalError as e:
        print(f"\nCould not connect to PostgreSQL at {a.host}:{a.port} as '{a.admin_user}'.\n{str(e).strip()}\n"
              "Check: (1) the PostgreSQL service is running, (2) the port (default 5432), (3) the password.")
        sys.exit(1)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (a.db_user,))
    if cur.fetchone():
        cur.execute(sql.SQL("ALTER ROLE {} WITH LOGIN PASSWORD %s").format(sql.Identifier(a.db_user)), (app_pw,))
        print(f"User '{a.db_user}' already existed: password reset.")
    else:
        cur.execute(sql.SQL("CREATE ROLE {} WITH LOGIN PASSWORD %s").format(sql.Identifier(a.db_user)), (app_pw,))
        print(f"Created user '{a.db_user}'.")
    for name in (a.db_name, a.db_name + "_test"):  # the *_test database is used only by the automated tests
        cur.execute("SELECT 1 FROM pg_database WHERE datname=%s", (name,))
        if cur.fetchone():
            print(f"Database '{name}' already exists (kept).")
        else:
            cur.execute(sql.SQL("CREATE DATABASE {} OWNER {}").format(sql.Identifier(name), sql.Identifier(a.db_user)))
            print(f"Created database '{name}'.")
    cur.close(); conn.close()

    env_path = Path(a.env_file)
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    text = env_path.read_text(encoding="utf-8") if env_path.exists() else example
    url = f"postgresql+psycopg2://{a.db_user}:{app_pw}@{a.host}:{a.port}/{a.db_name}"

    def setkey(t, key, val):
        if re.search(rf"^{key}=.*$", t, re.M):
            return re.sub(rf"^{key}=.*$", lambda m: f"{key}={val}", t, flags=re.M)
        return t + f"\n{key}={val}\n"
    text = setkey(text, "DATABASE_URL", url)
    if "SECRET_KEY=change-me" in text or "SECRET_KEY=" not in text or "dev-only" in text:
        text = setkey(text, "SECRET_KEY", secrets.token_urlsafe(48))
    env_path.write_text(text, encoding="utf-8")
    print(f"Wrote {env_path}\nNext: alembic upgrade head")


if __name__ == "__main__":
    main()
