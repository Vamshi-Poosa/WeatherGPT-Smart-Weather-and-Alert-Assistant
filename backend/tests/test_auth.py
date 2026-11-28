"""Tests for OTP registration, verification, login, logout, password reset, and URL protection."""

from __future__ import annotations

from app.schemas.chat_schema import ExtractedIntent, MapControlsIntent
from app.services import email_service


def _register_and_verify(client, mocker, *, name: str, email: str, password: str) -> dict:
    captured_otps: list[str] = []

    def _capture_otp(*, to_email: str, name: str, otp_code: str):
        captured_otps.append(otp_code)
        return {"sent": True, "reason": None}

    mocker.patch.object(email_service, "send_otp_email", side_effect=_capture_otp)
    mocker.patch.object(
        email_service, "send_welcome_email", return_value={"sent": True, "reason": None}
    )

    reg = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert reg.status_code == 201
    assert reg.get_json()["data"]["requires_otp"] is True
    assert len(captured_otps) == 1

    verify = client.post(
        "/api/auth/verify-otp",
        json={"email": email, "code": captured_otps[0]},
    )
    assert verify.status_code == 200
    return verify.get_json()["data"]


def test_otp_register_verify_login_me_and_logout_flow(anon_client, mocker):
    captured_otps: list[str] = []

    def _capture_otp(*, to_email: str, name: str, otp_code: str):
        captured_otps.append(otp_code)
        return {"sent": True, "reason": None}

    mock_otp = mocker.patch.object(email_service, "send_otp_email", side_effect=_capture_otp)
    mock_welcome = mocker.patch.object(
        email_service, "send_welcome_email", return_value={"sent": True, "reason": None}
    )

    reg = anon_client.post(
        "/api/auth/register",
        json={
            "name": "Hardhik",
            "email": "Hardhik@Example.com",
            "password": "securePassword123",
        },
    )
    assert reg.status_code == 201
    reg_data = reg.get_json()["data"]
    assert reg_data["requires_otp"] is True
    assert reg_data["email_sent"] is True
    assert "access_token" not in reg_data
    mock_otp.assert_called_once()

    # Unverified user cannot log in or access /me
    unverified_login = anon_client.post(
        "/api/auth/login",
        json={"email": "hardhik@example.com", "password": "securePassword123"},
    )
    assert unverified_login.status_code == 403
    assert unverified_login.get_json()["error"]["code"] == "EMAIL_NOT_VERIFIED"
    assert anon_client.get("/api/auth/me").status_code == 401

    # Wrong OTP fails
    bad_otp = anon_client.post(
        "/api/auth/verify-otp",
        json={"email": "hardhik@example.com", "code": "000000"},
    )
    assert bad_otp.status_code == 401

    # Resend OTP issues a new code
    resend = anon_client.post("/api/auth/resend-otp", json={"email": "hardhik@example.com"})
    assert resend.status_code == 200
    assert len(captured_otps) == 2

    # Verify latest OTP activates user, sets HTTP-only cookie, and sends welcome email
    verify = anon_client.post(
        "/api/auth/verify-otp",
        json={"email": "hardhik@example.com", "code": captured_otps[-1]},
    )
    assert verify.status_code == 200
    verify_data = verify.get_json()["data"]
    assert verify_data["user"]["is_verified"] is True
    assert verify_data["welcome_email_sent"] is True
    mock_welcome.assert_called_once_with(to_email="hardhik@example.com", name="Hardhik")

    # HTTP-only cookie automatically authenticates /api/auth/me
    me_cookie = anon_client.get("/api/auth/me")
    assert me_cookie.status_code == 200
    assert me_cookie.get_json()["data"]["user"]["user_id"] == verify_data["user"]["user_id"]

    # Duplicate verified email rejected
    dup = anon_client.post(
        "/api/auth/register",
        json={
            "name": "Hardhik Duplicate",
            "email": "hardhik@example.com",
            "password": "securePassword123",
        },
    )
    assert dup.status_code == 409

    # Valid login issues fresh token + cookie
    login = anon_client.post(
        "/api/auth/login",
        json={"email": "hardhik@example.com", "password": "securePassword123"},
    )
    assert login.status_code == 200
    token2 = login.get_json()["data"]["access_token"]
    assert token2 != verify_data["access_token"]

    # Logout revokes session and clears cookie
    logout = anon_client.post("/api/auth/logout")
    assert logout.status_code == 200
    assert anon_client.get("/api/auth/me").status_code == 401
    assert (
        anon_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token2}"}).status_code
        == 401
    )


def test_forgot_and_reset_password_flow(anon_client, mocker):
    _register_and_verify(
        anon_client,
        mocker,
        name="Reset User",
        email="reset@example.com",
        password="oldPassword123",
    )

    captured_codes: list[str] = []

    def _capture_reset(*, to_email: str, name: str, reset_code: str):
        captured_codes.append(reset_code)
        return {"sent": True, "reason": None}

    mocker.patch.object(email_service, "send_password_reset_email", side_effect=_capture_reset)

    forgot = anon_client.post("/api/auth/forgot-password", json={"email": "reset@example.com"})
    assert forgot.status_code == 200
    assert len(captured_codes) == 1

    reset = anon_client.post(
        "/api/auth/reset-password",
        json={
            "email": "reset@example.com",
            "code": captured_codes[0],
            "new_password": "newPassword456",
        },
    )
    assert reset.status_code == 200

    assert (
        anon_client.post(
            "/api/auth/login",
            json={"email": "reset@example.com", "password": "oldPassword123"},
        ).status_code
        == 401
    )
    assert (
        anon_client.post(
            "/api/auth/login",
            json={"email": "reset@example.com", "password": "newPassword456"},
        ).status_code
        == 200
    )


def test_url_tampering_blocks_unauthenticated_and_forged_requests(anon_client):
    protected_calls = [
        ("GET", "/api/auth/me"),
        ("POST", "/api/chat"),
        ("GET", "/api/weather/current?lat=17.385&lon=78.4867"),
        ("POST", "/api/routes/generate"),
        ("GET", "/api/traffic/flow?lat=17.385&lon=78.4867"),
        ("GET", "/api/alerts"),
        ("GET", "/api/locations"),
    ]
    for method, path in protected_calls:
        res = anon_client.open(path, method=method, json={})
        assert res.status_code == 401, f"{method} {path} should block unauthenticated access"
        assert res.get_json()["error"]["code"] == "AUTHENTICATION_REQUIRED"

    anon_client.set_cookie("weathergpt_session", "forged-tampered-cookie-value")
    assert anon_client.get("/api/locations").status_code == 401


def test_auth_validation_and_chat_user_id_linking(anon_client, mocker):
    weak = anon_client.post(
        "/api/auth/register",
        json={"name": "A", "email": "bad-email", "password": "short"},
    )
    assert weak.status_code == 422

    verified = _register_and_verify(
        anon_client,
        mocker,
        name="Weather Tester",
        email="tester@example.com",
        password="strongPassword99",
    )
    token = verified["access_token"]
    user_id = verified["user"]["user_id"]

    mocker.patch(
        "app.services.gemini_service.extract_intent",
        return_value=ExtractedIntent(
            intent="MAP_CONTROL",
            map_controls=MapControlsIntent(open_map=True),
        ),
    )

    chat_res = anon_client.post(
        "/api/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={"session_id": "auth_chat_01", "message": "Open map"},
    )
    assert chat_res.status_code == 200
    assert chat_res.get_json()["data"]["file_metadata"]["user_id"] == user_id
