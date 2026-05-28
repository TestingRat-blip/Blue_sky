import pygame
import random
import math
import config
from world.plant_grid import world_to_grid

class Abomination:
    def __init__(self, world_x, world_y):
        self.x = float(world_x)
        self.y = float(world_y)
        self.alive = True
        self.health = config.ABOMINATION_HEALTH
        self.max_health = config.ABOMINATION_HEALTH
        self.species_name = "abomination"
        self.is_apex = False        # immune to normal raptor flee logic
        self.is_wounded = False
        self.state = "hunting"      # hunting or dormant
        self.kill_count = 0
        self._attack_cooldown = 0.0
        self._wander_timer = 0.0
        self._wander_dx = 1.0
        self._wander_dy = 0.0
        self._pulse_timer = 0.0
        self._target = None
        self._trample_timer = 0.0
        self._first_raptor_kill_logged = False

    def update(self, dt_ms, biomes, plant_density, all_creatures, proto_count):
        if not self.alive:
            return

        dt_s = dt_ms / 1000.0
        self._pulse_timer += dt_ms
        self._trample_timer += dt_ms

        # Passive regen
        self.health = min(self.max_health,
                          self.health + config.ABOMINATION_REGEN_RATE * dt_ms)

        # Cooldowns
        if self._attack_cooldown > 0:
            self._attack_cooldown -= dt_ms

        # Dormancy check
        if proto_count < config.ABOMINATION_DORMANT_THRESHOLD:
            if self.state == "hunting":
                self.state = "dormant"
                print(f"  Abomination goes dormant. Proto population low.")
        else:
            if self.state == "dormant":
                self.state = "hunting"
                print(f"  Abomination reactivates. The herd has grown again.")

        if self.state == "dormant":
            self._wander(dt_s, biomes)
            return

        # Find target — nearest non-immune creature cluster
        self._target = self._find_target(all_creatures)

        if self._target is not None:
            self._pursue(dt_s)
        else:
            self._wander(dt_s, biomes)

        # Trample plants every 500ms
        if self._trample_timer > 500:
            self._trample_timer = 0
            self._trample_plants(plant_density)

        # Attack
        if self._attack_cooldown <= 0:
            self._attack_nearby(all_creatures)

        self.x = max(0, min(self.x, config.WORLD_WIDTH  - 1))
        self.y = max(0, min(self.y, config.WORLD_HEIGHT - 1))

    def _find_target(self, all_creatures):
        best = None
        best_dist = config.ABOMINATION_VISION_RANGE

        for creature in all_creatures:
            if not creature.alive:
                continue
            if creature.species_name in ("abomination", "kronosaur", "mosasaur"):
                continue
            # Immune: apex raptors
            if creature.species_name == "velociraptor" and creature.is_apex:
                continue
            dx = creature.x - self.x
            dy = creature.y - self.y
            dist = math.sqrt(dx * dx + dy * dy)
            if dist < best_dist:
                best_dist = dist
                best = creature
        return best

    def _pursue(self, dt_s):
        if self._target is None:
            return
        dx = self._target.x - self.x
        dy = self._target.y - self.y
        dist = math.sqrt(dx * dx + dy * dy)
        if dist > 0:
            speed = config.ABOMINATION_SPEED
            self.x += (dx / dist) * speed * dt_s
            self.y += (dy / dist) * speed * dt_s

    def _wander(self, dt_s, biomes):
        self._wander_timer -= dt_s * 1000
        if self._wander_timer <= 0:
            angle = random.uniform(0, 2 * math.pi)
            self._wander_dx = math.cos(angle)
            self._wander_dy = math.sin(angle)
            self._wander_timer = random.uniform(3000, 8000)

        nx = self.x + self._wander_dx * config.ABOMINATION_SPEED * 0.5 * dt_s
        ny = self.y + self._wander_dy * config.ABOMINATION_SPEED * 0.5 * dt_s
        gx, gy = world_to_grid(nx, ny)
        # Avoid deep water
        if (0 <= gx < config.GRID_WIDTH and 0 <= gy < config.GRID_HEIGHT
                and biomes[gy, gx] != "riverbank"):
            self.x = nx
            self.y = ny

    def _trample_plants(self, plant_density):
        gx, gy = world_to_grid(self.x, self.y)
        r = config.ABOMINATION_TRAMPLE_RADIUS
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                nx, ny = gx + dx, gy + dy
                if 0 <= nx < config.GRID_WIDTH and 0 <= ny < config.GRID_HEIGHT:
                    plant_density[ny, nx] = max(
                        0.0,
                        plant_density[ny, nx] - config.ABOMINATION_TRAMPLE_AMOUNT
                    )

    def _attack_nearby(self, all_creatures):
        for creature in all_creatures:
            if not creature.alive:
                continue
            if creature.species_name in ("abomination", "kronosaur", "mosasaur"):
                continue
            if creature.species_name == "velociraptor" and creature.is_apex:
                continue

            dx = creature.x - self.x
            dy = creature.y - self.y
            dist = math.sqrt(dx * dx + dy * dy)

            if dist < config.ABOMINATION_ATTACK_RANGE:
                self._attack_cooldown = config.ABOMINATION_ATTACK_COOLDOWN

                if creature.species_name == "protoceratops":
                    kill_chance = config.ABOMINATION_PROTO_KILL_CHANCE
                elif creature.is_apex:
                    kill_chance = config.ABOMINATION_APEX_RAPTOR_KILL_CHANCE
                else:
                    kill_chance = config.ABOMINATION_RAPTOR_KILL_CHANCE

                if random.random() < kill_chance:
                    creature.alive = False
                    creature.pending_corpse = True
                    self.kill_count += 1

                    if creature.species_name == "velociraptor":
                        if not self._first_raptor_kill_logged:
                            self._first_raptor_kill_logged = True
                            print(f"  *** ABOMINATION claimed its first raptor! "
                                  f"Kill #{self.kill_count} ***")
                        else:
                            print(f"  Abomination kill #{self.kill_count} — raptor fallen.")
                    else:
                        print(f"  Abomination kill #{self.kill_count}.")
                else:
                    creature.is_wounded = True
                    creature.bleed_rate = config.BLEED_RATE * 2
                    creature.state = "fleeing"
                    creature.flee_from_x = self.x
                    creature.flee_from_y = self.y
                break

    def draw(self, screen, cam_x, cam_y, zoom):
        screen_x = int((self.x - cam_x) * zoom)
        screen_y = int((self.y - cam_y) * zoom)

        if (-40 < screen_x < config.WINDOW_WIDTH + 40 and
                -40 < screen_y < config.WINDOW_HEIGHT + 40):

            pulse = math.sin(self._pulse_timer / 250) * 2
            radius = max(8, int((16 + pulse) * zoom))

            is_dormant = self.state == "dormant"

            # Core color
            if is_dormant:
                core = (40, 50, 40)
                inner = (60, 70, 60)
            else:
                core = (20, 40, 10)
                inner = (40, 80, 20)

            pygame.draw.circle(screen, core,  (screen_x, screen_y), radius)
            pygame.draw.circle(screen, inner, (screen_x, screen_y), radius - 2)

            # Ring
            if is_dormant:
                pygame.draw.circle(screen, (100, 120, 100),
                                   (screen_x, screen_y), radius, 2)
            else:
                pulse_val = abs(math.sin(self._pulse_timer / 300))
                ring_color = (
                    int(200 * pulse_val),
                    int(255 * pulse_val),
                    int(50 * pulse_val)
                )
                pygame.draw.circle(screen, ring_color,
                                   (screen_x, screen_y), radius, 2)
                pygame.draw.circle(screen, (80, 120, 20),
                                   (screen_x, screen_y), radius + 4, 1)
                pygame.draw.circle(screen, (40, 80, 10),
                                   (screen_x, screen_y), radius + 8, 1)

            # Health bar
            bar_w = radius * 3
            bar_x = screen_x - radius - radius // 2
            bar_y = screen_y - radius - 8
            pygame.draw.rect(screen, (60, 0, 0),   (bar_x, bar_y, bar_w, 4))
            pygame.draw.rect(screen, (50, 200, 50),
                             (bar_x, bar_y,
                              int(bar_w * (self.health / self.max_health)), 4))