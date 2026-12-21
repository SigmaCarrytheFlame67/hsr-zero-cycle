"""Build a portable, static HSR optimizer with no player data or server."""
from __future__ import annotations
import ast
import base64
from hashlib import sha512
from html import escape
import io
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
import sys
import tarfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
CACHE = ROOT / ".cache"
SRC = ROOT.parent
REPO = "https://github.com/SigmaCarrytheFlame67/hsr-zero-cycle"
# GitHub supplies this label for the checkout. It never selects the files to build.
REV = os.environ.get("GITHUB_SHA", "")
if REV and not re.fullmatch(r"[0-9a-f]{40}", REV):
    raise ValueError("Invalid source revision")
PY_VER = "0.27.7"
INTEGRITY = "RUSVJlhQdfWfgO9hVHCiXoG+nVZQRS5D9FzgpLJ/VcgGBLSAKoPL8kTiOikxbHQm1kRISeWUBdulEgO26qpSRA=="


def write(name, data):
    path = DIST / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if REV and name in {"index.html", "advanced.html", "moc.html", "credits.html", "original.html"}:
        # Keep cached clients, workers and their solver on the same release.
        for asset in ("site.css", "client.js", "app.js", "moc.js", "beta.css", "beta.js"):
            data = data.replace(f'"{asset}"', f'"{asset}?v={REV}"')
    path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))


def runtime_sources():
    """Ship only the active engine, its tables and the Hoolay cards from this checkout."""
    for pattern in ("solver/*.py", "solver/kits/*.py", "solver/moc.html",
                    "solver/data/kit_params.json", "solver/data/relic_params.json",
                    "solver/data/starrailres/*.json", "docs/moc/card-*.json"):
        for path in SRC.glob(pattern):
            if path.name.startswith("test") or path.name == "web_ui.py":
                continue
            if path.suffix == ".json" and not re.fullmatch(r"[\w-]+\.json", path.name):
                continue
            yield path


def runtime():
    CACHE.mkdir(exist_ok=True)
    path = CACHE / f"pyodide-{PY_VER}.tgz"
    if not path.is_file():
        urllib.request.urlretrieve(f"https://registry.npmjs.org/pyodide/-/{path.name}", path)
    if base64.b64encode(sha512(path.read_bytes()).digest()).decode() != INTEGRITY:
        raise ValueError("Unexpected Pyodide download. Check the pinned release.")
    with tarfile.open(path) as tar:
        for file in ("pyodide.js", "pyodide.asm.js", "pyodide.asm.wasm", "python_stdlib.zip"):
            write("runtime/" + file, tar.extractfile("package/" + file).read())
        # This app only uses the standard library. No optional package index is needed.
        info = json.load(tar.extractfile("package/pyodide-lock.json"))["info"]
        write("runtime/pyodide-lock.json", json.dumps({"info": info, "packages": {}}))
    for name, url in (("pyodide", "pyodide/pyodide/0.27.7"), ("python", "python/cpython/v3.12.7")):
        notice = CACHE / f"{name}-license.txt"
        if not notice.exists():
            urllib.request.urlretrieve(f"https://raw.githubusercontent.com/{url}/LICENSE", notice)
        write(f"runtime/{notice.name}", notice.read_bytes())


def solver_archive():
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as z:
        def pack(key, data):
            info = zipfile.ZipInfo(key, date_time=(2026, 1, 1, 0, 0, 0))
            info.create_system = 3
            z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        for f in sorted(runtime_sources(), key=lambda p: p.as_posix()):
            key = f.relative_to(SRC).as_posix()
            data = f.read_text(encoding="utf-8")
            if key == "solver/moc.html":
                data = (data.replace('href="/"', 'href="./"').replace('"/moc', '"moc.html')
                        .replace(" ↗", "").replace("← ", "").replace(" →", "")
                        .replace("window.addEventListener('pageshow', updateControls);", ""))
            pack(key, data)
        pack("solver/browser_runner.py", (ROOT / "browser_runner.py").read_text(encoding="utf-8"))
    write("solver.zip", archive.getvalue())


def icon(char_id):
    ref = "03907e798b46f9eb109a1f882055cdf49ce3d374"
    url = f"https://raw.githubusercontent.com/Mar-7th/StarRailRes/{ref}/icon/character/{char_id}.png"
    path = CACHE / f"{char_id}.png"
    if not path.is_file():
        with urllib.request.urlopen(url, timeout=35) as response:
            data = response.read()
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError(url)
        path.write_bytes(data)
    write(f"icons/{char_id}.png", path.read_bytes())


