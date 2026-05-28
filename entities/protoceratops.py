import pygame
import random
import math
import config
from entities.base_creature import BaseCreature
from world.plant_grid import world_to_grid

LINEAGE_COLORS = [
    (210, 175, 120), (180, 210, 130), (210, 140, 100), (150, 190, 170),
    (220, 200, 100), (170, 150, 200), (200, 160, 120), (140, 200, 160),
    (210, 130, 130), (160, 180, 210), (190, 210, 150), (220, 180, 140),
    (150, 170, 190), (200, 190, 120), (170, 200, 190), (210, 160, 170),
    (180, 200, 140), (200, 170, 110), (160, 190, 200), (190, 150, 180),
    (210, 195, 135), (155, 195, 160), (205, 145, 115), (165, 175, 205),
    (195, 215, 145), (215, 175, 105), (160, 205, 175), (205, 155, 155),
]

def get_lineage_color(lineage_id):
    return LINEAGE_COLORS[lineage_id % len(LINEAGE_COLORS)]

class Protoceratops(BaseCreature):

    def __init__(self, world_x, world_y, genome=None):
        super().__init__(world_x, world_y, genome)
        self._charge_target = None

    @property
    def base_speed(self):       return 45.0
    @property
    def base_hunger_rate(self): return 0.000008
    @property
    def base_thirst_rate(self): return 0.000002
    @property
    def base_energy_rate(self): return 0.000003
    @property
    def max_age(self):          return 25.0
    @property
    def sprite_size(self):      return 5
    @property
    def eat_amount(self):       return 0.04
    @property
    def species_name(self):     return "protoceratops"

    @property
    def sprite_color(self):
        return get_lineage_color(self.lineage_id)

    def _can_reproduce(self, weather=None):
        cooldown = (config.MATE_SEEK_COOLDOWN_ELDER
                    if self.age >= config.MATE_ELDER_AGE
                    else config.MATE_SEEK_COOLDOWN_DAYS)
        if weather is not None:
            cooldown *= weather.breed_mult
        return (
            self.age >= config.MATE_SEEK_AGE_MIN and
            self.health >= config.MATE_SEEK_HEALTH_THRESHOLD and
            self.hunger >= config.MATE_SEEK_HUNGER_THRESHOLD and
            self._mate_cooldown <= 0
        )

    def get_clutch_size(self):
        age_bonus = int(self.age // 8)
        base      = 1 + age_bonus
        scaled    = base * self.genome["fertility"]
        return max(1, min(config.MAX_CLUTCH_SIZE, int(scaled)))

    def update(self, dt_ms, plant_density, plant_nutrients,
               day_night, biomes, all_creatures, weather=None):
        if not self.alive:
            return
        self._update_drives(dt_ms, day_night, weather)
        self._update_age(dt_ms)
        self._update_cooldowns(dt_ms)
        self._update_wounds(dt_ms)
        self._update_apex_behavior(dt_ms, all_creatures)
        self._update_state(plant_density, biomes, all_creatures, weather)
        self._update_movement(dt_ms, plant_density, plant_nutrients,
                              biomes, all_creatures, weather)
        self._check_death()

    def _update_apex_behavior(self, dt_ms, all_creatures):
        if not self.is_apex:
            return
        best      = None
        best_dist = config.APEX_PROTO_CHARGE_RANGE
        for other in all_creatures:
            if not other.alive:
                continue
            if other.species_name != "velociraptor":
                continue
            dx   = other.x - self.x
            dy   = other.y - self.y
            dist = math.sqrt(dx * dx + dy * dy)
            if dist < best_dist:
                best_dist = dist
                best      = other
        if best is not None:
            self._charge_target = best
            self.state = "charging"
        elif self.state == "charging":
            self._charge_target = None
            self.state = "wandering"

    def _update_state(self, plant_density, biomes, all_creatures, weather=None):
        if self.is_apex and self.state == "fleeing" and not self.is_wounded:
            self.state = "wandering"

        if self.is_wounded:
            self.state = "fleeing"
        elif self.state == "charging":
            pass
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

    def _update_movement(self, dt_ms, plant_density, plant_nutrients,
                          biomes, all_creatures, weather=None):
        dt_s  = dt_ms / 1000.0
        speed = self.base_speed * self.genome["speed"]
        if weather is not None:
            speed *= weather.speed_mult

        if self.state == "charging" and self._charge_target is not None:
            if not self._charge_target.alive:
                self._charge_target = None
                self.state = "wandering"
                return
            dx   = self._charge_target.x - self.x
            dy   = self._charge_target.y - self.y
            dist = math.sqrt(dx * dx + dy * dy)
            charge_speed = speed * config.APEX_PROTO_CHARGE_SPEED
            if dist < config.RAPTOR_ATTACK_RANGE:
                self._resolve_charge(self._charge_target)
                self._charge_target = None
                self.state = "wandering"
            else:
                self.x += (dx / dist) * charge_speed * dt_s
                self.y += (dy / dist) * charge_speed * dt_s
            self.x = max(0, min(self.x, config.WORLD_WIDTH  - 1))
            self.y = max(0, min(self.y, config.WORLD_HEIGHT - 1))
            return

        if self.state == "resting":
            self.vx, self.vy = 0, 0
            return

        if self.state in ("grazing", "seeking_food"):
            self._graze(plant_density, plant_nutrients)

        if self.state == "fleeing" and not self.is_apex:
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

    def _resolve_charge(self, raptor):
        strength  = self.genome["strength"]
        kill_roll = config.APEX_PROTO_KILL_CHANCE * strength
        if raptor.is_apex:
            kill_roll *= 0.3
        if random.random() < kill_roll:
            raptor.alive         = False
            raptor.pending_corpse = True
            print(f"  APEX PROTO killed a raptor! Lineage {self.lineage_id}")
            return
        injure_roll = config.APEX_PROTO_INJURE_CHANCE * strength
        if random.random() < injure_roll:
            raptor.is_wounded    = True
            raptor.bleed_rate    = config.BLEED_RATE * 1.5
            raptor.state         = "fleeing"
            raptor.flee_from_x   = self.x
            raptor.flee_from_y   = self.y
            print(f"  APEX PROTO injured a raptor! Lineage {self.lineage_id}")

    def draw(self, screen, cam_x, cam_y, zoom):
        screen_x = int((self.x - cam_x) * zoom)
        screen_y = int((self.y - cam_y) * zoom)

        if (-20 < screen_x < config.WINDOW_WIDTH + 20 and
                -20 < screen_y < config.WINDOW_HEIGHT + 20):

            size_mult = config.APEX_PROTO_SIZE_MULT if self.is_apex else (
                0.7 + self.genome["size"] * 0.3)
            radius = max(2, int(self.sprite_size * zoom * size_mult))
            color  = list(self.sprite_color)

            if self.is_wounded:
                color = [max(0, c - 70) for c in color]
            if self.age >= config.MATE_ELDER_AGE:
                color = [min(255, c + 30) for c in color]
            if self.is_apex:
                color = [
                    min(255, int(color[0] * 0.7)),
                    min(255, int(color[1] * 0.9)),
                    min(255, int(color[2] * 1.3)),
                ]

            pygame.draw.circle(screen, tuple(color), (screen_x, screen_y), radius)

            if self.is_apex:
                pygame.draw.circle(screen, (100, 255, 200),
                                   (screen_x, screen_y), radius, 2)
                pygame.draw.circle(screen, (50, 200, 150),
                                   (screen_x, screen_y), radius + 3, 1)
            elif self.age >= config.MATE_ELDER_AGE:
                pygame.draw.circle(screen, (255, 255, 200),
                                   (screen_x, screen_y), radius, 1)

            if self.state == "charging":
                pygame.draw.circle(screen, (255, 100, 50),
                                   (screen_x, screen_y), radius + 2, 2)

            bar_w = radius * 2
            bar_x = screen_x - radius
            bar_y = screen_y - radius - 5
            pygame.draw.rect(screen, (60, 0, 0),
                             (bar_x, bar_y, bar_w, 3))
            pygame.draw.rect(screen, (0, 200, 80),
                             (bar_x, bar_y, int(bar_w * self.health), 3))