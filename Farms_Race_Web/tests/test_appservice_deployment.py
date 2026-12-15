import importlib.util
import subprocess
import unittest
from pathlib import Path
from urllib.error import URLError
from unittest.mock import patch


spec = importlib.util.spec_from_file_location(
    'deploy_if_running', Path(__file__).resolve().parents[1] / 'azure' / 'deploy_if_running.py'
)
deployment = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deployment)


class AppServiceDeploymentTests(unittest.TestCase):
    @patch.object(deployment, 'urlopen')
    @patch.object(deployment.subprocess, 'run')
    def test_running_app_is_deployed(self, run, urlopen):
        run.return_value.stdout = '{"state": "Running", "host": "game.example"}'
        urlopen.return_value.__enter__.return_value.status = 200
        deployment.deploy_if_running('group', 'game', 'game.zip')
        self.assertEqual(run.call_count, 2)
        urlopen.assert_called_once_with('https://game.example/health', timeout=30)
        command = run.call_args.args[0]
        self.assertEqual(command[:3], ['az', 'webapp', 'deploy'])
        self.assertEqual(command[command.index('--src-path') + 1], 'game.zip')
        self.assertTrue(run.call_args.kwargs['check'])

    @patch.object(deployment.subprocess, 'run')
    def test_stopped_app_is_not_deployed(self, run):
        run.return_value.stdout = '{"state": "Stopped", "host": "game.example"}'
        deployment.deploy_if_running('group', 'game', 'game.zip')
        self.assertEqual(run.call_count, 1)

    @patch.object(deployment, 'urlopen')
    @patch.object(deployment.subprocess, 'run')
    def test_unreachable_app_is_not_deployed(self, run, urlopen):
        run.return_value.stdout = '{"state": "Running", "host": "game.example"}'
        urlopen.side_effect = URLError('unavailable')
        deployment.deploy_if_running('group', 'game', 'game.zip')
        self.assertEqual(run.call_count, 1)

    @patch.object(deployment.subprocess, 'run')
    def test_unexpected_state_and_cli_failure_are_not_silenced(self, run):
        run.return_value.stdout = '{"state": "Starting", "host": "game.example"}'
        with self.assertRaises(RuntimeError):
            deployment.deploy_if_running('group', 'game', 'game.zip')
        self.assertEqual(run.call_count, 1)
        run.side_effect = subprocess.CalledProcessError(1, 'az')
        with self.assertRaises(subprocess.CalledProcessError):
            deployment.deploy_if_running('group', 'game', 'game.zip')


if __name__ == '__main__':
    unittest.main()
