"""Unit tests for the detection engine's pure logic."""

from __future__ import annotations

import pytest

from backend.detection import (
    IMPOSSIBLE_TRAVEL_KMH,
    detect_alerts,
    haversine_km,
)
from backend.models import severity_for_score

LONDON = (51.5072, -0.1276)
SINGAPORE = (1.3521, 103.8198)
NEW_YORK = (40.7128, -74.0060)
BERLIN = (52.52, 13.405)

USER = "analyst@example.com"


def make_event(timestamp, lat, lon, country, city, **overrides):
    event = {
        "user_email": USER,
        "timestamp": timestamp,
        "ip_address": "203.0.113.5",
        "country": country,
        "city": city,
        "latitude": lat,
        "longitude": lon,
        "device": "MacBook Pro 14",
        "browser": "Chrome 122.0",
        "os": "macOS Sonoma 14.3",
        "login_status": "success",
        "mfa_status": "success",
        "is_vpn_or_proxy": False,
        "asn": "Example AS123",
        "user_agent": "ua",
        "ip_reputation": "clean",
        "is_tor_exit_node": False,
    }
    event.update(overrides)
    return event


def codes(alert):
    return {reason["code"] for reason in alert["reasons"]}


def test_haversine_matches_known_distance():
    # New York to London is roughly 5570 km.
    distance = haversine_km(*NEW_YORK, *LONDON)
    assert 5500 < distance < 5620


def test_haversine_zero_for_same_point():
    assert haversine_km(*LONDON, *LONDON) == pytest.approx(0.0, abs=1e-6)


@pytest.mark.parametrize(
    "score,expected",
    [(-5, "low"), (0, "low"), (29, "low"), (30, "medium"), (59, "medium"),
     (60, "high"), (79, "high"), (80, "critical"), (100, "critical"), (150, "critical")],
)
def test_severity_thresholds(score, expected):
    assert severity_for_score(score) == expected


def test_first_login_only_builds_baseline():
    events = [make_event("2026-01-10T10:00:00", *LONDON, "United Kingdom", "London")]
    alerts, baselines = detect_alerts(events)
    assert alerts == []
    assert baselines[USER]["successful_logins"] == 1


def test_impossible_travel_flagged():
    events = [
        make_event("2026-01-10T10:00:00", *LONDON, "United Kingdom", "London"),
        make_event("2026-01-10T11:00:00", *SINGAPORE, "Singapore", "Singapore"),
    ]
    alerts, _ = detect_alerts(events)
    assert len(alerts) == 1
    alert = alerts[0]
    assert "impossible_travel" in codes(alert)
    assert alert["required_speed_kmh"] > IMPOSSIBLE_TRAVEL_KMH
    assert alert["severity"] == "critical"  # impossible 50 + new country 20 + new city 10


def test_same_timestamp_cross_location_is_impossible():
    events = [
        make_event("2026-01-10T09:00:00", *LONDON, "United Kingdom", "London"),
        make_event("2026-01-10T09:00:00", *SINGAPORE, "Singapore", "Singapore"),
    ]
    alerts, _ = detect_alerts(events)
    assert len(alerts) == 1
    assert "impossible_travel" in codes(alerts[0])
    assert alerts[0]["required_speed_kmh"] == 999999.0


def test_realistic_travel_is_not_impossible():
    events = [
        make_event("2026-01-10T10:00:00", *NEW_YORK, "United States", "New York"),
        make_event("2026-01-11T10:00:00", *BERLIN, "Germany", "Berlin"),
    ]
    alerts, _ = detect_alerts(events)
    assert len(alerts) == 1
    alert = alerts[0]
    assert "impossible_travel" not in codes(alert)
    assert "new_country" in codes(alert)
    assert alert["severity"] == "medium"


