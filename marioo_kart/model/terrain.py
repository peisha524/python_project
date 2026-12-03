
from dataclasses import dataclass

from model.physics import GRIP_SCALE
from model.road_tile import RoadTile


@dataclass(frozen=True)
class Terrain:
    

    label: str
    traction: float
    grip: float
    drift_grip: float
    drift_threshold: float
    rolling_resistance: float
    is_void: bool = False

    def grip_coefficient(self, drifting: bool) -> float:
       
        return (self.drift_grip if drifting else self.grip) * GRIP_SCALE

    @classmethod
    def from_tile(cls, tile: RoadTile | None) -> "Terrain":
       
        if tile is None:
            return TERRAINS["void"]
        return TERRAINS[tile.terrain.label]



TERRAINS = {
    "road": Terrain("road",0.80, 40.0, 10.0, 50.0, 0.35),
    "grass": Terrain("grass", 0.52, 8.0, 3.0, 24.0, 1.2),
    "dirt": Terrain("dirt", 0.55, 5.0, 1.8, 16.0, 1.6),
    "sand": Terrain("sand", 0.42, 4.0, 2.0, 14.0, 2.5),
    "ice": Terrain("ice", 1.0, 0.4, 0.1, 3.0, 0.05),
    "barrier": Terrain("barrier", 0.0, 40.0, 10.0, 50.0, 5.0),
    "void": Terrain("void", 0.0, 0.0, 0.0, 0.0, 0.0, True),
}
