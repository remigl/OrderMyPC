"""Compiler avec le même interpréteur que celui utilisé pour le paquet Windows."""
from pathlib import Path
import json, os, shutil, subprocess, sys

if __name__=='__main__':
    root=Path(__file__).resolve().parent
    native=root/'native'
    env=dict(os.environ,PYO3_PYTHON=sys.executable)
    subprocess.run(['cargo','build','--release'],cwd=native,env=env,check=True)
    data=json.loads(subprocess.check_output(['cargo','metadata','--locked','--format-version','1'],cwd=native,env=env))
    dll=Path(data['target_directory'])/'release'/'sorter_native.dll'
    shutil.copy2(dll,root/'sorter_native.pyd')
    licenses=root/'build'/'rust-licenses'
    licenses.mkdir(parents=True,exist_ok=True)
    shutil.copy2(native/'Cargo.lock',licenses/'Cargo.lock')
    for package in data['packages']:
        if not package['source']: continue
        dest=licenses/(package['name']+'-'+package['version'])
        dest.mkdir(exist_ok=True)
        for f in Path(package['manifest_path']).parent.iterdir():
            if f.is_file() and f.name.upper().startswith(('LICENSE','COPYING','NOTICE')):
                shutil.copy2(f,dest/f.name)
