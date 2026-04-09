"""Monitoring server with health checks, persistent metrics, and admin controls."""

import json
import queue
import secrets
import threading
import time
from collections import deque
from datetime import datetime
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
from urllib import request as urlrequest

from monitoring.ai_ops import AIOpsEngine
from monitoring.storage import MetricsStore
from shared import config
from shared.logging_utils import log_event


SESSION_COOKIE_NAME = "traffic_session"
SESSIONS = {}
SESSIONS_LOCK = threading.Lock()


class EventBroker:
    def __init__(self):
        self._subscribers = set()
        self._lock = threading.Lock()

    def subscribe(self):
        subscriber = queue.Queue()
        with self._lock:
            self._subscribers.add(subscriber)
        return subscriber

    def unsubscribe(self, subscriber):
        with self._lock:
            self._subscribers.discard(subscriber)

    def publish(self, payload):
        with self._lock:
            subscribers = list(self._subscribers)
        for subscriber in subscribers:
            try:
                subscriber.put_nowait(payload)
            except Exception:
                continue


class MonitoringState:
    def __init__(self, store):
        self.started_at = time.time()
        self.lock = threading.Lock()
        self.store = store
        self.store.seed_backends(config.SERVICES)

        admin_states = self.store.load_backend_admin()
        runtime_defaults = {
            "rate_limit_window_seconds": config.RATE_LIMIT_WINDOW_SECONDS,
            "rate_limit_max_requests": config.RATE_LIMIT_MAX_REQUESTS,
            "l4_strategy": "round_robin",
            "l7_strategy": "round_robin",
        }
        self.runtime_config = self.store.load_runtime_config(runtime_defaults)
        self.backends = {
            service["name"]: {
                "name": service["name"],
                "display_name": service["display_name"],
                "host": service["host"],
                "port": service["port"],
                "role": service["role"],
                "team_module": service["team_module"],
                "theme": service["theme"],
                "healthy": False,
                "enabled": admin_states.get(service["name"], {}).get("enabled", True),
                "weight": admin_states.get(service["name"], {}).get("weight", service["weight"]),
                "active_connections": 0,
                "last_checked": None,
                "last_changed": None,
                "success_streak": 0,
                "failure_streak": 0,
            }
            for service in config.SERVICES
        }
        self.recent_events = deque(maxlen=30)

    def _append_event(self, event):
        self.recent_events.appendleft(event)
        EVENT_BROKER.publish(
            {
                "type": event.get("type", "update"),
                "timestamp": event.get("timestamp"),
                "summary": event.get("title") or event.get("message") or event.get("backend") or "platform-update",
            }
        )

    def record_traffic(self, payload):
        self.store.record_traffic(payload)
        with self.lock:
            event = {
                "timestamp": datetime.now().strftime("%H:%M:%S"),
                "type": "traffic",
                "component": payload.get("component", "unknown"),
                "backend": payload.get("backend", "none"),
                "route_name": payload.get("route_name") or "unspecified",
                "path": payload.get("path", "/"),
                "status_code": payload.get("status_code", 0),
                "client": payload.get("client", "unknown"),
            }
            self._append_event(event)
            if int(payload.get("status_code", 0)) >= 500:
                self.store.record_alert(
                    "high",
                    "traffic",
                    "Server error response detected",
                    f"Path {payload.get('path', '/')} returned status {payload.get('status_code', 0)} via {payload.get('backend', 'unknown')}.",
                )

    def record_rate_limit(self, payload):
        self.store.record_rate_limit(payload)
        with self.lock:
            event = {
                "timestamp": datetime.now().strftime("%H:%M:%S"),
                "type": "rate-limit",
                "component": payload.get("component", "l7"),
                "path": payload.get("path", "/"),
                "client": payload.get("client", "unknown"),
            }
            self._append_event(event)
            self.store.record_alert(
                "medium",
                "rate-limit",
                "Rate limit threshold triggered",
                f"Client {payload.get('client', 'unknown')} was throttled on {payload.get('path', '/')}.",
            )

    def update_health(self, service_name, healthy):
        with self.lock:
            backend = self.backends[service_name]
            previous = backend["healthy"]
            backend["healthy"] = healthy
            backend["last_checked"] = datetime.now().strftime("%H:%M:%S")
            if healthy:
                backend["success_streak"] += 1
                backend["failure_streak"] = 0
            else:
                backend["failure_streak"] += 1
                backend["success_streak"] = 0
            if previous != healthy:
                backend["last_changed"] = backend["last_checked"]
                self.store.record_health_change(service_name, healthy)
                event = {
                    "timestamp": backend["last_checked"],
                    "type": "health",
                    "backend": service_name,
                    "healthy": healthy,
                }
                self._append_event(event)
                self.store.record_alert(
                    "info" if healthy else "high",
                    "health-check",
                    f"{service_name} {'recovered' if healthy else 'became unhealthy'}",
                    f"Backend {service_name} is now {'healthy' if healthy else 'unhealthy'} according to the monitor.",
                )

    def update_backend_activity(self, service_name, delta):
        if service_name not in self.backends:
            return
        with self.lock:
            backend = self.backends[service_name]
            backend["active_connections"] = max(0, backend["active_connections"] + int(delta))

    def set_backend_enabled(self, service_name, enabled):
        if service_name not in self.backends:
            raise KeyError(service_name)
        with self.lock:
            self.backends[service_name]["enabled"] = enabled
            self.backends[service_name]["last_changed"] = datetime.now().strftime("%H:%M:%S")
            self.store.set_backend_enabled(service_name, enabled)
            event = {
                "timestamp": self.backends[service_name]["last_changed"],
                "type": "admin",
                "backend": service_name,
                "enabled": enabled,
            }
            self._append_event(event)
            self.store.record_alert(
                "medium",
                "admin",
                f"{service_name} {'enabled' if enabled else 'disabled'}",
                f"An administrator {'enabled' if enabled else 'disabled'} backend {service_name}.",
            )

    def set_backend_weight(self, service_name, weight):
        if service_name not in self.backends:
            raise KeyError(service_name)
        weight = max(1, int(weight))
        with self.lock:
            self.backends[service_name]["weight"] = weight
            self.backends[service_name]["last_changed"] = datetime.now().strftime("%H:%M:%S")
            self.store.set_backend_weight(service_name, weight)
            event = {
                "timestamp": self.backends[service_name]["last_changed"],
                "type": "weight",
                "backend": service_name,
                "weight": weight,
            }
            self._append_event(event)
            self.store.record_alert(
                "info",
                "weight",
                f"{service_name} weight updated",
                f"Backend {service_name} weight was set to {weight}.",
            )

    def update_runtime_config(self, values):
        allowed_strategies = {"round_robin", "weighted_round_robin", "least_connections"}
        normalized = {
            "rate_limit_window_seconds": max(1, int(values["rate_limit_window_seconds"])),
            "rate_limit_max_requests": max(1, int(values["rate_limit_max_requests"])),
            "l4_strategy": values["l4_strategy"],
            "l7_strategy": values["l7_strategy"],
        }
        if normalized["l4_strategy"] not in allowed_strategies or normalized["l7_strategy"] not in allowed_strategies:
            raise ValueError("Unsupported strategy")
        with self.lock:
            self.runtime_config.update(normalized)
            self.store.set_runtime_config(self.runtime_config)
            event = {
                "timestamp": datetime.now().strftime("%H:%M:%S"),
                "type": "runtime-config",
                **normalized,
            }
            self._append_event(event)
            self.store.record_alert(
                "info",
                "runtime-config",
                "Runtime configuration changed",
                (
                    f"L4 strategy: {normalized['l4_strategy']}, L7 strategy: {normalized['l7_strategy']}, "
                    f"rate limit: {normalized['rate_limit_max_requests']} requests per {normalized['rate_limit_window_seconds']} seconds."
                ),
            )

    def reset_metrics(self):
        with self.lock:
            self.store.clear_runtime_metrics()
            self.started_at = time.time()
            self.recent_events.clear()
            for backend in self.backends.values():
                backend["active_connections"] = 0
            event = {
                "timestamp": datetime.now().strftime("%H:%M:%S"),
                "type": "admin-reset",
                "message": "Persistent metrics were reset from the dashboard.",
            }
            self._append_event(event)

    def snapshot(self):
        aggregates = self.store.fetch_aggregates()
        component_requests = {"l4": 0, "l7": 0}
        component_requests.update(aggregates["component_requests"])

        backend_requests = {service["name"]: 0 for service in config.SERVICES}
        backend_requests.update(aggregates["backend_requests"])

        with self.lock:
            return {
                "uptime_seconds": int(time.time() - self.started_at),
                "component_requests": component_requests,
                "backend_requests": backend_requests,
                "route_requests": aggregates["route_requests"],
                "status_code_counts": aggregates["status_code_counts"],
                "rate_limit_hits": aggregates["rate_limit_hits"],
                "backends": list(self.backends.values()),
                "routes": config.L7_ROUTES,
                "l4_pool": config.L4_BACKEND_POOL,
                "recent_events": list(self.recent_events),
                "runtime_config": dict(self.runtime_config),
                "analytics": {
                    "traffic_points": aggregates["traffic_points"],
                    "stored_records": aggregates["stored_records"],
                },
                "available_strategies": [
                    "round_robin",
                    "weighted_round_robin",
                    "least_connections",
                ],
            }


