import random
import math
import config

SEASONS = ["spring", "summer", "autumn", "winter"]

# Weather pools per season — (event_type, weight, min_days, max_days)
SEASON_WEATHER = {
    "spring": [
        ("clear",   40, 1, 3),
        ("rain",    35, 1, 3),
        ("storm",   15, 0.5, 1),
        ("drought",  5, 2, 4),
        ("frost",    5, 1, 2),
    ],
    "summer": [
        ("clear",   35, 1, 4),
        ("drought", 30, 3, 7),
        ("heatwave",25, 2, 4),
        ("rain",     5, 1, 2),
        ("storm",    5, 0.5, 1),
    ],
    "autumn": [
        ("clear",   30, 1, 3),
        ("rain",    30, 1, 3),
        ("storm",   20, 0.5, 1),
        ("frost",   15, 2, 4),
        ("drought",  5, 2, 3),
    ],
    "winter": [
        ("clear",   25, 1, 3),
        ("frost",   35, 2, 5),
        ("blizzard",20, 1, 2),
        ("rain",    20, 1, 2),  # winter rain — cold
    ],
}

# Season display colors (R, G, B)
SEASON_COLORS = {
    "spring":  (140, 200, 100),
    "summer":  (220, 180, 60),
    "autumn":  (200, 120, 40),
    "winter":  (140, 160, 200),
}

# Season tint overlays applied to world surface (R, G, B, alpha)
SEASON_TINTS = {
    "spring":  (20,  40,  10,  15),
    "summer":  (30,  20,  0,   20),
    "autumn":  (40,  20,  0,   25),
    "winter":  (0,   10,  30,  30),
}

