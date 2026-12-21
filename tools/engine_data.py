"""Freeze the four Elation units' max-trace coefficients for Rust. No decisions or rolls."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'solver'))
import light_cones
import roster
import skill_data as d
from universal_sim import UnitSpec
from pommy import BOSS_HP, BOSS_TOUGH
from rangers import RANGER_HP

DEST = ROOT / 'solver/engine/pompom/src/data.json'


def build():
    units = roster.presets()[1]['units']
    kits = []
    for i, raw in enumerate(units):
        u = UnitSpec.from_ui(i, raw)
        cid = u.char_id
        levels = []
        for e in range(7):
            skills = {}
            for name, sid in [('basic', 1), ('skill', 2), ('ult', 3), ('talent', 4),
                              ('tech', 7), ('elation', 20)]:
                skills[name] = d.params(cid, e, sid)
            if cid == '1503':
                skills['eba'] = d.params(cid, e, 8)
            levels.append(skills)
        kits.append(dict(id=cid, base_spd=u.base_spd, max_energy=u.max_energy,
                         elation=u.trace_elation, healing=u.healing, levels=levels,
                         faces=[d.params(cid, 0, 29, lv) for lv in (1, 2)],
                         ranks=[d.numeric()['ranks'].get(d.version(cid)+f'{n:02}', []) for n in range(7)],
                         traces=[d.table('character_skill_trees')[d.version(cid)+str(num)]['params'][-1]
                                 for num in (101, 102, 103)]))
    cones = {}
    for lc in roster.all_light_cones():
        if lc['path'] != 'Elation':
            continue
        cid = lc['id']
        cones[cid] = []
        for n in range(1, 6):
            u = UnitSpec.from_ui(0, dict(units[0], cone_id=cid, superimposition=n))
            eff = light_cones.get_lc_effect(cid, n)
            cones[cid].append(dict(el=u.cone_elation, flat=eff.elation_bonus,
                                   cd=eff.cd_bonus, ignore=eff.def_ignore,
                                   team_cd=eff.team_cd, team_el=eff.team_elation,
                                   values=d.table('light_cone_ranks')[cid]['params'][n-1]))
    return dict(units=units, kits=kits, cones=cones, boss=list(BOSS_HP.values()),
                toughness=list(BOSS_TOUGH.values()), adds=[RANGER_HP[x] for x in
                ('Physical', 'Imaginary', 'Quantum', 'Fire')], debt=d.params('1511', 0, 31))


if __name__ == '__main__':
    content = json.dumps(build(), ensure_ascii=False, separators=(',', ':'), allow_nan=False)+'\n'
    if '--check' in sys.argv:
        if DEST.read_text(encoding='utf8') != content:
            sys.exit('Run python tools/engine_data.py to refresh the Rust coefficients.')
    else:
        DEST.write_text(content, encoding='utf8', newline='\n')
