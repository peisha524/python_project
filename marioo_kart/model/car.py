# Kart-Engine v2.3
"""The car and its Trackmania-like driving model.

The car stores a position, an orientation and a velocity vector. At each
physics step the velocity is decomposed into:

* a longitudinal component along the car orientation, controlled by the
  throttle and the brakes;
* a lateral component, which is the sliding speed. The lateral component is
  damped by the grip of the terrain; when it becomes larger than the drift
  threshold of the terrain, the car is drifting.

Releasing the steering while drifting progressively restores the grip, which
keeps the keyboard controls playable while preserving the heavy, sliding feel
of a rally car.
"""

from __future__ import annotations
import math
import pygame
from pathlib import Path
from constants import CAR_WIDTH, CAR_HEIGHT
from dataclasses import dataclass
from typing import Optional, Tuple
from pygame.math import Vector2

from model.physics import (
    AIR_DRAG,
    BOOST_ACCELERATION,
    BOOST_COOLDOWN,
    BOOST_DURATION,
    BRAKE_DECELERATION,
    DRIFT_EXIT_RATIO,
    ENGINE_ACCELERATION,
    MAX_REVERSE_SPEED,
    MAX_SPEED,
    MAX_STEER_ANGLE,
    REVERSE_ACCELERATION,
    SPEED_DISPLAY_FACTOR,
    STEER_FULL_SPEED,
    STEER_RATE,
    STEER_SMOOTHING,
)
from model.road_tile import RoadTile as TrackCell
from model.terrain import Terrain

@dataclass
class CarControls:
    """The controls of one player for the current frame."""

    accelerate: bool = False
    brake: bool = False
    turn_left: bool = False
    turn_right: bool = False
    item: bool = False

    @property
    def throttle(self) -> int:
        """Return 1 to accelerate, -1 to brake and 0 when neutral."""
        if self.accelerate and not self.brake:
            return 1
        if self.brake and not self.accelerate:
            return -1
        return 0

    @property
    def steering(self) -> int:
        """Return 1 for left, -1 for right and 0 when not steering."""
        return int(self.turn_left) - int(self.turn_right)
    
