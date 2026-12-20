# Earlier solvers and experiments

The [live optimizer](../README.md) runs the code in [solver/](../solver/). These older models have their own assumptions and inputs.

| Folder | What it contains |
| --- | --- |
| [asat/](asat/) | The original standalone planner from `main`, including the [300 AV search](asat/FULL.md) and [King Pom-Pom and Asat replays](asat/results/) |
| [legacy_solver/](legacy_solver/) | Earlier combat models and search prototypes |
| [experiments/](experiments/) | Historical search experiments and results |
| [account/](account/RESULTS.md) | Sample builds and logs from the earlier solver |

## Run the original planner

From the repository root with Python 3.12, run

```sh
cd archive/asat
python party.py --interactive --out report.json
python -m unittest discover -v
```

The original suite has one [known failure](asat/README.md). Seed 17 returns `INCOMPLETE` after an action tie correction. The recorded clear predates that change. The active optimizer has a separate [test suite](../docs/CONTRIBUTING.md#run-checks-and-open-a-pull-request).
