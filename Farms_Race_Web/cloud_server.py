"""Multi-game service for an HTTPS reverse proxy."""
import argparse
import gzip
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import threading
import time
from http.cookies import SimpleCookie
from urllib.parse import urlsplit

from checkpoint_store import BlobCheckpointStore, CheckpointError, FileCheckpointStore, checkpoint_key
from engine import SPECIES
from game_checkpoint import dump_game, load_game
from remote_host import https_url
from server import GameServer, Handler, Room


LOG = logging.getLogger('farms.cloud')
ROOM_CODE = re.compile(r'^[A-Za-z0-9_-]{24}$')
SAVED_FIELDS = (
    'host', 'host_code', 'instance', 'rev', 'sessions', 'advanced_enabled',
    'ai_difficulty', 'player_trading', 'target_vp', 'turn_order_mode',
    'battle_wait_mode', 'mutation_enabled', 'mutation_count',
    'allow_duplicate_mutations', 'double_mutation_switch', 'map_shape_index',
    'terrain', 'map_revision', 'seats', 'multiplayer', 'published',
)


def accepts_gzip(header):
    for entry in header.split(','):
        parts = entry.strip().lower().split(';')
        if parts[0].strip() != 'gzip':
            continue
        for parameter in parts[1:]:
            key, separator, value = parameter.strip().partition('=')
            if separator and key.strip() == 'q':
                try:
                    return 0 < float(value) <= 1
                except ValueError:
                    return False
        return True
    return False


class CloudRoom(Room):
    def __init__(self, store, multiplayer):
        super().__init__()
        self.store = store
        self.mode = 'cloud'
        self.secure = True
        self.multiplayer = multiplayer
        self.published = False
        self.seats = {'Cows': 'human', 'Sheep': 'ai'}
        self.closed = False
        self.storage_error = False
        self.runtime_error = False
        self.last_activity = time.monotonic()

    def game_factions(self):
        return list(self.seats)

    def changed(self):
        super().changed()
        self.last_activity = time.monotonic()
        if self.game:
            try:
                self.store.save(self.host_code, self.checkpoint())
            except (CheckpointError, TypeError, ValueError) as error:
                self.storage_error = True
                LOG.error('Game checkpoint failed: %s', type(error).__name__)
                raise CheckpointError('Game could not be saved. It is paused until the host retries saving.') from error
            self.storage_error = False

    def checkpoint(self):
        fields = {name: getattr(self, name) for name in SAVED_FIELDS}
        fields['sessions'] = {
            token: {key: value for key, value in session.items() if key != 'address'}
            for token, session in self.sessions.items()
        }
        return json.dumps({'version': 1, 'room': fields, 'game': dump_game(self.game)},
                          ensure_ascii=False, allow_nan=False, separators=(',', ':'))

    @classmethod
    def restore(cls, store, recovery_code, data):
        record = json.loads(data)
        if not isinstance(record, dict) or record.get('version') != 1 or not isinstance(record.get('room'), dict):
            raise ValueError('Invalid saved game.')
        fields = record['room']
        if set(fields) != set(SAVED_FIELDS) or not isinstance(fields.get('host_code'), str):
            raise ValueError('Invalid saved game.')
        if not hmac.compare_digest(fields['host_code'], recovery_code):
            raise ValueError('Invalid saved game.')
        room = cls(store, fields['multiplayer'])
        for name in SAVED_FIELDS:
            setattr(room, name, fields[name])
        room.terrain = [tuple(kind) for kind in room.terrain]
        _, room.map_coordinates, _ = room.game_map_shape()
        room.game = load_game(record['game'])
        if not isinstance(room.sessions, dict) or room.host not in room.sessions:
            raise ValueError('Invalid saved game sessions.')
        return room

    def game_map_shape(self):
        from engine import Game
        return Game.map_shape_data(self.map_shape_index)

    def validate_request(self):
        if self.closed:
            raise ValueError('This game has been saved and stopped.')
        if self.storage_error:
            raise CheckpointError('Game is paused because saving failed. The host must retry saving.')
        if self.runtime_error:
            raise CheckpointError('Game is paused because of a server error.')

    def setup_changed(self):
        for session in self.sessions.values():
            session['ready'] = False
        self.changed()

    def claim(self, token, species):
        if species is not None and self.seats.get(species) != 'human':
            raise ValueError('Choose an available human seat.')
        changed = self.sessions[token]['species'] != species
        super().claim(token, species)
        if changed:
            self.setup_changed()

    def validate_start(self, token):
        if self.multiplayer and not self.published:
            raise ValueError('Send invites before starting.')
        for species, seat in self.seats.items():
            if seat == 'human':
                player = next((p for p in self.sessions.values() if p['species'] == species), None)
                if not player:
                    raise ValueError('Every human seat must be claimed.')
                if self.multiplayer and not player.get('ready'):
                    raise ValueError('Every human player must be ready.')

    def state(self, token):
        if self.get(token):
            self.last_activity = time.monotonic()
        state = super().state(token)
        session = self.get(token)
        state.update(service=True, multiplayer=self.multiplayer, published=self.published,
                     seats=self.seats, storage_error=self.storage_error, runtime_error=self.runtime_error)
        if session:
            state['ready'] = session.get('ready', False)
            state['seat_ready'] = {
                p['species']: p.get('ready', False) for p in self.sessions.values() if p['species']
            }
            if token == self.host:
                state['host_recovery_code'] = self.host_code
                state['connection_string'] = self.instance
        else:
            state['game'] = None
        return state

    def tick_once(self):
        with self.lock:
            if self.closed or self.storage_error or self.runtime_error:
                return
            super().tick_once()

    def run(self):
        while not self.closed:
            time.sleep(.85)
            if self.storage_error or self.runtime_error:
                continue
            try:
                self.tick_once()
            except CheckpointError:
                pass
            except Exception:
                LOG.exception('AI processing failed; game paused')
                self.runtime_error = True


