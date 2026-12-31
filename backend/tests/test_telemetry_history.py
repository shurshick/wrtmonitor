from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from backend.app.services.telemetry import (
    build_telemetry_history,
    downsample_telemetry_metrics,
    telemetry_alerts,
)


def test_traffic_source_change_starts_a_new_baseline():
    from unittest.mock import Mock

    from backend.app.services.telemetry_history import record_device_telemetry_metric

    db = Mock()
    previous = None
    rows = []
    start = datetime(2026, 12, 27, tzinfo=UTC)
    for i, count in enumerate([0, 2331747238, 2331748238]):
        traffic = {"rx_bytes": count, "tx_bytes": count}
        if i:
            traffic["source"] = "netdev_no_bridges"
        row = SimpleNamespace(
            created_at=start + timedelta(seconds=i * 10), payload={"traffic": traffic}
        )
        rows.append(row)
        db.scalars.return_value.first.return_value = previous
        previous = record_device_telemetry_metric(db, None, row.payload, row.created_at)
        expected = 800 if i == 2 else None
        assert previous.rx_bps == previous.tx_bps == expected
    points = build_telemetry_history(rows)
    assert points[1]["rx_bps"] is None
    assert points[2]["rx_bps"] == 800


def test_build_telemetry_history_calculates_rates_and_resources():
    started = datetime(2026, 7, 17, 10, 0, tzinfo=UTC)
    rows = [
        SimpleNamespace(
            created_at=started,
            payload={
                "system": {
                    "load": "0.15",
                    "memory": {"total_kb": 262144, "available_kb": 196608},
                },
                "traffic": {"rx_bytes": 1_000, "tx_bytes": 2_000},
                "clients": {
                    "dhcp": {"leases": [{"mac": "00:11:22:33:44:55"}]},
                    "neighbours": [{"mac": "00:11:22:33:44:55", "state": "REACHABLE"}],
                },
            },
        ),
        SimpleNamespace(
            created_at=started + timedelta(seconds=10),
            payload={
                "system": {
                    "load": "0.25",
                    "memory": {"total_kb": 262144, "available_kb": 131072},
                },
                "traffic": {"rx_bytes": 2_000, "tx_bytes": 2_500},
                "clients": {
                    "dhcp": {
                        "leases": [
                            {"mac": "00:11:22:33:44:55"},
                            {"mac": "00:11:22:33:44:66"},
                        ]
                    },
                    "neighbours": [
                        {"mac": "00:11:22:33:44:55", "state": "REACHABLE"},
                        {"mac": "00:11:22:33:44:66", "state": "STALE"},
                    ],
                },
            },
        ),
    ]

    points = build_telemetry_history(rows)

    assert points[0]["rx_bps"] is None
    assert points[1]["rx_bps"] == 800
    assert points[1]["tx_bps"] == 400
    assert points[1]["memory_percent"] == 50.0
    assert points[1]["load_1m"] == 0.25
    assert points[1]["client_count"] == 1


def test_build_telemetry_history_treats_counter_reset_as_unknown():
    started = datetime(2026, 7, 17, 10, 0, tzinfo=UTC)
    rows = [
        SimpleNamespace(created_at=started, payload={"traffic": {"rx_bytes": 5000}}),
        SimpleNamespace(
            created_at=started + timedelta(seconds=5),
            payload={"traffic": {"rx_bytes": 100}},
        ),
    ]

    assert build_telemetry_history(rows)[1]["rx_bps"] is None


def test_missing_counter_does_not_create_spikes_or_hide_real_zero():
    start = datetime(2026, 12, 31, tzinfo=UTC)
    rows = [
        SimpleNamespace(
            created_at=start + timedelta(seconds=i),
            payload={"traffic": {"rx_bytes": count, "tx_bytes": 100 + i}},
        )
        for i, count in enumerate([20, None, 100000, 100000])
    ]
    points = build_telemetry_history(rows)
    assert [point["rx_bps"] for point in points] == [None, None, None, 0]
    assert [point["tx_bps"] for point in points] == [None, 8, 8, 8]
    assert points[1]["rx_bytes"] is None
    assert points[1]["memory_percent"] is None
    assert points[1]["load_1m"] is None


def test_missing_free_space_does_not_trigger_full_resource_alerts():
    payload = {"system": {"memory": {"total_kb": 2048}}, "storage": {"total_kb": 1024}}
    assert not {"storage", "memory"}.intersection(
        alert["code"] for alert in telemetry_alerts(payload, age_seconds=1)
    )
    payload["system"]["memory"]["available_kb"] = 0
    payload["storage"]["used_kb"] = 1024
    assert {"storage", "memory"}.issubset(
        alert["code"] for alert in telemetry_alerts(payload, age_seconds=1)
    )


def test_resource_history_preserves_sub_megabyte_values():
    payload = {
        "system": {"memory": {"total_kb": 2048, "available_kb": 512}},
        "storage": {"total_kb": 1000, "used_kb": 375},
    }
    row = SimpleNamespace(created_at=datetime.now(UTC), payload=payload)
    point = build_telemetry_history([row])[0]
    assert point["memory_percent"] == 75
    assert point["storage_percent"] == 37.5


def test_downsample_telemetry_metrics_keeps_range_and_averages_values():
    started = datetime(2026, 7, 17, 10, 0, tzinfo=UTC)
    rows = [
        SimpleNamespace(
            created_at=started + timedelta(minutes=index),
            rx_bps=index * 100,
            tx_bps=index * 50,
            rx_bytes=index * 1000,
            tx_bytes=index * 500,
            load_1m=float(index),
            memory_percent=20.0 + index,
            temperature_celsius=40.0 + index,
            storage_percent=30.0 + index,
            client_count=index,
        )
        for index in range(10)
    ]

    points = downsample_telemetry_metrics(rows, 5)

    assert len(points) == 5
    assert points[0]["created_at"] == rows[1].created_at.isoformat()
    assert points[0]["rx_bps"] == 50
    assert points[-1]["rx_bytes"] == rows[-1].rx_bytes
    assert points[-1]["temperature_celsius"] == 48.5


def test_telemetry_alerts_reports_stale_memory_and_wan():
    alerts = telemetry_alerts(
        {
            "system": {
                "memory": {"total_kb": 1000, "available_kb": 50},
            },
            "network": {
                "interfaces": [{"interface": "wan", "up": False}],
            },
        },
        age_seconds=600,
    )

    assert {alert["code"] for alert in alerts} == {"stale", "memory", "wan"}


def test_telemetry_alerts_use_observed_temperature_and_storage_thresholds():
    alerts = telemetry_alerts(
        {
            "system": {"memory": {"total_kb": 1000, "available_kb": 500}},
            "storage": {"total_kb": 1000, "available_kb": 40},
            "thermal": {
                "available": True,
                "sensors": [
                    {
                        "milli_celsius": 86_000,
                        "warning_milli_celsius": 75_000,
                        "critical_milli_celsius": 85_000,
                    }
                ],
            },
            "network": {"interfaces": [{"interface": "wan", "up": True}]},
        },
        age_seconds=5,
    )

    assert {alert["code"] for alert in alerts} == {
        "storage",
        "temperature.critical",
    }