def compile_engine():
    """Build the same pinned engine on developer machines and in Pages CI."""
    crate = SRC / "solver/engine"
    target = Path(os.environ.get("CARGO_TARGET_DIR", crate / "target")).resolve()
    subprocess.run(["cargo", "build", "--manifest-path", str(crate / "Cargo.toml"),
                    "--target-dir", str(target), "--locked", "--release",
                    "--target", "wasm32-unknown-unknown"], cwd=SRC, check=True)
    wasm = (target / "wasm32-unknown-unknown/release/hsr_engine.wasm").read_bytes()
    if wasm[:4] != b"\x00asm":
        raise ValueError("The Rust build did not produce valid WebAssembly")
    write("engine.wasm", wasm)
    return hashlib.sha256(wasm).hexdigest()


def beta(cat):
    """Only data used by the beta goes into the initial download."""
    units = {key: cat["presets"][index]["units"]
             for key, index in (("evanescia", 1), ("silver-wolf", 0), ("nova", 2), ("waveflair", 3))}
    moc = json.loads((SRC / "solver/engine/hoolay/defaults.json").read_text(encoding="utf-8"))
    party = json.loads((SRC / "solver/engine/party/catalog.json").read_text(encoding="utf-8"))
    supported = json.loads((SRC / "solver/engine/teams/cones.json").read_text(encoding="utf-8"))["supported"]
    ids = {r["char_id"] for team in [*units.values(), *moc.values(), party["units"]] for r in team}
    data = {
        "presets": units, "moc": moc, "party": party, "supported_cones": supported,
        "names": {x["id"]: x["name"] for x in cat["characters"] if x["id"] in ids},
        "cones": {x["id"]: x["name"] for x in cat["light_cones"]},
        "caverns": {x["id"]: x["name"] for x in cat["cavern_sets"]},
        "planars": {x["id"]: x["name"] for x in cat["planar_sets"]},
        "buffs": cat["encounters"][0]["buffs"],
    }
    write("beta.json", json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False))
    write("beta.js", "\n".join((ROOT / f"{name}.js").read_text(encoding="utf-8")
                               for name in ("profiles", "beta", "gear", "setups", "diagnostics", "damage", "targets", "recovery", "branches", "floor", "inspector", "compare", "paired", "results", "session")))
    for name in ("index.html", "beta.css", "engine.js", "planner.js", "planner-worker.js"):
        write(name, (ROOT / name).read_text(encoding="utf-8"))


