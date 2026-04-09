"""Backend selection helpers for multiple balancing strategies."""

import threading


class StrategySelector:
    def __init__(self):
        self._indexes = {}
        self._lock = threading.Lock()

    def choose(self, pool_name, backend_names, strategy="round_robin", backend_meta=None):
        backend_meta = backend_meta or {}
        if not backend_names:
            return None

        if strategy == "least_connections":
            return self._choose_least_connections(pool_name, backend_names, backend_meta)

        if strategy == "weighted_round_robin":
            return self._choose_weighted(pool_name, backend_names, backend_meta)

        return self._round_robin(pool_name, backend_names)

    def _choose_least_connections(self, pool_name, backend_names, backend_meta):
        minimum = min(
            backend_meta.get(name, {}).get("active_connections", 0)
            for name in backend_names
        )
        candidates = [
            name for name in backend_names
            if backend_meta.get(name, {}).get("active_connections", 0) == minimum
        ]
        return self._round_robin(f"{pool_name}:least", candidates)

    def _choose_weighted(self, pool_name, backend_names, backend_meta):
        weighted_pool = []
        for name in backend_names:
            weight = max(1, int(backend_meta.get(name, {}).get("weight", 1)))
            weighted_pool.extend([name] * weight)
        return self._round_robin(f"{pool_name}:weighted", weighted_pool)

    def _round_robin(self, pool_name, backend_names):
        with self._lock:
            index = self._indexes.get(pool_name, 0)
            choice = backend_names[index % len(backend_names)]
            self._indexes[pool_name] = (index + 1) % len(backend_names)
        return choice
