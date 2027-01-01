from indexer import guard, digest, stamp, Path, datetime, os, json, stat
from ensembles import IncompleteFolder,group_of,folder_plan,transfer_folder,undo_folder,fingerprint
import uuid, re, shutil, unicodedata, errno
MONTHS="Janvier Février Mars Avril Mai Juin Juillet Août Septembre Octobre Novembre Décembre".split()
MODES=['Simulation','Copie','Déplacement','Renommage','Quarantaine']
CHRONO='{annee}/{mois_numero}/{type}'
DEFAULT='{classement}/{annee}/{mois_numero} - {mois_nom}'

def clean(value):
    s=re.sub(r'[\x00-\x1f<>:"/\\|?*]','_',str(value)).strip().rstrip('. ')
    if not s or s in ('.','..'): raise ValueError("Nom vide ou interdit")
    if re.fullmatch(r'(?i)(nul|prn|con|aux|conin\$|conout\$|(?:com|lpt)[0-9¹²³])',s.split('.')[0].rstrip()): s='_'+s
    return s[:180].rstrip('. ')

def match_rule(r,rule):
    checks=[]
    for field,op,value in rule['conditions']:
        actual=json.loads(r['extra']).get('text','') if field=='text' else r[field]
        if op=='contient': checks.append(str(value).casefold() in str(actual).casefold())
        elif op=='=': checks.append(str(actual).casefold()==str(value).casefold())
        elif op=='>': checks.append(float(actual)>float(value))
        else: raise ValueError("Opérateur inconnu")
    return bool(checks) and (all if rule.get('mode','ET')=='ET' else any)(checks)

def classement(r,m):
    if m.get('ensemble'): return m['ensemble']['categorie']
    decision=m.get('tri',{})
    if decision.get('retenue'): return decision['proposition']
    if m.get('conflit_tri'): return r['kind']
    return m.get('categorie') or r['kind']

def render(r,i,opt):
    p=Path(r['path'])
    m=json.loads(r['extra'])
    y,mo,d=r['date'].split('-')
    values=dict(classement=classement(r,m),type=r['kind'],categorie=m.get('categorie') or r['kind'],annee=y,mois=mo,
        mois_nom=MONTHS[int(mo)-1],mois_numero=mo,jour=d,date=r['date'],nom_original=p.stem,
        compteur=f'{i:03d}',extension=p.suffix[1:],heure=datetime.fromtimestamp(r['mtime']/1e9).strftime('%H-%M'))
    for key in ('emetteur','objet','reference','sous_categorie','artiste','album','type_document'):
        values[key]=m.get(key) or 'À vérifier'
    if '{categorie_ia}' in opt.get('tree','') or '{annee_ia}' in opt.get('tree','') or '{nom_ia}' in opt.get('name',''):
        proposal=opt.get('ai',{}).get(r['path'])
        if not proposal or proposal['stamp']!=r['stamp']: raise ValueError('Relancez le tri IA pour cette sélection.')
        values['annee_ia']=proposal['annee']
        values['categorie_ia']=clean(proposal['categorie'])
        values['nom_ia']=clean(proposal['nom_propose'].removesuffix(p.suffix) or p.stem)
    def expand(s):
        return clean(re.sub(r'\{(\w+)\}',lambda x: str(values[x[1]]),s))
    template=opt.get('tree',DEFAULT)
    for rule in opt.get('rules',[]):
        if rule.get('active',True) and match_rule(r,rule):
            template=rule['target']
            break
    if ':' in template or '\\' in template: raise ValueError('Utilisez des dossiers relatifs séparés par /')
    folder=Path(*(expand(s) for s in template.split('/'))) if template else Path()
    if opt.get('keep'): folder/=p.parent.relative_to(r['root'])
    pattern=opt.get('name','{nom_original}').removesuffix('.{extension}')
    name=expand(pattern)
    if opt.get('find'):
        name=(re.sub if opt.get('regex') else lambda a,b,c:c.replace(a,b))(opt['find'],opt.get('replace',''),name)
    if opt.get('accents'): name=''.join(c for c in unicodedata.normalize('NFD',name) if not unicodedata.combining(c))
    if opt.get('lower'): name=name.lower()
    name=opt.get('prefix','')+name+opt.get('suffix','')
    if opt.get('spaces'): name=re.sub(r'\s+',opt['spaces'],name)
    return folder,clean(name[:opt.get('length',180)])+p.suffix

