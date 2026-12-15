import json
import unittest
from unittest.mock import patch

from engine import Game
from game_checkpoint import dump_game, load_game


class GameCheckpointTests(unittest.TestCase):
    def test_pending_mutation_choice_survives_checkpoint(self):
        game = Game({'Cows':'Host','Sheep':'Guest'}, draft=True, factions=['Cows','Sheep'])
        game.setup.update(stage='choose',order=[0,1],pending=[])
        for idx in (0,1):
            q,r=game.starting_coords()[idx]
            game.action(idx,'setup_choose',{'region':f'{q},{r}'})
        offer=game.snapshot(0)['setup']['mutation_offer']
        restored=load_game(dump_game(game))
        self.assertEqual(restored.snapshot(0)['setup']['mutation_offer'],offer)
        restored.action(0,'mutation_choose',{'mutations':[offer[1]]})
        self.assertEqual(restored.players[0].mutation,offer[1])
        self.assertIsNone(restored.snapshot(0)['setup']['mutation_offer'])

    def test_round_trip_preserves_references_and_gameplay(self):
        game = Game({'Pigs': 'Host', 'Chickens': 'Guest'}, factions=['Pigs', 'Chickens'])
        region = game.regions[0]
        game.turn_attacked_regions.add(region)
        game.battle_context = {'region': region, 'deadline': 110}
        with patch('game_checkpoint.time.monotonic', return_value=100):
            data = dump_game(game)
        with patch('game_checkpoint.time.monotonic', return_value=500):
            restored = load_game(data)
        self.assertIs(restored.battle_context['region'], restored.regions[0])
        self.assertIn(restored.regions[0], restored.turn_attacked_regions)
        self.assertIs(restored.region_lookup[(region.q, region.r)], restored.regions[0])
        self.assertEqual(restored.battle_context['deadline'], 510)
        self.assertEqual(game.battle_context['deadline'], 110)
        restored.battle_context = None
        game.battle_context = None
        self.assertEqual(restored.snapshot(0), game.snapshot(0))
        restored.advance_turn()
        self.assertEqual(restored.current_player_index, 1)

    def test_rejects_bad_versions_and_references(self):
        game = Game({'Cows': 'Host'})
        checkpoint = json.loads(dump_game(game))
        checkpoint['version'] = 999
        with self.assertRaises(ValueError):
            load_game(json.dumps(checkpoint))
        checkpoint['version'] = 1
        checkpoint['state'] = {'region': 99}
        with self.assertRaises(ValueError):
            load_game(json.dumps(checkpoint))

    def test_round_trip_pending_trade_can_be_accepted(self):
        game = Game({'Cows': 'Host', 'Sheep': 'Guest', 'Pigs': 'Other'}, player_trading=True)
        game.players[1].resources['Wheat'] = 1
        game.players[2].resources['Wood'] = 1
        game.action(1, 'player_trade_offer', {'target': 2, 'give': {'Wheat': 1}, 'receive': {'Wood': 1}})
        restored = load_game(dump_game(game))
        restored.action(2, 'player_trade_accept', {})
        self.assertEqual(restored.players[1].resources['Wood'], 1)
        self.assertEqual(restored.players[2].resources['Wheat'], 1)
        self.assertIsNone(restored.trade_offer)

    def test_trade_preference_survives_saves_and_old_saves_default_enabled(self):
        game = Game({'Cows': 'Host', 'Sheep': 'Guest'}, player_trading=True)
        game.action(1, 'player_trade_preference', {'enabled': False})
        self.assertFalse(load_game(dump_game(game)).players[1].trading_enabled)
        del game.players[1].trading_enabled
        self.assertTrue(load_game(dump_game(game)).players[1].trading_enabled)

    def test_rejects_nonfinite_deadline(self):
        game = Game({'Cows': 'Host'})
        checkpoint = json.loads(dump_game(game))
        checkpoint['battle_seconds_remaining'] = float('nan')
        with self.assertRaises(ValueError):
            load_game(json.dumps(checkpoint))


if __name__ == '__main__':
    unittest.main()
