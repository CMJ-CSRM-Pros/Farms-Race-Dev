"""End-to-end HTTP smoke test using separate cookie sessions."""
import unittest, threading, json, urllib.request, urllib.error, http.cookiejar
from http.server import ThreadingHTTPServer
import server
class HTTPTests(unittest.TestCase):
 def test_leaving_setup(self):
  server.ROOM=server.Room();srv=ThreadingHTTPServer(('127.0.0.1',0),server.Handler);t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
  base='http://127.0.0.1:'+str(srv.server_address[1]);host,guest=[urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())) for _ in range(2)]
  def req(client,path,data=None):
   r=urllib.request.Request(base+path,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'});return json.load(client.open(r,timeout=3))
  try:
   req(host,'/api/join',{'name':'Host'});req(guest,'/api/join',{'name':'Guest'})
   req(host,'/api/claim',{'species':'Cows'});req(guest,'/api/claim',{'species':'Sheep'})
   self.assertFalse(req(guest,'/api/leave',{})['joined'])
   self.assertIsNone(next(slot for slot in req(host,'/api/state')['slots'] if slot['species']=='Sheep')['name'])
   req(guest,'/api/join',{'name':'Guest'});req(guest,'/api/claim',{'species':'Sheep'})
   req(host,'/api/start',{})
   self.assertTrue(req(guest,'/api/leave',{})['joined'])
   self.assertEqual(req(guest,'/api/join',{'name':'Guest'})['me'],1)
   self.assertFalse(req(host,'/api/leave',{})['joined'])
   self.assertFalse(req(guest,'/api/state')['joined'])
   self.assertIsNone(server.ROOM.game)
  finally:srv.shutdown();srv.server_close();t.join()

 def test_multiplayer(self):
  server.ROOM=server.Room(); srv=ThreadingHTTPServer(('127.0.0.1',0),server.Handler); t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
  base='http://127.0.0.1:'+str(srv.server_address[1]); a,b=[urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())) for _ in range(2)]
  def req(client,path,data=None):
   r=urllib.request.Request(base+path,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'});return json.load(client.open(r,timeout=3))
  try:
   for path in ['/','/app.js','/style.css','/interaction.css','/assets/animal_cows.png','/assets/tile_wheat.png']:
    with a.open(base+path,timeout=3) as r:self.assertEqual(r.status,200);self.assertTrue(r.read())
   self.assertTrue(req(a,'/api/join',{'name':'Host'})['host']);self.assertFalse(req(b,'/api/join',{'name':'Guest'})['host'])
   req(a,'/api/claim',{'species':'Cows'});req(b,'/api/claim',{'species':'Sheep'})
   with self.assertRaises(urllib.error.HTTPError): req(b,'/api/start',{})
   with self.assertRaises(urllib.error.HTTPError): req(a,'/api/battle_wait',{'mode':'passive'})
   req(a,'/api/advanced_settings',{'enabled':True})
   settings=req(a,'/api/battle_wait',{'mode':'passive'});self.assertEqual(settings['battle_wait_mode'],'passive')
   s=req(a,'/api/start',{});self.assertEqual(len(s['game']['regions']),25);self.assertEqual(server.ROOM.game.battle_wait_mode,'passive')
   for _ in range(24):
    s=req(a,'/api/state');setup=s['game']['setup']
    if setup is None:break
    if setup['stage']=='roll':
     for client in (a,b):
      current=req(client,'/api/state')
      if current['me'] in current['game']['setup']['pending']:
       req(client,'/api/action',{'rev':current['rev'],'action':'setup_roll','params':{}})
    else:
     current=req(a,'/api/state');idx=current['game']['setup']['current']
     client=a if idx==current['me'] else b if idx==1 else None
     if client:
      if setup['stage']=='mutation_choose':
       current=req(client,'/api/state')
       req(client,'/api/action',{'rev':current['rev'],'action':'mutation_choose','params':{'mutations':current['game']['setup']['mutation_offer'][:1]}})
      else:
       available=[x for x in ('-2,-2','2,-2','-2,2','2,2') if x not in current['game']['setup']['choices'].values()]
       req(client,'/api/action',{'rev':current['rev'],'action':'setup_choose','params':{'region':available[0]}})
   self.assertIsNone(req(a,'/api/state')['game']['setup'])
   self.assertEqual([r['id'] for r in req(b,'/api/state')['game']['regions']],[r['id'] for r in s['game']['regions']])
   for player in server.ROOM.game.players:player.mutation='Blue-Blooded'
   self.assertIsNone(req(b,'/api/state')['game']['players'][0]['resources'])
   with self.assertRaises(urllib.error.HTTPError): req(b,'/api/action',{'rev':s['rev'],'action':'prepare'})
   s=req(a,'/api/action',{'rev':s['rev'],'action':'prepare'});self.assertEqual(s['game']['phase'],'Actions')
   with self.assertRaises(urllib.error.HTTPError):req(a,'/api/action',{'rev':s['rev']-1,'action':'roll_resources'})
   s=req(a,'/api/action',{'rev':s['rev'],'action':'roll_resources','params':{'choices':['Wood','Wheat']}})
   if s['game']['pending']:s=req(a,'/api/action',{'rev':s['rev'],'action':'resolve_wild','params':{'choices':['Wood']*s['game']['pending'].count('Wild')}})
   notice=s['game']['roll_notice'];self.assertIsNotNone(notice);self.assertEqual(req(b,'/api/state')['game']['roll_notice'],notice)
   s=req(a,'/api/action',{'rev':s['rev'],'action':'end_turn'});self.assertEqual(s['game']['current'],1)
   s=req(b,'/api/state');self.assertEqual(s['me'],1);s=req(b,'/api/action',{'rev':s['rev'],'action':'prepare'});self.assertEqual(s['game']['phase'],'Actions')
   self.assertEqual(req(b,'/api/state')['me'],1)
   req(a,'/api/takeover',{'index':1});self.assertIsNone(req(b,'/api/state')['me']);self.assertTrue(req(a,'/api/state')['game']['players'][1]['ai'])
   self.assertIsNone(req(a,'/api/reset',{})['game'])
  finally:srv.shutdown();srv.server_close();t.join()
if __name__=='__main__':unittest.main()
