"""Combat hook registry. Character form and presentation gender are distinct IDs."""
from functools import cache
from importlib import import_module

GROUPS = {
    "arcade": ("1506", "1501"),
    "tribbie": ("1403",),
    "summer": ("1512", "1513", "1321"),
    "nova": ("1510", "1224", "1202"),
    "memory": ("1407", "1415", "1413", "1409", "8007", "8008", "1507"),
    "strikers": ("1308", "1015", "1504", "1213", "1509", "1508", "1014", "1102"),
    "support": ("1412", "1414", "1217", "1106", "1303", "1306", "1004", "8009", "8010"),
}
SOURCES = {cid: key for key, group in GROUPS.items() for cid in group}


ENABLED = frozenset(SOURCES)


@cache
def lookup(cid):
    if cid not in SOURCES:
        return None
    registry = import_module("." + SOURCES[cid], __name__).KITS
    return registry[cid]


def create_kit(unit):
    cls = lookup(unit.char_id)
    if cls is not None:
        return cls(unit.slot, unit.char_id, unit.eidolon)
    return None
