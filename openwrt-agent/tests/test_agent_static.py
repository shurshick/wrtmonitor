import json
import os
import shutil
import subprocess
import base64
import time
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT.parent
AGENT = ROOT / "wrtmonitor-agent"
INSTALLER = ROOT / "install-openwrt.sh"
LIB_DIR = ROOT / "lib"
MANIFEST = ROOT / "openwrt-agent-files.txt"
SUMS = ROOT / "SHA256SUMS.txt"
AGENT_VERSION = ROOT / "agent-version.txt"
ED25519_PUBLIC_KEY = ROOT / "update-ed25519-public-key.pem"
RSA_PUBLIC_KEY = ROOT / "update-rsa-public-key.pem"
LEGACY_RSA_PUBLIC_KEY = ROOT / "update-rsa-legacy-public-key.pem"
REQUIRED_LIBS = [
    "common.sh",
    "dependencies.sh",
    "status.sh",
    "update_version.sh",
    "update_crypto.sh",
    "update_storage.sh",
    "update_validation.sh",
    "update.sh",
    "telemetry_system.sh",
    "telemetry_maintenance.sh",
    "telemetry_modules.sh",
    "telemetry_vpn.sh",
    "telemetry_dhcp.sh",
    "telemetry_clients.sh",
    "telemetry_interfaces.sh",
    "telemetry_topology.sh",
    "telemetry_dns.sh",
    "telemetry_network.sh",
    "wifi_schedule.sh",
    "telemetry_wifi.sh",
    "telemetry.sh",
    "package_manager.sh",
    "capabilities.sh",
    "diagnostics.sh",
    "transaction_spec.sh",
    "transaction_state.sh",
    "transaction_recovery.sh",
    "transactions.sh",
    "commands.sh",
    "client_policy.sh",
    "idempotency.sh",
    "verification_modes.sh",
    "verification_runtime.sh",
    "verification_client.sh",
    "verification.sh",
    "command_result.sh",
    "command_dns_runtime.sh",
    "command_wifi_runtime.sh",
    "command_runtime.sh",
    "command_wifi.sh",
    "command_network_core.sh",
    "command_network_topology.sh",
    "command_network_services.sh",
    "command_network_policy.sh",
    "command_network.sh",
    "command_firewall.sh",
    "command_vpn.sh",
    "command_system.sh",
    "command_maintenance.sh",
    "command_modules.sh",
    "command_agent.sh",
    "command_terminal_transport.sh",
    "command_terminal_session.sh",
    "command_ssh.sh",
    "api.sh",
]


def shell_path() -> str | None:
    discovered = shutil.which("sh")
    if discovered:
        return discovered
    git_bash = Path(r"C:\Program Files\Git\usr\bin\sh.exe")
    return str(git_bash) if git_bash.is_file() else None


def shell_env() -> dict[str, str]:
    env = os.environ.copy()
    # Git Bash consumes its own POSIX paths; a Windows PATH separated with
    # semicolons makes even rm, awk and sleep disappear inside test scripts.
    env["PATH"] = "/usr/bin:/mingw64/bin"
    env["WRTMONITOR_LIB_DIR"] = str(LIB_DIR)
    return env


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def library_sources(prefix: str) -> str:
    return "\n".join(read_text(path) for path in sorted(LIB_DIR.glob(f"{prefix}*.sh")))


def source_libraries(prefix: str) -> str:
    return "\n".join(
        f". '{path.as_posix()}'" for path in sorted(LIB_DIR.glob(f"{prefix}*.sh"))
    )


def update_sources() -> str:
    return library_sources("update")


def source_update_libraries() -> str:
    return source_libraries("update")


def transaction_sources() -> str:
    return library_sources("transaction")


def test_agent_entrypoint_exists_and_is_thin():
    source = read_text(AGENT)
    expected_version = read_text(REPO_ROOT / "VERSION").strip()
    assert AGENT.exists()
    assert source.startswith("#!/bin/sh\nset -eu")
    assert len(source.splitlines()) <= 200
    assert f'AGENT_VERSION="{expected_version}"' in source
    for name in REQUIRED_LIBS:
        assert f"load_lib {name}" in source
    assert 'main "$@"' in source


def test_agent_loads_split_libraries_in_dependency_order():
    source = read_text(AGENT)
    ordered_groups = (
        (
            "update_version.sh",
            "update_crypto.sh",
            "update_storage.sh",
            "update_validation.sh",
            "update.sh",
        ),
        (
            "telemetry_dhcp.sh",
            "telemetry_clients.sh",
            "telemetry_interfaces.sh",
            "telemetry_topology.sh",
            "telemetry_dns.sh",
            "telemetry_network.sh",
        ),
        (
            "transaction_spec.sh",
            "transaction_state.sh",
            "transaction_recovery.sh",
            "transactions.sh",
        ),
        (
            "verification_modes.sh",
            "verification_runtime.sh",
            "verification_client.sh",
            "verification.sh",
        ),
        (
            "command_result.sh",
            "command_dns_runtime.sh",
            "command_wifi_runtime.sh",
            "command_runtime.sh",
        ),
        (
            "command_network_core.sh",
            "command_network_topology.sh",
            "command_network_services.sh",
            "command_network_policy.sh",
            "command_network.sh",
        ),
        (
            "command_terminal_transport.sh",
            "command_terminal_session.sh",
            "command_ssh.sh",
        ),
    )
    for group in ordered_groups:
        positions = [source.index(f"load_lib {name}") for name in group]
        assert positions == sorted(positions), group


def test_command_results_have_a_stable_machine_readable_contract():
    source = read_text(LIB_DIR / "command_result.sh")
    assert '"ok":true' in source
    assert '"ok":false' in source
    assert '"code":"ok"' in source
    assert '"error_detail"' in source


def test_lib_directory_contains_required_modules():
    assert LIB_DIR.is_dir()
    for name in REQUIRED_LIBS:
        assert (LIB_DIR / name).is_file()


def test_wifi_schedule_preserves_owner_state_and_reports_effective_state():
    source = read_text(LIB_DIR / "wifi_schedule.sh")
    telemetry = read_text(LIB_DIR / "telemetry_wifi.sh")
    command = read_text(LIB_DIR / "command_wifi.sh")
    assert "base_enabled" in source
    assert "applied" in source
    assert "effective_enabled" in telemetry
    assert "active_now" in telemetry
    assert "wrtmonitor.$schedule_ref.base_enabled" in command
    verification = library_sources("verification")
    assert "wifi.set_schedule)" in verification
    assert "wrtmonitor.$schedule_ref.weekdays" in verification
    assert "wifi.set_radio)" in verification


def test_disabled_wifi_schedule_does_not_publish_stale_window():
    telemetry = read_text(LIB_DIR / "telemetry_wifi.sh")
    assert 'if [ "$schedule_enabled" != 1 ]' in telemetry
    assert 'schedule_start=""' in telemetry
    assert 'schedule_stop=""' in telemetry
    assert 'days_json=""' in telemetry


def test_existing_mesh_password_is_not_replaced_by_an_empty_value():
    command = read_text(LIB_DIR / "command_wifi.sh")
    assert "mesh password is required for a new secured network" in command
    assert 'elif [ -n "$wifi_key" ]' in command
    assert 'uci -q delete "wireless.$mesh_iface.key"' in command


def test_manifest_lists_required_files():
    entries = [
        line.strip()
        for line in read_text(MANIFEST).splitlines()
        if line.strip() and not line.startswith("#")
    ]
    for name in (
        "wrtmonitor-agent",
        "wrtmonitor.init",
        "install-openwrt.sh",
        "agent-version.txt",
        "openwrt-agent-files.txt",
    ):
        assert name in entries
    for name in REQUIRED_LIBS:
        assert f"lib/{name}" in entries


def test_init_script_uses_procd_instead_of_a_stale_pid_file():
    source = read_text(ROOT / "wrtmonitor.init")
    assert "USE_PROCD=1" in source
    assert "start_service()" in source
    assert "procd_set_param command /usr/bin/wrtmonitor-agent daemon" in source
    assert "procd_set_param term_timeout 40" in source
    assert "procd_set_param respawn" in source
    assert "PID_FILE" not in source


def test_lan_postcondition_checks_static_address_and_netmask():
    source = library_sources("verification")
    assert "network.set_lan)" in source
    assert 'verify_uci_value "network.$interface.proto" static' in source
    assert 'actual_ip="${actual%%/*}"' in source
    assert 'expected_prefix="$(ipv4_netmask_prefix "$netmask"' in source
    assert '[ "$actual_prefix" = "$expected_prefix" ]' in source


def test_lan_noop_does_not_restart_the_network_stack():
    source = library_sources("command_network")
    assert "transaction_noop=1" in source
    assert "LAN configuration already matches" in source
    assert 'network_interface_cycle "$lan_interface"' in source
    assert "(sleep 3; /etc/init.d/network restart)" not in source


def test_uci_verifier_does_not_clobber_postcondition_values():
    verification = library_sources("verification")
    helper = verification.split("postcondition_mode_for_command()", 1)[0]

    assert 'verify_uci_key="$1"' in helper
    assert 'verify_uci_expected="$2"' in helper
    assert "verify_uci_actual=" in helper
    assert '\n    expected="$2"' not in helper
    assert "\n    actual=" not in helper


