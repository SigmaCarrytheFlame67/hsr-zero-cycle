# Tribbie in the 4.7 battle engine

Tribbie (1403) has a dedicated kit in `solver/kits/tribbie.py`. The solver loads coefficients from the selected maximum skill levels. These values follow the [4.7 character table](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/AvatarSkillConfig.json), [BWIKI](https://wiki.biligame.com/sr/%E7%BC%87%E5%AE%9D) and the [release ability script](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Tribbie_00_Ability.json).

| Effect | E0 | Upgraded |
| --- | --- | --- |
| Basic, center and adjacent | 30% and 15% Max HP | 33% and 16.5% at E3 |
| Numinosity | 24% team RES PEN | 26.4% at E5 |
| Ultimate and Zone | 30% Max HP to all enemies, 30% vulnerability | 33% and 33% at E3 |
| Additional Quantum hit | 12% Max HP | 14.4% at E2, 15.84% at E3 |
| Talent follow-up | 18% Max HP, 5 Toughness per enemy | 19.8% at E5 |

Basic grants 1 Skill Point and 20 base Energy. Skill spends 1 Skill Point, grants 30 base Energy and gives three turns of Numinosity. The Technique gives the same opening buff. E4 adds 18% DEF ignore during Numinosity. The Ultimate costs 120 Energy, refunds 5 base Energy and activates a two-turn Zone before its damage. Both durations decrease at the start of Tribbie's normal turn.

## Damage and Energy accounting

* On entry Tribbie receives 30 base Energy. After another ally attacks, she receives 1.5 base Energy per distinct enemy hit. A bounce attack hitting one enemy repeatedly grants one such credit.
* The Zone increases Tribbie's Max HP by 9% of the living character HP total. The calculation includes Tribbie, excludes her own converted HP and excludes memosprites. A change to a teammate's Max HP updates this bonus on the next panel refresh.
* After any ally attack, the Zone selects the highest current HP among the attacked enemies that remain alive. Exact ties use the simulation's target RNG. **Tribbie** deals the extra Quantum packets with her Max HP and crit stats, even when a teammate triggered them. They do not start a new attack. E2 adds one packet and multiplies its base coefficient and the other packets' coefficients by 1.2.
* E1 directs one True DMG packet to that same enemy. Its base is 24% of the summed attack damage across all targets. The implementation counts the Zone's Quantum packets in that total and excludes further True DMG. This is the interpretation of `SKL03_Rank01Listener` reading `Result_FinalDamageBase` until the global after-attack callback. A live-client comparison would help verify the exact boundary for simultaneous secondary effects. The owner and memosprite parts of Joint ATKs keep separate totals.
* Each teammate can trigger one follow-up with their Ultimate until Tribbie next casts hers. A queued follow-up checks the current enemy roster when it resolves. It grants 5 base Energy and then adds a 72% damage stack. The stacks cap at three and refresh for three Tribbie turns. E6 also queues a follow-up after her own Ultimate and adds 729% damage to the Talent follow-up itself.

[Cyrene's Ode to Passage](https://hsr.keqingmains.com/cyrene/) grants Tribbie a persistent DEF ignore bonus. When Tribbie launches a follow-up, the active Zone deals **one further Quantum packet**. For example, at E2 with three enemies hit, that follow-up produces five Zone packets. Another character's follow-up produces four. The [Demiurge script](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Servant/Servant_CyreneServant_00_Ability.json) checks both attack type and source. Cyrene owns the DEF bonus and the extra packet count. Tribbie resolves the packets, so the same bonus cannot be applied twice.

## Verification

From `solver`, run `python -B -m unittest test_tribbie` for isolated tests or `python -B -m unittest discover` for the available regression suite. Tests cover all seven ranks, resource costs, turn boundaries, dynamic HP, actual target selection, E1 damage totals, joint damage, follow-up limits and Ode packet counts. The controlled fixture uses artificial panels. Battle outcomes also depend on the shared engine's event coverage, targeting, shield and immunity handling.
