"""Remote authorization and HTTPS integration (no live external tunnel required)."""
import http.cookiejar, json, ssl, subprocess, tempfile, threading, unittest, urllib.request, urllib.error, shutil
from pathlib import Path
from unittest.mock import patch
import server
from remote_host import Gate, https_url, start_tunnel, stop_tunnel

class RemoteTests(unittest.TestCase):
    def setUp(self):
        server.ROOM=server.Room(); self.room=server.ROOM
        self.room.mode='proxy'; self.room.secure=True; self.room.gate=Gate('a-private-room-password')
        self.room.public_url='https://game.example.test/'
        self.srv=server.GameServer(('127.0.0.1',0),server.Handler)
        self.thread=threading.Thread(target=self.srv.serve_forever,daemon=True); self.thread.start()
        self.base='http://127.0.0.1:'+str(self.srv.server_address[1]); self.client=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def tearDown(self):
        self.srv.shutdown(); self.srv.server_close(); self.thread.join()
    def req(self,path,data=None,cookie=None,origin=None,ctype='application/json'):
        h={'Content-Type':ctype}
        if cookie: h['Cookie']=cookie
        if origin: h['Origin']=origin
        r=urllib.request.Request(self.base+path,data=None if data is None else json.dumps(data).encode(),headers=h)
        with self.client.open(r,timeout=5) as f:return json.load(f),f.headers
    def join(self,name,code=None):
        s,h=self.req('/api/join',{'name':name,'password':'a-private-room-password','host_code':code},origin=self.room.public_url.rstrip('/'))
        return s,h['Set-Cookie'].split(';')[0],h['Set-Cookie']
    def denied(self,status,*args,**kwargs):
        with self.assertRaises(urllib.error.HTTPError) as ctx:self.req(*args,**kwargs)
        self.assertEqual(ctx.exception.code,status)
    def test_password_and_host_identity(self):
        self.denied(403,'/api/join',{'name':'Guest','password':'wrong'})
        self.denied(403,'/api/join',{'name':'Guest','password':'a-private-room-password','host_code':'wrong'})
        self.assertFalse(self.room.sessions)
        g,gc,header=self.join('Guest'); self.assertFalse(g['host']); self.assertIsNone(self.room.host)
        self.assertIn('Secure',header); self.assertIn('HttpOnly',header); self.assertIn('SameSite=Strict',header)
        self.denied(400,'/api/start',{},cookie=gc)
        h,hc,_=self.join('Host',self.room.host_code); self.assertTrue(h['host']); self.assertEqual(h['public_url'],self.room.public_url)
        self.req('/api/claim',{'species':'Cows'},cookie=hc); self.req('/api/claim',{'species':'Sheep'},cookie=gc)
        self.req('/api/start',{},cookie=hc)
        anon,_=self.req('/api/state'); self.assertIsNone(anon['game']); self.assertEqual(anon['slots'],[])
        self.assertTrue(anon['password_required']); self.denied(403,'/api/action',{'action':'prepare'})
        self.assertIsNone(self.req('/api/state',cookie=gc)[0]['game']['players'][0]['resources'])
        self.assertEqual(self.req('/api/state',cookie=gc)[0]['me'],1)
        self.assertFalse(self.req('/api/network',cookie=gc)[0]['host'])
        self.assertEqual(self.req('/api/network')[0]['players'],[])
        self.assertTrue(self.req('/api/health')[0]['ok']); self.assertNotIn('server_address',self.req('/api/health')[0])
    def test_recovery_and_csrf(self):
        g,gc,_=self.join('Guest')
        self.denied(403,'/api/join',{'name':'Guest','host_code':'bad'},cookie=gc)
        self.denied(403,'/api/claim',{'species':'Cows'},cookie=gc,origin='https://attacker.example')
        self.denied(415,'/api/claim',{'species':'Cows'},cookie=gc,ctype='text/plain')
        self.assertTrue(self.req('/api/join',{'name':'Guest','host_code':self.room.host_code},cookie=gc)[0]['host'])
        self.assertTrue(self.req('/api/state',cookie=gc)[0]['host'])
    def test_bruteforce_limit(self):
        for _ in range(12): self.denied(403,'/api/join',{'name':'Guest','password':'bad'})
        self.denied(429,'/api/join',{'name':'Guest','password':'a-private-room-password'})
        self.assertFalse(self.room.sessions)
    def test_static_allowlist_and_headers(self):
        for path in ['/assets/../server.py','/assets/%2e%2e/server.py','/assets/','/server.py']:
            for method in ['GET','HEAD']:
                with self.assertRaises(urllib.error.HTTPError) as e:self.client.open(urllib.request.Request(self.base+path,method=method),timeout=3)
                self.assertEqual(e.exception.code,404)
        with self.client.open(self.base+'/assets/animal_pigs.png',timeout=3) as r:
            self.assertTrue(r.read().startswith(b'\x89PNG'));self.assertIn("frame-ancestors 'none'",r.headers['Content-Security-Policy'])

