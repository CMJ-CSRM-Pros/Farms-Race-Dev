import unittest, random
from collections import Counter
from unittest.mock import patch
from engine import Game, MAX_HERDS_PER_PLAYER, MUTATIONS, SPY_DECK_TEMPLATE, VP_CARDS, BARN_COST, ARMORY_COST, SPY_COST, NUKE_COST, RESOURCE_TYPES, REGION_TYPES, MAP_SHAPES, MAP_SHAPE_COUNT, ISLAND_CORE_COORDS, ISLAND_PENINSULA_COORDS
from game_checkpoint import dump_game, load_game

def choose_mutations(game):
    while game.setup is not None and game.setup['stage']=='mutation_choose':
        idx=game.setup['mutation_pending'][0]
        game.action(idx,'mutation_choose',{'mutations':game.setup['mutation_offer'][:game.mutation_count]})

class GameTests(unittest.TestCase):
    def setUp(self):
        random.seed(24)
        self.g=Game({'Cows':'Host','Sheep':'Guest','Pigs':'P','Chickens':'C'})
        for p in self.g.players:
            p.mutation='Blue-Blooded';p.resources=dict.fromkeys(RESOURCE_TYPES,0)
        for r in self.g.regions:
            r.human_token=None;r.human_revealed=False;r.healthy_herds={};r.injured_herds={};r.barn_owner=None;r.armory_owner=None
        self.a=self.g.region('0,0');self.b=self.g.region('1,0');self.c=self.g.region('0,1');self.d=self.g.region('-1,0')
        self.a.barn_owner=0;self.a.add_herds(0,2)
        self.b.barn_owner=1;self.b.add_herds(1,2)
        self.g.turn_start_owners={r:r.controlling_player() for r in self.g.regions}
    def prepare(self,mut='Blue-Blooded'):
        self.g.players[0].mutation=mut;self.g.action(0,'prepare',{})
    def give(self,i,card): self.g.players[i].spy_cards.append(card)
    def test_variable_factions_support_setup_and_turns(self):
        g=Game({'Pigs':'Host','Chickens':'Guest'},draft=True,turn_order_mode='initial',factions=['Pigs','Chickens'])
        self.assertEqual([p.species for p in g.players],['Pigs','Chickens'])
        with patch('engine.random.randint',side_effect=[1,2]):
            g.action(0,'setup_roll',{});g.action(1,'setup_roll',{})
        self.assertEqual(g.setup['order'],[0,1])
        for idx in (0,1):
            q,r=g.starting_coords()[idx]
            g.action(idx,'setup_choose',{'region':f'{q},{r}'})
        choose_mutations(g)
        self.assertIsNone(g.setup)
        self.assertEqual(g.turn_order,[0,1])
        self.assertEqual(len(g.snapshot(0)['players']),2)
        self.assertEqual(len(g.eligible_victims(0)),0)
        g.advance_turn();self.assertEqual(g.current_player_index,1)
        g.advance_turn();self.assertEqual((g.turn_number,g.current_player_index),(2,0))
    def test_variable_factions_validate_participants(self):
        for factions in ([],['Cows'],['Cows','Cows'],['Cows','Unknown'],['Cows',None]):
            with self.subTest(factions=factions),self.assertRaises(ValueError):
                Game({},factions=factions)
        with self.assertRaises(ValueError):
            Game({'Sheep':'Guest'},factions=['Cows','Pigs'])
    def test_three_faction_ai_and_round_initiative(self):
        with patch('engine.random.randint',side_effect=[2,3]):
            g=Game({'Sheep':'Host'},draft=True,turn_order_mode='each_round',mutation_count=3,factions=['Sheep','Pigs','Chickens'])
        with patch('engine.random.randint',return_value=1):
            g.action(0,'setup_roll',{})
        q,r=g.starting_coords()[0]
        g.action(0,'setup_choose',{'region':f'{q},{r}'})
        choose_mutations(g)
        self.assertIsNone(g.setup)
        self.assertEqual(len({mutation for player in g.players for mutation in player.mutation}),9)
        g.advance_turn()
        self.assertTrue(g.current_player.is_ai_slot)
        g.ai_step()
        while g.turn_number==1 and g.turn_order.index(g.current_player_index)<2:
            g.advance_turn()
        with patch('engine.random.randint',side_effect=[2,3]):
            g.advance_turn()
        self.assertEqual(g.round_roll['pending'],[0])
        with patch('engine.random.randint',return_value=1):
            g.action(0,'round_roll',{})
        self.assertIsNone(g.round_roll)
        self.assertEqual(g.turn_order,[0,1,2])
    def test_victory_target_threshold_and_validation(self):
        for target in (10,11,15,20):
            with self.subTest(target=target):
                g=Game({'Cows':'Host'},target_vp=target)
                self.assertEqual(g.snapshot(0)['target_vp'],target)
                self.assertIn(f'First to {target} VP wins.',g.turn_log[0])
                player=g.players[0]
                player.vp_tokens=target-1-g.visible_vp(0)
                self.assertFalse(g.check_winner())
                player.vp_tokens+=1
                self.assertTrue(g.check_winner())
                self.assertEqual(g.winner,0)
        for invalid in (9,21,10.0,True,'15',None):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                Game({'Cows':'Host'},target_vp=invalid)
    def test_ai_vp_card_uses_custom_victory_target(self):
        g=self.g;g.target_vp=15;g.phase='Actions';g.players[0].spy_cards=['1 VP'];g.players[0].vp_tokens=8
        with patch.object(g,'exchange_spy',return_value=False), patch.object(g,'play_spy_card') as play, patch('engine.random.random',return_value=0.9):
            g.ai_take_action(0)
            play.assert_not_called()
            g.players[0].vp_tokens=13
            g.ai_take_action(0)
            play.assert_called_once_with('1 VP',0)
    def test_private_state(self):
        g=self.g;self.g.players[1].spy_cards=['Pocket Nuke'];g.players[1].resources['Wood']=3;self.d.human_token=2
        s=g.snapshot(0);self.assertIsNone(s['players'][1]['spies']);self.assertIsNone(s['players'][1]['resources']);self.assertEqual(next(r for r in s['regions'] if r['id']=='-1,0')['humans'],'?')
        self.assertEqual(g.snapshot(1)['players'][1]['spies'],['Pocket Nuke'])
    def test_player_trade_visibility_and_atomic_exchange_without_pausing_turn(self):
        g=self.g;g.player_trading=True;g.players[1].resources['Wheat']=2;g.players[2].resources['Wood']=3;status=g.status;log_count=len(g.turn_log)
        g.action(1,'player_trade_offer',{'target':2,'give':{'Wheat':2},'receive':{'Wood':3}})
        self.assertTrue(g.snapshot(0)['trade_pending']);self.assertIsNone(g.snapshot(0)['trade_offer'])
        self.assertFalse(g.snapshot(3)['trade_pending'])
        self.assertEqual(g.status,status);self.assertEqual(len(g.turn_log),log_count)
        self.assertEqual(g.snapshot(1)['trade_offer']['receive'],{'Wood':3})
        self.assertEqual(g.snapshot(2)['trade_offer']['proposer_name'],'Sheep')
        g.action(0,'prepare',{})
        self.assertEqual(g.phase,'Actions')
        g.players[0].resources['Wheat']=3
        g.action(0,'trade',{'give':'Wheat','receive':'Brick'})
        self.assertIsNotNone(g.trade_offer)
        g.action(2,'player_trade_accept',{})
        self.assertIsNone(g.trade_offer)
        self.assertEqual(g.players[1].resources['Wood'],3)
        self.assertEqual(g.players[2].resources['Wheat'],2)
    def test_public_trade_supports_multiple_private_counters(self):
        g=self.g;g.player_trading=True;g.players[1].resources['Wheat']=1;g.players[2].resources.update(Brick=2,Wood=1);g.players[3].resources['Wood']=1
        g.action(1,'player_trade_offer',{'target':None,'give':{'Wheat':1},'receive':{'Wood':1}})
        self.assertTrue(g.snapshot(3)['trade_offer']['broadcast'])
        g.action(2,'player_trade_counter',{'give':{'Brick':2},'receive':{'Wheat':1}})
        g.action(3,'player_trade_counter',{'give':{'Wood':1},'receive':{'Wheat':1}})
        offers=g.snapshot(1)['trade_offers']
        self.assertEqual(len(offers),3)
        self.assertTrue(g.snapshot(3)['trade_offer']['can_respond'])
        self.assertEqual(len(g.snapshot(2)['trade_offers']),2)
        counter=next(x for x in offers if x['proposer']==2)
        with self.assertRaisesRegex(ValueError,'not eligible'):
            g.action(3,'player_trade_accept',{'offer_id':counter['id']})
        g.action(1,'player_trade_accept',{'offer_id':counter['id']})
        self.assertEqual(g.players[1].resources['Brick'],2)
        self.assertEqual(g.players[2].resources['Wheat'],1)
        self.assertIsNone(g.trade_offer)
        self.assertFalse(g.trade_counters)
    def test_player_trade_validates_resource_bundles_and_rejects_ai(self):
        g=self.g;g.player_trading=True;g.players[1].resources['Wheat']=1;g.players[2].resources['Wood']=1
        with self.assertRaisesRegex(ValueError,'valid resource'):
            g.action(1,'player_trade_offer',{'target':2,'give':{'Invalid':1},'receive':{'Wood':1}})
        g.players[2].is_ai_slot=True
        with self.assertRaisesRegex(ValueError,'AI factions'):
            g.action(2,'player_trade_offer',{'target':1,'give':{'Wood':1},'receive':{'Wheat':1}})
    def test_player_trade_does_not_stop_ai_turn_progression(self):
        g=self.g;g.player_trading=True;g.players[0].is_ai_slot=True;g.players[1].resources['Wheat']=1;g.players[2].resources['Wood']=1
        g.action(1,'player_trade_offer',{'target':2,'give':{'Wheat':1},'receive':{'Wood':1}})
        phase=g.phase;herds=g.total_herds(0)
        g.ai_step()
        self.assertNotEqual(g.phase,phase);self.assertGreaterEqual(g.total_herds(0),herds)
        self.assertIsNotNone(g.trade_offer)
    def test_trade_opt_out_excludes_players_and_closes_their_offers(self):
        g=self.g;g.player_trading=True;g.players[1].resources['Wheat']=1;g.players[2].resources['Wood']=1
        g.action(2,'player_trade_preference',{'enabled':False})
        self.assertFalse(g.snapshot(1)['players'][2]['trading_enabled'])
        with self.assertRaises(ValueError):
            g.action(1,'player_trade_offer',{'target':2,'give':{'Wheat':1},'receive':{'Wood':1}})
        g.action(1,'player_trade_offer',{'target':None,'give':{'Wheat':1},'receive':{'Wood':1}})
        self.assertFalse(g.snapshot(2)['trade_offers'])
        with self.assertRaisesRegex(ValueError,'not eligible'):
            g.action(2,'player_trade_accept',{})
        g.action(1,'player_trade_preference',{'enabled':False})
        self.assertIsNone(g.trade_offer)
        g.action(2,'player_trade_preference',{'enabled':True})
        self.assertTrue(g.snapshot(2)['players'][2]['trading_enabled'])
    def test_trade_expires_when_a_participant_starts_their_turn(self):
        g=self.g;g.player_trading=True;g.players[1].resources['Wheat']=1
        g.action(1,'player_trade_offer',{'target':2,'give':{'Wheat':1},'receive':{'Wood':1}})
        g.advance_turn()
        self.assertEqual(g.current_player_index,1)
        self.assertIsNone(g.trade_offer)
    def test_public_declines_are_individual_and_close_when_exhausted(self):
        g=self.g;g.player_trading=True;g.players[1].resources['Wheat']=1;g.players[3].resources['Wood']=1
        g.action(1,'player_trade_offer',{'target':None,'give':{'Wheat':1},'receive':{'Wood':1}})
        g.action(2,'player_trade_reject',{})
        self.assertTrue(g.snapshot(2)['trade_offer']['declined'])
        self.assertFalse(g.snapshot(2)['trade_offer']['can_respond'])
        self.assertTrue(g.snapshot(3)['trade_offer']['can_respond'])
        g.action(3,'player_trade_accept',{})
        self.assertEqual(g.players[3].resources['Wheat'],1)
        self.assertIsNone(g.trade_offer)
        g.action(1,'player_trade_offer',{'target':None,'give':{'Wood':1},'receive':{'Wheat':1}})
        g.action(2,'player_trade_reject',{});g.action(3,'player_trade_reject',{})
        self.assertIsNone(g.trade_offer)
    def test_trading_disabled_by_default_and_ai_responses_depend_on_difficulty(self):
        g=self.g;g.players[1].resources['Wheat']=1;g.players[2].resources.update(Wheat=3,Wood=1);g.players[2].is_ai_slot=True
        offer={'target':2,'give':{'Wheat':1},'receive':{'Wood':1}}
        with self.assertRaisesRegex(ValueError,'disabled'):g.action(1,'player_trade_offer',offer)
        g.player_trading=True;g.ai_difficulty='easy';g.action(1,'player_trade_offer',offer);g.ai_step()
        self.assertEqual(g.players[2].resources['Wheat'],4)
        g.players[1].resources.update(Wheat=1,Wood=0);g.players[2].resources.update(Wheat=3,Wood=1)
        g.ai_difficulty='hard';g.action(1,'player_trade_offer',offer);g.ai_step()
        self.assertEqual(g.players[2].resources['Wood'],1)
        self.assertIsNone(g.trade_offer)
    def test_ai_counter_does_not_close_or_repeat_public_offer(self):
        g=self.g;g.player_trading=True;g.ai_difficulty='easy';g.players[1].resources['Wheat']=2;g.players[2].resources['Wood']=3;g.players[2].is_ai_slot=True
        g.action(1,'player_trade_offer',{'target':None,'give':{'Wheat':2},'receive':{'Wood':3}})
        g.ai_step()
        self.assertTrue(g.trade_offer['broadcast'])
        self.assertEqual(len(g.trade_counters),1)
        self.assertFalse(g.trade_can_respond(2,g.trade_offer))
        self.assertFalse(g.trade_ai_pending())
        counter=g.snapshot(1)['trade_offers'][1]
        g.action(1,'player_trade_accept',{'offer_id':counter['id']})
        self.assertIsNone(g.trade_offer)
    def test_ai_initiates_off_turn_once(self):
        g=self.g;g.player_trading=True;g.players[1].is_ai_slot=True;g.players[1].resources['Wheat']=3;g.players[2].resources['Wood']=2
        g.ai_step()
        offer=g.trade_offer
        self.assertEqual(offer['proposer'],1)
        self.assertNotEqual(offer['target'],g.current_player_index)
        target=offer['target']
        self.assertFalse(g.players[target].is_ai_slot)
        g.action(target,'player_trade_reject',{})
        self.assertFalse(g.trade_ai_pending())
    def test_ai_can_accept_a_counteroffer_to_its_own_trade(self):
        g=self.g;g.player_trading=True;g.players[1].is_ai_slot=True;g.players[1].resources['Wheat']=3;g.players[2].resources['Wood']=1
        with patch('engine.random.choice',return_value=2):g.ai_step()
        offer=g.trade_offer
        self.assertEqual((offer['give'],offer['receive']),({'Wheat':1},{'Wood':1}))
        g.action(2,'player_trade_counter',{'give':{'Wood':1},'receive':{'Wheat':1}})
        self.assertTrue(g.trade_ai_pending())
        g.ai_step()
        self.assertIsNone(g.trade_offer)
        self.assertEqual(g.players[1].resources['Wood'],1)
        self.assertEqual(g.players[2].resources['Wheat'],1)
    def test_spectator_battle_report_is_read_only_and_shows_human_casualties(self):
        g=self.g;self.c.human_token=2;self.c.add_herds(0,1);g.begin_battle(0,self.c,None,self.a)
        with patch.object(g,'roll_combat_dice',side_effect=[(['Hit'],1),(['Blank','Blank'],0)]):g.combat_exchange(0,self.c,None,self.a)
        participant=g.snapshot(0)['battle'];spectator=g.snapshot(2)
        self.assertEqual((participant['humans_before'],participant['humans_after']),(2,1))
        self.assertEqual({p['id'] for p in participant['properties_before']},{'0,0','0,1'})
        before={p['id']:p for p in participant['properties_before']}
        after={p['id']:p for p in participant['properties_after']}
        self.assertIsNone(before['0,1']['owner'])
        self.assertEqual(before['0,1']['healthy'][0],1)
        self.assertEqual(after['0,1']['humans'],1)
        self.assertEqual(spectator['battle']['id'],participant['id'])
        self.assertNotIn('my_role',spectator['battle_flow'])
        self.assertNotIn('my_ready',spectator['battle_flow'])
    def test_battle_property_snapshot_keeps_defender_ownership_and_hides_other_humans(self):
        g=self.g;self.a.human_token=3;self.b.add_herds(0,5)
        g.begin_battle(0,self.b,1,self.a)
        before={p['id']:p for p in g.battle_context['properties_before']}
        self.assertEqual(before['1,0']['owner'],1)
        self.assertEqual(before['0,0']['humans'],'?')
    def test_combatant_can_choose_between_wounding_and_killing_injured_herd(self):
        g=self.g;self.prepare();self.b.healthy_herds={};self.b.injured_herds={1:1};self.b.add_herds(1,1,healthy=True);self.b.add_herds(0,1)
        g.begin_battle(0,self.b,1,self.a)
        with patch.object(g,'roll_combat_dice',side_effect=[(['Hit'],1),(['Blank','Blank'],0)]):
            g.combat_exchange(0,self.b,1,self.a)
        event=g.snapshot(1)['event']
        self.assertEqual(event['kind'],'battle_damage')
        self.assertEqual(len(event['options']),2)
        wounded=next(i for i,x in enumerate(event['options']) if x['wounded']==1)
        g.action(1,'react',{'allocation':str(wounded)})
        self.assertEqual((self.b.healthy_herds.get(1,0),self.b.injured_herds.get(1,0)),(0,2))
        self.assertEqual(g.snapshot(1)['battle']['defender_damage']['wounded'],1)
    def test_attacker_assigns_defender_damage_and_unambiguous_damage_is_automatic(self):
        g=self.g;self.prepare();self.b.add_herds(0,1);self.b.add_herds(0,1,healthy=False)
        g.begin_battle(0,self.b,1,self.a)
        with patch.object(g,'roll_combat_dice',side_effect=[(['Blank','Blank'],0),(['Hit','Blank'],1)]):
            g.combat_exchange(0,self.b,1,self.a)
        event=g.snapshot(0)['event']
        self.assertEqual((event['kind'],event['damage']),('battle_damage',1))
        wounded=next(i for i,x in enumerate(event['options']) if x['wounded']==1)
        g.action(0,'react',{'allocation':str(wounded)})
        self.assertEqual((self.b.healthy_herds.get(0,0),self.b.injured_herds.get(0,0)),(0,2))
        self.assertEqual(g.snapshot(0)['battle']['defense_damage'],1)
        self.assertEqual(g.snapshot(0)['battle']['attacker_damage']['wounded'],1)
    def test_attacker_confirms_unambiguous_damage(self):
        g=self.g;self.prepare();self.b.add_herds(0,1)
        g.begin_battle(0,self.b,1,self.a)
        with patch.object(g,'roll_combat_dice',side_effect=[(['Blank'],0),(['Hit','Blank'],1)]):
            g.combat_exchange(0,self.b,1,self.a)
        self.assertEqual(g.snapshot(0)['event']['kind'],'battle_damage')
        g.action(0,'react',{'allocation':'0'})
        self.assertEqual((self.b.healthy_herds.get(0,0),self.b.injured_herds.get(0,0)),(0,1))
        self.assertEqual(g.snapshot(0)['battle']['attacker_damage']['wounded'],1)
    def test_ai_difficulty_changes_attack_choices(self):
        g=self.g;self.prepare()
        self.b.healthy_herds={1:5};self.a.healthy_herds={0:2}
        with patch.object(g,'controlled_by',return_value=[self.a]), patch.object(g,'movement_targets',return_value=[self.b]), patch('engine.random.random',return_value=0):
            g.ai_difficulty='normal'
            self.assertIsNotNone(g.ai_choose_move_or_attack(0))
            g.ai_difficulty='hard'
            self.assertIsNone(g.ai_choose_move_or_attack(0))
            self.a.healthy_herds={0:8};self.b.healthy_herds={1:2};g.ready[self.a]=[8,0]
            self.assertEqual(g.ai_choose_move_or_attack(0)[2],7)
            g.ai_difficulty='normal'
            self.assertEqual(g.ai_choose_move_or_attack(0)[2],5)
        with self.assertRaisesRegex(ValueError,'AI difficulty'):
            Game({'Cows':'Host'},ai_difficulty='invalid')
    def test_lethal_damage_requires_confirmation(self):
        g=self.g;self.prepare();self.b.healthy_herds={};self.b.injured_herds={1:1};self.b.add_herds(0,1)
        g.begin_battle(0,self.b,1,self.a)
        with patch.object(g,'roll_combat_dice',side_effect=[(['Hit'],1),(['Blank'],0)]):
            g.combat_exchange(0,self.b,1,self.a)
        self.assertEqual(g.snapshot(1)['event']['kind'],'battle_damage')
        g.action(1,'react',{'allocation':'0'})
        self.assertEqual(g.snapshot(1)['battle']['outcome'],'victory')
        self.assertEqual(g.snapshot(1)['battle']['defender_damage']['killed_injured'],1)
    def test_turn_order(self):
        g=self.g
        with self.assertRaises(ValueError):g.action(1,'prepare',{})
        self.prepare()
        with self.assertRaises(ValueError):g.action(0,'prepare',{})
        with patch('engine.random.choices',return_value=['Wild','Wild']):g.action(0,'roll_resources',{})
        with self.assertRaises(ValueError):g.action(0,'resolve_wild',{'choices':['Wood','Wheat']})
        g.action(0,'resolve_wild',{'choices':['Wood','Wood']});self.assertEqual(g.phase,'Discard')
        g.action(0,'end_turn',{});self.assertEqual(g.current_player_index,1)
    def test_wild_roll_benefits_include_parasitic_adjacent_resources(self):
        g=self.g;g.players[0].mutation='Parasitic';self.a.resource='Wheat';self.b.resource='Wood';g.pending_dice=['Wild']
        benefits=g.snapshot(0)['wild_benefits']
        self.assertEqual(benefits['Wheat'],1)
        self.assertEqual(benefits['Wood'],1)
        self.assertEqual(benefits['Plutonium'],0)
        self.assertIsNone(g.snapshot(1)['wild_benefits'])
    def test_resource_roll_notice_reports_each_players_actual_gains(self):
        g=self.g;self.a.resource='Wheat';self.b.resource='Wood';g.players[2].mutation='Lucky'
        with patch('engine.random.choice',return_value='Brick'):
            g.finish_production(['Wheat','Wild'],['Wheat','Wood'])
        notices=[g.snapshot(i)['roll_notice'] for i in range(3)]
        self.assertEqual(notices[0],notices[1])
        self.assertEqual(notices[1],notices[2])
        self.assertEqual(notices[0]['dice'],['Wheat','Wild'])
        self.assertEqual(notices[0]['resolved'],['Wheat','Wood'])
        players={p['index']:p for p in notices[0]['players']}
        self.assertEqual(players[0]['gains'],{'Wheat':1})
        self.assertEqual(players[1]['gains'],{'Wood':1})
        self.assertEqual(players[2]['gains'],{'Brick':1})
        self.assertEqual(players[2]['lucky_bonus'],{'Brick':1})
    def test_zombie_own_losses_retreat(self):
        g=self.g;self.prepare('Zombie');self.c.human_token=1;self.a.healthy_herds[0]=1;self.a.injured_herds[0]=1;g.reset_ready(0)
        with patch.object(g,'roll_combat_dice',side_effect=[(['Blank','Blank'],0),(['Hit'],1)]):g.action(0,'move',{'source':'0,0','target':'0,1','count':2})
        damage=g.events[-1];allocation=next(i for i,option in enumerate(damage['options']) if option['killed_injured']==1)
        g.action(0,'react',{'allocation':str(allocation)});g.battle_action(0,'battle_ready',{'choice':'retreat'})
        self.assertEqual(self.a.total_herds(0),2);self.assertEqual(self.a.injured_herds[0],1);self.assertEqual(self.c.total_herds(0),0);self.assertEqual(self.c.human_token,1)
    def test_zombie_does_not_raise_enemies_or_survive_nuke(self):
        g=self.g;self.prepare('Zombie');self.c.human_token=1
        with patch.object(g,'roll_combat_dice',side_effect=[(['Hit'],1),(['Blank'],0)]):g.action(0,'move',{'source':'0,0','target':'0,1','count':1})
        self.assertEqual(self.c.total_herds(0),1);self.assertIsNone(self.c.human_token)
        self.c.healthy_herds={};self.c.injured_herds={0:1};g.apply_nuke_damage(self.c,1);self.assertEqual(self.c.total_herds(0),0)
    def test_zombie_defender_retreat(self):
        g=self.g;self.prepare();g.players[1].mutation='Zombie';self.b.healthy_herds={};self.b.injured_herds={1:1};self.c.add_herds(1,1)
        with patch.object(g,'roll_combat_dice',side_effect=[(['Hit'],1),(['Blank'],0)]):g.action(0,'move',{'source':'0,0','target':'1,0','count':1})
        g.action(1,'react',{'allocation':'0'})
        self.assertEqual(self.c.injured_herds[1],1);self.assertEqual(self.b.controlling_player(),0);self.assertEqual(g.total_herds(1),2)
    def test_adorable_coexistence_and_defense(self):
        g=self.g;self.prepare('Adorable');self.c.human_token=3
        with patch.object(g,'roll_combat_dice',side_effect=AssertionError('peaceful entry should not roll')):g.action(0,'move',{'source':'0,0','target':'0,1','count':1})
        self.assertEqual(self.c.human_token,3);self.assertEqual(self.c.controlling_player(),0)
        self.assertEqual(next(r for r in g.snapshot(0)['regions'] if r['id']=='0,1')['humans'],3)
        self.assertEqual(next(r for r in g.snapshot(1)['regions'] if r['id']=='0,1')['humans'],'?')
        self.c.add_herds(1,1)
        with patch.object(g,'roll_combat_dice',side_effect=[(['Farmer'],0),(['Blank']*4,0)]) as roll:g.resolve_combat(1,self.c,0,self.b)
        self.assertEqual(roll.call_args_list[1].args,(4,));self.assertEqual(self.c.human_token,2)
    def test_blue_blooded_setup(self):
        g=self.g;r=self.d;g.place_starting_building_and_herds(2,r)
        self.assertEqual(r.armory_owner,2);self.assertIsNone(r.barn_owner);self.assertEqual(r.total_herds(2),3)
        g.perform_preparation(2);self.assertEqual(r.total_herds(2),4)
    def test_armory_and_barn_each_recruit_one_herd(self):
        g=self.g
        g.players[0].mutation='Blue-Blooded'
        g.perform_preparation(0)
        armory=g.region('0,0')
        armory.barn_owner=None
        armory.armory_owner=0
        armory.healthy_herds={0:0}
        barn=g.region('-1,0')
        barn.barn_owner=0
        barn.armory_owner=None
        barn.healthy_herds={0:0}
        g.perform_preparation(0)
        self.assertEqual(armory.healthy_herds.get(0,0),1)
        self.assertEqual(barn.healthy_herds.get(0,0),1)
    def test_preparation_recruits_at_occupied_and_empty_barns(self):
        g=self.g
        self.d.barn_owner=0
        g.action(0,'prepare',{})
        self.assertEqual(self.a.total_herds(0),3)
        self.assertEqual(self.d.total_herds(0),1)
    def test_prepare_adds_one_herd_at_each_building_and_reports_the_count(self):
        g=self.g
        self.c.armory_owner=0
        self.d.barn_owner=0
        g.action(0,'prepare',{})
        self.assertEqual(self.a.total_herds(0),3)
        self.assertEqual(self.c.total_herds(0),1)
        self.assertEqual(self.d.total_herds(0),1)
        self.assertIn('3 herds recruited',g.status)
    def test_turn_start_scores_controlled_turmoil_only(self):
        g=self.g
        self.a.turmoil=True;self.b.turmoil=True;self.c.turmoil=True
        g.begin_player_turn()
        self.assertEqual(g.players[0].vp_tokens,1)
        self.assertFalse(self.a.turmoil)
        self.assertTrue(self.b.turmoil)
        self.assertTrue(self.c.turmoil)
        self.assertIn('earned 1 conquest VP',g.turn_log[-1])
        g.perform_preparation(0)
        self.assertEqual(g.players[0].vp_tokens,1)
        self.assertTrue(self.c.turmoil)
    def test_post_nuke_conquest_places_turmoil_without_immediate_vp(self):
        g=self.g;self.prepare()
        self.b.healthy_herds={};self.b.injured_herds={};self.b.barn_owner=None;self.b.armory_owner=None
        g.action(0,'move',{'source':'0,0','target':'1,0','count':1})
        self.assertEqual(g.players[0].vp_tokens,0)
        self.assertTrue(self.b.turmoil)
        self.assertIn('1 VP awaits',g.status)
    def test_post_nuke_conquest_preserves_pending_turmoil(self):
        g=self.g;self.prepare()
        self.b.healthy_herds={};self.b.injured_herds={};self.b.barn_owner=None;self.b.armory_owner=None;self.b.turmoil=True
        g.action(0,'move',{'source':'0,0','target':'1,0','count':1})
        self.assertEqual(g.players[0].vp_tokens,0)
        self.assertIn('Turmoil already present',g.status)
        self.assertTrue(self.b.turmoil)
    def test_battle_conquest_wins_only_at_next_turn_start(self):
        for target in (10,20):
            with self.subTest(target=target):
                self.setUp()
                g=self.g
                g.target_vp=target;g.players[0].vp_tokens=target-2
                self.prepare()
                self.b.healthy_herds={};self.b.injured_herds={1:1}
                with patch.object(g,'roll_combat_dice',side_effect=[(['Hit'],1),(['Blank'],0)]):
                    g.action(0,'start_battle',{'target':'1,0','forces':[{'source':'0,0','count':1}]})
                g.action(1,'react',{'allocation':'0'})
                g.action(0,'battle_close',{})
                self.assertEqual(g.players[0].vp_tokens,target-2)
                self.assertTrue(self.b.turmoil)
                self.assertFalse(g.game_over)
                for _ in range(4): g.advance_turn()
                self.assertEqual(g.players[0].vp_tokens,target-1)
                self.assertFalse(self.b.turmoil)
                self.assertTrue(g.game_over)
                self.assertEqual(g.winner,0)
    def test_recaptured_turmoil_scores_for_current_controller(self):
        g=self.g;self.c.add_herds(1,1);self.prepare()
        self.b.healthy_herds={};self.b.barn_owner=1
        g.action(0,'move',{'source':'0,0','target':'1,0','count':1})
        g.advance_turn()
        self.assertEqual(g.current_player_index,1)
        self.assertEqual(g.players[1].vp_tokens,0)
        g.action(1,'prepare',{})
        self.b.healthy_herds={};self.b.injured_herds={0:1}
        with patch.object(g,'roll_combat_dice',side_effect=[(['Hit'],1),(['Blank'],0)]):
            g.action(1,'start_battle',{'target':'1,0','forces':[{'source':'0,1','count':1}]})
        g.action(0,'react',{'allocation':'0'})
        g.action(1,'battle_close',{})
        for _ in range(3): g.advance_turn()
        self.assertEqual(g.players[0].vp_tokens,0)
        self.assertTrue(self.b.turmoil)
        g.advance_turn()
        self.assertEqual(g.players[1].vp_tokens,1)
        self.assertFalse(self.b.turmoil)
    def test_round_initiative_scores_when_next_turn_actually_starts(self):
        g=self.g;g.turn_order_mode='each_round';g.current_player_index=3
        self.b.turmoil=True;g.players[1].vp_tokens=8
        g.advance_turn()
        self.assertIsNotNone(g.round_roll)
        self.assertEqual(g.players[1].vp_tokens,8)
        with patch('engine.random.randint',side_effect=[3,1,4,5]):
            for idx in range(4): g.action(idx,'round_roll',{})
        self.assertEqual(g.current_player_index,1)
        self.assertEqual(g.players[1].vp_tokens,9)
        self.assertFalse(self.b.turmoil)
        self.assertTrue(g.game_over)
        self.assertEqual(g.winner,1)
    def test_nukiest_vp_award_tracks_the_leader_without_stale_ties(self):
        g=self.g;self.prepare('Deranged');p=g.players[0];p.resources['Wheat']=4
        g.action(0,'build_nuke',{'payment':{'Wheat':4}})
        self.assertEqual(g.nukiest_owner,0)
        self.assertEqual(g.visible_vp(0),2)
        p.nuke_tokens_unspent=0;g.update_nukiest()
        self.assertEqual(g.visible_vp(0),2)
        g.players[1].nuke_tokens_total=1;g.update_nukiest()
        self.assertEqual(g.nukiest_owner,0)
        g.players[1].nuke_tokens_total=2;g.update_nukiest()
        self.assertEqual(g.nukiest_owner,1)
        g.players[2].nuke_tokens_total=2;g.update_nukiest()
        self.assertEqual(g.nukiest_owner,1)
        g.players[1].nuke_tokens_total=1;g.players[3].nuke_tokens_total=2;g.update_nukiest()
        self.assertEqual(g.nukiest_owner,2)
        self.assertEqual(g.visible_vp(1),1)
    def test_tied_nukiest_without_an_incumbent_uses_first_leader(self):
        g=self.g
        g.players[0].nuke_tokens_total=2;g.players[1].nuke_tokens_total=2
        g.update_nukiest()
        self.assertEqual(g.nukiest_owner,0)
        self.assertEqual(g.visible_vp(0),2)
    def test_snapshot_reports_spent_nuke_tokens(self):
        g=self.g;p=g.players[0]
        p.nuke_tokens_total=3;p.nuke_tokens_unspent=1
        player=next(x for x in g.snapshot(0)['players'] if x['species']==p.species)
        self.assertEqual((player['nukes'],player['nukes_used'],player['nuke_total']),(1,2,3))
    def test_snapshot_vp_breakdown_excludes_hidden_spy_cards(self):
        g=self.g;p=g.players[0]
        self.d.armory_owner=0;p.vp_tokens=2;p.nuke_tokens_total=1;p.played_spy_vp=[VP_CARDS[0]]
        g.update_nukiest()
        player=next(x for x in g.snapshot(0)['players'] if x['species']==p.species)
        self.assertEqual(player['vp'],7)
        self.assertEqual(player['vp_breakdown'],{'barns':1,'armories':1,'conquest_tokens':2,'nukiest_award':1})
        self.assertNotIn('spy',player['vp_breakdown'])
    def test_map_shapes_are_distinct_symmetric_and_have_four_start_sites(self):
        self.assertEqual([shape[0] for shape in MAP_SHAPES],['Rhombus','Circle','Rectangle','Island'])
        self.assertEqual(MAP_SHAPE_COUNT,4)
        self.assertEqual(len({shape[1] for shape in MAP_SHAPES}),MAP_SHAPE_COUNT)
        for index,(_,coords,starts) in enumerate(MAP_SHAPES):
            self.assertEqual(len(coords),25)
            self.assertEqual(len(set(coords)),25)
            self.assertEqual(set(coords),{(-q,-r) for q,r in coords})
            self.assertEqual(len(starts),4)
            self.assertEqual(len(set(starts)),4)
            self.assertTrue(set(starts).issubset(coords))
            terrain=Game.random_terrain()
            self.assertEqual([sum(kind==resource for kind in terrain) for resource in REGION_TYPES],[5]*5)
            game=Game({},terrain=terrain,map_shape_index=index)
            self.assertEqual([(r.q,r.r) for r in game.regions],list(coords))
            self.assertEqual(game.starting_coords(),list(starts))
    def test_island_map_preserves_core_resources_and_equal_peninsulas(self):
        terrain=Game.island_terrain()
        by_coordinate=dict(zip(MAP_SHAPES[3][1],terrain))
        self.assertEqual(len(ISLAND_CORE_COORDS),17)
        self.assertEqual(len(MAP_SHAPES[3][1]),25)
        for resource in ('Brick','Weapons','Plutonium'):
            self.assertEqual(sum(by_coordinate[coord][1]==resource for coord in ISLAND_CORE_COORDS),5)
        peninsula_patterns=[]
        for peninsula in ISLAND_PENINSULA_COORDS:
            peninsula_patterns.append(tuple(by_coordinate[coord][1] for coord in peninsula))
        self.assertEqual(peninsula_patterns,[('Wheat','Wood')]*4)
        self.assertEqual(set(Counter(kind[1] for kind in terrain).values()),{5})
    def test_invalid_map_shape_is_rejected(self):
        with self.assertRaises(ValueError): Game({},map_shape_index=MAP_SHAPE_COUNT)
    def test_armories_vp_and_other_bonuses_are_in_visible_score(self):
        g=self.g
        self.a.barn_owner=None;self.a.armory_owner=0
        g.players[0].vp_tokens=2;g.players[0].played_spy_vp=[VP_CARDS[0]]
        self.assertEqual(g.visible_vp(0),5)
    def test_undefended_enemy_building_can_be_occupied_without_battle(self):
        g=self.g;self.prepare()
        self.b.healthy_herds={1:0}
        self.b.barn_owner=1
        with patch.object(g,'roll_combat_dice',side_effect=AssertionError('undefended capture must not roll combat')):
            g.action(0,'start_battle',{'target':'1,0','forces':[{'source':'0,0','count':1}]})
        self.assertIsNone(g.battle_context)
        self.assertEqual(self.b.total_herds(0),1)
        self.assertEqual(self.b.controlling_player(),0)
        self.assertIsNone(self.b.barn_owner)
        self.assertEqual(g.players[0].vp_tokens,0)
        self.assertTrue(self.b.turmoil)
    def test_staged_capture_from_multiple_sources_raze_once_and_award_once(self):
        g=self.g;self.prepare();self.b.healthy_herds={1:0};self.b.armory_owner=1;self.c.add_herds(0,1);g.ready[self.c]=[1,0]
        g.action(0,'start_battle',{'target':'1,0','forces':[{'source':'0,0','count':1},{'source':'0,1','count':1}]})
        self.assertIsNone(g.battle_context)
        self.assertEqual(self.b.total_herds(0),2)
        self.assertEqual(self.b.controlling_player(),0)
        self.assertIsNone(self.b.armory_owner)
        self.assertEqual(g.players[0].vp_tokens,0)
        self.assertTrue(self.b.turmoil)
    def test_multiple_mutation_effects_are_available_together(self):
        g=self.g;self.prepare();p=g.players[0];p.mutation=['Lucky','Hyper-Intelligent']
        p.resources['Wheat']=2;p.resources['Wood']=2
        g.action(0,'trade',{'give':'Wheat','receive':'Brick'})
        self.assertEqual(p.resources['Wheat'],0)
        self.assertEqual(p.resources['Brick'],1)
        self.assertTrue(p.has_mutation('Lucky'))
        self.assertTrue(p.has_mutation('Hyper-Intelligent'))
    def test_mutation_selection_is_private_validated_and_returns_discards(self):
        slots={'Cows':'Cows','Sheep':'Sheep','Pigs':'Pigs','Chickens':'Chickens'}
        g=Game(slots,draft=True,mutation_count=2)
        with patch('engine.random.randint',side_effect=[1,2,3,4]):
            for idx in range(4):g.action(idx,'setup_roll',{})
        for idx in range(4):
            q,r=g.starting_coords()[idx]
            g.action(idx,'setup_choose',{'region':f'{q},{r}'})
        first=g.snapshot(0)['setup']['mutation_offer']
        self.assertEqual(len(first),3)
        self.assertIsNone(g.snapshot(1)['setup']['mutation_offer'])
        self.assertIsNone(g.snapshot(None)['setup']['mutation_offer'])
        for invalid in ([],first,[first[0],first[0]],[first[0],'Not a mutation'],None):
            with self.subTest(invalid=invalid),self.assertRaises(ValueError):
                g.action(0,'mutation_choose',{'mutations':invalid})
        with self.assertRaises(ValueError):
            g.action(1,'mutation_choose',{'mutations':first[:2]})
        def draw_next(available,count):
            self.assertIn(first[2],available)
            self.assertTrue(set(first[:2]).isdisjoint(available))
            return list(available)[:count]
        with patch('engine.random.sample',side_effect=draw_next):
            g.action(0,'mutation_choose',{'mutations':first[:2]})
        self.assertEqual(g.players[0].mutation,first[:2])
        for idx in range(1,4):
            offer=g.snapshot(idx)['setup']['mutation_offer']
            self.assertEqual(len(offer),3)
            self.assertFalse(set(offer)&{name for p in g.players[:idx] for name in g.mutation_names(p)})
            g.action(idx,'mutation_choose',{'mutations':offer[:2]})
        self.assertIsNone(g.setup)
        self.assertEqual(len({name for p in g.players for name in g.mutation_names(p)}),8)
    def test_default_mutation_choice_and_ai_takeover(self):
        g=Game({'Cows':'Host'},draft=True,factions=['Cows','Sheep'])
        with patch('engine.random.randint',return_value=1):
            g.setup['stage']='choose';g.setup['order']=[0,1];g.setup['pending']=[]
            g.action(0,'setup_choose',{'region':'-2,-2'})
        offer=g.snapshot(0)['setup']['mutation_offer']
        self.assertEqual(len(offer),2)
        g.players[0].is_ai_slot=True
        g.advance_setup()
        self.assertIsNone(g.setup)
        self.assertIn(g.players[0].mutation,offer)
        self.assertNotEqual(g.players[0].mutation,g.players[1].mutation)
    def test_duplicate_mutations_allowed_between_factions(self):
        g=Game({'Cows':'Host','Sheep':'Guest'},draft=True,mutation_count=4,allow_duplicate_mutations=True,factions=['Cows','Sheep'])
        g.setup.update(stage='choose',order=[0,1],pending=[])
        with patch('engine.random.sample',side_effect=lambda population,k:list(population)[:k]):
            for idx in range(2):
                q,r=g.starting_coords()[idx]
                g.action(idx,'setup_choose',{'region':f'{q},{r}'})
            first=g.setup['mutation_offer'][:4]
            g.action(0,'mutation_choose',{'mutations':first})
            self.assertEqual(g.setup['mutation_offer'],MUTATIONS[:5])
            g.action(1,'mutation_choose',{'mutations':first})
        self.assertEqual(g.players[0].mutation,g.players[1].mutation)
    def test_double_roll_tiebreak_and_mutation_swap_requires_acceptance(self):
        slots={'Cows':'Cows','Sheep':'Sheep','Pigs':'Pigs','Chickens':'Chickens'}
        g=Game(slots,draft=True,mutation_count=2,double_mutation_switch=True)
        rolls=iter([1,1,1,1,1,3,1,5,2,3,3,3])
        with patch('engine.random.randint',side_effect=lambda a,b:next(rolls)):
            for idx in range(4):g.action(idx,'setup_roll',{})
            self.assertEqual(g.setup['pending'],[0,1])
            g.action(0,'setup_roll',{});g.action(1,'setup_roll',{})
        self.assertEqual(g.setup['stage'],'choose')
        self.assertEqual(g.setup['doubles'],[0,1])
        self.assertEqual(g.setup['order'],[0,1,2,3])
        for idx in g.setup['order']:
            g.action(idx,'setup_choose',{'region':f'{g.starting_coords()[idx][0]},{g.starting_coords()[idx][1]}'})
        choose_mutations(g)
        self.assertEqual(g.setup['stage'],'mutation_switch')
        proposer_mutation=g.mutation_names(g.players[0])[0]
        target_mutation=g.mutation_names(g.players[2])[0]
        g.action(0,'mutation_switch',{'choice':'player','mutation':proposer_mutation,'target':2,'target_mutation':target_mutation})
        with self.assertRaisesRegex(ValueError,'accept or decline'):
            g.action(1,'mutation_switch',{'choice':'keep'})
        g.action(2,'mutation_switch_response',{'choice':'accept'})
        self.assertIn(target_mutation,g.mutation_names(g.players[0]))
        self.assertIn(proposer_mutation,g.mutation_names(g.players[2]))
        self.assertEqual(g.setup['switch_pending'],[1])
        g.action(1,'mutation_switch',{'choice':'keep'})
        self.assertIsNone(g.setup)
    def test_double_roll_bank_switch_draws_an_unassigned_mutation(self):
        slots={'Cows':'Cows','Sheep':'Sheep','Pigs':'Pigs','Chickens':'Chickens'}
        g=Game(slots,draft=True,double_mutation_switch=True)
        rolls=iter([2,2,1,2,2,3,1,5])
        with patch('engine.random.randint',side_effect=lambda a,b:next(rolls)):
            for idx in range(4):g.action(idx,'setup_roll',{})
        for idx in g.setup['order']:
            g.action(idx,'setup_choose',{'region':f'{g.starting_coords()[idx][0]},{g.starting_coords()[idx][1]}'})
        choose_mutations(g)
        old=g.players[0].mutation;available=next(name for name in MUTATIONS if all(name not in g.mutation_names(p) for p in g.players))
        with patch('engine.random.choice',side_effect=lambda values:available if available in values else values[0]):
            g.action(0,'mutation_switch',{'choice':'bank','mutation':old})
        self.assertEqual(g.players[0].mutation,available)
        self.assertIsNone(g.setup)
    def test_undefended_capture_in_turmoil_does_not_award_a_second_vp(self):
        g=self.g;self.prepare()
        self.b.healthy_herds={1:0};self.b.barn_owner=1;self.b.turmoil=True
        g.action(0,'move',{'source':'0,0','target':'1,0','count':1})
        self.assertEqual(g.players[0].vp_tokens,0)
        self.assertIn('Turmoil already present',g.status)
    def test_deranged_payments(self):
        self.prepare('Deranged');g=self.g;p=g.players[0];p.resources['Wheat']=7
        with self.assertRaises(ValueError):g.action(0,'buy_spy',{'payment':{'Wheat':2}})
        self.assertEqual(p.resources['Wheat'],7);g.action(0,'buy_spy',{'payment':{'Wheat':3}});self.assertEqual(p.resources['Wheat'],4)
        g.action(0,'build_nuke',{'payment':{'Wheat':4}});self.assertEqual(p.resources['Wheat'],0)
    def test_flying_redistribution_and_action_limits(self):
        self.c.add_herds(0,1);self.prepare('Flying');g=self.g
        g.action(0,'redistribute',{'source':'0,0','target':'0,1','count':2});self.assertEqual(self.c.total_herds(0),3)
        g.action(0,'move',{'source':'0,1','target':'-1,1','count':3})
        with self.assertRaises(ValueError):g.action(0,'move',{'source':'-1,1','target':'-1,0','count':1})
        with self.assertRaises(ValueError):g.action(0,'redistribute',{'source':'0,0','target':'-1,1','count':1})
    def test_hyper_intelligent_payment_and_trade(self):
        self.prepare('Hyper-Intelligent');g=self.g;p=g.players[0];p.resources['Wood']=6
        g.action(0,'build_nuke',{'payment':{'Wood':4}});self.assertEqual(p.resources['Wood'],2)
        g.action(0,'trade',{'give':'Wood','receive':'Weapons'});self.assertEqual(p.resources['Wood'],0);self.assertEqual(p.resources['Weapons'],1)
        p.resources.update(Wheat=1,Wood=1);g.action(0,'buy_spy',{'payment':SPY_COST});self.assertEqual(p.resources['Wood'],0)
    def test_insecure_setup_and_other_turn(self):
        g=self.g;g.players[2].mutation='Insecure';g.place_starting_building_and_herds(2,self.d);self.assertEqual(g.players[2].resources['Plutonium'],1)
        self.prepare();g.finish_production(['Wild','Wild'],['Wood','Wood']);self.assertEqual(g.events[-1]['idx'],2)
        target=g.nuke_targets(2)[0];target.human_token=2
        with self.assertRaises(ValueError):g.action(0,'end_turn',{})
        g.action(2,'react',{'choice':'free','region':f'{target.q},{target.r}'});self.assertIsNone(target.human_token);self.assertEqual(g.players[2].nuke_tokens_total,0)
    def test_lucky_bonus_and_double_trigger(self):
        g=self.g;g.players[1].mutation='Lucky';self.prepare('Blue-Blooded');self.b.resource='Wood'
        with patch('engine.random.choice',return_value='Brick'):g.finish_production(['Wild','Wild'],['Wood','Wood'])
        self.assertEqual(g.players[1].resources['Wood'],2);self.assertEqual(g.players[1].resources['Brick'],2)
        g.players[0].mutation='Lucky';g.players[2].mutation='Insecure';self.d.add_herds(2,1);g.phase='Actions';g.action(0,'roll_resources',{'choices':['Wheat','Wheat']});self.assertEqual(g.events[-1]['idx'],2)
    def test_parasitic_no_duplicate_neighbors(self):
        g=self.g;self.c.add_herds(0,1);self.b.resource='Wood';self.a.resource=self.c.resource='Brick';self.prepare('Parasitic')
        g.finish_production(['Wood','Wood'],['Wood','Wood']);self.assertEqual(g.players[0].resources['Wood'],2);self.assertEqual(g.players[1].resources['Wood'],2)
    def test_radioactive_immune_both_nukes_and_exchange(self):
        g=self.g;self.prepare();g.players[1].mutation='Radioactive';self.b.add_herds(1,1,False);g.apply_nuke_damage(self.b,0)
        self.assertEqual(self.b.healthy_herds[1],2);self.assertEqual(self.b.injured_herds[1],1)
        self.give(0,'Pocket Nuke');g.action(0,'play_spy',{'card':'Pocket Nuke','region':'1,0'});self.assertEqual(self.b.total_herds(1),3)
        g.current_player_index=1;self.give(1,'Hacking');g.spy_deck=['Thievery'];g.action(1,'exchange_spy',{'card':'Hacking'});self.assertEqual(g.players[1].spy_cards,['Thievery'])
    def test_regenerative_combat_timing_and_exchange(self):
        g=self.g;self.a.add_herds(0,1,False);self.prepare('Regenerative');self.assertEqual(self.a.injured_herds[0],1)
        self.c.human_token=1;g.action(0,'move',{'source':'0,0','target':'0,1','count':4});self.assertEqual(g.events[-1]['kind'],'regen')
        with patch.object(g,'roll_combat_dice',side_effect=[(['Hit'],1),(['Hit'],1)]):g.action(0,'react',{'choice':'before'})
        g.action(0,'react',{'allocation':'0'})
        self.assertEqual(self.c.injured_herds[0],1);self.assertEqual(self.c.total_herds(0),4)
        if g.battle_context and g.battle_context['stage']=='round':g.action(0,'battle_ready',{'choice':'retreat'})
        if g.battle_context and g.battle_context['stage']=='summary':g.action(0,'battle_close',{})
        self.give(0,'Field Hospital');g.spy_deck=['Thievery'];g.action(0,'exchange_spy',{'card':'Field Hospital'});self.assertEqual(g.players[0].spy_cards,['Thievery'])
    def test_staged_battle_uses_multiple_adjacent_sources_and_private_ready_state(self):
        g=self.g;self.prepare();self.c.add_herds(0,3);g.ready[self.c]=[3,0]
        with patch.object(g,'roll_combat_dice',side_effect=[(['Blank']*3,0),(['Blank']*2,0),(['Blank']*3,0),(['Blank']*2,0)]):
            g.action(0,'start_battle',{'target':'1,0','forces':[{'source':'0,0','count':1},{'source':'0,1','count':2}]})
            self.assertEqual(g.battle_context['stage'],'round')
            self.assertEqual(g.battle_context['origins'],[(self.a,1,0),(self.c,2,0)])
            self.assertEqual(self.a.total_herds(0),2)
            self.assertEqual(self.c.total_herds(0),1)
            self.assertEqual(g.snapshot(0)['battle_flow']['my_role'],'attacker')
            g.action(0,'battle_ready',{'choice':'continue'})
            self.assertTrue(g.snapshot(1)['battle_flow']['ready']['0'])
            self.assertFalse(g.snapshot(1)['battle_flow']['ready']['1'])
            g.action(1,'battle_ready',{'choice':'ready'})
            self.assertEqual(g.battle_context['round'],2)
            g.action(0,'battle_ready',{'choice':'retreat','allocations':[{'region':'0,0','healthy':1,'injured':0},{'region':'0,1','healthy':2,'injured':0}]})
            g.action(1,'battle_ready',{'choice':'ready'})
        self.assertEqual(g.battle_context['stage'],'summary')
        self.assertEqual(self.a.total_herds(0),3)
        self.assertEqual(self.c.total_herds(0),3)
        self.assertEqual(sum(g.ready_herds(self.a,0)),2)
        self.assertEqual(sum(g.ready_herds(self.c,0)),1)
        self.assertFalse(any(e['kind']=='retaliate' for e in g.events))
        g.action(1,'battle_close',{})
        self.assertIsNone(g.battle_context)
    def test_checkpoint_resumes_pending_battle(self):
        g=self.g;self.prepare()
        with patch.object(g,'roll_combat_dice',side_effect=[(['Blank'],0),(['Blank'],0)]):
            g.action(0,'start_battle',{'target':'1,0','forces':[{'source':'0,0','count':1}]})
        restored=load_game(dump_game(g))
        self.assertEqual(restored.battle_context['stage'],'round')
        self.assertIs(restored.battle_context['region'],restored.region('1,0'))
        restored.action(0,'battle_ready',{'choice':'retreat','allocations':[{'region':'0,0','healthy':1,'injured':0}]})
        restored.action(1,'battle_ready',{'choice':'ready'})
        self.assertEqual(restored.battle_context['stage'],'summary')
    def test_staged_battle_validates_all_sources_before_moving_herds(self):
        g=self.g;self.prepare();self.c.add_herds(0,1);g.ready[self.c]=[1,0]
        with self.assertRaises(ValueError):
            g.action(0,'start_battle',{'target':'1,0','forces':[{'source':'0,0','count':1},{'source':'0,1','count':2}]})
        self.assertEqual(self.a.total_herds(0),3)
        self.assertEqual(self.c.total_herds(0),1)
        self.assertIsNone(g.battle_context)
    def test_both_combatants_apply_damage_before_deciding(self):
        g=self.g;self.prepare();self.b.add_herds(0,2);g.begin_battle(0,self.b,1,self.a)
        with patch.object(g,'roll_combat_dice',side_effect=[(['Hit','Blank'],1),(['Hit','Blank'],1)]):
            g.combat_exchange(0,self.b,1,self.a)
        self.assertEqual(g.snapshot(0)['battle_flow']['stage'],'damage')
        self.assertEqual(g.snapshot(0)['event']['idx'],0)
        with self.assertRaises(ValueError):g.action(1,'react',{'allocation':'0'})
        g.action(0,'react',{'allocation':'0'})
        self.assertEqual(g.snapshot(1)['event']['idx'],1)
        self.assertEqual(g.snapshot(1)['battle_flow']['stage'],'damage')
        g.action(1,'react',{'allocation':'0'})
        self.assertEqual(g.battle_context['stage'],'round')
        self.assertEqual(self.b.injured_herds[0],1)
        self.assertEqual(self.b.injured_herds[1],1)
    def test_damage_options_keep_distinct_unit_choices_with_same_survivors(self):
        g=self.g;self.b.healthy_herds={1:1};self.b.injured_herds={1:1}
        options=g.damage_allocations(1,self.b,2)
        self.assertTrue(any(x['killed_healthy']==1 and x['killed_injured']==0 for x in options))
        self.assertTrue(any(x['wounded']==1 and x['killed_injured']==1 for x in options))
    def test_defender_can_split_retreat_and_attacker_conquers(self):
        g=self.g;self.prepare();self.c.add_herds(1,1);other=g.region('2,0');other.add_herds(1,1);self.b.add_herds(0,1)
        g.begin_battle(0,self.b,1,self.a)
        with patch.object(g,'roll_combat_dice',side_effect=[(['Blank'],0),(['Blank','Blank'],0)]):g.combat_exchange(0,self.b,1,self.a)
        g.action(0,'battle_ready',{'choice':'continue'})
        with self.assertRaises(ValueError):
            g.action(1,'battle_ready',{'choice':'retreat','allocations':[{'region':'0,1','healthy':1,'injured':0}]})
        self.assertEqual(self.b.total_herds(1),2)
        g.action(1,'battle_ready',{'choice':'retreat','allocations':[{'region':'0,1','healthy':1,'injured':0},{'region':'2,0','healthy':1,'injured':0}]})
        self.assertEqual((self.c.total_herds(1),other.total_herds(1)),(2,2))
        self.assertEqual(self.b.controlling_player(),0)
        self.assertIsNone(self.b.barn_owner)
        self.assertEqual(g.players[0].vp_tokens,0)
        self.assertTrue(self.b.turmoil)
    def test_attacker_retreat_takes_precedence_over_defender_retreat(self):
        g=self.g;self.prepare();self.c.add_herds(1,1);self.b.add_herds(0,1)
        g.begin_battle(0,self.b,1,self.a)
        with patch.object(g,'roll_combat_dice',side_effect=[(['Blank'],0),(['Blank','Blank'],0)]):g.combat_exchange(0,self.b,1,self.a)
        g.action(1,'battle_ready',{'choice':'retreat','allocations':[{'region':'0,1','healthy':2,'injured':0}]})
        g.action(0,'battle_ready',{'choice':'retreat','allocations':[{'region':'0,0','healthy':1,'injured':0}]})
        self.assertEqual(self.b.total_herds(1),2)
        self.assertEqual(self.c.total_herds(1),1)
        self.assertEqual(g.snapshot(0)['battle']['outcome'],'retreated')
    def test_adorable_defender_allocates_hits_and_humans_stay_after_retreat(self):
        g=self.g;self.prepare();g.players[1].mutation='Adorable';self.c.add_herds(1,1);self.b.human_token=3;self.b.add_herds(0,1)
        g.begin_battle(0,self.b,1,self.a)
        with patch.object(g,'roll_combat_dice',side_effect=[(['Farmer','Hit'],1),(['Blank']*5,0),(['Hit'],1),(['Blank']*2,0),(['Hit'],1),(['Blank'],0)]):
            g.combat_exchange(0,self.b,1,self.a)
            self.assertEqual(self.b.human_token,2)
            event=g.snapshot(1)['event']
            self.assertTrue(any(x['killed_humans']==1 for x in event['options']))
            wound=next(i for i,x in enumerate(event['options']) if x['wounded']==1)
            g.action(1,'react',{'allocation':str(wound)})
            g.action(0,'battle_ready',{'choice':'continue'})
            g.action(1,'battle_ready',{'choice':'retreat','allocations':[{'region':'0,1','healthy':1,'injured':1}]})
            self.assertEqual(g.battle_context['defender'],None)
            self.assertEqual(self.b.human_token,1)
            self.assertEqual(g.players[0].vp_tokens,0)
            g.action(0,'battle_ready',{'choice':'continue'})
        self.assertIsNone(self.b.human_token)
        self.assertEqual(g.players[0].vp_tokens,0)
        self.assertTrue(self.b.turmoil)
        self.assertEqual(self.b.controlling_player(),0)
        g.action(0,'battle_close',{})
        report=g.snapshot(1)['battle']
        self.assertEqual(report['original_defender'],1)
        self.assertEqual([x['round'] for x in report['exchanges']],[1,2])
        self.assertTrue(all('exchanges' not in x for x in report['exchanges']))
    def test_empty_retaliation_can_be_finished_without_a_target(self):
        g=self.g;self.prepare();g.events=[{'kind':'retaliate','idx':0,'region':self.b}]
        with patch.object(g,'event_options',return_value=[]):
            g.action(0,'react',{'choice':'pass'})
        self.assertFalse(g.events)
    def test_battle_timeout_only_runs_in_active_mode(self):
        g=self.g
        for stage in ('round','damage'):
            g.battle_context={'stage':stage,'deadline':100}
            with patch('engine.time.monotonic',return_value=101):
                g.battle_wait_mode='passive';self.assertFalse(g.battle_timeout_due())
                g.battle_wait_mode='active';self.assertTrue(g.battle_timeout_due())
    def test_battle_damage_timeout_uses_default_allocation(self):
        g=self.g;self.prepare();self.b.healthy_herds={};self.b.injured_herds={1:1};self.b.add_herds(1,1,healthy=True);self.b.add_herds(0,1)
        g.begin_battle(0,self.b,1,self.a)
        with patch('engine.time.monotonic',return_value=100),patch.object(g,'roll_combat_dice',side_effect=[(['Hit'],1),(['Blank','Blank'],0)]):
            g.combat_exchange(0,self.b,1,self.a)
        with patch('engine.time.monotonic',return_value=100):
            self.assertEqual(g.snapshot(1)['battle_flow']['seconds_remaining'],180)
        with patch('engine.time.monotonic',return_value=281):
            self.assertTrue(g.battle_timeout_due());g.ai_step()
        self.assertIsNone(g.snapshot(1)['event'])
        self.assertEqual(self.b.injured_herds.get(1,0),0)
    def test_thievery_single_type_and_fresh_lock(self):
        g=self.g;self.prepare();p=g.players[0];p.resources.update(Wheat=1,Wood=1);g.spy_deck=['Thievery'];g.action(0,'buy_spy',{})
        with self.assertRaises(ValueError):g.action(0,'play_spy',{'card':'Thievery','resource':'Brick'})
        p.fresh_spies.clear();g.phase='Discard';g.action(0,'play_spy',{'card':'Thievery','resource':'Brick'});self.assertEqual(p.resources['Brick'],3)
    def test_blackmail_private_target_and_choice(self):
        g=self.g;self.prepare();g.players[1].vp_tokens=2;g.players[1].resources.update(Wood=3,Brick=2);self.give(0,'Blackmail')
        with self.assertRaises(ValueError):g.action(0,'blackmail_reveal',{'victim':2})
        g.action(0,'blackmail_reveal',{'victim':1});self.assertEqual(g.snapshot(0)['blackmail']['resources']['Wood'],3);self.assertIsNone(g.snapshot(1)['blackmail'])
        with self.assertRaises(ValueError):g.action(0,'blackmail_reveal',{'victim':1})
        with self.assertRaises(ValueError):g.action(0,'play_spy',{'card':'Blackmail','victim':1,'choices':['Brick']*3})
        g.action(0,'play_spy',{'card':'Blackmail','victim':1,'choices':['Wood','Brick','Brick']});self.assertEqual(g.players[0].resources['Brick'],2);self.assertEqual(g.players[1].resources['Wood'],2)
    def test_double_agent_ignores_spy_vp_and_steals_random(self):
        g=self.g;self.prepare();g.players[1].vp_tokens=2;g.players[2].played_spy_vp=VP_CARDS[:];g.players[2].resources['Brick']=3;g.players[1].resources['Wood']=3;self.give(0,'Double Agent')
        g.action(0,'play_spy',{'card':'Double Agent'});self.assertEqual(g.players[0].resources['Wood'],2);self.assertEqual(g.players[2].resources['Brick'],3)
    def test_propaganda(self):
        g=self.g;self.prepare();self.give(0,'Propaganda');g.players[1].resources['Wood']=2;g.players[3].resources['Wood']=1
        g.action(0,'play_spy',{'card':'Propaganda','resource':'Wood'});self.assertEqual(g.players[0].resources['Wood'],2);self.assertEqual(g.players[1].resources['Wood'],1)
    def test_field_hospital_nuked_regions_and_reaction(self):
        g=self.g;self.prepare();self.give(0,'Field Hospital');self.a.add_herds(0,1,False);self.c.add_herds(0,2,False);g.nuked_regions.add(self.c)
        g.action(0,'play_spy',{'card':'Field Hospital'});self.assertEqual(self.a.injured_herds.get(0,0),0);self.assertEqual(self.c.injured_herds[0],2)
        self.give(1,'Field Hospital');self.b.add_herds(1,1,False);g.combat_hospital(1);g.action(1,'react',{'choice':'play'});self.assertEqual(self.b.injured_herds.get(1,0),0)
    def test_hacking_blocks_normal_nuke_and_is_not_resource(self):
        g=self.g;self.prepare();self.give(1,'Hacking');self.give(0,'Hacking');g.players[0].nuke_tokens_total=g.players[0].nuke_tokens_unspent=1
        with self.assertRaises(ValueError):g.action(0,'play_spy',{'card':'Hacking'})
        g.action(0,'launch_nuke',{'region':'1,0'});self.assertEqual(g.events[-1]['idx'],1);self.assertEqual(self.b.healthy_herds[1],2)
        with self.assertRaises(ValueError):g.action(0,'react',{'choice':'hack'})
        g.action(1,'react',{'choice':'hack'});self.assertEqual(self.b.healthy_herds[1],2);self.assertEqual(g.players[0].nuke_tokens_total,1);self.assertEqual(g.players[0].nuke_tokens_unspent,0);self.assertNotIn('Hacking',g.players[1].spy_cards)
    def test_nuclear_results_and_retaliation_report_actual_damage(self):
        g=self.g;self.prepare();self.b.add_herds(1,1,False);g.players[0].nuke_tokens_total=g.players[0].nuke_tokens_unspent=1
        g.players[1].resources.update(NUKE_COST)
        g.action(0,'launch_nuke',{'region':'1,0'})
        incoming=g.snapshot(1)['nuke_reports'][0]
        self.assertEqual((incoming['attacker'],incoming['region'],incoming['blocked']),(0,'1,0',False))
        self.assertEqual(incoming['before']['healthy'][1],2)
        self.assertEqual(incoming['before']['injured'][1],1)
        self.assertEqual(incoming['after']['injured'][1],2)
        self.assertEqual(g.snapshot(1)['event']['attacker'],0)
        self.assertEqual(g.snapshot(2)['nuke_reports'],[])
        with self.assertRaises(ValueError):g.action(2,'dismiss_nuke_report',{'id':incoming['id']})
        g.action(1,'dismiss_nuke_report',{'id':incoming['id']})
        g.action(1,'react',{'choice':'build','region':'0,0','payment':NUKE_COST})
        result=g.snapshot(1)['nuke_reports'][0]
        self.assertEqual((result['attacker'],result['region']),(1,'0,0'))
        self.assertEqual(result['before']['healthy'][0],3)
        self.assertEqual(result['after']['injured'][0],3)
        self.assertEqual(g.players[1].nuke_tokens_total,1)
        g.action(1,'dismiss_nuke_report',{'id':result['id']})
        self.assertEqual(g.events[-1]['kind'],'retaliate')
        with self.assertRaises(ValueError):g.action(1,'dismiss_nuke_report',{'id':result['id']})
    def test_nuclear_report_waits_for_defense_and_records_block(self):
        g=self.g;self.prepare();self.give(1,'Hacking');g.players[0].nuke_tokens_total=g.players[0].nuke_tokens_unspent=1
        g.action(0,'launch_nuke',{'region':'1,0'})
        self.assertEqual(g.snapshot(1)['event']['attacker'],0)
        self.assertEqual(g.snapshot(0)['nuke_reports'],[])
        g.action(1,'react',{'choice':'hack'})
        result=g.snapshot(0)['nuke_reports'][0]
        self.assertTrue(result['blocked'])
        self.assertEqual(result['before'],result['after'])
        self.assertEqual(g.snapshot(None)['nuke_reports'],[])
        g.game_over=True
        g.action(0,'dismiss_nuke_report',{'id':result['id']})
        self.assertEqual(g.snapshot(0)['nuke_reports'],[])
    def test_retaliation_report_arrives_after_defender_response(self):
        g=self.g;self.prepare();self.give(0,'Hacking')
        g.players[0].nuke_tokens_total=g.players[0].nuke_tokens_unspent=1
        g.players[1].resources.update(NUKE_COST)
        g.action(0,'launch_nuke',{'region':'1,0'})
        incoming=g.snapshot(1)['nuke_reports'][0]
        g.action(1,'dismiss_nuke_report',{'id':incoming['id']})
        g.action(1,'react',{'choice':'build','region':'0,0','payment':NUKE_COST})
        self.assertEqual(g.snapshot(1)['nuke_reports'],[])
        self.assertEqual(g.snapshot(0)['event']['kind'],'strike')
        g.action(0,'react',{'choice':'hack'})
        result=g.snapshot(1)['nuke_reports'][0]
        self.assertEqual(result['region'],'0,0')
        self.assertTrue(result['blocked'])
    def test_pocket_nuke_target_and_defender_allocation(self):
        g=self.g;self.prepare();self.give(0,'Pocket Nuke')
        with self.assertRaises(ValueError):g.action(0,'play_spy',{'card':'Pocket Nuke','region':'2,2'})
        self.assertIn('Pocket Nuke',g.players[0].spy_cards);g.action(0,'play_spy',{'card':'Pocket Nuke','region':'1,0'})
        with self.assertRaises(ValueError):g.action(1,'react',{'choice':'accept','allocation':[0,0,1,0]})
        g.action(1,'react',{'choice':'accept','allocation':[0,0,2,0]});self.assertEqual(self.b.injured_herds[1],2);self.assertEqual(self.b.total_herds(1),2);self.assertEqual(g.players[0].nuke_tokens_total,0)
    def test_pocket_humans_hacking_and_retaliation(self):
        g=self.g;self.prepare();self.c.human_token=3;self.give(0,'Pocket Nuke');g.action(0,'play_spy',{'card':'Pocket Nuke','region':'0,1'});self.assertEqual(self.c.human_token,1);self.assertTrue(self.c.human_revealed)
        self.give(0,'Pocket Nuke');self.give(1,'Hacking');self.give(1,'Pocket Nuke');g.action(0,'play_spy',{'card':'Pocket Nuke','region':'1,0'});g.action(1,'react',{'choice':'hack'});self.assertEqual(g.events[-1]['kind'],'retaliate');g.action(1,'react',{'choice':'pocket','region':'0,0'});g.action(0,'react',{'choice':'accept','allocation':[0,0,2,0]});self.assertEqual(self.a.injured_herds[0],2);g.action(1,'react',{'choice':'pass'});self.assertFalse(g.events)
    def test_four_vp_cards_and_deck(self):
        g=self.g;self.prepare();p=g.players[0];self.assertEqual(len(SPY_DECK_TEMPLATE),24);self.assertEqual(sum(c in VP_CARDS for c in SPY_DECK_TEMPLATE),4);self.assertEqual(len(MUTATIONS),11)
        p.spy_cards=VP_CARDS[:];p.fresh_spies=VP_CARDS[:]
        for c in VP_CARDS:g.action(0,'play_spy',{'card':c})
        self.assertEqual(len(p.played_spy_vp),4);self.assertEqual(p.spy_cards,[])
        self.assertEqual(g.visible_vp(0),5)
    def test_ai(self):
        for seed in range(15):
            random.seed(seed);g=Game({})
            for _ in range(300):
                if g.game_over:break
                g.ai_step()
                self.assertTrue(all(0<=g.total_herds(i)<=MAX_HERDS_PER_PLAYER for i in range(4)))
                self.assertTrue(all(v>=0 for p in g.players for v in p.resources.values()))
                battle_region=g.battle_context['region'] if g.battle_context else None
                self.assertTrue(all(sum(r.has_player_presence(i) for i in range(4))<=1 or r is battle_region or any(e['kind']=='regen' for e in g.events) for r in g.regions))

if __name__=='__main__':unittest.main()
