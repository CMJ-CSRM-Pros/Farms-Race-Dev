import http.client
import gzip
import json
import tempfile
import threading
import unittest
from http.cookies import SimpleCookie

from checkpoint_store import CheckpointError, FileCheckpointStore
from cloud_server import CloudServer


class CloudServiceTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.store = FileCheckpointStore(self.directory.name)
        self.start_server()

    def tearDown(self):
        self.stop_server()
        self.directory.cleanup()

    def start_server(self):
        self.server = CloudServer(('127.0.0.1', 0), self.store, 'https://farm.example', start_ticks=False)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def stop_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def request(self, path, data=None, code=None, cookie=None):
        headers = {}
        if code:
            headers['X-Farms-Room'] = code
        if cookie:
            headers['Cookie'] = cookie
        body = None
        if data is not None:
            headers.update({'Content-Type': 'application/json', 'Origin': 'https://farm.example'})
            body = json.dumps(data)
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=3)
        try:
            conn.request('POST' if data is not None else 'GET', path, body, headers)
            response = conn.getresponse()
            content = json.loads(response.read())
            cookie_header = response.getheader('Set-Cookie')
            parsed = SimpleCookie()
            if cookie_header:
                parsed.load(cookie_header)
            session = '; '.join(f'{name}={morsel.value}' for name, morsel in parsed.items()) or None
            return response.status, content, session
        finally:
            conn.close()

    def create(self, mode='multiplayer', name='Host'):
        status, state, cookie = self.request('/api/cloud/create', {'name': name, 'mode': mode})
        self.assertEqual(status, 200)
        return state, cookie, state['connection_string']

    def test_isolation_invites_readiness_and_faction_indices(self):
        host, a, code = self.create()
        other, b, other_code = self.create('single', 'Other host')
        self.assertNotEqual(code, other_code)
        self.assertEqual(self.request('/api/state', code=other_code, cookie=a)[0], 404)
        self.assertNotIn('host_recovery_code', self.request('/api/state', code=other_code, cookie=a)[1])
        self.assertEqual(self.request('/api/join', {'name': 'Guest'}, code=code)[0], 404)
        seats = {'Cows': 'human', 'Pigs': 'human', 'Chickens': 'ai'}
        self.assertEqual(self.request('/api/cloud/seats', {'seats': seats}, code, a)[0], 200)
        self.assertEqual(self.request('/api/cloud/publish', {}, code, a)[0], 200)
        status, guest, g = self.request('/api/join', {'name': 'Guest'}, code=code)
        self.assertEqual(status, 200)
        self.assertNotIn('host_recovery_code', guest)
        self.assertEqual(self.request('/api/claim', {'species': 'Pigs'}, code, g)[0], 200)
        self.assertEqual(self.request('/api/start', {}, code, a)[0], 400)
        self.request('/api/cloud/ready', {'ready': True}, code, a)
        self.request('/api/cloud/ready', {'ready': True}, code, g)
        self.request('/api/advanced_settings', {'enabled': True}, code, a)
        state = self.request('/api/state', code=code, cookie=g)[1]
        self.assertFalse(state['ready'])
        self.request('/api/cloud/ready', {'ready': True}, code, a)
        self.request('/api/cloud/ready', {'ready': True}, code, g)
        status, state, _ = self.request('/api/start', {}, code, a)
        self.assertEqual(status, 200)
        self.assertEqual([p['species'] for p in state['game']['players']], ['Cows', 'Pigs', 'Chickens'])
        self.assertEqual(self.request('/api/state', code=code, cookie=g)[1]['me'], 1)
        self.assertIsNone(self.request('/api/state', code=other_code, cookie=b)[1]['game'])

    def test_save_stop_and_recovery_after_restart(self):
        host, cookie, code = self.create('single')
        recovery = host['host_recovery_code']
        self.assertEqual(self.request('/api/start', {}, code, cookie)[0], 200)
        state = self.request('/api/state', code=code, cookie=cookie)[1]
        self.assertEqual(self.request('/api/action', {'rev': state['rev'], 'action': 'setup_roll', 'params': {}}, code, cookie)[0], 200)
        before = self.request('/api/state', code=code, cookie=cookie)[1]
        self.assertEqual(self.request('/api/cloud/save-stop', {}, code, cookie)[0], 200)
        self.assertEqual(self.request('/api/action', {}, code, cookie)[0], 404)
        self.stop_server()
        self.start_server()
        self.assertEqual(self.request('/api/cloud/resume', {'recovery_code': 'wrong'})[0], 404)
        status, restored, new_cookie = self.request('/api/cloud/resume', {'recovery_code': recovery})
        self.assertEqual(status, 200)
        self.assertEqual(restored['connection_string'], code)
        self.assertEqual(restored['game']['roll_game_id'], before['game']['roll_game_id'])
        self.assertEqual(restored['game']['setup'], before['game']['setup'])
        self.assertTrue(self.request('/api/state', code=code, cookie=new_cookie)[1]['host'])
        self.assertEqual(self.request('/api/state', code=code, cookie=cookie)[0], 404)

    def test_guest_leaves_setup_and_host_closes_lobby(self):
        _, host, code = self.create()
        self.request('/api/cloud/seats', {'seats': {'Cows': 'human', 'Sheep': 'human'}}, code, host)
        self.request('/api/cloud/publish', {}, code, host)
        _, _, guest = self.request('/api/join', {'name': 'Guest'}, code)
        self.request('/api/claim', {'species': 'Sheep'}, code, guest)
        self.assertEqual(self.request('/api/cloud/leave', {}, code, guest)[0], 200)
        state = self.request('/api/state', code=code, cookie=host)[1]
        self.assertIsNone(next(slot for slot in state['slots'] if slot['species'] == 'Sheep')['name'])
        self.assertEqual(self.request('/api/cloud/leave', {}, code, host)[0], 200)
        self.assertEqual(self.request('/api/state', code=code, cookie=host)[0], 404)
        self.assertEqual(self.request('/api/state', code=code, cookie=guest)[0], 404)

    def test_guest_can_rejoin_during_starting_position_setup(self):
        _, host, code = self.create()
        self.request('/api/cloud/seats', {'seats': {'Cows': 'human', 'Sheep': 'human'}}, code, host)
        self.request('/api/cloud/publish', {}, code, host)
        _, _, guest = self.request('/api/join', {'name': 'Guest'}, code)
        self.request('/api/claim', {'species': 'Sheep'}, code, guest)
        self.request('/api/cloud/ready', {'ready': True}, code, host)
        self.request('/api/cloud/ready', {'ready': True}, code, guest)
        self.assertEqual(self.request('/api/start', {}, code, host)[0], 200)
        self.assertEqual(self.request('/api/cloud/leave', {}, code, guest)[0], 200)
        status, resumed, _ = self.request('/api/join', {'name': 'Guest'}, code, guest)
        self.assertEqual(status, 200)
        self.assertEqual(resumed['me'], 1)
        self.assertIsNotNone(resumed['game']['setup'])

    def test_autosave_survives_unplanned_server_restart(self):
        host, cookie, code = self.create('single')
        recovery = host['host_recovery_code']
        state = self.request('/api/start', {}, code, cookie)[1]
        self.assertEqual(self.request('/api/action', {'rev': state['rev'], 'action': 'setup_roll', 'params': {}}, code, cookie)[0], 200)
        before = self.request('/api/state', code=code, cookie=cookie)[1]['game']['setup']
        self.stop_server()
        self.start_server()
        status, restored, _ = self.request('/api/cloud/resume', {'recovery_code': recovery})
        self.assertEqual(status, 200)
        self.assertEqual(restored['game']['setup'], before)

    def test_recovery_reclaims_host_of_a_still_running_game(self):
        host, old_cookie, code = self.create('single')
        self.assertEqual(self.request('/api/start', {}, code, old_cookie)[0], 200)
        status, resumed, new_cookie = self.request('/api/cloud/resume', {'recovery_code': host['host_recovery_code']})
        self.assertEqual(status, 200)
        self.assertEqual(resumed['connection_string'], code)
        self.assertTrue(resumed['host'])
        self.assertEqual(self.request('/api/state', code=code, cookie=old_cookie)[0], 404)
        self.assertTrue(self.request('/api/state', code=code, cookie=new_cookie)[1]['host'])
        self.stop_server()
        self.start_server()
        status, restored, _ = self.request('/api/cloud/resume', {'recovery_code': host['host_recovery_code']})
        self.assertEqual(status, 200)
        self.assertEqual(restored['game']['roll_game_id'], resumed['game']['roll_game_id'])

    def test_nondefault_factions_keep_compact_player_indices(self):
        _, cookie, code = self.create('single')
        settings = {'seats': {'Pigs': 'human', 'Chickens': 'ai'}, 'host_species': 'Pigs'}
        self.assertEqual(self.request('/api/cloud/seats', settings, code, cookie)[0], 200)
        status, state, _ = self.request('/api/start', {}, code, cookie)
        self.assertEqual(status, 200)
        self.assertEqual(state['me'], 0)
        self.assertEqual([p['species'] for p in state['game']['players']], ['Pigs', 'Chickens'])
        self.assertEqual(self.request('/api/action', {'rev': state['rev'], 'action': 'setup_roll', 'params': {}}, code, cookie)[0], 200)

    def test_state_conditional_response_and_compression(self):
        _, cookie, code = self.create('single')
        self.assertEqual(self.request('/api/start', {}, code, cookie)[0], 200)
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=3)
        headers = {'X-Farms-Room': code, 'Cookie': cookie, 'Accept-Encoding': 'gzip'}
        try:
            conn.request('GET', '/api/state', headers=headers)
            response = conn.getresponse()
            self.assertEqual(response.status, 200)
            self.assertEqual(response.getheader('Content-Encoding'), 'gzip')
            tag = response.getheader('ETag')
            self.assertIsNotNone(json.loads(gzip.decompress(response.read()))['game'])
            conn.request('GET', '/api/state', headers={**headers, 'If-None-Match': tag})
            response = conn.getresponse()
            self.assertEqual(response.status, 304)
            self.assertEqual(response.read(), b'')
            state = self.request('/api/state', code=code, cookie=cookie)[1]
            self.request('/api/action', {'rev': state['rev'], 'action': 'setup_roll', 'params': {}}, code, cookie)
            conn.request('GET', '/api/state', headers={**headers, 'If-None-Match': tag})
            response = conn.getresponse()
            self.assertEqual(response.status, 200)
            self.assertNotEqual(response.getheader('ETag'), tag)
            response.read()
            conn.request('GET', '/api/state', headers={**headers, 'Accept-Encoding': 'gzip;q=0'})
            response = conn.getresponse()
            self.assertIsNone(response.getheader('Content-Encoding'))
            json.loads(response.read())
        finally:
            conn.close()

    def test_save_failure_pauses_until_host_retries(self):
        class FailingStore:
            def __init__(self, wrapped):
                self.wrapped = wrapped
                self.fail = True
            def save(self, code, data):
                if self.fail:
                    raise CheckpointError('disk unavailable')
                self.wrapped.save(code, data)
            def load(self, code):
                return self.wrapped.load(code)

        self.server.store = FailingStore(self.store)
        _, cookie, code = self.create('single')
        self.assertEqual(self.request('/api/start', {}, code, cookie)[0], 503)
        self.assertTrue(self.request('/api/state', code=code, cookie=cookie)[1]['storage_error'])
        self.assertEqual(self.request('/api/action', {}, code, cookie)[0], 503)
        self.server.store.fail = False
        status, state, _ = self.request('/api/cloud/retry-save', {}, code, cookie)
        self.assertEqual(status, 200)
        self.assertFalse(state['storage_error'])
        self.assertIsNotNone(state['game'])


if __name__ == '__main__':
    unittest.main()