def check_destination(roots,target):
    dest=guard(Path(target).absolute())
    if not dest.is_dir(): raise ValueError('Choisissez un dossier de destination existant.')
    for root in roots:
        src=Path(root).absolute().resolve()
        if dest.resolve().is_relative_to(src) or src.is_relative_to(dest.resolve()):
            raise ValueError('Choisissez une destination séparée des dossiers sources.')
    return dest

def plan(rows,target,opt,ctl=None):
    mode=opt['mode']
    if mode not in MODES: raise ValueError("Mode inconnu")
    if mode!='Renommage':
        if not target or not Path(target).is_dir(): raise ValueError("Choisissez une destination existante")
        base=guard(target)
    result=[]
    taken=set()
    checked=set()
    grouped={}
    loose=[]
    for r in rows:
        meta=group_of(r)
        if meta: grouped.setdefault(Path(meta['dossier']),[]).append(r)
        else: loose.append(r)
    for folder,members in grouped.items():
        try:
            item=folder_plan(folder,members,base if mode!='Renommage' else folder.parent,mode,taken,ctl,
                             opt.get('tree')==CHRONO)
        except IncompleteFolder:
            if mode!='Copie' or 'skipped' not in opt: raise
            opt['skipped'].append(str(folder))
            continue
        if item: result.append(item)
    protected_targets=[Path(item['dst']) for item in result]
    for i,r in enumerate(loose,1):
        if ctl: ctl.check()
        p=Path(r['path'])
        if p.parent not in checked:
            guard(p.parent)
            checked.add(p.parent)
        guard(p,False)
        if r['links']!=1: raise ValueError("Lien physique exclu • "+str(p))
        if mode=='Quarantaine' and (not r['dup'] or opt['keepers'].get(r['sha'])==str(p)): continue
        tree,name=render(r,i,opt) if mode!='Quarantaine' else (Path(),p.name)
        parent=p.parent if mode=='Renommage' else base
        keeper=None
        if mode=='Quarantaine':
            keeper=opt['keepers'][r['sha']]
            tree,name=Path('Quarantaine SmartSorter'),p.name
        elif mode=='Renommage': tree=Path()
        dest=parent/tree/name
        if not dest.is_relative_to(parent): raise ValueError("Sortie du dossier cible")
        if dest==p: continue
        if dest.parent not in checked:
            guard(dest.parent)
            checked.add(dest.parent)
        original=dest
        n=1
        if any(dest.is_relative_to(d) or d.is_relative_to(dest) for d in grouped):
            raise ValueError('Impossible de modifier un ensemble protégé avec un fichier isolé.')
        if any(dest.is_relative_to(t) or t.is_relative_to(dest) for t in protected_targets):
            raise ValueError('La cible empiète sur un ensemble protégé.')
        while dest in taken or os.path.lexists(dest):
            n+=1
            dest=original.with_name(f'{original.stem} ({n}){original.suffix}')
        taken.add(dest)
        result.append(dict(src=str(p),dst=str(dest),mode=mode,stamp=r['stamp'],keeper=keeper,
            sha=r['sha'],size=r['size'],conflict=n>1,base=str(parent)))
    return result

def equal(a,b):
    with open(a,'rb') as f,open(b,'rb') as g:
        while True:
            x=f.read(1048576)
            if x!=g.read(1048576): return False
            if not x: return True

def check_file(p,sig=None,h=None):
    s=guard(p).lstat()
    if s.st_nlink!=1 or not stat.S_ISREG(s.st_mode) or (sig and stamp(s)!=sig) or (h and digest(p)!=h):
        raise ValueError('Fichier modifié ou lié • '+str(p))
    return stamp(s)

def rename(a,b):
    if os.name=='nt': os.rename(a,b)
    else:
        os.link(a,b,follow_symlinks=False)
        os.unlink(a)

