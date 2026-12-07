"""Launch the separate PhysX-baked Seattle chasm project."""
from pathlib import Path
import json,subprocess,time
from launch_ruined_seattle import alive_as
OUT=Path(__file__).resolve().parent
PROJECT=OUT.parent.parent
WORK=(PROJECT/'work'/'seattle_cataclysm') if (PROJECT/'outputs').is_dir() else (OUT/'_runtime_cataclysm')
WORK.mkdir(parents=True,exist_ok=True)
KIT=Path(r'C:\Users\renji\kit-app-template\_build\windows-x86_64\release');EXE=KIT/'kit'/'kit.exe'


def main():
    record=WORK/'process.json';old=json.loads(record.read_text(encoding='utf-8')) if record.exists() else {}
    if alive_as(old.get('process_id'),EXE):print(json.dumps({'process_id':old['process_id'],'already_open':True}));return
    args=[str(EXE),str(KIT/'apps'/'my_company.my_usd_composer.kit'),
          '--disable','cesium.omniverse','--enable','omni.volume','--enable','omni.physx','--enable','omni.kit.capture.viewport',
          '--exec',str(OUT/'Open_Cataclysm_Seattle.py'),
          '--/app/content/emptyStageOnStart=true','--/app/settings/persistent=false',
          '--/app/window/enabled=true','--/app/window/title=Seattle Chasm Collapse - USD Composer',
          '--/app/renderer/skipWhileMinimized=false',
          '--/exts/omni.services.transport.server.http/host=127.0.0.1',
          '--/log/file='+str(WORK/'composer.log')]
    startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=1
    with open(WORK/'stdout.log','wb') as output,open(WORK/'stderr.log','wb') as error:
        process=subprocess.Popen(args,cwd=str(KIT),stdout=output,stderr=error,startupinfo=startup)
    result={'process_id':process.pid,'started':time.time()};record.write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result))


if __name__=='__main__':main()