def test_dns_server_postcondition_checks_dhcp_values_not_unrelated_network_config():
    source = library_sources("verification")
    assert "dns.set_servers) verify_uci_package dhcp" in source
    assert "dns.set_servers) verify_uci_package network" not in source
    assert "actual=\"$(uci -q get 'dhcp.@dnsmasq[0].server'" in source


def test_run_lock_survives_command_substitutions_and_tracks_owner_pid():
    common = read_text(LIB_DIR / "common.sh")
    api = read_text(LIB_DIR / "api.sh")
    assert 'printf \'%s\\n\' "$$" >"$RUN_LOCK_DIR/pid"' in common
    assert "trap 'release_run_lock; exit 0' INT TERM HUP" in common
    acquire_source = common.split("acquire_lock()", 1)[1].split(
        "release_run_lock()", 1
    )[0]
    assert " EXIT " not in acquire_source
    assert api.count("release_run_lock") >= 2


def test_postcondition_verification_preserves_terminal_command_status():
    verification = library_sources("verification")
    commands = (LIB_DIR / "commands.sh").read_text(encoding="utf-8")

    assert "verification_status=$?" in verification
    assert not any(line.strip() == "status=$?" for line in verification.splitlines())
    assert 'command_payload="${3:-{}}"' not in commands
    assert '"^${package}([|[:space:]]|$)"' in verification


def test_telemetry_does_not_send_raw_wireless_configuration():
    telemetry = library_sources("telemetry")

    assert '"wireless_status"' not in telemetry
    assert "ubus_json network.wireless status" not in telemetry


def test_manifest_remains_compatible_with_legacy_updater():
    entries = [
        line.strip()
        for line in read_text(MANIFEST).splitlines()
        if line.strip() and not line.startswith("#")
    ]
    sums_text = read_text(SUMS)

    # Agents before signed manifests verify every listed payload file against
    # SHA256SUMS. The detached signature is downloaded separately by current
    # agents and cannot checksum itself without creating a circular manifest.
    assert "SHA256SUMS.sig" not in entries
    assert "SHA256SUMS.rsa.sig" not in entries
    assert 'download_file "$base/SHA256SUMS.sig"' in update_sources()
    assert 'download_file "$base/SHA256SUMS.sig"' in read_text(INSTALLER)
    assert 'download_file "$base/SHA256SUMS.rsa.sig"' in update_sources()
    assert 'download_file "$base/SHA256SUMS.rsa.sig"' in read_text(INSTALLER)
    for name in entries:
        if name == "SHA256SUMS.txt":
            continue
        assert f"  {name}" in sums_text or f" *{name}" in sums_text


def test_nlbwmon_runtime_repairs_empty_config_and_starts_service(tmp_path: Path):
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    system_root = tmp_path / "root"
    init_dir = system_root / "etc" / "init.d"
    init_dir.mkdir(parents=True)
    init_log = tmp_path / "nlbwmon-init.log"
    uci_log = tmp_path / "uci.log"
    init_script = init_dir / "nlbwmon"
    init_script.write_text(
        '#!/bin/sh\nprintf "%s\\n" "$1" >>"$NLBW_INIT_LOG"\nexit 0\n',
        encoding="utf-8",
    )
    init_script.chmod(0o755)
    env = shell_env()
    env["WRTMONITOR_SYSTEM_ROOT"] = system_root.as_posix()
    env["NLBW_INIT_LOG"] = init_log.as_posix()
    env["UCI_LOG"] = uci_log.as_posix()
    script = f"""
        set -eu
        . '{(LIB_DIR / "common.sh").as_posix()}'
        . '{(LIB_DIR / "dependencies.sh").as_posix()}'
        uci() {{
            printf '%s\\n' "$*" >>"$UCI_LOG"
            case "$*" in
                "-q get nlbwmon.@nlbwmon[0]") return 1 ;;
                "-q get nlbwmon.@nlbwmon[0].local_network") return 1 ;;
                "add nlbwmon nlbwmon") printf 'cfgfixture\\n' ;;
            esac
            return 0
        }}
        nlbw() {{ return 0; }}
        ensure_nlbwmon_runtime
    """
    subprocess.run([shell, "-c", script], check=True, env=env)
    uci_calls = uci_log.read_text(encoding="utf-8")
    assert "add nlbwmon nlbwmon" in uci_calls
    for network in ("192.168.0.0/16", "172.16.0.0/12", "10.0.0.0/8", "lan"):
        assert f"add_list nlbwmon.@nlbwmon[0].local_network={network}" in uci_calls
    assert init_log.read_text(encoding="utf-8").splitlines() == [
        "enable",
        "restart",
        "running",
    ]


def test_sha256sums_lists_payload_files():
    sums_text = read_text(SUMS)
    for name in (
        "wrtmonitor-agent",
        "wrtmonitor.init",
        "install-openwrt.sh",
        "agent-version.txt",
        "openwrt-agent-files.txt",
    ):
        assert f"  {name}" in sums_text or f" *{name}" in sums_text
    for name in REQUIRED_LIBS:
        assert f"  lib/{name}" in sums_text


def test_agent_and_libs_pass_shell_syntax():
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    subprocess.run([shell, "-n", str(AGENT)], check=True, env=shell_env())
    subprocess.run([shell, "-n", str(INSTALLER)], check=True, env=shell_env())
    for path in sorted(LIB_DIR.glob("*.sh")):
        subprocess.run([shell, "-n", str(path)], check=True, env=shell_env())


def test_bash_script_reports_the_protocol_success_status():
    source = read_text(LIB_DIR / "command_agent.sh")
    assert "agent.bash_script)" in source
    assert 'status="completed"' not in source


def test_openwrt_command_harness():
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    completed = subprocess.run(
        [shell, str(ROOT / "tests" / "harness" / "run.sh")],
        check=True,
        capture_output=True,
        text=True,
        env=shell_env(),
    )
    assert "OpenWrt command harness: PASS" in completed.stdout


def test_agent_uses_explicit_load_order():
    source = read_text(AGENT)
    assert "load_lib *.sh" not in source


def test_installer_replaces_stale_connection_identity_and_probes_server():
    source = read_text(INSTALLER)
    for assignment in (
        'uci set "wrtmonitor.main.server_url=$SERVER_URL"',
        'uci set "wrtmonitor.main.device_token=$DEVICE_TOKEN"',
        'uci set "wrtmonitor.main.device_id=$DEVICE_ID"',
        'uci set "wrtmonitor.main.name=$NAME"',
    ):
        assert assignment in source
    assert "write_connection_config" in source
    assert "/usr/bin/wrtmonitor-agent send-now" in source
    assert source.index("stop_existing_agent") < source.index("install_payload\n")
    assert source.index("/usr/bin/wrtmonitor-agent send-now") < source.index(
        "/etc/init.d/wrtmonitor start"
    )


def test_token_reinstall_resolves_identity_before_touching_runtime():
    source = read_text(INSTALLER)
    assert "resolve_device_identity()" in source
    assert "post_json /api/v1/agent/register" in source
    assert "uci -q delete wrtmonitor.main.device_id" not in source
    assert source.index("resolve_device_identity\n") < source.index(
        "prepare_work_dir\n"
    )
    assert source.index("system_preflight\n") < source.index("ensure_dependencies\n")
    assert source.index("installation_preflight\n") < source.index(
        "stop_existing_agent\n"
    )


def test_update_checks_version_before_writable_filesystem_preflight():
    source = update_sources()
    flow = source.split("check_for_update()", 1)[1]
    assert flow.index('comparison="$(compare_versions') < flow.index(
        'preflight_downloaded_files "$tmp_dir"'
    )


def test_update_staging_reports_failed_download_even_if_later_files_are_available(
    tmp_path: Path,
):
    script = source_update_libraries() + f"""
        update_source() {{ printf '%s' https://example.invalid; }}
        download_file() {{
            case "$1" in
                */openwrt-agent-files.txt) printf '%s\n' lib/first.sh lib/last.sh >"$2" ;;
                */lib/first.sh) return 1 ;;
                *) : >"$2" ;;
            esac
        }}
        if stage_update_downloads "{tmp_path.as_posix()}"; then exit 1; fi
    """
    subprocess.run(["sh", "-c", script], check=True)
    assert not (tmp_path / "lib/last.sh").exists()


def test_update_validation_aborts_on_syntax_error_in_earlier_library(tmp_path: Path):
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib/a.sh").write_text("if then\n")
    (tmp_path / "lib/z.sh").write_text(":\n")
    (tmp_path / "wrtmonitor-agent").write_text('AGENT_VERSION="1.0.0"\n')
    (tmp_path / "agent-version.txt").write_text("1.0.0\n")
    for name in (
        "wrtmonitor.init",
        "install-openwrt.sh",
        "openwrt-agent-files.txt",
        "SHA256SUMS.txt",
        "SHA256SUMS.sig",
    ):
        (tmp_path / name).touch()
    script = source_update_libraries() + f"""
        verify_manifest_signature() {{ return 0; }}
        if validate_download_set "{tmp_path.as_posix()}"; then exit 1; fi
    """
    subprocess.run(["sh", "-c", script], check=True, capture_output=True)


