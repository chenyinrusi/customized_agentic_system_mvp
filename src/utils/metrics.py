"""Prometheus metrics definitions — shared across backend modules."""
from prometheus_client import Counter, Histogram

HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total", "Total HTTP requests",
    ["method", "path", "status"],
)
HTTP_REQUEST_DURATION = Histogram(
    "http_request_duration_seconds", "HTTP request duration in seconds",
    ["method", "path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)
LLM_CALLS_TOTAL = Counter(
    "llm_calls_total", "Total LLM API calls",
    ["provider", "model"],
)
TOOL_CALLS_TOTAL = Counter(
    "tool_calls_total", "Total tool calls",
    ["tool", "decision"],
)
