from __future__ import annotations

from datetime import UTC, datetime
from collections.abc import Callable
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import Settings
from ..services.telemetry_common import resource_usage
from ..models import ClientProfile, DeviceCommand, NetworkClient
from ..services.client_registry import client_response
from ..services.command_store import (
    cleanup_device_command_history,
    command_history_entry,
)
from .route_shared import (
    capabilities_hint,
    capability_summary,
    grouped_capabilities,
    percent,
)


def build_client_context(
    db: Session,
    device_id: UUID,
    dhcp_config: dict[str, Any],
    telemetry_clients: dict[str, Any],
) -> dict[str, Any]:
    registry_clients = db.scalars(
        select(NetworkClient)
        .where(NetworkClient.device_id == device_id)
        .order_by(NetworkClient.online.desc(), NetworkClient.last_seen_at.desc())
    ).all()
    clients = [client_response(db, item) for item in registry_clients]
    presence_rank = {"online": 0, "recent": 1, "offline": 2}
    clients.sort(
        key=lambda item: (
            presence_rank.get(str(item.get("presence_state")), 3),
            str(item.get("display_name") or item.get("hostname") or item.get("mac")),
        )
    )
    online_count = sum(1 for item in clients if item.get("online"))
    recent_count = sum(1 for item in clients if item.get("presence_state") == "recent")
    lease_ipv4_by_mac = {
        str(item.get("mac") or "").lower(): str(item.get("ip") or "")
        for item in dhcp_config.get("leases") or []
        if isinstance(item, dict) and "." in str(item.get("ip") or "")
    }
    static_ipv4_by_mac = {
        str(item.get("mac") or "").lower(): str(item.get("ip") or "")
        for item in dhcp_config.get("static_leases") or []
        if isinstance(item, dict) and "." in str(item.get("ip") or "")
    }
    observations = {
        str(item.get("mac") or "").lower(): item
        for item in telemetry_clients.get("items", [])
    }
    for client in clients:
        mac_key = str(client.get("mac") or "").lower()
        observed = observations.get(mac_key, {})
        client["link_signal"] = observed.get("signal")
        band = str(observed.get("band") or "").lower()
        if observed.get("connection_type") == "wifi":
            client["link_group"] = {
                "2g": "Wi-Fi 2,4 ГГц",
                "2.4g": "Wi-Fi 2,4 ГГц",
                "5g": "Wi-Fi 5 ГГц",
                "6g": "Wi-Fi 6 ГГц",
            }.get(band, "Wi-Fi")
            if observed.get("ssid"):
                client["link_group"] += f" · {observed['ssid']}"
        elif observed.get("connection_type") == "ethernet":
            client["link_group"] = "Ethernet"
        else:
            client["link_group"] = "Не определено"
        registry_address = str(client.get("ip_address") or "")
        client["current_ipv4"] = (
            lease_ipv4_by_mac.get(mac_key)
            or static_ipv4_by_mac.get(mac_key)
            or (registry_address if "." in registry_address else "")
        )
        client["static_ipv4"] = static_ipv4_by_mac.get(mac_key) or ""
    profiles = db.scalars(
        select(ClientProfile)
        .where(ClientProfile.device_id == device_id)
        .order_by(ClientProfile.name)
    ).all()
    return {
        "clients": clients,
        "client_profiles": profiles,
        "client_count": len(clients) if clients else telemetry_clients.get("count", 0),
        "online_client_count": online_count
        if clients
        else telemetry_clients.get("online_count", 0),
        "recent_client_count": recent_count
        if clients
        else telemetry_clients.get("recent_count", 0),
    }


def build_network_context(
    payload: dict[str, Any], network: dict[str, Any], dhcp_config: dict[str, Any]
) -> dict[str, Any]:
    network_devices = payload.get("network_devices") or {}
    interfaces = network.get("interfaces") or []
    lan_interface = next(
        (item for item in interfaces if item.get("interface") == "lan"), {}
    )
    wan_interface = next(
        (item for item in interfaces if item.get("interface") == "wan"), {}
    )
    topology = network.get("topology") or {}
    bridges = topology.get("bridges") or []
    segments = [
        item
        for item in topology.get("segments") or []
        if item.get("name") not in {"wan", "wan6", "loopback"}
    ]
    lan_dhcp_pool = next(
        (
            item
            for item in dhcp_config.get("pools") or []
            if isinstance(item, dict) and item.get("interface") == "lan"
        ),
        {},
    )
    return {
        "interfaces": interfaces,
        "lan_interface": lan_interface,
        "wan_interface": wan_interface,
        "interface_options": sorted(
            {
                str(value)
                for item in interfaces
                for value in (item.get("interface"), item.get("device"))
                if value
            }
        ),
        "network_options": sorted(
            {str(item.get("interface")) for item in interfaces if item.get("interface")}
        ),
        "network_segments": segments,
        "network_bridges": bridges,
        "network_vlans": topology.get("vlans") or [],
        "physical_port_options": sorted(
            name
            for name in network_devices
            if name != "lo" and not name.startswith(("br-", "phy", "wlan"))
        ),
        "bridge_options": sorted(
            {str(item.get("name")) for item in bridges if item.get("name")}
        ),
        "firewall_zone_options": sorted(
            {
                str(item.get("name"))
                for item in network.get("firewall_zones") or []
                if item.get("name")
            }
        ),
        "lan_dhcp_pool": lan_dhcp_pool,
        "lan_ipv6": {
            "enabled": bool(lan_interface.get("ip6assign")),
            "assignment_length": str(lan_interface.get("ip6assign") or "64"),
            "hint": str(lan_interface.get("ip6hint") or ""),
            "addresses": lan_interface.get("ipv6") or [],
            "ra": str(lan_dhcp_pool.get("ra") or "disabled"),
            "dhcpv6": str(lan_dhcp_pool.get("dhcpv6") or "disabled"),
            "ndp": str(lan_dhcp_pool.get("ndp") or "disabled"),
            "ra_management": str(lan_dhcp_pool.get("ra_management") or "0"),
        },
        "network_devices": network_devices,
    }


