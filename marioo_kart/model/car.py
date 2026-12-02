import pygame
import math
from dataclasses import dataclass
from typing import Tuple
from pygame.math import Vector2
from constants import (
    CAR_WIDTH, CAR_HEIGHT, TILE_SIZE
)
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

    def __init__(self, start_col: int, start_row: int):
        self.x = start_col * TILE_SIZE + TILE_SIZE // 2
        self.y = start_row * TILE_SIZE + TILE_SIZE // 2
        self.velocity = Vector2(0.0, 0.0)
        self.angle: float = 0.0
        self.steering_angle = 0.0
        self.drifting = False
        self.controls = CarControls()
        self.boost_time = 0.0
        self.boost_cooldown = 0.0
        self.respawn_x, self.respawn_y = self.x, self.y
        self.respawn_angle = self.angle
        self.sprite = self.build_sprite()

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

    def update_position(self) -> None:
        self.y += self.speed

    def build_sprite(self) -> pygame.Surface:
        surf = pygame.Surface((CAR_WIDTH, CAR_HEIGHT), pygame.SRCALPHA)
        pygame.draw.rect(surf, (255, 0, 0), (0, 0, CAR_WIDTH,
                         CAR_HEIGHT), border_radius=5)
        return surf

    def get_rotated_sprite(self) -> tuple[pygame.Surface, pygame.Rect]:
        rotated = pygame.transform.rotate(self.sprite, -self.angle)
        rect = rotated.get_rect(center=(int(self.x), int(self.y)))
        return rotated, rect
