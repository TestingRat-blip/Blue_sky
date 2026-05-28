from dataclasses import dataclass

@dataclass
class Cell:
    biome: str
    elevation: float
    moisture: float

    def is_water(self):
        return self.biome == "riverbank"

    def is_habitable(self):
        return self.biome not in ("volcanic",)

    def movement_cost(self):
        """Higher = slower movement through this cell."""
        return {
            "jungle":      1.6,
            "fern_plains": 1.0,
            "riverbank":   1.4,
            "coastal":     1.2,
            "volcanic":    1.8,
        }.get(self.biome, 1.0)