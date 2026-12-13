"""Keep the game process alive independently of ephemeral Quick Tunnels."""
import json, logging, threading, time, urllib.request, webbrowser
from logging.handlers import RotatingFileHandler
from pathlib import Path
from remote_host import start_tunnel, stop_tunnel


def probe(url):
    try:
        req=urllib.request.Request(url+'api/health',headers={'Cache-Control':'no-cache','User-Agent':'FarmsRaceHealth/8.6'})
        with urllib.request.urlopen(req,timeout=8) as response:
            return response.status==200 and json.load(response).get('ok') is True
    except Exception as exc:
        logging.getLogger('farms.tunnel').info('Public health probe failed: %s',exc)
        return False


class TunnelSupervisor:
    def __init__(self, port, update, publish=None, open_browser=True, browser_url=None):
        self.browser_url=browser_url; self.port=port; self.update=update; self.publish=publish; self.open_browser=open_browser
        self.stop=threading.Event(); self.lock=threading.Lock(); self.proc=None
        self.thread=threading.Thread(target=self.run,name='quick-tunnel-supervisor',daemon=True)
        self.log=logging.getLogger('farms.tunnel'); self.log.setLevel(logging.INFO)
        if not self.log.handlers:
            try:
                handler=RotatingFileHandler(Path(__file__).parent/'tunnel-events.log',maxBytes=300000,backupCount=2,encoding='utf-8')
                handler.setFormatter(logging.Formatter('%(asctime)s %(message)s')); self.log.addHandler(handler)
            except OSError: pass
    def note(self,message):
        self.log.info(message); print(message,flush=True)
    def start(self): self.thread.start()
    def close(self):
        self.stop.set()
        with self.lock: proc=self.proc
        stop_tunnel(proc)
        self.thread.join(timeout=3)
    def run(self):
        delay=3; opened=False
        while not self.stop.is_set():
            proc=None; ready=False
            try:
                self.update(None,'reconnecting'); self.note('Starting or restoring Quick Tunnel…')
                proc,url=start_tunnel(self.port,stop_event=self.stop)
                with self.lock: self.proc=proc
                if self.stop.is_set(): break
                # The public endpoint may take a short time to become reachable.
                self.update(url,'connecting')
                deadline=time.monotonic()+150
                while time.monotonic()<deadline:
                    if self.stop.is_set() or proc.poll() is not None: break
                    if probe(url): ready=True; break
                    if self.stop.wait(5): break
                if not ready: raise RuntimeError('Public health check did not succeed within startup grace period. Check cloudflared log and outbound port 7844.')
                self.update(url,'online'); self.note('Tunnel reachable. Existing match and sessions retained.'); delay=3
                if self.open_browser and not opened and not self.publish:
                    opened=True; webbrowser.open(url)
                published=not self.publish; next_publish=0; failures=0
                while not self.stop.is_set() and proc.poll() is None:
                    if not published and time.monotonic()>=next_publish:
                        published=bool(self.publish(url)); next_publish=time.monotonic()+60
                        self.note('Permanent invite updated.' if published else 'Invite update failed; will retry in 60 seconds. Direct fallback: '+url)
                        if published and self.open_browser and not opened:
                            opened=True; webbrowser.open(self.browser_url or url)
                    if self.stop.wait(20) or proc.poll() is not None: break
                    failures=0 if probe(url) else failures+1
                    if failures>=4: raise RuntimeError('Four consecutive public health checks failed.')
                if not self.stop.is_set(): self.note(f'Tunnel process exited (code {proc.poll()}); preserving game.')
            except Exception as e:
                if not self.stop.is_set(): self.note('Tunnel recovery: '+str(e))
            finally:
                stop_tunnel(proc)
                with self.lock: self.proc=None
            if not self.stop.is_set():
                self.update(None,'reconnecting'); self.note(f'Retrying tunnel in {delay} seconds. Do not close the host console.')
                self.stop.wait(delay); delay=min(delay*2,60)
