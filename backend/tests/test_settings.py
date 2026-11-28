"""Tests for user settings, appearance, AI custom memory recall, chat deletion, and account deletion."""

from __future__ import annotations

from pathlib import Path

from app.schemas.chat_schema import ExtractedIntent, MapControlsIntent


def test_settings_profile_password_appearance_and_memory_recall(client, mocker):
    initial = client.get("/api/settings")
    assert initial.status_code == 200
    data = initial.get_json()["data"]
    assert data["theme"] == "dark"
    assert data["permissions"]["allow_chat_memory"] is True

    # Update profile name & email
    prof = client.patch(
        "/api/settings/profile",
        json={"name": "Updated Hardhik", "email": "updated@example.com"},
    )
    assert prof.status_code == 200
    assert prof.get_json()["data"]["profile"]["name"] == "Updated Hardhik"
    assert prof.get_json()["data"]["profile"]["email"] == "updated@example.com"

    # Appearance light/dark
    app_res = client.patch("/api/settings/appearance", json={"theme": "light"})
    assert app_res.status_code == 200
    assert app_res.get_json()["data"]["theme"] == "light"

    # Save custom memory -> persisted to DB and secure JSON file
    mem = client.put(
        "/api/settings/memory",
        json={
            "custom_memory": "Home city: Hyderabad. Prefer morning departures at 7 AM.",
            "permissions": {"allow_geolocation": True},
        },
    )
    assert mem.status_code == 200
    mem_data = mem.get_json()["data"]
    assert mem_data["permissions"]["allow_geolocation"] is True
    mem_file = Path(mem_data["memory_file_metadata"]["file_path"])
    assert mem_file.exists()
    assert "Home city: Hyderabad" in mem_file.read_text(encoding="utf-8")

    # Verify chat passes recalled memory to Gemini
    mock_extract = mocker.patch(
        "app.services.gemini_service.extract_intent",
        return_value=ExtractedIntent(
            intent="MAP_CONTROL",
            map_controls=MapControlsIntent(open_map=True),
        ),
    )
    chat_res = client.post(
        "/api/chat",
        json={"session_id": "mem_session_01", "message": "Open map"},
    )
    assert chat_res.status_code == 200
    assert "Home city: Hyderabad" in mock_extract.call_args.kwargs["user_memory"]

    # Reset permissions
    reset = client.post("/api/settings/reset-permissions")
    assert reset.status_code == 200
    assert reset.get_json()["data"]["permissions"]["allow_geolocation"] is False

    # Delete all chats
    del_chats = client.delete("/api/settings/chats")
    assert del_chats.status_code == 200
    assert del_chats.get_json()["data"]["deleted_sessions"] == 1
    assert client.get("/api/chat/history/mem_session_01").get_json()["data"]["messages"] == []

    # Change password
    bad_pw = client.post(
        "/api/settings/password",
        json={"current_password": "wrong", "new_password": "NewPassword999!"},
    )
    assert bad_pw.status_code == 401
    ok_pw = client.post(
        "/api/settings/password",
        json={"current_password": "TestPassword123!", "new_password": "NewPassword999!"},
    )
    assert ok_pw.status_code == 200

    # Delete account requires password confirmation and deletes memory file + user
    bad_del = client.delete("/api/settings/account", json={"password": "wrong"})
    assert bad_del.status_code == 401
    ok_del = client.delete("/api/settings/account", json={"password": "NewPassword999!"})
    assert ok_del.status_code == 200
    assert not mem_file.exists()
    assert client.get("/api/auth/me").status_code == 401