def test_agent_update_uses_complete_generations_and_switches_entrypoint_last():
    source = update_sources()
    apply_flow = source.split("apply_downloaded_files()", 1)[1].split(
        "validate_download_set()", 1
    )[0]
    assert 'generation_tmp="$RELEASES_DIR/.${generation_id}.$$"' in apply_flow
    assert 'atomic_pointer "$generation_id" "$RELEASES_DIR/current"' in apply_flow
    assert apply_flow.index(
        'atomic_pointer "$generation_id" "$RELEASES_DIR/current"'
    ) < apply_flow.index('mv "$AGENT_INSTALL_PATH.new" "$AGENT_INSTALL_PATH"')
    entrypoint = read_text(AGENT)
    assert 'CURRENT_RELEASE_POINTER="$RELEASES_DIR/current"' in entrypoint
    assert 'agent-version.txt")" = "$AGENT_VERSION"' in entrypoint
    status = read_text(LIB_DIR / "status.sh")
    assert "lib.previous/common.sh" in status
    assert "VERSION.previous" in status
    assert "prune_release_generations" in source


def test_incomplete_generation_never_replaces_installed_entrypoint(tmp_path: Path):
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    install_root = tmp_path / "install"
    payload = tmp_path / "payload"
    (install_root / "bin").mkdir(parents=True)
    (install_root / "init.d").mkdir(parents=True)
    (install_root / "lib").mkdir(parents=True)
    payload.mkdir()
    agent_path = install_root / "bin" / "wrtmonitor-agent"
    init_path = install_root / "init.d" / "wrtmonitor"
    agent_path.write_text("old-agent\n", encoding="utf-8")
    init_path.write_text("old-init\n", encoding="utf-8")
    (payload / "agent-version.txt").write_text("9.9.9\n", encoding="utf-8")
    (payload / "SHA256SUMS.txt").write_text("fixture\n", encoding="utf-8")
    script = f"""
        {source_update_libraries()}
        AGENT_INSTALL_PATH='{agent_path.as_posix()}'
        INIT_INSTALL_PATH='{init_path.as_posix()}'
        LIB_INSTALL_DIR='{(install_root / "lib").as_posix()}'
        RELEASES_DIR="$LIB_INSTALL_DIR/releases"
        if apply_downloaded_files '{payload.as_posix()}'; then
            exit 91
        fi
    """
    subprocess.run([shell, "-c", script], check=True, env=shell_env())
    assert agent_path.read_text(encoding="utf-8") == "old-agent\n"
    assert init_path.read_text(encoding="utf-8") == "old-init\n"
    assert not (install_root / "lib" / "releases" / "current").exists()


def test_complete_generation_is_activated_as_one_runtime(tmp_path: Path):
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    install_root = tmp_path / "install"
    payload = tmp_path / "payload"
    (install_root / "bin").mkdir(parents=True)
    (install_root / "init.d").mkdir(parents=True)
    (install_root / "lib").mkdir(parents=True)
    (payload / "lib").mkdir(parents=True)
    agent_path = install_root / "bin" / "wrtmonitor-agent"
    init_path = install_root / "init.d" / "wrtmonitor"
    agent_path.write_text("old-agent\n", encoding="utf-8")
    init_path.write_text("old-init\n", encoding="utf-8")
    (payload / "wrtmonitor-agent").write_text(
        "#!/bin/sh\necho new-agent\n", encoding="utf-8"
    )
    (payload / "wrtmonitor.init").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    (payload / "lib" / "common.sh").write_text("fixture=complete\n", encoding="utf-8")
    (payload / "agent-version.txt").write_text("9.9.9\n", encoding="utf-8")
    (payload / "SHA256SUMS.txt").write_text("fixture\n", encoding="utf-8")
    script = f"""
        set -eu
        {source_update_libraries()}
        AGENT_INSTALL_PATH='{agent_path.as_posix()}'
        INIT_INSTALL_PATH='{init_path.as_posix()}'
        LIB_INSTALL_DIR='{(install_root / "lib").as_posix()}'
        RELEASES_DIR="$LIB_INSTALL_DIR/releases"
        apply_downloaded_files '{payload.as_posix()}'
        current_id="$(cat "$RELEASES_DIR/current")"
        test "$(cat "$RELEASES_DIR/$current_id/agent-version.txt")" = 9.9.9
        test -r "$RELEASES_DIR/$current_id/common.sh"
    """
    subprocess.run([shell, "-c", script], check=True, env=shell_env())
    assert "new-agent" in agent_path.read_text(encoding="utf-8")
    releases = install_root / "lib" / "releases"
    current_id = (releases / "current").read_text(encoding="utf-8").strip()
    assert (releases / current_id / "common.sh").read_text(
        encoding="utf-8"
    ) == "fixture=complete\n"


def test_daemon_handoffs_after_command_driven_update():
    source = read_text(LIB_DIR / "api.sh")
    polling = source.index('if poll_commands "$wait_seconds"; then')
    handoff = source.index('if [ "$PENDING_AGENT_EXEC" = "1" ]; then', polling)
    failure = source.index('log_notice "command long-poll failed;', polling)
    assert polling < handoff < failure


def test_daemon_long_poll_preserves_telemetry_deadline_and_backoff():
    source = read_text(LIB_DIR / "api.sh")
    assert "next_telemetry_at=$((now + $(telemetry_interval_seconds)))" in source
    assert "flush_requested_telemetry" in source
    assert "TELEMETRY_REFRESH_REQUESTED=0" in source
    assert '[ "$wait_seconds" -le 25 ] || wait_seconds=25' in source
    assert "poll_backoff=$((poll_backoff * 2))" in source
    assert "poll_commands 0" in source


def test_requested_telemetry_refresh_is_flushed_immediately(tmp_path: Path):
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    marker = tmp_path / "telemetry-called"
    script = f"""
        set -eu
        . '{(LIB_DIR / "api.sh").as_posix()}'
        telemetry() {{ printf called >'{marker.as_posix()}'; }}
        telemetry_interval_seconds() {{ printf 60; }}
        date() {{ printf 100; }}
        log_notice() {{ :; }}
        TELEMETRY_REFRESH_REQUESTED=1
        next_telemetry_at=0
        flush_requested_telemetry
        test "$TELEMETRY_REFRESH_REQUESTED" = 0
        test "$next_telemetry_at" = 160
    """
    subprocess.run([shell, "-c", script], check=True, env=shell_env())
    assert marker.read_text(encoding="utf-8") == "called"


def test_legacy_six_hour_update_interval_is_migrated():
    source = update_sources()
    assert 'DEFAULT_UPDATE_INTERVAL_HOURS="1"' in source
    assert 'if [ "$hours" = "6" ]; then' in source
    assert 'hours="$DEFAULT_UPDATE_INTERVAL_HOURS"' in source


def test_no_basic_bashisms_in_agent_libs():
    forbidden = ("[[ ", '[["', "\nsource ", "mapfile", "pipefail")
    for path in [AGENT, INSTALLER, *sorted(LIB_DIR.glob("*.sh"))]:
        source = read_text(path)
        for item in forbidden:
            assert item not in source


def test_management_telemetry_contains_real_router_configuration():
    telemetry = library_sources("telemetry")
    for field in (
        "ipv4_details",
        "netmask",
        "pools",
        "zonename",
        "timezone",
        "ntp_servers",
    ):
        assert field in telemetry
    assert 'uci -q get "network.$name.netmask"' in telemetry
    assert 'uci -q get "dhcp.$pool_name.leasetime"' in telemetry


def test_guest_network_does_not_use_a_fixed_demo_address():
    commands = library_sources("command")
    assert "network.wrtmonitor_guest.ipaddr=192.168.3.1" not in commands
    assert 'guest_subnet="192.168.$guest_octet.0/24"' in commands


def test_smoke_cli_version():
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    completed = subprocess.run(
        [shell, str(AGENT), "version"],
        check=True,
        capture_output=True,
        text=True,
        env=shell_env(),
    )
    assert completed.stdout.strip() == read_text(REPO_ROOT / "VERSION").strip()


def test_smoke_cli_capabilities_json():
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    completed = subprocess.run(
        [shell, str(AGENT), "capabilities", "--json"],
        check=True,
        capture_output=True,
        text=True,
        env=shell_env(),
    )
    payload = json.loads(completed.stdout)
    capabilities_source = read_text(LIB_DIR / "capabilities.sh")
    expected_version = int(
        capabilities_source.split('CAPABILITIES_VERSION="', 1)[1].split('"', 1)[0]
    )
    assert payload["agent"]["capabilities_version"] == expected_version
    assert payload["capabilities"]["agent.status"] is True
    assert isinstance(payload["capabilities"]["agent.update"], bool)
    assert payload["capability_details"]["agent.status"]["reason"] == "available"
    assert "maintenance.backup" in payload["capabilities"]
    assert "maintenance.sysupgrade.check" in payload["capabilities"]
    assert "maintenance.diagnostics.bundle" in payload["capabilities"]


