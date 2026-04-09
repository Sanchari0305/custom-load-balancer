"""SQLite-backed storage for metrics, health history, and admin settings."""

import sqlite3
import threading
from pathlib import Path


class MetricsStore:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(self.path, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self):
        with self._lock, self._connect() as connection:
            cursor = connection.cursor()
            cursor.executescript(
                """
                CREATE TABLE IF NOT EXISTS traffic_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    component TEXT NOT NULL,
                    backend TEXT NOT NULL,
                    path TEXT NOT NULL,
                    status_code INTEGER NOT NULL,
                    client TEXT NOT NULL,
                    route_name TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS rate_limit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    component TEXT NOT NULL,
                    path TEXT NOT NULL,
                    client TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS health_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    backend TEXT NOT NULL,
                    healthy INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS backend_admin (
                    name TEXT PRIMARY KEY,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    weight INTEGER NOT NULL DEFAULT 1
                );

                CREATE TABLE IF NOT EXISTS runtime_config (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    severity TEXT NOT NULL,
                    source TEXT NOT NULL,
                    title TEXT NOT NULL,
                    detail TEXT NOT NULL
                );
                """
            )
            try:
                cursor.execute("ALTER TABLE backend_admin ADD COLUMN weight INTEGER NOT NULL DEFAULT 1")
            except sqlite3.OperationalError:
                pass
            connection.commit()

    def seed_backends(self, backends):
        with self._lock, self._connect() as connection:
            connection.executemany(
                "INSERT OR IGNORE INTO backend_admin (name, enabled, weight) VALUES (?, 1, ?)",
                [(backend["name"], int(backend.get("weight", 1))) for backend in backends],
            )
            connection.commit()

    def load_backend_admin(self):
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                "SELECT name, enabled, weight FROM backend_admin"
            ).fetchall()
            return {
                row["name"]: {
                    "enabled": bool(row["enabled"]),
                    "weight": int(row["weight"]),
                }
                for row in rows
            }

    def set_backend_enabled(self, name, enabled):
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                UPDATE backend_admin
                SET enabled=?
                WHERE name=?
                """,
                (int(enabled), name),
            )
            connection.commit()

    def set_backend_weight(self, name, weight):
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                UPDATE backend_admin
                SET weight=?
                WHERE name=?
                """,
                (int(weight), name),
            )
            connection.commit()

    def load_runtime_config(self, defaults):
        with self._lock, self._connect() as connection:
            rows = connection.execute("SELECT key, value FROM runtime_config").fetchall()
            values = dict(defaults)
            for row in rows:
                if row["key"] not in defaults:
                    values[row["key"]] = row["value"]
                    continue
                default_value = defaults[row["key"]]
                if isinstance(default_value, int):
                    values[row["key"]] = int(row["value"])
                else:
                    values[row["key"]] = row["value"]
            return values

    def set_runtime_config(self, values):
        with self._lock, self._connect() as connection:
            connection.executemany(
                """
                INSERT INTO runtime_config (key, value)
                VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value=excluded.value
                """,
                [(key, str(value)) for key, value in values.items()],
            )
            connection.commit()

    def record_traffic(self, payload):
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                INSERT INTO traffic_events (component, backend, path, status_code, client, route_name)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.get("component", "unknown"),
                    payload.get("backend", "none"),
                    payload.get("path", "/"),
                    int(payload.get("status_code", 0)),
                    payload.get("client", "unknown"),
                    payload.get("route_name") or "unspecified",
                ),
            )
            connection.commit()

    def record_rate_limit(self, payload):
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                INSERT INTO rate_limit_events (component, path, client)
                VALUES (?, ?, ?)
                """,
                (
                    payload.get("component", "l7"),
                    payload.get("path", "/"),
                    payload.get("client", "unknown"),
                ),
            )
            connection.commit()

    def record_health_change(self, backend, healthy):
        with self._lock, self._connect() as connection:
            connection.execute(
                "INSERT INTO health_events (backend, healthy) VALUES (?, ?)",
                (backend, int(healthy)),
            )
            connection.commit()

    def clear_runtime_metrics(self):
        with self._lock, self._connect() as connection:
            connection.executescript(
                """
                DELETE FROM traffic_events;
                DELETE FROM rate_limit_events;
                DELETE FROM health_events;
                DELETE FROM alerts;
                """
            )
            connection.commit()

    def record_alert(self, severity, source, title, detail):
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                INSERT INTO alerts (severity, source, title, detail)
                VALUES (?, ?, ?, ?)
                """,
                (severity, source, title, detail),
            )
            connection.commit()

    def fetch_aggregates(self):
        with self._lock, self._connect() as connection:
            return {
                "component_requests": self._key_value_query(
                    connection,
                    "SELECT component AS key, COUNT(*) AS total FROM traffic_events GROUP BY component",
                ),
                "backend_requests": self._key_value_query(
                    connection,
                    "SELECT backend AS key, COUNT(*) AS total FROM traffic_events GROUP BY backend",
                ),
                "route_requests": self._key_value_query(
                    connection,
                    "SELECT route_name AS key, COUNT(*) AS total FROM traffic_events GROUP BY route_name",
                ),
                "status_code_counts": self._key_value_query(
                    connection,
                    "SELECT CAST(status_code AS TEXT) AS key, COUNT(*) AS total FROM traffic_events GROUP BY status_code",
                ),
                "rate_limit_hits": connection.execute(
                    "SELECT COUNT(*) AS total FROM rate_limit_events"
                ).fetchone()["total"],
                "traffic_points": self._fetch_traffic_points(connection),
                "stored_records": {
                    "traffic_events": connection.execute(
                        "SELECT COUNT(*) AS total FROM traffic_events"
                    ).fetchone()["total"],
                    "rate_limit_events": connection.execute(
                        "SELECT COUNT(*) AS total FROM rate_limit_events"
                    ).fetchone()["total"],
                    "health_events": connection.execute(
                        "SELECT COUNT(*) AS total FROM health_events"
                    ).fetchone()["total"],
                    "alerts": connection.execute(
                        "SELECT COUNT(*) AS total FROM alerts"
                    ).fetchone()["total"],
                },
            }

    def fetch_recent_alerts(self, limit=20):
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                """
                SELECT created_at, severity, source, title, detail
                FROM alerts
                ORDER BY id DESC
                LIMIT ?
                """,
                (int(limit),),
            ).fetchall()
            return [dict(row) for row in rows]

    def fetch_request_logs(self, limit=40, component=None, backend=None, status_code=None, path_query=None):
        conditions = []
        parameters = []

        if component:
            conditions.append("component = ?")
            parameters.append(component)
        if backend:
            conditions.append("backend = ?")
            parameters.append(backend)
        if status_code:
            conditions.append("status_code = ?")
            parameters.append(int(status_code))
        if path_query:
            conditions.append("path LIKE ?")
            parameters.append(f"%{path_query}%")

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        query = f"""
            SELECT created_at, component, backend, path, status_code, client, route_name
            FROM traffic_events
            {where_clause}
            ORDER BY id DESC
            LIMIT ?
        """
        parameters.append(int(limit))

        with self._lock, self._connect() as connection:
            rows = connection.execute(query, parameters).fetchall()
            return [dict(row) for row in rows]

    def _key_value_query(self, connection, query):
        rows = connection.execute(query).fetchall()
        return {row["key"]: row["total"] for row in rows}

    def _fetch_traffic_points(self, connection):
        rows = connection.execute(
            """
            SELECT strftime('%H:%M', created_at) AS label, COUNT(*) AS total
            FROM traffic_events
            GROUP BY label
            ORDER BY label DESC
            LIMIT 8
            """
        ).fetchall()
        rows = list(reversed(rows))
        return [{"label": row["label"], "total": row["total"]} for row in rows]