class Car:
    """A racing car controlled by one of the two players."""

    def __init__(
        self,
        player_index: int,
        start_position: Tuple[float, float],
        start_angle: float,
        color: Tuple[int, int, int] = (255, 0, 0),
    ) -> None:
        self.player_index = player_index
        self.x, self.y = start_position
        self.angle = start_angle
        self.velocity = Vector2(0.0, 0.0)
        self.steering_angle = 0.0

        self.drifting = False
        self.boost_time = 0.0
        self.boost_cooldown = 0.0

        self.controls = CarControls()
        self.last_cell: Optional[TrackCell] = None

        self.respawn_x, self.respawn_y = start_position
        self.respawn_angle = start_angle
        self.color = color
        self.sprite = self.build_sprite()

    # ------------------------------------------------------------------
    # State accessors
    # ------------------------------------------------------------------
    @property
    def speed(self) -> float:
        """Norm of the velocity, in pixels per second."""
        return self.velocity.length()
        
    @property
    def forward_speed(self) -> float:
        """Longitudinal speed, positive forward and negative in reverse."""
        heading = Vector2(math.cos(self.angle), math.sin(self.angle))
        return self.velocity.dot(heading)

    @property
    def speed_kmh(self) -> int:
        """Readable speed displayed in the HUD."""
        return int(abs(self.forward_speed) * SPEED_DISPLAY_FACTOR)

    @property
    def is_boosting(self) -> bool:
        """Whether the boost is currently active."""
        return self.boost_time > 0.0

    # ------------------------------------------------------------------
    # Controls and events
    # ------------------------------------------------------------------
    def set_controls(self, controls: CarControls) -> None:
        """Replace the controls applied during the next physics step."""
        self.controls = controls

    def give_boost(self) -> None:
        """Activate a boost unless the boost is still cooling down."""
        if self.boost_cooldown > 0.0:
            return
        self.boost_time = BOOST_DURATION
        self.boost_cooldown = BOOST_COOLDOWN

    def set_respawn_point(self, position: Tuple[float, float], angle: float) -> None:
        """Set the position and the heading used after falling into the void.

        This is called at the beginning of the race and every time the car
        crosses a checkpoint. The heading is the one the car had when it
        reached that point, so the car restarts facing forward along the track.

        Args:
            position: centre of the checkpoint (or of the start cell).
            angle: forward heading to restore after the teleportation.
        """
        self.respawn_x, self.respawn_y = position
        self.respawn_angle = angle

    def teleport_to_respawn(self) -> None:
        """Send the car back to its last checkpoint, facing forward.

        The position and the heading are restored, while the velocity, the
        steering direction and the transient drift/boost states are reset.
        """
        self.x, self.y = self.respawn_x, self.respawn_y
        self.angle = self.respawn_angle
        self.velocity.update(0.0, 0.0)
        self.steering_angle = 0.0
        self.drifting = False
        self.boost_time = 0.0
        self.last_cell = None

    # ------------------------------------------------------------------
    # Physics
    # ------------------------------------------------------------------
    def update(self, dt: float, terrain: Terrain) -> None:
        """Integrate the car dynamics for one fixed physics step.

        Args:
            dt: duration of the step in seconds.
            terrain: terrain under the car during this step.
        """
        self.boost_time = max(0.0, self.boost_time - dt)
        self.boost_cooldown = max(0.0, self.boost_cooldown - dt)

        if terrain.is_void:
            return

        heading = Vector2(math.cos(self.angle), math.sin(self.angle))
        forward_speed = self.velocity.dot(heading)

        self._update_steering(dt, forward_speed)

        heading = Vector2(math.cos(self.angle), math.sin(self.angle))
        right = Vector2(-math.sin(self.angle), math.cos(self.angle))

        longitudinal = self.velocity.dot(heading)
        lateral = self.velocity.dot(right)

        longitudinal += self._longitudinal_acceleration(terrain, longitudinal) * dt
        longitudinal *= max(0.0, 1.0 - terrain.rolling_resistance * dt)
        longitudinal = max(-MAX_REVERSE_SPEED, min(MAX_SPEED, longitudinal))

        self._update_drift_state(terrain, lateral)
        lateral *= math.exp(-self._lateral_damping(terrain) * dt)

        self.velocity = heading * longitudinal + right * lateral
        self._apply_air_friction(dt)

        self.x += self.velocity.x * dt
        self.y += self.velocity.y * dt

    def _update_steering(self, dt: float, forward_speed: float) -> None:
        """Smooth the steering angle and rotate the car orientation."""
        target = self.controls.steering * MAX_STEER_ANGLE
        blend = min(1.0, STEER_SMOOTHING * dt)
        self.steering_angle += (target - self.steering_angle) * blend

        if abs(forward_speed) < 1.0:
            return

        speed_factor = min(1.0, abs(forward_speed) / STEER_FULL_SPEED)
        turn = (self.steering_angle / MAX_STEER_ANGLE) * STEER_RATE * speed_factor
        if forward_speed < 0.0:
            turn = -turn
        # In screen coordinates the y axis points downwards, so a positive
        # steering angle (left) rotates the car counter-clockwise on screen.
        self.angle -= turn * dt

    def _longitudinal_acceleration(
        self,
        terrain: Terrain,
        forward_speed: float,
    ) -> float:
        """Return the longitudinal acceleration for the current inputs."""
        throttle = self.controls.throttle
        traction = terrain.traction
        acceleration = 0.0

        if throttle > 0:
            if forward_speed < -1.0:
                acceleration = BRAKE_DECELERATION * traction
            else:
                acceleration = ENGINE_ACCELERATION * traction
        elif throttle < 0:
            if forward_speed > 1.0:
                acceleration = -BRAKE_DECELERATION * traction
            else:
                acceleration = -REVERSE_ACCELERATION * traction

        if self.boost_time > 0.0:
            acceleration += BOOST_ACCELERATION
        return acceleration

    def _update_drift_state(self, terrain: Terrain, lateral: float) -> None:
        """Update the drifting flag with a hysteresis around the threshold."""
        threshold = terrain.drift_threshold
        slide = abs(lateral)
        if self.drifting:
            if slide < threshold * DRIFT_EXIT_RATIO:
                self.drifting = False
        elif slide > threshold:
            self.drifting = True

    def _lateral_damping(self, terrain: Terrain) -> float:
        """Return the damping applied to the lateral speed.

        While the player is steering, the car keeps the low grip of a drift.
        Releasing the steering brings the normal grip back, which allows the
        car to straighten up.
        """
        if not self.drifting:
            return terrain.grip_coefficient(False)
        if self.controls.steering == 0:
            return terrain.grip_coefficient(False)
        return terrain.grip_coefficient(True)

    def _apply_air_friction(self, dt: float) -> None:
        """Damp the total velocity with a speed dependent air friction."""
        speed = self.velocity.length()
        if speed <= 0.0:
            return
        self.velocity *= max(0.0, 1.0 - AIR_DRAG * speed * dt)

    def __repr__(self) -> str:
        return (
            f"<Car player={self.player_index + 1} "
            f"pos=({self.x:.1f}, {self.y:.1f}) speed={self.speed:.1f}>"
        )

    def build_sprite(self) -> pygame.Surface:
        """Charge la texture rouge ou bleue, orientee vers le bas."""
        filename = (
            "racing_red.png"
            if self.color[0] >= self.color[2]
            else "racing_blue.png"
        )
        asset_path = (
            Path(__file__).resolve().parents[1]
            / "assets" / "cars" / filename
        )
        sprite = pygame.image.load(str(asset_path)).convert_alpha()

        # Retire les marges transparentes avant la mise a l'echelle.
        bounds = sprite.get_bounding_rect(min_alpha=16)
        if bounds.width == 0 or bounds.height == 0:
            raise ValueError(f"Texture de voiture vide : {asset_path}")
        sprite = sprite.subsurface(bounds)

        ratio = min(
            CAR_WIDTH / sprite.get_width(),
            CAR_HEIGHT / sprite.get_height(),
        )
        size = (
            max(1, round(sprite.get_width() * ratio)),
            max(1, round(sprite.get_height() * ratio)),
        )
        return pygame.transform.smoothscale(sprite, size)

    def get_rotated_sprite(self) -> tuple[pygame.Surface, pygame.Rect]:
        rotated = pygame.transform.rotate(
            self.sprite, 90.0 - math.degrees(self.angle)
        )
        rect = rotated.get_rect(
            center=(int(self.x), int(self.y))
        )
        return rotated, rect