def transfer(a,b,h,sig,copy=False):
    if os.path.lexists(b): raise FileExistsError(str(b))
    guard(b.parent)
    b.parent.mkdir(parents=True,exist_ok=True)
    guard(b.parent)
    check_file(a,sig)
    if not copy:
        try: return rename(a,b)
        except OSError as e:
            if e.errno!=errno.EXDEV and getattr(e,'winerror',0)!=17: raise
    if shutil.disk_usage(b.parent).free<a.stat().st_size: raise ValueError("Espace disque insuffisant")
    tmp=b.with_name('.'+uuid.uuid4().hex+'.part')
    with a.open('rb') as src,tmp.open('xb') as dst:
        shutil.copyfileobj(src,dst,1024*1024)
        dst.flush()
        os.fsync(dst.fileno())
    shutil.copystat(a,tmp)
    if digest(tmp)!=h or not equal(a,tmp): raise ValueError("Copie non conforme")
    check_file(a,sig)
    rename(tmp,b)
    if not copy:
        check_file(b,h=h)
        check_file(a,sig,h)
        a.unlink()

def execute(c,items,ctl):
    session=uuid.uuid4().hex
    errors=[]
    reserved={Path(t['keeper']) for t in items if t['keeper']}
    for i,t in enumerate(items,1):
        ctl.check()
        action=t['mode']
        if action not in MODES[1:] and action!=CLEANUP: raise ValueError('Simulation sans écriture')
        a,b=Path(t['src']),Path(t['dst'])
        if (action=='Renommage' and a.parent!=b.parent) or a in reserved or not b.is_relative_to(t['base']) or '..' in b.parts: raise ValueError('Plan invalide')
        label=action+' ensemble' if 'ensemble' in t else action
        key=c.execute("INSERT INTO log VALUES(NULL,?,?,?,?,?,?,?,?)",(session,datetime.now().isoformat(timespec='seconds'),label,str(a),str(b),'','En cours','')).lastrowid
        c.commit()
        try:
            if 'ensemble' in t:
                transfer_folder(c,key,t,ctl)
                c.execute("UPDATE log SET state='Réussi' WHERE id=?",(key,))
                c.commit()
                ctl.report(label,i)
                continue
            if action==CLEANUP:
                validate_vault(a,b)
                if b.parent!=Path(t['base'])/VAULT or group_of(t['row']):
                    raise ValueError('Nettoyage non autorisé')
            sig=check_file(a,t['stamp'])
            h=digest(a,check=ctl.check)
            if t['sha'] and h!=t['sha']: raise ValueError('Empreinte modifiée')
            c.execute("UPDATE log SET sha=? WHERE id=?",(h,key))
            c.commit()
            if action=='Quarantaine':
                k=Path(t['keeper'])
                check_file(k,h=h)
                if k==a or not equal(k,a): raise ValueError('Original non confirmé')
            transfer(a,b,h,sig,action=='Copie')
            if action==CLEANUP:
                c.execute('INSERT INTO cleanup_receipts VALUES(?,?,?)',(key,str(b),stamp(b.lstat())))
            c.execute("UPDATE log SET state='Réussi' WHERE id=?",(key,))
            if action!='Copie':
                c.execute("DELETE FROM files WHERE path=?",(str(a),))
                c.execute("UPDATE files SET dup=0 WHERE sha=? AND (SELECT count(*) FROM files WHERE sha=?)<2",(h,h))
        except Exception as e:
            errors.append(f"{a} • {e}")
            c.execute("UPDATE log SET state='Échec',error=? WHERE id=?",(str(e),key))
        c.commit()
        ctl.report(action,i)
    return errors

def undo(c,key):
    r=c.execute("SELECT * FROM log WHERE id=? AND state='Réussi'",(key,)).fetchone()
    if not r: raise ValueError("Opération non annulable")
    a,b=Path(r['dst']),Path(r['src'])
    h=r['sha']
    if r['action']==EMPTY:
        guard(b).mkdir(parents=True,exist_ok=False)
        c.execute("UPDATE folders SET empty=0 WHERE path=?",(str(b.parent),))
        c.execute("UPDATE log SET state='Annulé' WHERE id=?",(key,))
        c.commit()
        return
    if r['action']==CLEANUP:
        validate_vault(b,a)
        receipt=c.execute('SELECT stamp FROM cleanup_receipts WHERE log_id=? AND dst=?',(key,str(a))).fetchone()
        if receipt: check_file(a,receipt[0])
    if r['action'].endswith(' ensemble'):
        undo_folder(r)
        c.execute("UPDATE log SET state='Annulé' WHERE id=?",(key,))
        c.commit()
        return
    sig=check_file(a,h=h)
    if r['action']=='Copie':
        check_file(b,h=h)
        if not equal(a,b): raise ValueError('Source différente')
        check_file(a,sig)
        a.unlink()
    else: transfer(a,b,h,sig)
    c.execute("UPDATE log SET state='Annulé' WHERE id=?",(key,))
    c.commit()

