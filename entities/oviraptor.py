import pygame
import random
import math
import config
from world.plant_grid import world_to_grid
from entities.base_creature import BaseCreature
from systems.genetics import inherit_genome

class Oviraptor(BaseCreature):

    def __init__(self, world_x, world_y, genome=None):
        super().__init__(world_x, world_y, genome)
        self.hunger = 1.0
        self.thirst = 1.0
        self.health = 1.0
        self.energy = 1.0
        self._water_target_x = None
        self._water_target_y = None
        self._egg_target     = None
        self._corpse_target  = None
        self._drinking       = False
        self._breed_cooldown = 0.0
        self._breed_target   = None
        self._detected_egg   = False
        self.state           = "wandering"
        self.kill_count      = 0

    @property
    def base_speed(self):       return config.OVIRAPTOR_SPEED
    @property
    def base_hunger_rate(self): return config.OVIRAPTOR_HUNGER_RATE
    @property
    def base_thirst_rate(self): return config.OVIRAPTOR_THIRST_RATE
    @property
    def base_energy_rate(self): return 0.000002
    @property
    def max_age(self):          return config.OVIRAPTOR_MAX_AGE
    @property
    def sprite_color(self):     return (200, 120, 40)
    @property
    def sprite_size(self):      return 4
    @property
    def species_name(self):     return "oviraptor"

    def _can_breed(self):
        return (
            self.age >= 2.0 and
            self.hunger >= config.OVIRAPTOR_BREED_HUNGER and
            self.health >= 0.6 and
            self._breed_cooldown <= 0
        )

    def _check_death(self):
        if self.hunger <= 0.0:
            print(f"  Oviraptor starved. Age: {self.age:.1f} "
                  f"thirst: {self.thirst:.2f}")
            self.alive = False
        if self.thirst <= 0.02:
            print(f"  Oviraptor died of thirst. Age: {self.age:.1f} "
                  f"hunger: {self.hunger:.2f}")
            self.alive = False
        if self.age >= self.max_age * self.genome["longevity"]:
            print(f"  Oviraptor died of old age. "
                  f"Age: {self.age:.1f} eggs: {self.kill_count}")
            self.alive = False
        if self.health <= 0.0:
            print(f"  Oviraptor died of wounds. Age: {self.age:.1f}")
            self.alive = False

    def update(self, dt_ms, plant_density, plant_nutrients,
               day_night, biomes, all_creatures, eggs, corpses, weather=None):
        if not self.alive:
            return
        self._update_drives(dt_ms, day_night, weather)
        self._update_age(dt_ms)
        self._update_wounds(dt_ms)
        self._update_breed_cooldown(dt_ms)
        self._update_state_ovi(eggs, corpses, all_creatures, biomes)
        self._update_movement_ovi(dt_ms, biomes, eggs, corpses, all_creatures,
                                   weather)
        self._check_death()

    def _update_breed_cooldown(self, dt_ms):
        if self._breed_cooldown > 0:
            self._breed_cooldown -= dt_ms / (config.DAY_LENGTH_SECONDS * 1000)

    def _update_state_ovi(self, eggs, corpses, all_creatures, biomes):
        if self._drinking:
            if self.thirst >= config.OVIRAPTOR_THIRST_STOP:
                self._drinking       = False
                self._water_target_x = None
                self._water_target_y = None
            else:
                self.state = "seeking_water"
                return

        if self.thirst < config.OVIRAPTOR_THIRST_SEEK:
            self._drinking = True
            self.state     = "seeking_water"
            return

        if self.is_wounded:
            self.state = "fleeing"
            return

        if self._can_breed():
            mate = self._find_mate_ovi(all_creatures)
            if mate:
                self._breed_target = mate
                self.state         = "seeking_mate"
                return

        if self.hunger < 0.85:
            nearby_egg = self._find_nearest_egg(eggs)
            if nearby_egg is not None:
                self._egg_target   = nearby_egg
                self._detected_egg = True
                self.state         = "seeking_egg"
                return
            self._detected_egg = False

            nearby_corpse = self._find_nearest_corpse(corpses)
            if nearby_corpse is not None:
                self._corpse_target = nearby_corpse
                self.state          = "scavenging"
                return

        self._detected_egg = False
        self.state         = "wandering"

    def _find_nearest_egg(self, eggs):
        best      = None
        best_dist = config.OVIRAPTOR_VISION_RANGE
        for egg in eggs:
            if not egg.alive:
                continue
            if egg.lineage_id == 99:
                continue
            dx   = egg.x - self.x
            dy   = egg.y - self.y
            dist = math.sqrt(dx * dx + dy * dy)
            if dist < best_dist:
                best_dist = dist
                best      = egg
        return best

    def _find_nearest_corpse(self, corpses):
        best      = None
        best_dist = config.OVIRAPTOR_VISION_RANGE
        for corpse in corpses:
            if not corpse.alive or corpse.nutrition < 0.1:
                continue
            dx   = corpse.x - self.x
            dy   = corpse.y - self.y
            dist = math.sqrt(dx * dx + dy * dy)
            if dist < best_dist:
                best_dist = dist
                best      = corpse
        return best

    def _find_mate_ovi(self, all_creatures):
        best      = None
        best_dist = config.OVIRAPTOR_BREED_DETECTION
        for other in all_creatures:
            if other is self or not other.alive:
                continue
            if other.species_name != "oviraptor":
                continue
            if not isinstance(other, Oviraptor):
                continue
            if not other._can_breed():
                continue
            dx   = other.x - self.x
            dy   = other.y - self.y
            dist = math.sqrt(dx * dx + dy * dy)
            if dist < best_dist:
                best_dist = dist
                best      = other
        return best

    def _update_movement_ovi(self, dt_ms, biomes, eggs, corpses,
                              all_creatures, weather=None):
        dt_s  = dt_ms / 1000.0
        speed = self.base_speed * self.genome["speed"]
        if weather is not None:
            speed *= weather.speed_mult

        if self.state == "seeking_water":
            self._ovi_seek_water(biomes, speed, dt_s, weather)
            return

        if self.state == "fleeing":
            dx   = self.x - self.flee_from_x
            dy   = self.y - self.flee_from_y
            dist = math.sqrt(dx * dx + dy * dy)
            if dist > 0:
                self.x += (dx / dist) * speed * 1.5 * dt_s
                self.y += (dy / dist) * speed * 1.5 * dt_s
            if dist > 300 and not self.is_wounded:
                self.state         = "wandering"
                self._detected_egg = False
            self.x = max(0, min(self.x, config.WORLD_WIDTH  - 1))
            self.y = max(0, min(self.y, config.WORLD_HEIGHT - 1))
            return

        if self.state == "seeking_mate":
            self._do_breed_ovi(dt_s, speed, biomes)
            return

        if self.state == "seeking_egg":
            self._do_seek_egg(dt_s, speed, eggs, all_creatures)
            return

        if self.state == "scavenging":
            self._do_scavenge(dt_s, speed, corpses)
            return

        # Wandering
        self._wander_timer -= dt_ms
        if self._wander_timer <= 0:
            self._pick_wander_direction()
        self.x += self._wander_dx * speed * dt_s
        self.y += self._wander_dy * speed * dt_s
        self.x = max(0, min(self.x, config.WORLD_WIDTH  - 1))
        self.y = max(0, min(self.y, config.WORLD_HEIGHT - 1))

    def _do_seek_egg(self, dt_s, speed, eggs, all_creatures):
        if self._egg_target is None or not self._egg_target.alive:
            self._egg_target = self._find_nearest_egg(eggs)
            if self._egg_target is None:
                self._detected_egg = False
                self.state         = "wandering"
                return

        dx   = self._egg_target.x - self.x
        dy   = self._egg_target.y - self.y
        dist = math.sqrt(dx * dx + dy * dy)

        if dist < 80:
            self._check_proto_chase(all_creatures)
            if self.state == "fleeing":
                return

        if dist < 16:
            self._egg_target.alive   = False
            self._egg_target.hatched = False
            self.hunger              = min(1.0,
                self.hunger + config.OVIRAPTOR_EGG_NUTRITION)
            self.kill_count         += 1
            print(f"  Oviraptor stole an egg! "
                  f"Total stolen: {self.kill_count}")
            self._egg_target   = None
            self._detected_egg = False
            self.state         = "wandering"
        else:
            self.x += (dx / dist) * speed * dt_s
            self.y += (dy / dist) * speed * dt_s

        self.x = max(0, min(self.x, config.WORLD_WIDTH  - 1))
        self.y = max(0, min(self.y, config.WORLD_HEIGHT - 1))

    def _check_proto_chase(self, all_creatures):
        for other in all_creatures:
            if not other.alive:
                continue
            if other.species_name != "protoceratops":
                continue
            dx   = other.x - self.x
            dy   = other.y - self.y
            dist = math.sqrt(dx * dx + dy * dy)
            if dist < config.OVIRAPTOR_HERD_FLEE_RANGE:
                self.flee_from_x = other.x
                self.flee_from_y = other.y
                self.state       = "fleeing"
                return

    def _do_scavenge(self, dt_s, speed, corpses):
        if self._corpse_target is None or not self._corpse_target.alive:
            self._corpse_target = self._find_nearest_corpse(corpses)
            if self._corpse_target is None:
                self.state = "wandering"
                return

        dx   = self._corpse_target.x - self.x
        dy   = self._corpse_target.y - self.y
        dist = math.sqrt(dx * dx + dy * dy)

        if dist < 20:
            consumed    = self._corpse_target.consume(0.15)
            self.hunger = min(1.0,
                self.hunger + consumed * config.OVIRAPTOR_CORPSE_NUTRITION)
            if self.hunger > 0.9:
                self._corpse_target = None
                self.state          = "wandering"
        else:
            self.x += (dx / dist) * speed * dt_s
            self.y += (dy / dist) * speed * dt_s

        self.x = max(0, min(self.x, config.WORLD_WIDTH  - 1))
        self.y = max(0, min(self.y, config.WORLD_HEIGHT - 1))

    def _do_breed_ovi(self, dt_s, speed, biomes):
        if self._breed_target is None or not self._breed_target.alive:
            self._breed_target = None
            self.state         = "wandering"
            return

        dx   = self._breed_target.x - self.x
        dy   = self._breed_target.y - self.y
        dist = math.sqrt(dx * dx + dy * dy)

        if dist < config.TILE_SIZE * 2:
            gx, gy = world_to_grid(self.x, self.y)
            biome  = biomes[gy, gx]
            if biome not in ("riverbank", "river", "pond", "coastal"):
                self.pending_egg              = True
                self.pending_egg_count        = 1
                self._breed_cooldown          = config.OVIRAPTOR_BREED_COOLDOWN
                self._breed_target._breed_cooldown = config.OVIRAPTOR_BREED_COOLDOWN
                self._breed_target            = None
                self.state                    = "wandering"
                print(f"  Oviraptor laid an egg!")
            else:
                self._pick_wander_direction()
                self.x += self._wander_dx * speed * dt_s * 5
                self.y += self._wander_dy * speed * dt_s * 5
        else:
            self.x += (dx / dist) * speed * dt_s
            self.y += (dy / dist) * speed * dt_s

    def _ovi_seek_water(self, biomes, speed, dt_s, weather=None):
        gx, gy       = world_to_grid(self.x, self.y)
        water_biomes = {"riverbank", "river", "pond"}

        if biomes[gy, gx] in water_biomes:
            drink_rate = 0.015
            if weather is not None:
                drink_rate *= weather.drinking_mult
            self.thirst = min(1.0, self.thirst + drink_rate)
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

        self.x = max(0, min(self.x, config.WORLD_WIDTH  - 1))
        self.y = max(0, min(self.y, config.WORLD_HEIGHT - 1))

    def draw(self, screen, cam_x, cam_y, zoom):
        screen_x = int((self.x - cam_x) * zoom)
        screen_y = int((self.y - cam_y) * zoom)

        if (-20 < screen_x < config.WINDOW_WIDTH + 20 and
                -20 < screen_y < config.WINDOW_HEIGHT + 20):

            radius = max(2, int(self.sprite_size * zoom))

            if self._detected_egg:
                color = (255, 160, 40)
            elif self.is_wounded:
                color = (140, 80, 20)
            else:
                color = (200, 120, 40)

            pygame.draw.circle(screen, color, (screen_x, screen_y), radius)

            if zoom > 0.5:
                pygame.draw.circle(screen, (255, 255, 200),
                                   (screen_x + radius // 2,
                                    screen_y - radius // 2), 1)

            bar_w = radius * 2
            bar_x = screen_x - radius
            bar_y = screen_y - radius - 4
            pygame.draw.rect(screen, (60, 0, 0),
                             (bar_x, bar_y, bar_w, 3))
            pygame.draw.rect(screen, (255, 160, 0),
                             (bar_x, bar_y, int(bar_w * self.hunger), 3))