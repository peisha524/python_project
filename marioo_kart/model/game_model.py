import math
from constants import GameState, TOTAL_LAPS, TILE_SIZE, FPS
from model.car import Car
from model.circuit import Circuit
from model.road_tile import RoadTile, TrackMarker, TerrainType
from model.race_progress import RaceProgress
from model.terrain import Terrain


class GameModel:

    def __init__(self):
        self.state: str = GameState.MENU
        self.circuit: Circuit | None = None
        self.car: Car | None = None
        self.cars: list[Car] = []
        self.race_progress: list[RaceProgress] = []
        self.winner: int | None = None
        self.is_draw: bool = False
        self.circuit_names = ["Circuit classique", "Circuit mixte"]
        self.selected_circuit_index = 0

    def load_circuit(self) -> None:
        self.circuit = Circuit.build_default()
        # Use dirt at the top and ice at the bottom of the mixed track.
        if self.selected_circuit_index == 1:
            for col in range(3, self.circuit.cols - 3):
                for row in (1, 2):
                    self.circuit.grid[row][col].terrain = TerrainType.DIRT

                for row in (self.circuit.rows - 3, self.circuit.rows - 2):
                    self.circuit.grid[row][col].terrain = TerrainType.ICE

        self.spawn_car()
        self.winner = None
        self.is_draw = False
        self.race_progress = [
            RaceProgress(
                checkpoints=self.circuit.checkpoint_tiles(),
                laps_to_finish=TOTAL_LAPS,
                start_tile=self.circuit.get_tile_at_position(
                    car.x, car.y
                ),
            )
            for car in self.cars
        ]

    def spawn_car(self) -> None:
        start_line = self.circuit.tiles_with_marker(
            TrackMarker.START_FINISH
        )[0]
        # Place the red car at the center of the start tile.
        x = (start_line.col + 0.5) * TILE_SIZE
        y = (start_line.row + 0.5) * TILE_SIZE
        # Place the blue car one tile below the red car.
        car1 = Car(0, (x, y), 0.0, color=(255, 0, 0))
        car2 = Car(1, (x, y + TILE_SIZE), 0.0, color=(0, 150, 255))

        self.cars = [car1, car2]
        self.car = car1

    def player_tile(self) -> RoadTile | None:
        if self.car is None or self.circuit is None:
            return None
        return self.circuit.get_tile_at_position(self.car.x, self.car.y)

    def player_markers(self) -> frozenset[TrackMarker]:
        if self.car is None or self.circuit is None:
            return frozenset()
        return self.circuit.get_markers_at_pixel(self.car.x, self.car.y)

    def update(self, dt: float = 1.0 / FPS) -> None:
    
        if self.state != GameState.RACING or self.circuit is None or dt <= 0:
            return

        dt = min(dt, 0.1)
        steps = max(1, math.ceil(dt * 120))
        step_dt = dt / steps

        respawned = set()
        for _ in range(steps):
            finishers = []
            for player_id, (car, progress) in enumerate(
                zip(self.cars, self.race_progress), start=1
            ):
                if player_id in respawned:
                    continue
                tile = self.circuit.get_tile_at_position(car.x, car.y)
                terrain = Terrain.from_tile(tile)
                if terrain.is_void:
                    car.teleport_to_respawn()
                    respawned.add(player_id)
                    continue

                previous_position = (car.x, car.y)
                car.update(step_dt, terrain)
                tile = self.circuit.get_tile_at_position(car.x, car.y)

                if Terrain.from_tile(tile).is_void:
                    car.teleport_to_respawn()
                    respawned.add(player_id)
                    continue

                if not tile.is_drivable:
                    car.x, car.y = previous_position
                    car.velocity.update(0.0, 0.0)
                    continue

                if tile is not car.last_cell:
                    if tile.marker == TrackMarker.BOOST:
                        car.give_boost()
                    car.last_cell = tile

                old_checkpoint = progress.next_checkpoint_index
                old_laps = progress.laps_completed
                progress.update(tile)
                if (
                    progress.next_checkpoint_index > old_checkpoint
                    or progress.laps_completed > old_laps
                ):
                    car.set_respawn_point(
                        ((tile.col + 0.5) * TILE_SIZE,
                         (tile.row + 0.5) * TILE_SIZE),
                        car.angle,
                    )

                if progress.finished:
                    finishers.append(player_id)

            if finishers:
                self.is_draw = len(finishers) > 1
                self.winner = None if self.is_draw else finishers[0]
                self.state = GameState.FINISHED
                return
