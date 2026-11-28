"""Tests for SQLAlchemy models and relationships."""

from __future__ import annotations

from app.extensions import db
from app.models import AlertHistory, ChatMessage, ChatSession, SavedLocation, WeatherAlert


def test_chat_session_and_message_relationship(app):
    session = ChatSession(session_id="session_test_1")
    db.session.add(session)
    db.session.flush()

    msg1 = ChatMessage(session_id=session.id, role="user", content="Hello")
    msg2 = ChatMessage(
        session_id=session.id,
        role="assistant",
        content="Hi there",
        intent="GENERAL_QUESTION",
    )
    db.session.add_all([msg1, msg2])
    db.session.commit()

    loaded = db.session.query(ChatSession).filter_by(session_id="session_test_1").one()
    assert len(loaded.messages) == 2
    assert loaded.messages[0].content == "Hello"
    assert loaded.messages[1].intent == "GENERAL_QUESTION"

    db.session.delete(loaded)
    db.session.commit()
    assert db.session.query(ChatMessage).count() == 0


def test_weather_alert_history_preserved_on_delete(app):
    alert = WeatherAlert(
        name="Rain Watch",
        latitude=17.385,
        longitude=78.4867,
        alert_type="RAIN",
        threshold=60.0,
        enabled=True,
    )
    db.session.add(alert)
    db.session.flush()

    history = AlertHistory(
        alert_id=alert.id,
        message="Rain probability 75% exceeded 60%",
        observed_value=75.0,
        severity="HIGH",
    )
    db.session.add(history)
    db.session.commit()

    db.session.delete(alert)
    db.session.commit()

    remaining = db.session.query(AlertHistory).one()
    assert remaining.alert_id is None
    assert remaining.severity == "HIGH"


def test_saved_location_crud(app):
    loc = SavedLocation(name="Home", latitude=17.385, longitude=78.4867)
    db.session.add(loc)
    db.session.commit()

    fetched = db.session.query(SavedLocation).one()
    assert fetched.to_dict() == {
        "location_id": fetched.id,
        "name": "Home",
        "latitude": 17.385,
        "longitude": 78.4867,
    }