def test_failed_logins_then_success_adds_credential_stuffing_signal():
    events = [make_event("2026-01-10T10:00:00", *BERLIN, "Germany", "Berlin")]
    for minute in (20, 24, 28):
        events.append(
            make_event(f"2026-01-11T10:{minute}:00", *BERLIN, "Germany", "Berlin",
                       login_status="failed", mfa_status="failed")
        )
    events.append(
        make_event("2026-01-11T10:35:00", *BERLIN, "Germany", "Berlin", mfa_status="failed")
    )
    alerts, _ = detect_alerts(events)
    assert len(alerts) == 1
    assert "failed_then_success" in codes(alerts[0])
    assert "mfa_failed" in codes(alerts[0])


def test_atypical_login_hour_fires_after_enough_history():
    events = [
        make_event("2026-01-10T10:00:00", *NEW_YORK, "United States", "New York"),
        make_event("2026-01-11T10:00:00", *NEW_YORK, "United States", "New York"),
        make_event("2026-01-12T10:00:00", *NEW_YORK, "United States", "New York"),
        make_event("2026-01-13T03:00:00", *BERLIN, "Germany", "Berlin"),
    ]
    alerts, _ = detect_alerts(events)
    assert len(alerts) == 1
    assert "atypical_login_hour" in codes(alerts[0])


def test_atypical_login_hour_gated_by_history():
    # Only two prior successes, so an off-hours login is not yet anomalous and
    # nothing else is wrong, so no alert is produced.
    events = [
        make_event("2026-01-10T10:00:00", *NEW_YORK, "United States", "New York"),
        make_event("2026-01-11T10:00:00", *NEW_YORK, "United States", "New York"),
        make_event("2026-01-12T03:00:00", *NEW_YORK, "United States", "New York"),
    ]
    alerts, _ = detect_alerts(events)
    assert alerts == []


def test_trusted_vpn_rule_suppresses_alert():
    rules = [{
        "name": "trusted vpn",
        "rule_type": "trusted_asn",
        "criteria": {"trusted_asns": ["Corp VPN AS65001"]},
        "effect": "suppress",
        "enabled": True,
    }]
    events = [
        make_event("2026-01-10T10:00:00", *NEW_YORK, "United States", "New York"),
        make_event("2026-01-11T10:00:00", *BERLIN, "Germany", "Berlin",
                   is_vpn_or_proxy=True, asn="Corp VPN AS65001"),
    ]
    alerts, _ = detect_alerts(events, rules)
    assert len(alerts) == 1
    assert alerts[0]["triage_status"] == "suppressed"
    assert "trusted_corporate_vpn" in codes(alerts[0])


def test_duplicate_same_country_rule_marks_later_alert():
    rules = [{
        "name": "dupe",
        "rule_type": "duplicate_same_country",
        "criteria": {"window_hours": 24},
        "effect": "mark_duplicate",
        "enabled": True,
    }]
    events = [
        make_event("2026-01-10T10:00:00", *LONDON, "United Kingdom", "London"),
        make_event("2026-01-10T11:00:00", *SINGAPORE, "Singapore", "Singapore"),
        make_event("2026-01-10T14:00:00", *SINGAPORE, "Singapore", "Singapore",
                   is_vpn_or_proxy=True, ip_reputation="suspicious"),
    ]
    alerts, _ = detect_alerts(events, rules)
    assert len(alerts) == 2
    assert any(alert["triage_status"] == "duplicate" for alert in alerts)


def test_confidence_breakdown_is_bounded():
    events = [
        make_event("2026-01-10T10:00:00", *LONDON, "United Kingdom", "London"),
        make_event("2026-01-10T11:00:00", *SINGAPORE, "Singapore", "Singapore"),
    ]
    alerts, _ = detect_alerts(events)
    alert = alerts[0]
    assert 0.0 < alert["confidence"] <= 1.0
    assert set(alert["confidence_breakdown"]) == {
        "has_valid_coordinates",
        "has_valid_timestamp",
        "has_previous_login",
        "multiple_risk_signals",
        "baseline_available",
    }
