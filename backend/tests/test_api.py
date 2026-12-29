"""API tests driven through FastAPI's TestClient against a temp database."""

from __future__ import annotations


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "online", "system": "SentinelTravel"}


def test_generate_sample_data_creates_alerts(client):
    response = client.post("/generate-sample-data")
    assert response.status_code == 200
    body = response.json()
    assert body["login_events"] > 0
    assert body["alerts_created"] >= 1
    assert body["users_profiled"] >= 1


def test_list_and_get_alert(seeded_client):
    listing = seeded_client.get("/alerts").json()
    assert len(listing) >= 1
    alert_id = listing[0]["alert_id"]
    detail = seeded_client.get(f"/alerts/{alert_id}")
    assert detail.status_code == 200
    assert detail.json()["alert_id"] == alert_id


def test_get_unknown_alert_returns_404(seeded_client):
    assert seeded_client.get("/alerts/ALRT-DOESNOTEXIST").status_code == 404


def test_triage_valid_and_invalid_transitions(seeded_client):
    alert_id = seeded_client.get("/alerts").json()[0]["alert_id"]
    # open -> investigating is allowed
    ok = seeded_client.patch(f"/alerts/{alert_id}/triage", json={"status": "investigating"})
    assert ok.status_code == 200
    assert ok.json()["triage_status"] == "investigating"
    # investigating -> confirmed is allowed, leaving a second audit entry
    assert seeded_client.patch(f"/alerts/{alert_id}/triage", json={"status": "confirmed"}).status_code == 200
    # confirmed -> false_positive is not a permitted transition
    bad = seeded_client.patch(f"/alerts/{alert_id}/triage", json={"status": "false_positive"})
    assert bad.status_code == 409


def test_notes_and_audit_log(seeded_client):
    alert_id = seeded_client.get("/alerts").json()[0]["alert_id"]
    created = seeded_client.post(
        f"/alerts/{alert_id}/notes",
        json={"analyst_name": "tester", "note": "Investigating this login."},
    )
    assert created.status_code == 201
    notes = seeded_client.get(f"/alerts/{alert_id}/notes").json()
    assert any(note["note"] == "Investigating this login." for note in notes)
    seeded_client.patch(f"/alerts/{alert_id}/triage", json={"status": "investigating"})
    audit = seeded_client.get(f"/alerts/{alert_id}/audit-logs").json()
    assert any(entry["action"] == "triage_status_changed" for entry in audit)


def test_create_login_event_then_rerun_detection(client):
    client.post("/generate-sample-data")
    before = len(client.get("/login-events?limit=5000").json())
    payload = {
        "user_email": "newuser@example.com",
        "timestamp": "2026-01-10T10:00:00+00:00",
        "ip_address": "203.0.113.9",
        "login_status": "success",
        "mfa_status": "success",
        "ip_reputation": "clean",
    }
    created = client.post("/login-events", json=payload)
    assert created.status_code == 201
    after = len(client.get("/login-events?limit=5000").json())
    assert after == before + 1
    assert client.post("/run-detection").status_code == 200


def test_dashboard_summary_shape(seeded_client):
    summary = seeded_client.get("/dashboard/summary").json()
    for key in ("total_alerts", "severity_counts", "country_counts", "risk_trend", "recent_alerts"):
        assert key in summary
    assert summary["total_alerts"] >= 1


def test_exports(seeded_client):
    alert_id = seeded_client.get("/alerts").json()[0]["alert_id"]
    assert seeded_client.get(f"/alerts/{alert_id}/export/json").status_code == 200
    csv_response = seeded_client.get("/alerts/export/csv")
    assert csv_response.status_code == 200
    assert "alert_id" in csv_response.text
    siem = seeded_client.get(f"/alerts/{alert_id}/export/siem")
    assert siem.status_code == 200
    assert "sentineltravel" in siem.text


def test_user_timeline(seeded_client):
    user_email = seeded_client.get("/alerts").json()[0]["user_email"]
    timeline = seeded_client.get(f"/users/{user_email}/timeline").json()
    assert isinstance(timeline, list)
    assert len(timeline) >= 1