STORE = MetricsStore(config.DATABASE_PATH)
STATE = MonitoringState(STORE)
AI_ENGINE = AIOpsEngine()
EVENT_BROKER = EventBroker()


def _create_session():
    token = secrets.token_hex(24)
    with SESSIONS_LOCK:
        SESSIONS[token] = time.time()
    return token


def _clear_session(token):
    if not token:
        return
    with SESSIONS_LOCK:
        SESSIONS.pop(token, None)


def _session_token(headers):
    cookie_header = headers.get("Cookie", "")
    if not cookie_header:
        return None
    cookie = SimpleCookie()
    cookie.load(cookie_header)
    entry = cookie.get(SESSION_COOKIE_NAME)
    return entry.value if entry else None


def _is_authenticated(headers):
    token = _session_token(headers)
    if not token:
        return False
    with SESSIONS_LOCK:
        return token in SESSIONS


def _probe_service(service):
    url = f"http://{service['host']}:{service['port']}/health"
    try:
        with urlrequest.urlopen(url, timeout=1.5) as response:
            return response.status == 200
    except Exception:
        return False


def health_check_loop():
    while True:
        for service in config.SERVICES:
            STATE.update_health(service["name"], _probe_service(service))
        time.sleep(config.HEALTH_CHECK_INTERVAL)


