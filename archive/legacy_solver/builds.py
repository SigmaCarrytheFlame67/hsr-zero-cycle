"""Builds for 小风-QAQ's 0-AV King Pom-Pom clear (BV1ThsT6aE5P).

Before-battle panel stats as the user gave them (2026-12-18). They match the video's end screens.
Every trace and level is maxed (level 80). Stats the user didn't give are left out on purpose:
the sims must not depend on them.

ERR isn't a panel stat here. transcript.py works Evanescia's ERR out from game data
(ERR rope + her signature cone).
"""

BUILDS = {
    "Evanescia": {
        "eidolon": 1, "cone": "Until the Flowers Bloom Again", "superimposition": 1,
        "relics": "Eagle of Twilight Line", "planar": "Punklorde Stage Zero",
        "spd": 111, "crit_rate": 0.703, "crit_dmg": 2.771, "atk": 3206,
    },
    "Yao Guang": {
        "eidolon": 1, "cone": "Mushy Shroomy's Adventures", "superimposition": 5,
        "relics": "Diviner of Distant Reach", "planar": "Sprightly Vonwacq",
        "spd": 177, "crit_rate": 0.842, "crit_dmg": 0.927,
    },
    "Aha": {
        "eidolon": 2, "cone": "Mushy Shroomy's Adventures", "superimposition": 5,
        "relics": "Eagle of Twilight Line", "planar": "Sprightly Vonwacq",
        "spd": 138, "crit_rate": 0.788, "crit_dmg": 1.812,
    },
    "Pearl": {
        "eidolon": 0, "cone": "Mushy Shroomy's Adventures", "superimposition": 5,
        "relics": "Dreamlit Actor", "planar": "Broken Keel",
        "spd": 166, "crit_rate": 0.05, "crit_dmg": 0.772, "def": 3071,
    },
}

EVA, YG, AHA, PEARL = (BUILDS[k] for k in ("Evanescia", "Yao Guang", "Aha", "Pearl"))

# ---- in-combat values that follow from the builds ----------------------------------------------------------
# Game-data sources are in POMPOM_DAMAGE.md section 2. Each constant names the effect it stands for.
PUNKLORDE_CD = 0.32      # Punklorde 2-pc: CRIT DMG 20%/32% at 40%/80% Elation. Read as tiers (32% in total),
                         # not 20% + 32%. The set's ability script (Ability53251) isn't downloaded to confirm.
AHA_PUNCHLINE_CD = 0.40  # Aha: team CRIT DMG +40% once Punchline reaches 40
KEEL_CD = 0.10           # Broken Keel (Pearl): all allies CRIT DMG +10%. Needs Effect RES >= 30%: the user says
                         # Pearl has it (trace 10% + set 10% + at least 10% from substats).
DREAMLIT_CD = 0.12       # Dreamlit Actor (Pearl): all allies CRIT DMG +12% on her Ult on an ally (from 0:35)
DREAMLIT_EL = 0.16       # Dreamlit Actor (Pearl): the ally her Ult targets gets Elation +16% for 3 turns.
                         # Phase 1 target: Yao Guang (0:35). It ticks on her turns, and after her 0:40 extra turn
                         # she takes none, so it stays up all fight. Phase 2 target: Evanescia (damage_sim "dreamlit").
DIVINER_EL = 0.10        # Diviner of Distant Reach (Yao Guang): all allies Elation +10% (on her first Elation Skill)
# Apocalyptic Shadow buff chosen in the record run: "Teaching and Learning Go Banana in Peel" (MazeBuff 3111096,
# StrongChallengeEX_Talent_StageAbility_096). It is NOT Magic Time (+60% Elation), which the model used before.
GO_BANANA_DMG = 0.50     # Attacker DMG Boost on BPSkill and Ultra attack types (Elation-type hits don't qualify,
                         # and Elation DMG ignores DMG Boost anyway)
GO_BANANA_PUNCHLINE = 10 # Punchline gained whenever any ally uses an Ult
MUSHY_EL = 0.20           # Mushy Shroomy's Adventures S5: wearer's Elation +20%
# Special-event stage buff "Aha's Big Help" (MazeBuff 3034013, ChallengePeakBattle_GluttonyAbility_BUFF_LV3),
# present in the record run (user, 2026-12-18): all allies ATK +300, DEF +240, Max HP +600, SPD +12,
# CRIT DMG +30%. Not in the before-battle panels above, so it is added on top in combat.
BIG_HELP_ATK, BIG_HELP_DEF, BIG_HELP_HP, BIG_HELP_SPD, BIG_HELP_CD = 300, 240, 600, 12, 0.30


def eva_crit_dmg():
    """Evanescia's CRIT DMG in combat, for the Ults from 0:35 on."""
    return EVA["crit_dmg"] + BIG_HELP_CD + PUNKLORDE_CD + AHA_PUNCHLINE_CD + KEEL_CD + DREAMLIT_CD


def eva_atk():
    """Evanescia's ATK in combat: before-battle panel + Aha's Big Help."""
    return EVA["atk"] + BIG_HELP_ATK


def yg_elation():
    """Yao Guang's Elation in combat from 0:35 on: trace 10%, SPD trace 30% + 1% per SPD over 120, Mushy,
    Diviner, and Dreamlit from Pearl's phase-1 Ult."""
    return 0.10 + 0.30 + (min(200, YG["spd"] + BIG_HELP_SPD) - 120) * 0.01 + MUSHY_EL + DIVINER_EL + DREAMLIT_EL


def eva_elation():
    """Evanescia's Elation before Aha's Emanator: traces 18%, Punklorde 8%, 20% of her CRIT DMG,
    Yao Guang's zone (20% of Yao Guang's Elation), Diviner."""
    return 0.18 + 0.08 + 0.20 * eva_crit_dmg() + 0.20 * yg_elation() + DIVINER_EL
