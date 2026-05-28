import pygame
import random
import math
import config
from world.plant_grid import world_to_grid

class Mosasaur:
    def __init__(self, world_x, world_y):
        self.x = float(world_x)
        self.y = float(world_y)
        self.alive = True
        self.hunger = 1.0
        self._patrol_timer = 0.0
        self._patrol_dx = random.uniform(-1, 1)
        self._patrol_dy = random.uniform(-1, 1)
        self.species_name = "mosasaur"
        self.kill_count = 0
        self.is_apex = False
        self._attack_cooldown = 0.0

    @property
    def ambush_range(self):
        return (config.APEX_MOSASAUR_AMBUSH_RANGE if self.is_apex
                else config.MOSASAUR_AMBUSH_RANGE)

    @property
    def attack_chance(self):
        return (config.APEX_MOSASAUR_ATTACK_CHANCE if self.is_apex
                else config.MOSASAUR_ATTACK_CHANCE)

    @property
    def kill_chance(self):
        return (config.APEX_MOSASAUR_KILL_CHANCE if self.is_apex
                else config.MOSASAUR_KILL_CHANCE)

    @property
    def attack_cooldown_ms(self):
        return (config.APEX_MOSASAUR_COOLDOWN_MS if self.is_apex
                else config.MOSASAUR_ATTACK_COOLDOWN_MS)

    def _check_apex_trigger(self):
        if self.is_apex:
            return
        if self.kill_count >= config.APEX_MOSASAUR_KILL_THRESHOLD:
            self.is_apex = True
            print(f"  *** APEX MOSASAUR EMERGED! {self.kill_count} kills. "
                  f"The water is no longer safe. ***")

    def update(self, dt_ms, biomes, all_creatures, corpses):
        if not self.alive:
            return

        dt_s = dt_ms / 1000.0
        self.hunger = max(0.0, self.hunger - 0.000004 * dt_ms)

        if self._attack_cooldown > 0:
            self._attack_cooldown -= dt_ms

        self._check_apex_trigger()

        water_biomes = {"riverbank", "river", "pond"}

        # Patrol within water
        self._patrol_timer -= dt_ms
        if self._patrol_timer <= 0:
            angle = random.uniform(0, 2 * math.pi)
            self._patrol_dx = math.cos(angle)
            self._patrol_dy = math.sin(angle)
            self._patrol_timer = random.uniform(3000, 8000)

        nx = self.x + self._patrol_dx * 20 * dt_s
        ny = self.y + self._patrol_dy * 20 * dt_s
        gx, gy = world_to_grid(nx, ny)
        if (0 <= gx < config.GRID_WIDTH and 0 <= gy < config.GRID_HEIGHT
                and biomes[gy, gx] in water_biomes):
            self.x = nx
            self.y = ny

        if self._attack_cooldown > 0:
            return

        for creature in all_creatures:
            if not creature.alive:
                continue
            if creature.species_name in ("mosasaur", "velociraptor", "kronosaur"):
                continue
            dx = creature.x - self.x
            dy = creature.y - self.y
            dist = math.sqrt(dx * dx + dy * dy)

            if dist < self.ambush_range:
                gx, gy = world_to_grid(creature.x, creature.y)
                if biomes[gy, gx] in water_biomes:
                    if random.random() < self.attack_chance:
                        self._attack_cooldown = self.attack_cooldown_ms
                        if random.random() < self.kill_chance:
                            creature.alive = False
                            creature.pending_corpse = True
                            self.hunger = min(1.0, self.hunger + 0.6)
                            self.kill_count += 1
                            apex_str = " [APEX]" if self.is_apex else ""
                            print(f"  Mosasaur{apex_str} strike! "
                                  f"Kill #{self.kill_count}. Swimmer taken.")
                        else:
                            creature.is_wounded = True
                            creature.bleed_rate = config.BLEED_RATE * 2
                            creature.state = "fleeing"
                            creature.flee_from_x = self.x
                            creature.flee_from_y = self.y
                            print(f"  Mosasaur strike! Prey wounded, escaping.")
                        break

    def draw(self, screen, cam_x, cam_y, zoom):
        screen_x = int((self.x - cam_x) * zoom)
        screen_y = int((self.y - cam_y) * zoom)

        if (-20 < screen_x < config.WINDOW_WIDTH + 20 and
                -20 < screen_y < config.WINDOW_HEIGHT + 20):

            radius = max(3, int((10 if self.is_apex else 8) * zoom))

            if self.is_apex:
                core_color  = (10, 40, 80)
                inner_color = (20, 70, 120)
            else:
                core_color  = (20, 80, 100)
                inner_color = (40, 120, 140)

            pygame.draw.circle(screen, core_color,
                               (screen_x, screen_y), radius)
            pygame.draw.circle(screen, inner_color,
                               (screen_x, screen_y), radius - 1)

            if self.is_apex:
                pygame.draw.circle(screen, (255, 215, 0),
                                   (screen_x, screen_y), radius, 2)
                pygame.draw.circle(screen, (200, 150, 0),
                                   (screen_x, screen_y), radius + 3, 1)
                pygame.draw.circle(screen, (100, 150, 255),
                                   (screen_x, screen_y), radius + 5, 1)