def _login_html():
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Traffic Admin Login</title>
  <style>
    body {{
      margin: 0;
      min-height: 100vh;
      display: grid;
      place-items: center;
      font-family: "Trebuchet MS", "Segoe UI", sans-serif;
      background:
        radial-gradient(circle at top left, rgba(192, 86, 33, 0.2), transparent 28%),
        radial-gradient(circle at bottom right, rgba(21, 115, 71, 0.15), transparent 25%),
        linear-gradient(135deg, #fbf6ef, #e9f7f2 60%, #fff5e8);
      color: #1f2933;
    }}
    .card {{
      width: min(420px, calc(100vw - 40px));
      background: rgba(255, 255, 255, 0.9);
      border-radius: 26px;
      padding: 28px;
      box-shadow: 0 20px 50px rgba(31, 41, 51, 0.15);
    }}
    h1 {{
      margin: 0 0 10px;
      font-family: Georgia, "Times New Roman", serif;
    }}
    p {{
      color: #52606d;
      line-height: 1.55;
    }}
    label {{
      display: block;
      margin-top: 14px;
      margin-bottom: 6px;
      color: #52606d;
    }}
    input {{
      width: 100%;
      padding: 12px;
      border-radius: 14px;
      border: 1px solid rgba(31, 41, 51, 0.15);
      font-size: 1rem;
    }}
    button {{
      width: 100%;
      margin-top: 18px;
      padding: 12px;
      border: 0;
      border-radius: 14px;
      background: #c05621;
      color: white;
      font-weight: 700;
      cursor: pointer;
    }}
  </style>
</head>
<body>
  <div class="card">
    <h1>Traffic Admin Console</h1>
    <p>Sign in to access backend controls, strategy switching, and runtime configuration. Use <code>/presentation</code> for a screenshot-friendly public view.</p>
    <label for="username">Username</label>
    <input id="username" value="{config.ADMIN_USERNAME}">
    <label for="password">Password</label>
    <input id="password" type="password" placeholder="Enter admin password">
    <button onclick="login()">Sign In</button>
    <p id="feedback"></p>
  </div>
  <script>
    async function login() {{
      const response = await fetch('/api/admin/login', {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{
          username: document.getElementById('username').value,
          password: document.getElementById('password').value
        }})
      }});
      const result = await response.json();
      if (response.ok) {{
        window.location.href = '/dashboard';
      }} else {{
        document.getElementById('feedback').textContent = result.error || 'Login failed';
      }}
    }}
  </script>