def build_capability_context(agent: dict[str, Any]) -> dict[str, Any]:
    capabilities = agent.get("capabilities") or {}
    details = agent.get("capability_details") or {}

    def has(name: str) -> bool:
        return bool(capabilities.get(name, False))

    supports = {
        "agent_update": has("agent.update"),
        "agent_ssh_session": has("agent.ssh_session"),
        "agent_bash_script": has("agent.bash_script"),
        "agent_set_interval": has("agent.set_interval"),
        "agent_rotate_token": has("agent.rotate_token"),
        "agent_rollback": has("agent.rollback"),
        "diagnostics": has("diagnostics.check_server"),
        "network_read": has("network.read"),
        "network_interface_restart": has("network.interface_restart"),
        "network_restart": has("network.restart"),
        "network_wan_configure": has("network.wan.configure"),
        "network_lan_configure": has("network.lan.configure"),
        "network_ipv6": has("network.ipv6.configure"),
        "network_segments": has("network.segments.configure"),
        "network_vlan": has("network.vlan.configure"),
        "network_multiwan": has("network.multiwan.configure"),
        "network_routes": has("network.routes.configure"),
        "network_ddns": has("network.ddns.configure"),
        "firewall_zones": has("firewall.zones.configure"),
        "firewall_rules": has("firewall.rules.configure"),
        "firewall_upnp": has("firewall.upnp.configure"),
        "vpn_wireguard_read": has("vpn.wireguard.read"),
        "vpn_wireguard_configure": has("vpn.wireguard.configure"),
        "vpn_openvpn_read": has("vpn.openvpn.read"),
        "vpn_openvpn_configure": has("vpn.openvpn.configure"),
        "vpn_policy_read": has("vpn.policy.read"),
        "vpn_policy_configure": has("vpn.policy.configure"),
        "clients_read": has("clients.read"),
        "clients_block": has("clients.block"),
        "clients_policy": has("clients.policy"),
        "clients_shaping": has("clients.shaping"),
        "qos_sqm": has("qos.sqm"),
        "dhcp_set_lease": has("dhcp.set_lease"),
        "dhcp_delete_lease": has("dhcp.delete_lease"),
        "dhcp_configure": has("dhcp.configure"),
        "dns_configure": has("dns.configure"),
        "dns_encrypted_install": has("dns.encrypted.install"),
        "dns_dot": has("dns.dot.configure"),
        "dns_doh": has("dns.doh.configure"),
        "firewall_port_forward": has("firewall.port_forward"),
        "system_reboot": has("system.reboot"),
        "system_set_hostname": has("system.set_hostname"),
        "system_restart_service": has("system.restart_service"),
        "wifi_toggle": has("wifi.enable") or has("wifi.disable"),
        "wifi_ssid": has("wifi.set_ssid"),
        "wifi_password": has("wifi.set_password"),
        "wifi_channel": has("wifi.set_channel"),
        "wifi_country": has("wifi.set_country"),
        "wifi_guest": has("wifi.guest"),
        "wifi_radio_configure": has("wifi.radio.configure"),
        "wifi_manage_ssid": has("wifi.manage_ssid"),
        "wifi_schedule": has("wifi.schedule"),
        "wifi_roaming": has("wifi.roaming"),
        "wifi_mesh": has("wifi.mesh"),
        "wifi_stations": has("telemetry.wifi.stations"),
        "wifi_qr": has("wifi.qr"),
        "wifi_access_profile": has("wifi.access_profile"),
        "client_traffic": has("telemetry.clients.traffic"),
        "system_timezone": has("system.set_timezone"),
        "system_ntp": has("system.set_ntp"),
        "maintenance_packages_read": has("maintenance.packages.read"),
        "maintenance_packages_write": has("maintenance.packages.write"),
        "maintenance_backup": has("maintenance.backup"),
        "maintenance_sysupgrade_check": has("maintenance.sysupgrade.check"),
        "maintenance_sysupgrade_apply": has("maintenance.sysupgrade.apply"),
        "maintenance_logs": has("maintenance.logs"),
        "maintenance_processes": has("maintenance.processes"),
        "maintenance_cron": has("maintenance.cron"),
        "maintenance_bundle": has("maintenance.diagnostics.bundle"),
        "maintenance_recovery": has("maintenance.recovery"),
        "maintenance_modules": has("maintenance.modules.write"),
    }
    return {
        "capabilities": capabilities,
        "capabilities_summary": capability_summary(capabilities),
        "capabilities_groups": grouped_capabilities(capabilities, details),
        "capabilities_message": capabilities_hint(capabilities),
        "supports": supports,
    }


