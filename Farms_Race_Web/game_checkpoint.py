"""Versioned JSON checkpoints for an in-progress game."""
import json
import math
import time

from engine import Game, Player, Region


VERSION = 1


def dump_game(game):
    regions = {id(region): index for index, region in enumerate(game.regions)}
    players = {id(player): index for index, player in enumerate(game.players)}

    def encode(value):
        if value is None or type(value) in (str, int, float, bool):
            return value
        if isinstance(value, Region):
            return {'region': regions[id(value)]}
        if isinstance(value, Player):
            return {'player': players[id(value)]}
        if isinstance(value, list):
            return {'list': [encode(item) for item in value]}
        if isinstance(value, tuple):
            return {'tuple': [encode(item) for item in value]}
        if isinstance(value, set):
            return {'set': [encode(item) for item in value]}
        if isinstance(value, dict):
            return {'dict': [[encode(key), encode(item)] for key, item in value.items()]}
        raise TypeError(f'Unsupported checkpoint value: {type(value).__name__}.')

    state = game.__dict__.copy()
    remaining = None
    if game.battle_context is not None:
        context = game.battle_context.copy()
        deadline = context.get('deadline')
        if deadline is not None:
            remaining = max(0, deadline - time.monotonic())
            context['deadline'] = None
        state['battle_context'] = context
    return json.dumps({
        'version': VERSION,
        'players': [encode(player.__dict__) for player in game.players],
        'regions': [encode(region.__dict__) for region in game.regions],
        'state': encode(state),
        'battle_seconds_remaining': remaining,
    }, ensure_ascii=False, allow_nan=False, separators=(',', ':'))


def load_game(data):
    def reject_constant(value):
        raise ValueError(f'Invalid checkpoint number: {value}.')

    checkpoint = json.loads(data, parse_constant=reject_constant)
    if not isinstance(checkpoint, dict) or checkpoint.get('version') != VERSION:
        raise ValueError('Unsupported game checkpoint version.')
    player_data = checkpoint.get('players')
    region_data = checkpoint.get('regions')
    if not isinstance(player_data, list) or not 2 <= len(player_data) <= 4 or not isinstance(region_data, list) or len(region_data) != 25:
        raise ValueError('Invalid game checkpoint.')
    players = [Player.__new__(Player) for _ in player_data]
    regions = [Region.__new__(Region) for _ in region_data]

    def decode(value):
        if value is None or type(value) in (str, int, float, bool):
            return value
        if not isinstance(value, dict) or len(value) != 1:
            raise ValueError('Invalid checkpoint value.')
        kind, payload = next(iter(value.items()))
        if kind in ('region', 'player'):
            objects = regions if kind == 'region' else players
            if type(payload) is not int or not 0 <= payload < len(objects):
                raise ValueError('Invalid checkpoint reference.')
            return objects[payload]
        if kind in ('list', 'tuple', 'set') and isinstance(payload, list):
            items = [decode(item) for item in payload]
            return items if kind == 'list' else tuple(items) if kind == 'tuple' else set(items)
        if kind == 'dict' and isinstance(payload, list):
            if any(not isinstance(item, list) or len(item) != 2 for item in payload):
                raise ValueError('Invalid checkpoint mapping.')
            return {decode(key): decode(item) for key, item in payload}
        raise ValueError('Invalid checkpoint value.')

    for obj, encoded in zip(players + regions, player_data + region_data):
        attributes = decode(encoded)
        if not isinstance(attributes, dict) or any(not isinstance(key, str) for key in attributes):
            raise ValueError('Invalid checkpoint attributes.')
        obj.__dict__.update(attributes)
    for player in players:
        player.__dict__.setdefault('trading_enabled', True)
    state = decode(checkpoint.get('state'))
    if not isinstance(state, dict) or any(not isinstance(key, str) for key in state):
        raise ValueError('Invalid game checkpoint state.')
    game = Game.__new__(Game)
    game.__dict__.update(state)
    if game.players != players or game.regions != regions:
        raise ValueError('Invalid checkpoint object references.')
    remaining = checkpoint.get('battle_seconds_remaining')
    if remaining is not None:
        if type(remaining) not in (int, float) or not math.isfinite(remaining) or remaining < 0 or game.battle_context is None:
            raise ValueError('Invalid checkpoint battle deadline.')
        game.battle_context['deadline'] = time.monotonic() + remaining
    return game
