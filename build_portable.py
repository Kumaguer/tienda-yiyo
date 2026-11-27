"""Construye una carpeta Windows x64 con Python privado y lanzador .NET de Windows."""
from pathlib import Path
import sys
import shutil
import subprocess
import zipfile

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'entrega'/'Tienda Yiyo actualizada'
RUNTIME=Path(sys.executable).parent


def build():
    OUT.mkdir(parents=True,exist_ok=True)
    runtime=OUT/'runtime'
    runtime.mkdir(exist_ok=True)
    for name in ['python.exe','pythonw.exe','python3.dll','python312.dll','vcruntime140.dll','vcruntime140_1.dll','LICENSE.txt']:
        if not (runtime/name).exists():
            shutil.copy2(RUNTIME/name,runtime/name)
    for name in ['Lib','DLLs','tcl']:
        if not (runtime/name).exists():
            shutil.copytree(RUNTIME/name,runtime/name,
                            ignore=shutil.ignore_patterns('site-packages','__pycache__','test','tests','idlelib','ensurepip','*.pdb'))
    (runtime/'Lib'/'site-packages').mkdir(exist_ok=True)
    code=OUT/'codigo'
    code.mkdir(exist_ok=True)
    for name in ['app.py','core.py','test_core.py','test_ui.py']:
        shutil.copy2(ROOT/name,code/name)
    shutil.copy2(ROOT/'LEEME.txt',OUT/'LEEME.txt')
    csc=Path('C:/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe')
    subprocess.run([str(csc),'/nologo','/target:winexe','/platform:x64','/reference:System.Windows.Forms.dll',
                    '/out:'+str(OUT/'Tienda Yiyo.exe'),str(ROOT/'Launcher.cs')],check=True)
    print('Carpeta lista:',OUT)


def archive():
    target=ROOT/'entrega'/'Tienda_Yiyo_Windows_v2.zip'
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in OUT.rglob('*'):
            if p.is_file() and not any(part in ('__pycache__','datos','respaldos','respaldos_previos') for part in p.relative_to(OUT).parts) and not p.name.endswith('.log'):
                z.write(p,p.relative_to(OUT.parent))
    print('ZIP:',target,'MB:',round(target.stat().st_size/1024**2,1))
    update=ROOT/'entrega'/'Actualizacion_Yiyo_v2.zip'
    with zipfile.ZipFile(update,'w',zipfile.ZIP_DEFLATED) as z:
        for name in ['app.py','core.py','test_core.py','test_ui.py']:
            z.write(OUT/'codigo'/name,'codigo/'+name)
        z.write(OUT/'LEEME.txt','LEEME.txt')
    print('Actualización sin datos:',update)


if __name__=='__main__':
    if '--zip-only' not in sys.argv:
        build()
    archive()
