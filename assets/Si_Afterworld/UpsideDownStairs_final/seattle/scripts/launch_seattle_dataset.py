"""Launch the independent data-response scene with the installed Cesium extension."""
from pathlib import Path
import json
import os
import subprocess
import time

def main():
    root=Path(__file__).resolve().parents[1]
    run=root/'.local'/'dataset_behaviors';run.mkdir(parents=True,exist_ok=True)
    kit=Path(os.environ.get('COMPOSER_ROOT') or Path.home()/'kit-app-template'/'_build'/'windows-x86_64'/'release')
    command=[str(kit/'kit'/'kit.exe'),str(kit/'apps'/'my_company.my_usd_composer.kit'),
        '--ext-folder',str(Path.home()/'AppData'/'Local'/'ov'/'data'/'exts'/'v2'),
        '--enable','cesium.omniverse','--exec',str(root/'scripts'/'open_seattle_dataset.py'),
        '--/app/content/emptyStageOnStart=true','--/app/settings/persistent=false',
        '--/app/renderer/skipWhileMinimized=false','--/app/fastShutdown=true',
        '--/app/window/title=Seattle USGS - Data Driven World',
        '--/exts/omni.services.transport.server.http/host=127.0.0.1']
    with (run/'composer.log').open('wb') as stream:
        child=subprocess.Popen(command,cwd=str(kit),stdout=stream,stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    value={'pid':child.pid,'started':time.time()}
    (run/'process.json').write_text(json.dumps(value),encoding='utf-8')
    print(json.dumps(value))

if __name__=='__main__':main()
