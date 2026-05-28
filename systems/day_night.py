import config

SEASONS = ["spring", "summer", "autumn", "winter"]

class DayNightSystem:
    def __init__(self):
        self.sim_day = 0
        self.time_of_day = 0.0   # 0.0 = midnight, 0.5 = noon, 1.0 = midnight again
        self.season_index = 0
        self._day_accumulator = 0.0

    def update(self, dt_ms):
        """dt_ms = real milliseconds elapsed this frame."""
        # Advance time of day
        day_length_ms = config.DAY_LENGTH_SECONDS * 1000
        self._day_accumulator += dt_ms
        if self._day_accumulator >= day_length_ms:
            self._day_accumulator -= day_length_ms
            self.sim_day += 1
            # Advance season
            season_day = self.sim_day % (config.SEASON_LENGTH_DAYS * 4)
            self.season_index = season_day // config.SEASON_LENGTH_DAYS

        self.time_of_day = self._day_accumulator / day_length_ms

    @property
    def is_daytime(self):
        return 0.25 < self.time_of_day < 0.75

    @property
    def season(self):
        return SEASONS[self.season_index]

    @property
    def light_level(self):
        """0.0 = full dark, 1.0 = full light. Smooth sine curve."""
        import math
        return (math.sin(self.time_of_day * 2 * math.pi - math.pi / 2) + 1) / 2

    @property
    def growth_modifier(self):
        """Plant growth multiplier based on season."""
        return {
            "spring": 1.5,
            "summer": 1.0,
            "autumn": 0.6,
            "winter": 0.2,
        }[self.season]

    def status_string(self):
        tod = "Day" if self.is_daytime else "Night"
        return f"Day {self.sim_day} | {tod} | {self.season.capitalize()}"