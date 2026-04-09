"""Small structured logging helper for readable demos."""

from datetime import datetime


def log_event(component, message, **fields):
    stamp = datetime.now().strftime("%H:%M:%S")
    field_str = " ".join(f"{key}={value}" for key, value in fields.items())
    line = f"[{stamp}] [{component}] {message}"
    if field_str:
        line = f"{line} | {field_str}"
    print(line, flush=True)
