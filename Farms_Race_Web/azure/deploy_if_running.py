import argparse
import json
import subprocess
from urllib.error import URLError
from urllib.request import urlopen


def deploy_if_running(resource_group, app_name, archive):
    app = json.loads(subprocess.run(
        [
            'az', 'webapp', 'show', '--resource-group', resource_group,
            '--name', app_name, '--query', '{state:state,host:defaultHostName}',
            '--output', 'json',
        ],
        check=True, stdout=subprocess.PIPE, text=True,
    ).stdout)
    state = app['state']
    if state == 'Stopped':
        print('Deployment deferred: the app is stopped. Start it and run this workflow on main.')
        return
    if state != 'Running':
        raise RuntimeError(f'Cannot deploy while the app state is {state!r}.')

    try:
        with urlopen(f"https://{app['host']}/health", timeout=30) as response:
            if response.status != 200:
                print(f'Deployment deferred: the health check returned {response.status}.')
                return
    except (URLError, TimeoutError) as error:
        print(f'Deployment deferred: the app health check failed: {error}')
        return

    subprocess.run(
        [
            'az', 'webapp', 'deploy', '--resource-group', resource_group,
            '--name', app_name, '--src-path', archive, '--type', 'zip',
            '--restart', 'true', '--timeout', '600000',
        ],
        check=True,
    )
    print('Deployment completed.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('resource_group')
    parser.add_argument('app_name')
    parser.add_argument('archive')
    args = parser.parse_args()
    deploy_if_running(args.resource_group, args.app_name, args.archive)
