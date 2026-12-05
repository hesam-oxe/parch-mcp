# SPDX-License-Identifier: AGPL-3.0-or-later

"""Parch Linux and desktop-variant detection.

Parch Linux ships ``/etc/arch-release`` as well, so the ``ID=parch`` entry in
``/etc/os-release`` must be checked first.  This module performs pure reads and
never invokes pacman.
"""

from __future__ import annotations

import platform
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from .exec import read_os_release_ids, which_all

PARCH_TOOLING = (
    "parch-updater",
    "parch-kernel-manager",
    "parch-pacman",
    "parch-config",
)
AUR_HELPERS = ("paru", "yay", "pikaur", "trizen")


def parse_os_release(text: str) -> dict[str, str]:
    """Parse ``os-release`` key/value content, preserving first occurrence."""

    values: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if not key or key in values:
            continue
        values[key] = _strip_quotes(value.strip())
    return values


def _strip_quotes(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


@dataclass(slots=True)
class DistroInfo:
    """Normalized host distribution information."""

    values: dict[str, str] = field(default_factory=dict)
    arch_release_present: bool = False
    os_release_present: bool = False
    parch_tooling: dict[str, str] = field(default_factory=dict)
    aur_helpers: dict[str, str] = field(default_factory=dict)

    @property
    def id(self) -> str:
        return self.values.get("ID", "").lower()

    @property
    def name(self) -> str:
        return self.values.get("NAME", "")

    @property
    def pretty_name(self) -> str:
        return self.values.get("PRETTY_NAME", self.name)

    @property
    def variant(self) -> str:
        return self.values.get("VARIANT", self.values.get("VARIANT_ID", ""))

    @property
    def documentation_url(self) -> str:
        return self.values.get("DOCUMENTATION_URL", "https://wiki.parchlinux.com/en/")

    @property
    def support_url(self) -> str:
        return self.values.get("SUPPORT_URL", "https://forum.parchlinux.com")

    @property
    def is_parch(self) -> bool:
        return self.id == "parch" or "parch" in self.values.get("ID_LIKE", "").lower()

    @property
    def is_arch_based(self) -> bool:
        if self.is_parch or self.arch_release_present:
            return True
        id_like = self.values.get("ID_LIKE", "").lower().split()
        return any(token in {"arch", "archlinux", "parch"} for token in id_like)

    def as_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "name": self.name,
            "pretty_name": self.pretty_name,
            "variant": self.variant,
            "version": self.values.get("VERSION", self.values.get("BUILD_ID", "")),
            "home_url": self.values.get("HOME_URL", ""),
            "documentation_url": self.documentation_url,
            "support_url": self.support_url,
            "bug_report_url": self.values.get("BUG_REPORT_URL", ""),
            "logo": self.values.get("LOGO", ""),
            "is_parch": self.is_parch,
            "is_arch_based": self.is_arch_based,
            "arch_release_present": self.arch_release_present,
            "parch_tooling": self.parch_tooling,
            "aur_helpers": self.aur_helpers,
            "kernel": platform.release(),
            "machine": platform.machine(),
        }


def detect_distro(
    os_release_path: str | Path = "/etc/os-release",
    arch_release_path: str | Path = "/etc/arch-release",
    *,
    tool_paths: Mapping[str, str] | None = None,
    path_lookup: bool = True,
) -> DistroInfo:
    """Detect Parch/Arch and installed Parch tooling.

    Parameters are injectable so tests never need to touch the real host.
    """

    path = Path(os_release_path)
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        present = True
    except OSError:
        text = ""
        present = False

    values = parse_os_release(text)
    if present and "ID" not in values:
        ids = read_os_release_ids(path)
        if ids:
            values["ID"] = min(ids)

    if tool_paths is None:
        tool_paths = which_all((*PARCH_TOOLING, *AUR_HELPERS)) if path_lookup else {}

    return DistroInfo(
        values=values,
        arch_release_present=Path(arch_release_path).exists(),
        os_release_present=present,
        parch_tooling={name: tool_paths[name] for name in PARCH_TOOLING if name in tool_paths},
        aur_helpers={name: tool_paths[name] for name in AUR_HELPERS if name in tool_paths},
    )
