import unittest, random
from unittest.mock import patch
from engine import Game, MAX_HERDS_PER_PLAYER, MUTATIONS, SPY_DECK_TEMPLATE, VP_CARDS, BARN_COST, ARMORY_COST, SPY_COST, NUKE_COST, RESOURCE_TYPES, SYMMETRIC_LAYOUT_COUNT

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
    def test_private_state(self):
        g=self.g;self.g.players[1].spy_cards=['Pocket Nuke'];g.players[1].resources['Wood']=3;self.d.human_token=2
        s=g.snapshot(0);self.assertIsNone(s['players'][1]['spies']);self.assertIsNone(s['players'][1]['resources']);self.assertEqual(next(r for r in s['regions'] if r['id']=='-1,0')['humans'],'?')
        self.assertEqual(g.snapshot(1)['players'][1]['spies'],['Pocket Nuke'])
    def test_spectator_battle_report_is_read_only_and_shows_human_casualties(self):
        g=self.g;self.c.human_token=2;self.c.add_herds(0,1);g.begin_battle(0,self.c,None,self.a)
        with patch.object(g,'roll_combat_dice',side_effect=[(['Hit'],1),(['Blank','Blank'],0)]):g.combat_exchange(0,self.c,None,self.a)
        participant=g.snapshot(0)['battle'];spectator=g.snapshot(2)
        self.assertEqual((participant['humans_before'],participant['humans_after']),(2,1))
        self.assertEqual(spectator['battle']['id'],participant['id'])
        self.assertNotIn('my_role',spectator['battle_flow'])
        self.assertNotIn('my_ready',spectator['battle_flow'])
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
    def test_lethal_damage_does_not_pause_for_allocation(self):
        g=self.g;self.prepare();self.b.healthy_herds={};self.b.injured_herds={1:1};self.b.add_herds(0,1)
        g.begin_battle(0,self.b,1,self.a)
        with patch.object(g,'roll_combat_dice',side_effect=[(['Hit'],1),(['Blank'],0)]):
            g.combat_exchange(0,self.b,1,self.a)
        self.assertIsNone(g.snapshot(1)['event'])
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
    def test_preparation_clears_turmoil_from_controlled_and_uncontrolled_regions(self):
        g=self.g
        self.a.turmoil=True;self.b.turmoil=True;self.c.turmoil=True
        cleared=g.perform_preparation(0)
        self.assertEqual(cleared,['0,0','0,1'])
        self.assertFalse(self.a.turmoil)
        self.assertTrue(self.b.turmoil)
        self.assertFalse(self.c.turmoil)
    def test_prepare_action_explains_turmoil_removal(self):
        g=self.g;self.a.turmoil=True
        g.action(0,'prepare',{})
        self.assertIn('Turmoil cleared from 0,0',g.status)
        self.assertIn('conquest VP again',g.status)
    def test_post_nuke_conquest_awards_vp_and_places_turmoil(self):
        g=self.g;self.prepare()
        self.b.healthy_herds={};self.b.injured_herds={};self.b.barn_owner=None;self.b.armory_owner=None
        g.action(0,'move',{'source':'0,0','target':'1,0','count':1})
        self.assertEqual(g.players[0].vp_tokens,1)
        self.assertTrue(self.b.turmoil)
        self.assertIn('gained 1 conquest VP',g.status)
    def test_post_nuke_conquest_in_turmoil_awards_no_vp(self):
        g=self.g;self.prepare()
        self.b.healthy_herds={};self.b.injured_herds={};self.b.barn_owner=None;self.b.armory_owner=None;self.b.turmoil=True
        g.action(0,'move',{'source':'0,0','target':'1,0','count':1})
        self.assertEqual(g.players[0].vp_tokens,0)
        self.assertIn('no conquest VP because the region was already in Turmoil',g.status)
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
    def test_symmetric_layouts_are_balanced_distinct_and_mirrored(self):
        coords=[(q,r) for r in range(-2,3) for q in range(-2,3)]
        layouts=[Game.symmetric_terrain(i) for i in range(SYMMETRIC_LAYOUT_COUNT)]
        self.assertEqual(len({tuple(layout) for layout in layouts}),SYMMETRIC_LAYOUT_COUNT)
        for i,layout in enumerate(layouts):
            by_coord=dict(zip(coords,layout))
            for resource in RESOURCE_TYPES:
                self.assertEqual(sum(kind[1]==resource for kind in layout),5)
            for q,r in coords:
                mirror=(r,q) if i%2==0 else (-r,-q)
                self.assertEqual(by_coord[(q,r)],by_coord[mirror])
    def test_armories_vp_and_other_bonuses_are_in_visible_score(self):
        g=self.g
        self.a.barn_owner=None;self.a.armory_owner=0
        g.players[0].vp_tokens=2;g.players[0].played_spy_vp=[VP_CARDS[0]]
        self.assertEqual(g.visible_vp(0),5)
    def test_undefended_enemy_building_can_be_occupied_without_battle(self):
        g=self.g;self.prepare()
        self.b.healthy_herds={1:0}
        self.b.barn_owner=1
        with self.assertRaises(ValueError):
            g.action(0,'start_battle',{'target':'1,0','forces':[{'source':'0,0','count':1}]})
        with patch.object(g,'roll_combat_dice',side_effect=AssertionError('undefended capture must not roll combat')):
            g.action(0,'move',{'source':'0,0','target':'1,0','count':1})
        self.assertIsNone(g.battle_context)
        self.assertEqual(self.b.total_herds(0),1)
        self.assertEqual(self.b.controlling_player(),0)
        self.assertIsNone(self.b.barn_owner)
        self.assertEqual(g.players[0].vp_tokens,1)
        self.assertTrue(self.b.turmoil)
    def test_undefended_capture_in_turmoil_does_not_award_a_second_vp(self):
        g=self.g;self.prepare()
        self.b.healthy_herds={1:0};self.b.barn_owner=1;self.b.turmoil=True
        g.action(0,'move',{'source':'0,0','target':'1,0','count':1})
        self.assertEqual(g.players[0].vp_tokens,0)
        self.assertIn('no conquest VP',g.status)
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
        self.assertEqual(self.c.injured_herds[0],1);self.assertEqual(self.c.total_herds(0),4)
        if g.battle_context and g.battle_context['stage']=='round':g.action(0,'battle_ready',{'choice':'retreat'})
        if g.battle_context and g.battle_context['stage']=='summary':g.action(0,'battle_close',{})
        self.give(0,'Field Hospital');g.spy_deck=['Thievery'];g.action(0,'exchange_spy',{'card':'Field Hospital'});self.assertEqual(g.players[0].spy_cards,['Thievery'])
    def test_staged_battle_uses_multiple_adjacent_sources_and_private_ready_state(self):
        g=self.g;self.prepare();self.c.add_herds(0,2);g.ready[self.c]=[2,0]
        with patch.object(g,'roll_combat_dice',side_effect=[(['Blank']*3,0),(['Blank']*2,0),(['Blank']*3,0),(['Blank']*2,0)]):
            g.action(0,'start_battle',{'target':'1,0','forces':[{'source':'0,0','count':1},{'source':'0,1','count':2}]})
            self.assertEqual(g.battle_context['stage'],'round')
            self.assertEqual(g.battle_context['origins'],[(self.a,1,0),(self.c,2,0)])
            self.assertEqual(self.a.total_herds(0),2)
            self.assertEqual(self.c.total_herds(0),0)
            self.assertEqual(g.snapshot(0)['battle_flow']['my_role'],'attacker')
            g.action(0,'battle_ready',{'choice':'continue'})
            self.assertTrue(g.snapshot(1)['battle_flow']['ready']['0'])
            self.assertFalse(g.snapshot(1)['battle_flow']['ready']['1'])
            g.action(1,'battle_ready',{'choice':'ready'})
            self.assertEqual(g.battle_context['round'],2)
            g.action(0,'battle_ready',{'choice':'retreat'})
            g.action(1,'battle_ready',{'choice':'ready'})
        self.assertEqual(g.battle_context['stage'],'summary')
        self.assertEqual(self.a.total_herds(0),3)
        self.assertEqual(self.c.total_herds(0),2)
        self.assertEqual(sum(g.ready_herds(self.a,0)),2)
        self.assertEqual(sum(g.ready_herds(self.c,0)),0)
        self.assertFalse(any(e['kind']=='retaliate' for e in g.events))
        g.action(1,'battle_close',{})
        self.assertIsNone(g.battle_context)
    def test_staged_battle_validates_all_sources_before_moving_herds(self):
        g=self.g;self.prepare();self.c.add_herds(0,1);g.ready[self.c]=[1,0]
        with self.assertRaises(ValueError):
            g.action(0,'start_battle',{'target':'1,0','forces':[{'source':'0,0','count':1},{'source':'0,1','count':2}]})
        self.assertEqual(self.a.total_herds(0),3)
        self.assertEqual(self.c.total_herds(0),1)
        self.assertIsNone(g.battle_context)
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
