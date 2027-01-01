from pathlib import Path
import hashlib, os, stat, json, sqlite3, time, threading
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from documents import inspect_file
from ensembles import detect
try:
    from sorter_native import Engine
except ImportError:
    Engine=None

def worker_count(profile=0):
    cores=getattr(os,'process_cpu_count',os.cpu_count)() or 1
    return (min(8,max(1,cores//2)),1,min(16,cores))[profile]

def native_engine(workers):
    if Engine is None: return None
    return Engine(workers)


GROUPS = dict(zip("Images|Photographies RAW|Vidéos|Musiques|Documents PDF|Documents texte|Tableurs|Présentations|Archives|Logiciels|Développement|Création graphique|Modélisation 3D|Livres numériques|Messagerie|Polices".split("|"),
"""jpg jpeg png gif webp heic tiff tif bmp avif
cr2 cr3 nef arw dng raf orf
mp4 avi mkv mov webm wmv m4v mpeg
mp3 flac wav aac ogg m4a wma opus
pdf
doc docx odt txt rtf md
xls xlsx csv ods
ppt pptx odp
zip rar 7z tar gz bz2
exe msi msix appx
py js ts html css json java cpp rs php sql
psd ai svg xcf eps indd
stl obj step blend fbx
epub mobi azw3
eml msg pst
ttf otf woff""".splitlines()))
BLOCKED=set("windows|program files|program files (x86)|programdata|appdata|$recycle.bin|system volume information|recovery|boot|windows.old|node_modules|.git|.venv|.ssh|.aws|.gnupg|.smartsorter|.quarantaine-smartsorter|$windows.~bt|msocache|efi".split("|"))
MARKERS={".git",".hg",".svn","package.json","cargo.toml","pyproject.toml","go.mod","pom.xml","cmakelists.txt",".idea","smartportable.flag",".smart-vault"}
def unsafe(s):
    return stat.S_ISLNK(s.st_mode) or getattr(s,"st_file_attributes",0)&(4|1024|4096|0x40000|0x400000)

def guard(path, project=True):
    path=Path(path)
    if path.anchor and ':' in str(path)[len(path.anchor):]: raise ValueError('Flux alternatif refusé')
    if not path.is_absolute() or ".." in path.parts or str(path).startswith(('\\\\?\\','\\\\.\\')):
        raise ValueError("Chemin non autorisé")
    for p in reversed((path,*path.parents)):
        if p.name and (p.name[-1] in ' .' or p.name.lower() in BLOCKED):
            raise ValueError("Zone protégée")
        try: s=p.lstat()
        except FileNotFoundError: continue
        if unsafe(s) and p.parent!=p: raise ValueError("Lien ou fichier protégé")
        if project and stat.S_ISDIR(s.st_mode) and p.parent!=p and p!=Path.home():
            if protected(os.listdir(p)): raise ValueError("Projet ou application")
    return path

def protected(names):
    return any(x.lower() in MARKERS or x.lower().endswith((".sln",".dll",".csproj",".vst3")) for x in names)

def connect(db):
    c=sqlite3.connect(db,timeout=30)
    c.row_factory=sqlite3.Row
    c.executescript("""
    PRAGMA journal_mode=WAL;
    CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY,root TEXT,name TEXT,ext TEXT,kind TEXT,
    size INTEGER,mtime INTEGER,stamp TEXT,date TEXT,source TEXT,extra TEXT,status TEXT,
    sample TEXT,sha TEXT,dup INTEGER DEFAULT 0,links INTEGER,similar TEXT DEFAULT '');
    CREATE INDEX IF NOT EXISTS bysize ON files(size);
    CREATE INDEX IF NOT EXISTS byhash ON files(sha);
    CREATE INDEX IF NOT EXISTS bydate ON files(date);
    CREATE TABLE IF NOT EXISTS folders(path TEXT PRIMARY KEY,empty INTEGER);
    CREATE TABLE IF NOT EXISTS log(id INTEGER PRIMARY KEY,session TEXT,at TEXT,action TEXT,
    src TEXT,dst TEXT,sha TEXT,state TEXT,error TEXT);
    CREATE TABLE IF NOT EXISTS cleanup_receipts(log_id INTEGER PRIMARY KEY,dst TEXT NOT NULL,stamp TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS ai(id TEXT PRIMARY KEY,result TEXT);
    """)
    return c

def stamp(s):
    return f"{s.st_dev}:{s.st_ino}:{s.st_size}:{s.st_mtime_ns}:{s.st_ctime_ns}:{s.st_nlink}"

class Stop(Exception): pass
class Control:
    def __init__(self):
        self.pause=False
        self.stop=False
        self.report=lambda *args:None
    def check(self):
        while self.pause and not self.stop: time.sleep(.08)
        if self.stop: raise Stop()

def digest(path,partial=False,check=lambda:None):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        if partial:
            n=os.fstat(f.fileno()).st_size
            for offset in sorted({0,max(0,n//2-2048),max(0,n-4096)}):
                f.seek(offset)
                h.update(f.read(4096))
        else:
            while data:=f.read(1024*1024):
                check()
                h.update(data)
    return h.hexdigest()

def duplicates(c,ctl,workers=2,engine=None):
    c.execute("UPDATE files SET dup=0 WHERE dup<>0")
    def valid(r):
        try: return stamp(os.lstat(r['path']))==r['stamp']
        except OSError: return False
    def compute(r):
        ctl.check()
        try:
            if not valid(r): raise OSError()
            value=digest(r['path'],col=='sample',ctl.check)
            return (value if valid(r) else None),r['path']
        except OSError: return None,r['path']
    with ThreadPoolExecutor(workers) as pool:
        for col,group in [('sample','size'),('sha','sample')]:
            cur=c.execute(f"""SELECT path,stamp FROM files WHERE {col} IS NULL AND links=1 AND
            {group} IN (SELECT {group} FROM files WHERE links=1 GROUP BY {group} HAVING count(*)>1)""")
            count=0
            while rows:=cur.fetchmany(128):
                ctl.check()
                if engine is None:
                    values=list(pool.map(compute,rows))
                else:
                    ready=[r for r in rows if valid(r)]
                    results=engine.hashes([r['path'] for r in ready],col=='sample',ctl.check)
                    hashes={r['path']:h for r,h in zip(ready,results) if h and valid(r)}
                    values=[(hashes.get(r['path']),r['path']) for r in rows]
                ctl.check()
                c.executemany(f"UPDATE files SET {col}=? WHERE path=?",values)
                c.executemany("UPDATE files SET status='Lecture impossible' WHERE path=?",[(p,) for h,p in values if not h])
                count+=len(rows)
                ctl.report('Échantillons' if col=='sample' else 'SHA-256',count)
                c.commit()
    c.execute("UPDATE files SET dup=1 WHERE links=1 AND sha IN (SELECT sha FROM files WHERE links=1 GROUP BY sha HAVING count(*)>1)")
    c.commit()

LATEST='Création ou modification'

def file_day(s,source):
    modified=s.st_mtime
    if source in ('Création',LATEST):
        created=getattr(s,'st_birthtime',None)
        if created is None:
            if os.name!='nt': raise ValueError('Date de création indisponible sur ce système')
            created=s.st_ctime
        if source=='Création' or created>modified:
            return datetime.fromtimestamp(created).date().isoformat(),'Création'
    return datetime.fromtimestamp(modified).date().isoformat(),'Modification'

def scan(db,roots,opt,ctl):
    start,end=opt.get('start',''),opt.get('end','')
    for day in (start,end):
        if day and datetime.strptime(day,'%Y-%m-%d').date().isoformat()!=day:
            raise ValueError('Date incorrecte')
    if end and (start>end or (start==end and opt.get('strict'))):
        raise ValueError('Période vide ou inversée')
    basis=opt.get('date','Automatique')
    if basis=='Automatique' and (start or end): basis='Modification'

    types={x.lower():k for k,v in opt.get('types',GROUPS).items() for x in v.split()}
    errors=[]
    count=0
    seen=set()
    todo=[]
    for root in roots:
        p=guard(Path(root).absolute(),True)
        if any(x.lower()=='quarantaine smartsorter' for x in p.parts): raise ValueError('Quarantaine protégée')
        if not p.is_dir(): raise ValueError("Dossier inaccessible")
        if opt.get('structure')==1 and (p==p.parent or p==Path.home()):
            raise ValueError('Impossible de déplacer un profil ou un lecteur entier. Choisissez ses sous-dossiers.')
        todo.append((p,p,None))
    if not todo: raise ValueError("Ajoutez un dossier")
    todo.sort(key=lambda t:len(t[0].parts),reverse=True)
    inventory=opt.get("inventory")
    workers=max(1,min(16,opt.get('workers',worker_count())))
    engine=native_engine(workers) if inventory is None and opt.get('native',True) else None
    extract=opt.get('extract',{})
    c=connect(db if inventory is None else ":memory:")
    c.execute("CREATE TEMP TABLE found(path TEXT PRIMARY KEY)")
    c.execute("DELETE FROM folders")
    has_cache=inventory is None and c.execute('SELECT 1 FROM files LIMIT 1').fetchone()
    pending=[]
    def flush():
        if not pending: return
        ctl.check()
        paths=[(x[0],) for x in pending]
        jobs=[(path,ext in ('txt','csv','md','rtf') and bool(extract.get('text',True)))
              for path,_,ext,_,_,_,_,_,meta,_,_ in pending if meta is None]
        buffers=iter(engine.prefixes(jobs)) if engine and jobs else None
        values=[]
        for path,p,ext,s,sig,dt,origin,old,meta,folder_group,base in pending:
            ctl.check()
            if meta is None:
                buf=next(buffers) if buffers is not None else None
                meta=inspect_file(p,extract,buf)
            meta['création']=datetime.fromtimestamp(getattr(s,'st_birthtime',s.st_ctime)).isoformat(timespec='seconds')
            meta.pop('ensemble',None)
            meta.pop('tri',None)
            meta.pop('conflit_tri',None)
            if folder_group: meta['ensemble']=folder_group
            sample=meta.pop('_sample',None) or (old and old['sample'])
            kind=types.get(meta.get('format',ext),types.get(ext,'Autres'))
            date=meta.get('date',dt)
            source=meta.get('source','Modification')
            if basis!='Automatique': date,source=dt,origin
            status='Lien physique' if s.st_nlink>1 else meta.get('warning','') or ('Vide' if not s.st_size else 'Indexé')
            if folder_group: status='Dossier lié' if status=='Indexé' else 'Dossier lié • '+status
            if (old and old['root']==base and old['kind']==kind and old['date']==date
                    and old['source']==source and old['status']==status and not old['similar']
                    and old['extra']==json.dumps(meta,ensure_ascii=False)):
                continue
            values.append((path,base,p.name,ext,kind,s.st_size,s.st_mtime_ns,sig,date,source,
                           json.dumps(meta,ensure_ascii=False),status,sample,old and old['sha'],0,s.st_nlink,''))
        c.executemany("INSERT OR REPLACE INTO files VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",values)
        c.executemany("INSERT INTO found VALUES(?)",paths)
        pending.clear()

    try:
        while todo:
            folder,root,group=todo.pop()
            ctl.check()
            if folder in seen: continue
            seen.add(folder)
            try:
                if (folder.parent!=folder and unsafe(folder.lstat())) or folder.name.lower() in BLOCKED: continue
                entries=list(os.scandir(folder))
                if folder!=Path.home() and protected(e.name for e in entries):
                    errors.append("Projet protégé • "+str(folder))
                    continue
                if not group:
                    mode=opt.get('structure',0)
                    forced=(mode==1 and folder==root) or (mode==2 and folder.parent==root)
                    group=detect(folder,entries)
                    if forced and not group:
                        group=dict(dossier=str(folder),categorie='Ensembles',indice='Structure conservée sur demande')
                c.execute("INSERT INTO folders VALUES(?,?)",(str(folder),not entries))
            except OSError as e:
                errors.append(str(e))
                continue
            for entry in entries:
                ctl.check()
                p=Path(entry.path)
                try:
                    if p.name.lower()=='quarantaine smartsorter' or p.name.lower() in BLOCKED or p.name.lower() in opt.get('exclude',[]): continue
                    s=p.lstat()
                    if unsafe(s) or (not opt.get('hidden') and (p.name.startswith('.') or getattr(s,'st_file_attributes',0)&2)): continue
                    if stat.S_ISDIR(s.st_mode):
                        if opt.get('recursive',True): todo.append((p,root,group))
                        continue
                    if not stat.S_ISREG(s.st_mode): continue
                    ext=p.suffix[1:].lower()
                    if ext in opt.get('ignore',[]) or (opt.get('only') and ext not in opt['only']): continue
                    if not opt.get('min',0)<=s.st_size<=(opt.get('max') or 2**63-1): continue
                    dt,origin=file_day(s,basis)
                    if dt<start or (opt.get('strict') and dt==start) or (end and dt>end): continue
                    path=str(p)
                    sig=stamp(s)
                    if inventory is not None:
                        inventory.append(dict(path=path,root=str(root),name=p.name,ext=ext,
                            kind=types.get(ext,'Autres'),size=s.st_size,mtime=s.st_mtime_ns,
                            stamp=sig,date=dt,extra=json.dumps({'ensemble':group}) if group else '{}',
                            links=s.st_nlink,status='Indexé',sha=None))
                    else:
                        old=c.execute("SELECT * FROM files WHERE path=? AND stamp=?",(path,sig)).fetchone() if has_cache else None
                        meta=json.loads(old['extra']) if old else None
                        if meta is not None and ('création' not in meta or meta.get('options')!=extract):
                            meta=None
                        pending.append((path,p,ext,s,sig,dt,origin,old,meta,group,str(root)))
                    count+=1
                    if count%100==0: ctl.report('Inventaire',count)
                except (OSError,ValueError,OverflowError) as e: errors.append(str(e))
                if len(pending)>=128: flush()
        if inventory is not None:
            inventory.sort(key=lambda r:(r['kind'],r['ext'],r['path']))
            return errors
        flush()
        c.execute('PRAGMA user_version=1')
        c.execute('DELETE FROM files WHERE path NOT IN (SELECT path FROM found)')
        ctl.check()
        c.commit()
        duplicates(c,ctl,workers,engine)
        if opt.get('hybrid'):
            from intelligence import classify_scan
            classify_scan(c,ctl,opt['hybrid'])
        ctl.report('Terminé',count)
        return errors
    finally: c.close()
