# Hoolay blind attempt 4, changes to attempt 3

The opening through T2 is supplied. The later actions are a prediction. H/W/R/T always means Himeko, Welt, Trailblazer, Tingyun in team order. I have not seen the run.

## Revised opening and charge

First Mem support, then W Ultimate, H Ultimate before H1, H1 self and the first free Decimation leave 2 SP and 46 / 11.94 / 127.78 / 49.78 energy. The blast on RMC, Mem and Tingyun fits a 20-base credit to RMC through both bodies and 10 to Tingyun. That takes RMC to 151.664, so Shadow's 10-base Skill02 must hit RMC or Mem to cap the bar. This is a numerical inference about sharing the incoming energy.

The initial remainder of 3.554 plus 11.944 from Mem support, 11.944 from Welt, 46 from Himeko, RMC's remaining 32.224 and 12.444 from Tingyun gives 118.110. This reproduces **11% with 8.110 energy carried** before RMC Ultimate. Crediting full unbounded regen would change the checkpoints.

| Landmark | SP | Energy H / W / R / T | Mem |
|---|---:|---|---:|
| RMC Ult before W2 | 2 | 46 / 11.94 / 5.97 / 62.22 | 52% |
| W2 call and Skill on Rebel | 1 | 64 / 70.47 / 5.97 / 62.22 | 60% |
| R2 enhanced Basic, free Decimation | 2 | 82 / 70.47 / 41.80 / 62.22 | 75% |
| T2 Basic on Rebel | 3 | 82 / 70.47 / 41.80 / 93.33 | 78% |

RMC Ultimate hits two, Welt's call hits two, his Skill hits one or two distinct enemies, and each half of the joint attack hits two. That reaches nine for the second auto and leaves zero before T2, assuming the two joint settlements count separately and excess is capped. T2 then gives one. A clock discrepancy remains. Using decimal SPD and continuous distance, I get T2 at 87.649 and R2 at 88.226, a 0.577 AV inversion versus the supplied order. I use the supplied order without inventing an advance.

## Predicted finish

1. Mem attacks around 119.34, H2 self Assist at 131.12, W3 calls and Skills the higher-HP survivor at 137.17. T3 refreshes Skill on H at about 139.78. **Hold both W and T Ultimates.** This leaves 1 SP and 123 / 120 / 53.75 / 130 absent new hits or kills.
2. R3 at 147.69 should prefer **ordinary Basic** on the survivor. Without further energy, Mem has 97% plus 4.69 energy before that Basic, then 99% plus 8.58 after it. A prior Himeko hit or kill worth at least 5 energy solves both the last 1.42 collective energy and Himeko's pending 146/150 shortfall. Take Mem on H, H3 self, H Ultimate and the queued Decimation if targets remain. Carry 2 SP and 89.58 on RMC. R3 Skill is the fallback if charge is short, at the cost of both carried SP.
3. Keep the two-DDD boss-wave finish from attempt 3. Open T Ultimate on H, W Ultimate. W1 call/Skill at 27.61, T1 Skill H at 39.62, then H Ultimate if full. If a W1 kill happened before H's finishing Ultimate, check for a missing 9-energy refill instead of assuming full. R1 Basic, H1 self, W2 call/Skill and second Ultimate, T2 and R2 Basics, W3 Skill, T3 Skill H. Hold RMC Ultimate and W Ultimate #3. The larger RMC carry now means only about 9 base hit energy is needed by R2 with two Basics and one Mem attack, or about 5 including the final call.
4. At 138.44 spend H's full bar before T's second boss Ultimate, then H2 self. At 149.848 R3 calls to switch to Verdict, insert W Ultimate #3 and RMC Ultimate, take the free Assist, Epic Basic, Mem advance and H3 self. At 149.981 W4 calls H then Skills Hoolay. Spend H's final Ultimate when full. These times require three Eagle advances and two DDD uses without clipping Welt. W's third bar still needs roughly 40 base hit energy after W's second cast if it hit one slowed enemy. H's second boss bar and survival remain unverified.

## Pinned script checks

[Trailblazer ability](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_PlayerBoy_30_Ability.json) uses Halo_ListenSPChange on positive OnSPChange deltas with a live servant. It adds the delta to TeamAddSP with a near-integer snap, converts whole ten-energy groups into CurEnergy and subtracts spent groups. Skill11 and the ordinary repeat Skill add 10 directly. The Ultimate charge task adds 40 before its own energy refund.

[Mem ability](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Servant/Servant_PlayerBoyServant_30_Ability.json) clamps CurEnergy to the cap, zeroes action delay when full and enables the support action. Skill11_Phase02 clears CurEnergy before ModifySPNew. I found no TeamAddSP remainder reset on support. The ordinary attacking action contributes a direct 5. The JSON shows the positive change listener, but native hit-to-summoner routing and exact queue tie handling still need confirmation.
