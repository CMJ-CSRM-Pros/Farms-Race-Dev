"""Farms Race Web — LAN and password-protected remote host."""
import os, argparse, json, secrets, socket, threading, time, webbrowser, ipaddress, sys, ssl, hmac, random
from remote_host import Gate, ask_password, https_url, start_tunnel, stop_tunnel, find_cloudflared
from networking import discover
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit
from http.cookies import SimpleCookie
from engine import TURN_ORDER_MODES, BATTLE_WAIT_MODES, TARGET_VP, Game, SPECIES, RESOURCE_TYPES, REGION_TYPES, MAP_SHAPE_COUNT, SPY_CARD_LIBRARY, MUTATION_CARD_LIBRARY, BARN_COST, ARMORY_COST, SPY_COST, NUKE_COST
from checkpoint_store import CheckpointError

WEB=Path(__file__).resolve().parent/'web'
VERSION="9.0"

# Cloudflare Pages project name and its assigned public hostname are distinct.
PAGES_PROJECT = os.environ.get("FARMS_PAGES_PROJECT", "brendan-sandbox-a")
PAGES_INVITE_URL = os.environ.get("FARMS_PAGES_URL", "https://brendan-sandbox-a.pages.dev/")

def publish_invite(url):
    from pages_proxy import publish
    return publish(url,PAGES_PROJECT,PAGES_INVITE_URL,ROOM.instance)


