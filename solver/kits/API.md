# Character kits

Start with the [contribution guide](../../docs/CONTRIBUTING.md#model-a-character) and the [coverage list](../../docs/CHARACTER_TODO.txt). A dedicated implementation covers the actions you have tested. Keep unverified interactions visible in the module's notes.

- [base.py](base.py) defines `Kit` and `Summon`. A kit stores its owner index `self.i`, avatar ID `self.cid`, Eidolon `self.e` and its own mutable state. Use slot or target identifiers when saving state. Retaining a reference to a simulator or unit can leak changes into sibling branches.
- [__init__.py](__init__.py) maps avatar IDs to modules. Export a `KITS` dictionary in the module and add its IDs to `GROUPS`. The four original Elation units also use hooks in [universal_sim.py](../universal_sim.py).
- [engine.py](engine.py) dispatches hooks. Check `event` and its call sites before adding a new trigger. Use `setup`, `entry` and `after_entry` to distinguish initialization from combat-start effects.
- `params(skill_id)` returns the scaled skill parameters. `p(skill_id, index)`, `rank(eidolon, index)` and `trace(suffix, index)` read individual values. The parameter indices start at zero. [skill_data.py](../skill_data.py) selects the skill level.
- Expose legal decisions in `actions` and implement them in `act`. Use `ult_ready`, `ult_targets` and `ult` to define the Ultimate. Account for costs and refund timing. Use `hit` per damage packet and `finish` once per attack. A trigger per attack can differ from a trigger per hit.
- Use the battle's random source. Avoid mutable module globals. Test a cloned state through two different legal decisions. Check targets, SP, Energy, durations, turn order and damage.

See [the test helpers](testing.py), [Himeko tests](../test_nova.py) and [the action queue](../../docs/ACTION_PRIORITY.md). Equipment and account passives should be tested with the owner both present and absent when applicable.
