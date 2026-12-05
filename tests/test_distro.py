# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from pathlib import Path

from parch_ops_server.core.distro import detect_distro, parse_os_release
from parch_ops_server.core.exec import (
    CommandResult,
    host_guard,
    read_os_release_ids,
    run_command,
)

PARCH_OS_RELEASE = """\
NAME="Parch Linux"
PRETTY_NAME="Parch Linux"
ID=parch
ID_LIKE=arch
BUILD_ID=rolling
VARIANT="Desktop Edition"
DOCUMENTATION_URL="https://wiki.parchlinux.com/en/"
SUPPORT_URL="https://forum.parchlinux.com"
HOME_URL="https://Parchlinux.com"
"""


def test_parse_os_release_handles_quotes_and_comments() -> None:
    values = parse_os_release('# comment\nNAME="Parch Linux"\nID=parch\nEMPTY=\n')
    assert values["NAME"] == "Parch Linux"
    assert values["ID"] == "parch"
    assert values["EMPTY"] == ""
    assert "# comment" not in values


def test_detect_distro_prefers_parch_over_arch_release(tmp_path: Path) -> None:
    os_release = tmp_path / "os-release"
    os_release.write_text(PARCH_OS_RELEASE, encoding="utf-8")
    arch_release = tmp_path / "arch-release"
    arch_release.write_text("", encoding="utf-8")

    info = detect_distro(
        os_release,
        arch_release,
        tool_paths={"parch-config": "/usr/bin/parch-config", "paru": "/usr/bin/paru"},
        path_lookup=False,
    )

    assert info.is_parch is True
    assert info.is_arch_based is True
    assert info.variant == "Desktop Edition"
    assert info.documentation_url == "https://wiki.parchlinux.com/en/"
    assert info.support_url == "https://forum.parchlinux.com"
    assert info.parch_tooling == {"parch-config": "/usr/bin/parch-config"}
    assert info.aur_helpers == {"paru": "/usr/bin/paru"}
    payload = info.as_dict()
    assert payload["id"] == "parch"
    assert payload["is_parch"] is True
    assert payload["arch_release_present"] is True


def test_detect_distro_missing_os_release(tmp_path: Path) -> None:
    info = detect_distro(
        tmp_path / "missing",
        tmp_path / "missing-arch",
        tool_paths={},
        path_lookup=False,
    )
    assert info.os_release_present is False
    assert info.is_parch is False
    assert info.is_arch_based is False
    assert info.as_dict()["documentation_url"] == "https://wiki.parchlinux.com/en/"


def test_read_os_release_ids(tmp_path: Path) -> None:
    path = tmp_path / "os-release"
    path.write_text('ID="parch"\nID_LIKE="arch linux"\n', encoding="utf-8")
    assert read_os_release_ids(path) == {"parch", "arch", "linux"}


def test_host_guard_on_arch(monkeypatch) -> None:
    monkeypatch.setattr("parch_ops_server.core.exec.is_parch_or_arch_host", lambda: True)
    assert host_guard("parch_search_packages") is None
    monkeypatch.setattr("parch_ops_server.core.exec.is_parch_or_arch_host", lambda: False)
    error = host_guard("parch_search_packages")
    assert error is not None
    assert error["error"] == "unsupported_host"
    assert error["tool"] == "parch_search_packages"


async def test_run_command_reports_missing_executable() -> None:
    result = await run_command(["definitely-not-a-real-command-parch-mcp"])
    assert isinstance(result, CommandResult)
    assert result.ok is False
    assert result.returncode == 127


async def test_run_command_timeout() -> None:
    result = await run_command(["sleep", "2"], timeout=0.05)
    assert result.timed_out is True
    assert result.ok is False
    assert result.returncode == -1


async def test_run_privileged_refuses_without_sudo(monkeypatch) -> None:
    from parch_ops_server.core import exec as exec_module

    async def no_sudo(timeout: float = 3.0) -> bool:
        return False

    monkeypatch.setattr(exec_module, "sudo_available", no_sudo)
    result = await exec_module.run_privileged(["pacman", "-Rns", "foo"])
    assert result.ok is False
    assert "passwordless sudo" in (result.error or "")
