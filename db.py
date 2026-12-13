import secrets
import sqlite3
import string
from datetime import UTC, datetime, timedelta
from pathlib import Path

from config import DB_LOCATION


def get_conn():
    conn = sqlite3.connect(DB_LOCATION, timeout=10)
    conn.execute("PRAGMA busy_timeout = 10000")
    return conn


def _parse_datetime(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed


def init_db():
    Path(DB_LOCATION).parent.mkdir(parents=True, exist_ok=True)

    conn = get_conn()
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS links (
                code TEXT PRIMARY KEY,
                url TEXT NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL DEFAULT ''
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS banned_domains (
                domain TEXT PRIMARY KEY
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS rate_limits (
                client_key TEXT PRIMARY KEY,
                window_start TEXT NOT NULL,
                count INTEGER NOT NULL
            )
            """
        )
        columns = {row[1] for row in conn.execute("PRAGMA table_info(links)")}
        if "expires_at" not in columns:
            conn.execute(
                "ALTER TABLE links ADD COLUMN expires_at TEXT NOT NULL DEFAULT ''"
            )
        rows = conn.execute(
            "SELECT code, created_at FROM links "
            "WHERE expires_at IS NULL OR expires_at = ''"
        ).fetchall()
        for code, created_at in rows:
            created = _parse_datetime(created_at) or datetime.now(UTC)
            expires_at = (created + timedelta(days=30)).isoformat()
            conn.execute(
                "UPDATE links SET expires_at = ? WHERE code = ?",
                (expires_at, code),
            )
        conn.commit()
    finally:
        conn.close()


init_db()


def generate_code():
    allowed = string.ascii_letters + string.digits
    code_array = []

    for _ in range(6):
        code_array.append(secrets.choice(allowed))

    return "".join(code_array)


def save_link(url, max_attempts=10):
    purge_expired()
    conn = get_conn()
    now = datetime.now(UTC)
    created_at = now.isoformat()
    expires_at = (now + timedelta(days=30)).isoformat()

    try:
        for _ in range(max_attempts):
            code = generate_code()
            try:
                conn.execute(
                    "INSERT INTO links (code, url, created_at, expires_at) "
                    "VALUES (?, ?, ?, ?)",
                    (code, url, created_at, expires_at),
                )
                conn.commit()
                return code
            except sqlite3.IntegrityError:
                continue
    finally:
        conn.close()

    raise RuntimeError("Could not generate a unique short code.")


def _normalize_domain(domain):
    normalized = domain.strip().lower().rstrip(".")
    normalized = normalized.removeprefix("*.")
    return normalized.lstrip(".")


def _is_banned_domain(hostname):
    normalized = _normalize_domain(hostname)
    conn = get_conn()
    try:
        rows = conn.execute("SELECT domain FROM banned_domains").fetchall()
    except sqlite3.OperationalError:
        return False
    finally:
        conn.close()

    for (domain,) in rows:
        banned = _normalize_domain(domain)
        if banned and (normalized == banned or normalized.endswith("." + banned)):
            return True
    return False


def _is_expired(expires_at, created_at=None):
    expiry = _parse_datetime(expires_at)
    if expiry is None and created_at:
        created = _parse_datetime(created_at)
        if created is not None:
            expiry = created + timedelta(days=30)
    return expiry is not None and datetime.now(UTC) >= expiry


def get_link(code):
    conn = get_conn()
    try:
        return conn.execute(
            "SELECT url, created_at, expires_at FROM links WHERE code = ?",
            (code,),
        ).fetchone()
    finally:
        conn.close()


def purge_expired():
    """Delete expired links so codes/rows do not accumulate forever."""
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT code, created_at, expires_at FROM links"
        ).fetchall()
        expired = [
            code
            for code, created_at, expires_at in rows
            if _is_expired(expires_at, created_at)
        ]
        conn.executemany(
            "DELETE FROM links WHERE code = ?", [(code,) for code in expired]
        )
        conn.commit()
        return len(expired)
    finally:
        conn.close()


def check_rate_limit(client_key, limit, window_seconds):
    """Fixed-window counter in SQLite (survives restarts, cheap on a Pi).

    Returns (allowed, retry_after_seconds). A limit <= 0 disables limiting.
    """
    if limit <= 0 or window_seconds <= 0:
        return True, 0

    now = datetime.now(UTC)
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT window_start, count FROM rate_limits WHERE client_key = ?",
            (client_key,),
        ).fetchone()
        if row is None:
            conn.execute(
                "INSERT INTO rate_limits (client_key, window_start, count) "
                "VALUES (?, ?, 1)",
                (client_key, now.isoformat()),
            )
            conn.commit()
            return True, 0

        window_start, count = row
        start = _parse_datetime(window_start)
        if start is None or now >= start + timedelta(seconds=window_seconds):
            conn.execute(
                "UPDATE rate_limits SET window_start = ?, count = 1 "
                "WHERE client_key = ?",
                (now.isoformat(), client_key),
            )
            conn.commit()
            return True, 0

        if count >= limit:
            retry_after = (start + timedelta(seconds=window_seconds) - now)
            return False, max(1, int(retry_after.total_seconds()))

        conn.execute(
            "UPDATE rate_limits SET count = count + 1 WHERE client_key = ?",
            (client_key,),
        )
        conn.commit()
        return True, 0
    finally:
        conn.close()
