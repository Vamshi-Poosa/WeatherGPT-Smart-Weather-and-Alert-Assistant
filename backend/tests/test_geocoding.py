"""Tests for multi-provider exact geocoding and autocomplete endpoints."""

from __future__ import annotations

from app.services.geocoding_service import (
    clear_geocoding_cache,
    reverse_geocode_name,
    search_places,
)


def test_geocode_search_requires_auth_and_short_query(anon_client, client):
    anon_res = anon_client.get("/api/geocode/search?q=HITEC")
    assert anon_res.status_code == 401

    short_res = client.get("/api/geocode/search?q=a")
    assert short_res.status_code == 200
    assert short_res.get_json()["data"]["results"] == []


def test_geocode_search_tomtom_exact_poi(app, client, mocker):
    clear_geocoding_cache()
    app.config["TOMTOM_API_KEY"] = "test-tomtom-valid-key"
    mock_get = mocker.patch("app.services.geocoding_service.requests.get")

    tomtom_resp = mocker.MagicMock()
    tomtom_resp.status_code = 200
    tomtom_resp.json.return_value = {
        "results": [
            {
                "type": "POI",
                "poi": {"name": "HITEC City", "categories": ["important tourist attraction"]},
                "address": {
                    "freeformAddress": "HITEC City, Madhapur, Hyderabad, Telangana",
                    "municipality": "Hyderabad",
                    "countrySubdivision": "Telangana",
                    "country": "India",
                },
                "position": {"lat": 17.4435, "lon": 78.3772},
            },
            {
                "type": "Point Address",
                "address": {
                    "freeformAddress": "Cyber Towers, HITEC City, Hyderabad",
                    "streetName": "HITEC City Main Rd",
                    "municipality": "Hyderabad",
                    "countrySubdivision": "Telangana",
                    "country": "India",
                },
                "position": {"lat": 17.4504, "lon": 78.3808},
            },
        ]
    }
    mock_get.return_value = tomtom_resp

    res = client.get("/api/geocode/search?q=HITEC%20City&lat=17.44&lon=78.38")
    assert res.status_code == 200
    results = res.get_json()["data"]["results"]
    assert len(results) == 2
    assert results[0]["name"] == "HITEC City"
    assert results[0]["provider"] == "tomtom"
    assert results[0]["latitude"] == 17.4435
    assert "Madhapur" in results[0]["label"]


def test_geocode_search_nominatim_fallback_for_landmark(app, client, mocker):
    clear_geocoding_cache()
    app.config["TOMTOM_API_KEY"] = ""
    app.config["GEOCODING_FALLBACK_PROVIDERS"] = True
    mock_get = mocker.patch("app.services.geocoding_service.requests.get")

    nom_resp = mocker.MagicMock()
    nom_resp.status_code = 200
    nom_resp.json.return_value = [
        {
            "name": "Charminar",
            "display_name": "Charminar, Char Kaman, Hyderabad, Telangana, India",
            "addresstype": "attraction",
            "lat": "17.3616",
            "lon": "78.4747",
            "address": {
                "suburb": "Char Kaman",
                "city": "Hyderabad",
                "state": "Telangana",
                "country": "India",
            },
        }
    ]
    mock_get.return_value = nom_resp

    res = client.get("/api/geocode/resolve?q=Charminar,%20Hyderabad")
    assert res.status_code == 200
    data = res.get_json()["data"]
    assert data["latitude"] == 17.3616
    assert data["longitude"] == 78.4747
    assert "Charminar" in data["name"]


def test_reverse_geocode_name_prefers_local_tomtom(app, mocker):
    clear_geocoding_cache()
    app.config["TOMTOM_API_KEY"] = "test-tomtom-valid-key"
    mock_get = mocker.patch("app.services.geocoding_service.requests.get")

    rev_resp = mocker.MagicMock()
    rev_resp.status_code = 200
    rev_resp.json.return_value = {
        "addresses": [
            {
                "address": {
                    "municipalitySubdivision": "Madhapur",
                    "municipality": "Hyderabad",
                }
            }
        ]
    }
    mock_get.return_value = rev_resp

    name = reverse_geocode_name(17.4486, 78.3908)
    assert name == "Madhapur, Hyderabad"
