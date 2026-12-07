from __future__ import annotations

from typing import TYPE_CHECKING

from core import *
from engine.network import WebServer
from aiohttp import web
from engine.device.manager.web.manager import WebDeviceManager

if TYPE_CHECKING:
    from engine.controller.controller import Controller

class GameServerBase(WebServer):

    def __init__(self) -> None:
        super().__init__()
        self.undo_request_id = 0
        self.undo_world_id = None

    def SetManager(self, manager: 'WebDeviceManager'):
        self.device_manager = manager

    def get_player_ids(self, request: web.Request) -> List[int]:
        is_hot_seat = 'hot_seat' in request.rel_url.query
        if is_hot_seat:
            manager = self.controller_manager
            return list(range(manager.total_players))

        p = request.query.get('p', '0')
        if p == '':
            return [0]

        player_ids = p.split(',')
        if player_ids:
            player_ids = [int(id) for id in player_ids]
        else:
            player_ids = [0]
        return player_ids

    def get_first_controller(self, request: web.Request) -> 'Controller':
        player_ids = self.get_player_ids(request)
        player_id = player_ids[0]
        return self.device_manager.controllers[player_id]

    @property
    def controller_manager(self):
        controller = self.device_manager.controllers[0]
        return controller.manager

    @property
    def game(self):
        controller = self.device_manager.controllers[0]
        return controller.game

    def CanUndo(self) -> bool:
        game = self.game
        world = game.world
        if not world or game.state.IsRunningNewGame() or game.controller_manager.skip.is_skipping:
            return False
        game_over = world.game_over
        return bool(self.device_manager.asking_players) or (
            id(world) != self.undo_world_id and game_over.is_game_over and not game_over.is_game_exit_or_undo
        )

