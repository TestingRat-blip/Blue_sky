import pygame
import random
import math
import config
from world.plant_grid import world_to_grid

# God mode actions
ACTIONS = [
    "food_drop",
    "smite",
    "spawn_proto",
    "spawn_raptor",
    "weather_rain",
    "weather_drought",
    "weather_storm",
    "weather_clear",
]

ACTION_LABELS = {
    "food_drop":      "Food Drop",
    "smite":          "Smite",
    "spawn_proto":    "Spawn Proto",
    "spawn_raptor":   "Spawn Raptor",
    "weather_rain":   "Rain",
    "weather_drought":"Drought",
    "weather_storm":  "Storm",
    "weather_clear":  "Clear Sky",
}

ACTION_COLORS = {
    "food_drop":      (80,  200, 80),
    "smite":          (220, 50,  50),
    "spawn_proto":    (210, 175, 120),
    "spawn_raptor":   (200, 80,  80),
    "weather_rain":   (100, 160, 220),
    "weather_drought":(200, 140, 40),
    "weather_storm":  (100, 80,  180),
    "weather_clear":  (200, 220, 255),
}

class GodMode:
    def __init__(self):
        self.active          = False
        self.menu_open       = False
        self.menu_x          = 0
        self.menu_y          = 0
        self.selected_action = None
        self.font            = None
        self._effect_rings   = []  # visual rings: (x, y, radius, max_r, color)

    def init_font(self):
        self.font = pygame.font.SysFont("monospace", 11)

    def toggle(self):
        self.active    = not self.active
        self.menu_open = False
        print(f"  God Mode: {'ON' if self.active else 'OFF'}")

    def handle_click(self, screen_x, screen_y, button,
                     cam_x, cam_y, zoom,
                     creatures, raptors, biomes,
                     plant_density, plant_nutrients, weather):
        """
        Handle mouse click in god mode.
        button 1 = left (open menu / execute)
        button 3 = right (close menu)
        """
        if not self.active:
            return

        if button == 3:
            self.menu_open = False
            return

        if button == 1:
            if self.menu_open:
                # Check if click hit a menu item
                action = self._get_menu_action(screen_x, screen_y)
                if action:
                    self.selected_action = action
                    # Execute at menu world position
                    wx = int((self.menu_x + cam_x) / zoom) if zoom else self.menu_x
                    wy = int((self.menu_y + cam_y) / zoom) if zoom else self.menu_y
                    wx = int(self.menu_x / zoom + cam_x)
                    wy = int(self.menu_y / zoom + cam_y)
                    self._execute(action, wx, wy, creatures, raptors,
                                  biomes, plant_density, plant_nutrients,
                                  weather)
                self.menu_open = False
            else:
                # Open menu at click position
                self.menu_open = True
                self.menu_x    = screen_x
                self.menu_y    = screen_y

    def _get_menu_action(self, mx, my):
        """Return action string if click hit a menu item."""
        cx, cy   = self.menu_x, self.menu_y
        n        = len(ACTIONS)
        radius   = 70
        for i, action in enumerate(ACTIONS):
            angle = (i / n) * 2 * math.pi - math.pi / 2
            bx    = cx + int(math.cos(angle) * radius)
            by    = cy + int(math.sin(angle) * radius)
            if math.sqrt((mx - bx) ** 2 + (my - by) ** 2) < 22:
                return action
        return None

    def _execute(self, action, wx, wy, creatures, raptors,
                 biomes, plant_density, plant_nutrients, weather):
        from entities.protoceratops import Protoceratops
        from entities.velociraptor  import Velociraptor

        gx, gy = world_to_grid(wx, wy)

        if action == "food_drop":
            r = 15
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    ny, nx = gy + dy, gx + dx
                    if (0 <= nx < config.GRID_WIDTH and
                            0 <= ny < config.GRID_HEIGHT):
                        plant_density[ny, nx]   = min(1.0,
                            plant_density[ny, nx] + 0.5)
                        plant_nutrients[ny, nx] = min(1.0,
                            plant_nutrients[ny, nx] + 0.3)
            self._add_ring(wx, wy, 200, (80, 200, 80))
            print(f"  [GOD] Food drop at ({wx}, {wy})")

        elif action == "smite":
            smite_r = 150
            killed  = 0
            for c in creatures:
                dx = c.x - wx
                dy = c.y - wy
                if math.sqrt(dx*dx + dy*dy) < smite_r:
                    c.alive         = False
                    c.pending_corpse = True
                    killed += 1
            for r in raptors:
                dx = r.x - wx
                dy = r.y - wy
                if math.sqrt(dx*dx + dy*dy) < smite_r:
                    r.alive         = False
                    r.pending_corpse = True
                    killed += 1
            self._add_ring(wx, wy, smite_r, (220, 50, 50))
            print(f"  [GOD] Smite at ({wx}, {wy}) — {killed} casualties")

        elif action == "spawn_proto":
            from entities.protoceratops import Protoceratops
            p = Protoceratops(wx, wy)
            p.lineage_id = random.randint(0, 27)
            creatures.append(p)
            self._add_ring(wx, wy, 60, (210, 175, 120))
            print(f"  [GOD] Spawned Protoceratops at ({wx}, {wy})")

        elif action == "spawn_raptor":
            from entities.velociraptor import Velociraptor
            r = Velociraptor(wx, wy)
            r.home_x = float(wx)
            r.home_y = float(wy)
            raptors.append(r)
            self._add_ring(wx, wy, 60, (200, 80, 80))
            print(f"  [GOD] Spawned Raptor at ({wx}, {wy})")

        elif action == "weather_rain":
            weather.current_weather  = "rain"
            weather._weather_timer   = 2.0
            weather._spawn_particles()
            print(f"  [GOD] Weather forced: RAIN")

        elif action == "weather_drought":
            weather.current_weather  = "drought"
            weather._weather_timer   = 4.0
            weather.particles        = []
            print(f"  [GOD] Weather forced: DROUGHT")

        elif action == "weather_storm":
            weather.current_weather  = "storm"
            weather._weather_timer   = 1.0
            weather._spawn_particles()
            print(f"  [GOD] Weather forced: STORM")

        elif action == "weather_clear":
            weather.current_weather  = "clear"
            weather._weather_timer   = 0
            weather.particles        = []
            print(f"  [GOD] Weather cleared")

    def _add_ring(self, wx, wy, max_r, color):
        self._effect_rings.append({
            "wx": wx, "wy": wy,
            "r": 0, "max_r": max_r,
            "color": color, "alpha": 255
        })

    def update(self, dt_ms):
        new_rings = []
        for ring in self._effect_rings:
            ring["r"]     += dt_ms * 0.3
            ring["alpha"]  = max(0, int(255 * (1 - ring["r"] / ring["max_r"])))
            if ring["r"] < ring["max_r"]:
                new_rings.append(ring)
        self._effect_rings = new_rings

    def draw(self, screen, cam_x, cam_y, zoom, font):
        if not self.active:
            return

        # Effect rings
        for ring in self._effect_rings:
            sx = int((ring["wx"] - cam_x) * zoom)
            sy = int((ring["wy"] - cam_y) * zoom)
            sr = int(ring["r"]   * zoom)
            if sr > 0:
                color = ring["color"]
                pygame.draw.circle(screen, color, (sx, sy), sr, 2)

        # Radial menu
        if self.menu_open:
            self._draw_menu(screen, font)

        # God mode cursor indicator
        mx, my = pygame.mouse.get_pos()
        pygame.draw.circle(screen, (255, 215, 0), (mx, my), 6, 2)

    def _draw_menu(self, screen, font):
        cx, cy = self.menu_x, self.menu_y
        n      = len(ACTIONS)
        radius = 70

        # Dark background circle
        bg = pygame.Surface((200, 200), pygame.SRCALPHA)
        pygame.draw.circle(bg, (0, 0, 0, 160), (100, 100), 80)
        screen.blit(bg, (cx - 100, cy - 100))

        mx, my = pygame.mouse.get_pos()

        for i, action in enumerate(ACTIONS):
            angle = (i / n) * 2 * math.pi - math.pi / 2
            bx    = cx + int(math.cos(angle) * radius)
            by    = cy + int(math.sin(angle) * radius)

            dist  = math.sqrt((mx - bx) ** 2 + (my - by) ** 2)
            color = ACTION_COLORS[action]
            r     = 22 if dist < 22 else 18

            pygame.draw.circle(screen, (0, 0, 0), (bx, by), r + 2)
            pygame.draw.circle(screen, color,     (bx, by), r)

            label = font.render(ACTION_LABELS[action], True, (220, 220, 220))
            lx    = bx - label.get_width()  // 2
            ly    = by + r + 2
            screen.blit(label, (lx, ly))