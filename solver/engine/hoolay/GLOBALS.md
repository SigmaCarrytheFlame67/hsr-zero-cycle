# Account passives for Himeko Nova, Welt, Trailblazer and Tingyun

Use `team: "nova-moc"` for this party. All four switches default to false. Keep the same settings when searching, replaying, verifying or diagnosing a plan. Top-level global keys take priority over the same keys in `units[0]`.

| Request | Effect on this party |
| --- | --- |
| `global_aha: true` | The neutral Aha clock runs at 94 SPD instead of 80. Set `global_aha_base_spd` to 106, 108, 110, 112 or 114 for S1 through S5. The passive adds no Punchline or Elation character. |
| `global_castorice: true` | The first lethal action leaves each affected avatar at 1 HP. A later lethal action can still defeat them. Healing above 1 HP ends Mooncocoon. Without healing, it expires at the start of the second normal turn after rescue. Extra turns do not count. Mem is excluded. The rescue is available once across both waves. |
| `global_sw: true` | The first successful control remains. After that action, Silver Wolf protects each avatar from further control through the end of their next normal turn. The passive rearms on a new wave and persists across boss bars. Hoolay's Terrified state can trigger protection on either version of this encounter. The shared stage also rolls for Imprisonment. |
| `shared_shadow: true` | Use the same Decaying Shadow as the other Hoolay parties. It applies Fleeting Veil, extra Break delay and Imprisonment, including a 50% delay, 10% base SPD reduction and restrictions on Ultimates and Nova assists. This card assumes zero Effect RES. This option is independent of Silver Wolf. It requires a fresh Hoolay search or its path. Saved and showcase modes retain the historical stage. |

On group 1036, each Ultimate adds 5 Punchline. The neutral event starts at the first positive balance. At 106 SPD its first turn takes 94.340 AV from then. On group 1037 this party ordinarily gets no Punchline, so changing Aha's speed has no effect. See [Floor 12 stage notes](../../../docs/moc/STAGES_47.md) and the [account speed table](../../../docs/KITS_AEON.md).

When an option is active, the result includes `globals`. Each event includes `instant` as remaining gauge and speed, `party_hp`, `firewall` and `moon_cocoon` in party order. Mooncocoon values 2, 1 and 0 mean first normal turn pending, expiring on the next normal turn and inactive.

## Dispatch and smoke tests

The combined engine routes this case after the other teams and before the default Hoolay branch. The standalone Hoolay crate has no dependency on the external stage scripts.

```rust
"hoolay" if req["shared_shadow"] == true => {
    hsr_hoolay::run_stage(req, hsr_stages::stage_for_party("hoolay", None)?)
}
```

This search uses natural targets and the default E0/E4/E6/E6 card. It finds a simulated clear at 147.688 and 149.847 AV. Castorice saves Welt at 135.120 AV in wave two. Replaying the returned `path` with only `global_castorice` disabled loses Welt to that hit. Replaying with only `global_aha` disabled runs out of time in wave one. The plan clears once on seeds 1001 through 2000. That sample does not establish the underlying success probability.

```json
{"op":"search","team":"nova-moc","stage":"hoolay","seed":16,"width":24,"max_traces":true,"shared_shadow":true,"global_sw":true,"global_castorice":true,"global_aha":true,"global_aha_base_spd":106,"verify":1000,"first":1001}
```

The following short search shows Imprisonment on Trailblazer at 66.068 AV followed by Silver Wolf's protection in the same timestamp. It exercises the trigger without requiring a clear.

```json
{"op":"search","team":"nova-moc","stage":"hoolay","seed":2,"width":1,"shared_shadow":true,"global_sw":true,"global_castorice":true}
```

## Limits and evidence

Account triggers resolve at simulated action boundaries. A multi-strike enemy command is grouped as one action. This party has no modeled source of ally shields. The existing stop conditions for overlapping marks and the Lance's unsupported final imprisonment still apply. [Terrified](../../../docs/moc/STAGES_47.md#hoolay) skips a turn and consumes its normal duration ticks. These scripts are inferred from public data. The seed checks test the implementation and do not establish exact game timing.

* [Castorice's rescue and target checks](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/GlobalSkill/Avatar_GlobalSkill_Castorice_00_Ability.json#L376-L664) and [HP and shield listeners](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/GlobalSkill/Avatar_GlobalSkill_Castorice_00_Ability.json#L887-L930).
* [Silver Wolf's control checks and immunity](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/GlobalSkill/Avatar_GlobalSkill_SilverWolf999_00_Ability.json#L495-L796).
* [Aha's event speed override](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/GlobalSkill/Avatar_GlobalSkill_Nihilux_10_Ability.json#L1000-L1074) and the [neutral event's Punchline trigger](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/BattleEvent/StageAbility_Elation.json#L1671-L1816).
