import structlog
from structlog.types import EventDict


def format_gcloud_logs(_logger: structlog.BoundLogger, _method_name: str, event_dict: EventDict) -> EventDict:
    """Add Google Cloud Logging severity level to the log event dict."""

    try:
        # Docs: https://docs.cloud.google.com/logging/docs/structured-logging
        # Ensure message key (Cloud Logging prefers "message")
        if "event" in event_dict:
            event_dict["message"] = event_dict.pop("event")

        # Map level -> severity
        level = event_dict.pop("level", "").lower()
        severity_mapping = {
            "debug": "DEBUG",
            "info": "INFO",
            "warning": "WARNING",
            "error": "ERROR",
            "critical": "CRITICAL",
        }
        event_dict["severity"] = severity_mapping.get(level, "DEFAULT")

        # Build the httpRequest shown in GCP Logging UI. It only accepts its own fields, so headers and bodies stay in
        # http_request and http_response
        if "http_request" in event_dict and "http_response" in event_dict:
            request, response = event_dict["http_request"], event_dict["http_response"]
            http_request = {
                "requestMethod": request["method"],
                "requestUrl": request["url"],
                "requestSize": request["headers"].get("content-length"),
                "userAgent": request["headers"].get("user-agent"),
                "status": response["status_code"],
                "responseSize": str(response["size"]),
                "latency": f"{response['processing_time'] / 1000}s",
            }
            event_dict["httpRequest"] = {key: value for key, value in http_request.items() if value is not None}

    except KeyError, TypeError, AttributeError:  # Keep logging in case of unexpected structure
        pass

    return event_dict
