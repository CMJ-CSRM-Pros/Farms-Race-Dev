"""Publish the static game client plus a fixed-upstream Pages API proxy.
No credentials or local server files are copied to the deployment directory.
"""
import json, os, re, shutil, subprocess, tempfile, time, urllib.request
from pathlib import Path
from remote_host import https_url

ROOT=Path(__file__).resolve().parent
PROJECT=os.environ.get('FARMS_PAGES_PROJECT','brendan-sandbox-a')
INVITE=os.environ.get('FARMS_PAGES_URL','https://brendan-sandbox-a.pages.dev/')


def tunnel_origin(url):
    if url is None: return None
    normalized=https_url(url)
    if not re.fullmatch(r'https://[a-z0-9-]+\.trycloudflare\.com/', normalized):
        raise ValueError('Expected a Quick Tunnel HTTPS URL.')
    return normalized.rstrip('/')


def build(folder, url, invite=INVITE):
    origin=tunnel_origin(url)
    public=https_url(invite).rstrip('/')
    folder=Path(folder); folder.mkdir(parents=True,exist_ok=True)
    for name in ('index.html','app.js','style.css','interaction.css'):
        shutil.copy2(ROOT/'web'/name,folder/name)
    assets=folder/'assets'; assets.mkdir(exist_ok=True)
    for png in (ROOT/'web'/'assets').glob('*.png'): shutil.copy2(png,assets/png.name)
    worker=(ROOT/'pages_worker.mjs').read_text(encoding='utf-8')
    (folder/'_worker.js').write_text(worker.replace('/*__CONFIG__*/', 'const UPSTREAM='+json.dumps(origin)+';\nconst PUBLIC_ORIGIN='+json.dumps(public)+';'),encoding='utf-8')
    (folder/'_routes.json').write_text(json.dumps({'version':1,'include':['/api/*','/health'],'exclude':[]}),encoding='utf-8')
    (folder/'_headers').write_text("""/*
  X-Content-Type-Options: nosniff
  X-Frame-Options: DENY
  Referrer-Policy: no-referrer
  Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'
/
  Cache-Control: no-store
/index.html
  Cache-Control: no-store
/app.js
  Cache-Control: no-cache
/style.css
  Cache-Control: no-cache
/interaction.css
  Cache-Control: no-cache
""",encoding='utf-8')
    # Never carry forward a V8.5 redirect.
    (folder/'_redirects').unlink(missing_ok=True)


def publish(url, project=PROJECT, invite=INVITE, instance=None):
    try:
        wrangler=shutil.which('wrangler.cmd') or shutil.which('wrangler')
        if not wrangler: raise RuntimeError('Wrangler missing. Install it and run wrangler.cmd login.')
        if not re.fullmatch(r'[a-z0-9-]+',project): raise ValueError('Invalid Pages project name.')
        with tempfile.TemporaryDirectory(prefix='farms-pages-') as tmp:
            build(tmp,url,invite)
            print('Publishing permanent game interface and API route...',flush=True)
            subprocess.run([wrangler,'pages','deploy',tmp,'--project-name',project,'--branch','main'],check=True,timeout=120,cwd=ROOT)
        if instance:
            # A success from Wrangler is not enough: verify the actual permanent URL,
            # including a marker from this Worker and the intended local server instance.
            for i in range(12):
                try:
                    target=https_url(invite)+'api/health'
                    req=urllib.request.Request(target,headers={'Cache-Control':'no-cache','User-Agent':'FarmsRaceHealth/8.6'})
                    with urllib.request.urlopen(req,timeout=7) as response:
                        data=json.load(response)
                        if response.geturl()==target and response.headers.get('X-Farms-Proxy')=='8.6' and data.get('ok') is True and data.get('instance')==instance:
                            print('Permanent invite verified: '+invite,flush=True); return True
                except Exception: pass
                time.sleep(3)
            raise RuntimeError('Pages deployed but the permanent API is not reachable yet. Check project/hostname and Pages Functions settings.')
        print('Published offline-ready interface: '+invite,flush=True)
        return True
    except Exception as exc:
        print('Pages update failed: '+str(exc),flush=True)
        return False

if __name__=='__main__':
    # Optional one-time migration when an old redirect is pointing to a dead tunnel.
    raise SystemExit(0 if publish(None) else 1)
