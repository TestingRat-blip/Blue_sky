# Blue_Sky

A real-time Cretaceous ecosystem simulator written in Python and Pygame. An 8000×8000 procedurally generated world is seeded with dinosaurs that hunt, herd, breed, age, and die on their own — no scripted outcomes. Genetics pass down across generations, apex individuals emerge from pressure rather than from a flag you set, and a persistent fossil record logs the whole history of every run to SQLite so you can read back what actually happened.

Watch a herd of Protoceratops drift toward water during a drought, a raptor pack thin them out, an Oviraptor slip in to rob the nests, and — if the right conditions stack up — something far worse climb out of the lake.

## Features

- **Procedural world generation** — OpenSimplex noise drives elevation and moisture maps, which resolve into distinct biomes (fern plains, jungle, volcanic highlands, coastal sand, riverbanks). Rivers are carved downhill and scattered ponds are placed away from the main lake, giving creatures multiple water sources to compete over.
- **Living creatures with drives** — every animal tracks hunger, thirst, energy, health, and age, and moves through behavioral states (wandering, seeking food/water, fleeing, mating, hunting) rather than following a path. A shared `BaseCreature` engine handles the common needs; each species subclasses it with its own behavior.
- **A full food web** — herbivorous Protoceratops graze the plant grid and herd for safety; Velociraptors hunt in packs and hold territory; Oviraptors steal and eat eggs instead of hunting; Mosasaurs ambush from the water; corpses rot into nutrients that feed the next generation of plants.
- **Genetics and inheritance** — a twelve-gene genome (stamina, speed, strength, size, vision, fertility, aggression, longevity, and more) is inherited and mutated each time an egg is laid, so lineages genuinely drift over time.
- **Emergent apex evolution** — there is no "make this one strong" button. Protoceratops lineages that cross a gene threshold, raptors that rack up kills, and Mosasaurs that dominate the lake all *become* apex on their own, gaining size and new abilities. Two apex Mosasaurs sharing a lake can trigger the rise of the **Kronosaur**, and a runaway herbivore population summons the **Abomination** — boss-tier emergent events driven entirely by the state of the world.
- **Weather and seasons** — spring, summer, autumn, and winter each draw from their own weather table (rain, storm, drought, heatwave, frost, blizzard, lightning), and weather feeds back into plant growth and creature behavior. The world is tinted by season so you can read the calendar at a glance.
- **Persistent fossil record (SQLite)** — every run gets a unique ID and writes events, periodic population snapshots, and lineage histories to `blue_sky.db`. Notable individuals and major events (apex emergence, the Kronosaur rising, the Abomination walking) are all recorded, so each run leaves behind a readable archaeological log.
- **God mode** — press `G` to take control: drop food, smite creatures, spawn Protoceratops or raptors, and force weather (rain, drought, storm, clear sky) by clicking the world.
- **Inspector and live HUD** — click any creature to open an inspector showing its genome, drives, age, and lineage. A side panel and HUD track populations, season, weather, and counts in real time.
- **Variable simulation speed** — run at 1×, 2×, 4×, or 8×, or pause entirely, so you can fast-forward through quiet stretches and slow down for the interesting collapses.

## Requirements

- Python 3.10+
- [pygame](https://www.pygame.org/), [numpy](https://numpy.org/), [opensimplex](https://pypi.org/project/opensimplex/) (SQLite ships with Python's standard library)

## Installation

```bash
git clone https://github.com/TestingRat-blip/Blue_Sky.git
cd Blue_Sky
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Running

```bash
python main.py
```

World generation runs first (terrain, rivers, the largest lake, ponds, plants, then creature spawns) and prints progress to the console. Once it reports `World ready.` the window opens and the simulation begins.

## Controls

| Input | Action |
| --- | --- |
| `W` `A` `S` `D` / Arrow keys | Pan the camera |
| Mouse wheel | Zoom in / out |
| Left click | Select a creature (opens the inspector) |
| `Space` | Pause / resume |
| `1` `2` `3` `4` | Set speed to 1× / 2× / 4× / 8× |
| `G` | Toggle god mode |
| Click (in god mode) | Apply the selected god-mode action |
| `Esc` | Quit |

## Project Structure

```
Blue_sky repo/
├── main.py                 # Entry point: world setup, spawn logic, the main loop
├── config.py               # Every tunable constant (world size, biome thresholds,
│                           #   creature stats, apex thresholds, weather, etc.)
├── world/
│   ├── terrain.py          # Noise-based terrain, biomes, rivers, ponds
│   ├── plant_grid.py       # Plant density/nutrient grid + shore microbes
│   └── cell.py             # Grid cell helpers
├── entities/
│   ├── base_creature.py    # Shared drives, movement, and state machine
│   ├── protoceratops.py    # Herding herbivore
│   ├── velociraptor.py     # Pack-hunting predator
│   ├── oviraptor.py        # Egg thief
│   ├── mosasaur.py         # Aquatic ambush predator
│   ├── kronosaur.py        # Apex aquatic boss
│   ├── abomination.py      # Overpopulation boss event
│   ├── egg.py              # Incubation + hatching
│   └── corpse.py           # Decomposition into nutrients
├── systems/
│   ├── weather.py          # Seasons + weather state machine
│   ├── genetics.py         # Genome inheritance, mutation, apex lineage checks
│   ├── day_night.py        # Day/night cycle
│   ├── decomposition.py    # Corpse → nutrient logic
│   ├── events.py           # World event helpers
│   └── god_mode.py         # Player intervention tools
├── ui/
│   ├── renderer.py         # World, weather, HUD, and entity drawing
│   ├── inspector.py        # Per-creature detail panel
│   ├── side_panel.py       # Population / status panel
│   └── top_bar.py          # Top status bar
├── data/
│   ├── fossil_record.py    # SQLite logging: events, snapshots, lineages
│   └── snapshot.py         # Snapshot helpers
└── requirements.txt
```

## Tuning

Almost everything is exposed in `config.py`: world and grid size, noise parameters, biome thresholds and colors, plant growth rates, per-species stats, reproduction rules, the apex thresholds for each species, the Kronosaur and Abomination trigger conditions, and the weather constants. It's designed so you never have to hardcode a value anywhere else — change a number there and rerun to see how the ecosystem responds.

## The Fossil Record

Each run writes to `blue_sky.db` (created next to `main.py`) under a timestamped run ID. The schema covers:

- **events** — timestamped milestones (run start/end, apex emergence, boss events, notable births and deaths)
- **population_snapshots** — periodic counts of each species, eggs, and corpses
- **lineages** — first/last seen day and peak population for each family line

Because it's plain SQLite, you can open it with any SQLite browser or query it directly to compare runs and trace how a lineage rose or collapsed.

## How It Works

The simulation is a fixed-timestep loop scaled by the current speed setting. Each tick advances weather and the day/night cycle, periodically grows plants and updates shore nutrients, then updates every entity in turn — creatures act on their drives and surroundings, eggs incubate, corpses decay. State changes ripple outward on their own: a drought shrinks the plant supply, herbivores weaken and cluster at water, predators close in, and the fossil record quietly writes it all down. Apex status and the boss events are checked against world state on an interval, so the dramatic moments are consequences of the simulation rather than scripted set pieces.

## License

Released under the [MIT License](LICENSE) — free to use, modify, and distribute, with attribution.
