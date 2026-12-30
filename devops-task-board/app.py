
import json
import logging
import os
import sys
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import psycopg
from psycopg.rows import dict_row

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    stream=sys.stdout,
)

logger = logging.getLogger("devops-task-board")
ROOT = Path(__file__).resolve().parent

DB_READY = threading.Event()


def connect_db():
    """Connect to PostgreSQL using environment variables."""
    required = (
        "DB_HOST",
        "DB_NAME",
        "DB_USER",
        "DB_PASSWORD",
    )

    missing = [
        name for name in required
        if not os.environ.get(name)
    ]

    if missing:
        raise RuntimeError(
            "Missing required database configuration: "
            + ", ".join(missing)
        )

    return psycopg.connect(
        host=os.environ["DB_HOST"],
        port=int(os.environ.get("DB_PORT", "5432")),
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        sslmode=os.environ.get("DB_SSLMODE", "require"),
        connect_timeout=3,
        row_factory=dict_row,
    )


def initialize_database():
    """Retry database initialization until it succeeds."""
    while not DB_READY.is_set():
        try:
            with connect_db() as conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS tasks (
                        id BIGSERIAL PRIMARY KEY,
                        title VARCHAR(120) NOT NULL,
                        done BOOLEAN NOT NULL DEFAULT FALSE
                    )
                    """
                )

            DB_READY.set()
            logger.info("Database initialized successfully")
            return

        except Exception as exc:
            logger.warning(
                "Database initialization failed (%s); "
                "retrying in 5 seconds",
                type(exc).__name__,
            )
            time.sleep(5)


def timestamp():
    return datetime.now(timezone.utc).isoformat()


class Handler(BaseHTTPRequestHandler):

    def log_message(self, fmt, *args):
        logger.info(
            "%s %s",
            self.address_string(),
            fmt % args,
        )

    def send_bytes(
        self,
        code,
        body,
        content_type="application/json; charset=utf-8",
    ):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def respond(self, code, obj):
        self.send_bytes(
            code,
            json.dumps(obj).encode("utf-8"),
        )

    def database_error(self, exc):
        logger.error(
            "Database operation failed (%s)",
            type(exc).__name__,
        )
        return self.respond(
            503,
            {"error": "Database temporarily unavailable"},
        )

    def read_json(self):
        try:
            size = int(self.headers.get("Content-Length", "0"))

            if not 0 < size <= 4096:
                return None

            obj = json.loads(self.rfile.read(size))
            return obj if isinstance(obj, dict) else None

        except (ValueError, json.JSONDecodeError):
            return None

    def do_GET(self):
        path = urlparse(self.path).path

        # Liveness: the application process is running.
        if path == "/healthcheck":
            return self.respond(
                200,
                {
                    "status": "healthy",
                    "timestamp": timestamp(),
                },
            )

        # Readiness: PostgreSQL must be reachable.
        if path == "/readyz":
            try:
                with connect_db() as conn:
                    conn.execute("SELECT 1")

                return self.respond(
                    200,
                    {
                        "status": "ready",
                        "timestamp": timestamp(),
                    },
                )

            except Exception as exc:
                logger.warning(
                    "Readiness check failed (%s)",
                    type(exc).__name__,
                )
                return self.respond(
                    503,
                    {
                        "status": "not ready",
                        "timestamp": timestamp(),
                    },
                )

        # Return all tasks from PostgreSQL.
        if path == "/api/tasks":
            try:
                with connect_db() as conn:
                    rows = conn.execute(
                        """
                        SELECT id, title, done
                        FROM tasks
                        ORDER BY id
                        """
                    ).fetchall()

                return self.respond(200, {"tasks": rows})

            except Exception as exc:
                return self.database_error(exc)

        # Serve the existing frontend files.
        files = {
            "/": ("index.html", "text/html; charset=utf-8"),
            "/static/styles.css": (
                "static/styles.css",
                "text/css; charset=utf-8",
            ),
            "/static/app.js": (
                "static/app.js",
                "application/javascript; charset=utf-8",
            ),
            "/static/images/logo.svg": (
                "static/images/logo.svg",
                "image/svg+xml",
            ),
            "/static/images/empty-state.svg": (
                "static/images/empty-state.svg",
                "image/svg+xml",
            ),
        }

        if path not in files:
            return self.respond(404, {"error": "Not found"})

        filename, content_type = files[path]

        try:
            body = (ROOT / filename).read_bytes()
        except OSError:
            return self.respond(404, {"error": "Not found"})

        return self.send_bytes(200, body, content_type)

    def do_POST(self):
        if urlparse(self.path).path != "/api/tasks":
            return self.respond(404, {"error": "Not found"})

        obj = self.read_json()
        title = obj.get("title") if obj else None

        if (
            not isinstance(title, str)
            or not title.strip()
            or len(title.strip()) > 120
        ):
            return self.respond(
                400,
                {"error": "Title must contain 1–120 characters"},
            )

        try:
            with connect_db() as conn:
                task = conn.execute(
                    """
                    INSERT INTO tasks (title, done)
                    VALUES (%s, %s)
                    RETURNING id, title, done
                    """,
                    (title.strip(), False),
                ).fetchone()

            logger.info("Created task id=%s", task["id"])
            return self.respond(201, task)

        except Exception as exc:
            return self.database_error(exc)

    def do_PATCH(self):
        path = urlparse(self.path).path

        if not path.startswith("/api/tasks/"):
            return self.respond(404, {"error": "Not found"})

        try:
            task_id = int(path.rsplit("/", 1)[-1])
            if task_id <= 0:
                raise ValueError()
        except ValueError:
            return self.respond(404, {"error": "Not found"})

        obj = self.read_json()

        if not obj or not isinstance(obj.get("done"), bool):
            return self.respond(
                400,
                {"error": "done must be boolean"},
            )

        try:
            with connect_db() as conn:
                task = conn.execute(
                    """
                    UPDATE tasks
                    SET done = %s
                    WHERE id = %s
                    RETURNING id, title, done
                    """,
                    (obj["done"], task_id),
                ).fetchone()

            if task is None:
                return self.respond(404, {"error": "Task not found"})

            return self.respond(200, task)

        except Exception as exc:
            return self.database_error(exc)

    def do_DELETE(self):
        path = urlparse(self.path).path

        if not path.startswith("/api/tasks/"):
            return self.respond(404, {"error": "Not found"})

        try:
            task_id = int(path.rsplit("/", 1)[-1])
            if task_id <= 0:
                raise ValueError()
        except ValueError:
            return self.respond(404, {"error": "Not found"})

        try:
            with connect_db() as conn:
                deleted = conn.execute(
                    """
                    DELETE FROM tasks
                    WHERE id = %s
                    RETURNING id
                    """,
                    (task_id,),
                ).fetchone()

            if deleted is None:
                return self.respond(404, {"error": "Task not found"})

            return self.respond(200, {"deleted": task_id})

        except Exception as exc:
            return self.database_error(exc)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))

    threading.Thread(
        target=initialize_database,
        name="database-initializer",
        daemon=True,
    ).start()

    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)

    logger.info("DevOps Task Board listening on port %s", port)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
