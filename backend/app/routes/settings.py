"""User settings, memory, privacy, and account lifecycle endpoints."""

from __future__ import annotations

from flask import Blueprint, g

from app.services import settings_service
from app.utils.auth import clear_auth_cookie, login_required
from app.utils.response import success_response
from app.utils.validators import get_json_body

settings_bp = Blueprint("settings", __name__, url_prefix="/api/settings")


@settings_bp.get("")
@login_required
def get_settings_endpoint():
    data = settings_service.get_user_settings(g.current_user)
    return success_response(data=data)


@settings_bp.patch("/profile")
@login_required
def update_profile_endpoint():
    body = get_json_body()
    data = settings_service.update_profile(
        g.current_user,
        name=body.get("name"),
        email=body.get("email"),
    )
    return success_response(data=data, message="Profile updated successfully")


@settings_bp.post("/password")
@login_required
def change_password_endpoint():
    body = get_json_body()
    settings_service.change_password(
        g.current_user,
        current_token_id=getattr(g.current_auth_token, "id", None),
        current_password=body.get("current_password"),
        new_password=body.get("new_password"),
    )
    return success_response(message="Password updated successfully")


@settings_bp.patch("/appearance")
@login_required
def update_appearance_endpoint():
    body = get_json_body()
    data = settings_service.update_appearance(g.current_user, theme=body.get("theme"))
    return success_response(data=data, message="Appearance preference updated")


@settings_bp.put("/memory")
@login_required
def update_memory_endpoint():
    body = get_json_body()
    data = settings_service.update_memory_and_permissions(
        g.current_user,
        custom_memory=body.get("custom_memory"),
        permissions=body.get("permissions"),
    )
    return success_response(data=data, message="Memory and preferences saved")


@settings_bp.post("/reset-permissions")
@login_required
def reset_permissions_endpoint():
    data = settings_service.reset_permissions(g.current_user)
    return success_response(data=data, message="Permissions reset to defaults")


@settings_bp.delete("/chats")
@login_required
def delete_all_chats_endpoint():
    deleted_count = settings_service.delete_all_user_chats(g.current_user)
    return success_response(
        data={"deleted_sessions": deleted_count},
        message="All chat conversations deleted",
    )


@settings_bp.delete("/account")
@login_required
def delete_account_endpoint():
    body = get_json_body()
    settings_service.delete_user_account(g.current_user, password=body.get("password"))
    response, status = success_response(message="Account permanently deleted")
    clear_auth_cookie(response)
    return response, status
