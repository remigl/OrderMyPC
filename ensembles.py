"""Les dépendances locales priment sur le classement individuel."""
from pathlib import Path
import hashlib, json, os, re, shutil, stat, uuid
from collections import defaultdict
from urllib.parse import unquote

# Les compagnons ont besoin du fichier principal. Les familles sont extensibles.
PAIRS=[
 ('flac ape wav wv mp3 m4a aac ogg opus wma dsf tak bin iso','cue m3u m3u8 pls lrc'),
 ('mp4 mov mpg mpeg mkv avi webm wmv m4v','srt sub ass ssa vtt idx nfo'),
 ('jpg jpeg cr2 cr3 nef arw dng raf orf tif tiff heic raw rw2','xmp pp3 dop aae'),
 ('obj','mtl'),('gltf','bin'),('shp','dbf shx prj cpg qix'),('mhd','raw'),
 ('sqlite sqlite3 db','wal shm journal'),('mdf','ldf'),('iso img bin','ccd sub mds cue'),
 ('vmdk vdi vhd vhdx','vmx vbox vmcx'),('pdf epub','opf'),('tex','bib sty cls')
]
PAIRS=[(set(a.split()),set(b.split())) for a,b in PAIRS]
REFERENCES={
 'cue':r'(?im)^\s*FILE\s+(?:"([^"]+)"|(\S+))',
 'm3u':r'(?m)^([^#\r\n][^\r\n]*)','m3u8':r'(?m)^([^#\r\n][^\r\n]*)',
 'pls':r'(?im)^File\d+=(.+)',
 'obj':r'(?im)^mtllib\s+(.+)','mtl':r'(?im)^map_\w+\s+(.+)',
 'gltf':r'"uri"\s*:\s*"([^"]+)"',
 'html':r'''(?i)(?:src|href)\s*=\s*['"]([^'"]+)''',
 'css':r'''(?i)url\(\s*['"]?([^'")]+)''',
 'md':r'!?\[[^\]]*\]\(([^)]+)\)',
 'tex':r'\\(?:input|include|includegraphics)(?:\[[^\]]*\])?\{([^}]+)\}',
 'svg':r'''href=['"]([^'"]+)''',
}
REFERENCES['htm']=REFERENCES['html']
PART=re.compile(r'^(.+?)(?:\.part\d+\.rar|\.(?:zip|7z|rar)\.\d{3,}|\.[rz]\d\d|\.\d{3})$')
def detect(folder,entries):
    """N'ouvrir que les petits manifestes locaux, jamais les cibles référencées."""
    from indexer import unsafe, GROUPS
    if folder==folder.parent or folder==Path.home(): return None
    files={}
    subdirs=set()
    stems=defaultdict(set)
    parts=defaultdict(list)
    for e in entries:
        name=e.name.casefold()
        if e.is_dir(follow_symlinks=False):
            subdirs.add(name)
            continue
        if not e.is_file(follow_symlinks=False): continue
        files[name]=e
        stem,_,ext=name.rpartition('.')
        if stem: stems[stem].add(ext)
        if match:=PART.fullmatch(name): parts[match[1]].append(name)
    if not files: return None
    kinds={x:k for k,v in GROUPS.items() for x in v.split()}
    kinds.update(ape='Musiques',wv='Musiques',gltf='Modélisation 3D',shp='Cartographie',htm='Pages web',html='Pages web',sqlite='Bases de données',db='Bases de données')
    def group(reason,ext=None,category=None):
        return dict(dossier=str(folder),indice=reason,categorie=category or kinds.get(ext,'Ensembles'))
    for stem,names in parts.items():
        if len(names)>1 or stem+'.rar' in files or stem+'.zip' in files:
            return group('Volumes d’une même archive',category='Archives')
    for name in sorted(files):
        stem,_,ext=name.rpartition('.')
        if name.endswith(('-wal','-shm','-journal')) and name.rsplit('-',1)[0] in files:
            return group('Base et journal associés',category='Bases de données')
        if ext in ('html','htm') and subdirs.intersection(stem+x for x in ('_files','_fichiers','.files','_assets')):
            return group('Page et répertoire de ressources',ext)
        if ext in ('jpg','jpeg','heic') and stems[stem].intersection(('mov','mp4')):
            return group('Photo et vidéo portant le même nom',category='Images')
        if ext in ('xmp','pp3','dop','aae') and stem in files:
            return group('Métadonnées annexes • '+name,stem.rpartition('.')[2])
        for primary,annex in PAIRS:
            if ext not in annex: continue
            base=re.sub(r'(?:[._-](?:[a-z]{2,3}|forced|sdh|default))+$','',stem) if ext in ('vtt','srt','sub','ass','ssa') else stem
            linked=(stems.get(stem,set())|stems.get(base,set()))&primary
            if linked: return group('Fichier compagnon • '+name,sorted(linked)[0])
    for name,e in files.items():
        ext=name.rpartition('.')[2]
        if ext not in REFERENCES or len(files)+len(subdirs)<2: continue
        if unsafe(os.lstat(e.path)): continue
        try:
            with open(e.path,'rb') as f: data=f.read(131072)
        except OSError: continue
        try: text=data.decode('utf-8-sig')
        except UnicodeDecodeError: text=data.decode('cp1252','replace')
        for match in re.finditer(REFERENCES[ext],text):
            ref=next(x for x in match.groups() if x is not None)
            ref=unquote(ref.strip()).replace('\\','/').split('#')[0].split('?')[0].casefold()
            ref=ref.removeprefix('./')
            first=ref.split('/')[0]
            if not first or first==name or first not in files and first not in subdirs: continue
            return group('Référence locale • '+name+' → '+ref[:100],ref.rpartition('.')[2] if ext in ('cue','m3u','m3u8','pls') else ext)
    return None


