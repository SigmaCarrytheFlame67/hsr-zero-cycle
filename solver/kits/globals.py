"""Owned off-team Global Skills. A boss phase change is not a new wave."""
from __future__ import annotations

from dataclasses import dataclass, field

KEYS = ("global_aha", "global_aha_base_spd", "global_sw", "global_castorice")
AHA_SPEEDS = (94, 106, 108, 110, 112, 114)


@dataclass(frozen=True, slots=True)
class Account:
    aha: bool = False
    aha_base_spd: int = 94
    sw: bool = False
    castorice: bool = False

    @classmethod
    def from_raw(cls, raw):
        for key in ("global_aha", "global_sw", "global_castorice"):
            if key in raw and not isinstance(raw[key], bool):
                raise ValueError(f"{key} must be a boolean")
        speed = float(raw.get("global_aha_base_spd", 94))
        if speed not in AHA_SPEEDS:
            raise ValueError("Off-team Aha base SPD must match Lv. 80 and the selected Light Cone.")
        return cls(bool(raw.get("global_aha")), int(speed), bool(raw.get("global_sw")),
                   bool(raw.get("global_castorice")))


@dataclass(slots=True)
class Mooncocoon:
    moon_available: bool = True
    moon_group: bool = False
    moon: dict = field(default_factory=dict)

    def clone(self):
        return Mooncocoon(self.moon_available, self.moon_group, self.moon.copy())

    def rescue(self, s, actor):
        # Pearl E1 has already had the first opportunity to revive.
        if s.ally_hp[actor] <= 0 and (self.moon_available or self.moon_group):
            self.moon_available = False
            self.moon_group = True
            self.moon[actor] = (1, s.ally_shield[actor])
            s.ally_hp[actor] = 1.
            s._log(f"[PROC] Mooncocoon saves {s.units[actor].name} at 1 HP")

    def check(self, s, actor, *, turn=False):
        if actor not in self.moon:
            return
        remaining, shield = self.moon[actor]
        if s.ally_hp[actor] > 1 or s.ally_shield[actor] > shield:
            del self.moon[actor]
        elif turn and remaining:
            self.moon[actor] = (remaining - 1, shield)
        elif turn:
            del self.moon[actor]
            s.ally_hp[actor] = 0.
            s.wiped = True
            s._log(f"[DOWN] Mooncocoon expires on {s.units[actor].name}")


class GlobalEngine:
    def _init_globals(self):
        owned = self.units[0].account
        self.global_aha = self.aha_slot >= 0 or owned.aha
        self.global_aha_base_spd = owned.aha_base_spd
        self.global_sw = self.sw_slot >= 0 or owned.sw
        self._cast_slot = self._find("1407")
        self.global_castorice = self._cast_slot >= 0 or owned.castorice
        self.offteam_moon = Mooncocoon() if self._cast_slot < 0 and owned.castorice else None
        self._global_wave_start()

    def _global_wave_start(self):
        self.firewall_ready = self.global_sw
        self.firewall_pending = False
        self.firewall_turns = (0, 0, 0, 0)

    def apply_cc(self, i, turns=1, *, forced=False):
        """Apply a successful enemy control roll. The first debuff stays."""
        if turns <= 0 or self.wiped or self.ally_hp[i] <= 0:
            return False
        if not forced and (self.firewall_turns[i] or (
                i == self.sw_slot and self.kits[i].in_godmode)):
            return False
        self.cc[i] = max(self.cc[i], int(turns))
        if self.firewall_ready and not forced:
            self.firewall_ready = False
            self.firewall_pending = True
        return True

    def _global_boundary(self):
        if self.firewall_pending:
            self.firewall_pending = False
            self.firewall_turns = (1, 1, 1, 1)
            self._log("[PROC] Silver Wolf LV.999 protects the party from further control")
        if self.global_castorice:
            moon = self.offteam_moon or self.kits[self._cast_slot]
            moon.moon_group = False
            for i in tuple(moon.moon):
                Mooncocoon.check(moon, self, i)

    def _global_turn_end(self, i):
        if self.firewall_turns[i]:
            self.firewall_turns = self.firewall_turns[:i] + (0,) + self.firewall_turns[i+1:]