def test_maintenance_handlers_and_multiline_json_escape_are_present():
    commands = library_sources("command")
    common = read_text(LIB_DIR / "common.sh")
    capabilities = read_text(LIB_DIR / "capabilities.sh")
    for command in (
        "maintenance.package.install",
        "maintenance.backup.create",
        "maintenance.backup.restore",
        "maintenance.sysupgrade.check",
        "maintenance.logs.read",
        "maintenance.cron.set",
        "maintenance.diagnostics.bundle",
        "maintenance.recovery.enable",
    ):
        assert command in commands
    assert 'if (NR > 1) printf "\\\\n"' in common
    assert "system package removal is not allowed" in commands
    assert "maintenance.backup) has_commands sysupgrade tar base64" in capabilities
    assert "has_commands sysupgrade tar gzip" not in capabilities


def test_capability_detection_reflects_openwrt_runtime(tmp_path: Path):
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    system_root = tmp_path / "root"
    command_dir = tmp_path / "bin"
    (system_root / "proc").mkdir(parents=True)
    (system_root / "etc" / "init.d").mkdir(parents=True)
    (system_root / "etc" / "config").mkdir(parents=True)
    (system_root / "sys" / "class" / "ieee80211" / "phy0").mkdir(parents=True)
    (system_root / "tmp").mkdir(parents=True)
    command_dir.mkdir()
    for name in ("uptime", "loadavg", "cpuinfo"):
        (system_root / "proc" / name).write_text("fixture\n", encoding="utf-8")
    (system_root / "tmp" / "dhcp.leases").write_text("", encoding="utf-8")
    for service in ("network", "dnsmasq", "firewall", "sysntpd", "wrtmonitor", "sqm"):
        path = system_root / "etc" / "init.d" / service
        path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        path.chmod(0o755)
    for command in (
        "uci",
        "ubus",
        "jsonfilter",
        "wifi",
        "ifup",
        "ifdown",
        "ip",
        "reboot",
        "nslookup",
        "curl",
        "sha256sum",
        "nlbw",
        "apk",
        "sysupgrade",
    ):
        path = command_dir / command
        path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        path.chmod(0o755)
    env = shell_env()
    env["PATH"] = command_dir.as_posix() + ":" + env["PATH"]
    env["WRTMONITOR_SYSTEM_ROOT"] = system_root.as_posix()
    completed = subprocess.run(
        [shell, str(AGENT), "capabilities", "--json"],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    payload = json.loads(completed.stdout)
    assert payload["capabilities"]["wifi.radio.configure"] is True
    assert payload["capabilities"]["wifi.manage_ssid"] is True
    assert payload["capabilities"]["wifi.schedule"] is True
    assert isinstance(payload["capabilities"]["wifi.mesh"], bool)
    assert payload["capabilities"]["maintenance.packages.read"] is True
    assert payload["capabilities"]["maintenance.packages.write"] is True
    assert payload["capabilities"]["maintenance.backup"] is True


def test_apk_maintenance_telemetry_is_normalized(tmp_path: Path):
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    command_dir = tmp_path / "bin"
    command_dir.mkdir()
    apk = command_dir / "apk"
    apk.write_text(
        """#!/bin/sh
case "$*" in
  "list --installed --manifest")
    printf 'base-files 1.0\\ncurl 8.0\\n'
    ;;
  "query --upgradable --fields name,version *")
    printf 'Name: curl\\nVersion: 8.1\\n\\n'
    ;;
esac
""",
        encoding="utf-8",
    )
    apk.chmod(0o755)
    env = shell_env()
    env["PATH"] = command_dir.as_posix() + ":" + env["PATH"]
    script = f"""
        set -eu
        . '{(LIB_DIR / "common.sh").as_posix()}'
        . '{(LIB_DIR / "package_manager.sh").as_posix()}'
        . '{(LIB_DIR / "capabilities.sh").as_posix()}'
        {source_libraries("telemetry")}
        maintenance_json
    """
    completed = subprocess.run(
        [shell, "-c", script],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    payload = json.loads(completed.stdout)
    assert payload["packages"]["manager"] == "apk"
    assert payload["packages"]["installed"] == 2
    assert payload["packages"]["upgradable"] == 1
    assert payload["packages"]["upgradable_items"] == [
        {"name": "curl", "current_version": "8.0", "available_version": "8.1"}
    ]


def test_apk_maintenance_telemetry_supports_legacy_manifest_fallback(tmp_path: Path):
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    command_dir = tmp_path / "bin"
    command_dir.mkdir()
    apk = command_dir / "apk"
    apk.write_text(
        """#!/bin/sh
case "$*" in
  "list --installed --manifest")
    printf 'base-files 1.0\\ncurl 8.0\\n'
    ;;
  "list --upgradeable --manifest")
    printf 'curl 8.1\\n'
    ;;
esac
""",
        encoding="utf-8",
    )
    apk.chmod(0o755)
    env = shell_env()
    env["PATH"] = command_dir.as_posix() + ":" + env["PATH"]
    script = f"""
        set -eu
        . '{(LIB_DIR / "common.sh").as_posix()}'
        . '{(LIB_DIR / "package_manager.sh").as_posix()}'
        . '{(LIB_DIR / "capabilities.sh").as_posix()}'
        {source_libraries("telemetry")}
        maintenance_json
    """
    completed = subprocess.run(
        [shell, "-c", script],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    payload = json.loads(completed.stdout)
    assert payload["packages"]["upgradable"] == 1
    assert payload["packages"]["upgradable_items"] == [
        {"name": "curl", "current_version": "8.0", "available_version": "8.1"}
    ]


def test_apk_package_operations_use_native_commands(tmp_path: Path):
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    command_dir = tmp_path / "bin"
    command_dir.mkdir()
    apk_log = tmp_path / "apk.log"
    apk = command_dir / "apk"
    apk.write_text(
        '#!/bin/sh\nprintf \'%s\\n\' "$*" >>"$APK_LOG"\n',
        encoding="utf-8",
    )
    apk.chmod(0o755)
    env = shell_env()
    env["PATH"] = command_dir.as_posix() + ":" + env["PATH"]
    env["APK_LOG"] = "apk.log"
    script = f"""
        set -eu
        . '{(LIB_DIR / "package_manager.sh").as_posix()}'
        . '{(LIB_DIR / "capabilities.sh").as_posix()}'
        package_refresh_indexes
        package_apply install curl
        package_apply upgrade curl
        package_apply remove curl
    """
    subprocess.run([shell, "-c", script], check=True, env=env, cwd=tmp_path)
    assert apk_log.read_text(encoding="utf-8").splitlines() == [
        "update",
        "add curl",
        "upgrade curl",
        "del curl",
    ]


def test_package_upgrade_postcondition_requires_candidate_to_disappear(tmp_path: Path):
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    command_dir = tmp_path / "bin"
    command_dir.mkdir()
    upgrade_state = tmp_path / "upgrade-available"
    upgrade_state.write_text("1\n", encoding="utf-8")
    apk = command_dir / "apk"
    apk.write_text(
        """#!/bin/sh
case "$*" in
  "list --installed --manifest") printf 'curl 8.0\\n' ;;
  "query --upgradable --fields name,version *")
    [ -f "$UPGRADE_STATE" ] && printf 'Name: curl\\nVersion: 8.1\\n\\n'
    ;;
esac
""",
        encoding="utf-8",
    )
    apk.chmod(0o755)
    env = shell_env()
    env["PATH"] = command_dir.as_posix() + ":" + env["PATH"]
    env["UPGRADE_STATE"] = upgrade_state.as_posix()
    payload = tmp_path / "payload.json"
    payload.write_text('{"package":"curl"}', encoding="utf-8")
    script = f"""
        set -eu
        . '{(LIB_DIR / "package_manager.sh").as_posix()}'
        . '{(LIB_DIR / "verification_runtime.sh").as_posix()}'
        json_get_string() {{ printf curl; }}
        if verify_package_postcondition maintenance.package.upgrade '{payload.as_posix()}'; then
            exit 1
        fi
        rm -f '{upgrade_state.as_posix()}'
        verify_package_postcondition maintenance.package.upgrade '{payload.as_posix()}'
    """
    subprocess.run([shell, "-c", script], check=True, env=env)


def test_package_upgrade_uses_upgrade_action_and_reports_versions():
    source = read_text(LIB_DIR / "command_maintenance.sh")
    assert (
        '[ "$command_type" = maintenance.package.upgrade ] && package_action=upgrade'
        in source
    )
    assert "package_version_before=" in source
    assert "package_target_version=" in source
    assert "package_version_after=" in source


def test_package_postcondition_explains_remaining_candidate():
    source = read_text(LIB_DIR / "verification_runtime.sh")
    assert (
        'POSTCONDITION_ERROR_MESSAGE="package $package remains at $installed_version; expected $remaining_candidate"'
        in source
    )


def test_package_commands_request_immediate_telemetry_refresh():
    source = read_text(LIB_DIR / "command_maintenance.sh")
    assert source.count("TELEMETRY_REFRESH_REQUESTED=1") >= 2
    assert '\\"remaining_upgrades\\":$remaining_upgrade_count' in source


def test_config_transaction_restores_saved_uci_file(tmp_path: Path):
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    system_root = tmp_path / "root"
    status_dir = tmp_path / "status"
    command_dir = tmp_path / "bin"
    config_dir = system_root / "etc" / "config"
    service_dir = system_root / "etc" / "init.d"
    config_dir.mkdir(parents=True)
    service_dir.mkdir(parents=True)
    command_dir.mkdir()
    network_config = config_dir / "network"
    network_config.write_text("original\n", encoding="utf-8")
    for name in ("uci", "wifi"):
        path = command_dir / name
        path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        path.chmod(0o755)
    network_service = service_dir / "network"
    network_service.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    network_service.chmod(0o755)
    env = shell_env()
    env["PATH"] = command_dir.as_posix() + ":" + env["PATH"]
    env["WRTMONITOR_SYSTEM_ROOT"] = system_root.as_posix()
    env["WRTMONITOR_STATUS_DIR"] = status_dir.as_posix()
    script = f"""
        set -eu
        . '{(LIB_DIR / "common.sh").as_posix()}'
        {source_libraries("transaction")}
        transaction_begin test-transaction network.set_lan 90
        printf 'changed\\n' >'{network_config.as_posix()}'
        transaction_restore test-transaction
        grep -q '^original$' '{network_config.as_posix()}'
        grep -q '^state=rolled_back$' '{(status_dir / "config-transactions" / "test-transaction" / "meta").as_posix()}'
    """
    subprocess.run([shell, "-c", script], check=True, env=env)


def test_smoke_cli_diagnostics_json():
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    completed = subprocess.run(
        [shell, str(AGENT), "diagnostics"],
        check=True,
        capture_output=True,
        text=True,
        env=shell_env(),
    )
    assert '"dependencies"' in completed.stdout
    assert '"wifi"' in completed.stdout


def test_installer_bootstraps_runtime_dependencies():
    source = read_text(INSTALLER)
    assert "ensure_dependencies()" in source
    assert "package_manager_name()" in source
    assert "apk update" in source
    assert 'apk add "$@"' in source
    assert "opkg update" in source
    assert 'opkg install "$@"' in source
    assert "--clean" in source
    assert "--remove-config" in source
    for dependency in (
        "curl",
        "jsonfilter",
        "ca-bundle",
        "uci",
        "ubus",
        "coreutils-sha256sum",
        "coreutils-base64",
        "openssl-util",
    ):
        assert dependency in source
    assert "ensure_optional_dependencies()" in source
    for package in ("wireguard-tools", "openvpn-openssl", "pbr"):
        assert package in source
    assert "wrtmonitor-agent ensure-dependencies" in source


def test_traffic_counters_above_2gib_and_bridge_ports(tmp_path):
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    env = shell_env()
    env["WRTMONITOR_SYSTEM_ROOT"] = tmp_path.as_posix()
    (tmp_path / "sys/class/net/br-lan/bridge").mkdir(parents=True)
    stats = tmp_path / "proc/net/dev"
    stats.parent.mkdir(parents=True)

    def read():
        return json.loads(
            subprocess.check_output(
                [shell, "-c", ". ./telemetry_system.sh; traffic_json"],
                cwd=LIB_DIR,
                env=env,
                text=True,
            )
        )

    assert read() == {"rx_bytes": None, "tx_bytes": None}
    stats.write_text(
        "header\nheader\nlo: 25 0 0 0 0 0 0 0 25\n"
        "br-lan: 100 0 0 0 0 0 0 0 200\n"
        "eth0: 2327468575 0 0 0 0 0 0 0 4294967296\n"
        "eth1: 10 0 0 0 0 0 0 0 12\n"
    )
    assert read() == {
        "source": "netdev_no_bridges",
        "rx_bytes": 2327468585,
        "tx_bytes": 4294967308,
    }


@pytest.mark.parametrize("radio", [False, True])
def test_wifi_tools_required_only_with_radio(radio, tmp_path):
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    if radio:
        (tmp_path / "sys/class/ieee80211/phy0").mkdir(parents=True)
    script = """
        set -eu
        . ./dependencies.sh
        . ./telemetry_wifi.sh
        iw() { return 1; }
        required_dependency_specs
    """
    env = shell_env()
    env["WRTMONITOR_SYSTEM_ROOT"] = tmp_path.as_posix()
    specs = subprocess.check_output(
        [shell, "-c", script], cwd=LIB_DIR, text=True, env=env
    ).splitlines()
    assert "nlbw|nlbwmon" in specs
    for spec in ("iw|iw", "iwinfo|iwinfo"):
        assert (spec in specs) is radio


def test_required_dependency_manifest_covers_runtime_features():
    source = read_text(LIB_DIR / "dependencies.sh")
    for dependency in (
        "nlbw|nlbwmon",
        "sysupgrade|base-files",
        "tar|tar",
        "base64|coreutils-base64",
        "openssl|openssl-util",
        "ethtool|ethtool",
        "stty|coreutils-stty",
        "iwinfo|iwinfo",
        "ip|ip-full",
        "tc|tc-full",
        "kmod-sched-core",
        "kmod-sched-flower",
        "kmod-sched-act-police",
        "ca-bundle",
    ):
        assert dependency in source
    assert "ensure_nlbwmon_runtime" in source
    assert "nlbwmon_runtime_status" in source
    assert "traffic_control_healthy" in source


def test_client_policy_verifier_checks_exact_runtime_filter_and_rollback():
    policy = read_text(LIB_DIR / "client_policy.sh")
    verification = library_sources("verification")
    transactions = transaction_sources()
    assert "client_policy_filter_matches" in policy
    assert 'grep -Fq "_mac $mac"' in policy
    assert "actual_kbps" in policy
    assert "other_pref" in policy
    assert "candidate=$((candidate + 1))" in policy
    assert 'client_policy_filter_matches "$device" ingress' in verification
    assert 'client_policy_filter_matches "$device" egress' in verification
    assert '[ "$command_type" = client.set_policy ]' in transactions
    assert 'client_policy_delete_filter "$current_device" ingress' in transactions
    assert "client_policy_complement_weekdays" in policy
    assert "client_policy_clear_firewall_rules" in policy
    assert 'client_policy_set_reject_rule "$client_after_ref"' in library_sources(
        "command_network"
    )
    assert "firewall.$policy_after_ref.start_time" in verification
    assert "firewall.$policy_days_ref.weekdays" in verification


def test_update_manifest_signature_is_required_and_valid(tmp_path: Path):
    shell = shell_path()
    openssl = shutil.which("openssl")
    if not shell or not openssl:
        pytest.skip("sh or openssl is not available")
    sums = tmp_path / "SHA256SUMS.txt"
    signature = tmp_path / "SHA256SUMS.sig"
    private_key = tmp_path / "private.pem"
    public_key = tmp_path / "public.pem"
    signature_binary = tmp_path / "signature.bin"
    shutil.copy2(SUMS, sums)
    subprocess.run(
        [openssl, "genpkey", "-algorithm", "ED25519", "-out", private_key],
        check=True,
    )
    subprocess.run(
        [openssl, "pkey", "-in", private_key, "-pubout", "-out", public_key],
        check=True,
    )
    subprocess.run(
        [
            openssl,
            "pkeyutl",
            "-sign",
            "-inkey",
            private_key,
            "-rawin",
            "-in",
            sums,
            "-out",
            signature_binary,
        ],
        check=True,
    )
    signature.write_bytes(base64.b64encode(signature_binary.read_bytes()) + b"\n")
    script = f'''
        set -eu
        {source_update_libraries()}
        write_update_public_key() {{ cp "{public_key.as_posix()}" "$1"; }}
        verify_manifest_signature "{tmp_path.as_posix()}"
    '''
    subprocess.run([shell, "-c", script], check=True, env=shell_env())
    sums.write_text(sums.read_text(encoding="utf-8") + "tampered\n", encoding="utf-8")
    completed = subprocess.run([shell, "-c", script], env=shell_env())
    assert completed.returncode != 0


def test_rsa_manifest_signature_supports_legacy_openssl_path(tmp_path: Path):
    shell = shell_path()
    openssl = shutil.which("openssl")
    if not shell or not openssl:
        pytest.skip("sh or openssl is not available")
    sums = tmp_path / "SHA256SUMS.txt"
    signature = tmp_path / "SHA256SUMS.rsa.sig"
    private_key = tmp_path / "private.pem"
    public_key = tmp_path / "public.pem"
    signature_binary = tmp_path / "signature.bin"
    shutil.copy2(SUMS, sums)
    subprocess.run(
        [openssl, "genpkey", "-algorithm", "RSA", "-out", private_key],
        check=True,
    )
    subprocess.run(
        [openssl, "pkey", "-in", private_key, "-pubout", "-out", public_key],
        check=True,
    )
    subprocess.run(
        [
            openssl,
            "dgst",
            "-sha256",
            "-sign",
            private_key,
            "-out",
            signature_binary,
            sums,
        ],
        check=True,
    )
    signature.write_bytes(base64.b64encode(signature_binary.read_bytes()) + b"\n")
    script = f'''
        set -eu
        {source_update_libraries()}
        write_update_rsa_public_key() {{ cp "{public_key.as_posix()}" "$1"; }}
        verify_manifest_signature "{tmp_path.as_posix()}"
    '''
    subprocess.run([shell, "-c", script], check=True, env=shell_env())
    sums.write_text(sums.read_text(encoding="utf-8") + "tampered\n", encoding="utf-8")
    completed = subprocess.run([shell, "-c", script], env=shell_env())
    assert completed.returncode != 0


def test_rsa_manifest_signature_accepts_legacy_trust_key(tmp_path: Path):
    shell = shell_path()
    openssl = shutil.which("openssl")
    if not shell or not openssl:
        pytest.skip("sh or openssl is not available")
    sums = tmp_path / "SHA256SUMS.txt"
    signature = tmp_path / "SHA256SUMS.rsa.sig"
    private_key = tmp_path / "legacy-private.pem"
    public_key = tmp_path / "legacy-public.pem"
    signature_binary = tmp_path / "legacy-signature.bin"
    shutil.copy2(SUMS, sums)
    subprocess.run(
        [openssl, "genpkey", "-algorithm", "RSA", "-out", private_key], check=True
    )
    subprocess.run(
        [openssl, "pkey", "-in", private_key, "-pubout", "-out", public_key],
        check=True,
    )
    subprocess.run(
        [
            openssl,
            "dgst",
            "-sha256",
            "-sign",
            private_key,
            "-out",
            signature_binary,
            sums,
        ],
        check=True,
    )
    signature.write_bytes(base64.b64encode(signature_binary.read_bytes()) + b"\n")
    script = f'''
        set -eu
        {source_update_libraries()}
        write_update_rsa_public_key() {{ printf '%s\n' invalid >"$1"; }}
        write_update_legacy_rsa_public_key() {{ cp "{public_key.as_posix()}" "$1"; }}
        verify_manifest_signature "{tmp_path.as_posix()}"
    '''
    subprocess.run([shell, "-c", script], check=True, env=shell_env())


@pytest.mark.parametrize(
    "release_key", [ED25519_PUBLIC_KEY, RSA_PUBLIC_KEY, LEGACY_RSA_PUBLIC_KEY]
)
def test_embedded_update_key_matches_release_key(release_key: Path):
    expected = read_text(release_key).strip()
    for source in (update_sources(), read_text(INSTALLER)):
        assert expected in source


def test_installer_stops_all_stale_agent_processes_before_reinstall():
    source = read_text(INSTALLER)
    assert 'old_pids="$(pidof wrtmonitor-agent' in source
    assert "for old_pid in $old_pids" in source
    assert "rm -rf /tmp/wrtmonitor-agent.lock" in source


def test_disabled_pbr_does_not_turn_a_valid_policy_write_into_failure():
    common = read_text(LIB_DIR / "common.sh")
    vpn = read_text(LIB_DIR / "command_vpn.sh")
    transactions = transaction_sources()
    assert "service_restart_if_enabled()" in common
    assert "service_restart_if_enabled pbr config.enabled pbr" in vpn
    assert "service_restart_if_enabled pbr config.enabled pbr" in transactions


def test_terminal_command_result_is_cached_for_replay(tmp_path: Path):
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    status_dir = tmp_path / "status"
    command_id = "12345678-1234-1234-1234-123456789abc"
    script = f'''
        set -eu
        export WRTMONITOR_STATUS_DIR="{status_dir.as_posix()}"
        . "{(LIB_DIR / "common.sh").as_posix()}"
        . "{(LIB_DIR / "idempotency.sh").as_posix()}"
        api() {{ return 0; }}
        ensure_state_dirs
        report_command_result "{command_id}" success '{{"changed":true}}'
        cached_command_result "{command_id}"
    '''
    completed = subprocess.run(
        [shell, "-c", script],
        check=True,
        capture_output=True,
        text=True,
        env=shell_env(),
    )
    assert json.loads(completed.stdout) == {
        "status": "success",
        "result": {"message": "command already completed; duplicate suppressed"},
    }


def test_terminal_transport_uses_finite_chunks_and_readiness_handshake():
    source = library_sources("command_terminal") + read_text(LIB_DIR / "command_ssh.sh")
    assert "--upload-file" not in source
    assert 'exec 4<"$output_fifo"' in source
    assert 'dd of="$chunk_file" bs=4096 count=1 <&4' in source
    assert "exec 4<&-" in source
    assert '--data-binary "@$chunk_file"' in source
    assert ': >"$work_dir/up.ready"' in source
    assert ': >"$work_dir/down.ready"' in source
    assert '[ -e "$work_dir/up.ready" ] && [ -e "$work_dir/down.ready" ]' in source
    assert "-n wrt-terminal" not in source
    assert '-O "$launch_log"' not in source
    assert 'exec >>"$launch_log" 2>&1' in source
    assert "terminal startup readiness timeout" in source


@pytest.mark.parametrize("authenticated", [True, False])
def test_terminal_startup_distinguishes_short_session_from_failed_start(
    tmp_path: Path, authenticated: bool
):
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    source = read_text(LIB_DIR / "command_terminal_transport.sh")
    readiness = (
        "ready=0\n"
        + source.split("    ready=0\n", 1)[1].split(
            '    if [ "$ready" -ne 1 ]; then', 1
        )[0]
    )
    if authenticated:
        (tmp_path / "up.ready").touch()
        (tmp_path / "down.ready").touch()
    script = f"""set -eu
        work_dir='{tmp_path.as_posix()}'
        launch_file="$work_dir/launch"
        pid_pty=999999
        kill() {{ return 1; }}
        {readiness}
        printf '%s\\n' "$ready"
        cat "$launch_file"
    """
    completed = subprocess.run(
        [shell, "-c", script],
        check=True,
        text=True,
        capture_output=True,
        env=shell_env(),
        timeout=10,
    )
    assert completed.stdout.splitlines() == (
        ["1", "ready"]
        if authenticated
        else ["0", "failed: PTY process exited during startup"]
    )


def test_terminal_up_loop_delivers_router_output_as_a_finite_request(tmp_path: Path):
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    work_dir = tmp_path / "terminal"
    capture = tmp_path / "capture"
    script = f'''
        set -eu
        {source_libraries("command_terminal")}
        . "{(LIB_DIR / "command_ssh.sh").as_posix()}"
        mkdir -p "{work_dir.as_posix()}"
        mkfifo "{(work_dir / "output").as_posix()}"
        : >"{(work_dir / "active").as_posix()}"
        server_url() {{ printf 'https://server.test'; }}
        device_token() {{ printf 'token'; }}
        curl() {{
            data=''
            while [ "$#" -gt 0 ]; do
                if [ "$1" = '--data-binary' ]; then
                    shift
                    data="$1"
                fi
                shift
            done
            case "$data" in
                '') return 0 ;;
                @*)
                    cat "${{data#@}}" >"{capture.as_posix()}"
                    rm -f "{(work_dir / "active").as_posix()}"
                    return 0
                    ;;
            esac
        }}
        (printf 'router-prompt' >"{(work_dir / "output").as_posix()}") &
        terminal_up_loop '12345678-1234-1234-1234-123456789abc' "{work_dir.as_posix()}"
        test -e "{(work_dir / "up.ready").as_posix()}"
        test "$(cat "{capture.as_posix()}")" = 'router-prompt'
    '''
    subprocess.run([shell, "-c", script], check=True, env=shell_env(), timeout=10)


def test_terminal_command_reports_supervisor_startup_failure(tmp_path: Path):
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    session_id = "12345678-1234-1234-1234-123456789abc"
    daemon_stub = tmp_path / "start-stop-daemon"
    daemon_stub.write_text(
        "#!/bin/sh\n"
        f"printf '%s\\n' 'failed: PTY transport rejected by server' "
        f">'/tmp/wrtmonitor-terminal-{session_id}.launch'\n",
        encoding="utf-8",
    )
    daemon_stub.chmod(0o755)
    script = f'''
        set -eu
        {source_libraries("command_terminal")}
        . "{(LIB_DIR / "command_ssh.sh").as_posix()}"
        AGENT_SCRIPT=/usr/bin/wrtmonitor-agent
        script() {{ :; }}
        json_get_string() {{ printf '{session_id}'; }}
        json_get_number() {{ printf '80'; }}
        command_failed_result() {{ printf '{{"message":"%s"}}' "$1"; }}
        command_success_result() {{ printf '{{"message":"%s"}}' "$1"; }}
        payload='{{"session_id":"{session_id}","columns":80,"rows":24}}'
        if handle_command_agent_ssh_session '87654321-4321-4321-4321-cba987654321' "$payload"; then
            exit 1
        fi
        test "$status" = failed
        case "$result" in *'PTY transport rejected by server'*) ;; *) exit 1 ;; esac
    '''
    env = shell_env()
    env["PATH"] = f"{tmp_path.as_posix()}:{env['PATH']}"
    subprocess.run([shell, "-c", script], check=True, env=env, timeout=10)


def test_command_execution_does_not_run_competing_telemetry_refresh():
    commands = read_text(LIB_DIR / "commands.sh")
    transactions = transaction_sources()
    assert 'report_command_result "$command_id" "$status" "$result"' in commands
    assert 'report_command_result "$command_id" success "$result"' in transactions
    assert "refresh_state_after_command" not in commands
    assert "refresh_state_after_command" not in transactions


def test_service_action_stops_a_hung_init_script(tmp_path: Path):
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    service_dir = tmp_path / "etc" / "init.d"
    service_dir.mkdir(parents=True)
    hung_service = service_dir / "dnsmasq"
    hung_service.write_text("#!/bin/sh\nwhile :; do :; done\n", encoding="utf-8")
    hung_service.chmod(0o755)
    script = f'''
        . "{(LIB_DIR / "common.sh").as_posix()}"
        export WRTMONITOR_SYSTEM_ROOT="{tmp_path.as_posix()}"
        service_action dnsmasq restart 1
        test "$?" -eq 124
    '''
    started = time.monotonic()
    completed = subprocess.run(
        [shell, "-c", script],
        capture_output=True,
        text=True,
        env=shell_env(),
        timeout=5,
    )
    assert completed.returncode == 0, completed.stderr
    assert time.monotonic() - started < 4


def test_dns_management_uses_bounded_service_actions():
    network = library_sources("command_network")
    runtime = "\n".join(
        (
            library_sources("command_dns_runtime"),
            library_sources("command_runtime"),
        )
    )
    transactions = transaction_sources()
    assert "service_action dnsmasq restart 20" in network
    assert "service_action dnsmasq restart 20" in runtime
    assert "service_action dnsmasq restart 20" in transactions
    assert "/etc/init.d/dnsmasq restart" not in runtime


def test_nlbwmon_traffic_parser_uses_named_columns_and_reports_source_state():
    source = library_sources("telemetry")
    dependencies = read_text(LIB_DIR / "dependencies.sh")
    assert 'column["mac"]' in source
    assert 'column["rx_bytes"]' in source
    assert 'column["tx_bytes"]' in source
    assert '"traffic":{"available":%s,"status":"%s","records":%s' in source
    assert '"recovery_attempted":%s' in source
    assert "ensure_nlbwmon_runtime" in source
    assert "nlbw -c csv -g mac -o mac -n -q" in dependencies
    assert "nlbw -c csv -g mac -n -q -s ';'" not in dependencies
    assert "awk -F '\\t'" in source
    assert 'traffic_status="invalid_output"' in source


def test_nlbwmon_traffic_parser_reads_real_tab_separated_counters(tmp_path: Path):
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    init_script = tmp_path / "etc" / "init.d" / "nlbwmon"
    init_script.parent.mkdir(parents=True)
    init_script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    init_script.chmod(0o755)
    script = f"""
        set -eu
        . '{(LIB_DIR / "common.sh").as_posix()}'
        {source_libraries("telemetry_dhcp")}
        {source_libraries("telemetry_clients")}
        export WRTMONITOR_SYSTEM_ROOT='{tmp_path.as_posix()}'
        nlbw() {{ return 0; }}
        ip() {{ return 0; }}
        nlbwmon_runtime_status() {{ printf ready; }}
        nlbw_query_csv() {{
            printf 'mac\tconns\trx_bytes\trx_pkts\ttx_bytes\ttx_pkts\n'
            printf '02:11:22:33:44:55\t3\t1234\t4\t5678\t6\n'
        }}
        dhcp_json() {{ printf '{{"leases":[],"static_leases":[],"pools":[]}}'; }}
        clients_json
    """
    completed = subprocess.run(
        [shell, "-c", script],
        check=True,
        capture_output=True,
        text=True,
        env=shell_env(),
    )
    payload = json.loads(completed.stdout)
    assert payload["traffic"] == {
        "available": True,
        "status": "ready",
        "records": 1,
        "installed": True,
        "service": "running",
        "recovery_attempted": False,
        "error": "",
    }
    assert payload["neighbours"] == [
        {
            "mac": "02:11:22:33:44:55",
            "state": "traffic",
            "rx_bytes": 1234,
            "tx_bytes": 5678,
        }
    ]


def test_wifi_survey_reports_observed_driver_values():
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    script = f"""
        set -eu
        . '{(LIB_DIR / "common.sh").as_posix()}'
        {source_libraries("telemetry")}
        iw() {{
            cat <<'EOF'
Survey data from phy1-ap0
        frequency: 5180 MHz [in use]
        noise: -95 dBm
        channel active time: 1000 ms
        channel busy time: 421 ms
        channel receive time: 201 ms
        channel transmit time: 111 ms
EOF
        }}
        wifi_survey_json phy1-ap0
    """
    completed = subprocess.run(
        [shell, "-c", script],
        check=True,
        capture_output=True,
        text=True,
        env=shell_env(),
    )
    survey = json.loads(completed.stdout)
    assert survey["state"] == "observed"
    assert survey["frequency_mhz"] == 5180
    assert survey["noise_dbm"] == -95
    assert survey["utilization_percent"] == 42


def test_wifi_telemetry_reports_supported_channels_from_selected_phy():
    source = read_text(LIB_DIR / "telemetry_wifi.sh")
    assert "wifi_supported_channels_json" in source
    assert 'iw phy "phy$wiphy_index" info' in source
    assert "supported_channels" in source


def test_agent_version_file_matches_entrypoint():
    expected_version = read_text(REPO_ROOT / "VERSION").strip()
    assert read_text(AGENT_VERSION).strip() == expected_version
    assert f'AGENT_VERSION="{expected_version}"' in read_text(AGENT)


@pytest.mark.parametrize(
    ("left", "right", "expected"),
    (
        ("0.9.0", "0.10.0", "-1"),
        ("0.10.0", "0.9.0", "1"),
        ("v0.10.1", "0.10.1", "0"),
        ("0.10.0-rc9", "0.10.0-rc10", "-1"),
        ("0.10.0-rc10", "0.10.0", "-1"),
        ("0.10.0", "0.10.0-rc10", "1"),
    ),
)
def test_agent_version_comparison_is_numeric(left, right, expected):
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    script = source_update_libraries() + f'\ncompare_versions "{left}" "{right}"'
    completed = subprocess.run(
        [shell, "-c", script],
        check=True,
        capture_output=True,
        text=True,
        env=shell_env(),
    )
    assert completed.stdout == expected


def test_management_capabilities_cover_full_router_foundation():
    source = read_text(ROOT / "lib" / "capabilities.sh")
    for capability in (
        "telemetry.clients",
        "telemetry.clients.traffic",
        "wifi.set_channel",
        "wifi.set_country",
        "network.interface_restart",
        "network.restart",
        "network.wan.configure",
        "network.lan.configure",
        "clients.block",
        "clients.policy",
        "clients.shaping",
        "qos.sqm",
        "dhcp.set_lease",
        "dhcp.delete_lease",
        "dhcp.configure",
        "dns.configure",
        "dns.encrypted.install",
        "dns.dot.configure",
        "dns.doh.configure",
        "firewall.port_forward",
        "wifi.guest",
        "telemetry.wifi.stations",
        "wifi.radio.configure",
        "wifi.manage_ssid",
        "wifi.schedule",
        "wifi.roaming",
        "wifi.mesh",
        "system.set_hostname",
        "system.restart_service",
        "system.set_timezone",
        "system.set_ntp",
        "network.ipv6.configure",
        "network.segments.configure",
        "network.vlan.configure",
        "network.multiwan.configure",
        "network.routes.configure",
        "network.ddns.configure",
        "firewall.zones.configure",
        "firewall.rules.configure",
        "firewall.upnp.configure",
        "telemetry.perimeter",
        "vpn.wireguard.read",
        "vpn.wireguard.configure",
        "vpn.openvpn.read",
        "vpn.openvpn.configure",
        "vpn.policy.read",
        "vpn.policy.configure",
        "telemetry.vpn",
    ):
        assert capability in source
    assert '"wifi.set_password":true' not in source
    assert "capability_supported()" in source
    assert "capability_unavailable_reason()" in source


def test_network_restart_reports_only_after_safe_reload():
    source = read_text(ROOT / "lib" / "command_network_core.sh")
    block = source.split("network.restart)", 1)[1].split("network.set_wan)", 1)[0]

    assert "/etc/init.d/network reload" in block
    assert "/etc/init.d/network restart" not in block
    assert "network restart scheduled" not in block


def test_client_policy_uses_real_traffic_control_and_exact_verification():
    policy = read_text(ROOT / "lib" / "client_policy.sh")
    verifier = library_sources("verification")
    assert "tc filter replace" in policy
    assert "flower src_mac" in policy
    assert "flower dst_mac" in policy
    assert "restore_client_policy_runtime" in policy
    assert "verify_client_policy_postcondition" in verifier
    assert "client_policy_filter_matches" in verifier
    assert "dhcp.set_lease)" in verifier
    assert "resolve_dhcp_host_by_mac" in verifier


def test_wifi_access_profiles_use_real_traffic_control_and_exact_verification():
    profile = read_text(ROOT / "lib" / "wifi_access_profile.sh")
    verifier = library_sources("verification")
    telemetry = read_text(ROOT / "lib" / "telemetry_wifi.sh")
    capabilities = read_text(ROOT / "lib" / "capabilities.sh")
    assert "action police rate" in profile
    assert "sha256sum" in profile
    assert "| cksum" not in profile
    assert "wifi_access_profile_direction_pref" in profile
    assert "tc filter add" in profile
    assert "tc filter replace" not in profile
    assert (
        'wifi_access_profile_delete_filter "$ifname" ingress "$upload_pref"' in profile
    )
    assert (
        'wifi_access_profile_delete_filter "$ifname" egress "$download_pref"' in profile
    )
    assert "wifi_access_profile_filter_matches" in profile
    assert "verify_wifi_access_profile_postcondition" in verifier
    assert "wifi_access_profile_json" in telemetry
    assert "wifi.access_profile)" in capabilities


def test_management_commands_have_openwrt_handlers():
    source = "\n".join(
        (
            read_text(ROOT / "lib" / "command_runtime.sh"),
            library_sources("command"),
        )
    )
    for command in (
        "network.set_wan",
        "network.set_lan",
        "dhcp.set_pool",
        "dns.set_servers",
        "dns.install_dot",
        "dns.install_doh",
        "dns.set_dot",
        "dns.set_doh",
        "firewall.set_port_forward",
        "firewall.delete_port_forward",
        "client.set_blocked",
        "client.set_policy",
        "qos.set_sqm",
        "wifi.set_guest",
        "wifi.set_radio",
        "wifi.add_ssid",
        "wifi.update_ssid",
        "wifi.delete_ssid",
        "wifi.set_schedule",
        "wifi.set_access_profile",
        "wifi.set_mesh",
        "system.set_timezone",
        "system.set_ntp",
        "network.set_ipv6",
        "network.set_segment",
        "network.delete_segment",
        "network.set_vlan",
        "network.delete_vlan",
        "network.set_multiwan",
        "network.set_route",
        "network.delete_route",
        "network.set_ddns",
        "network.set_upnp",
        "firewall.set_zone",
        "firewall.delete_zone",
        "firewall.set_forwarding",
        "firewall.delete_forwarding",
        "firewall.set_rule",
        "firewall.delete_rule",
        "vpn.wireguard.set_interface",
        "vpn.wireguard.set_peer",
        "vpn.wireguard.delete_peer",
        "vpn.wireguard.export_peer",
        "vpn.openvpn.set_client",
        "vpn.openvpn.delete_client",
        "vpn.policy.set",
        "vpn.policy.delete",
    ):
        assert f"{command})" in source
    assert 'backup_config sqm "$command_id" "$command_type"' in source
    assert "dhcp.@dnsmasq[0].server=127.0.0.1#5053" in source


def test_disabling_absent_wifi_mesh_is_idempotent():
    source = read_text(ROOT / "lib" / "command_wifi.sh")
    assert '"$enabled" = false ] && [ -z "$mesh_iface"' in source
    assert 'command_success_result "Wi-Fi mesh is already disabled"' in source
    assert "transaction_noop=1" in source


def test_wifi_security_changes_validate_keys_and_runtime_state():
    command = read_text(ROOT / "lib" / "command_wifi.sh")
    runtime = read_text(ROOT / "lib" / "command_wifi_runtime.sh")
    assert "wifi_security_key_valid" in command
    assert "wifi_iface_runtime_active" in command
    assert "Wi-Fi network did not start" in command
    assert "guest_encryption" in command
    assert "wireless.wrtmonitor_guest.encryption=psk2" not in command
    assert "wifi_security_key_valid()" in runtime
    assert "wifi_iface_runtime_active()" in runtime


@pytest.mark.parametrize("exists", [True, False])
def test_guest_disable_does_not_create_a_network_and_updates_access_profile(tmp_path, exists):
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    log = tmp_path / "uci-actions"
    script = f'''
        set -eu
        . "{(LIB_DIR / "wifi_access_profile.sh").as_posix()}"
        . "{(LIB_DIR / "command_wifi_access_profile.sh").as_posix()}"
        . "{(LIB_DIR / "command_wifi.sh").as_posix()}"
        command_type=wifi.set_guest; command_payload='{{"enabled":false}}'; status=done
        json_get_bool() {{ printf false; }}
        json_get_string() {{ :; }}
        resolve_wifi_radio() {{ printf radio0; }}
        wifi() {{ :; }}
        command_success_result() {{ printf '{{}}'; }}
        command_failed_result() {{ printf '{{}}'; }}
        uci() {{
            [ "$1" != -q ] || shift
            case "$1:$2" in
                get:wireless.wrtmonitor_guest) return {0 if exists else 1} ;;
                get:wrtmonitor.wifi_access_wrtmonitor_guest) return 0 ;;
                get:*) return 1 ;;
                *) printf '%s\\n' "$*" >>'{log.as_posix()}' ;;
            esac
        }}
        handle_wifi_command
        test "$status" = done
    '''
    subprocess.run([shell, "-c", script], check=True, env=shell_env(), timeout=10)
    actions = log.read_text()
    assert "network.wrtmonitor_guest" not in actions
    assert "wireless.wrtmonitor_guest=wifi-iface" not in actions
    if exists:
        assert "wireless.wrtmonitor_guest.disabled=1" in actions
        assert "wrtmonitor.wifi_access_wrtmonitor_guest.base_enabled=0" in actions
    else:
        assert "delete wrtmonitor.wifi_access_wrtmonitor_guest" in actions


@pytest.mark.parametrize("base_enabled", [0, 1])
def test_guest_verifier_rejects_profile_that_would_reenable_network(base_enabled):
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    script = f'''
        . "{(LIB_DIR / "verification.sh").as_posix()}"
        postcondition_mode_for_command() {{ printf read_after_write_config; }}
        json_get_bool() {{ printf false; }}
        wifi_access_profile_section() {{ printf wifi_access_wrtmonitor_guest; }}
        uci() {{ return 0; }}
        verify_uci_value() {{
            case "$1" in
                wireless.wrtmonitor_guest.disabled) [ "$2" = 1 ] ;;
                *.base_enabled) [ "$2" = '{base_enabled}' ] ;;
                *) return 1 ;;
            esac
        }}
        verify_command_postcondition wifi.set_guest '{{"enabled":false}}'
    '''
    result = subprocess.run([shell, "-c", script], env=shell_env(), timeout=10)
    assert result.returncode == (0 if base_enabled == 0 else 1)


def test_network_topology_telemetry_reads_live_uci_sections():
    shell = shell_path()
    if not shell:
        pytest.skip("sh is not available")
    script = f'''
        set -eu
        . "{(LIB_DIR / "common.sh").as_posix()}"
        {source_libraries("telemetry")}
        uci() {{
            [ "$1" = "-q" ] && shift
            action="$1"; key="${{2:-}}"
            if [ "$action" = show ] && [ "$key" = network ]; then
                printf '%s\n' \
                    'network.lan=interface' \
                    'network.br_lan=device' \
                    'network.vlan10=bridge-vlan'
                return 0
            fi
            if [ "$action" = show ] && [ "$key" = firewall ]; then
                printf '%s\n' 'firewall.lan=zone'
                return 0
            fi
            [ "$action" = get ] || return 1
            case "$key" in
                network.lan.proto) printf static ;;
                network.lan.device) printf br-lan ;;
                network.lan.ipaddr) printf 192.168.31.1 ;;
                network.lan.netmask) printf 255.255.255.0 ;;
                network.br_lan.type) printf bridge ;;
                network.br_lan.name) printf br-lan ;;
                network.br_lan.ports) printf 'lan1 lan2' ;;
                network.br_lan.stp) printf 1 ;;
                network.br_lan.igmp_snooping) printf 1 ;;
                network.br_lan.vlan_filtering) printf 1 ;;
                network.vlan10.device) printf br-lan ;;
                network.vlan10.vlan) printf 10 ;;
                network.vlan10.ports) printf 'lan1:u* lan2:t' ;;
                dhcp.lan.start) printf 100 ;;
                dhcp.lan.limit) printf 100 ;;
                dhcp.lan.leasetime) printf 12h ;;
                dhcp.lan.ignore) printf 0 ;;
                firewall.lan.name) printf lan ;;
                firewall.lan.network) printf lan ;;
                firewall.lan.input) printf ACCEPT ;;
                *) return 1 ;;
            esac
        }}
        network_topology_json
    '''
    completed = subprocess.run(
        [shell, "-c", script],
        check=True,
        capture_output=True,
        text=True,
        env=shell_env(),
    )
    topology = json.loads(completed.stdout)
    assert topology["segments"][0]["ip_address"] == "192.168.31.1"
    assert topology["segments"][0]["bridge_section"] == "br_lan"
    assert topology["segments"][0]["policy"] == "trusted"
    assert topology["bridges"][0]["ports"] == ["lan1", "lan2"]
    assert topology["vlans"][0] == {
        "section": "vlan10",
        "device": "br-lan",
        "vlan_id": 10,
        "ports": ["lan1:u*", "lan2:t"],
    }


def test_daemon_recovers_unfinished_transactions_after_restart():
    api = read_text(LIB_DIR / "api.sh")
    transactions = transaction_sources()

    assert "transaction_recover_pending" in api
    assert 'case "$state" in prepared|verifying)' in transactions
    assert "transaction_has_newer_confirmed_overlap" in transactions
    assert 'transaction_set_state "$command_id" "superseded"' in transactions
    assert "transaction_restart_verification_window" in transactions
    assert "transaction_runtime_ready" in transactions
    assert 'transaction_restore "$command_id"' in transactions
    assert "agent restarted before transaction confirmation" in transactions


def test_encrypted_dns_install_restores_plain_dns_and_checks_resolution():
    runtime = library_sources("command_")
    network = library_sources("command_network")
    verification = library_sources("verification")

    assert "restore_package_dns_backup" in runtime
    assert "doh_backup_noresolv" in runtime
    assert "dns_resolution_works" in runtime
    assert "configure_doh cloudflare false" in network
    assert "configure_dot cloudflare false" in network
    assert "encrypted_dns_install_ok" in network
    assert "restore_plain_dns" in network
    assert "did not preserve working name resolution" in network
    assert "dns_resolution_works" in verification