class HelperTests(unittest.TestCase):
    def test_url_validation(self):
        self.assertEqual(https_url('https://example.test:8443'),'https://example.test:8443/')
        for url in ['http://example.test','https://example.test/path','https://user:pass@example.test','https://example.test/?x=y']:
            with self.assertRaises(ValueError):https_url(url)
    def test_tunnel_parser_and_cleanup(self):
        # Fake the vendor executable, not the actual external service.
        with tempfile.TemporaryDirectory() as d:
            exe=Path(d)/'fake-cloudflared'; exe.write_text('#!/bin/sh\necho "https://test-farm.trycloudflare.com"\nexec sleep 60\n');exe.chmod(0o700)
            with patch('remote_host.find_cloudflared',return_value=str(exe)):
                proc,url=start_tunnel(8080)
                try:self.assertEqual(url,'https://test-farm.trycloudflare.com/')
                finally:stop_tunnel(proc)
                self.assertIsNotNone(proc.poll()); proc.stdout.close()
    @unittest.skipUnless(shutil.which('openssl'),'openssl needed to generate a temporary test certificate')
    def test_direct_tls_cookie_reconnect(self):
        with tempfile.TemporaryDirectory() as d:
            cert=Path(d)/'cert.pem';key=Path(d)/'key.pem'
            subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost','-keyout',str(key),'-out',str(cert)],check=True,capture_output=True)
            context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);context.load_cert_chain(cert,key)
            server.ROOM=server.Room();server.ROOM.mode='direct';server.ROOM.secure=True;server.ROOM.gate=Gate('test-room-password')
            srv=server.GameServer(('127.0.0.1',0),server.Handler,tls_context=context);t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
            base='https://localhost:'+str(srv.server_address[1]);server.ROOM.public_url=base+'/'
            clients=[urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=str(cert))),urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())) for _ in range(2)]
            def call(c,path,data=None):
                with c.open(urllib.request.Request(base+path,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json','Origin':base}),timeout=5) as f:return json.load(f)
            try:
                self.assertTrue(call(clients[0],'/api/join',{'name':'Host','password':'test-room-password','host_code':server.ROOM.host_code})['host'])
                self.assertFalse(call(clients[1],'/api/join',{'name':'Guest','password':'test-room-password'})['host'])
                call(clients[0],'/api/claim',{'species':'Cows'});call(clients[1],'/api/claim',{'species':'Sheep'});call(clients[0],'/api/start',{})
                self.assertEqual(call(clients[1],'/api/state')['me'],1)
                self.assertTrue(call(clients[0],'/api/state')['host'])
                state=call(clients[0],'/api/state')
                self.assertIn(state['me'],state['game']['setup']['pending'])
                state=call(clients[0],'/api/action',{'rev':state['rev'],'action':'setup_roll','params':{}})
                self.assertEqual(len(state['game']['setup']['rolls'][state['me']]),1)
            finally:srv.shutdown();srv.server_close();t.join()