def group_of(row):
    return json.loads(row['extra']).get('ensemble')

def inspect_tree(root,ctl=None,hashes=False):
    from indexer import guard,stamp,unsafe,digest
    root=guard(root)
    if root==root.parent or root==Path.home() or not root.is_dir():
        raise ValueError('Dossier non admissible')
    files={}
    dirs=[]
    todo=[root]
    while todo:
        d=todo.pop()
        guard(d)
        dirs.append(str(d.relative_to(root)))
        for p in d.iterdir():
            if ctl: ctl.check()
            s=p.lstat()
            if unsafe(s): raise ValueError('Lien ou élément protégé dans le dossier • '+str(p))
            if stat.S_ISDIR(s.st_mode):
                todo.append(p)
                continue
            if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1:
                raise ValueError('Fichier spécial ou lié • '+str(p))
            key=str(p.relative_to(root))
            files[key]=digest(p,check=ctl.check) if hashes and ctl else digest(p) if hashes else stamp(s)
    return dict(dirs=sorted(dirs),files=files)

def fingerprint(root,ctl=None):
    data=inspect_tree(root,ctl,True)
    return hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()

class IncompleteFolder(ValueError): pass

def folder_plan(root,members,base,mode,taken,ctl,chronological=False):
    from indexer import guard
    if mode not in ('Simulation','Copie','Déplacement'):
        raise ValueError('Ensemble protégé : renommage et quarantaine individuels bloqués. Retirez cet ensemble de la sélection.')
    if base.is_relative_to(root): raise ValueError("Choisissez une destination hors de l’ensemble.")
    tree=inspect_tree(root,ctl)
    expected={str(Path(r['path']).relative_to(root)):r['stamp'] for r in members}
    if set(expected)!=set(tree['files']):
        raise IncompleteFolder(f'Ensemble incomplet • {root.name}\n{len(expected)} fichiers retenus sur {len(tree["files"])} détectés. Cliquez sur « Dossier entier ». Si nécessaire, analysez à nouveau sans filtre, sous-dossiers et fichiers cachés inclus.')
    if tree['files']!=expected: raise ValueError('Ensemble modifié. Relancez l’analyse.')
    from operations import clean
    category=clean(group_of(members[0])['categorie'])
    if chronological:
        year,month,_=max(r['date'] for r in members).split('-')
        category=str(Path(year,month,category))
    parent=guard(base/category)
    dest=parent/root.name
    if dest==root: return None
    if dest.is_relative_to(root): raise ValueError('Destination dans le dossier source')
    if mode=='Déplacement' and root.stat().st_dev!=base.stat().st_dev:
        raise ValueError('Pour changer de disque, utilisez Copie afin de garder l’ensemble source intact.')
    i=1
    while os.path.lexists(dest) or dest in taken:
        i+=1
        dest=parent/f'{root.name} ({i})'
    taken.add(dest)
    return dict(src=str(root),dst=str(dest),mode=mode,base=str(base),keeper=None,conflict=i>1,
                size=sum(r['size'] for r in members),ensemble=tree,categorie=category)

