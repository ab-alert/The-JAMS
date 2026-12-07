"""Launch this contribution in USD Composer with explicit or local Kit paths."""
from pathlib import Path
import argparse
import json
import os
import subprocess

PROJECT = Path(__file__).resolve().parents[1]


def resolve_installation(kit_option=None, app_option=None):
    kit_value = kit_option or os.environ.get('USD_COMPOSER_KIT')
    known_release = Path.home() / 'kit-app-template' / '_build' / 'windows-x86_64' / 'release'
    kit = Path(kit_value).expanduser() if kit_value else known_release / 'kit' / 'kit.exe'
    if kit.is_dir():
        kit = kit / 'kit.exe' if (kit / 'kit.exe').is_file() else kit / 'kit' / 'kit.exe'
    kit = kit.resolve()
    if not kit.is_file():
        raise FileNotFoundError('Set --kit to kit.exe, or set USD_COMPOSER_KIT to its path.')
    app_value = app_option or os.environ.get('USD_COMPOSER_APP')
    if app_value:
        app = Path(app_value).expanduser().resolve()
    else:
        candidates = [
            kit.parent.parent / 'apps' / 'my_company.my_usd_composer.kit',
            kit.parent / 'apps' / 'my_company.my_usd_composer.kit',
            known_release / 'apps' / 'my_company.my_usd_composer.kit',
        ]
        app = next((candidate.resolve() for candidate in candidates if candidate.is_file()), None)
    if app is None or not app.is_file():
        raise FileNotFoundError('Set --app to the Composer .kit application file, or set USD_COMPOSER_APP.')
    return kit, app


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kit', help='Path to kit.exe or its installation directory')
    parser.add_argument('--app', help='Path to the Composer application .kit configuration')
    args = parser.parse_args(argv)
    scene = PROJECT / 'Seattle_Cinematic.usda'
    if not scene.is_file():
        raise FileNotFoundError('Seattle_Cinematic.usda must remain beside the scripts folder.')
    kit, app = resolve_installation(args.kit, args.app)
    runtime = PROJECT / '.local' / 'composer'
    runtime.mkdir(parents=True, exist_ok=True)
    command = [
        str(kit), str(app), '--disable', 'cesium.omniverse', '--enable', 'omni.volume',
        '--enable', 'omni.physx', '--exec', str(PROJECT / 'scripts' / 'open_stage.py'),
        '--/app/content/emptyStageOnStart=true', '--/app/settings/persistent=false',
        '--/app/window/enabled=true', '--/app/window/title=Seattle Cinematic - The JAMS',
        '--/app/renderer/skipWhileMinimized=false',
        '--/exts/omni.services.transport.server.http/host=127.0.0.1',
        '--/log/file=' + str(runtime / 'composer.log'),
    ]
    startup = None
    if os.name == 'nt':
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = 1
    with (runtime / 'stdout.log').open('wb') as output, (runtime / 'stderr.log').open('wb') as error:
        process = subprocess.Popen(command, cwd=str(kit.parent), stdout=output, stderr=error, startupinfo=startup)
    result = {'process_id': process.pid, 'scene': str(scene), 'status_file': str(runtime / 'status.json')}
    (runtime / 'process.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
