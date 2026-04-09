"""L4-style TCP load balancer with health-aware round robin."""

import socket
import threading

from shared import config
from shared.http_utils import build_response, extract_status_code, parse_request_line, proxy_to_backend, read_request
from shared.logging_utils import log_event
from shared.monitor_client import fetch_overview, record_backend_activity, record_traffic
from shared.selection import StrategySelector


selector = StrategySelector()


def _healthy_pool(states):
    if states is None:
        return list(config.L4_BACKEND_POOL)
    return [
        name for name in config.L4_BACKEND_POOL
        if states.get(name, {}).get("healthy", False) and states.get(name, {}).get("enabled", True)
    ]


def handle_client(client_socket, client_address):
    request = read_request(client_socket)
    request_info = parse_request_line(request)
    path = request_info["path"]

    if not request:
        client_socket.close()
        return

    overview = fetch_overview()
    backend_states = None if overview is None else {
        backend["name"]: backend for backend in overview.get("backends", [])
    }
    runtime_config = {} if overview is None else overview.get("runtime_config", {})
    healthy_backends = _healthy_pool(backend_states)
    selected_name = selector.choose(
        "l4",
        healthy_backends,
        strategy=runtime_config.get("l4_strategy", "round_robin"),
        backend_meta=backend_states,
    )
    if not selected_name:
        response = build_response(503, "No healthy L4 backend is available right now.")
        client_socket.sendall(response)
        client_socket.close()
        record_traffic("l4", "none", path, 503, client_address[0], route_name="l4-pool")
        log_event("l4", "rejected request", reason="no-healthy-backend", client=client_address[0], path=path)
        return

    backend = config.get_service(selected_name)
    record_backend_activity("l4", selected_name, 1)

    try:
        try:
            response = proxy_to_backend(backend["host"], backend["port"], request)
            if not response:
                response = build_response(502, "Backend returned an empty response.")
        except OSError:
            response = build_response(502, f"Could not connect to backend {selected_name}.")
    finally:
        record_backend_activity("l4", selected_name, -1)

    status_code = extract_status_code(response)
    client_socket.sendall(response)
    client_socket.close()
    record_traffic("l4", selected_name, path, status_code, client_address[0], route_name="l4-pool")
    log_event("l4", "forwarded request", backend=selected_name, status=status_code, client=client_address[0], path=path)


def start_server():
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((config.L4_BIND_HOST, config.L4_PORT))
    server.listen()

    log_event("l4", "load balancer online", port=config.L4_PORT)

    while True:
        client_socket, client_address = server.accept()
        threading.Thread(target=handle_client, args=(client_socket, client_address), daemon=True).start()


def main():
    start_server()


if __name__ == "__main__":
    main()