</body>
</html>"""


def _dashboard_html(presentation=False):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Traffic Command Center</title>
  <style>
    :root {{
      --paper: #f4efe7;
      --ink: #1f2933;
      --muted: #52606d;
      --panel: rgba(255, 255, 255, 0.88);
      --accent: #c05621;
      --accent-soft: #fef3c7;
      --green: #157347;
      --red: #b42318;
      --shadow: 0 18px 40px rgba(31, 41, 51, 0.14);
      --border: rgba(31, 41, 51, 0.08);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      font-family: "Trebuchet MS", "Segoe UI", sans-serif;
      color: var(--ink);
      background:
        radial-gradient(circle at top left, rgba(192, 86, 33, 0.18), transparent 30%),
        radial-gradient(circle at bottom right, rgba(21, 115, 71, 0.14), transparent 28%),
        linear-gradient(135deg, #fcf7ef, #e7f7f3 55%, #fff7ed);
      padding: 26px;
    }}
    .shell {{
      max-width: 1280px;
      margin: 0 auto;
    }}
    .hero, .grid {{
      display: grid;
      gap: 18px;
    }}
    .hero {{
      grid-template-columns: 2fr 1fr;
      margin-bottom: 18px;
    }}
    .grid {{
      grid-template-columns: repeat(2, minmax(0, 1fr));
      margin-bottom: 18px;
    }}
    .panel {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 24px;
      box-shadow: var(--shadow);
      padding: 22px;
      backdrop-filter: blur(8px);
    }}
    h1, h2 {{
      margin: 0 0 10px;
      font-family: Georgia, "Times New Roman", serif;
    }}
    h1 {{
      font-size: 2.4rem;
      line-height: 1.04;
    }}
    p {{
      margin: 0 0 10px;
      color: var(--muted);
      line-height: 1.55;
    }}
    .stat-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(155px, 1fr));
      gap: 14px;
      margin-top: 18px;
    }}
    .stat {{
      padding: 16px;
      border-radius: 18px;
      background: rgba(255, 255, 255, 0.92);
      border: 1px solid var(--border);
    }}
    .stat strong {{
      display: block;
      font-size: 1.8rem;
      color: var(--accent);
      margin-top: 6px;
    }}
    .pill {{
      display: inline-block;
      padding: 5px 10px;
      border-radius: 999px;
      background: rgba(31, 41, 51, 0.06);
      font-size: 0.88rem;
      margin-right: 8px;
      margin-bottom: 8px;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 0.95rem;
    }}
    th, td {{
      text-align: left;
      padding: 10px 8px;
      border-bottom: 1px solid rgba(31, 41, 51, 0.08);
      vertical-align: top;
    }}
    .healthy {{
      color: var(--green);
      font-weight: 700;
    }}
    .unhealthy {{
      color: var(--red);
      font-weight: 700;
    }}
    .disabled {{
      color: var(--muted);
      font-weight: 700;
    }}
    .admin-controls {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 12px;
      margin-top: 12px;
    }}
    label {{
      display: block;
      font-size: 0.9rem;
      color: var(--muted);
      margin-bottom: 6px;
    }}
    input {{
      width: 100%;
      padding: 10px 12px;
      border-radius: 12px;
      border: 1px solid rgba(31, 41, 51, 0.15);
      font-size: 0.95rem;
    }}
    button {{
      padding: 9px 12px;
      border: 0;
      border-radius: 12px;
      cursor: pointer;
      font-weight: 700;
      background: var(--accent);
      color: white;
    }}
    button.secondary {{
      background: #334e68;
    }}
    button.ghost {{
      background: rgba(31, 41, 51, 0.08);
      color: var(--ink);
    }}
    select {{
      width: 100%;
      padding: 10px 12px;
      border-radius: 12px;
      border: 1px solid rgba(31, 41, 51, 0.15);
      font-size: 0.95rem;
      background: white;
    }}
    .actions {{
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      margin-top: 12px;
    }}
    .bar-list {{
      display: grid;
      gap: 12px;
      margin-top: 14px;
    }}
    .bar-row {{
      display: grid;
      grid-template-columns: 160px 1fr 56px;
      gap: 12px;
      align-items: center;
    }}
    .bar-track {{
      height: 12px;
      border-radius: 999px;
      background: rgba(31, 41, 51, 0.08);
      overflow: hidden;
    }}
    .bar-fill {{
      height: 100%;
      border-radius: 999px;
      background: linear-gradient(90deg, #c05621, #f59e0b);
    }}
    .events {{
      display: grid;
      gap: 10px;
      margin-top: 12px;
    }}
    .event {{
      padding: 12px 14px;
      border-radius: 14px;
      background: rgba(255, 255, 255, 0.84);
      border: 1px solid var(--border);
      color: var(--muted);
      overflow-wrap: anywhere;
      font-size: 0.92rem;
    }}
    .chart-wrap {{
      margin-top: 12px;
      background: rgba(255, 255, 255, 0.82);
      border: 1px solid var(--border);
      border-radius: 18px;
      padding: 10px;
    }}
    svg {{
      width: 100%;
      height: 220px;
    }}
    code {{
      background: rgba(31, 41, 51, 0.07);
      border-radius: 999px;
      padding: 2px 6px;
    }}
    .inline-actions {{
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
    }}
    @media (max-width: 960px) {{
      .hero, .grid, .admin-controls {{
        grid-template-columns: 1fr;
      }}
      .bar-row {{
        grid-template-columns: 1fr;
      }}
    }}
  </style>
</head>
<body>
  <div class="shell">
    <section class="hero">
      <div class="panel">
        <h1>{'Traffic Presentation View' if presentation else 'Traffic Command Center'}</h1>
        <p>{'Screenshot-friendly view for your PPT and demo.' if presentation else 'This upgraded dashboard now acts as the platform control plane. It stores metrics in SQLite, lets you disable services live, and tunes runtime settings without restarting the proxy.'}</p>
        <div class="actions">
          {'<a href="/dashboard"><button class="ghost">Back To Admin</button></a>' if presentation else '<a href="/presentation"><button class="ghost">Open Presentation View</button></a><button class="ghost" onclick="logout()">Logout</button>'}
        </div>
        <div class="stat-grid" id="stats"></div>
      </div>
      <div class="panel">
        <h2>Platform Ports</h2>
        <p><span class="pill">L4 {config.L4_PORT}</span><span class="pill">L7 {config.L7_PORT}</span><span class="pill">Dashboard {config.MONITOR_PORT}</span></p>
        <p>Use <code>?delay=3</code> on API routes to simulate longer requests and demonstrate least-connections balancing.</p>
        <p><strong>Database:</strong> <code>{config.DATABASE_PATH.name}</code></p>
        <p><strong>Admin user:</strong> <code>{config.ADMIN_USERNAME}</code></p>
        <p id="stream-status"><strong>Realtime stream:</strong> connecting...</p>
      </div>
    </section>

    <section class="grid">
      <div class="panel">
        <h2>AI Ops Summary</h2>
        <p id="ai-provider">AI provider status loading...</p>
        <div class="event" id="ai-summary">Generate the latest platform summary to see AI-powered operations insight.</div>
        <div class="inline-actions" style="margin-top: 12px;">
          <button onclick="refreshAiSummary()">Generate AI Summary</button>
        </div>
      </div>
      <div class="panel">
        <h2>AI Anomaly Detection</h2>
        <div id="ai-anomalies" class="events"></div>
      </div>
    </section>

    <section class="grid">
      <div class="panel">
        <h2>Alert Center</h2>
        <div id="alerts" class="events"></div>
      </div>
      <div class="panel" style="{'display:none;' if presentation else ''}">
        <h2>Request Explorer</h2>
        <div class="admin-controls">
          <div>
            <label for="log-component">Component</label>
            <select id="log-component">
              <option value="">All</option>
              <option value="l4">l4</option>
              <option value="l7">l7</option>
            </select>
          </div>
          <div>
            <label for="log-status">Status code</label>
            <input id="log-status" type="number" min="100" max="599" placeholder="e.g. 200">
          </div>
          <div>
            <label for="log-backend">Backend</label>
            <input id="log-backend" type="text" placeholder="e.g. api-service-a">
          </div>
          <div>
            <label for="log-path">Path contains</label>
            <input id="log-path" type="text" placeholder="/api">
          </div>
        </div>
        <div class="inline-actions" style="margin-top: 12px;">
          <button onclick="refreshLogs()">Search Logs</button>
        </div>
        <div class="event" style="margin-top: 12px;">
          <table>
            <thead>
              <tr><th>Time</th><th>Component</th><th>Backend</th><th>Path</th><th>Status</th></tr>
            </thead>
            <tbody id="log-body"></tbody>
          </table>
        </div>
      </div>
    </section>

    <section class="grid" style="{'display:none;' if presentation else ''}">
      <div class="panel">
        <h2>AI Chat Assistant</h2>
        <p>Ask the platform questions like “Why is traffic skewed?” or “Which backend is unhealthy?”</p>
        <label for="ai-question">Ask a question</label>
        <input id="ai-question" type="text" placeholder="Why is api-service-a getting more traffic?">
        <div class="inline-actions" style="margin-top: 12px;">
          <button onclick="askAi()">Ask AI</button>
        </div>
        <div class="event" id="ai-chat-response" style="margin-top: 12px;">AI answers will appear here.</div>
      </div>
      <div class="panel">
        <h2>AI Demo Tips</h2>
        <p>1. Generate the AI summary after making one live change.</p>
        <p>2. Ask the assistant why traffic changed or which strategy is active.</p>
        <p>3. Show that the platform can use OpenAI if an API key is configured, but still provides a local fallback for offline demos.</p>
      </div>
    </section>

    <section class="grid">
      <div class="panel">
        <h2>Backends, Weights, And Active Connections</h2>
        <table>
          <thead>
            <tr><th>Service</th><th>Status</th><th>Weight</th><th>Active</th><th>Requests</th><th style="{'display:none;' if presentation else ''}">Action</th></tr>
          </thead>
          <tbody id="backend-body"></tbody>
        </table>
      </div>
      <div class="panel">
        <h2>Runtime Controls</h2>
        <p>Change request throttling and balancing strategies without restarting the platform.</p>
        <div class="admin-controls" style="{'display:none;' if presentation else ''}">
          <div>
            <label for="limit-window">Rate limit window (seconds)</label>
            <input id="limit-window" type="number" min="1">
          </div>
          <div>
            <label for="limit-max">Max requests per window</label>
            <input id="limit-max" type="number" min="1">
          </div>
          <div>
            <label for="l4-strategy">L4 balancing strategy</label>
            <select id="l4-strategy"></select>
          </div>
          <div>
            <label for="l7-strategy">L7 balancing strategy</label>
            <select id="l7-strategy"></select>
          </div>
        </div>
        <div class="inline-actions" style="margin-top: 14px; {'display:none;' if presentation else ''}">
          <button onclick="saveRuntimeConfig()">Save Runtime Settings</button>
          <button class="secondary" onclick="resetMetrics()">Reset Metrics</button>
        </div>
        <p id="runtime-feedback" style="margin-top: 12px;"></p>
      </div>
    </section>

    <section class="grid">
      <div class="panel">
        <h2>Traffic Charts</h2>
        <div class="chart-wrap"><svg id="traffic-line"></svg></div>
        <div id="timeline-bars" class="bar-list"></div>
      </div>
      <div class="panel">
        <h2>Distribution Charts</h2>
        <div id="backend-bars" class="bar-list"></div>
        <div id="status-bars" class="bar-list"></div>
      </div>
    </section>

    <section class="grid">
      <div class="panel">
        <h2>Route Usage</h2>
        <div id="route-bars" class="bar-list"></div>
      </div>
      <div class="panel">
        <h2>Recent Platform Events</h2>
        <div id="events" class="events"></div>
      </div>
    </section>
  </div>

  <script>
    function renderBars(containerId, values, suffix = '') {{
      const entries = Object.entries(values || {{}});
      const container = document.getElementById(containerId);
      if (!entries.length) {{
        container.innerHTML = '<div class="event">No data yet. Generate some traffic through the balancers.</div>';
        return;
      }}
      const max = Math.max(...entries.map(([, value]) => value), 1);
      container.innerHTML = entries.map(([label, value]) => `
        <div class="bar-row">
          <div>${{label}}</div>
          <div class="bar-track"><div class="bar-fill" style="width:${{(value / max) * 100}}%"></div></div>
          <div>${{value}}${{suffix}}</div>
        </div>
      `).join('');
    }}

    function renderTimeline(points) {{
      const container = document.getElementById('timeline-bars');
      if (!points.length) {{
        container.innerHTML = '<div class="event">Timeline will appear after traffic is recorded.</div>';
        return;
      }}
      const max = Math.max(...points.map(point => point.total), 1);
      container.innerHTML = points.map(point => `
        <div class="bar-row">
          <div>${{point.label}}</div>
          <div class="bar-track"><div class="bar-fill" style="width:${{(point.total / max) * 100}}%"></div></div>
          <div>${{point.total}}</div>
        </div>
      `).join('');
    }}

    function renderLineChart(points) {{
      const svg = document.getElementById('traffic-line');
      if (!points.length) {{
        svg.innerHTML = '<text x="20" y="40" fill="#52606d">No timeline points yet.</text>';
        return;
      }}
      const width = 600;
      const height = 220;
      const padding = 24;
      const max = Math.max(...points.map(point => point.total), 1);
      const step = points.length > 1 ? (width - padding * 2) / (points.length - 1) : 0;
      const coords = points.map((point, index) => {{
        const x = padding + index * step;
        const y = height - padding - ((point.total / max) * (height - padding * 2));
        return {{ ...point, x, y }};
      }});
      const polyline = coords.map(point => `${{point.x}},${{point.y}}`).join(' ');
      const circles = coords.map(point => `<circle cx="${{point.x}}" cy="${{point.y}}" r="4" fill="#c05621"></circle>`).join('');
      const labels = coords.map(point => `<text x="${{point.x}}" y="${{height - 6}}" text-anchor="middle" font-size="11" fill="#52606d">${{point.label}}</text>`).join('');
      svg.setAttribute('viewBox', `0 0 ${{width}} ${{height}}`);
      svg.innerHTML = `
        <rect x="0" y="0" width="${{width}}" height="${{height}}" rx="18" fill="transparent"></rect>
        <polyline fill="none" stroke="#c05621" stroke-width="4" points="${{polyline}}"></polyline>
        ${{circles}}
        ${{labels}}
      `;
    }}

    async function loginRequired(response) {{
      if (response.status !== 401) {{
        return false;
      }}
      if (!{str(presentation).lower()}) {{
        window.location.href = '/';
      }}
      return true;
    }}

    async function toggleBackend(name, enabled) {{
      const response = await fetch('/api/admin/backend', {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{ name, enabled }})
      }});
      if (await loginRequired(response)) return;
      await refreshDashboard();
    }}

    async function updateWeight(name) {{
      const input = document.getElementById(`weight-${{name}}`);
      const response = await fetch('/api/admin/backend-weight', {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{ name, weight: Number(input.value) }})
      }});
      if (await loginRequired(response)) return;
      await refreshDashboard();
    }}

    async function saveRuntimeConfig() {{
      const payload = {{
        rate_limit_window_seconds: Number(document.getElementById('limit-window').value),
        rate_limit_max_requests: Number(document.getElementById('limit-max').value),
        l4_strategy: document.getElementById('l4-strategy').value,
        l7_strategy: document.getElementById('l7-strategy').value
      }};
      const response = await fetch('/api/admin/runtime-config', {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify(payload)
      }});
      if (await loginRequired(response)) return;
      const result = await response.json();
      document.getElementById('runtime-feedback').textContent = result.message || 'Runtime settings saved.';
      await refreshDashboard();
    }}

    async function resetMetrics() {{
      const response = await fetch('/api/admin/reset-metrics', {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{ confirm: true }})
      }});
      if (await loginRequired(response)) return;
      await refreshDashboard();
    }}

    async function logout() {{
      const response = await fetch('/api/admin/logout', {{ method: 'POST' }});
      if (response.ok) {{
        window.location.href = '/';
      }}
    }}

    async function refreshAiSummary() {{
      const response = await fetch('/api/ai/summary');
      const result = await response.json();
      document.getElementById('ai-provider').textContent = `Provider: ${{result.provider}}`;
      document.getElementById('ai-summary').textContent = result.summary;
      document.getElementById('ai-anomalies').innerHTML = (result.anomalies || []).map(anomaly => `
        <div class="event"><strong>${{anomaly.severity.toUpperCase()}}</strong> - ${{anomaly.title}}. ${{anomaly.detail}}</div>
      `).join('');
    }}

    async function askAi() {{
      const question = document.getElementById('ai-question').value.trim();
      if (!question) {{
        return;
      }}
      const response = await fetch('/api/ai/chat', {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{ question }})
      }});
      if (await loginRequired(response)) return;
      const result = await response.json();
      document.getElementById('ai-chat-response').textContent = `${{result.provider}}: ${{result.answer}}`;
    }}

    async function refreshAlerts() {{
      const response = await fetch('/api/alerts?limit=8');
      const alerts = await response.json();
      document.getElementById('alerts').innerHTML = alerts.length
        ? alerts.map(alert => `<div class="event"><strong>${{alert.severity.toUpperCase()}}</strong> [${{alert.source}}] ${{alert.title}}. ${{alert.detail}}</div>`).join('')
        : '<div class="event">No alerts yet.</div>';
    }}

    async function refreshLogs() {{
      if ({str(presentation).lower()}) {{
        return;
      }}
      const params = new URLSearchParams();
      const component = document.getElementById('log-component').value;
      const statusCode = document.getElementById('log-status').value;
      const backend = document.getElementById('log-backend').value;
      const path = document.getElementById('log-path').value;
      if (component) params.set('component', component);
      if (statusCode) params.set('status_code', statusCode);
      if (backend) params.set('backend', backend);
      if (path) params.set('path', path);
      const response = await fetch(`/api/logs?${{params.toString()}}`);
      if (await loginRequired(response)) return;
      const logs = await response.json();
      document.getElementById('log-body').innerHTML = logs.length
        ? logs.map(log => `<tr><td>${{log.created_at}}</td><td>${{log.component}}</td><td>${{log.backend}}</td><td>${{log.path}}</td><td>${{log.status_code}}</td></tr>`).join('')
        : '<tr><td colspan="5">No matching logs.</td></tr>';
    }}

    function setupRealtimeStream() {{
      const stream = new EventSource('/api/events/stream');
      const status = document.getElementById('stream-status');
      status.innerHTML = '<strong>Realtime stream:</strong> connected';
      stream.onmessage = async () => {{
        await refreshDashboard();
        await refreshAiSummary();
        await refreshAlerts();
        await refreshLogs();
      }};
      stream.onerror = () => {{
        status.innerHTML = '<strong>Realtime stream:</strong> reconnecting...';
      }};
      stream.onopen = () => {{
        status.innerHTML = '<strong>Realtime stream:</strong> connected';
      }};
    }}

    async function refreshDashboard() {{
      const response = await fetch('/api/overview');
      const data = await response.json();

      document.getElementById('stats').innerHTML = `
        <div class="stat"><span>Uptime</span><strong>${{data.uptime_seconds}}s</strong></div>
        <div class="stat"><span>L4 Requests</span><strong>${{data.component_requests.l4 || 0}}</strong></div>
        <div class="stat"><span>L7 Requests</span><strong>${{data.component_requests.l7 || 0}}</strong></div>
        <div class="stat"><span>Rate Limit Hits</span><strong>${{data.rate_limit_hits}}</strong></div>
        <div class="stat"><span>Stored Traffic Events</span><strong>${{data.analytics.stored_records.traffic_events}}</strong></div>
        <div class="stat"><span>Active Backend Connections</span><strong>${{data.backends.reduce((sum, backend) => sum + backend.active_connections, 0)}}</strong></div>
      `;

      if (!{str(presentation).lower()}) {{
        const strategyOptions = data.available_strategies.map(strategy => `<option value="${{strategy}}">${{strategy}}</option>`).join('');
        document.getElementById('l4-strategy').innerHTML = strategyOptions;
        document.getElementById('l7-strategy').innerHTML = strategyOptions;
        document.getElementById('limit-window').value = data.runtime_config.rate_limit_window_seconds;
        document.getElementById('limit-max').value = data.runtime_config.rate_limit_max_requests;
        document.getElementById('l4-strategy').value = data.runtime_config.l4_strategy;
        document.getElementById('l7-strategy').value = data.runtime_config.l7_strategy;
      }}

      document.getElementById('backend-body').innerHTML = data.backends.map(backend => {{
        let statusClass = backend.healthy ? 'healthy' : 'unhealthy';
        let statusText = backend.healthy ? 'Healthy' : 'Offline';
        if (!backend.enabled) {{
          statusClass = 'disabled';
          statusText = 'Disabled by admin';
        }}
        const weightCell = {str(presentation).lower()}
          ? `${{backend.weight}}`
          : `<div class="inline-actions"><input id="weight-${{backend.name}}" type="number" min="1" value="${{backend.weight}}" style="max-width:90px;"><button class="ghost" onclick="updateWeight('${{backend.name}}')">Save</button></div>`;
        const actionCell = {str(presentation).lower()}
          ? ''
          : `<div class="inline-actions"><button class="ghost" onclick="toggleBackend('${{backend.name}}', ${{!backend.enabled}})">${{backend.enabled ? 'Disable' : 'Enable'}}</button></div>`;
        return `
          <tr>
            <td>${{backend.display_name}}<br><small>${{backend.team_module}}</small></td>
            <td class="${{statusClass}}">${{statusText}}</td>
            <td>${{weightCell}}</td>
            <td>${{backend.active_connections}}</td>
            <td>${{data.backend_requests[backend.name] || 0}}</td>
            <td style="{ 'display:none;' if presentation else '' }">${{actionCell}}</td>
          </tr>
        `;
      }}).join('');

      const backendBars = {{}};
      data.backends.forEach(backend => {{
        backendBars[backend.display_name] = data.backend_requests[backend.name] || 0;
      }});
      renderBars('backend-bars', backendBars);
      renderBars('status-bars', data.status_code_counts);
      renderBars('route-bars', data.route_requests);
      renderTimeline(data.analytics.traffic_points || []);
      renderLineChart(data.analytics.traffic_points || []);

      document.getElementById('events').innerHTML = data.recent_events.length
        ? data.recent_events.map(event => `<div class="event">${{JSON.stringify(event)}}</div>`).join('')
        : '<div class="event">No recent events yet. Start sending traffic through the balancers.</div>';
    }}

    refreshDashboard();
    refreshAiSummary();
    refreshAlerts();
    refreshLogs();
    setupRealtimeStream();
    setInterval(refreshAiSummary, 30000);
  </script>
</body>
</html>"""


