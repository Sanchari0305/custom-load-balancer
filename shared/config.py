"""Project-wide configuration for services, balancers, and monitoring."""

import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = Path(os.getenv("DATABASE_PATH", BASE_DIR / "platform_metrics.db"))
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "traffic123")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-5-mini")

SOCKET_BUFFER_SIZE = 65535
SOCKET_TIMEOUT = 3
HEALTH_CHECK_INTERVAL = int(os.getenv("HEALTH_CHECK_INTERVAL", "2"))
HEALTH_FAILURE_THRESHOLD = int(os.getenv("HEALTH_FAILURE_THRESHOLD", "2"))
RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "10"))
RATE_LIMIT_MAX_REQUESTS = int(os.getenv("RATE_LIMIT_MAX_REQUESTS", "5"))


def _env_int(name, default):
    return int(os.getenv(name, str(default)))


def _service_prefix(name):
    return name.replace("-", "_").upper()


def _service_host(name, default="localhost"):
    return os.getenv(f"{_service_prefix(name)}_HOST", default)


def _service_bind_host(name, default="localhost"):
    return os.getenv(f"{_service_prefix(name)}_BIND_HOST", default)


def _service_port(name, default):
    return _env_int(f"{_service_prefix(name)}_PORT", default)


MONITOR_HOST = os.getenv("MONITOR_HOST", "localhost")
MONITOR_BIND_HOST = os.getenv("MONITOR_BIND_HOST", "localhost")
MONITOR_PORT = _env_int("MONITOR_PORT", 8090)

L4_BIND_HOST = os.getenv("L4_BIND_HOST", "localhost")
L4_PORT = _env_int("L4_PORT", 8000)

L7_BIND_HOST = os.getenv("L7_BIND_HOST", "localhost")
L7_PORT = _env_int("L7_PORT", 8080)


def _service_definition(name, display_name, default_port, role, team_module, theme, default_weight=1):
    return {
        "name": name,
        "display_name": display_name,
        "host": _service_host(name),
        "bind_host": _service_bind_host(name),
        "port": _service_port(name, default_port),
        "role": role,
        "team_module": team_module,
        "theme": theme,
        "weight": _env_int(f"{_service_prefix(name)}_WEIGHT", default_weight),
    }


SERVICES = [
    _service_definition(
        "auth-service",
        "Auth Service",
        9001,
        "identity",
        "Team A - Identity",
        "#ff8a65",
    ),
    _service_definition(
        "api-service-a",
        "API Service A",
        9002,
        "core-api",
        "Team B - Core API",
        "#4db6ac",
        2,
    ),
    _service_definition(
        "api-service-b",
        "API Service B",
        9003,
        "core-api",
        "Team B - Core API",
        "#4fc3f7",
        1,
    ),
    _service_definition(
        "static-service",
        "Static Service",
        9004,
        "content",
        "Team C - Content Delivery",
        "#ffd54f",
    ),
    _service_definition(
        "fallback-service",
        "Fallback Service",
        9005,
        "demo-support",
        "Team D - Experience Layer",
        "#ba68c8",
    ),
]

SERVICE_MAP = {service["name"]: service for service in SERVICES}

L4_BACKEND_POOL = ["api-service-a", "api-service-b"]

L7_ROUTES = [
    {
        "name": "landing-route",
        "match_type": "exact",
        "path": "/",
        "backends": ["fallback-service"],
        "description": "Presentation landing page",
    },
    {
        "name": "auth-route",
        "match_type": "prefix",
        "path": "/auth",
        "backends": ["auth-service"],
        "description": "Identity and login flows",
    },
    {
        "name": "api-route",
        "match_type": "prefix",
        "path": "/api",
        "backends": ["api-service-a", "api-service-b"],
        "description": "Core API workload",
    },
    {
        "name": "static-route",
        "match_type": "prefix",
        "path": "/static",
        "backends": ["static-service"],
        "description": "Static asset delivery",
    },
    {
        "name": "demo-route",
        "match_type": "prefix",
        "path": "/demo",
        "backends": ["fallback-service"],
        "description": "Fallback presentation demo",
    },
]


def get_service(name):
    return SERVICE_MAP[name]


def match_route(path):
    exact_matches = [route for route in L7_ROUTES if route["match_type"] == "exact" and route["path"] == path]
    if exact_matches:
        return exact_matches[0]

    prefix_matches = [
        route for route in L7_ROUTES
        if route["match_type"] == "prefix" and path.startswith(route["path"])
    ]
    prefix_matches.sort(key=lambda route: len(route["path"]), reverse=True)
    return prefix_matches[0] if prefix_matches else None


def monitor_base_url():
    return f"http://{MONITOR_HOST}:{MONITOR_PORT}"