def pages(wasm_sha):
    solver = SRC / "solver"
    sys.path.insert(0, str(solver))
    import roster
    write(".nojekyll", b"")
    write("version.json", json.dumps({"commit": REV or None, "engine": "Rust/Wasm",
                                    "wasm_sha256": wasm_sha}) + "\n")
    cat = roster.catalog_payload()
    beta(cat)
    with ThreadPoolExecutor(6) as executor:
        list(executor.map(icon, [c["id"] for c in cat["characters"] if c["full_kit"]]))
    write("catalog.json", json.dumps(cat, ensure_ascii=False, separators=(",", ":"), allow_nan=False))
    # Keep one source of truth for the form, replay UI and combat reports.
    assignment = next(n for n in ast.parse((solver/"web_ui.py").read_text(encoding="utf-8")).body
                      if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "HTML_PAGE")
    page = ast.literal_eval(assignment.value)
    shell, script = page.split("<script>", 1)
    script = script.split("</script>")[0]
    script = script.replace("fetch(", "solverRequest(")
    script = script.replace("init();", "init().then(setupPage).catch(showFailure);")
    # A filtered list can change the selection before a native change event.
    # Do not let a preset inherit a restricted character or Light Cone list.
    script = script.replace("const list = filtered.length ? filtered : items;",
        "const list = filtered.some(item => !disableFn || !disableFn(item)) ? filtered : items;")
    script = script.replace("if (firstEnabled) selectEl.value = firstEnabled.id;",
        "if (firstEnabled) selectEl.value = firstEnabled.id;\n"
        "    if (selectEl.value !== cur) selectEl.dispatchEvent(new Event('change', {bubbles:true}));")
    script = script.replace("function applyPreset(idx) {",
        "function applyPreset(idx) {\n"
        "  for (const el of document.querySelectorAll('.filter-inp')) {\n"
        "    if (el.value) { el.value = ''; el.dispatchEvent(new Event('input')); }\n"
        "  }")
    shell = shell.replace("<title>HSR 4.7 Bilevel Optimizer</title>",
                          '<title>HSR 0-Cycle Optimizer · King Pom-Pom</title>\n'
                          '<meta name="description" content="Build a team, search for a 0 AV clear and see how often it works on fresh rolls in Honkai: Star Rail 4.7.">'
                          '<meta name="theme-color" content="#10121d"><link rel="icon" href="mark.svg">')
    shell = shell.replace("</head>", '<link rel="stylesheet" href="site.css"></head>')
    shell = shell.replace('href="/original"', 'href="original.html"').replace('href="/reference"', 'href="reference.html"').replace('href="/moc"', 'href="moc.html"')
    shell = shell.replace(" ↗", "").replace("MoC · Hoolay replay", "MoC · Hoolay")
    shell = shell.replace('<h1>HSR 4.7 · King Pom-Pom IV</h1>',
                  '<h1>HSR 0-Cycle Optimizer</h1>')
    shell = shell.replace('<header>\n  <div>', '<header>\n  <div class="brand"><img alt="" src="mark.svg" width="44" height="44"><div>')
    shell = shell.replace('  <div class="shortcuts">', '  </div><div class="shortcuts">')
    shell = shell.replace('    <button type="button" id="eva-demo" disabled>Reset Evanescia 0 AV preset</button>',
                          '<a href="./">Rust beta</a>'
                          f'<a href="{REPO}/blob/main/solver/README.md" rel="noopener" target="_blank">Guide</a>'
                          f'<a class="repo" href="{REPO}" rel="noopener" target="_blank">GitHub</a>')
    shell = shell.replace('<div class="controls">', (ROOT/"toolbar.html").read_text(encoding="utf-8") + '\n<div class="controls">')
    shell = shell.replace('<button class="run-btn"', '<button disabled class="run-btn"')
    shell = shell.replace("Search Mode", "Search mode").replace("Team Preset", "Team preset").replace("Speed Mode", "Speed mode")
    shell = shell.replace("AS Buff", "AS buff")
    script = script.replace("Character (\u0024{readyCount} Ready / \u0024{DB.characters.length})", "Character")
    script = script.replace("Light Cone (172)", "Light Cone").replace("Cavern Relic Set (34)", "Cavern relic set").replace("Planar Ornament Set (30)", "Planar ornament set")
    script = script.replace("          Superimp\n", "          Rank\n")
    shell = shell.replace('<div class="output-wrap">', '<div id="results" class="output-wrap">')
    shell = shell.replace('id="tick-line"', 'id="tick-line" aria-live="polite"')
    shell = shell.replace('id="log">Ready. Select your team, light cones, relic & planar sets, then press Enter.', 'id="log">Choose a team and press Run search. The replay will appear here.')
    shell = shell.replace("Search stops at the first win. The timeline shows that seed. The clear rate uses fresh seeds. Match windows lets the number of passes change while keeping the same moves and targets. A missed search can still have a solution.",
                          "The search stops at the first win. The replay shows that run. Fresh seeds measure how often the inputs work.")
    shell = re.sub(r'<div class="spd-disclaimer".*?</div>', '<p class="speed-note">Exact SPD matters. Two characters showing 167 SPD can act in a different order at 167.2 and 167.3. Check decimals in <a href="https://fribbels.github.io/hsr-optimizer/" target="_blank" rel="noopener">Fribbels</a>.</p>', shell, flags=re.S)
    shell = shell.replace("</main>", '</main>\n<footer>Independent fan project · Experimental combat model · <a href="credits.html">Sources and licenses</a></footer>')
    script = script.replace("function runSearch() {\n  if (running) return;", "function runSearch() {\n  if (running || !DB || !pageReady) return;")
    write("advanced.html", shell + '<script src="client.js"></script><script src="app.js"></script></body></html>\n')
    write("app.js", script)
    for name in ("site.css", "client.js", "solver-worker.js", "moc.html", "moc.js", "mark.svg", "credits.html"):
        content = (ROOT / name).read_text(encoding="utf-8")
        if name == "credits.html" and REV:
            content = content.replace("</main>",
                f'<p>Built from <a href="{REPO}/commit/{REV}">main at {REV[:8]}</a>.</p>\n</main>')
        write(name, content)
    text = escape((SRC / "docs/ORIGINAL_ROTATION.txt").read_text(encoding="utf-8"))
    write("original.html", '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
          '<title>Original rotation · HSR 0-Cycle Optimizer</title><link rel="stylesheet" href="site.css"><link rel="icon" href="mark.svg">'
          '<main class="document"><a href="./">HSR 0-Cycle Optimizer</a><h1>Original rotation</h1>'
          '<p>These inputs come from <a href="https://www.bilibili.com/video/BV1ThsT6aE5P/">the recording</a>. Search results may differ.</p>'
          f'<pre>{text}</pre></main></html>')
    write("reference.html", (SRC / "docs/BV1ThsT6aE5P.html").read_text(encoding="utf-8"))
    print(f"Built {REV[:8] or 'local checkout'} from {len(cat['characters'])} character records. "
          f"Enabled kits: {sum(int(c['full_kit']) for c in cat['characters'])}.")


if __name__ == "__main__":
    digest = compile_engine()
    runtime()
    solver_archive()
    pages(digest)
