import pygame
import random
import math
import config
from world.plant_grid import world_to_grid

class Kronosaur:
    def __init__(self, world_x, world_y):
        self.x = float(world_x)
        self.y = float(world_y)
        self.alive = True
        self.species_name = "kronosaur"
        self._patrol_timer = 0.0
        self._patrol_dx = 1.0
        self._patrol_dy = 0.0
        self._attack_cooldown = 0.0
        self.kill_count = 0
        self._pulse_timer = 0.0
        self.is_apex = True  # always treated as apex for immunity checks

    def update(self, dt_ms, biomes, all_creatures, lake_x, lake_y):
        dt_s = dt_ms / 1000.0
        water_biomes = {"riverbank", "river", "pond"}

        if self._attack_cooldown > 0:
            self._attack_cooldown -= dt_ms

        self._pulse_timer += dt_ms

        # Patrol the lake
        self._patrol_timer -= dt_ms
        if self._patrol_timer <= 0:
            angle = random.uniform(0, 2 * math.pi)
            radius = random.uniform(50, 300)
            target_x = lake_x + math.cos(angle) * radius
            target_y = lake_y + math.sin(angle) * radius
            dx = target_x - self.x
            dy = target_y - self.y
            dist = math.sqrt(dx * dx + dy * dy)
            if dist > 0:
                self._patrol_dx = dx / dist
                self._patrol_dy = dy / dist
            self._patrol_timer = random.uniform(2000, 6000)

        nx = self.x + self._patrol_dx * config.KRONOSAUR_PATROL_SPEED * dt_s
        ny = self.y + self._patrol_dy * config.KRONOSAUR_PATROL_SPEED * dt_s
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
            if creature.species_name in ("kronosaur", "mosasaur"):
                continue
            # Apex raptors are immune
            if creature.species_name == "velociraptor" and creature.is_apex:
                continue

            dx = creature.x - self.x
            dy = creature.y - self.y
            dist = math.sqrt(dx * dx + dy * dy)

            gx, gy = world_to_grid(creature.x, creature.y)
            in_water = biomes[gy, gx] in water_biomes
            near_shore = dist < config.KRONOSAUR_SHORE_REACH

            if dist < config.KRONOSAUR_AMBUSH_RANGE and (in_water or near_shore):
                if random.random() < config.KRONOSAUR_ATTACK_CHANCE:
                    self._attack_cooldown = config.KRONOSAUR_ATTACK_COOLDOWN_MS
                    if random.random() < config.KRONOSAUR_KILL_CHANCE:
                        creature.alive = False
                        creature.pending_corpse = True
                        self.kill_count += 1
                        print(f"  *** KRONOSAUR STRIKE! "
                              f"Kill #{self.kill_count}. "
                              f"{creature.species_name} consumed. ***")
                    else:
                        creature.is_wounded = True
                        creature.bleed_rate = config.BLEED_RATE * 3
                        creature.state = "fleeing"
                        creature.flee_from_x = self.x
                        creature.flee_from_y = self.y
                    break

    def draw(self, screen, cam_x, cam_y, zoom):
        screen_x = int((self.x - cam_x) * zoom)
        screen_y = int((self.y - cam_y) * zoom)

        if (-40 < screen_x < config.WINDOW_WIDTH + 40 and
                -40 < screen_y < config.WINDOW_HEIGHT + 40):

            pulse = math.sin(self._pulse_timer / 300) * 2
            radius = max(6, int((14 + pulse) * zoom))

            pygame.draw.circle(screen, (20, 5, 40),
                               (screen_x, screen_y), radius)
            pygame.draw.circle(screen, (50, 10, 80),
                               (screen_x, screen_y), radius - 2)

            pulse_alpha = abs(math.sin(self._pulse_timer / 400))
            ring_color = (
                int(150 * pulse_alpha),
                int(20  * pulse_alpha),
                int(200 * pulse_alpha)
            )
            pygame.draw.circle(screen, ring_color,
                               (screen_x, screen_y), radius, 2)
            pygame.draw.circle(screen, (80, 0, 120),
                               (screen_x, screen_y), radius + 4, 1)
            pygame.draw.circle(screen, (40, 0, 80),
                               (screen_x, screen_y), radius + 8, 1)

            # Kill count dots
            for i in range(min(self.kill_count, 12)):
                angle = (i / 12) * 2 * math.pi
                dot_x = screen_x + int(math.cos(angle) * (radius + 12))
                dot_y = screen_y + int(math.sin(angle) * (radius + 12))
                pygame.draw.circle(screen, (200, 0, 255),
                                   (dot_x, dot_y), 1)