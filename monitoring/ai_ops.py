"""AI operations helpers for summaries, anomaly detection, and chat answers."""

import json
from urllib import error, request

from shared import config


class AIOpsEngine:
    def __init__(self):
        self.api_key = config.OPENAI_API_KEY
        self.model = config.OPENAI_MODEL

    def provider_label(self, allow_remote=False):
        if allow_remote and self.api_key:
            return f"OpenAI ({self.model})"
        return "Local analytics fallback"

    def detect_anomalies(self, snapshot):
        anomalies = []
        backends = snapshot.get("backends", [])
        unhealthy = [backend["display_name"] for backend in backends if not backend.get("healthy", False)]
        disabled = [backend["display_name"] for backend in backends if not backend.get("enabled", True)]
        rate_limit_hits = snapshot.get("rate_limit_hits", 0)
        active_total = sum(backend.get("active_connections", 0) for backend in backends)
        status_counts = snapshot.get("status_code_counts", {})
        backend_requests = snapshot.get("backend_requests", {})
        runtime = snapshot.get("runtime_config", {})

        if unhealthy:
            anomalies.append(
                {
                    "severity": "high",
                    "title": "Backend health issue detected",
                    "detail": f"Unhealthy backends: {', '.join(unhealthy)}.",
                }
            )

        if disabled:
            anomalies.append(
                {
                    "severity": "medium",
                    "title": "Admin-disabled capacity in effect",
                    "detail": f"Disabled backends: {', '.join(disabled)}.",
                }
            )

        if rate_limit_hits:
            anomalies.append(
                {
                    "severity": "medium",
                    "title": "Rate limiting activity observed",
                    "detail": (
                        f"{rate_limit_hits} rate-limited requests recorded. Current threshold is "
                        f"{runtime.get('rate_limit_max_requests', config.RATE_LIMIT_MAX_REQUESTS)} requests "
                        f"per {runtime.get('rate_limit_window_seconds', config.RATE_LIMIT_WINDOW_SECONDS)} seconds."
                    ),
                }
            )

        five_xx = sum(
            count for code, count in status_counts.items()
            if str(code).startswith("5")
        )
        if five_xx:
            anomalies.append(
                {
                    "severity": "high",
                    "title": "Server error traffic detected",
                    "detail": f"{five_xx} responses were in the 5xx range, indicating backend or routing instability.",
                }
            )

        if active_total >= 3:
            anomalies.append(
                {
                    "severity": "medium",
                    "title": "Concurrent traffic spike",
                    "detail": f"There are currently {active_total} active backend connections.",
                }
            )

        api_names = ["api-service-a", "api-service-b"]
        api_totals = [backend_requests.get(name, 0) for name in api_names]
        if all(api_totals):
            max_requests = max(api_totals)
            min_requests = min(api_totals)
            if max_requests >= min_requests * 3:
                anomalies.append(
                    {
                        "severity": "medium",
                        "title": "Replica traffic imbalance",
                        "detail": (
                            "One API replica is receiving significantly more traffic than the other. "
                            "This may be intentional when weighted routing is enabled."
                        ),
                    }
                )

        if not anomalies:
            anomalies.append(
                {
                    "severity": "info",
                    "title": "No critical anomalies",
                    "detail": "Current metrics look stable. The platform is healthy and traffic is being handled normally.",
                }
            )

        return anomalies

    def build_summary(self, snapshot, allow_remote=False):
        anomalies = self.detect_anomalies(snapshot)
        local_summary = self._local_summary(snapshot, anomalies)
        if allow_remote and self.api_key:
            remote = self._remote_summary(snapshot, anomalies)
            if remote:
                return {
                    "provider": self.provider_label(allow_remote=True),
                    "summary": remote,
                    "anomalies": anomalies,
                }
        return {
            "provider": self.provider_label(allow_remote=False),
            "summary": local_summary,
            "anomalies": anomalies,
        }

    def answer_question(self, snapshot, question, allow_remote=False):
        anomalies = self.detect_anomalies(snapshot)
        if allow_remote and self.api_key:
            remote = self._remote_chat(snapshot, question, anomalies)
            if remote:
                return {
                    "provider": self.provider_label(allow_remote=True),
                    "answer": remote,
                }
        return {
            "provider": self.provider_label(allow_remote=False),
            "answer": self._local_chat(snapshot, question, anomalies),
        }

    def _local_summary(self, snapshot, anomalies):
        runtime = snapshot.get("runtime_config", {})
        component_requests = snapshot.get("component_requests", {})
        strategies = (
            f"L4 is using {runtime.get('l4_strategy', 'round_robin')} and "
            f"L7 is using {runtime.get('l7_strategy', 'round_robin')}."
        )
        traffic = (
            f"The platform has handled {component_requests.get('l4', 0)} L4 requests and "
            f"{component_requests.get('l7', 0)} L7 requests so far."
        )
        active_anomaly = anomalies[0]["detail"] if anomalies else "No active anomalies were detected."
        recommendation = self._recommendation(snapshot)
        return f"{traffic} {strategies} Top AI observation: {active_anomaly} Recommendation: {recommendation}"

    def _recommendation(self, snapshot):
        runtime = snapshot.get("runtime_config", {})
        backends = snapshot.get("backends", [])
        if any(backend.get("active_connections", 0) > 0 for backend in backends) and runtime.get("l4_strategy") != "least_connections":
            return "Use least_connections when you want to show adaptive routing under delayed or long-running requests."
        if any(backend.get("weight", 1) > 1 for backend in backends) and runtime.get("l4_strategy") != "weighted_round_robin":
            return "Switch to weighted_round_robin to demonstrate traffic steering based on backend capacity."
        if snapshot.get("rate_limit_hits", 0):
            return "Show the admin controls and explain how the rate limit can be tuned live without restarting."
        return "Use the presentation view to highlight the dashboard analytics, then make one live routing change from the admin console."

    def _local_chat(self, snapshot, question, anomalies):
        text = question.lower()
        unhealthy = [backend["display_name"] for backend in snapshot.get("backends", []) if not backend.get("healthy", False)]
        if "unhealthy" in text or "down" in text or "failed" in text:
            if unhealthy:
                return f"The unhealthy backends are: {', '.join(unhealthy)}."
            return "All currently configured backends are healthy."

        if "rate" in text and "limit" in text:
            runtime = snapshot.get("runtime_config", {})
            return (
                f"The platform has recorded {snapshot.get('rate_limit_hits', 0)} rate-limit hits. "
                f"The current threshold is {runtime.get('rate_limit_max_requests', config.RATE_LIMIT_MAX_REQUESTS)} "
                f"requests per {runtime.get('rate_limit_window_seconds', config.RATE_LIMIT_WINDOW_SECONDS)} seconds."
            )

        if "strategy" in text or "balanc" in text:
            runtime = snapshot.get("runtime_config", {})
            return (
                f"L4 is set to {runtime.get('l4_strategy', 'round_robin')} and "
                f"L7 is set to {runtime.get('l7_strategy', 'round_robin')}. "
                f"{self._recommendation(snapshot)}"
            )

        if "most traffic" in text or "busy" in text or "load" in text:
            backend_requests = snapshot.get("backend_requests", {})
            if not backend_requests:
                return "There is not enough traffic data yet to identify the busiest backend."
            busiest = max(backend_requests.items(), key=lambda item: item[1])
            service_name = busiest[0]
            service_display = next(
                (backend["display_name"] for backend in snapshot.get("backends", []) if backend["name"] == service_name),
                service_name,
            )
            return f"The busiest backend so far is {service_display} with {busiest[1]} handled requests."

        return self._local_summary(snapshot, anomalies)

    def _remote_summary(self, snapshot, anomalies):
        prompt = (
            "You are an AI operations analyst for a student-built traffic management platform. "
            "Summarize the system state in 4-6 concise sentences. Mention health, traffic, strategies, "
            "and the most important recommendation. Avoid markdown bullet lists.\n\n"
            f"Snapshot:\n{json.dumps(snapshot, indent=2)}\n\n"
            f"Detected anomalies:\n{json.dumps(anomalies, indent=2)}"
        )
        return self._call_openai(prompt)

    def _remote_chat(self, snapshot, question, anomalies):
        prompt = (
            "You are an AI operations assistant for a custom traffic management platform. "
            "Answer the user's question in a concise paragraph using the platform snapshot and anomalies below. "
            "Be specific and actionable.\n\n"
            f"User question: {question}\n\n"
            f"Snapshot:\n{json.dumps(snapshot, indent=2)}\n\n"
            f"Detected anomalies:\n{json.dumps(anomalies, indent=2)}"
        )
        return self._call_openai(prompt)

    def _call_openai(self, prompt):
        body = {
            "model": self.model,
            "input": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "input_text",
                            "text": prompt,
                        }
                    ],
                }
            ],
        }
        req = request.Request(
            "https://api.openai.com/v1/responses",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=20) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (error.URLError, TimeoutError, ValueError):
            return None

        if payload.get("output_text"):
            return payload["output_text"].strip()

        output = payload.get("output", [])
        texts = []
        for item in output:
            for content in item.get("content", []):
                text = content.get("text")
                if text:
                    texts.append(text)
        joined = "\n".join(texts).strip()
        return joined or None