class CloudServer(GameServer):
    def __init__(self, address, store, origin, max_rooms=8, start_ticks=True):
        self.store = store
        self.origin = origin.rstrip('/')
        self.max_rooms = max_rooms
        self.start_ticks = start_ticks
        self.rooms = {}
        self.rooms_lock = threading.RLock()
        self.creations = {}
        super().__init__(address, CloudHandler)

    def register(self, room):
        self.expire_idle_rooms()
        with self.rooms_lock:
            if len(self.rooms) >= self.max_rooms:
                raise ValueError('The game service is full. Try again later.')
            if room.instance in self.rooms:
                raise ValueError('This game is already running.')
            self.rooms[room.instance] = room
            if self.start_ticks:
                threading.Thread(target=room.run, daemon=True).start()

    def resume_active(self, code):
        checkpoint_key(code)
        with self.rooms_lock:
            rooms = list(self.rooms.values())
        for room in rooms:
            with room.lock:
                if room.closed or not hmac.compare_digest(room.host_code, code):
                    continue
                token = secrets.token_urlsafe(32)
                room.sessions[token] = room.sessions.pop(room.host)
                room.host = token
                room.changed()
                return room, token
        return None

    def expire_idle_rooms(self):
        with self.rooms_lock:
            rooms = list(self.rooms.items())
        for code, room in rooms:
            with room.lock:
                if time.monotonic() - room.last_activity <= 7200 or room.storage_error or room.runtime_error:
                    continue
                with self.rooms_lock:
                    if self.rooms.get(code) is room:
                        room.closed = True
                        del self.rooms[code]

    def allow_create(self, address):
        with self.rooms_lock:
            now = time.monotonic()
            self.creations = {key: times for key, times in self.creations.items() if times[-1] > now - 60}
            times = self.creations.setdefault(address, [])
            times[:] = [stamp for stamp in times if stamp > now - 60]
            if len(times) >= 3:
                raise ValueError('Too many game creation attempts. Try again later.')
            times.append(now)