class Room:
    def __init__(self):
        self.lock=threading.RLock(); self.sessions={}; self.host=None; self.game=None; self.rev=0; self.host_code=secrets.token_urlsafe(18); self.instance=secrets.token_hex(8); self.urls=[]; self.adapters=[]; self.bind="0.0.0.0"; self.port=8080; self.started=time.time(); self.gate=None; self.mode="lan"; self.public_url=None; self.secure=False
        self.target_vp=TARGET_VP
        self.advanced_enabled=False; self.ai_difficulty="normal"; self.player_trading=False; self.turn_order_mode="default"; self.battle_wait_mode="active"; self.mutation_enabled=False; self.mutation_count=2; self.allow_duplicate_mutations=False; self.double_mutation_switch=False; self.map_shape_index=0; _,self.map_coordinates,_=Game.map_shape_data(self.map_shape_index); self.terrain=Game.random_terrain(); self.map_revision=1; self.tunnel_status="idle"; self.pages_enabled=True
    def disable_advanced(self):
        self.target_vp=TARGET_VP
        self.advanced_enabled=False; self.ai_difficulty="normal"; self.player_trading=False; self.turn_order_mode="default"; self.battle_wait_mode="active"
        self.mutation_enabled=False; self.mutation_count=2; self.allow_duplicate_mutations=False; self.double_mutation_switch=False
        self.map_shape_index=0; _,self.map_coordinates,_=Game.map_shape_data(0); self.terrain=Game.random_terrain(); self.map_revision+=1
    def redesign_map(self):
        old_terrain=dict(zip(self.map_coordinates,self.terrain))
        self.map_shape_index=(self.map_shape_index+1)%MAP_SHAPE_COUNT
        _,self.map_coordinates,_=Game.map_shape_data(self.map_shape_index)
        if self.map_shape_index==MAP_SHAPE_COUNT-1:
            self.terrain=Game.island_terrain()
            self.map_revision+=1; self.changed()
            return
        by_coordinate={}
        remaining=dict.fromkeys(REGION_TYPES,5)
        for coordinate in self.map_coordinates:
            if coordinate in old_terrain:
                kind=old_terrain[coordinate]
                by_coordinate[coordinate]=kind
                remaining[kind]-=1
        new_terrain=[kind for kind,count in remaining.items() for _ in range(count)]
        random.shuffle(new_terrain)
        for coordinate in self.map_coordinates:
            if coordinate not in by_coordinate:
                by_coordinate[coordinate]=new_terrain.pop()
        self.terrain=[by_coordinate[coordinate] for coordinate in self.map_coordinates]
        self.map_revision+=1; self.changed()
    def randomize_map(self):
        self.terrain=Game.island_terrain(randomize=True) if self.map_shape_index==MAP_SHAPE_COUNT-1 else Game.random_terrain()
        self.map_revision+=1; self.changed()
    def changed(self): self.rev+=1
    def get(self,token): return self.sessions.get(token)
    def player_index(self,species):
        players=self.game.players if self.game else None
        return next((i for i,p in enumerate(players) if p.species==species),None) if players else next((i for i,s in enumerate(SPECIES) if s[0]==species),None)
    def validate_start(self,token): pass
    def validate_request(self): pass
    def game_factions(self): return None
    def setup_changed(self): pass
    def claim(self,token,species):
        if self.game: raise ValueError('Match already started.')
        if species is not None and species not in [s[0] for s in SPECIES]: raise ValueError('Unknown faction.')
        if species is not None and any(t!=token and p['species']==species for t,p in self.sessions.items()): raise ValueError('Faction already claimed.')
        self.sessions[token]['species']=species; self.changed()
    def state(self,token):
        session=self.get(token); host=token==self.host and session is not None
        if self.gate and not session:
            return dict(instance=self.instance,rev=self.rev,joined=False,host=False,me=None,name="",slots=[],urls=[],game=None,password_required=True,mode=self.mode)
        species=session['species'] if session else None
        idx=self.player_index(species)
        state=dict(instance=self.instance,rev=self.rev,joined=bool(session),host=host,me=idx,name=session['name'] if session else '',slots=[dict(species=s,color=c,name=next((p['name'] for p in self.sessions.values() if p['species']==s),None),mine=species==s) for s,c,_ in SPECIES],urls=self.urls if host else [],game=self.game.snapshot(idx) if self.game else None)
        state.update(password_required=bool(self.gate),mode=self.mode,public_url=(PAGES_INVITE_URL if self.mode=='tunnel' and self.pages_enabled else self.public_url) if host else None)
        if session:
            state['spectators']=sum(p['species'] is None for p in self.sessions.values())
            state['recovery_code']=session['recovery_code']
            if self.mode=='tunnel' and self.pages_enabled: state['permanent_invite']=PAGES_INVITE_URL
            state['tunnel_status']=self.tunnel_status
            if not self.game:
                state['advanced_enabled']=self.advanced_enabled
                state['target_vp']=self.target_vp
                state['ai_difficulty']=self.ai_difficulty
                state['player_trading']=self.player_trading
                state['turn_order_mode']=self.turn_order_mode
                state['battle_wait_mode']=self.battle_wait_mode
                state['mutation_enabled']=self.mutation_enabled
                state['mutation_count']=self.mutation_count
                state['allow_duplicate_mutations']=self.allow_duplicate_mutations
                state['double_mutation_switch']=self.double_mutation_switch
                state['map_revision']=self.map_revision
                shape_name,_,starting_coords=Game.map_shape_data(self.map_shape_index)
                state['map_shape_index']=self.map_shape_index
                state['map_shape_name']=shape_name
                state['map_shape_count']=MAP_SHAPE_COUNT
                state['map_preview']=[dict(q=q,r=r,terrain=kind[0],resource=kind[1],start=starting_coords.index((q,r)) if (q,r) in starting_coords else None) for (q,r),kind in zip(self.map_coordinates,self.terrain)]
        return state
    def tick_once(self):
        with self.lock:
            normal_ai=self.game and (self.game.players[self.game.events[-1]['idx']].is_ai_slot if self.game.events else self.game.current_player.is_ai_slot)
            battle_auto=self.game and (self.game.battle_ai_pending() or self.game.battle_timeout_due())
            trade_auto=self.game and self.game.trade_ai_pending()
            if self.game and self.game.setup is None and self.game.round_roll is None and not self.game.game_over and (self.mode!="tunnel" or self.tunnel_status=="online") and (normal_ai or battle_auto or trade_auto):
                self.game.ai_step(); self.changed()
    def tick(self):
        while True:
            time.sleep(.85)
            try: self.tick_once()
            except Exception as e:
                print('AI error:',repr(e))
                with self.lock:
                    self.game.status='AI error; host can restart the match.'; self.changed()
                return

