"""Remote hosting helpers. No external dependencies except optional cloudflared."""
import logging, collections, getpass, hashlib, hmac, os, queue, re, secrets, shutil, subprocess, threading, time
from pathlib import Path
from urllib.parse import urlsplit

class Gate:
    def __init__(self, password):
        if not isinstance(password,str) or not 10 <= len(password) <= 128:
            raise ValueError('Room password must contain 10–128 characters.')
        self.salt=secrets.token_bytes(16)
        self.digest=self._hash(password)
        self.failures=collections.deque()
    def _hash(self, value):
        return hashlib.pbkdf2_hmac('sha256',value.encode('utf-8'),self.salt,300_000)
    def verify(self, value):
        return isinstance(value,str) and len(value)<=128 and hmac.compare_digest(self.digest,self._hash(value))
    def limited(self):
        now=time.monotonic()
        while self.failures and self.failures[0]<=now-60: self.failures.popleft()
        return len(self.failures)>=12
    def failed(self): self.failures.append(time.monotonic())

def ask_password():
    while True:
        password=getpass.getpass('Room password (10+ characters; Enter generates one): ')
        if not password: return secrets.token_urlsafe(15)
        if 10<=len(password)<=128:
            if password==getpass.getpass('Confirm password: '): return password
            print('Passwords do not match.')
        else: print('Use 10–128 characters.')

def https_url(value):
    p=urlsplit(value)
    if p.scheme!='https' or not p.hostname or p.username or p.password or p.path not in ('','/') or p.query or p.fragment:
        raise ValueError('Use a complete HTTPS origin, e.g. https://game.example.com:8443/')
    if p.port is not None and not 1<=p.port<=65535: raise ValueError('Invalid public port.')
    if any(c.isspace() for c in value): raise ValueError('Invalid public URL.')
    host=p.hostname.encode('idna').decode('ascii').lower()
    if ':' in host: host='['+host+']'
    return 'https://'+host+(f':{p.port}' if p.port not in (None,443) else '')+'/'

def find_cloudflared():
    here=Path(__file__).resolve().parent
    for name in ('cloudflared.exe','cloudflared'):
        if (here/name).is_file(): return str(here/name)
    return shutil.which('cloudflared')

def stop_tunnel(proc):
    if proc and proc.poll() is None:
        proc.terminate()
        try: proc.wait(timeout=5)
        except subprocess.TimeoutExpired: proc.kill(); proc.wait()

def start_tunnel(port, stop_event=None):
    exe=find_cloudflared()
    if not exe: raise RuntimeError('cloudflared is missing. Install it from https://developers.cloudflare.com/tunnel/downloads/ or put cloudflared.exe beside server.py.')
    protocol=os.environ.get('FARMS_TUNNEL_PROTOCOL','auto').lower()
    if protocol not in ('auto','http2','quic'): raise ValueError('FARMS_TUNNEL_PROTOCOL must be auto, http2 or quic.')
    proc=subprocess.Popen([exe,'tunnel','--protocol',protocol,'--url',f'http://127.0.0.1:{port}'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',bufsize=1)
    found=queue.Queue()
    def drain():
        for line in proc.stdout:
            print('[tunnel] '+line.rstrip(),flush=True)
            logging.getLogger('farms.tunnel').info('[cloudflared] '+line.rstrip())
            match=re.search(r'https://[a-z0-9-]+\.trycloudflare\.com\b',line)
            if match and urlsplit(match.group(0)).hostname not in ('api.trycloudflare.com','www.trycloudflare.com'): found.put(match.group(0)+'/')
        found.put(None)
    threading.Thread(target=drain,daemon=True).start()
    try:
        deadline=time.monotonic()+75
        while True:
            if stop_event is not None and stop_event.is_set(): raise RuntimeError('Tunnel startup cancelled.')
            if time.monotonic()>=deadline: raise RuntimeError('Tunnel startup timed out.')
            try:
                url=found.get(timeout=1); break
            except queue.Empty: continue
        if not url: raise RuntimeError('Tunnel exited before receiving a public URL. Check the output above.')
        return proc,https_url(url)
    except BaseException:
        stop_tunnel(proc)
        raise
