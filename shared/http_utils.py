"""HTTP and socket helpers used across the project."""

import json
import socket
from urllib.parse import urlsplit

from shared import config


REASONS = {
    200: "OK",
    201: "Created",
    404: "Not Found",
    429: "Too Many Requests",
    500: "Internal Server Error",
    502: "Bad Gateway",
    503: "Service Unavailable",
}


def build_response(status_code, body, content_type="text/plain; charset=utf-8", headers=None):
    if isinstance(body, str):
        body = body.encode("utf-8")

    headers = headers or {}
    reason = REASONS.get(status_code, "OK")
    header_lines = [
        f"HTTP/1.1 {status_code} {reason}",
        f"Content-Type: {content_type}",
        f"Content-Length: {len(body)}",
        "Connection: close",
    ]
    for key, value in headers.items():
        header_lines.append(f"{key}: {value}")

    return "\r\n".join(header_lines).encode("utf-8") + b"\r\n\r\n" + body


def json_response(status_code, payload):
    return build_response(
        status_code,
        json.dumps(payload, indent=2),
        content_type="application/json; charset=utf-8",
    )


def extract_status_code(response_bytes):
    try:
        first_line = response_bytes.split(b"\r\n", 1)[0].decode("utf-8")
        return int(first_line.split(" ")[1])
    except (IndexError, ValueError, UnicodeDecodeError):
        return 500


def read_request(sock):
    sock.settimeout(config.SOCKET_TIMEOUT)
    chunks = []
    assembled = b""
    while True:
        try:
            chunk = sock.recv(config.SOCKET_BUFFER_SIZE)
        except socket.timeout:
            break
        except OSError:
            return b""
        if not chunk:
            break
        chunks.append(chunk)
        assembled += chunk
        if b"\r\n\r\n" in assembled:
            break
    return assembled


def read_response(sock):
    sock.settimeout(config.SOCKET_TIMEOUT)
    chunks = []
    while True:
        try:
            chunk = sock.recv(config.SOCKET_BUFFER_SIZE)
        except socket.timeout:
            break
        if not chunk:
            break
        chunks.append(chunk)
    return b"".join(chunks)


def parse_request_line(request_bytes):
    try:
        request_line = request_bytes.split(b"\r\n", 1)[0].decode("utf-8")
        method, raw_path, version = request_line.split(" ")
        parsed = urlsplit(raw_path)
        return {
            "method": method,
            "path": parsed.path or "/",
            "query": parsed.query,
            "version": version,
        }
    except (ValueError, UnicodeDecodeError):
        return {
            "method": "UNKNOWN",
            "path": "/",
            "query": "",
            "version": "HTTP/1.1",
        }


def proxy_to_backend(host, port, request_bytes):
    backend_socket = socket.socket()
    backend_socket.settimeout(config.SOCKET_TIMEOUT)
    backend_socket.connect((host, port))
    backend_socket.sendall(request_bytes)
    response = read_response(backend_socket)
    backend_socket.close()
    return response