class MonitoringHandler(BaseHTTPRequestHandler):
    server_version = "TrafficMonitor/3.0"

    def do_GET(self):
        parsed = urlsplit(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        if path in ("/", "/dashboard"):
            if not _is_authenticated(self.headers):
                body = _login_html().encode("utf-8")
            else:
                body = _dashboard_html(presentation=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/presentation":
            body = _dashboard_html(presentation=True).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/health":
            self._write_json(200, {"healthy": True})
            return

        if path == "/api/overview":
            self._write_json(200, STATE.snapshot())
            return

        if path == "/api/ai/summary":
            summary = AI_ENGINE.build_summary(
                STATE.snapshot(),
                allow_remote=_is_authenticated(self.headers),
            )
            self._write_json(200, summary)
            return

        if path == "/api/alerts":
            limit = int(query.get("limit", ["10"])[0])
            self._write_json(200, STORE.fetch_recent_alerts(limit=limit))
            return

        if path == "/api/logs":
            if not _is_authenticated(self.headers):
                self._write_json(401, {"error": "Admin login required"})
                return
            logs = STORE.fetch_request_logs(
                limit=int(query.get("limit", ["40"])[0]),
                component=query.get("component", [""])[0] or None,
                backend=query.get("backend", [""])[0] or None,
                status_code=query.get("status_code", [""])[0] or None,
                path_query=query.get("path", [""])[0] or None,
            )
            self._write_json(200, logs)
            return

        if path == "/api/events/stream":
            self._stream_events()
            return

        self._write_json(404, {"error": "Not found"})

    def do_POST(self):
        payload = self._read_json()

        if self.path == "/api/traffic":
            STATE.record_traffic(payload)
            self._write_json(201, {"recorded": True})
            return

        if self.path == "/api/rate-limit":
            STATE.record_rate_limit(payload)
            self._write_json(201, {"recorded": True})
            return

        if self.path == "/api/backend-activity":
            STATE.update_backend_activity(payload.get("backend"), payload.get("delta", 0))
            self._write_json(201, {"recorded": True})
            return

        if self.path == "/api/admin/login":
            username = payload.get("username", "")
            password = payload.get("password", "")
            if username != config.ADMIN_USERNAME or password != config.ADMIN_PASSWORD:
                self._write_json(401, {"error": "Invalid credentials"})
                return
            token = _create_session()
            self._write_json(
                200,
                {"message": "Login successful"},
                extra_headers={
                    "Set-Cookie": f"{SESSION_COOKIE_NAME}={token}; HttpOnly; Path=/; SameSite=Lax"
                },
            )
            return

        if self.path == "/api/admin/logout":
            token = _session_token(self.headers)
            _clear_session(token)
            self._write_json(
                200,
                {"message": "Logged out"},
                extra_headers={
                    "Set-Cookie": f"{SESSION_COOKIE_NAME}=deleted; Max-Age=0; Path=/; SameSite=Lax"
                },
            )
            return

        if not _is_authenticated(self.headers):
            self._write_json(401, {"error": "Admin login required"})
            return

        if self.path == "/api/ai/chat":
            question = payload.get("question", "").strip()
            if not question:
                self._write_json(400, {"error": "Question is required"})
                return
            answer = AI_ENGINE.answer_question(
                STATE.snapshot(),
                question,
                allow_remote=True,
            )
            self._write_json(200, answer)
            return

        if self.path == "/api/admin/backend":
            service_name = payload.get("name")
            enabled = bool(payload.get("enabled", True))
            try:
                STATE.set_backend_enabled(service_name, enabled)
            except KeyError:
                self._write_json(404, {"error": "Unknown backend"})
                return
            self._write_json(200, {"message": f"{service_name} updated", "enabled": enabled})
            return

        if self.path == "/api/admin/backend-weight":
            service_name = payload.get("name")
            try:
                STATE.set_backend_weight(service_name, payload.get("weight", 1))
            except (KeyError, TypeError, ValueError):
                self._write_json(400, {"error": "Invalid backend weight"})
                return
            self._write_json(200, {"message": f"{service_name} weight updated"})
            return

        if self.path == "/api/admin/runtime-config":
            try:
                STATE.update_runtime_config(payload)
            except (KeyError, TypeError, ValueError):
                self._write_json(400, {"error": "Invalid runtime config payload"})
                return
            self._write_json(200, {"message": "Runtime settings updated"})
            return

        if self.path == "/api/admin/reset-metrics":
            STATE.reset_metrics()
            self._write_json(200, {"message": "Metrics reset"})
            return

        self._write_json(404, {"error": "Not found"})

    def log_message(self, format, *args):
        return

    def _read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length) if length else b"{}"
        try:
            return json.loads(body.decode("utf-8"))
        except json.JSONDecodeError:
            return {}

    def _write_json(self, status_code, payload, extra_headers=None):
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def _stream_events(self):
        subscriber = EVENT_BROKER.subscribe()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        try:
            self.wfile.write(b"data: {\"type\":\"connected\"}\n\n")
            self.wfile.flush()
            while True:
                try:
                    event = subscriber.get(timeout=20)
                except queue.Empty:
                    self.wfile.write(b": heartbeat\n\n")
                    self.wfile.flush()
                    continue
                payload = json.dumps(event).encode("utf-8")
                self.wfile.write(b"data: " + payload + b"\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            return
        finally:
            EVENT_BROKER.unsubscribe(subscriber)


def start_server():
    checker = threading.Thread(target=health_check_loop, daemon=True)
    checker.start()

    server = ThreadingHTTPServer((config.MONITOR_BIND_HOST, config.MONITOR_PORT), MonitoringHandler)
    log_event(
        "monitor",
        "dashboard online",
        port=config.MONITOR_PORT,
        database=config.DATABASE_PATH,
        admin_user=config.ADMIN_USERNAME,
    )
    server.serve_forever()


def main():
    start_server()


if __name__ == "__main__":
    main()