def recover(c,ctl):
    """Résoudre les entrées interrompues à partir de l'état observé, sans déplacer de fichier."""
    messages=[]
    for r in list(c.execute("SELECT * FROM log WHERE state='En cours'")):
        ctl.check()
        a,b=Path(r['src']),Path(r['dst'])
        h=r['sha']
        try:
            if not h: raise ValueError('Interrompu avant vérification')
            if r['action'] in ('Copie','Copie ensemble'):
                raise ValueError('Copie interrompue • vérification manuelle indispensable')
            if os.path.lexists(a): raise ValueError('Source encore présente • vérifier les deux chemins')
            if r['action']=='Déplacement ensemble':
                if fingerprint(b)!=h: raise ValueError('Ensemble modifié')
            else: check_file(b,h=h)
            c.execute("UPDATE log SET state='Réussi',error='Retrouvé par empreinte' WHERE id=?",(r['id'],))
        except (ValueError,OSError) as exc:
            messages.append(str(exc))
            c.execute("UPDATE log SET state='À vérifier',error=? WHERE id=?",(str(exc),r['id']))
        c.commit()
    return messages

CLEANUP='Nettoyage'
VAULT='Quarantaine SmartSorter'

def validate_vault(src,dst):
    # Les anciennes versions utilisaient un répertoire UUID par fichier.
    vault=dst.parent
    if vault.name==VAULT:
        suffix=re.escape(src.suffix)
        numbered=re.fullmatch(re.escape(src.stem)+r' \((?:[2-9]|[1-9][0-9]+)\)'+suffix,dst.name)
        valid=src.name==dst.name or numbered
    else:
        valid=re.fullmatch('[a-f0-9]{32}',vault.name) and src.name==dst.name
        vault=vault.parent
    if (not valid or vault.name!=VAULT or not src.is_absolute() or '..' in src.parts
            or not src.is_relative_to(vault.parent) or src.is_relative_to(vault)):
        raise ValueError('Chemin de quarantaine invalide')
    guard(dst)

def protected_roots(c):
    return {Path(row[0]) for row in c.execute(
        "SELECT DISTINCT json_extract(extra,'$.ensemble.dossier') FROM files WHERE json_extract(extra,'$.ensemble.dossier') IS NOT NULL")}

def cleanup_reason(r,protected):
    p=Path(r['path'])
    if group_of(r) or any(parent in protected for parent in p.parents): return 'Dossier lié'
    if r['links']!=1: return 'Lien physique'
    if r['status']=='Lecture impossible': return r['status']
    if any(part.casefold()==VAULT.casefold() for part in p.parts): return 'Quarantaine'
    return ''

def cleanup_plan(c,root,rows,ctl):
    from ensembles import detect
    root=guard(root)
    protected=protected_roots(c)
    checked=set()
    reserved=set()
    counters={}
    items=[]
    for r in rows:
        ctl.check()
        p=Path(r['path'])
        if Path(r['root'])!=root or not p.is_relative_to(root) or cleanup_reason(r,protected):
            raise ValueError('Fichier protégé ou hors du dossier • '+str(p))
        check_file(p,r['stamp'])
        for parent in p.parents:
            if parent in checked: break
            if detect(parent,list(os.scandir(parent))):
                raise ValueError('Dépendance détectée, relancez l’inventaire • '+str(parent))
            checked.add(parent)
            if parent==root: break
        if p.stat().st_dev!=root.stat().st_dev:
            raise ValueError('Choisissez directement le dossier sur le volume concerné.')
        target=root/VAULT/p.name
        key=p.name.casefold()
        n=counters.get(key,1)
        while target.name.casefold() in reserved or os.path.lexists(target):
            n+=1
            target=root/VAULT/f'{p.stem} ({n}){p.suffix}'
        counters[key]=n
        reserved.add(target.name.casefold())
        validate_vault(p,target)
        items.append(dict(mode=CLEANUP,base=str(root),src=str(p),dst=str(target),row=r,
                          stamp=r['stamp'],keeper=None,sha=r['sha'],size=r['size']))
    return items

