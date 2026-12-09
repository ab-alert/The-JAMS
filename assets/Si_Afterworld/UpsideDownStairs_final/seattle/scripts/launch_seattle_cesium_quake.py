"""Start the installed USD Composer with the editable Seattle shot."""
import argparse
import os
from pathlib import Path
import subprocess


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--render',action='store_true')
    parser.add_argument('--wait',action='store_true',help='Wait for Composer to finish.')
    parser.add_argument('--resume',action='store_true',help='Continue a partial district render.')
    scene=parser.add_mutually_exclusive_group()
    scene.add_argument('--collapse',action='store_true')
    scene.add_argument('--rooftop',action='store_true')
    scene.add_argument('--district',action='store_true')
    args=parser.parse_args()
    if args.resume and not (args.render and args.district):
        parser.error('--resume requires --district --render')
    root=Path(__file__).resolve().parents[1]
    folder=('seattle_district' if args.district else 'seattle_rooftop' if args.rooftop else
            'cesium_collapse_export' if args.collapse else 'cesium_quake_export')
    run=root/'.local'/folder
    run.mkdir(parents=True,exist_ok=True)
    kit=Path(os.environ.get('COMPOSER_ROOT') or Path.home()/'kit-app-template'/'_build'/'windows-x86_64'/'release')
    exts=Path.home()/'AppData'/'Local'/'ov'/'data'/'exts'/'v2'
    env={**os.environ,'SEATTLE_CESIUM_RENDER':str(int(args.render)),
         'SEATTLE_CESIUM_COLLAPSE':str(int(args.collapse)),
         'SEATTLE_CESIUM_ROOFTOP':str(int(args.rooftop)),
         'SEATTLE_CESIUM_DISTRICT':str(int(args.district)),
         'SEATTLE_CESIUM_RESUME':str(int(args.resume))}
    cli=[str(kit/'kit'/'kit.exe'),str(kit/'apps'/'my_company.my_usd_composer.kit'),
         '--ext-folder',str(exts),'--enable','cesium.omniverse',
         '--exec',str(root/'scripts'/'open_seattle_cesium_quake.py'),
         '--/app/content/emptyStageOnStart=true','--/app/settings/persistent=false',
         '--/app/renderer/skipWhileMinimized=false','--/app/fastShutdown=true',
         '--/app/window/title=Seattle Cesium - Earthquake',
         '--/exts/omni.services.transport.server.http/host=127.0.0.1']
    if args.render:
        cli.extend(['--no-window','--/rtx/rendermode=RaytracedLighting',
                    '--/rtx/post/aa/op=3','--/rtx/post/dlss/execMode=0',
                    '--/rtx-transient/dlssg/enabled=false'])
    with (run/('composer_resume.log' if args.resume else 'composer.log')).open('wb') as log:
        process=subprocess.Popen(cli,cwd=str(kit),env=env,stdout=log,stderr=subprocess.STDOUT,
                                 creationflags=subprocess.CREATE_NO_WINDOW if args.render else 0)
    print(process.pid,flush=True)
    return process.wait() if args.wait else 0


if __name__=='__main__':
    raise SystemExit(main())
