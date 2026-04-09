"""HTTP client utilities for talking to the monitoring server."""

import json
from urllib import error, request

from shared import config


def _safe_json_request(url, method="GET", payload=None):
    headers = {}
    data = None

    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = request.Request(url, data=data, headers=headers, method=method)
    with request.urlopen(req, timeout=1.5) as response:
        body = response.read().decode("utf-8")
        return json.loads(body) if body else {}


def fetch_overview():
    try:
        return _safe_json_request(f"{config.monitor_base_url()}/api/overview")
    except (error.URLError, TimeoutError, ValueError):
        return None


def fetch_backend_states():
    overview = fetch_overview()
    if not overview:
        return None
    return {backend["name"]: backend for backend in overview.get("backends", [])}


def fetch_runtime_config():
    overview = fetch_overview()
    if not overview:
        return None
    return overview.get("runtime_config")


def record_traffic(component, backend, path, status_code, client, route_name=None):
    payload = {
        "component": component,
        "backend": backend,
        "path": path,
        "status_code": status_code,
        "client": client,
        "route_name": route_name,
    }
    _post_event("/api/traffic", payload)


def record_rate_limit(component, path, client):
    payload = {
        "component": component,
        "path": path,
        "client": client,
    }
    _post_event("/api/rate-limit", payload)


def record_backend_activity(component, backend, delta):
    payload = {
        "component": component,
        "backend": backend,
        "delta": delta,
    }
    _post_event("/api/backend-activity", payload)


def _post_event(path, payload):
    try:
        _safe_json_request(f"{config.monitor_base_url()}{path}", method="POST", payload=payload)
    except (error.URLError, TimeoutError, ValueError):
        return
