import http.cookiejar, json, socket, threading, unittest, urllib.request
from http.server import ThreadingHTTPServer
from networking import rank_addresses, discover
import server

class NetworkTests(unittest.TestCase):
    def test_rank_active_lan_before_virtual_and_apipa(self):
        a=rank_addresses([{'ip':'169.254.83.107','name':'Ethernet'}, {'ip':'192.168.56.1','name':'VirtualBox Host-Only Network'}, {'ip':'192.168.96.1','name':'vEthernet (WSL)'}, {'ip':'192.168.1.233','name':'Wi-Fi','gateway':True,'profile':'Private'}, {'ip':'127.0.0.1','name':'Loopback'}],8080,'192.168.1.233')
        self.assertEqual(a[0]['url'],'http://192.168.1.233:8080/')
        self.assertTrue(a[0]['recommended']); self.assertTrue(a[-1]['link_local']); self.assertEqual(len(a),4)
    def test_no_apipa_recommendation(self):
        a=rank_addresses([{'ip':'169.254.1.2'}],8080); self.assertFalse(a[0]['recommended'])
    def test_all_interface_listener_and_guest_diagnostics(self):
        server.ROOM=server.Room(); srv=ThreadingHTTPServer(('0.0.0.0',0),server.Handler)
        port=srv.server_address[1]; server.ROOM.adapters=discover(port); server.ROOM.urls=[a['url'] for a in server.ROOM.adapters]
        t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
        host=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        guest=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        local='http://127.0.0.1:'+str(port); lan=next((a['url'].rstrip('/') for a in server.ROOM.adapters if a['recommended']),None)
        def req(opener,base,path,data=None):
            r=urllib.request.Request(base+path,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'}); return json.load(opener.open(r,timeout=4))
        try:
            self.assertTrue(req(host,local,'/api/join',{'name':'Host'})['host'])
            if lan is None: self.skipTest('No non-loopback IPv4 interface available')
            self.assertTrue(req(guest,lan,'/api/health')['ok'])
            with guest.open(lan+'/health',timeout=4) as response:self.assertIn(b'Connection successful',response.read())
            self.assertFalse(req(guest,lan,'/api/join',{'name':'Guest'})['host'])
            self.assertFalse(req(guest,lan,'/api/network')['adapters'])
            n=req(host,local,'/api/network'); self.assertTrue(n['host']); self.assertTrue(n['adapters']); self.assertTrue(any(p['name']=='Guest' and p['online'] for p in n['players']))
            req(host,local,'/api/claim',{'species':'Cows'}); req(guest,lan,'/api/claim',{'species':'Sheep'}); req(host,local,'/api/start',{});
            self.assertEqual(req(guest,lan,'/api/state')['me'],1)
            with guest.open(lan+'/assets/animal_sheep.png?v=82',timeout=4) as response:self.assertTrue(response.read().startswith(b'\x89PNG'))
        finally:srv.shutdown();srv.server_close();t.join()