def publish_folder(a,b):
    from indexer import guard
    guard(a)
    guard(b.parent)
    if os.path.lexists(b): raise FileExistsError(str(b))
    if os.name!='nt': raise ValueError('Transfert de dossier réservé à Windows')
    os.rename(a,b)

def transfer_folder(c,key,t,ctl):
    from indexer import guard,digest
    from operations import transfer
    a,b=Path(t['src']),Path(t['dst'])
    if t['mode'] not in ('Copie','Déplacement') or b.is_relative_to(a) or b.parent!=Path(t['base'])/t['categorie']:
        raise ValueError('Destination d’ensemble invalide')
    tree=t['ensemble']
    if inspect_tree(a,ctl)!=tree: raise ValueError('Ensemble modifié depuis l’aperçu')
    h=fingerprint(a,ctl)
    c.execute('UPDATE log SET sha=? WHERE id=?',(h,key))
    c.commit()
    guard(b.parent).mkdir(exist_ok=True,parents=True)
    guard(b.parent)
    if os.path.lexists(b): raise FileExistsError(str(b))
    source=a
    if t['mode']=='Copie':
        if shutil.disk_usage(b.parent).free<t['size']: raise ValueError('Espace insuffisant')
        source=b.parent/('.smartsorter-'+uuid.uuid4().hex+'.part')
        source.mkdir()
        for d in tree['dirs']:
            if d!='.': (source/d).mkdir()
        for name,sig in tree['files'].items():
            ctl.check()
            transfer(a/name,source/name,digest(a/name,check=ctl.check),sig,True)
        if fingerprint(source,ctl)!=h: raise ValueError('Copie de l’ensemble non conforme')
    if inspect_tree(a,ctl)!=tree: raise ValueError('Ensemble modifié pendant le transfert')
    ctl.check()
    publish_folder(source,b)
    if t['mode']=='Déplacement':
        c.executemany('DELETE FROM files WHERE path=?',[(str(a/name),) for name in tree['files']])
        c.executemany('DELETE FROM folders WHERE path=?',[(str(a/d),) for d in tree['dirs']])
        c.execute('UPDATE files SET dup=0 WHERE dup=1 AND sha IN (SELECT sha FROM files WHERE dup=1 GROUP BY sha HAVING count(*)=1)')

def undo_folder(row):
    from indexer import guard
    a,b=Path(row['dst']),Path(row['src'])
    if fingerprint(a)!=row['sha']: raise ValueError('Ensemble de destination modifié')
    if row['action']=='Déplacement ensemble':
        guard(b.parent).mkdir(parents=True,exist_ok=True)
        publish_folder(a,b)
    elif row['action']=='Copie ensemble':
        if fingerprint(b)!=row['sha']: raise ValueError('Ensemble source modifié')
        from operations import equal
        tree=inspect_tree(a)
        for f in tree['files']:
            if not equal(a/f,b/f): raise ValueError('Contenu différent')
        if inspect_tree(a)!=tree: raise ValueError('Copie modifiée')
        for f in tree['files']: (a/f).unlink()
        for d in sorted(tree['dirs'],key=lambda x:len(Path(x).parts),reverse=True): (a/d).rmdir()
    else: raise ValueError('Opération de dossier inconnue')
