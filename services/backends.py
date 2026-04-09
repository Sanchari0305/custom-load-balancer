"""Launch the demo backend services."""

import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from shared import config
from shared.logging_utils import log_event


def _build_service_payload(service, path):
    if service["role"] == "identity":
        return {
            "service": service["display_name"],
            "module": service["team_module"],
            "status": "authenticated-demo-user",
            "token": "demo-token-42",
            "path": path,
        }
    if service["role"] == "core-api":
        return {
            "service": service["display_name"],
            "module": service["team_module"],
            "status": "data-served",
            "items": ["traffic", "metrics", "failover"],
            "path": path,
        }
    if service["role"] == "content":
        return {
            "service": service["display_name"],
            "module": service["team_module"],
            "status": "assets-ready",
            "assets": ["hero-banner.png", "dashboard.css", "demo.js"],
            "path": path,
        }
    return {
        "service": service["display_name"],
        "module": service["team_module"],
        "status": "presentation-ready",
        "message": "Welcome to the custom traffic management platform.",
        "path": path,
    }


def make_handler(service):
    class ServiceHandler(BaseHTTPRequestHandler):
        server_version = "DemoService/1.0"

        def do_GET(self):
            parsed = urlsplit(self.path)
            if parsed.path == "/health":
                self._write_json(200, {"service": service["name"], "healthy": True})
                return

            delay_seconds = 0
            query = parse_qs(parsed.query)
            if "delay" in query:
                try:
                    delay_seconds = max(0, min(int(query["delay"][0]), 8))
                except (ValueError, TypeError):
                    delay_seconds = 0
            if delay_seconds:
                time.sleep(delay_seconds)

            payload = _build_service_payload(service, self.path)
            if delay_seconds:
                payload["delay_seconds"] = delay_seconds
            log_event(
                service["name"],
                "served request",
                path=self.path,
                client=self.client_address[0],
            )
            self._write_json(200, payload)

        def log_message(self, format, *args):
            return

        def _write_json(self, status_code, payload):
            body = json.dumps(payload, indent=2).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return ServiceHandler


def start_service(service):
    server = ThreadingHTTPServer((service["bind_host"], service["port"]), make_handler(service))
    log_event(
        "services",
        "service online",
        name=service["name"],
        host=service["bind_host"],
        port=service["port"],
    )
    server.serve_forever()


def _selected_services(requested_names):
    if not requested_names:
        return list(config.SERVICES)
    return [service for service in config.SERVICES if service["name"] in requested_names]


def main(service_names=None):
    service_names = service_names if service_names is not None else sys.argv[1:]
    selected_services = _selected_services(service_names)
    if not selected_services:
        valid = ", ".join(service["name"] for service in config.SERVICES)
        raise SystemExit(f"No valid service selected. Choose from: {valid}")

    threads = []
    for service in selected_services:
        thread = threading.Thread(target=start_service, args=(service,), daemon=False)
        thread.start()
        threads.append(thread)

    for thread in threads:
        thread.join()


if __name__ == "__main__":
    main()
