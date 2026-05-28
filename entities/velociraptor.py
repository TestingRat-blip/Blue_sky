import pygame
import random
import math
import config
from world.plant_grid import world_to_grid
from entities.base_creature import BaseCreature
from systems.genetics import inherit_genome

class Velociraptor(BaseCreature):

    def __init__(self, world_x, world_y, genome=None):
        super().__init__(world_x, world_y, genome)
        self.hunger = 1.0
        self.thirst = 1.0
        self.health = 1.0
        self.energy = 1.0
        self._water_target_x = None
        self._water_target_y = None
        self._hunt_target    = None
        self._feed_target    = None
        self._attack_cooldown = 0.0
        self._feed_cooldown   = 0.0
        self._drinking        = False
        self._breed_cooldown  = 0.0
        self._breed_target    = None
        self.home_x      = float(world_x)
        self.home_y      = float(world_y)
        self.kill_count  = 0
        self._apex_max_age = None
        self.state = "hunting"

    @property
    def base_speed(self):
        return 75.0 * (config.APEX_RAPTOR_SPEED_MULT if self.is_apex else 1.0)

    @property
    def base_hunger_rate(self): return 0.000006
    @property
    def base_thirst_rate(self): return 0.000002
    @property
    def base_energy_rate(self): return 0.000004

    @property
    def max_age(self):
        return self._apex_max_age if self._apex_max_age is not None else 20.0

    @property
    def sprite_color(self):     return (160, 60, 60)
    @property
    def sprite_size(self):      return 5
    @property
    def eat_amount(self):       return 0.1
    @property
    def species_name(self):     return "velociraptor"

    def _check_apex_trigger(self):
        if self.is_apex:
            return
        if (self.kill_count >= config.APEX_RAPTOR_KILL_THRESHOLD and
                self.age <= config.APEX_RAPTOR_AGE_LIMIT):
            self.is_apex       = True
            self._apex_max_age = self.age + config.APEX_RAPTOR_LIFESPAN_BONUS
            self.genome["speed"]        = min(2.0, self.genome["speed"]        * 1.2)
            self.genome["strength"]     = min(2.0, self.genome["strength"]     * 1.3)
            self.genome["vision_range"] = min(2.0, self.genome["vision_range"] * 1.5)
            self.genome["resilience"]   = min(2.0, self.genome["resilience"]   * 1.2)
            print(f"  *** APEX RAPTOR EMERGED! "
                  f"Kill count: {self.kill_count}, "
                  f"Age: {self.age:.1f}, Gen: {self.generation} ***")

    def _add_kill_lifespan(self):
        if self.is_apex and self._apex_max_age is not None:
            self._apex_max_age += config.APEX_RAPTOR_KILL_LIFESPAN_BONUS

    def _can_breed(self):
        return (
            self.age >= config.RAPTOR_BREED_AGE_MIN and
            self.hunger >= config.RAPTOR_BREED_HUNGER_THRESHOLD and
            self.health >= config.RAPTOR_BREED_HEALTH_THRESHOLD and
            self._breed_cooldown <= 0 and
            self._feed_cooldown  <= 0
        )

    def _breed_offspring_genome(self, other):
        base_genome = inherit_genome(self.genome, other.genome)
        both_apex   = self.is_apex and other.is_apex
        one_apex    = self.is_apex or  other.is_apex
        boost = 0.0
        if both_apex:
            boost = config.APEX_RAPTOR_DOUBLE_GENE_BOOST
        elif one_apex:
            boost = config.APEX_RAPTOR_SINGLE_GENE_BOOST
        if boost > 0:
            for gene in base_genome:
                base_genome[gene] = min(2.0,
                    base_genome[gene] + random.uniform(0, boost))
        return base_genome, both_apex

    def update(self, dt_ms, plant_density, plant_nutrients,
               day_night, biomes, all_creatures, corpses, weather=None):
        if not self.alive:
            return
        self._update_drives(dt_ms, day_night, weather)
        self._update_age(dt_ms)
        self._update_cooldowns_raptor(dt_ms)
        self._check_apex_trigger()
        self._update_state_raptor(all_creatures, corpses)
        self._update_movement_raptor(dt_ms, biomes, all_creatures,
                                     corpses, weather)

        if self.hunger <= 0.0:
            print(f"  Raptor starved. Age: {self.age:.1f} "
                  f"kills: {self.kill_count}")
            self.alive = False
        elif self.thirst <= 0.0:
            print(f"  Raptor died of thirst. Age: {self.age:.1f}")
            self.alive = False
        elif self.age >= self.max_age * self.genome["longevity"]:
            apex_str = " [APEX]" if self.is_apex else ""
            print(f"  Raptor died of old age{apex_str}. "
                  f"Age: {self.age:.1f} kills: {self.kill_count}")
            self.alive = False
        elif self.health <= 0.0:
            print(f"  Raptor died of wounds. Age: {self.age:.1f}")
            self.alive = False

    def _update_cooldowns_raptor(self, dt_ms):
        if self._attack_cooldown > 0:
            self._attack_cooldown -= dt_ms
        if self._feed_cooldown > 0:
            self._feed_cooldown -= dt_ms / (config.DAY_LENGTH_SECONDS * 1000)
        if self._breed_cooldown > 0:
            self._breed_cooldown -= dt_ms / (config.DAY_LENGTH_SECONDS * 1000)

    def _update_state_raptor(self, all_creatures, corpses):
        if self._drinking:
            if self.thirst >= config.RAPTOR_THIRST_STOP:
                self._drinking       = False
                self._water_target_x = None
                self._water_target_y = None
            else:
                self.state = "seeking_water"
                return

        if self.thirst < config.RAPTOR_THIRST_SEEK:
            self._drinking = True
            self.state     = "seeking_water"
            self._hunt_target = None
            return

        if self._feed_cooldown > 0:
            self.state = "resting"
            return

        if self._can_breed():
            mate = self._find_raptor_mate(all_creatures)
            if mate:
                self._breed_target = mate
                self.state         = "seeking_mate"
                return

        if self.hunger < 0.9 and corpses:
            for corpse in corpses:
                if not corpse.alive:
                    continue
                dx   = corpse.x - self.x
                dy   = corpse.y - self.y
                dist = math.sqrt(dx * dx + dy * dy)
                if dist < 400:
                    self.state = "feeding"
                    return

        if self.hunger < 0.85:
            self.state = "hunting"
        else:
            self.state = "wandering"

    def _find_raptor_mate(self, all_creatures):
        best      = None
        best_dist = config.RAPTOR_BREED_DETECTION_RADIUS
        for other in all_creatures:
            if other is self or not other.alive:
                continue
            if other.species_name != "velociraptor":
                continue
            if not isinstance(other, Velociraptor):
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

    def _update_movement_raptor(self, dt_ms, biomes, all_creatures,
                                 corpses, weather=None):
        dt_s  = dt_ms / 1000.0
        speed = self.base_speed * self.genome["speed"]
        if weather is not None:
            speed *= weather.speed_mult

        if self.state == "resting":
            return

        if self.state == "seeking_water":
            self._raptor_seek_water(biomes, speed, dt_s, weather)
            return

        if self.state == "feeding":
            self._do_feed(dt_s, speed, corpses)
            return

        if self.state == "hunting":
            self._do_hunt(dt_ms, dt_s, speed, all_creatures)
            return

        if self.state == "seeking_mate":
            self._do_breed(dt_s, speed, biomes, all_creatures)
            return

        # Wandering with territory pull
        self._wander_timer -= dt_ms
        if self._wander_timer <= 0:
            self._pick_wander_direction()

        dx_home   = self.home_x - self.x
        dy_home   = self.home_y - self.y
        dist_home = math.sqrt(dx_home * dx_home + dy_home * dy_home)

        if dist_home > config.RAPTOR_TERRITORY_RADIUS:
            self.x += (dx_home / dist_home) * speed * dt_s
            self.y += (dy_home / dist_home) * speed * dt_s
        else:
            self.x += self._wander_dx * speed * dt_s
            self.y += self._wander_dy * speed * dt_s

        self.x = max(0, min(self.x, config.WORLD_WIDTH  - 1))
        self.y = max(0, min(self.y, config.WORLD_HEIGHT - 1))

    def _do_breed(self, dt_s, speed, biomes, all_creatures):
        if self._breed_target is None or not self._breed_target.alive:
            self._breed_target = None
            self.state = "wandering"
            return

        dx   = self._breed_target.x - self.x
        dy   = self._breed_target.y - self.y
        dist = math.sqrt(dx * dx + dy * dy)

        if dist < config.TILE_SIZE * 2:
            gx, gy = world_to_grid(self.x, self.y)
            biome  = biomes[gy, gx]
            if biome not in ("riverbank", "river", "pond", "coastal"):
                genome, is_legendary = self._breed_offspring_genome(
                    self._breed_target)
                self.pending_pup       = True
                self._pup_genome       = genome
                self._pup_lineage      = self.lineage_id
                self._pup_generation   = self.generation + 1
                self._pup_is_legendary = is_legendary
                self._breed_cooldown   = config.RAPTOR_BREED_COOLDOWN_DAYS
                self._breed_target._breed_cooldown = config.RAPTOR_BREED_COOLDOWN_DAYS
                self._breed_target = None
                self.state = "wandering"
                if is_legendary:
                    print(f"  *** LEGENDARY RAPTOR PUP BORN! "
                          f"Lineage {self._pup_lineage}, "
                          f"Gen {self._pup_generation} ***")
                else:
                    print(f"  Raptor pup born! "
                          f"Lineage {self._pup_lineage}, "
                          f"Gen {self._pup_generation}")
            else:
                self._pick_wander_direction()
                self.x += self._wander_dx * speed * dt_s * 5
                self.y += self._wander_dy * speed * dt_s * 5
        else:
            self.x += (dx / dist) * speed * dt_s
            self.y += (dy / dist) * speed * dt_s

    def _raptor_seek_water(self, biomes, speed, dt_s, weather=None):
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

    def _do_hunt(self, dt_ms, dt_s, speed, all_creatures):
        if self._hunt_target and (not self._hunt_target.alive or
                self._hunt_target.species_name == "velociraptor"):
            self._hunt_target = None

        if self._hunt_target is None:
            self._hunt_target = self._find_prey(all_creatures)

        if self._hunt_target is None:
            self._wander_timer -= dt_ms
            if self._wander_timer <= 0:
                self._pick_wander_direction()
            self.x += self._wander_dx * speed * dt_s
            self.y += self._wander_dy * speed * dt_s
            return

        dx   = self._hunt_target.x - self.x
        dy   = self._hunt_target.y - self.y
        dist = math.sqrt(dx * dx + dy * dy)

        if dist <= config.RAPTOR_ATTACK_RANGE:
            self._do_attack(self._hunt_target, all_creatures)
        else:
            self.x += (dx / dist) * speed * dt_s
            self.y += (dy / dist) * speed * dt_s

        self.x = max(0, min(self.x, config.WORLD_WIDTH  - 1))
        self.y = max(0, min(self.y, config.WORLD_HEIGHT - 1))

    def _find_prey(self, all_creatures):
        prey_count = sum(1 for c in all_creatures
                         if c.alive and c.species_name not in
                         ("velociraptor", "mosasaur"))
        if prey_count < config.RAPTOR_MIN_PREY_TO_HUNT and self.hunger > 0.2:
            return None

        vision = config.RAPTOR_VISION_RANGE * self.genome["vision_range"]
        if self.is_apex:
            vision *= config.APEX_RAPTOR_VISION_MULT

        best      = None
        best_dist = min(vision, config.RAPTOR_TERRITORY_RADIUS)

        for creature in all_creatures:
            if not creature.alive:
                continue
            if creature.species_name in ("velociraptor", "mosasaur"):
                continue
            if creature.is_apex and not self.is_apex:
                continue
            dx   = creature.x - self.x
            dy   = creature.y - self.y
            dist = math.sqrt(dx * dx + dy * dy)
            priority_dist = dist * (
                1.0 - (0.3 if creature.is_wounded else 0.0))
            if priority_dist < best_dist:
                best_dist = priority_dist
                best      = creature
        return best

    def _do_attack(self, prey, all_creatures=None):
        if self._attack_cooldown > 0:
            return

        self._attack_cooldown = config.RAPTOR_ATTACK_COOLDOWN_MS

        kill_chance  = config.RAPTOR_KILL_CHANCE
        kill_chance *= self.genome["strength"]
        kill_chance /= max(0.5, prey.genome["resilience"])

        if self.is_apex:
            kill_chance += config.APEX_RAPTOR_KILL_CHANCE_BONUS

        if all_creatures:
            for other in all_creatures:
                if other is self or not other.alive:
                    continue
                if other.species_name != "velociraptor":
                    continue
                dx   = other.x - self.x
                dy   = other.y - self.y
                dist = math.sqrt(dx * dx + dy * dy)
                if dist < config.APEX_RAPTOR_PACK_RADIUS:
                    kill_chance += config.APEX_RAPTOR_PACK_BONUS
                    if other.is_apex:
                        kill_chance += config.APEX_RAPTOR_PACK_BONUS

        if prey.is_apex:
            kill_chance *= 0.3

        kill_chance = max(0.05, min(0.95, kill_chance))

        if random.random() < kill_chance:
            prey.alive          = False
            prey.pending_corpse = True
            self.hunger  = min(1.0, self.hunger + 0.6)
            self.health  = min(1.0, self.health + 0.3)
            self.thirst  = min(1.0, self.thirst + 0.1)
            self._feed_cooldown  = config.RAPTOR_FEED_COOLDOWN_DAYS
            self._hunt_target    = None
            self.kill_count     += 1
            self.home_x = self.x
            self.home_y = self.y
            if self.is_apex:
                self._add_kill_lifespan()
            apex_str = " [APEX]" if self.is_apex else ""
            print(f"  Raptor{apex_str} kill #{self.kill_count}! "
                  f"hunger: {self.hunger:.2f}")
        else:
            prey.is_wounded  = True
            prey.bleed_rate  = config.BLEED_RATE * (
                1.0 / max(0.3, prey.genome["resilience"]))
            prey.state       = "fleeing"
            prey.flee_from_x = self.x
            prey.flee_from_y = self.y
            print(f"  Prey wounded! Fleeing.")

    def _do_feed(self, dt_s, speed, corpses):
        best      = None
        best_dist = float("inf")
        for corpse in corpses:
            if not corpse.alive:
                continue
            dx   = corpse.x - self.x
            dy   = corpse.y - self.y
            dist = math.sqrt(dx * dx + dy * dy)
            if dist < best_dist:
                best_dist = dist
                best      = corpse

        if best is None:
            self.state = "hunting"
            return

        if best_dist < config.RAPTOR_ATTACK_RANGE:
            consumed     = best.consume(0.3)
            self.hunger  = min(1.0, self.hunger + consumed * 1.5)
            self.health  = min(1.0, self.health + consumed * 0.3)
            if self.hunger > 0.9:
                self._feed_cooldown = config.RAPTOR_FEED_COOLDOWN_DAYS
                self.state = "wandering"
        else:
            dx   = best.x - self.x
            dy   = best.y - self.y
            dist = math.sqrt(dx * dx + dy * dy)
            if dist > 0:
                self.x += (dx / dist) * speed * dt_s
                self.y += (dy / dist) * speed * dt_s

    def draw(self, screen, cam_x, cam_y, zoom):
        screen_x = int((self.x - cam_x) * zoom)
        screen_y = int((self.y - cam_y) * zoom)

        if (-20 < screen_x < config.WINDOW_WIDTH + 20 and
                -20 < screen_y < config.WINDOW_HEIGHT + 20):

            size_mult = config.APEX_RAPTOR_SIZE_MULT if self.is_apex else (
                0.7 + self.genome["size"] * 0.3)
            radius = max(2, int(self.sprite_size * zoom * size_mult))

            if self.is_apex:
                color = (255, 80, 0) if (
                    self.state == "hunting" and
                    self._hunt_target) else (200, 30, 30)
            elif self.state == "hunting" and self._hunt_target:
                color = (220, 40, 40)
            elif self.state == "seeking_mate":
                color = (200, 100, 200)
            elif self.state == "feeding":
                color = (180, 100, 40)
            elif self.state == "resting":
                color = (100, 40, 40)
            else:
                color = (160, 60, 60)

            if self.generation > 0 and not self.is_apex:
                color = (
                    min(255, color[0] + self.generation * 15),
                    color[1],
                    min(255, color[2] + self.generation * 10)
                )

            pygame.draw.circle(screen, color, (screen_x, screen_y), radius)

            if self.is_apex:
                pygame.draw.circle(screen, (255, 215, 0),
                                   (screen_x, screen_y), radius, 2)
                pygame.draw.circle(screen, (200, 150, 0),
                                   (screen_x, screen_y), radius + 3, 1)
            elif self.generation > 0:
                pygame.draw.circle(screen, (220, 180, 180),
                                   (screen_x, screen_y), radius, 1)

            bar_w = radius * 2
            bar_x = screen_x - radius
            bar_y = screen_y - radius - 5
            pygame.draw.rect(screen, (80, 0, 0),
                             (bar_x, bar_y, bar_w, 3))
            pygame.draw.rect(screen, (220, 80, 0),
                             (bar_x, bar_y, int(bar_w * self.hunger), 3))