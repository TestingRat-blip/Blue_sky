import numpy as np
from opensimplex import OpenSimplex
import random
import math
import config

elev_gen = OpenSimplex(seed=config.ELEVATION_SEED)
moist_gen = OpenSimplex(seed=config.MOISTURE_SEED)

def generate_terrain():
    """
    Returns elevation and moisture arrays (GRID_HEIGHT x GRID_WIDTH), 0.0-1.0.
    """
    gw = config.GRID_WIDTH
    gh = config.GRID_HEIGHT
    scale = config.NOISE_SCALE

    elevation = np.zeros((gh, gw), dtype=np.float32)
    moisture  = np.zeros((gh, gw), dtype=np.float32)

    for y in range(gh):
        for x in range(gw):
            # Multi-octave noise for more varied terrain
            e = 0.0
            m = 0.0
            amp = 1.0
            freq = 1.0
            max_amp = 0.0
            for _ in range(4):
                e += elev_gen.noise2(x * scale * freq, y * scale * freq) * amp
                m += moist_gen.noise2(x * scale * freq, y * scale * freq) * amp
                max_amp += amp
                amp *= 0.5
                freq *= 2.0
            elevation[y, x] = e / max_amp
            moisture[y, x]  = m / max_amp

    # Normalize to 0-1
    elevation = (elevation + 1) / 2
    moisture  = (moisture  + 1) / 2

    return elevation, moisture


def assign_biomes(elevation, moisture):
    """
    Returns biome array. River/pond cells are assigned separately.
    """
    gh, gw = elevation.shape
    biomes = np.empty((gh, gw), dtype=object)

    for y in range(gh):
        for x in range(gw):
            e = elevation[y, x]
            m = moisture[y, x]

            if e >= config.BIOME_VOLCANIC_ELEV:
                biomes[y, x] = "volcanic"
            elif e <= config.BIOME_RIVER_ELEV:
                biomes[y, x] = "riverbank"
            elif m >= config.BIOME_JUNGLE_MOISTURE:
                biomes[y, x] = "jungle"
            elif m >= config.BIOME_FERN_MOISTURE:
                biomes[y, x] = "fern_plains"
            else:
                biomes[y, x] = "coastal"

    return biomes


def generate_rivers(elevation, biomes):
    """
    Trace rivers from volcanic highlands downhill toward low elevation.
    Marks cells as 'river' biome. Returns list of river cell sets.
    """
    gh, gw = elevation.shape
    all_river_cells = set()

    # Find highland source candidates near volcanic edges
    sources = []
    for _ in range(config.RIVER_COUNT * 5):
        y = random.randint(0, gh - 1)
        x = random.randint(0, gw - 1)
        if elevation[y, x] > 0.6 and biomes[y, x] != "riverbank":
            sources.append((y, x))
        if len(sources) >= config.RIVER_COUNT:
            break

    rivers = []
    for sy, sx in sources:
        river_cells = set()
        cy, cx = sy, sx
        visited = set()

        for _ in range(600):  # max steps
            if (cy, cx) in visited:
                break
            visited.add((cy, cx))

            # Paint river width
            w = config.RIVER_WIDTH
            for dy in range(-w, w + 1):
                for dx in range(-w, w + 1):
                    ny, nx = cy + dy, cx + dx
                    if 0 <= ny < gh and 0 <= nx < gw:
                        river_cells.add((ny, nx))
                        all_river_cells.add((ny, nx))

            # Stop if we hit existing water
            if biomes[cy, cx] == "riverbank" and len(river_cells) > 10:
                break

            # Find lowest neighbor with drift
            neighbors = []
            for dy in [-1, 0, 1]:
                for dx in [-1, 0, 1]:
                    if dy == 0 and dx == 0:
                        continue
                    ny, nx = cy + dy, cx + dx
                    if 0 <= ny < gh and 0 <= nx < gw:
                        # Add random drift
                        drift = random.uniform(-config.RIVER_DRIFT,
                                               config.RIVER_DRIFT)
                        neighbors.append((elevation[ny, nx] + drift, ny, nx))

            if not neighbors:
                break

            neighbors.sort()
            _, ny, nx = neighbors[0]

            # Stop if going uphill significantly
            if elevation[ny, nx] > elevation[cy, cx] + 0.05:
                break

            cy, cx = ny, nx

        rivers.append(river_cells)

    # Apply river biome
    for y, x in all_river_cells:
        biomes[y, x] = "river"

    return biomes, rivers


