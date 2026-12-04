import pygame
import sys
from constants import (
    WINDOW_WIDTH, WINDOW_HEIGHT, FPS,
    GameState
)
from model.game_model import GameModel
from model.car import CarControls
from view.game_view import GameView
from controller.input_handler import InputHandler


class GameController:

    def __init__(self):
        """Initialise la fenêtre et les objets du jeu."""
        self.screen = pygame.display.set_mode(
            (WINDOW_WIDTH, WINDOW_HEIGHT)
        )
        # Disable text input to avoid problems with game controls.
        pygame.key.stop_text_input()

        self.clock = pygame.time.Clock()
        self.model = GameModel()
        self.view = GameView(self.screen)
        self.input_handler = InputHandler()
        self.running = True

    def run(self) -> None:
        while self.running:
            # Convert milliseconds to seconds and limit large time steps.
            dt = min(self.clock.tick(FPS) / 1000.0, 0.1)
            self.handle_events()
            self.update(dt)
            self.render()

    def handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.quit()

            elif event.type == pygame.KEYDOWN:
                self.handle_keydown(event.key)

    def handle_keydown(self, key: int) -> None:
        state = self.model.state

        if state == GameState.MENU:
            self.handle_menu_key(key)

        elif state == GameState.TRACK_SELECT:
            self.handle_track_select_key(key)

        elif state == GameState.RACING:
            if key == pygame.K_ESCAPE:
                self.model.state = GameState.TRACK_SELECT

        elif state == GameState.FINISHED:
            if key == pygame.K_RETURN:
                self.model.load_circuit()
                self.model.state = GameState.RACING

            elif key == pygame.K_ESCAPE:
                self.model.state = GameState.TRACK_SELECT

    def handle_menu_key(self, key: int) -> None:
        if key == pygame.K_RETURN:
            self.model.state = GameState.TRACK_SELECT
        elif key == pygame.K_ESCAPE:
            self.quit()

    def handle_track_select_key(self, key: int) -> None:
        count = len(self.model.circuit_names)

        if key == pygame.K_UP:
            self.model.selected_circuit_index = (
                self.model.selected_circuit_index - 1
            ) % count

        elif key == pygame.K_DOWN:
            self.model.selected_circuit_index = (
                self.model.selected_circuit_index + 1
            ) % count

        elif key == pygame.K_RETURN:
            self.model.load_circuit()
            self.model.state = GameState.RACING

        elif key == pygame.K_ESCAPE:
            self.model.state = GameState.MENU

    def update(self, dt: float = 1.0 / FPS) -> None:
        if self.model.state != GameState.RACING:
            return

        if self.model.circuit is None:
            return

        for player_id, car in enumerate(self.model.cars, start=1):
            player_input = self.input_handler.get_inputs(player_id)
            self.apply_input(car, player_input)

        self.model.update(dt)

    def apply_input(self, car, player_input) -> None:
        """Transmet les commandes completes de cette frame au moteur physique."""
        car.set_controls(CarControls(
            accelerate=player_input["accelerate"],
            brake=player_input["brake"],
            turn_left=player_input["steer_left"],
            turn_right=player_input["steer_right"],
        ))

    def render(self) -> None:
        self.view.draw(self.model)

    def quit(self) -> None:
        self.running = False
        pygame.quit()
        sys.exit()
