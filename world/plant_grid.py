import numpy as np
import config

def create_plant_grid(biomes):
    gh = config.GRID_HEIGHT
    gw = config.GRID_WIDTH

    density  = np.zeros((gh, gw), dtype=np.float32)
    nutrients = np.zeros((gh, gw), dtype=np.float32)

    biome_density = {
        "jungle":      (0.85, 0.95),
        "fern_plains": (0.60, 0.80),
        "riverbank":   (0.10, 0.20),
        "river":       (0.10, 0.20),
        "pond":        (0.10, 0.20),
        "coastal":     (0.20, 0.40),
        "volcanic":    (0.00, 0.10),
    }

    biome_nutrients = {
        "jungle":      (0.80, 1.00),
        "fern_plains": (0.60, 0.80),
        "riverbank":   (0.55, 0.75),
        "river":       (0.50, 0.70),
        "pond":        (0.55, 0.75),
        "coastal":     (0.30, 0.50),
        "volcanic":    (0.05, 0.20),
    }

    rng = np.random.default_rng(seed=7)

    for y in range(gh):
        for x in range(gw):
            b = biomes[y, x]
            d_min, d_max = biome_density.get(b, (0.3, 0.6))
            n_min, n_max = biome_nutrients.get(b, (0.3, 0.6))
            density[y, x]   = rng.uniform(d_min, d_max)
            nutrients[y, x] = rng.uniform(n_min, n_max)

    return density, nutrients


def precompute_shore_cells(biomes):
    """Precompute shore cells adjacent to any water body."""
    gh = config.GRID_HEIGHT
    gw = config.GRID_WIDTH
    r = config.MICROBE_SHORE_RADIUS
    water_biomes = {"riverbank", "river", "pond"}
    shore = []

    for y in range(gh):
        for x in range(gw):
            if biomes[y, x] in water_biomes:
                continue
            found = False
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    ny, nx = y + dy, x + dx
                    if 0 <= nx < gw and 0 <= ny < gh:
                        if biomes[ny, nx] in water_biomes:
                            found = True
                            break
                if found:
                    break
            if found:
                shore.append((y, x))

    return shore


def update_plant_grid(density, nutrients, growth_mult=1.0):
    growth = config.PLANT_GROWTH_RATE * nutrients * growth_mult
    density += growth
    np.clip(density, config.PLANT_MIN_DENSITY,
            config.PLANT_MAX_DENSITY, out=density)
    nutrients -= config.NUTRIENT_DECAY_RATE
    np.clip(nutrients, 0.0, config.NUTRIENT_MAX, out=nutrients)


def update_shore_microbes(nutrients, shore_cells):
    for y, x in shore_cells:
        nutrients[y, x] = min(
            config.NUTRIENT_MAX,
            nutrients[y, x] + config.MICROBE_NUTRIENT_BOOST
        )


def consume_plants(density, grid_x, grid_y, amount):
    available = density[grid_y, grid_x]
    consumed = min(available, amount)
    density[grid_y, grid_x] -= consumed
    return consumed


def add_nutrients(nutrients, grid_x, grid_y, amount):
    nutrients[grid_y, grid_x] = min(
        config.NUTRIENT_MAX,
        nutrients[grid_y, grid_x] + amount
    )


def add_shore_nutrients(nutrients, biomes, grid_x, grid_y, amount):
    gw = config.GRID_WIDTH
    gh = config.GRID_HEIGHT
    r = config.MICROBE_SHORE_RADIUS
    water_biomes = {"riverbank", "river", "pond"}

    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            ny, nx = grid_y + dy, grid_x + dx
            if 0 <= nx < gw and 0 <= ny < gh:
                if biomes[ny, nx] not in water_biomes:
                    nutrients[ny, nx] = min(
                        config.NUTRIENT_MAX,
                        nutrients[ny, nx] + amount / (r * r)
                    )


def world_to_grid(world_x, world_y):
    gx = int(world_x // config.TILE_SIZE)
    gy = int(world_y // config.TILE_SIZE)
    gx = max(0, min(gx, config.GRID_WIDTH  - 1))
    gy = max(0, min(gy, config.GRID_HEIGHT - 1))
    return gx, gy


def grid_to_world(grid_x, grid_y):
    wx = grid_x * config.TILE_SIZE + config.TILE_SIZE // 2
    wy = grid_y * config.TILE_SIZE + config.TILE_SIZE // 2
    return wx, wy