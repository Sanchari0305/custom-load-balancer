"""One-command launcher for the full demo platform."""

import threading
import time

from load_balancers.l4 import start_server as start_l4_server
from load_balancers.l7 import start_server as start_l7_server
from monitoring.server import start_server as start_monitor_server
from services.backends import main as start_services
from shared.logging_utils import log_event


def main():
    workers = [
        threading.Thread(target=start_monitor_server, daemon=True),
        threading.Thread(target=start_services, daemon=True),
        threading.Thread(target=start_l4_server, daemon=True),
        threading.Thread(target=start_l7_server, daemon=True),
    ]

    for worker in workers:
        worker.start()

    log_event("demo", "full platform online", note="Press Ctrl+C to stop all components")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        log_event("demo", "shutting down", reason="keyboard-interrupt")


if __name__ == "__main__":
    main()
