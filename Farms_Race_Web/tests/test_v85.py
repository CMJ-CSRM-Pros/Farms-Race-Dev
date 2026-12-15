"""V8.5 map locking and recovery tests; no external Cloudflare needed."""
import json, threading, time, unittest, urllib.request, urllib.error
from unittest.mock import patch
from collections import Counter
import server, tunnel_supervisor as ts
from remote_host import Gate
from engine import MAP_SHAPES, MAP_SHAPE_COUNT, REGION_TYPES, ISLAND_CORE_COORDS, ISLAND_PENINSULA_COORDS

class LobbyTests(unittest.TestCase):
    def setUp(self):
        server.ROOM=server.Room(); self.room=server.ROOM
        self.room.mode='tunnel'; self.room.secure=True; self.room.gate=Gate('private-room-password')
        self.room.public_url='https://first.trycloudflare.com/'; self.room.tunnel_status='online'
        self.srv=server.GameServer(('127.0.0.1',0),server.Handler)
        self.thread=threading.Thread(target=self.srv.serve_forever,daemon=True); self.thread.start()
        self.base='http://127.0.0.1:'+str(self.srv.server_address[1])
        self.client=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def tearDown(self):
        self.srv.shutdown(); self.srv.server_close(); self.thread.join()
    def req(self,path,data=None,cookie=None):
        headers={'Content-Type':'application/json','Origin':self.room.public_url.rstrip('/')}
        if cookie: headers['Cookie']=cookie
        r=urllib.request.Request(self.base+'/api/'+path,data=None if data is None else json.dumps(data).encode(),headers=headers)
        with self.client.open(r,timeout=4) as f: return json.load(f),f.headers.get('Set-Cookie','').split(';')[0]
    def join(self,name,**extra):
        return self.req('join',dict(name=name,password='private-room-password',**extra))
    def test_resource_randomization_and_shape_redesign_are_separate(self):
        host,hc=self.join('Host',host_code=self.room.host_code); guest,gc=self.join('Guest')
        self.assertEqual(host['map_preview'],guest['map_preview'])
        self.assertEqual(set(Counter(x['resource'] for x in host['map_preview']).values()),{5})
        self.assertEqual(sum(x['start'] is not None for x in host['map_preview']),4)
        self.assertEqual(host['map_shape_name'],MAP_SHAPES[0][0])
        self.assertEqual(host['map_shape_count'],MAP_SHAPE_COUNT)
        coordinates={(r['q'],r['r']) for r in host['map_preview']}
        self.room.terrain=[REGION_TYPES[i%len(REGION_TYPES)] for i in range(25)]
        randomized=[REGION_TYPES[(i+1)%len(REGION_TYPES)] for i in range(25)]
        with self.assertRaises(urllib.error.HTTPError): self.req('randomize_map',{},gc)
        with self.assertRaises(urllib.error.HTTPError): self.req('redesign_map',{},gc)
        self.req('advanced_settings',{'enabled':True},hc)
        with patch.object(server.Game,'random_terrain',return_value=randomized):
            resources,_=self.req('randomize_map',{},hc)
        self.assertEqual(resources['map_shape_index'],host['map_shape_index'])
        self.assertEqual({(r['q'],r['r']) for r in resources['map_preview']},coordinates)
        self.assertEqual([r['resource'] for r in resources['map_preview']],[kind[1] for kind in randomized])
        self.assertEqual(set(Counter(r['resource'] for r in resources['map_preview']).values()),{5})
        previous={(r['q'],r['r']):r['resource'] for r in resources['map_preview']}
        previous_coordinates=coordinates
        for step in range(1,MAP_SHAPE_COUNT+1):
            expected_index=step%MAP_SHAPE_COUNT
            redesigned,_=self.req('redesign_map',{},hc)
            self.assertEqual(redesigned['map_shape_index'],expected_index)
            self.assertEqual(redesigned['map_shape_name'],MAP_SHAPES[expected_index][0])
            new_coordinates={(r['q'],r['r']) for r in redesigned['map_preview']}
            self.assertNotEqual(new_coordinates,previous_coordinates)
            after_redesign={(r['q'],r['r']):r['resource'] for r in redesigned['map_preview']}
            if expected_index==MAP_SHAPE_COUNT-1:
                self.assertEqual(set(after_redesign),set(MAP_SHAPES[expected_index][1]))
                self.assertEqual({resource:sum(after_redesign[c]==resource for c in ISLAND_CORE_COORDS) for resource in ('Brick','Weapons','Plutonium')},{'Brick':5,'Weapons':5,'Plutonium':5})
                self.assertEqual([tuple(after_redesign[c] for c in peninsula) for peninsula in ISLAND_PENINSULA_COORDS],[('Wheat','Wood')]*4)
            else:
                self.assertTrue(all(after_redesign[coord]==resource for coord,resource in previous.items() if coord in after_redesign))
            self.assertEqual(set(Counter(after_redesign.values()).values()),{5})
            self.assertEqual(sum(r['start'] is not None for r in redesigned['map_preview']),4)
            self.assertEqual(self.req('state',cookie=gc)[0]['map_preview'],redesigned['map_preview'])
            previous=after_redesign
            previous_coordinates=new_coordinates
        self.req('claim',{'species':'Cows'},hc); self.req('claim',{'species':'Sheep'},gc)
        game,_=self.req('start',{},hc)
        self.assertEqual([(r['q'],r['r'],r['resource']) for r in game['game']['regions']],[(r['q'],r['r'],r['resource']) for r in redesigned['map_preview']])
        self.assertEqual(game['game']['starting_coords'],[f"{r['q']},{r['r']}" for r in sorted(redesigned['map_preview'],key=lambda x:x['start'] if x['start'] is not None else 99) if r['start'] is not None])
        with self.assertRaises(urllib.error.HTTPError): self.req('redesign_map',{},hc)
        with self.assertRaises(urllib.error.HTTPError): self.req('randomize_map',{},hc)
        anon,_=self.req('state'); self.assertNotIn('map_preview',anon); self.assertNotIn('recovery_code',anon)
    def test_mutation_settings_are_host_only_and_locked_at_start(self):
        host,hc=self.join('Host',host_code=self.room.host_code);guest,gc=self.join('Guest')
        settings={'enabled':True,'count':2,'allow_duplicates':False,'double_switch':True}
        with self.assertRaises(urllib.error.HTTPError):self.req('mutation_settings',settings,gc)
        self.req('advanced_settings',{'enabled':True},hc)
        with self.assertRaises(urllib.error.HTTPError):self.req('mutation_settings',{**settings,'count':3},hc)
        updated,_=self.req('mutation_settings',settings,hc)
        self.assertTrue(updated['mutation_enabled'])
        self.assertEqual(updated['mutation_count'],2)
        self.assertTrue(updated['double_mutation_switch'])
        self.req('claim',{'species':'Cows'},hc);self.req('claim',{'species':'Sheep'},gc)
        started,_=self.req('start',{},hc)
        self.assertEqual(started['game']['mutation_count'],2)
        self.assertTrue(started['game']['double_mutation_switch'])
        self.assertEqual(started['game']['setup']['stage'],'roll')
        self.assertEqual(self.room.game.setup['roll_size'],2)
        with self.assertRaises(urllib.error.HTTPError):self.req('mutation_settings',settings,hc)
    def test_advanced_setup_host_gate_and_default_reset(self):
        host,hc=self.join('Host',host_code=self.room.host_code);guest,gc=self.join('Guest')
        self.assertFalse(host['advanced_enabled'])
        with self.assertRaises(urllib.error.HTTPError):self.req('advanced_settings',{'enabled':True},gc)
        with self.assertRaises(urllib.error.HTTPError):self.req('ai_difficulty',{'difficulty':'hard'},hc)
        self.req('advanced_settings',{'enabled':True},hc)
        with self.assertRaises(urllib.error.HTTPError):self.req('ai_difficulty',{'difficulty':'invalid'},hc)
        self.req('ai_difficulty',{'difficulty':'hard'},hc)
        self.req('turn_order',{'mode':'initial'},hc)
        self.req('battle_wait',{'mode':'passive'},hc)
        self.req('redesign_map',{},hc)
        state,_=self.req('advanced_settings',{'enabled':False},hc)
        self.assertFalse(state['advanced_enabled'])
        self.assertEqual((state['ai_difficulty'],state['turn_order_mode'],state['battle_wait_mode'],state['map_shape_index']),('normal','default','active',0))
        self.req('claim',{'species':'Cows'},hc)
        self.req('start',{},hc)
        self.assertEqual(self.room.game.ai_difficulty,'normal')
        self.assertEqual(self.room.game.mutation_count,1)
        with self.assertRaises(urllib.error.HTTPError):self.req('advanced_settings',{'enabled':True},hc)
    def test_ai_difficulty_reaches_match(self):
        _,hc=self.join('Host',host_code=self.room.host_code)
        self.req('advanced_settings',{'enabled':True},hc)
        self.req('ai_difficulty',{'difficulty':'hard'},hc)
        self.req('claim',{'species':'Cows'},hc)
        self.req('start',{},hc)
        self.assertEqual(self.room.game.ai_difficulty,'hard')
    def test_victory_target_host_validation_reset_and_match(self):
        host,hc=self.join('Host',host_code=self.room.host_code);guest,gc=self.join('Guest')
        self.assertEqual(host['target_vp'],10)
        with self.assertRaises(urllib.error.HTTPError): self.req('victory_target',{'target_vp':20},hc)
        self.req('advanced_settings',{'enabled':True},hc)
        with self.assertRaises(urllib.error.HTTPError): self.req('victory_target',{'target_vp':20},gc)
        for invalid in (9,21,10.0,True,'15',None):
            with self.subTest(invalid=invalid), self.assertRaises(urllib.error.HTTPError):
                self.req('victory_target',{'target_vp':invalid},hc)
        self.assertEqual(self.req('victory_target',{'target_vp':20},hc)[0]['target_vp'],20)
        self.assertEqual(self.req('state',cookie=gc)[0]['target_vp'],20)
        self.assertEqual(self.req('advanced_settings',{'enabled':False},hc)[0]['target_vp'],10)
        self.req('advanced_settings',{'enabled':True},hc)
        self.req('victory_target',{'target_vp':15},hc)
        self.req('claim',{'species':'Cows'},hc)
        started,_=self.req('start',{},hc)
        self.assertEqual(started['game']['target_vp'],15)
        with self.assertRaises(urllib.error.HTTPError): self.req('victory_target',{'target_vp':10},hc)
    def test_player_trading_setting_is_host_only_and_locked(self):
        host,hc=self.join('Host',host_code=self.room.host_code);guest,gc=self.join('Guest')
        self.assertFalse(host['player_trading'])
        with self.assertRaises(urllib.error.HTTPError):self.req('player_trading',{'enabled':True},hc)
        self.req('advanced_settings',{'enabled':True},hc)
        with self.assertRaises(urllib.error.HTTPError):self.req('player_trading',{'enabled':True},gc)
        with self.assertRaises(urllib.error.HTTPError):self.req('player_trading',{'enabled':'yes'},hc)
        self.assertTrue(self.req('player_trading',{'enabled':True},hc)[0]['player_trading'])
        self.assertTrue(self.req('state',cookie=gc)[0]['player_trading'])
        self.assertFalse(self.req('advanced_settings',{'enabled':False},hc)[0]['player_trading'])
        self.req('advanced_settings',{'enabled':True},hc)
        self.req('player_trading',{'enabled':True},hc)
        self.req('claim',{'species':'Cows'},hc)
        started,_=self.req('start',{},hc)
        self.assertTrue(started['game']['player_trading'])
        with self.assertRaises(urllib.error.HTTPError):self.req('player_trading',{'enabled':False},hc)
    def test_recover_across_changed_origin(self):
        h,hc=self.join('Host',host_code=self.room.host_code); g,gc=self.join('Guest')
        self.assertNotEqual(h['recovery_code'],g['recovery_code'])
        self.req('claim',{'species':'Cows'},hc); self.req('claim',{'species':'Sheep'},gc); self.req('start',{},hc)
        game=self.room.game; self.room.public_url='https://replacement.trycloudflare.com/'
        with self.assertRaises(urllib.error.HTTPError): self.join('Guest',recovery_code='not-the-code')
        with self.assertRaises(urllib.error.HTTPError): self.req('join',{'name':'Guest','password':'bad','recovery_code':g['recovery_code']})
        new,nc=self.join('Guest',recovery_code=g['recovery_code']); self.assertEqual(new['me'],1); self.assertFalse(new['host']); self.assertEqual(nc,gc)
        new,_=self.join('Host',recovery_code=h['recovery_code']); self.assertTrue(new['host']); self.assertEqual(new['me'],0)
        self.assertIs(self.room.game,game); self.assertEqual(len(self.room.sessions),2)

class SupervisorTests(unittest.TestCase):
    def test_restart_republishes_without_stopping_game(self):
        class Proc:
            def __init__(self,dead=False): self.dead=dead
            def poll(self): return 1 if self.dead else None
        first,second=Proc(),Proc(); updates=[]; published=[]
        class FastEvent:
            def __init__(self): self.done=False
            def is_set(self): return self.done
            def set(self): self.done=True
            def wait(self,seconds):
                if published==['https://one.trycloudflare.com/']: first.dead=True
                if len(published)==2: self.done=True
                return self.done
        def pub(url): published.append(url); return True
        sup=ts.TunnelSupervisor(8080,lambda u,s:updates.append((u,s)),pub,False); sup.stop=FastEvent()
        with patch.object(ts,'start_tunnel',side_effect=[(first,'https://one.trycloudflare.com/'),(second,'https://two.trycloudflare.com/')]),patch.object(ts,'stop_tunnel'),patch.object(ts,'probe',return_value=True): sup.run()
        self.assertEqual(published,['https://one.trycloudflare.com/','https://two.trycloudflare.com/'])
        self.assertIn((None,'reconnecting'),updates); self.assertIn(('https://two.trycloudflare.com/','online'),updates)
