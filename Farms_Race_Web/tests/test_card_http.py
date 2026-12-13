"""Real HTTP sessions exercise out-of-turn reactions and private Blackmail data."""
import unittest, threading, json, urllib.request, urllib.error, http.cookiejar
from http.server import ThreadingHTTPServer
import server

class CardHTTPTests(unittest.TestCase):
    def test_reaction_permissions_and_private_blackmail(self):
        server.ROOM=server.Room();srv=ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        t=threading.Thread(target=srv.serve_forever,daemon=True);t.start();base='http://127.0.0.1:'+str(srv.server_address[1])
        a,b=[urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())) for _ in range(2)]
        def req(client,path,data=None):
            req=urllib.request.Request(base+path,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'});return json.load(client.open(req,timeout=3))
        def act(client,action,params=None):return req(client,'/api/action',{'rev':req(client,'/api/state')['rev'],'action':action,'params':params or {}})
        try:
            req(a,'/api/join',{'name':'Host'});req(b,'/api/join',{'name':'Guest'});req(a,'/api/claim',{'species':'Cows'});req(b,'/api/claim',{'species':'Sheep'});req(a,'/api/start',{})
            g=server.ROOM.game
            with server.ROOM.lock:
                g.setup=None;g.phase='Preparation';g.current_player_index=0
                for p in g.players:p.mutation='Blue-Blooded'
                for r in g.regions:r.human_token=None;r.healthy_herds={};r.injured_herds={};r.barn_owner=None;r.armory_owner=None
                x=g.region('0,0');y=g.region('1,0');x.barn_owner=0;x.add_herds(0,2);y.barn_owner=1;y.add_herds(1,2)
                g.players[0].spy_cards=['Pocket Nuke','Blackmail'];g.players[1].spy_cards=['Hacking'];g.players[1].vp_tokens=2;g.players[1].resources['Wood']=3;server.ROOM.changed()
            act(a,'prepare');s=act(a,'play_spy',{'card':'Pocket Nuke','region':'1,0'});self.assertEqual(s['game']['event'],{'kind':'strike','idx':1})
            self.assertTrue(req(b,'/api/state')['game']['event']['hack'])
            with self.assertRaises(urllib.error.HTTPError):act(a,'react',{'choice':'hack'})
            s=act(b,'react',{'choice':'hack'});self.assertIsNone(s['game']['event']);self.assertEqual(y.healthy_herds[1],2);self.assertEqual(g.players[1].spy_cards,[])
            s=act(a,'blackmail_reveal',{'victim':1});self.assertEqual(s['game']['blackmail']['resources']['Wood'],3);self.assertIsNone(req(b,'/api/state')['game']['blackmail']);s=act(a,'play_spy',{'card':'Blackmail','victim':1,'choices':['Wood','Wood']});self.assertEqual(s['game']['players'][0]['resources']['Wood'],2)
        finally:srv.shutdown();srv.server_close();t.join()