def purge_cleanup(c,records,ctl):
    errors=[]
    for i,shown in enumerate(records,1):
        ctl.check()
        try:
            r=c.execute("SELECT * FROM log WHERE id=? AND action=? AND state='Réussi'",
                        (shown['id'],CLEANUP)).fetchone()
            if not r or not r['sha'] or tuple(r)!=tuple(shown):
                raise ValueError('Entrée de quarantaine périmée ou non admissible')
            src,dst=Path(r['src']),Path(r['dst'])
            validate_vault(src,dst)
            receipt=c.execute('SELECT stamp FROM cleanup_receipts WHERE log_id=? AND dst=?',
                              (r['id'],str(dst))).fetchone()
            if not receipt: raise ValueError('Identité du fichier non confirmée')
            sig=check_file(dst,receipt[0])
            if digest(dst,check=ctl.check)!=r['sha']: raise ValueError('Contenu modifié')
            ctl.check()
            check_file(dst,sig)
            dst.unlink()
            c.execute("UPDATE log SET state='Supprimé',error=? WHERE id=?",
                      ('Suppression définitive • '+datetime.now().isoformat(timespec='seconds'),r['id']))
            c.commit()
        except (OSError,ValueError) as e:
            errors.append(f"{shown['dst']} • {e}")
        ctl.report('Suppression définitive',i)
    return errors

EMPTY='Dossier vide'

def empty_folders(c,root,recursive,ctl):
    """Recenser de bas en haut, sans confondre contenu ignoré et dossier vide."""
    from indexer import BLOCKED,protected,unsafe
    from ensembles import detect
    root=guard(root)
    if not root.is_dir() or any(x.casefold()==VAULT.casefold() for x in root.parts):
        raise ValueError('Choisissez un dossier hors quarantaine.')
    locked=protected_roots(c)
    if root in locked or any(x in locked for x in root.parents):
        raise ValueError('Dossier lié protégé')
    todo=[root]
    nodes=[]
    errors=[]
    while todo:
        ctl.check()
        folder=todo.pop()
        try:
            s=folder.lstat()
            if (not stat.S_ISDIR(s.st_mode) or unsafe(s) or folder in locked
                    or folder.name.lower() in BLOCKED or folder.name.casefold()==VAULT.casefold()
                    or folder.name.startswith('.') or getattr(s,'st_file_attributes',0)&2):
                continue
            with os.scandir(folder) as listing: entries=list(listing)
            if protected(e.name for e in entries) or detect(folder,entries): continue
            children=[Path(e.path) for e in entries if e.is_dir(follow_symlinks=False)]
            if recursive or folder==root: todo.extend(children)
            if folder!=root and folder!=Path.home() and len(children)==len(entries):
                nodes.append((folder,(s.st_dev,s.st_ino),children))
        except OSError as exc:
            errors.append(str(exc))
    found={}
    for folder,identity,children in reversed(nodes):
        if all(child in found for child in children):
            found[folder]=(identity,tuple(children))
    return found,errors

def remove_empty(c,root,chosen,recursive,ctl):
    current,errors=empty_folders(c,root,recursive,ctl)
    session=uuid.uuid4().hex
    for i,folder in enumerate(sorted(chosen,key=lambda d:len(d.parts),reverse=True),1):
        ctl.check()
        try:
            identity,children=chosen[folder]
            if (folder not in current or current[folder][0]!=identity
                    or set(current[folder][1])!=set(children) or not set(children).issubset(chosen)):
                raise ValueError('Dossier modifié, protégé ou sélection incomplète')
            s=guard(folder).lstat()
            if (s.st_dev,s.st_ino)!=identity or not stat.S_ISDIR(s.st_mode):
                raise ValueError('Dossier remplacé')
            # rmdir refuse tout contenu restant, même caché ou ajouté après le contrôle.
            folder.rmdir()
            with c:
                c.execute("DELETE FROM folders WHERE path=?",(str(folder),))
                try:
                    with os.scandir(folder.parent) as siblings: empty=next(siblings,None) is None
                except OSError: empty=False
                c.execute("UPDATE folders SET empty=? WHERE path=?",(empty,str(folder.parent)))
                c.execute("INSERT INTO log VALUES(NULL,?,?,?,?,?,?,?,?)",
                          (session,datetime.now().isoformat(timespec='seconds'),EMPTY,str(folder),'','','Réussi',''))
        except (ValueError,OSError) as exc:
            errors.append(f'{folder} • {exc}')
        ctl.report('Dossiers vides',i)
    return errors
