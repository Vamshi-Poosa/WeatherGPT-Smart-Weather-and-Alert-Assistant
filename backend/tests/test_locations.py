"""Tests for saved locations CRUD and duplicate/coordinate validation."""

from __future__ import annotations


def test_saved_locations_crud_and_duplicates(client):
    created = client.post(
        "/api/locations",
        json={"name": "Home", "latitude": 17.385, "longitude": 78.4867},
    )
    assert created.status_code == 201
    loc_id = created.get_json()["data"]["location_id"]

    dup_name = client.post(
        "/api/locations",
        json={"name": "home", "latitude": 18.0, "longitude": 79.0},
    )
    assert dup_name.status_code == 422

    dup_coords = client.post(
        "/api/locations",
        json={"name": "Office", "latitude": 17.385, "longitude": 78.4867},
    )
    assert dup_coords.status_code == 422

    listed = client.get("/api/locations")
    assert listed.status_code == 200
    assert len(listed.get_json()["data"]["locations"]) == 1

    deleted = client.delete(f"/api/locations/{loc_id}")
    assert deleted.status_code == 200
    assert client.get("/api/locations").get_json()["data"]["locations"] == []

    missing = client.delete("/api/locations/99999")
    assert missing.status_code == 404
