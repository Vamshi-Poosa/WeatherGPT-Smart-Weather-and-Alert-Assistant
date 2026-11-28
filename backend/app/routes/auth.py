"""Authentication API blueprint (register, OTP verification, login, logout, password reset)."""

from __future__ import annotations

from flask import Blueprint, g

from app.services import auth_service
from app.utils.auth import clear_auth_cookie, login_required, set_auth_cookie
from app.utils.response import success_response
from app.utils.validators import get_json_body

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/register")
def register_endpoint():
    body = get_json_body()
    data = auth_service.register_user(
        name=body.get("name"),
        email=body.get("email"),
        password=body.get("password"),
    )
    return success_response(
        data=data,
        message="Verification OTP issued. Please verify your email.",
        status_code=201,
    )


@auth_bp.post("/verify-otp")
def verify_otp_endpoint():
    body = get_json_body()
    data = auth_service.verify_registration_otp(
        email=body.get("email"),
        code=body.get("code"),
    )
    response, status = success_response(
        data=data,
        message="Email verified and login successful",
    )
    set_auth_cookie(response, data["access_token"])
    return response, status


@auth_bp.post("/resend-otp")
def resend_otp_endpoint():
    body = get_json_body()
    data = auth_service.resend_registration_otp(email=body.get("email"))
    return success_response(data=data, message="Verification OTP resent")


@auth_bp.post("/login")
def login_endpoint():
    body = get_json_body()
    data = auth_service.login_user(
        email=body.get("email"),
        password=body.get("password"),
    )
    response, status = success_response(data=data, message="Login successful")
    set_auth_cookie(response, data["access_token"])
    return response, status


@auth_bp.post("/logout")
@login_required
def logout_endpoint():
    auth_service.logout_user(g.raw_auth_token)
    response, status = success_response(message="Logged out successfully")
    clear_auth_cookie(response)
    return response, status


@auth_bp.get("/me")
@login_required
def current_user_endpoint():
    return success_response(data={"user": g.current_user.to_dict()})


@auth_bp.post("/forgot-password")
def forgot_password_endpoint():
    body = get_json_body()
    result = auth_service.request_password_reset(email=body.get("email"))
    return success_response(
        data=result,
        message="If an account exists for this email, a reset code has been issued.",
    )


@auth_bp.post("/reset-password")
def reset_password_endpoint():
    body = get_json_body()
    auth_service.reset_password(
        email=body.get("email"),
        code=body.get("code"),
        new_password=body.get("new_password"),
    )
    return success_response(message="Password updated successfully. Please log in.")
