"""Small isolated battle fixture for kit and cross-kit tests."""
from universal_sim import UnitSpec, UniversalSim


def make_sim(cid, eidolon=0, allies=("1202", "1403", "1224"), tech=False, seed=1):
    ids = [str(cid), *map(str, allies)]
    if len(ids) != 4:
        raise ValueError("Specify three teammates")
    units = [
        UnitSpec.from_ui(i, dict(char_id=key, eidolon=eidolon if i == 0 else 0,
                                 cone_id="20000", superimposition=1, cavern_id="102",
                                 planar_id="301", spd=100., err=100.))
        for i, key in enumerate(ids)
    ]
    enabled = list(tech) if isinstance(tech, (tuple, list)) else [bool(tech), False, False, False]
    sim = UniversalSim(units, seed=seed, use_tech=enabled, tech_starter=0)
    sim.init_battle()
    sim.p1_opening_pending = False
    return sim
