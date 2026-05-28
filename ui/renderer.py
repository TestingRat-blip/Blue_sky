import pygame
import math
import random
import config

class Renderer:
    def __init__(self, screen, font):
        self.screen     = screen
        self.font       = font
        self.small_font = pygame.font.SysFont("monospace", 11)

        self.pop_history = {
            "protoceratops": [],
            "velociraptor":  [],
        }
        self.history_max = 200

    def record_populations(self, creatures, raptors):
        self.pop_history["protoceratops"].append(len(creatures))
        self.pop_history["velociraptor"].append(len(raptors))
        for k in self.pop_history:
            if len(self.pop_history[k]) > self.history_max:
                self.pop_history[k] = self.pop_history[k][-self.history_max:]

    def draw_world(self, world_surface, plant_density, weather,
                   cam_x, cam_y, zoom):
        view_w = int(config.WINDOW_WIDTH  / zoom)
        view_h = int(config.WINDOW_HEIGHT / zoom)

        visible = world_surface.subsurface(
            pygame.Rect(
                max(0, cam_x),
                max(0, cam_y),
                min(view_w, config.WORLD_WIDTH  - cam_x),
                min(view_h, config.WORLD_HEIGHT - cam_y)
            )
        )
        scaled = pygame.transform.scale(
            visible, (config.WINDOW_WIDTH, config.WINDOW_HEIGHT))

        # Night overlay
        light = weather.light_level
        if light < 0.85:
            darkness = int((1.0 - light) * 160)
            night    = pygame.Surface(
                (config.WINDOW_WIDTH, config.WINDOW_HEIGHT), pygame.SRCALPHA)
            night.fill((0, 0, 30, darkness))
            scaled.blit(night, (0, 0))

        self.screen.blit(scaled, (0, 0))
        self._draw_plant_overlay(plant_density, cam_x, cam_y, zoom)

    def _draw_plant_overlay(self, plant_density, cam_x, cam_y, zoom):
        ts       = config.TILE_SIZE
        start_gx = int(cam_x // ts)
        start_gy = int(cam_y // ts)
        end_gx   = min(config.GRID_WIDTH,
                       start_gx + int(config.WINDOW_WIDTH  / (ts * zoom)) + 2)
        end_gy   = min(config.GRID_HEIGHT,
                       start_gy + int(config.WINDOW_HEIGHT / (ts * zoom)) + 2)

        overlay = pygame.Surface(
            (config.WINDOW_WIDTH, config.WINDOW_HEIGHT), pygame.SRCALPHA)

        for gy in range(start_gy, end_gy):
            for gx in range(start_gx, end_gx):
                density = plant_density[gy, gx]
                if density < 0.1:
                    alpha = int((0.1 - density) * 400)
                    alpha = min(80, alpha)
                    color = (200, 180, 80, alpha)
                elif density > 0.7:
                    alpha = int((density - 0.7) * 200)
                    alpha = min(60, alpha)
                    color = (20, 100, 20, alpha)
                else:
                    continue
                sx = int((gx * ts - cam_x) * zoom)
                sy = int((gy * ts - cam_y) * zoom)
                sw = max(1, int(ts * zoom))
                overlay.fill(color, (sx, sy, sw, sw))

        self.screen.blit(overlay, (0, 0))

    def draw_weather(self, weather):
        w = weather.current_weather

        # Season tint
        tint        = weather.season_tint
        season_surf = pygame.Surface(
            (config.WINDOW_WIDTH, config.WINDOW_HEIGHT), pygame.SRCALPHA)
        season_surf.fill(tint)
        self.screen.blit(season_surf, (0, 0))

        # Weather overlays
        if w == "drought":
            overlay = pygame.Surface(
                (config.WINDOW_WIDTH, config.WINDOW_HEIGHT), pygame.SRCALPHA)
            overlay.fill((60, 40, 0, 40))
            self.screen.blit(overlay, (0, 0))
        elif w == "heatwave":
            overlay = pygame.Surface(
                (config.WINDOW_WIDTH, config.WINDOW_HEIGHT), pygame.SRCALPHA)
            overlay.fill((80, 30, 0, 35))
            self.screen.blit(overlay, (0, 0))
        elif w == "blizzard":
            overlay = pygame.Surface(
                (config.WINDOW_WIDTH, config.WINDOW_HEIGHT), pygame.SRCALPHA)
            overlay.fill((200, 220, 255, 50))
            self.screen.blit(overlay, (0, 0))
        elif w == "frost":
            overlay = pygame.Surface(
                (config.WINDOW_WIDTH, config.WINDOW_HEIGHT), pygame.SRCALPHA)
            overlay.fill((180, 200, 255, 25))
            self.screen.blit(overlay, (0, 0))
        elif w == "storm":
            overlay = pygame.Surface(
                (config.WINDOW_WIDTH, config.WINDOW_HEIGHT), pygame.SRCALPHA)
            overlay.fill((20, 20, 40, 60))
            self.screen.blit(overlay, (0, 0))
            if random.random() < config.WEATHER_LIGHTNING_CHANCE:
                flash = pygame.Surface(
                    (config.WINDOW_WIDTH, config.WINDOW_HEIGHT), pygame.SRCALPHA)
                flash.fill((255, 255, 200, 80))
                self.screen.blit(flash, (0, 0))

        # Particles
        for p in weather.particles:
            px = int(p["x"])
            py = int(p["y"])
            if p["type"] == "rain":
                pygame.draw.line(self.screen, (120, 160, 220),
                                 (px, py),
                                 (px + int(p["vx"]), py + 6), 1)
            elif p["type"] == "snow":
                pygame.draw.circle(self.screen, (220, 230, 255),
                                   (px, py), 2)

    def draw_hud(self, weather, creatures, raptors, eggs, corpses):
        bar = pygame.Surface((config.WINDOW_WIDTH, 28), pygame.SRCALPHA)
        bar.fill((0, 0, 0, 160))
        self.screen.blit(bar, (0, 0))

        status = (
            f"{weather.status_string()}  |  "
            f"Proto: {len(creatures)}  |  "
            f"Raptors: {len(raptors)}  |  "
            f"Eggs: {len(eggs)}  |  "
            f"Corpses: {len(corpses)}"
        )
        text = self.font.render(status, True, (220, 220, 180))
        self.screen.blit(text, (8, 6))

    def draw_side_panel(self, weather, creatures, raptors, eggs,
                         corpses, oviraptors=None):
        panel_w = 220
        panel_x = config.WINDOW_WIDTH - panel_w
        panel_h = config.WINDOW_HEIGHT

        panel = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        panel.fill((0, 0, 0, 180))
        self.screen.blit(panel, (panel_x, 0))
        pygame.draw.line(self.screen, (60, 80, 60),
                         (panel_x, 0), (panel_x, panel_h), 1)

        y  = 36
        sc = weather.season_color

        self._panel_header("BLUE_SKY", panel_x, y, color=sc)
        y += 22
        self._panel_text(weather.status_string(), panel_x, y, (180, 220, 160))
        y += 18

        # Weather indicator
        if weather.current_weather != "clear":
            wc = {
                "rain":      (100, 160, 220),
                "storm":     (80,  80,  160),
                "drought":   (200, 140,  40),
                "heatwave":  (220,  80,  20),
                "frost":     (180, 200, 255),
                "blizzard":  (220, 230, 255),
            }.get(weather.current_weather, (180, 180, 180))
            self._panel_text(
                f"Weather: {weather.current_weather.capitalize()}",
                panel_x, y, wc)
            y += 16
            self._panel_text(
                f"Duration: {weather._weather_timer:.1f} days left",
                panel_x, y, (140, 140, 140))
            y += 16

        y = self._panel_divider(panel_x, panel_w, y)

        # Season effects
        self._panel_header("SEASON EFFECTS", panel_x, y)
        y += 22
        self._panel_text(
            f"Growth   {weather.plant_growth_mult:.1f}x",
            panel_x, y,
            (100, 200, 80) if weather.plant_growth_mult >= 1.0
            else (200, 100, 80))
        y += 16
        self._panel_text(
            f"Hunger   {weather.hunger_mult:.1f}x",
            panel_x, y,
            (200, 100, 80) if weather.hunger_mult > 1.0
            else (100, 200, 80))
        y += 16
        self._panel_text(
            f"Thirst   {weather.thirst_mult:.1f}x",
            panel_x, y,
            (200, 100, 80) if weather.thirst_mult > 1.0
            else (100, 200, 80))
        y += 16
        self._panel_text(
            f"Speed    {weather.speed_mult:.1f}x",
            panel_x, y,
            (200, 100, 80) if weather.speed_mult < 1.0
            else (100, 200, 80))
        y += 20

        y = self._panel_divider(panel_x, panel_w, y)

        # Populations
        self._panel_header("POPULATIONS", panel_x, y)
        y += 22
        self._panel_text(
            f"Protoceratops  {len(creatures)}",
            panel_x, y, (210, 175, 120))
        y += 16
        self._panel_text(
            f"Velociraptors  {len(raptors)}",
            panel_x, y, (200, 80, 80))
        y += 16
        if oviraptors is not None:
            self._panel_text(
                f"Oviraptors     {len(oviraptors)}",
                panel_x, y, (200, 120, 40))
            y += 16
        self._panel_text(
            f"Eggs           {len(eggs)}",
            panel_x, y, (240, 230, 180))
        y += 16
        self._panel_text(
            f"Corpses        {len(corpses)}",
            panel_x, y, (120, 80, 60))
        y += 20

        y = self._panel_divider(panel_x, panel_w, y)

        # Population graph
        self._panel_header("POPULATION GRAPH", panel_x, y)
        y += 22
        self._draw_pop_graph(panel_x + 8, y, panel_w - 16, 80)
        y += 90

        y = self._panel_divider(panel_x, panel_w, y)

        # World info
        self._panel_header("WORLD", panel_x, y)
        y += 22
        self._panel_text(
            f"Sim Day        {weather.sim_day}",
            panel_x, y, (160, 180, 200))
        y += 16
        light_pct = int(weather.light_level * 100)
        self._panel_text(
            f"Light          {light_pct}%",
            panel_x, y, (220, 220, 160))
        y += 20

        y = self._panel_divider(panel_x, panel_w, y)
        self._panel_header("EVENTS", panel_x, y)
        y += 22
        self._panel_text("[ fossil record active ]", panel_x, y, (80, 160, 80))
        y += 16
        self._panel_text("[ G ] god mode",           panel_x, y, (160, 140, 80))
        y += 16
        self._panel_text("[ click ] inspect",        panel_x, y, (80, 120, 160))
        y += 16
        self._panel_text("[ 1234 ] speed  [ space ] pause",
                         panel_x, y, (120, 120, 120))

    def draw_inspector(self, selected, screen):
        """Draw creature inspector in side panel."""
        if selected is None:
            return

        panel_w = 220
        panel_x = config.WINDOW_WIDTH - panel_w
        y       = 0

        # Full panel background
        panel = pygame.Surface((panel_w, config.WINDOW_HEIGHT), pygame.SRCALPHA)
        panel.fill((0, 0, 0, 200))
        screen.blit(panel, (panel_x, 0))
        pygame.draw.line(screen, (100, 180, 100),
                         (panel_x, 0), (panel_x, config.WINDOW_HEIGHT), 1)

        y = 36

        species_colors = {
            "protoceratops": (210, 175, 120),
            "velociraptor":  (200, 80,  80),
            "oviraptor":     (200, 120, 40),
            "mosasaur":      (40,  120, 140),
            "kronosaur":     (150, 20,  200),
            "abomination":   (60,  150, 40),
        }
        color = species_colors.get(selected.species_name, (180, 180, 180))

        self._panel_header(
            f"[ {selected.species_name.upper()} ]", panel_x, y, color)
        y += 22

        apex_str = "  ★ APEX" if selected.is_apex else ""
        self._panel_text(
            f"Lineage {selected.lineage_id} "
            f"Gen {selected.generation}{apex_str}",
            panel_x, y, (180, 180, 180))
        y += 18
        y = self._panel_divider(panel_x, panel_w, y)

        # Vitals
        self._panel_header("VITALS", panel_x, y)
        y += 20
        self._draw_stat_bar(screen, panel_x + 8, y, 180,
                            "Health", selected.health,  (0,   200, 80))
        y += 14
        self._draw_stat_bar(screen, panel_x + 8, y, 180,
                            "Hunger", selected.hunger,  (200, 160, 40))
        y += 14
        self._draw_stat_bar(screen, panel_x + 8, y, 180,
                            "Thirst", selected.thirst,  (80,  160, 220))
        y += 14
        self._draw_stat_bar(screen, panel_x + 8, y, 180,
                            "Energy", selected.energy,  (160, 100, 220))
        y += 18

        y = self._panel_divider(panel_x, panel_w, y)

        # Stats
        self._panel_header("STATS", panel_x, y)
        y += 20
        self._panel_text(f"Age       {selected.age:.1f} days",
                         panel_x, y, (180, 180, 180))
        y += 14
        self._panel_text(f"State     {selected.state}",
                         panel_x, y, (180, 180, 180))
        y += 14
        wounded_color = (220, 80, 80) if selected.is_wounded else (100, 180, 100)
        self._panel_text(
            f"Wounded   {'Yes' if selected.is_wounded else 'No'}",
            panel_x, y, wounded_color)
        y += 14

        if hasattr(selected, 'kill_count'):
            label = ("Eggs Stolen"
                     if selected.species_name == "oviraptor"
                     else "Kills      ")
            self._panel_text(f"{label} {selected.kill_count}",
                             panel_x, y, (180, 180, 180))
            y += 14

        y += 4
        y = self._panel_divider(panel_x, panel_w, y)

        # Genome
        self._panel_header("GENOME", panel_x, y)
        y += 20
        if hasattr(selected, 'genome'):
            for gene, val in selected.genome.items():
                if val > 1.15:
                    bar_color = (100, 220, 100)
                elif val < 0.85:
                    bar_color = (220, 100, 100)
                else:
                    bar_color = (160, 160, 160)
                self._panel_text(
                    f"{gene[:10]:<10} {val:.2f}",
                    panel_x, y, bar_color)
                y += 12

        y += 4
        y = self._panel_divider(panel_x, panel_w, y)
        self._panel_text("[ click empty space to close ]",
                         panel_x, y, (80, 100, 80))

    def _draw_stat_bar(self, screen, x, y, w, label, value, color):
        label_surf = self.small_font.render(f"{label:<6}", True, (160, 160, 160))
        screen.blit(label_surf, (x, y))
        bar_x = x + 50
        bar_w = w - 50
        pygame.draw.rect(screen, (40, 40, 40),
                         (bar_x, y + 2, bar_w, 8))
        pygame.draw.rect(screen, color,
                         (bar_x, y + 2,
                          int(bar_w * max(0, min(1, value))), 8))
        val_surf = self.small_font.render(f"{value:.2f}", True, (140, 140, 140))
        screen.blit(val_surf, (bar_x + bar_w + 4, y))

    def draw_selected_ring(self, screen, selected, cam_x, cam_y, zoom):
        """Draw white ring around selected creature."""
        if selected is None or not selected.alive:
            return
        sx = int((selected.x - cam_x) * zoom)
        sy = int((selected.y - cam_y) * zoom)
        r  = max(6, int(getattr(selected, 'sprite_size', 5) * zoom * 1.8))
        pygame.draw.circle(screen, (255, 255, 255), (sx, sy), r, 2)
        pygame.draw.circle(screen, (200, 200, 255), (sx, sy), r + 3, 1)

    def draw_god_mode_hud(self, screen, god_mode, font):
        """Draw god mode indicator."""
        if god_mode.active:
            gm_text = font.render("[ GOD MODE ]", True, (255, 215, 0))
            screen.blit(gm_text, (config.WINDOW_WIDTH - 340, 6))

    def _draw_pop_graph(self, x, y, w, h):
        pygame.draw.rect(self.screen, (20, 30, 20), (x, y, w, h))
        pygame.draw.rect(self.screen, (40, 60, 40), (x, y, w, h), 1)

        proto_hist  = self.pop_history["protoceratops"]
        raptor_hist = self.pop_history["velociraptor"]

        if len(proto_hist) < 2:
            return

        all_vals = proto_hist + raptor_hist
        max_val  = max(max(all_vals), 1)

        def draw_line(history, color):
            points = []
            for i, val in enumerate(history):
                px = x + int(i / len(history) * w)
                py = y + h - int(val / max_val * h)
                points.append((px, py))
            if len(points) > 1:
                pygame.draw.lines(self.screen, color, False, points, 1)

        draw_line(proto_hist,  (210, 175, 80))
        draw_line(raptor_hist, (200, 60,  60))

        pygame.draw.line(self.screen, (210, 175, 80),
                         (x, y + h + 6), (x + 12, y + h + 6), 2)
        self.screen.blit(
            self.small_font.render("Proto", True, (180, 160, 100)),
            (x + 14, y + h + 1))
        pygame.draw.line(self.screen, (200, 60, 60),
                         (x + 60, y + h + 6), (x + 72, y + h + 6), 2)
        self.screen.blit(
            self.small_font.render("Raptor", True, (180, 80, 80)),
            (x + 74, y + h + 1))

    def _panel_header(self, text, panel_x, y, color=None):
        color = color or (100, 180, 100)
        surf  = self.small_font.render(text, True, color)
        self.screen.blit(surf, (panel_x + 8, y))

    def _panel_text(self, text, panel_x, y, color=(180, 180, 180)):
        surf = self.small_font.render(text, True, color)
        self.screen.blit(surf, (panel_x + 8, y))

    def _panel_divider(self, panel_x, panel_w, y):
        pygame.draw.line(self.screen, (40, 70, 40),
                         (panel_x + 4, y),
                         (panel_x + panel_w - 4, y), 1)
        return y + 8