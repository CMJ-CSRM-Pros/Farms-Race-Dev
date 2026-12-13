"""Exercise actual Pages Worker code in Node against the running Python server.
The mock fetch maps two temporary tunnel origins to the same local game server.
No requests go to Cloudflare.
"""
import json, shutil, subprocess, tempfile, threading, unittest
from pathlib import Path
import server, pages_proxy
from remote_host import Gate

class PagesTests(unittest.TestCase):
    def test_build_only_public_files(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d); (folder/'_redirects').write_text('/ old 302')
            pages_proxy.build(folder,'https://first.trycloudflare.com/')
            self.assertFalse((folder/'_redirects').exists())
            self.assertEqual(set(p.name for p in folder.iterdir()),{'index.html','app.js','style.css','interaction.css','assets','_headers','_worker.js','_routes.json'})
            self.assertIn('https://first.trycloudflare.com',(folder/'_worker.js').read_text())
            self.assertEqual(json.loads((folder/'_routes.json').read_text())['include'],['/api/*','/health'])
            for invalid in ['https://evil.test/','https://abc.trycloudflare.com.evil.test/','https://abc.trycloudflare.com:8443/','https://abc.trycloudflare.com/foo']:
                with self.assertRaises(ValueError): pages_proxy.build(folder,invalid)
            pages_proxy.build(folder,None)
            self.assertIn('const UPSTREAM=null;', (folder/'_worker.js').read_text())

    @unittest.skipUnless(shutil.which('node'),'Node required for Worker integration test')
    def test_stable_origin_cookie_and_match_survive_tunnel_change(self):
        server.ROOM=server.Room(); room=server.ROOM
        room.mode='tunnel'; room.secure=True; room.gate=Gate('private-room-password'); room.public_url='https://second.trycloudflare.com/'; room.tunnel_status='online'
        srv=server.GameServer(('127.0.0.1',0),server.Handler)
        t=threading.Thread(target=srv.serve_forever,daemon=True); t.start()
        try:
            with tempfile.TemporaryDirectory() as d:
                root=Path(d)
                for name,url in [('first','https://first.trycloudflare.com/'),('second','https://second.trycloudflare.com/'),('offline',None)]:
                    dest=root/name; pages_proxy.build(dest,url,server.PAGES_INVITE_URL)
                    (dest/'_worker.js').rename(root/(name+'.mjs'))
                script=Path(__file__).with_name('pages_integration.mjs')
                shutil.copy2(script,root/'run.mjs')
                result=subprocess.run(['node',str(root/'run.mjs'),f'http://127.0.0.1:{srv.server_address[1]}',server.PAGES_INVITE_URL.rstrip('/'),room.host_code],capture_output=True,text=True,timeout=25)
                self.assertEqual(result.returncode,0,result.stdout+'\n'+result.stderr)
                self.assertEqual(len(room.sessions),2)
                self.assertIsNotNone(room.game)
        finally:
            srv.shutdown(); srv.server_close();t.join()
