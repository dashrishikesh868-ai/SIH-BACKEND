"""
gateway/routers/alerts_router.py
---------------------------------
API endpoints for Cognitive Threat & Anomaly Alerts Matrix.
Provides alert status, filtering, and acknowledgment/resolution state management.
"""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
from pydantic import BaseModel

from shared.schemas import APIResponse

router = APIRouter()

# In-memory store initialized with NEXORA system alerts
ALERTS_STORE: List[Dict[str, Any]] = [
    {
        "alert_id": "ALT-8921",
        "title": "Astroturfing Swarm Burst Detected",
        "description": "38 identical syntactic variations targeting semiconductor fab subsidies from isolated cluster IDs.",
        "severity": "CRITICAL",
        "status": "ACTIVE",
        "platform": "telegram",
        "topic": "Semiconductor Supply Chain",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "time_ago": "14 minutes ago",
        "metric_delta": "+280% volume velocity",
        "trigger_source": "Network Astroturfing Radar & Density Analyzer",
        "recommended_action": "Isolate cluster nodes and run Deep Threat Inspection protocol.",
    },
    {
        "alert_id": "ALT-8919",
        "title": "Sudden Polarity Inversion (Shock Event)",
        "description": "Net sentiment plunged from +0.62 to -0.41 in 28 minutes following algorithmic bias disclosure.",
        "severity": "CRITICAL",
        "status": "ACTIVE",
        "platform": "twitter",
        "topic": "Algorithmic Credit Scoring",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "time_ago": "38 minutes ago",
        "metric_delta": "-0.78 net sentiment shift",
        "trigger_source": "RoBERTa Temporal Sentiment Polarity Monitor",
        "recommended_action": "Deploy factual counter-briefing and alert stakeholder communications team.",
    },
    {
        "alert_id": "ALT-8914",
        "title": "Viral Cascade Threshold Breached",
        "description": "Topic crossed viral threshold with R0 = 3.42 hops/hr spreading rapidly across X and Reddit.",
        "severity": "WARNING",
        "status": "ACKNOWLEDGED",
        "platform": "twitter",
        "topic": "AI Governance & Safety Frameworks",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "time_ago": "1 hour ago",
        "metric_delta": "R-Score: 3.42 (High Spread)",
        "trigger_source": "Epidemic R-Score Forecasting Engine",
        "recommended_action": "Track influencer amplifiers and seed informative community highlights.",
    },
    {
        "alert_id": "ALT-8908",
        "title": "Ingestion Latency Incursion",
        "description": "YouTube Comments Poller experienced 18s ingestion latency due to upstream rate throttling.",
        "severity": "INFO",
        "status": "RESOLVED",
        "platform": "youtube",
        "topic": "Pipeline Health",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "time_ago": "2 hours ago",
        "metric_delta": "+14.2s latency delta",
        "trigger_source": "Connector Telemetry & Health Heartbeat Monitor",
        "recommended_action": "Automatic backoff resolved throttled connection. No human action needed.",
    },
]


@router.get(
    "",
    response_model=APIResponse,
    summary="Get all threat and anomaly alerts",
)
def get_alerts(
    severity: Optional[str] = Query(default=None, description="ALL | CRITICAL | WARNING | INFO"),
    status: Optional[str] = Query(default=None, description="ALL | ACTIVE | ACKNOWLEDGED | RESOLVED"),
    platform: Optional[str] = Query(default=None, description="Platform filter"),
) -> APIResponse:
    """Returns alerts filtered by severity, status, or platform."""
    filtered = ALERTS_STORE

    if severity and severity != "ALL":
        filtered = [a for a in filtered if a["severity"] == severity]

    if status and status != "ALL":
        filtered = [a for a in filtered if a["status"] == status]

    if platform and platform != "all":
        filtered = [a for a in filtered if a["platform"] == platform]

    return APIResponse(
        success=True,
        message=f"{len(filtered)} alerts found",
        data=filtered,
    )


@router.post(
    "/{alert_id}/acknowledge",
    response_model=APIResponse,
    summary="Acknowledge an alert",
)
def acknowledge_alert(alert_id: str) -> APIResponse:
    """Marks an alert status as ACKNOWLEDGED."""
    for alert in ALERTS_STORE:
        if alert["alert_id"] == alert_id:
            alert["status"] = "ACKNOWLEDGED"
            alert["acknowledged_at"] = datetime.now(timezone.utc).isoformat()
            return APIResponse(
                success=True,
                message=f"Alert {alert_id} acknowledged",
                data=alert,
            )

    raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")


@router.post(
    "/{alert_id}/resolve",
    response_model=APIResponse,
    summary="Resolve an alert",
)
def resolve_alert(alert_id: str) -> APIResponse:
    """Marks an alert status as RESOLVED."""
    for alert in ALERTS_STORE:
        if alert["alert_id"] == alert_id:
            alert["status"] = "RESOLVED"
            alert["resolved_at"] = datetime.now(timezone.utc).isoformat()
            return APIResponse(
                success=True,
                message=f"Alert {alert_id} resolved",
                data=alert,
            )

    raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")
