"""Launch this separate, editable ruins project in the installed Composer."""
from pathlib import Path
import ctypes
from ctypes import wintypes
import json
import subprocess
import sys
import time

OUT=Path(__file__).resolve().parent
PROJECT=OUT.parent.parent
WORK=(PROJECT/'work'/'seattle_wasteland') if (PROJECT/'outputs').is_dir() else (OUT/'_runtime')
WORK.mkdir(parents=True,exist_ok=True)
KIT=Path(r'C:\Users\renji\kit-app-template\_build\windows-x86_64\release')
EXE=KIT/'kit'/'kit.exe'


def alive_as(pid,expected_path):
    if not pid:
        return False
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    kernel.OpenProcess.restype=wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR,ctypes.POINTER(wintypes.DWORD)]
    kernel.GetExitCodeProcess.argtypes=[wintypes.HANDLE,ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    handle=kernel.OpenProcess(0x1000,False,int(pid))
    if not handle:
        return False
    try:
        code=wintypes.DWORD()
        if not kernel.GetExitCodeProcess(handle,ctypes.byref(code)) or code.value!=259:
            return False
        value=ctypes.create_unicode_buffer(32768)
        size=wintypes.DWORD(len(value))
        if not kernel.QueryFullProcessImageNameW(handle,0,value,ctypes.byref(size)):
            return False
        return Path(value.value).resolve()==expected_path.resolve()
    finally:
        kernel.CloseHandle(handle)


def main():
    record=WORK/'process.json'
    old=json.loads(record.read_text(encoding='utf-8')) if record.exists() else {}
    if alive_as(old.get('process_id'),EXE):
        print(json.dumps({'process_id':old['process_id'],'already_open':True}));return
    args=[str(EXE),str(KIT/'apps'/'my_company.my_usd_composer.kit'),
          '--disable','cesium.omniverse','--enable','omni.volume',
          '--exec',str(OUT/'Open_Standalone_Seattle.py'),
          '--/app/content/emptyStageOnStart=true','--/app/settings/persistent=false',
          '--/app/window/enabled=true','--/app/window/title=Seattle Wasteland - USD Composer',
          '--/app/renderer/skipWhileMinimized=false',
          '--/exts/omni.services.transport.server.http/host=127.0.0.1',
          '--/log/file='+str(WORK/'composer.log')]
    with open(WORK/'stdout.log','wb') as output,open(WORK/'stderr.log','wb') as error:
        startup=subprocess.STARTUPINFO()
        startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow=1
        process=subprocess.Popen(args,cwd=str(KIT),stdout=output,stderr=error,startupinfo=startup)
    result={'process_id':process.pid,'started':time.time()}
    record.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result))


if __name__=='__main__':
    main()

