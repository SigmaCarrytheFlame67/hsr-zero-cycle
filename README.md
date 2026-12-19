# HSR 4.7 Cold-Start Bilevel Optimizer

Non-GenAI bilevel rotation + speed optimizer for **Honkai: Star Rail 4.7 Apocalyptic Shadow** (currently **King Pom-Pom, Difficulty IV**), with a live interactive Web UI backed by `starrailres` (all 99 characters, 172 Light Cones, 34 Cavern sets, and 30 Planar sets).

## Quick Start

```bash
python solver/web_ui.py
```

Opens `http://127.0.0.1:8765`. Select your encounter, AS buff, team, Light Cones, Cavern/Planar sets, pre-battle stats (`SPD`, `CR%`, `CD%`, `ATK`, `HP`, `DEF`, `DMG%`, `ERR%`), substat budget, and Top-K clears, then press **Enter** to run.

## Repository Layout

- `solver/` — Active simulator & optimizer codebase:
  - `web_ui.py` — Interactive browser UI with live SSE progress streaming & rotation tabs
  - `universal_sim.py` — Combat simulator, Ult-window branching, ally survivability, and bilevel beam + Auto-SPD search
  - `roster.py` — Database loader (`starrailres` 4.7 characters, Light Cones, Cavern/Planar sets, presets)
  - `light_cones.py` — Complete S1–S5 passive effect engine for all 172 Light Cones
  - `pompom_rs/` — Zero-dependency Rust bilevel search crate
  - `data/` — `starrailres` 4.7 game data tables
- `CHARACTER_TODO.txt` — Full-kit (E0–E6) character modeling roadmap
- `docs/` — Damage verification notes, mechanics transcripts, and design logs
- `archive/` — Legacy prototypes, one-off experiment scripts, and unit tests
- `account/` — Account reference data
