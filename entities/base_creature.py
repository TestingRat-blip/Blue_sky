import pygame
import random
import math
import config
from world.plant_grid import world_to_grid, consume_plants

class BaseCreature:
    def __init__(self, world_x, world_y, genome=None):
        self.x = float(world_x)
        self.y = float(world_y)

        self.genome = genome or {
            "stamina":      1.0,
            "speed":        1.0,
            "strength":     1.0,
            "size":         1.0,
            "vision_range": 1.0,
            "vision_angle": 1.0,
            "hearing":      1.0,
            "fertility":    1.0,
            "hunger_rate":  1.0,
            "aggression":   1.0,
            "resilience":   1.0,
            "longevity":    1.0,
        }

        self.hunger = 1.0
        self.thirst = 1.0
        self.energy = 1.0
        self.health = 1.0

        self.age   = 0.0
        self.alive = True
        self.state = "wandering"
        self.is_apex = False

        self.vx = 0.0
        self.vy = 0.0
        self._wander_timer = 0.0
        self._wander_dx    = 0.0
        self._wander_dy    = 0.0
        self._pick_wander_direction()

        self._water_target_x = None
        self._water_target_y = None

        self._mate_cooldown    = 0.0
        self._mate_target      = None
        self.pending_egg       = False
        self.pending_egg_count = 1
        self.pending_pup       = False

        self.is_wounded      = False
        self.bleed_rate      = 0.0
        self.pending_corpse  = False
        self.flee_from_x     = 0.0
        self.flee_from_y     = 0.0

        self.lineage_id  = 0
        self.generation  = 0
        self.creature_id = id(self)

    # ── SPECIES DEFAULTS ─────────────────────────────────────────
    @property
    def base_speed(self):       return 40.0
    @property
    def base_hunger_rate(self): return 0.000008
    @property
    def base_thirst_rate(self): return 0.000004
    @property
    def base_energy_rate(self): return 0.000003
    @property
    def max_age(self):          return 30.0
    @property
    def sprite_color(self):     return (200, 180, 140)
    @property
    def sprite_size(self):      return 6
    @property
    def eat_amount(self):       return 0.05
    @property
    def species_name(self):     return "base"

    def get_clutch_size(self):
        return 1

    # ── UPDATE ───────────────────────────────────────────────────
    def update(self, dt_ms, plant_density, plant_nutrients,
               day_night, biomes, all_creatures, weather=None):
        if not self.alive:
            return
        self._update_drives(dt_ms, day_night, weather)
        self._update_age(dt_ms)
        self._update_cooldowns(dt_ms)
        self._update_wounds(dt_ms)
        self._update_state(plant_density, biomes, all_creatures, weather)
        self._update_movement(dt_ms, plant_density, plant_nutrients,
                              biomes, all_creatures, weather)
        self._check_death()

    def _update_drives(self, dt_ms, day_night, weather=None):
        hunger_drain = self.base_hunger_rate * self.genome["hunger_rate"]
        thirst_drain = self.base_thirst_rate

        if weather is not None:
            hunger_drain *= weather.hunger_mult
            thirst_drain *= weather.thirst_mult

        if day_night.is_daytime:
            energy_drain = self.base_energy_rate * (1 / self.genome["stamina"])
        else:
            energy_drain = -self.base_energy_rate * 3.0
            if weather is not None and weather.season == "winter":
                energy_drain *= 0.5

        self.hunger = max(0.0, self.hunger - hunger_drain * dt_ms)
        self.thirst = max(0.0, self.thirst - thirst_drain * dt_ms)
        self.energy = max(0.0, min(1.0, self.energy - energy_drain * dt_ms))

    def _update_age(self, dt_ms):
        self.age += dt_ms / (config.DAY_LENGTH_SECONDS * 1000)

    def _update_cooldowns(self, dt_ms):
        if self._mate_cooldown > 0:
            self._mate_cooldown -= dt_ms / (config.DAY_LENGTH_SECONDS * 1000)

    def _update_wounds(self, dt_ms):
        if not self.is_wounded:
            return
        self.health = max(0.0, self.health - self.bleed_rate * dt_ms)
        recovery_chance = config.WOUND_RECOVERY_CHANCE * self.genome["resilience"]
        if random.random() < recovery_chance * dt_ms:
            self.is_wounded = False
            self.bleed_rate = 0.0
            print(f"  A creature recovered from wounds!")

    def _can_reproduce(self, weather=None):
        cooldown = config.MATE_SEEK_COOLDOWN_DAYS
        if weather is not None:
            cooldown *= weather.breed_mult
        return (
            self.age >= config.MATE_SEEK_AGE_MIN and
            self.health >= config.MATE_SEEK_HEALTH_THRESHOLD and
            self.hunger >= config.MATE_SEEK_HUNGER_THRESHOLD and
            self._mate_cooldown <= 0
        )

    def _update_state(self, plant_density, biomes, all_creatures, weather=None):
        if self.is_wounded:
            self.state = "fleeing"
        elif self.thirst < 0.55:
            self.state = "seeking_water"
        elif self.hunger < 0.3:
            self.state = "seeking_food"
        elif self.energy < 0.05:
            self.state = "resting"
        elif self._can_reproduce(weather) and self.state not in (
                "seeking_water", "seeking_food", "resting",
                "fleeing", "charging"):
            mate = self._find_mate(all_creatures)
            if mate:
                self._mate_target = mate
                self.state = "seeking_mate"
            elif self.state not in ("seeking_mate",):
                self.state = "wandering"
        else:
            if self.state == "resting" and self.energy > 0.5:
                self.state = "wandering"
            elif self.state not in ("seeking_food", "seeking_water",
                                     "grazing", "seeking_mate",
                                     "fleeing", "charging"):
                self.state = "wandering"

    def _find_mate(self, all_creatures):
        best      = None
        best_dist = config.MATE_DETECTION_RADIUS
        for other in all_creatures:
            if other is self or not other.alive:
                continue
            if other.species_name != self.species_name:
                continue
            if not other._can_reproduce():
                continue
            dx   = other.x - self.x
            dy   = other.y - self.y
            dist = math.sqrt(dx * dx + dy * dy)
            if dist < best_dist:
                best_dist = dist
                best = other
        return best

    def _update_movement(self, dt_ms, plant_density, plant_nutrients,
                          biomes, all_creatures, weather=None):
        dt_s  = dt_ms / 1000.0
        speed = self.base_speed * self.genome["speed"]
        if weather is not None:
            speed *= weather.speed_mult

        if self.state == "resting":
            self.vx, self.vy = 0, 0
            return

        if self.state in ("grazing", "seeking_food"):
            self._graze(plant_density, plant_nutrients)

        if self.state == "fleeing":
            dx   = self.x - self.flee_from_x
            dy   = self.y - self.flee_from_y
            dist = math.sqrt(dx * dx + dy * dy)
            if dist > 0:
                self.x += (dx / dist) * speed * 1.3 * dt_s
                self.y += (dy / dist) * speed * 1.3 * dt_s
            if dist > 400 and not self.is_wounded:
                self.state = "wandering"
        elif self.state == "seeking_water":
            self._seek_water(biomes, speed, dt_s, weather)
        elif self.state == "seeking_mate":
            self._seek_mate(biomes, speed, dt_s)
        elif self.state in ("wandering", "seeking_food"):
            hx, hy = self._herd_pull(all_creatures)
            self._wander_timer -= dt_ms
            if self._wander_timer <= 0:
                self._pick_wander_direction()
            move_x = self._wander_dx + hx * config.HERD_PULL_STRENGTH
            move_y = self._wander_dy + hy * config.HERD_PULL_STRENGTH
            length = math.sqrt(move_x * move_x + move_y * move_y)
            if length > 0:
                move_x /= length
                move_y /= length
            self.x += move_x * speed * dt_s
            self.y += move_y * speed * dt_s

        self.x = max(0, min(self.x, config.WORLD_WIDTH  - 1))
        self.y = max(0, min(self.y, config.WORLD_HEIGHT - 1))

    def _herd_pull(self, all_creatures):
        pull_x, pull_y = 0.0, 0.0
        count = 0
        for other in all_creatures:
            if other is self or not other.alive:
                continue
            if other.species_name != self.species_name:
                continue
            dx   = other.x - self.x
            dy   = other.y - self.y
            dist = math.sqrt(dx * dx + dy * dy)
            if 0 < dist < config.HERD_DETECTION_RADIUS:
                weight  = dist / config.HERD_DETECTION_RADIUS
                pull_x += (dx / dist) * weight
                pull_y += (dy / dist) * weight
                count  += 1
        if count > 0:
            pull_x /= count
            pull_y /= count
        return pull_x, pull_y

    def _seek_mate(self, biomes, speed, dt_s):
        if self._mate_target is None or not self._mate_target.alive:
            self._mate_target = None
            self.state = "wandering"
            return

        dx   = self._mate_target.x - self.x
        dy   = self._mate_target.y - self.y
        dist = math.sqrt(dx * dx + dy * dy)

        if dist < config.TILE_SIZE * 2:
            gx, gy = world_to_grid(self.x, self.y)
            biome  = biomes[gy, gx]
            if biome not in ("riverbank", "river", "pond", "coastal"):
                self.pending_egg       = True
                self.pending_egg_count = self.get_clutch_size()
                self._mate_cooldown    = config.MATE_SEEK_COOLDOWN_DAYS
                if hasattr(self._mate_target, '_mate_cooldown'):
                    self._mate_target._mate_cooldown = config.MATE_SEEK_COOLDOWN_DAYS
                self._mate_target = None
                self.state = "wandering"
            else:
                self._pick_wander_direction()
                self.x += self._wander_dx * speed * dt_s * 5
                self.y += self._wander_dy * speed * dt_s * 5
        else:
            self.x += (dx / dist) * speed * dt_s
            self.y += (dy / dist) * speed * dt_s

    def _seek_water(self, biomes, speed, dt_s, weather=None):
        gx, gy       = world_to_grid(self.x, self.y)
        water_biomes = {"riverbank", "river", "pond"}

        if biomes[gy, gx] in water_biomes:
            drink_rate = 0.008
            if weather is not None:
                drink_rate *= weather.drinking_mult
            self.thirst = min(1.0, self.thirst + drink_rate)
            if self.thirst > 0.9:
                self.state           = "wandering"
                self._water_target_x = None
                self._water_target_y = None
                self.x += self._wander_dx * speed * dt_s * 8
                self.y += self._wander_dy * speed * dt_s * 8
                self.x = max(0, min(self.x, config.WORLD_WIDTH  - 1))
                self.y = max(0, min(self.y, config.WORLD_HEIGHT - 1))
            return

        if self._water_target_x is None:
            self._find_water_target(biomes, gx, gy)

        if self._water_target_x is not None:
            dx   = self._water_target_x - self.x
            dy   = self._water_target_y - self.y
            dist = math.sqrt(dx * dx + dy * dy)
            if dist < config.TILE_SIZE:
                self._water_target_x = None
                self._water_target_y = None
            else:
                self.x += (dx / dist) * speed * dt_s
                self.y += (dy / dist) * speed * dt_s
        else:
            self._wander_timer -= dt_s * 1000
            if self._wander_timer <= 0:
                self._pick_wander_direction()
            self.x += self._wander_dx * speed * dt_s
            self.y += self._wander_dy * speed * dt_s

    def _find_water_target(self, biomes, gx, gy):
        search_radius = config.WATER_SEARCH_RADIUS
        best_dist     = float("inf")
        best_wx, best_wy = None, None
        water_biomes  = {"riverbank", "river", "pond"}

        step = 2
        for dy in range(-search_radius, search_radius + 1, step):
            for dx in range(-search_radius, search_radius + 1, step):
                nx, ny = gx + dx, gy + dy
                if not (0 <= nx < config.GRID_WIDTH and
                        0 <= ny < config.GRID_HEIGHT):
                    continue
                if biomes[ny, nx] in water_biomes:
                    is_edge = False
                    for ndx, ndy in [(-1,0),(1,0),(0,-1),(0,1)]:
                        nnx, nny = nx + ndx, ny + ndy
                        if (0 <= nnx < config.GRID_WIDTH and
                                0 <= nny < config.GRID_HEIGHT):
                            if biomes[nny, nnx] not in water_biomes:
                                is_edge = True
                                break
                    dist = dx * dx + dy * dy
                    if is_edge and dist < best_dist:
                        best_dist = dist
                        best_wx   = (nx * config.TILE_SIZE +
                                     config.TILE_SIZE // 2)
                        best_wy   = (ny * config.TILE_SIZE +
                                     config.TILE_SIZE // 2)

        self._water_target_x = best_wx
        self._water_target_y = best_wy

    def _graze(self, plant_density, plant_nutrients):
        gx, gy = world_to_grid(self.x, self.y)
        if plant_density[gy, gx] > 0.05:
            consumed    = consume_plants(plant_density, gx, gy, self.eat_amount)
            self.hunger = min(1.0, self.hunger + consumed * 2)
            if self.hunger > 0.6:
                self.state = "wandering"

    def _pick_wander_direction(self):
        angle          = random.uniform(0, 2 * math.pi)
        self._wander_dx = math.cos(angle)
        self._wander_dy = math.sin(angle)
        self._wander_timer = random.uniform(1500, 4000)

    def _check_death(self):
        if self.hunger  <= 0.0:  self.alive = False
        if self.thirst  <= 0.02: self.alive = False
        if self.age >= self.max_age * self.genome["longevity"]:
            self.alive = False
        if self.health  <= 0.0:  self.alive = False

    # ── RENDER ───────────────────────────────────────────────────
    def draw(self, screen, cam_x, cam_y, zoom):
        screen_x = int((self.x - cam_x) * zoom)
        screen_y = int((self.y - cam_y) * zoom)

        if (-20 < screen_x < config.WINDOW_WIDTH + 20 and
                -20 < screen_y < config.WINDOW_HEIGHT + 20):
            radius = max(2, int(self.sprite_size * zoom))
            color  = self.sprite_color
            if self.is_wounded:
                color = tuple(max(0, c - 60) for c in color)
            pygame.draw.circle(screen, color, (screen_x, screen_y), radius)
            bar_w = radius * 2
            bar_x = screen_x - radius
            bar_y = screen_y - radius - 4
            pygame.draw.rect(screen, (80, 0, 0),
                             (bar_x, bar_y, bar_w, 3))
            pygame.draw.rect(screen, (0, 200, 80),
                             (bar_x, bar_y, int(bar_w * self.health), 3))