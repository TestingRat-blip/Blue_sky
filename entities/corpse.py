import pygame
import config
from world.plant_grid import world_to_grid, add_nutrients, add_shore_nutrients

class Corpse:
    def __init__(self, world_x, world_y, nutrition=1.0):
        self.x = float(world_x)
        self.y = float(world_y)
        self.nutrition = nutrition
        self.decay_timer = 0.0
        self.decay_duration = 5.0
        self.alive = True
        self.being_fed_on = False
        self._in_water = None  # cached on first update

    def update(self, dt_ms, plant_nutrients, biomes):
        if not self.alive:
            return

        # Cache whether this corpse is in water
        if self._in_water is None:
            gx, gy = world_to_grid(self.x, self.y)
            self._in_water = biomes[gy, gx] == "riverbank"

        # Water corpses decay faster
        decay_mult = config.CORPSE_WATER_DECAY_MULT if self._in_water else 1.0
        self.decay_timer += (dt_ms / (config.DAY_LENGTH_SECONDS * 1000)) * decay_mult
        decay_rate = (1.0 / self.decay_duration) * (
            dt_ms / (config.DAY_LENGTH_SECONDS * 1000)) * decay_mult
        self.nutrition = max(0.0, self.nutrition - decay_rate)

        if self.decay_timer >= self.decay_duration or self.nutrition <= 0.0:
            gx, gy = world_to_grid(self.x, self.y)
            if self._in_water:
                # Return nutrients to shore cells via microbes
                add_shore_nutrients(plant_nutrients, biomes, gx, gy,
                                    config.CORPSE_WATER_SHORE_NUTRIENT)
            else:
                add_nutrients(plant_nutrients, gx, gy, 0.4)
            self.alive = False

    def consume(self, amount):
        consumed = min(self.nutrition, amount)
        self.nutrition -= consumed
        if self.nutrition <= 0.0:
            self.alive = False
        return consumed

    def draw(self, screen, cam_x, cam_y, zoom):
        if not self.alive:
            return
        screen_x = int((self.x - cam_x) * zoom)
        screen_y = int((self.y - cam_y) * zoom)

        if (-10 < screen_x < config.WINDOW_WIDTH + 10 and
                -10 < screen_y < config.WINDOW_HEIGHT + 10):
            fade = max(0.1, self.nutrition)
            radius = max(1, int(4 * zoom))
            color = (int(80 * fade), int(30 * fade), int(20 * fade))
            pygame.draw.circle(screen, color, (screen_x, screen_y), radius)
            if fade > 0.3:
                pygame.draw.circle(screen, (100, 50, 30),
                                   (screen_x, screen_y), radius, 1)