class CloudHandler(Handler):
    @property
    def room(self):
        return self.current_room

    def token(self):
        try:
            cookie = SimpleCookie(self.headers.get('Cookie', ''))
            name = 'farms_' + self.room.instance
            return cookie[name].value if name in cookie else None
        except (KeyError, ValueError):
            return None

    def reply(self, data, status=200, token=None):
        raw = json.dumps(data, ensure_ascii=False).encode('utf-8')
        is_state = self.command == 'GET' and urlsplit(self.path).path == '/api/state' and status == 200
        etag = '"' + hashlib.sha256(raw).hexdigest() + '"' if is_state else None
        if etag and self.headers.get('If-None-Match') == etag:
            self.send_response(304)
            self.send_header('Cache-Control', 'no-store')
            self.send_header('ETag', etag)
            self.end_headers()
            return
        compressed = accepts_gzip(self.headers.get('Accept-Encoding', ''))
        if compressed:
            raw = gzip.compress(raw, mtime=0)
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Vary', 'Accept-Encoding')
        if compressed:
            self.send_header('Content-Encoding', 'gzip')
        if etag:
            self.send_header('ETag', etag)
        self.send_header('Content-Length', str(len(raw)))
        if token:
            self.send_header('Set-Cookie', f'farms_{self.room.instance}={token}; Path=/; HttpOnly; SameSite=Strict; Secure')
        self.end_headers()
        self.wfile.write(raw)

    def select_room(self):
        code = self.headers.get('X-Farms-Room', '')
        if not ROOM_CODE.fullmatch(code):
            return False
        with self.server.rooms_lock:
            self.current_room = self.server.rooms.get(code)
        return self.current_room is not None

    def read_cloud_request(self):
        origin = self.headers.get('Origin')
        if self.headers.get('Sec-Fetch-Site') == 'cross-site' or (origin is not None and origin != self.server.origin):
            raise ValueError('Cross-origin request denied.')
        if self.headers.get('Content-Type', '').split(';')[0].strip().lower() != 'application/json' or self.headers.get('Transfer-Encoding'):
            raise ValueError('JSON requests required.')
        size = int(self.headers.get('Content-Length', '0'))
        if not 0 < size <= 32768:
            raise ValueError('Invalid request size.')
        data = json.loads(self.rfile.read(size))
        if not isinstance(data, dict):
            raise ValueError('Invalid request.')
        return data

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/api/state' and not self.select_room():
            if self.headers.get('X-Farms-Room'):
                self.reply({'error': 'Game not found.'}, 404)
            else:
                self.reply({'service': True, 'joined': False, 'mode': 'cloud', 'instance': '', 'rev': 0, 'game': None})
            return
        if path.startswith('/api/') and path not in ('/api/state', '/api/rules') and not self.select_room():
            self.reply({'error': 'Game not found.'}, 404)
            return
        if path == '/api/state' and not self.room.published and self.token() != self.room.host:
            self.reply({'error': 'Game not found.'}, 404)
            return
        super().do_GET()

    def do_POST(self):
        path = urlsplit(self.path).path
        try:
            if path in ('/api/cloud/create', '/api/cloud/resume'):
                data = self.read_cloud_request()
                self.server.allow_create(self.client_address[0])
                if path.endswith('/create'):
                    name = data.get('name')
                    mode = data.get('mode')
                    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 24 or mode not in ('single', 'multiplayer'):
                        raise ValueError('Enter a name and choose a game mode.')
                    room = CloudRoom(self.server.store, mode == 'multiplayer')
                    room.instance = secrets.token_urlsafe(18)
                    token = secrets.token_urlsafe(32)
                    room.sessions[token] = {'name': name.strip(), 'species': 'Cows', 'ready': False,
                                            'recovery_code': secrets.token_urlsafe(24)}
                    room.host = token
                else:
                    code = data.get('recovery_code')
                    active = self.server.resume_active(code)
                    if active:
                        room, token = active
                        self.current_room = room
                        self.reply(room.state(token), token=token)
                        return
                    room = CloudRoom.restore(self.server.store, code, self.server.store.load(code))
                    token = secrets.token_urlsafe(32)
                    room.sessions[token] = room.sessions.pop(room.host)
                    room.host = token
                room.public_url = self.server.origin + '/'
                self.server.register(room)
                self.current_room = room
                self.reply(room.state(token), token=token)
                return
            if not self.select_room():
                self.reply({'error': 'Game not found.'}, 404)
                return
            if not self.room.published and self.token() != self.room.host:
                self.reply({'error': 'Game not found.'}, 404)
                return
            if not path.startswith('/api/cloud/'):
                super().do_POST()
                return
            data = self.read_cloud_request()
            with self.room.lock:
                token = self.token()
                session = self.room.get(token)
                if not session:
                    raise ValueError('Join the game first.')
                if path == '/api/cloud/retry-save':
                    if token != self.room.host or not self.room.storage_error:
                        raise ValueError('Only the host can retry a failed save.')
                    self.room.changed()
                else:
                    self.room.validate_request()
                    if path == '/api/cloud/ready':
                        if self.room.game or not session['species'] or type(data.get('ready')) is not bool:
                            raise ValueError('Claim a faction before changing readiness.')
                        session['ready'] = data['ready']
                        self.room.changed()
                    elif path == '/api/cloud/leave':
                        if self.room.game and self.room.game.setup is None:
                            raise ValueError('Return to startup is available during setup only.')
                        if token == self.room.host:
                            self.room.closed = True
                            with self.server.rooms_lock:
                                self.server.rooms.pop(self.room.instance, None)
                        elif not self.room.game:
                            del self.room.sessions[token]
                            self.room.setup_changed()
                        self.reply({'service': True, 'left': True})
                        return
                    elif path == '/api/cloud/publish':
                        if token != self.room.host or not self.room.multiplayer or self.room.game:
                            raise ValueError('Only the multiplayer host can send invites.')
                        self.room.published = True
                        self.room.setup_changed()
                    elif path == '/api/cloud/seats':
                        if token != self.room.host or self.room.game:
                            raise ValueError('Only the host can change seats before starting.')
                        seats = data.get('seats')
                        host_species = data.get('host_species', session['species'])
                        names = {species for species, _, _ in SPECIES}
                        if (not isinstance(seats, dict) or not 2 <= len(seats) <= 4 or
                                any(name not in names or seat not in ('human', 'ai') for name, seat in seats.items()) or
                                not isinstance(host_species, str) or seats.get(host_species) != 'human' or
                                (not self.room.multiplayer and list(seats.values()).count('human') != 1)):
                            raise ValueError('Choose two to four valid seats, including your human seat.')
                        if any(other != token and player['species'] == host_species for other, player in self.room.sessions.items()):
                            raise ValueError('That faction is already claimed.')
                        self.room.seats = {name: seats[name] for name, _, _ in SPECIES if name in seats}
                        session['species'] = host_species
                        for player in self.room.sessions.values():
                            if player['species'] and seats.get(player['species']) != 'human':
                                player['species'] = None
                        self.room.setup_changed()
                    elif path == '/api/cloud/save-stop':
                        if token != self.room.host or not self.room.game:
                            raise ValueError('Only the host can save and stop a running game.')
                        self.room.changed()
                        self.room.closed = True
                        with self.server.rooms_lock:
                            self.server.rooms.pop(self.room.instance, None)
                        self.reply({'service': True, 'stopped': True})
                        return
                    else:
                        self.reply({'error': 'Not found'}, 404)
                        return
                self.reply(self.room.state(token))
        except FileNotFoundError:
            self.reply({'error': 'Saved game not found.'}, 404)
        except CheckpointError as error:
            self.reply({'error': str(error)}, 503)
        except (ValueError, TypeError, KeyError, OverflowError) as error:
            self.reply({'error': str(error) or 'Invalid request.'}, 400)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    origin = os.environ.get('FARMS_PUBLIC_ORIGIN')
    if not origin and os.environ.get('WEBSITE_HOSTNAME'):
        origin = 'https://' + os.environ['WEBSITE_HOSTNAME']
    parser.add_argument('--port', type=int, default=int(os.environ.get('PORT', '8080')))
    parser.add_argument('--origin', default=origin, required=not origin)
    parser.add_argument('--data-dir', default=os.environ.get('FARMS_DATA_DIR'))
    args = parser.parse_args()
    origin = https_url(args.origin).rstrip('/')
    account = os.environ.get('AZURE_STORAGE_ACCOUNT_URL')
    if account:
        store = BlobCheckpointStore(account, os.environ.get('FARMS_STORAGE_CONTAINER', 'checkpoints'))
    elif args.data_dir:
        store = FileCheckpointStore(args.data_dir)
    else:
        parser.error('Configure AZURE_STORAGE_ACCOUNT_URL or FARMS_DATA_DIR for durable saves.')
    logging.basicConfig(level=logging.INFO)
    service = CloudServer(('0.0.0.0', args.port), store, origin)
    try:
        service.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        service.server_close()


if __name__ == '__main__':
    main()