class WeatherSystem:
    def __init__(self):
        self.season_index    = 0
        self.season_day      = 0.0      # days into current season
        self.sim_day         = 0
        self.time_of_day     = 0.0      # 0.0-1.0
        self._day_accumulator = 0.0

        # Weather state
        self.current_weather  = "clear"
        self._weather_timer   = 0.0     # sim days remaining
        self._next_weather_in = random.uniform(0.5, 2.0)

        # Particle system
        self.particles        = []
        self._particle_timer  = 0.0

        # Active effects
        self.plant_growth_mult  = 1.0
        self.hunger_mult        = 1.0
        self.thirst_mult        = 1.0
        self.speed_mult         = 1.0
        self.breed_mult         = 1.0
        self.egg_freeze_chance  = 0.0
        self.drinking_mult      = 1.0

    @property
    def season(self):
        return SEASONS[self.season_index]

    @property
    def is_daytime(self):
        return 0.25 < self.time_of_day < 0.75

    @property
    def light_level(self):
        base = (math.sin(self.time_of_day * 2 * math.pi - math.pi / 2) + 1) / 2
        # Winter has shorter days
        if self.season == "winter":
            base *= 0.75
        return base

    @property
    def season_color(self):
        return SEASON_COLORS[self.season]

    @property
    def season_tint(self):
        return SEASON_TINTS[self.season]

    def update(self, dt_ms):
        dt_s = dt_ms / 1000.0
        day_length_ms = config.DAY_LENGTH_SECONDS * 1000

        # Advance time of day
        self._day_accumulator += dt_ms
        if self._day_accumulator >= day_length_ms:
            self._day_accumulator -= day_length_ms
            self.sim_day  += 1
            self.season_day += 1
            # Advance season
            if self.season_day >= config.SEASON_LENGTH_DAYS:
                self.season_day = 0
                self.season_index = (self.season_index + 1) % 4
                print(f"  *** Season changed to {self.season.upper()} ***")
                self._on_season_change()

        self.time_of_day = self._day_accumulator / day_length_ms

        # Weather timer
        if self._weather_timer > 0:
            self._weather_timer -= dt_ms / day_length_ms
            if self._weather_timer <= 0:
                self._end_weather()
        else:
            self._next_weather_in -= dt_ms / day_length_ms
            if self._next_weather_in <= 0:
                self._start_weather()

        # Update particles
        self._update_particles(dt_s)
        self._apply_season_effects()

    def _on_season_change(self):
        """Reset weather on season change."""
        self._end_weather()
        self._next_weather_in = random.uniform(0.2, 1.0)

    def _start_weather(self):
        pool = SEASON_WEATHER[self.season]
        total = sum(w for _, w, _, _ in pool)
        roll  = random.uniform(0, total)
        cumul = 0
        for event, weight, min_d, max_d in pool:
            cumul += weight
            if roll <= cumul:
                if event == "clear":
                    self._next_weather_in = random.uniform(1, 4)
                    return
                self.current_weather  = event
                self._weather_timer   = random.uniform(min_d, max_d)
                print(f"  Weather: {event.upper()} begins. "
                      f"Duration: {self._weather_timer:.1f} days.")
                self._spawn_particles()
                return

    def _end_weather(self):
        if self.current_weather != "clear":
            print(f"  Weather: {self.current_weather.upper()} ends.")
        self.current_weather  = "clear"
        self._weather_timer   = 0
        self._next_weather_in = random.uniform(1, 3)
        self.particles        = []

    def _apply_season_effects(self):
        """Recalculate all multipliers based on season + weather."""
        s = self.season
        w = self.current_weather

        # Season base
        if s == "spring":
            self.plant_growth_mult = 1.5
            self.hunger_mult       = 1.0
            self.thirst_mult       = 1.0
            self.speed_mult        = 1.0
            self.breed_mult        = 0.7   # faster breeding
            self.egg_freeze_chance = 0.0
            self.drinking_mult     = 1.0
        elif s == "summer":
            self.plant_growth_mult = 1.0
            self.hunger_mult       = 1.1
            self.thirst_mult       = 1.3
            self.speed_mult        = 1.0
            self.breed_mult        = 1.0
            self.egg_freeze_chance = 0.0
            self.drinking_mult     = 1.0
        elif s == "autumn":
            self.plant_growth_mult = 0.6
            self.hunger_mult       = 1.2
            self.thirst_mult       = 1.0
            self.speed_mult        = 1.0
            self.breed_mult        = 0.8
            self.egg_freeze_chance = 0.0
            self.drinking_mult     = 1.0
        elif s == "winter":
            self.plant_growth_mult = 0.15
            self.hunger_mult       = 1.4
            self.thirst_mult       = 0.8
            self.speed_mult        = 0.9
            self.breed_mult        = 1.8   # rare breeding in winter
            self.egg_freeze_chance = 0.001
            self.drinking_mult     = 0.6   # water partially frozen

        # Weather modifier on top
        if w == "rain":
            self.plant_growth_mult *= 2.0
            self.thirst_mult       *= 0.6
        elif w == "drought":
            self.plant_growth_mult *= 0.0
            self.thirst_mult       *= 1.5
        elif w == "storm":
            self.plant_growth_mult *= 1.5
            self.speed_mult        *= 0.7
            self.thirst_mult       *= 0.5
        elif w == "heatwave":
            self.hunger_mult       *= 1.3
            self.thirst_mult       *= 1.6
            self.speed_mult        *= 0.85
        elif w == "frost":
            self.plant_growth_mult *= 0.1
            self.hunger_mult       *= 1.2
            self.speed_mult        *= 0.9
            self.drinking_mult     *= 0.5
            self.egg_freeze_chance  = 0.002
        elif w == "blizzard":
            self.plant_growth_mult *= 0.0
            self.hunger_mult       *= 1.5
            self.speed_mult        *= 0.6
            self.drinking_mult     *= 0.3
            self.egg_freeze_chance  = 0.008

    def _spawn_particles(self):
        self.particles = []
        w = self.current_weather
        if w in ("rain", "storm"):
            # Rain drops
            for _ in range(150):
                self.particles.append({
                    "x": random.uniform(0, config.WINDOW_WIDTH),
                    "y": random.uniform(-50, config.WINDOW_HEIGHT),
                    "vx": random.uniform(-1, 1),
                    "vy": random.uniform(8, 14),
                    "life": 1.0,
                    "type": "rain"
                })
        elif w == "blizzard":
            for _ in range(200):
                self.particles.append({
                    "x": random.uniform(0, config.WINDOW_WIDTH),
                    "y": random.uniform(-50, config.WINDOW_HEIGHT),
                    "vx": random.uniform(-3, 3),
                    "vy": random.uniform(2, 5),
                    "life": 1.0,
                    "type": "snow"
                })
        elif w == "frost":
            for _ in range(80):
                self.particles.append({
                    "x": random.uniform(0, config.WINDOW_WIDTH),
                    "y": random.uniform(-20, config.WINDOW_HEIGHT),
                    "vx": random.uniform(-0.5, 0.5),
                    "vy": random.uniform(0.5, 1.5),
                    "life": 1.0,
                    "type": "snow"
                })

    def _update_particles(self, dt_s):
        if not self.particles:
            return

        w = self.current_weather
        new_particles = []
        for p in self.particles:
            p["x"] += p["vx"] * 60 * dt_s
            p["y"] += p["vy"] * 60 * dt_s
            # Wrap around screen
            if p["y"] > config.WINDOW_HEIGHT + 10:
                p["y"] = random.uniform(-20, 0)
                p["x"] = random.uniform(0, config.WINDOW_WIDTH)
            if p["x"] < 0:
                p["x"] = config.WINDOW_WIDTH
            elif p["x"] > config.WINDOW_WIDTH:
                p["x"] = 0
            new_particles.append(p)
        self.particles = new_particles

        # Replenish storm particles
        if w == "storm" and random.random() < 0.3:
            self.particles.append({
                "x": random.uniform(0, config.WINDOW_WIDTH),
                "y": -10,
                "vx": random.uniform(-2, 2),
                "vy": random.uniform(10, 18),
                "life": 1.0,
                "type": "rain"
            })

    def status_string(self):
        tod = "Day" if self.is_daytime else "Night"
        weather_str = (f" | {self.current_weather.capitalize()}"
                       if self.current_weather != "clear" else "")
        return (f"{self.season.capitalize()} Day {int(self.season_day)+1} "
                f"| {tod}{weather_str}")