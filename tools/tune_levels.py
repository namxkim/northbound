"""Finds the right hazard speed for every stretch of every level.

For each stretch (checkpoint to checkpoint, two sections), searches for the
fastest hazard speed (up to the level's cap) at which tools/solver.gd still
finds a way through from every start time it tries, with hazards grown by the
level's safety margin. Writes the result to tools/level_dials.json and
regenerates the levels. If it stops early, it puts the levels back as they were.

Difficulty ramps up through the game:
- Room for error: x-1 levels need 0.4 m around every hazard, x-4 and x-5 0.35 m.
- Speed cap: 1.0x in 1-1, rising with each level and world, up to 1.4x.

Run from the project folder:  uv run --no-project tools/tune_levels.py
Optional: a list of levels to tune, like  w2_l3 w2_l4
          --fix  only slow down stretches that can't be beaten at the speed
                 they have now, and leave the rest alone
"""

import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

TOOLS = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(TOOLS)
DIALS_FILE = os.path.join(TOOLS, "level_dials.json")
# Godot 4.7: the GODOT environment variable if set, else `godot` on the PATH, else the macOS app.
GODOT = os.environ.get("GODOT") or shutil.which("godot") or "/Applications/Godot.app/Contents/MacOS/Godot"
WORLDS, LEVELS_PER_WORLD = 7, 5
ALL_LEVELS = [f"w{w}_l{l}" for w in range(1, WORLDS + 1) for l in range(1, LEVELS_PER_WORLD + 1)]
SLOWEST = 0.5
ROUNDS = 6
STARTS = 6  # Start times the solver tries for each stretch.
PARALLEL = max(2, min(8, (os.cpu_count() or 4) - 2))


def margin_for(level):
    number = int(level.split("_l")[1])
    return [0.4, 0.38, 0.36, 0.35, 0.35][number - 1]


def cap_for(level):
    world, number = int(level[1]), int(level.split("_l")[1])
    return round(min(1.4, 1.0 + 0.08 * (number - 1) + 0.03 * (world - 1)), 3)


def load_dials():
    if os.path.exists(DIALS_FILE):
        with open(DIALS_FILE, encoding="utf-8") as dials_in:
            return json.load(dials_in)
    return {}


def generate(dials):
    if dials:
        with open(DIALS_FILE, "w", encoding="utf-8") as out:
            json.dump(dials, out, indent=2, sort_keys=True)
            out.write("\n")
    elif os.path.exists(DIALS_FILE):
        os.remove(DIALS_FILE)
    subprocess.run(["uv", "run", "--no-project", "--python", "3.12", os.path.join(TOOLS, "level_generator.py")],
                   cwd=PROJECT, check=True, capture_output=True)


def count_stretches(level):
    """Every stretch ends at a zone: a checkpoint, or the finish."""
    with open(os.path.join(PROJECT, "levels", f"{level}.tscn"), encoding="utf-8") as scene:
        return scene.read().count('parent="Zones"')


def solve(level):
    """Which of the level's stretches can be beaten, if its spawn spots are safe, and what the solver printed."""
    run = subprocess.run(
        [GODOT, "--headless", "--path", PROJECT, "-s", "tools/solver.gd", "--",
         f"level=res://levels/{level}.tscn", f"margin={margin_for(level)}", f"starts={STARTS}"],
        capture_output=True, text=True)
    beatable = [m.group(1) == m.group(2) for m in re.finditer(r"beatable from (\d+)/(\d+)", run.stdout)]
    if len(beatable) != count_stretches(level):
        raise RuntimeError(f"The solver didn't get through {level}:\n{run.stdout}{run.stderr}")
    return beatable, "spawn spots: all safe" in run.stdout, run.stdout


def solve_all(levels):
    with ThreadPoolExecutor(PARALLEL) as pool:
        return dict(zip(levels, pool.map(solve, levels)))


def tune(levels, dials, fix_only):
    generate(dials)  # The level files might not match the dials or the recipes yet.
    low, high = {}, {}
    if fix_only:
        results = solve_all(levels)
        # Slowing hazards down can't fix these: they need a change to the level.
        unsafe = [level for level in levels if not results[level][1]]
        print(f"spawn spots NOT SAFE: {', '.join(unsafe) or 'none'}", flush=True)
        levels = [level for level in levels if not all(results[level][0])]
        print(f"can't be beaten as they are: {', '.join(levels) or 'none'}", flush=True)
        for level in levels:
            now = (dials.get(level, []) + [1.0] * count_stretches(level))[:count_stretches(level)]
            low[level] = [speed if ok else SLOWEST for speed, ok in zip(now, results[level][0])]
            high[level] = now
    else:
        for level in levels:
            low[level] = [SLOWEST] * count_stretches(level)
            high[level] = [cap_for(level)] * count_stretches(level)
    if not levels:
        return

    for round_number in range(ROUNDS):
        for level in levels:
            dials[level] = [round((slow + fast) / 2, 3) for slow, fast in zip(low[level], high[level])]
        generate(dials)
        results = solve_all(levels)
        for level in levels:
            for i, ok in enumerate(results[level][0]):
                (low if ok else high)[level][i] = dials[level][i]
        print(f"round {round_number + 1} done", flush=True)

    for level in levels:
        dials[level] = low[level]
    generate(dials)
    results = solve_all(levels)
    print("level  margin  cap   beatable  spawns    stretch speeds")
    problems = 0
    for level in levels:
        beatable, safe, text = results[level]
        ok = all(beatable) and safe
        problems += 0 if ok else 1
        speeds = ", ".join(f"{speed:.2f}" for speed in dials[level])
        print(f"{level}  {margin_for(level):.2f}   {cap_for(level):.2f}  "
              f"{sum(beatable)}/{len(beatable)}       {'safe' if safe else 'NOT SAFE'}      {speeds}")
        if not ok:
            for line in text.splitlines():
                if "->" in line or "spawn" in line:
                    print("     " + line.strip())
    print(f"{problems} level(s) with problems")


def main():
    fix_only = "--fix" in sys.argv[1:]
    levels = [arg for arg in sys.argv[1:] if arg != "--fix"] or ALL_LEVELS
    unknown = [level for level in levels if level not in ALL_LEVELS]
    if unknown:
        sys.exit(f"No such level: {', '.join(unknown)}")
    before = load_dials()
    try:
        tune(levels, dict(before), fix_only)
    except BaseException:  # Ctrl+C too.
        print("Stopped early. Putting the levels back as they were.", flush=True)
        generate(before)
        raise


if __name__ == "__main__":
    main()
