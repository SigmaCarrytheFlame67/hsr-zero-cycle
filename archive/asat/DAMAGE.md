# Hits, bounces and kill credit

The stand-alone functions in `damage.py` model one hit or a series of hits with constant modifiers. The caller supplies combat stats, enemy state and move timing. Percentages use fractions, so 135% CRIT DMG is `1.35`.

## One hit

```python
import damage

hit = damage.hit_damage(
    2.4 * 3200, enemy_level=95, dmg_bonus=0.7, def_shred=0.4, resistance=0.2, res_pen=0.1
)
branches = damage.bounce_distribution(
    (25000.0,), 3, hit, 0.8, 1.5, source="DPS", kill_energy=10, err=1.194394
)
p_kill = sum(p for result, p in branches.items() if result.kills)
```

The hit function returns an unrounded float. Set `crit=True` and supply `crit_dmg` for a specific crit. For the distribution, always start from a noncritical hit.

| `kind` | Meaning of `base` | Scaling before shared modifiers |
|---|---|---|
| `ordinary` | Raw damage after stat scaling, such as 240% × total ATK | (1 + dmg_bonus) × (1 − weaken) |
| `elation` | The fraction listed on the skill, e.g. 0.024 | elation_base × (1 + elation) × (1 + 5p / (p + 240)) × (1 + merrymake) |
| `true` | Final amount, e.g. 0.2 × damage already dealt | Returned directly, skipping all other modifiers |

For [ordinary damage](https://www.prydwen.gg/star-rail/guides/damage-formula/) and [Elation damage](https://honkai-star-rail.fandom.com/wiki/Elation_DMG), multiply by the following shared terms.

- Defense factor `A / (A + D)`, with `A = 200 + 10 × attacker_level` and `D = (200 + 10 × enemy_level) × max(0, 1 − def_shred − def_ignore)`.
- Resistance factor `1 − clamp(resistance − res_pen, −1, 0.9)`. Supply element-specific resistance.
- `(1 + vulnerability) × (1 − reduction) × original`. Supply effective reduction after combining separate reductions. The optional `original` multiplier defaults to 1.
- Toughness factor 0.9 while unbroken and 1 with `broken=True`. A crit also multiplies by `1 + crit_dmg`.

For Elation, `punchline` is p, the effective points for this hit. Use the applicable Certified Banger stacks when the skill calls for them. `elation_base` defaults to 7,535.107 at level 80. Supply it explicitly at other levels. The unit tests reproduce a [worked damage example](https://news.17173.com/content/04012026/095051478.shtml) at about 3,633.83. Weakness Break, Super Break, toughness changes, buffs, stack generation and separate procs require their own rules.

## Outcomes and probabilities

`bounce_distribution` returns a mapping from `Outcome` to probability. Each outcome has the remaining `hp` tuple, zero-based `kills` indices, the credited `source` and `energy` gained. Each newly defeated enemy contributes its supplied base reward once, multiplied by `err`, which defaults to 1. Supply zero for enemies that give no energy. Apply any energy cap in the surrounding battle model.

- Each hit independently chooses a living target, with weights renormalized after a death. Equal weights are the default. Use a zero weight to exclude a target. Supply `noncrit`, `weights` and `kill_energy` as scalars or per-target sequences. The crit probability lies in [0, 1].
- With one target, the default path sums binomial crit counts. With several targets, it merges histories by integer counts of normal hits and crits on each living target. These are finite distributions up to floating-point precision. No HP buckets are used.
- Set `keep_unused=True` to record `unused_hits` after the last eligible enemy dies. Decide separately if remaining hits transfer to the next phase. Split the sequence when on-kill effects, locked targets, phase triggers or stat changes could affect later hits. The outcome omits kill order.
- The default budget is 50,000 states. A larger computation raises `StateLimitExceeded`. To draw a single path explicitly, call `sample_bounces` with `rng=random.Random(123)` in place of the budget. Keep the same generator across draws.

## HoS final hit check

`hos_final_check()` fits a **single** multiplier to a 30,344 bounce from the [filmed final attack](https://www.youtube.com/watch?v=I097o7uXkRw&t=483s). The calculation assumes uniform relative scaling throughout the attack, including identical crit treatment. The normalized defense and toughness settings inside the helper serve only to factor out the fitted multiplier. They give no information about actual DEF ignore or break status.

Using [Silver Wolf LV.999’s skill coefficients](https://www.prydwen.gg/star-rail/characters/silver-wolf-lv-999), one unit is `30344 / 0.024`. The model sums 100 bounces, three 90% boxes, a 20% true-damage copy of one box per sword, and a 100% finisher. With two swords the prediction is 6,903,260 before the finisher and 8,167,593 after it. Compare the [on-screen totals](https://www.youtube.com/watch?v=I097o7uXkRw&t=491s) of 6,903,269 and 8,167,604. Each removed sword costs 227,580 under these assumptions.

The separate local threshold estimate uses two approximate HUD readings, 49% and 3%, at cumulative damage of 1,031,637 and 6,903,269. Allowing one percentage point of uncertainty at each end gives a conservative 44-point drop and up to 4% remaining. That implies a target near 7.44 million for this attack. Adjust `refill_remaining` to test sensitivity. Earlier damage, the boss refill rule, hidden rounding or nonuniform multipliers could move this threshold. The comparison supplies a conditional check of one attack and cannot establish an entire clear or a minimum build.

`box_procs(n, previous_successes=0)` counts extra SP-triggered boxes within one uninterrupted window according to the [kit](https://www.prydwen.gg/star-rail/characters/silver-wolf-lv-999). The probability starts at 100% and is multiplied by 0.2 after each success. Three eligible spends yield one, two or three extra boxes with probabilities 64%, 35.2% and 0.8%. Handle resets and built-in boxes separately. This gives no probability for swords or any other item type.