ROOM=Room()
class GameServer(ThreadingHTTPServer):
    daemon_threads=True
    request_queue_size=64
    def __init__(self,*args,tls_context=None,**kwargs):
        self.capacity=threading.BoundedSemaphore(32); self.tls_context=tls_context
        super().__init__(*args,**kwargs)
    def process_request(self,request,address):
        if not self.capacity.acquire(blocking=False):
            self.shutdown_request(request); return
        try: super().process_request(request,address)
        except BaseException: self.capacity.release(); raise
    def process_request_thread(self,request,address):
        try:
            request.settimeout(10)
            if self.tls_context:
                try: request=self.tls_context.wrap_socket(request,server_side=True)
                except (OSError,ssl.SSLError): self.shutdown_request(request); return
            super().process_request_thread(request,address)
        finally: self.capacity.release()

class Handler(SimpleHTTPRequestHandler):
    @property
    def room(self): return ROOM
    def __init__(self,*a,**kw): super().__init__(*a,directory=str(WEB),**kw)
    def log_message(self,fmt,*args):
        if not self.path.startswith('/api/state'): super().log_message(fmt,*args)
    def setup(self):
        self.request.settimeout(10)
        super().setup()
    def end_headers(self):
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if urlsplit(self.path).path in ('/','/index.html','/app.js','/style.css','/interaction.css','/health'):
            self.send_header('Cache-Control','no-store')
        super().end_headers()
    def token(self):
        try:
            cookie=SimpleCookie(self.headers.get('Cookie','')); return cookie['farms_session'].value if 'farms_session' in cookie else None
        except Exception: return None
    def reply(self,data,status=200,token=None):
        raw=json.dumps(data,ensure_ascii=False).encode('utf-8'); self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(raw)))
        if token: self.send_header('Set-Cookie',f'farms_session={token}; Path=/; HttpOnly; SameSite=Strict'+('; Secure' if self.room.secure else ''))
        self.end_headers(); self.wfile.write(raw)
    def do_GET(self):
        path=urlsplit(self.path).path
        if path=='/api/state':
            with self.room.lock:
                session=self.room.get(self.token())
                if session: session.update(last_seen=time.time(), address=self.client_address[0])
                self.reply(self.room.state(self.token()))
        elif path=='/api/health':
            if self.room.gate: self.reply(dict(ok=True,version=VERSION,instance=self.room.instance)); return
            self.reply(dict(ok=True,version=VERSION,instance=self.room.instance,port=self.server.server_address[1],server_address=self.connection.getsockname()[0],client_address=self.client_address[0]))
        elif path=='/api/network':
            with self.room.lock:
                token=self.token(); host=self.room.get(token) is not None and token==self.room.host
                if self.room.gate and not self.room.get(token): self.reply(dict(ok=True,version=VERSION,host=False,mode=self.room.mode,adapters=[],players=[])); return
                self.reply(dict(ok=True,version=VERSION,mode=self.room.mode,password_required=bool(self.room.gate),public_url=(PAGES_INVITE_URL if self.room.mode=='tunnel' and self.room.pages_enabled else self.room.public_url) if host else None,port=self.server.server_address[1],server_address=self.connection.getsockname()[0],client_address=self.client_address[0],host=host,bind=self.room.bind if host else None,adapters=self.room.adapters if host else [],players=[dict(name=p['name'],species=p['species'],address=p.get('address','Unknown'),online=time.time()-p.get('last_seen',0)<10) for p in self.room.sessions.values()] if host else []))
        elif path=='/health':
            raw=b'<!doctype html><meta name="viewport" content="width=device-width"><title>Farms Race connection test</title><body style="background:#15271b;color:#e6edcb;font:18px system-ui;padding:30px"><h1>Connection successful</h1><p>This device can reach the Farms Race server.</p><a style="color:#d9e99e" href="/">Open game</a></body>'
            self.send_response(200); self.send_header('Content-Type','text/html; charset=utf-8'); self.send_header('Content-Length',str(len(raw))); self.end_headers(); self.wfile.write(raw)
        elif path=='/api/rules': self.reply(dict(resources=RESOURCE_TYPES,spies=SPY_CARD_LIBRARY,mutations=MUTATION_CARD_LIBRARY,costs=dict(build_barn=BARN_COST,build_armory=ARMORY_COST,buy_spy=SPY_COST,build_nuke=NUKE_COST)))
        elif path.startswith('/api/'): self.reply({'error':'Not found'},404)
        elif self.static_allowed(path): super().do_GET()
        else: self.send_error(404)
    def static_allowed(self,path):
        if path in ('/','/app.js','/style.css','/interaction.css','/index.html'): return True
        if not path.startswith('/assets/'): return False
        name=path[len('/assets/'):]
        return name in {p.name for p in (WEB/'assets').glob('*.png')} and (WEB/'assets'/name).is_file()
    def do_HEAD(self):
        if self.static_allowed(urlsplit(self.path).path): super().do_HEAD()
        else: self.send_error(404)
    def do_POST(self):
        path=urlsplit(self.path).path
        try:
            origin=self.headers.get('Origin')
            if self.room.mode=='tunnel' and not self.room.public_url:
                self.reply({'error':'Tunnel reconnecting. Try the permanent invite again shortly.'},503); return
            expected=self.room.public_url.rstrip('/') if self.room.public_url else ('https' if self.room.secure else 'http')+'://'+self.headers.get('Host','')
            allowed={expected}
            if self.room.mode=='tunnel' and self.room.pages_enabled: allowed.add(https_url(PAGES_INVITE_URL).rstrip('/'))
            if self.headers.get('Sec-Fetch-Site')=='cross-site' or (origin is not None and origin not in allowed):
                self.reply({'error':'Cross-origin request denied.'},403); return
            if self.headers.get('Content-Type','').split(';')[0].strip().lower()!='application/json' or self.headers.get('Transfer-Encoding'):
                self.reply({'error':'JSON requests required.'},415); return
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=32768: raise ValueError('Invalid request size.')
            data=json.loads(self.rfile.read(n));
            if not isinstance(data,dict): raise ValueError('Invalid request.')
            with self.room.lock:
                self.room.validate_request()
                token=self.token(); session=self.room.get(token)
                if path=='/api/join':
                    code=data.get('host_code')
                    recovery=data.get('recovery_code')
                    recovered=None
                    if recovery:
                        if isinstance(recovery,str) and len(recovery)<=128:
                            recovered=next((t for t,p in self.room.sessions.items() if hmac.compare_digest(p['recovery_code'],recovery)),None) if recovery.isascii() else None
                    if self.room.gate and (not session or code or recovery):
                        if self.room.gate.limited(): self.reply({'error':'Too many failed login attempts. Try again in one minute.'},429); return
                        password_ok=bool(session) or self.room.gate.verify(data.get('password'))
                        code_ok=not code or (isinstance(code,str) and hmac.compare_digest(code.encode('utf-8'),self.room.host_code.encode('utf-8')))
                        if not password_ok or not code_ok or (recovery and recovered is None):
                            self.room.gate.failed(); self.reply({'error':'Incorrect room password or host code.'},403); return
                    elif code and (not isinstance(code,str) or not hmac.compare_digest(code.encode('utf-8'),self.room.host_code.encode('utf-8'))):
                        self.reply({'error':'Incorrect host recovery code.'},403); return
                    if recovery and recovered is None: self.reply({'error':'Incorrect player reconnect code.'},403); return
                    name=data.get('name','');
                    if not isinstance(name,str) or not 1<=len(name.strip())<=24: raise ValueError('Enter a name (1–24 characters).')
                    if recovered is not None:
                        token=recovered; session=self.room.sessions[token]
                    if not session:
                        if len(self.room.sessions)>=32: raise ValueError('Room is full.')
                        token=secrets.token_urlsafe(32); session={'name':name.strip(),'species':None,'recovery_code':secrets.token_urlsafe(24)}; self.room.sessions[token]=session
                    elif not self.room.game: session['name']=name.strip()
                    if data.get('host_code')==self.room.host_code or (self.room.mode=='lan' and self.room.host is None and ipaddress.ip_address(self.client_address[0]).is_loopback): self.room.host=token
                    session.update(last_seen=time.time(),address=self.client_address[0]); self.room.changed(); self.reply(self.room.state(token),token=token); return
                if not session: self.reply({'error':'Join the room first.'},403 if self.room.gate else 400); return
                session.update(last_seen=time.time(),address=self.client_address[0])
                if path=='/api/leave':
                    if self.room.game and self.room.game.setup is None: raise ValueError('Return to startup is available during setup only.')
                    if token==self.room.host:
                        self.room.game=None; self.room.sessions.clear(); self.room.host=None; self.room.disable_advanced(); self.room.changed()
                    elif not self.room.game:
                        del self.room.sessions[token]; self.room.setup_changed(); self.room.changed()
                elif path=='/api/claim': self.room.claim(token,data.get('species'))
                elif path=='/api/advanced_settings':
                    if token!=self.room.host: raise ValueError('Only the host can change advanced setup.')
                    if self.room.game: raise ValueError('Advanced setup is locked after setup starts.')
                    enabled=data.get('enabled')
                    if type(enabled) is not bool: raise ValueError('Invalid advanced setup setting.')
                    if not enabled and self.room.advanced_enabled: self.room.disable_advanced()
                    else: self.room.advanced_enabled=enabled
                    self.room.changed()
                elif path=='/api/ai_difficulty':
                    if token!=self.room.host: raise ValueError('Only the host can set AI difficulty.')
                    if self.room.game: raise ValueError('AI difficulty is locked after setup starts.')
                    if not self.room.advanced_enabled: raise ValueError('Enable advanced setup first.')
                    difficulty=data.get('difficulty')
                    if difficulty not in ('easy','normal','hard'): raise ValueError('Invalid AI difficulty.')
                    self.room.ai_difficulty=difficulty; self.room.changed()
                elif path=='/api/victory_target':
                    if token!=self.room.host: raise ValueError('Only the host can set the victory target.')
                    if self.room.game: raise ValueError('Victory target is locked after setup starts.')
                    if not self.room.advanced_enabled: raise ValueError('Enable advanced setup first.')
                    target=data.get('target_vp')
                    if type(target) is not int or not TARGET_VP<=target<=20: raise ValueError('Invalid victory point target.')
                    self.room.target_vp=target; self.room.changed()
                elif path=='/api/player_trading':
                    if token!=self.room.host: raise ValueError('Only the host can set player trading.')
                    if self.room.game: raise ValueError('Player trading is locked after setup starts.')
                    if not self.room.advanced_enabled: raise ValueError('Enable advanced setup first.')
                    enabled=data.get('enabled')
                    if type(enabled) is not bool: raise ValueError('Invalid player trading setting.')
                    self.room.player_trading=enabled; self.room.changed()
                elif path in ('/api/redesign_map','/api/randomize_map'):
                    if token!=self.room.host: raise ValueError('Only the host can change the map.')
                    if self.room.game: raise ValueError('Map is locked during a match.')
                    if not self.room.advanced_enabled: raise ValueError('Enable advanced setup first.')
                    if path=='/api/randomize_map': self.room.randomize_map()
                    else: self.room.redesign_map()
                elif path=='/api/turn_order':
                    if token!=self.room.host: raise ValueError('Only the host can set turn order.')
                    if self.room.game: raise ValueError('Turn order is locked after setup starts.')
                    if not self.room.advanced_enabled: raise ValueError('Enable advanced setup first.')
                    mode=data.get('mode')
                    if mode not in TURN_ORDER_MODES: raise ValueError('Invalid turn order mode.')
                    self.room.turn_order_mode=mode; self.room.changed()
                elif path=='/api/battle_wait':
                    if token!=self.room.host: raise ValueError('Only the host can set battle response handling.')
                    if self.room.game: raise ValueError('Battle response handling is locked after setup starts.')
                    if not self.room.advanced_enabled: raise ValueError('Enable advanced setup first.')
                    mode=data.get('mode')
                    if mode not in BATTLE_WAIT_MODES: raise ValueError('Invalid battle response mode.')
                    self.room.battle_wait_mode=mode; self.room.changed()
                elif path=='/api/mutation_settings':
                    if token!=self.room.host: raise ValueError('Only the host can set mutation rules.')
                    if self.room.game: raise ValueError('Mutation rules are locked after setup starts.')
                    if not self.room.advanced_enabled: raise ValueError('Enable advanced setup first.')
                    enabled=data.get('enabled'); count=data.get('count'); duplicates=data.get('allow_duplicates'); doubles=data.get('double_switch')
                    if type(enabled) is not bool or type(count) is not int or not 2<=count<=4 or type(duplicates) is not bool or type(doubles) is not bool:
                        raise ValueError('Invalid mutation settings.')
                    if enabled and not duplicates and count*len(self.room.game_factions() or SPECIES)+1>len(MUTATION_CARD_LIBRARY):
                        raise ValueError('That many mutations requires duplicate assignments between factions.')
                    self.room.mutation_enabled=enabled; self.room.mutation_count=count
                    self.room.allow_duplicate_mutations=duplicates; self.room.double_mutation_switch=doubles
                    self.room.changed()
                elif path=='/api/start':
                    if token!=self.room.host: raise ValueError('Only the host can start.')
                    if self.room.game: raise ValueError('Match already started.')
                    self.room.validate_start(token)
                    slots={p['species']:p['name'] for p in self.room.sessions.values() if p['species']}
                    if not slots: raise ValueError('Claim at least one faction.')
                    self.room.game=Game(slots, terrain=self.room.terrain, draft=True, turn_order_mode=self.room.turn_order_mode, battle_wait_mode=self.room.battle_wait_mode, map_shape_index=self.room.map_shape_index, mutation_count=self.room.mutation_count if self.room.mutation_enabled else 1, allow_duplicate_mutations=self.room.allow_duplicate_mutations if self.room.mutation_enabled else False, double_mutation_switch=self.room.double_mutation_switch, ai_difficulty=self.room.ai_difficulty, player_trading=self.room.player_trading, target_vp=self.room.target_vp, factions=self.room.game_factions()); self.room.changed()
                elif path=='/api/reset':
                    if token!=self.room.host: raise ValueError('Only the host can reset.')
                    self.room.game=None; self.room.changed()
                elif path=='/api/takeover':
                    if token!=self.room.host or not self.room.game: raise ValueError('Host only.')
                    i=data.get('index');
                    if type(i) is not int or not 0<=i<len(self.room.game.players): raise ValueError('Invalid faction.')
                    p=self.room.game.players[i]
                    for s in self.room.sessions.values():
                        if s['species']==p.species: s['species']=None
                    p.is_ai_slot=True; p.player_name=None
                    if self.room.game.setup is not None: self.room.game.advance_setup()
                    if self.room.game.round_roll is not None: self.room.game.advance_round_roll()
                    if self.room.game.current_player_index==i and self.room.game.pending_dice is not None:
                        dice=self.room.game.pending_dice; wild=self.room.game.ai_choose_resource_need(i); self.room.game.finish_production(dice,[wild if x=='Wild' else x for x in dice])
                    self.room.game.add_log(f'{p.species} transferred to AI.'); self.room.changed()
                elif path=='/api/action':
                    if not self.room.game: raise ValueError('No match running.')
                    if data.get('rev')!=self.room.rev: raise ValueError('Game state changed. Try again.')
                    idx=self.room.player_index(session['species'])
                    if idx is None: raise ValueError('Spectators cannot play.')
                    action=data.get('action'); params=data.get('params',{})
                    if not isinstance(action,str) or not isinstance(params,dict): raise ValueError('Invalid action.')
                    self.room.game.action(idx,action,params); self.room.changed()
                else: self.reply({'error':'Not found'},404); return
                if path in ('/api/advanced_settings','/api/ai_difficulty','/api/victory_target','/api/player_trading','/api/redesign_map','/api/randomize_map','/api/turn_order','/api/battle_wait','/api/mutation_settings'):
                    self.room.setup_changed()
                self.reply(self.room.state(token))
        except CheckpointError as e: self.reply({'error':str(e)},503)
        except (ValueError,TypeError,KeyError,OverflowError) as e: self.reply({'error':str(e) or 'Invalid request.'},400)
        except (BrokenPipeError,ConnectionResetError,TimeoutError): pass

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=8080)
    parser.add_argument('--bind',default=None,help='IPv4 listener; LAN/direct default all interfaces, tunnel/proxy loopback')
    parser.add_argument('--mode',choices=['lan','tunnel','proxy','direct'],default='lan')
    parser.add_argument('--password',action='store_true',help='Prompt for optional room password in LAN mode; mandatory remotely')
    parser.add_argument('--public-url',help='HTTPS origin for proxy or direct mode')
    parser.add_argument('--cert',help='Trusted TLS certificate chain PEM for direct mode')
    parser.add_argument('--key',help='TLS private key PEM for direct mode')
    parser.add_argument('--no-browser',action='store_true')
    parser.add_argument('--no-pages',action='store_true',help='Do not deploy the permanent Pages invite')
    parser.add_argument('--allow-sleep',action='store_true',help='Do not inhibit idle sleep on Windows')
    args=parser.parse_args()
    if not 0<=args.port<=65535: parser.error('Port must be 0–65535.')
    ROOM.mode=args.mode; ROOM.secure=args.mode!='lan'
    bind=args.bind or ('127.0.0.1' if args.mode in ('tunnel','proxy') else '0.0.0.0')
    if args.mode in ('tunnel','proxy') and bind!='127.0.0.1': parser.error('Tunnel/proxy mode must bind to 127.0.0.1.')
    if args.mode=='tunnel' and not find_cloudflared(): parser.error('Install cloudflared or place cloudflared.exe beside server.py. See REMOTE_HOSTING.md.')
    tls=None
    if args.mode in ('direct','proxy'):
        if not args.public_url: parser.error('--public-url https://your-address/ is required.')
        try: ROOM.public_url=https_url(args.public_url)
        except ValueError as e: parser.error(str(e))
    elif args.public_url: parser.error('--public-url is only for direct or proxy mode.')
    if args.mode=='direct':
        if not args.cert or not args.key: parser.error('Direct internet hosting requires --cert and --key. Use tunnel mode instead if you do not have a trusted certificate.')
        tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); tls.minimum_version=ssl.TLSVersion.TLSv1_2
        try: tls.load_cert_chain(args.cert,args.key)
        except (OSError,ssl.SSLError) as e: parser.error('Cannot load TLS certificate/key: '+str(e))
        print('Direct mode is experimental for trusted small matches; prefer a tunnel or maintained HTTPS proxy. Router/firewall setup is manual.')
    password=None
    if ROOM.secure or args.password:
        try: password=ask_password(); ROOM.gate=Gate(password)
        except (EOFError,KeyboardInterrupt): print('Hosting cancelled.'); return 1
    try: server=GameServer((bind,args.port),Handler,tls_context=tls)
    except OSError as e:
        print(f'Cannot start server on {bind}:{args.port}: {e}',file=sys.stderr); return 1
    port=server.server_address[1]; ROOM.port=port; ROOM.bind=bind
    local=f'http://{"127.0.0.1" if bind=="0.0.0.0" else bind}:{port}/'
    supervisor=None
    awake=False
    try:
        if os.name=='nt' and not args.allow_sleep:
            try:
                import ctypes
                awake=bool(ctypes.windll.kernel32.SetThreadExecutionState(0x80000001))
                if awake: print('Windows idle sleep prevention enabled while hosting.',flush=True)
            except Exception as e: print('Sleep prevention unavailable: '+str(e),flush=True)
        ROOM.pages_enabled=not args.no_pages
        ROOM.adapters=discover(port,bind) if args.mode=='lan' else []
        ROOM.urls=[a['url'] for a in ROOM.adapters if not a['link_local']] if args.mode=='lan' else ([ROOM.public_url] if ROOM.public_url else [])
        url=ROOM.public_url or local
        print(f'\n  FARMS RACE / WEB EDITION {VERSION}\n  Mode: {args.mode}\n  Listener: {bind}:{port}',flush=True)
        if args.mode=='tunnel':
            if ROOM.pages_enabled: print('  PERMANENT INVITE: '+PAGES_INVITE_URL,flush=True)
            def tunnel_update(new_url,status):
                with ROOM.lock:
                    ROOM.public_url=new_url; ROOM.urls=[PAGES_INVITE_URL] if ROOM.pages_enabled else ([new_url] if new_url else []); ROOM.tunnel_status=status; ROOM.changed()
                if new_url: print('  CURRENT TUNNEL: '+new_url,flush=True)
            from tunnel_supervisor import TunnelSupervisor
            supervisor=TunnelSupervisor(port,tunnel_update,publish_invite if ROOM.pages_enabled else None,open_browser=not args.no_browser,browser_url=PAGES_INVITE_URL if ROOM.pages_enabled else None)
        elif ROOM.public_url:
            print('  PUBLIC INVITE: '+ROOM.public_url+'\n  Guest test: '+ROOM.public_url+'health',flush=True)
        else:
            for a in ROOM.adapters: print(f"  {'RECOMMENDED' if a['recommended'] else 'OTHER / CHECK ADAPTER'}: {a['url']}  [{a['name']}, {a['profile']}]",flush=True)
        if password is not None: print('  Room password (share privately): '+password,flush=True)
        print('  Host recovery code (KEEP PRIVATE): '+ROOM.host_code,flush=True)
        if ROOM.secure: print('  Enter both the room password and private host code to claim host controls. Guests enter only the room password.',flush=True)
        print('  Keep this window open. Ctrl+C stops hosting.',flush=True)
        threading.Thread(target=ROOM.tick,daemon=True).start()
        if supervisor: supervisor.start()
        elif not args.no_browser: threading.Timer(.5,lambda:webbrowser.open(url)).start()
        server.serve_forever()
    except KeyboardInterrupt: pass
    except (RuntimeError,OSError,TimeoutError) as e: print('Remote hosting failed: '+str(e),file=sys.stderr); return 1
    except Exception as e: print('Hosting failed: '+str(e),file=sys.stderr); return 1
    finally:
        if supervisor: supervisor.close()
        server.server_close()
        if awake:
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
    return 0
if __name__=='__main__': sys.exit(main())
