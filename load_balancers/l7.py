"""L7 reverse proxy with routing, rate limiting, and failover."""

import socket
import threading

from shared import config
from shared.http_utils import build_response, extract_status_code, parse_request_line, proxy_to_backend, read_request
from shared.logging_utils import log_event
from shared.monitor_client import fetch_overview, record_backend_activity, record_rate_limit, record_traffic
from shared.rate_limit import FixedWindowRateLimiter
from shared.selection import StrategySelector


selector = StrategySelector()
rate_limiter = FixedWindowRateLimiter(
    config.RATE_LIMIT_WINDOW_SECONDS,
    config.RATE_LIMIT_MAX_REQUESTS,
)


def _healthy_candidates(route, states):
    if states is None:
        return list(route["backends"])
    return [
        name for name in route["backends"]
        if states.get(name, {}).get("healthy", False) and states.get(name, {}).get("enabled", True)
    ]


def handle_client(client_socket, client_address):
    request = read_request(client_socket)
    request_info = parse_request_line(request)
    path = request_info["path"]
    client_ip = client_address[0]

    if not request:
        client_socket.close()
        return

    route = config.match_route(path)
    if route is None:
        response = build_response(404, f"No L7 route is configured for {path}.")
        client_socket.sendall(response)
        client_socket.close()
        record_traffic("l7", "none", path, 404, client_ip, route_name="unmatched")
        log_event("l7", "route not found", client=client_ip, path=path)
        return

    overview = fetch_overview() or {}
    runtime_config = overview.get("runtime_config", {})
    backend_states = {backend["name"]: backend for backend in overview.get("backends", [])} or None
    rate_limit_key = f"{client_ip}:{route['name']}"
    if not rate_limiter.allow(
        rate_limit_key,
        window_seconds=runtime_config.get("rate_limit_window_seconds", config.RATE_LIMIT_WINDOW_SECONDS),
        max_requests=runtime_config.get("rate_limit_max_requests", config.RATE_LIMIT_MAX_REQUESTS),
    ):
        response = build_response(429, "Rate limit exceeded. Please retry shortly.")
        client_socket.sendall(response)
        client_socket.close()
        record_rate_limit("l7", path, client_ip)
        record_traffic("l7", "rate-limited", path, 429, client_ip, route_name=route["name"])
        log_event("l7", "rate limited request", client=client_ip, path=path, route=route["name"])
        return

    candidates = _healthy_candidates(route, backend_states)
    selected_name = selector.choose(
        route["name"],
        candidates,
        strategy=runtime_config.get("l7_strategy", "round_robin"),
        backend_meta=backend_states,
    )

    if not selected_name:
        response = build_response(503, f"Route {route['name']} has no healthy backend.")
        client_socket.sendall(response)
        client_socket.close()
        record_traffic("l7", "none", path, 503, client_ip, route_name=route["name"])
        log_event("l7", "route unavailable", client=client_ip, path=path, route=route["name"])
        return

    backend = config.get_service(selected_name)
    record_backend_activity("l7", selected_name, 1)
    try:
        try:
            response = proxy_to_backend(backend["host"], backend["port"], request)
            if not response:
                response = build_response(502, f"Backend {selected_name} returned an empty response.")
        except OSError:
            response = build_response(502, f"Backend {selected_name} is unreachable.")
    finally:
        record_backend_activity("l7", selected_name, -1)

    status_code = extract_status_code(response)
    client_socket.sendall(response)
    client_socket.close()
    record_traffic("l7", selected_name, path, status_code, client_ip, route_name=route["name"])
    log_event("l7", "forwarded request", backend=selected_name, status=status_code, client=client_ip, path=path, route=route["name"])


def start_server():
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((config.L7_BIND_HOST, config.L7_PORT))
    server.listen()

    log_event("l7", "reverse proxy online", port=config.L7_PORT)

    while True:
        client_socket, client_address = server.accept()
        threading.Thread(target=handle_client, args=(client_socket, client_address), daemon=True).start()


def main():
    start_server()


if __name__ == "__main__":
    main()
