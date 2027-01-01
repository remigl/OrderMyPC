"""Construction Windows x64 hors ligne à partir des dépendances installées."""
import os,sys,shutil,subprocess,zipfile,uuid
from pathlib import Path
import PyQt5,PIL,importlib.metadata as md
root=Path(__file__).resolve().parent
os.chdir(root)
dist=root/'dist'
dist.mkdir(exist_ok=True)
stage=root/'build'/uuid.uuid4().hex
runtime=stage/'runtime'
runtime.mkdir(parents=True)
base=Path(sys.base_prefix)
qt=Path(PyQt5.__file__).parent
def copy(src,dst):
    dst.parent.mkdir(exist_ok=True,parents=True)
    shutil.copy2(src,dst)
def bundle(src,dst,patterns):
    for pattern in patterns.split():
        for p in src.glob(pattern):
            if p.is_file() and not p.stem.endswith('_d') and '__pycache__' not in p.parts:
                copy(p,dst/p.relative_to(src))
bundle(base,runtime,'pythonw.exe python.exe python3.dll python313.dll vcruntime*.dll LICENSE.txt')
bundle(base/'DLLs',runtime,'*.dll *.pyd')
for p in (base/'Lib').glob('**/*.py'):
    rel=p.relative_to(base/'Lib')
    if rel.parts[0] not in ('site-packages','test','idlelib','tkinter','turtledemo','ensurepip','venv','lib2to3','unittest','distutils'):
        copy(p,runtime/'Lib'/rel)
(runtime/'python313._pth').write_text('.\nLib\n..\n',encoding='ascii')
bundle(qt,runtime/'PyQt5','__init__.py sip*.pyd QtCore.pyd QtWidgets.pyd QtGui.pyd Qt5/bin/Qt5Core.dll Qt5/bin/Qt5Gui.dll Qt5/bin/Qt5Widgets.dll Qt5/bin/*140*.dll Qt5/plugins/platforms/qwindows.dll Qt5/plugins/platforms/qoffscreen.dll Qt5/plugins/imageformats/*.dll Qt5/translations/qtbase_fr.qm')
bundle(Path(PIL.__file__).parent,runtime/'PIL','*.py *.pyd *.dll')
for package in ('PyQt5','PyQt5-Qt5','PyQt5-sip','Pillow'):
    d=md.distribution(package)
    for f in d.files:
        if 'license' in str(f).lower() or 'copying' in str(f).lower(): copy(d.locate_file(f),stage/'licenses'/package/f.name)
copy(root/'sorter_native.pyd',stage/'sorter_native.pyd')
shutil.copytree(root/'build'/'rust-licenses',stage/'licenses'/'rust')
bundle(root,stage,'app.py ensembles.py treemap.py documents.py operations.py indexer.py intelligence.py *.md requirements.txt Launcher.cs build.py demo.py benchmark.py test*.py')
(stage/'smartportable.flag').touch()
compiler=Path(os.environ['WINDIR'])/'Microsoft.NET'/'Framework64'/'v4.0.30319'/'csc.exe'
def compile_exe(path,*args):
    subprocess.run([compiler,'/nologo','/target:winexe','/platform:x64','/r:System.IO.Compression.FileSystem.dll','/r:Microsoft.CSharp.dll','/out:'+str(path),*args,'Launcher.cs'],check=True)
compile_exe(stage/'SmartSorter.exe')
env=dict(os.environ,QT_QPA_PLATFORM='offscreen',PYTHONNOUSERSITE='1')
subprocess.run([runtime/'python.exe','-B','-c','from sorter_native import Engine; assert Engine(2).prefixes([])==[]'],env=env,cwd=stage,check=True,timeout=30)
subprocess.run([runtime/'python.exe','-B',stage/'app.py','--smoke'],env=env,cwd=stage,check=True,timeout=40)
subprocess.run([stage/'SmartSorter.exe','--smoke'],env=env,check=True,timeout=40)
archive=dist/'SmartSorter-Portable.zip'
# Les fichiers de licence de certaines dépendances ont pour date l'époque Unix.
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,strict_timestamps=False) as z:
    for p in stage.rglob('*'):
        if p.is_file() and '__pycache__' not in p.parts: z.write(p,p.relative_to(stage))
with zipfile.ZipFile(archive) as z:
    if 'sorter_native.pyd' not in z.namelist() or z.testzip() is not None:
        raise ValueError('Archive Windows incomplète ou corrompue')
setup=dist/'SmartSorter-Setup.exe'
compile_exe(setup,'/define:SETUP','/resource:'+str(archive)+',payload')
subprocess.run([setup,'--smoke'],env=env,check=True,timeout=90)
print('Installation de test et démarrage hors écran réussis',stage)
