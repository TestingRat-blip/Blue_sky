import pygame
import math
import time
import config

class Egg:
    def __init__(self, world_x, world_y, genome, lineage_id, generation):
        self.x           = float(world_x)
        self.y           = float(world_y)
        self.genome      = genome
        self.lineage_id  = lineage_id
        self.generation  = generation
        self.alive       = True
        self.incubation_period = config.EGG_INCUBATION_DAYS
        self.age     = 0.0
        self.hatched = False

    def update(self, dt_ms, weather=None):
        if not self.alive:
            return
        self.age += dt_ms / (config.DAY_LENGTH_SECONDS * 1000)

        # Freeze chance during cold weather
        if weather is not None and weather.egg_freeze_chance > 0:
            import random
            if random.random() < weather.egg_freeze_chance * dt_ms:
                self.alive   = False
                self.hatched = False
                print(f"  An egg froze. Lineage {self.lineage_id}.")
                return

        if self.age >= self.incubation_period:
            self.hatched = True
            self.alive   = False

    def draw(self, screen, cam_x, cam_y, zoom):
        if not self.alive:
            return
        screen_x = int((self.x - cam_x) * zoom)
        screen_y = int((self.y - cam_y) * zoom)

        if (-10 < screen_x < config.WINDOW_WIDTH + 10 and
                -10 < screen_y < config.WINDOW_HEIGHT + 10):
            pulse    = math.sin(time.time() * 3 + self.x) * 0.3 + 1.0
            radius   = max(2, int(3 * zoom * pulse))
            progress = self.age / self.incubation_period

            r = int(240 - progress * 40)
            g = int(220 - progress * 60)
            b = int(180 - progress * 80)
            pygame.draw.circle(screen, (r, g, b), (screen_x, screen_y), radius)

            if progress > 0.05:
                end_angle = -math.pi / 2 + (2 * math.pi * progress)
                rect = (screen_x - radius, screen_y - radius,
                        radius * 2, radius * 2)
                pygame.draw.arc(screen, (100, 200, 100),
                                rect, -math.pi / 2, end_angle, 1)