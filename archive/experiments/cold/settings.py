"""Select passive toggles and one stage buff without changing either source profile."""

from copy import deepcopy

PASSIVES = {"castorice": "Castorice", "sw": "Silver Wolf Lv.999", "aha": "Aeon Aha"}


def add_arguments(ap):
    group = ap.add_argument_group("Battle settings")
    for key, label in PASSIVES.items():
        group.add_argument(
            f"--{key}",
            choices=("on", "off"),
            help=f"Set the {label} passive. Defaults to the team setting or off.",
        )
    group.add_argument("--buff", metavar="ID", help="Select a buff by its ID in the stage file.")
    group.add_argument(
        "--interactive",
        action="store_true",
        help="Review each passive and choose a stage buff before searching.",
    )


def _passives(team):
    values = team.get("passives", {})
    if not isinstance(values, dict):
        raise ValueError("Team passives must be an object.")
    for key, value in values.items():
        if key not in PASSIVES:
            raise ValueError(f"Unknown team passive '{key}'.")
        if not isinstance(value, bool):
            raise ValueError(f"Use true or false for the {key} passive in the team file.")
    return {key: values.get(key, False) for key in PASSIVES}


def _buffs(stage):
    choices = stage.get("buffs", [])
    if not isinstance(choices, list):
        raise ValueError("Stage buffs must be a list.")
    labels = {}
    for item in choices:
        if not isinstance(item, dict) or any(
            not isinstance(item.get(field), str) or not item[field].strip()
            for field in ("id", "name")
        ):
            raise ValueError("Each stage buff needs an ID and a name as nonempty text.")
        key = item["id"]
        if key in labels:
            raise ValueError(f"Duplicate stage buff ID '{key}'.")
        labels[key] = item["name"]
    return labels


def _check_selection(selected, labels):
    if selected is None:
        return
    if not labels:
        raise ValueError("This stage has no selectable buffs. Omit --buff.")
    if not isinstance(selected, str) or selected not in labels:
        raise ValueError(f"Unknown buff '{selected}'. Choose one of {', '.join(labels)}.")


def _ask(prompt):
    try:
        return input(prompt).strip().lower()
    except (EOFError, KeyboardInterrupt) as exc:
        raise ValueError("Battle setup cancelled before the search started.") from exc


def _wizard(passives, labels, selected):
    print("Battle settings")
    print("Press Enter to keep the value in brackets.")
    for key, label in PASSIVES.items():
        default = "on" if passives[key] else "off"
        while True:
            value = _ask(f"  {label} passive (on/off) [{default}] ")
            if not value:
                break
            if value in ("on", "off", "y", "n", "yes", "no"):
                passives[key] = value in ("on", "y", "yes")
                break
            print("  Enter on or off.")
    if not labels:
        return None
    numbered = [None, *labels]
    print("\nStage buff")
    for index, (key, name) in enumerate(labels.items(), 1):
        print(f"  {index}. {name} ({key})")
    while True:
        hint = f" [{numbered.index(selected)}]" if selected else ""
        value = _ask(f"  Choose a number{hint} ")
        if not value and selected:
            return selected
        if value in {str(i) for i in range(1, len(numbered))}:
            return numbered[int(value)]
        print(f"  Enter a number from 1 to {len(labels)}.")


def configure(team, stage, args):
    """Apply profile defaults, then explicit flags, then optional interactive changes."""
    team, stage = deepcopy(team), deepcopy(stage)
    values = _passives(team)
    for key in PASSIVES:
        override = getattr(args, key, None)
        if override is not None:
            if override not in ("on", "off"):
                raise ValueError(f"Use on or off for --{key}.")
            values[key] = override == "on"
    labels = _buffs(stage)
    selected = getattr(args, "buff", None)
    if selected is None:
        selected = stage.get("selected_buff")
    _check_selection(selected, labels)
    if getattr(args, "interactive", False):
        selected = _wizard(values, labels, selected)
    team["passives"] = values
    if selected is None:
        stage.pop("selected_buff", None)
    else:
        stage["selected_buff"] = selected
    return team, stage


def effective(team):
    """4.7 gives priority to party presence over the account switch."""
    flags = _passives(team)
    codes = {1407: "castorice", 1506: "sw", 1511: "aha"}
    keys = {"castorice": "castorice", "sw999": "sw", "aha": "aha"}
    for u in team.get("units", []):
        key = codes.get(u.get("character_id")) or keys.get(u.get("profile", u.get("gear_profile")))
        if key:
            flags[key] = True
    return flags


def summary(team, stage):
    """Return a detached report of selections, independent of combat effects."""
    labels = _buffs(stage)
    selected = stage.get("selected_buff")
    _check_selection(selected, labels)
    return {
        "passives": _passives(team),
        "effective_passives": effective(team),
        "selected_buff": selected,
        "buff_name": labels.get(selected),
    }
