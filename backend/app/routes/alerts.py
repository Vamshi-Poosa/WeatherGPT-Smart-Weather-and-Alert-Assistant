"""Weather alerts API blueprint."""

from __future__ import annotations

from flask import Blueprint

from app.services import alert_service
from app.utils.auth import login_required
from app.utils.response import success_response
from app.utils.validators import get_json_body

alerts_bp = Blueprint("alerts", __name__, url_prefix="/api/alerts")


@alerts_bp.post("/create")
@login_required
def create_alert_endpoint():
    body = get_json_body()
    alert = alert_service.create_alert(body)
    return success_response(data=alert, status_code=201)


@alerts_bp.get("")
@login_required
def list_alerts_endpoint():
    alerts = alert_service.list_alerts()
    return success_response(data={"alerts": alerts})


@alerts_bp.patch("/<int:alert_id>")
@login_required
def update_alert_endpoint(alert_id: int):
    body = get_json_body()
    alert = alert_service.update_alert(alert_id, body)
    return success_response(data=alert)


@alerts_bp.delete("/<int:alert_id>")
@login_required
def delete_alert_endpoint(alert_id: int):
    alert_service.delete_alert(alert_id)
    return success_response(message="Alert deleted")


@alerts_bp.get("/history")
@login_required
def alert_history_endpoint():
    history = alert_service.list_alert_history()
    return success_response(data={"history": history})