def build_command_context(
    db: Session,
    device_id: UUID,
    command_page: int,
    config: Settings,
    cleanup: Callable[..., int] = cleanup_device_command_history,
) -> dict[str, Any]:
    cleanup(
        db,
        device_id,
        config.command_history_retention_days,
        config.command_history_max_per_device,
    )
    page_size = 5
    total = int(
        db.scalar(
            select(func.count(DeviceCommand.id)).where(
                DeviceCommand.device_id == device_id
            )
        )
        or 0
    )
    pages = max(1, (total + page_size - 1) // page_size)
    page = min(max(command_page, 1), pages)
    commands = db.scalars(
        select(DeviceCommand)
        .where(DeviceCommand.device_id == device_id)
        .order_by(DeviceCommand.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    support_commands = db.scalars(
        select(DeviceCommand)
        .where(
            DeviceCommand.device_id == device_id,
            DeviceCommand.command_type.in_(
                (
                    "diagnostics.run",
                    "maintenance.backup.create",
                    "maintenance.diagnostics.bundle",
                )
            ),
        )
        .order_by(DeviceCommand.created_at.desc())
        .limit(20)
    ).all()
    entries = [command_history_entry(command) for command in commands]
    support_entries = [command_history_entry(command) for command in support_commands]
    return {
        "commands": entries,
        "command_pagination": {
            "page": page,
            "pages": pages,
            "total": total,
            "page_size": page_size,
            "start": (page - 1) * page_size + 1 if total else 0,
            "end": min(page * page_size, total),
            "retention_days": config.command_history_retention_days,
            "max_per_device": config.command_history_max_per_device,
        },
        "download_artifacts": [
            {
                "id": str(command.id),
                "kind": "backup"
                if command.command_type == "maintenance.backup.create"
                else "diagnostics",
                "label": "Скачать резервную копию"
                if command.command_type == "maintenance.backup.create"
                else "Скачать диагностический архив",
            }
            for command in support_commands
            if command.status == "success"
            and isinstance(command.result, dict)
            and (
                command.result.get("archive_base64")
                or command.result.get("bundle_base64")
            )
        ],
        "latest_diagnostics": next(
            (
                command
                for command in support_entries
                if command["command_type"] == "diagnostics.run"
            ),
            None,
        ),
    }


def build_system_view(
    telemetry_created_at: datetime | None,
    system: dict[str, Any],
    memory: dict[str, Any],
    cpu: dict[str, Any],
    storage: dict[str, Any],
    system_summary: dict[str, Any],
) -> tuple[int | None, dict[str, Any]]:
    age = (
        max(0, int((datetime.now(UTC) - telemetry_created_at).total_seconds()))
        if telemetry_created_at
        else None
    )
    memory_total, memory_used, memory_percent = resource_usage(memory)
    storage_total, storage_used, storage_percent = resource_usage(storage)
    conntrack_count = int(system_summary.get("conntrack_count", 0) or 0)
    conntrack_max = int(system_summary.get("conntrack_max", 0) or 0)
    try:
        load_1m = float(system.get("load"))
    except (TypeError, ValueError):
        load_1m = None
    try:
        cpu_cores = max(1, int(cpu.get("cores")))
    except (TypeError, ValueError):
        cpu_cores = None
    load_percent = (
        max(0, round(load_1m / cpu_cores * 100))
        if load_1m is not None and cpu_cores
        else None
    )
    return age, {
        "memory_total": memory_total,
        "memory_available": memory_total - memory_used
        if memory_used is not None
        else None,
        "memory_used": memory_used,
        "memory_percent": round(memory_percent) if memory_percent is not None else None,
        "storage_total": storage_total,
        "storage_used": storage_used,
        "storage_percent": round(storage_percent)
        if storage_percent is not None
        else None,
        "conntrack_percent": percent(conntrack_count, conntrack_max),
        "load_1m": load_1m,
        "cpu_cores": cpu_cores,
        "load_capacity_percent": load_percent,
        "load_level": (
            "низкая"
            if load_percent is not None and load_percent < 50
            else "умеренная"
            if load_percent is not None and load_percent < 100
            else "высокая"
            if load_percent is not None
            else None
        ),
        "telemetry_state": "Актуальные данные"
        if age is not None and age <= 120
        else "Данные устарели",
    }


__all__ = [
    "build_capability_context",
    "build_client_context",
    "build_command_context",
    "build_network_context",
    "build_system_view",
]
