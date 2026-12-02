"""Agent roster: active / dormant / retired endpoints and alias mapping.

Health alerts should only fire for ``active`` agents. Retired agents are
archived so stale heartbeats do not look like hung processes. Aliases are
converged to the canonical roster name before routing.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Optional

ACTIVE = "active"
DORMANT = "dormant"
RETIRED = "retired"
VALID_STATES = {ACTIVE, DORMANT, RETIRED}


@dataclass
class RosterEntry:
    name: str
    state: str = ACTIVE
    aliases: list[str] = field(default_factory=list)
    note: str = ""

    def __post_init__(self) -> None:
        if self.state not in VALID_STATES:
            raise ValueError(f"unknown roster state: {self.state}")


class Roster:
    """Loads roster entries and alias mappings from a JSON file.

    JSON shape::

        {
          "agents": [
            {"name": "agent-a", "state": "active", "aliases": ["a"], "note": ""}
          ]
        }
    """

    def __init__(self, entries: Optional[list[RosterEntry]] = None) -> None:
        self._by_name: Dict[str, RosterEntry] = {}
        self._alias: Dict[str, str] = {}
        for entry in entries or []:
            self.add(entry)

    def add(self, entry: RosterEntry) -> None:
        self._by_name[entry.name] = entry
        for alias in entry.aliases:
            self._alias[alias] = entry.name
        self._alias[entry.name] = entry.name

    @classmethod
    def load(cls, path: str | Path) -> "Roster":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        entries = [
            RosterEntry(
                name=a["name"],
                state=a.get("state", ACTIVE),
                aliases=a.get("aliases", []),
                note=a.get("note", ""),
            )
            for a in data.get("agents", [])
        ]
        return cls(entries)

    def canonical(self, name: str) -> Optional[str]:
        """Resolve an alias to the canonical roster name; ``None`` if unknown."""
        return self._alias.get(name)

    def is_active(self, name: str) -> bool:
        entry = self._by_name.get(self.canonical(name) or "")
        return bool(entry and entry.state == ACTIVE)

    def active_names(self) -> list[str]:
        return [e.name for e in self._by_name.values() if e.state == ACTIVE]