def generate_ponds(elevation, moisture, biomes, lake_x, lake_y):
    """
    Scatter small ponds across the map in valid lowland areas.
    Returns updated biomes and list of pond center world coords.
    """
    gh, gw = elevation.shape
    ts = config.TILE_SIZE
    pond_centers = []
    attempts = 0

    while len(pond_centers) < config.POND_COUNT and attempts < 5000:
        attempts += 1

        # Random location biased toward fern/jungle areas
        y = random.randint(config.POND_MAX_RADIUS,
                           gh - config.POND_MAX_RADIUS - 1)
        x = random.randint(config.POND_MAX_RADIUS,
                           gw - config.POND_MAX_RADIUS - 1)

        # Must be in valid biome and elevation
        if biomes[y, x] not in ("fern_plains", "jungle", "coastal"):
            continue
        if elevation[y, x] > 0.55 or elevation[y, x] < 0.2:
            continue

        # World coords
        wx = x * ts
        wy = y * ts

        # Distance from main lake
        dlake = math.sqrt((wx - lake_x) ** 2 + (wy - lake_y) ** 2)
        if dlake < config.POND_MIN_DIST_FROM_LAKE:
            continue

        # Distance from other ponds
        too_close = False
        for px, py in pond_centers:
            d = math.sqrt((wx - px) ** 2 + (wy - py) ** 2)
            if d < config.POND_MIN_DIST_FROM_POND:
                too_close = True
                break
        if too_close:
            continue

        # Paint pond — irregular circle
        radius = random.randint(config.POND_MIN_RADIUS, config.POND_MAX_RADIUS)
        for dy in range(-radius - 2, radius + 3):
            for dx in range(-radius - 2, radius + 3):
                ny, nx = y + dy, x + dx
                if not (0 <= ny < gh and 0 <= nx < gw):
                    continue
                # Irregular edge via noise
                dist = math.sqrt(dx * dx + dy * dy)
                jitter = random.uniform(0.8, 1.2)
                if dist <= radius * jitter:
                    biomes[ny, nx] = "pond"

        pond_centers.append((wx, wy))

    print(f"Generated {len(pond_centers)} ponds.")
    return biomes, pond_centers


def biome_color(biome_name, elevation_val=0.5, moisture_val=0.5):
    """
    Returns base color for a biome. Volcanic gets extra peak/ash tinting.
    """
    if biome_name == "fern_plains":
        # Shift toward more golden in dry areas
        base = config.COLOR_FERN_PLAINS
        dry_shift = int((1.0 - moisture_val) * 30)
        return (min(255, base[0] + dry_shift),
                max(0,  base[1] - dry_shift // 2),
                base[2])

    elif biome_name == "jungle":
        # Darker and richer with more moisture
        base = config.COLOR_JUNGLE
        rich = int(moisture_val * 20)
        return (base[0], min(100, base[1] + rich), base[2])

    elif biome_name == "riverbank":
        # Deeper blue in lower elevation (deeper water)
        base = config.COLOR_RIVERBANK
        depth = int((1.0 - elevation_val) * 30)
        return (max(0, base[0] - depth),
                max(0, base[1] - depth // 2),
                min(255, base[2] + depth))

    elif biome_name == "river":
        return config.COLOR_RIVER

    elif biome_name == "pond":
        return config.COLOR_POND

    elif biome_name == "volcanic":
        # Peak tint at high elevation, ash at mid
        if elevation_val > 0.85:
            t = (elevation_val - 0.85) / 0.15
            b = config.COLOR_VOLCANIC
            p = config.COLOR_VOLCANIC_PEAK
            return (int(b[0] + (p[0] - b[0]) * t),
                    int(b[1] + (p[1] - b[1]) * t),
                    int(b[2] + (p[2] - b[2]) * t))
        elif elevation_val > 0.78:
            t = (elevation_val - 0.78) / 0.07
            b = config.COLOR_VOLCANIC_ASH
            v = config.COLOR_VOLCANIC
            return (int(b[0] + (v[0] - b[0]) * t),
                    int(b[1] + (v[1] - b[1]) * t),
                    int(b[2] + (v[2] - b[2]) * t))
        return config.COLOR_VOLCANIC

    elif biome_name == "coastal":
        # Sandy with slight blue tint near water
        base = config.COLOR_COASTAL
        wet = int(moisture_val * 20)
        return (max(0, base[0] - wet),
                max(0, base[1] - wet // 2),
                min(255, base[2] + wet))

    return (100, 100, 100)