from pathlib import Path
import os, re, hashlib, zipfile, subprocess, tempfile, shutil, datetime, warnings
from xml.etree import ElementTree
from PIL import Image, ExifTags

TOPICS="Factures|Devis|Bons de commande|Relevés bancaires|Impôts|Assurances|Santé|Administration|Identité|Contrats|Fiches de paie|Travail|Immobilier|Automobile|Garanties|Achats|Voyages|Formations|Notices techniques|Correspondances|Documents personnels|Documents professionnels".split('|')

def run(tool,*args,binary=False):
    exe=shutil.which(tool,path=os.pathsep.join(d for d in os.get_exec_path() if os.path.isabs(d) and Path(d)!=Path.cwd()))
    if exe and (not os.path.isabs(exe) or Path(exe).parent==Path.cwd()): exe=None
    if not exe and os.name=='nt':
        for base in [r'C:\Program Files\Calibre2\app\bin',r'C:\Program Files\Tesseract-OCR']:
            candidate=Path(base)/(tool+'.exe')
            if candidate.exists(): exe=str(candidate)
    if not exe or not os.path.isabs(exe) or (os.name=='nt' and Path(exe).suffix.lower()!='.exe'): raise ValueError(tool+' indisponible')
    with tempfile.TemporaryFile() as output:
        subprocess.run([exe,*args],stdout=output,stderr=subprocess.DEVNULL,stdin=subprocess.DEVNULL,
            timeout=20,check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        output.seek(0)
        data=output.read(100000)
        return data if binary else data.decode('utf8','replace')

def office(p,opt):
    with zipfile.ZipFile(p) as z:
        names=['content.xml','word/document.xml','xl/sharedStrings.xml','xl/worksheets/sheet1.xml']
        names+=['ppt/slides/slide%d.xml'%i for i in range(1,opt.get('slides',3)+1)]
        out=[]
        for n in names:
            if n not in z.namelist(): continue
            with z.open(n) as f: data=f.read(4_000_001)
            if len(data)>4_000_000 or b'<!DOCTYPE' in data.upper(): raise ValueError("XML hors limites")
            tree=ElementTree.fromstring(data)
            if n.endswith('sheet1.xml'):
                strings=out
                out=[]
                for row in tree.findall('.//{*}row')[:opt.get('rows',30)]:
                    for cell in row.findall('{*}c'):
                        v=cell.findtext('{*}v','')
                        out.append(strings[int(v)] if cell.get('t')=='s' and v.isdigit() else v)
            elif n.endswith('sharedStrings.xml'):
                out=[''.join(x.itertext()) for x in tree]
            else: out.extend(tree.itertext())
        return ' '.join(out)

def extract(p,ext,opt,buffer=None):
    if ext in 'txt csv md rtf'.split():
        if buffer is None:
            with p.open('rb') as f: buffer=f.read(64000)
        text=buffer.decode('utf8','replace')
        if ext=='rtf': return re.sub(r'\\[a-z]+\d*|[{}]',' ',text)
        if ext=='csv': return '\n'.join(text.splitlines()[:opt.get('rows',30)])
        return text
    if ext in 'docx odt xlsx pptx ods odp'.split(): return office(p,opt)
    if ext in ('doc','xls','ppt'): return run('antiword' if ext=='doc' else 'catppt' if ext=='ppt' else 'xls2csv',p)
    if ext=='pdf':
        text=run('pdftotext','-f','1','-l',str(opt.get('pages',3)),'-enc','UTF-8',p,'-')
        if text.strip() or not opt.get('ocr'): return text
        with tempfile.TemporaryDirectory() as d:
            run('pdftoppm','-l',str(opt.get('ocrpages',2)),'-scale-to','1800','-png',p,Path(d)/'page')
            return '\n'.join(run('tesseract',i,'stdout','-l','fra+eng') for i in Path(d).glob('*.png'))
    if opt.get('ocr') and ext in ('jpg','jpeg','png','tif','tiff','bmp'): return run('tesseract',p,'stdout','-l','fra+eng')
    return None

def date_in(value):
    for pat,order in [(r'(?<!\d)((?:19|20)\d\d)[-:./_ ]?(\d\d)[-./_ ]?(\d\d)(?!\d)',(1,2,3)),
                      (r'(?<!\d)(\d\d)[-./](\d\d)[-./]((?:19|20)\d\d)(?!\d)',(3,2,1))]:
        for m in re.finditer(pat,value):
            try: return datetime.date(*[int(m[i]) for i in order]).isoformat()
            except ValueError: pass

def media_signature(p,video):
    # Limiter à 12 secondes de son ou aux 12 premières images espacées de 2 s.
    import struct,math
    opts=['-v','error','-nostdin','-protocol_whitelist','file','-i',p]
    if video: opts+=['-t','24','-an','-vf','fps=1/2,scale=9:8','-pix_fmt','gray','-f','rawvideo','-']
    else: opts+=['-t','12','-vn','-ar','2000','-ac','1','-f','s16le','-']
    raw=run('ffmpeg',*opts,binary=True)
    if video:
        return [sum(int(raw[i+y*9+x]>raw[i+y*9+x+1])<<(y*8+x) for y in range(8) for x in range(8)) for i in range(0,len(raw)-71,72)]
    wave=struct.unpack('<%dh'%(len(raw)//2),raw)
    levels=[math.log1p(sum(n*n for n in wave[i:i+200])) for i in range(0,len(wave)-199,200)]
    if not levels or max(levels)-min(levels)<.1: return []
    avg=sum(levels)/len(levels)
    return [round((v-avg)*10) for v in levels]

def inspect_file(p,opt,buffer=None):
    m={'options':opt}
    ext=p.suffix[1:].lower()
    try:
        if ext in ('docx','xlsx','pptx'):
            try:
                with zipfile.ZipFile(p) as z, z.open('docProps/core.xml') as f:
                    xml=f.read(64001)
                    if len(xml)<=64000 and b'<!DOCTYPE' not in xml.upper():
                        root=ElementTree.fromstring(xml)
                        for key,field in [('titre','title'),('sujet','subject')]:
                            value=root.findtext('{*}'+field)
                            if value: m[key]=value[:180]
            except (KeyError,zipfile.BadZipFile,ElementTree.ParseError): pass
        text_file=ext in ('txt','csv','md','rtf') and opt.get('text',True)
        if buffer is None:
            with p.open('rb') as f: buffer=f.read(64000 if text_file else 16)
        head=buffer[:16]
        if text_file and len(buffer)<=4096: m['_sample']=hashlib.sha256(buffer).hexdigest()
        for sig,fmt in [(b'%PDF-','pdf'),(b'\xff\xd8\xff','jpg'),(b'\x89PNG','png'),(b'GIF8','gif'),(b'MZ','exe'),(b'fLaC','flac'),(b'Rar!','rar'),(b'7z\xbc\xaf','7z')]:
            if head.startswith(sig):
                m['format']=fmt
                if fmt!=ext and (ext,fmt)!=('jpeg','jpg'): m['warning']='Extension incohérente'
                ext=fmt
                break
        if ext in 'jpg jpeg gif png bmp webp tif tiff'.split():
            with warnings.catch_warnings(),Image.open(p) as im:
                m['dimensions']='%d × %d'%im.size
                ex=im.getexif()
                for key,tag in [('marque',271),('appareil',272),('titre',270)]:
                    if ex.get(tag): m[key]=str(ex[tag])[:180]
                d=date_in(str(ex.get_ifd(34665).get(36867) or ex.get(306,'')))
                if d: m.update(date=d,source='EXIF')
                if im.width*im.height<24000000:
                    small=im.convert('L').resize((9,8))
                    m['dhash']=sum((small.getpixel((x,y))>small.getpixel((x+1,y)))<<(9*y+x) for y in range(8) for x in range(8))
        if opt.get('media') and ext in 'mp4 mov mkv avi mp3 flac wav m4a ogg webm'.split():
            import json
            data=json.loads(run('ffprobe','-v','error','-protocol_whitelist','file','-show_format','-show_streams','-of','json',p))
            fmt=data['format']
            tags={k.lower():v for k,v in fmt.get('tags',{}).items()}
            m.update(titre=tags.get('title',''),genre=tags.get('genre',''),année=tags.get('date',''))
            m.update(artiste=tags.get('artist',''),album=tags.get('album',''),durée=fmt.get('duration',''))
            for v in data['streams']:
                if 'width' in v: m['dimensions']=f"{v['width']} × {v['height']}"
            if d:=date_in(tags.get('creation_time','')): m.update(date=d,source='Enregistrement')
            video=ext in 'mp4 mov mkv avi webm'.split()
            sig=media_signature(p,video)
            if sig: m['video' if video else 'audio']=sig
        if opt.get('text',True):
            raw=extract(p,ext,opt,buffer if text_file else None)
            if raw is not None:
                text=raw.strip()[:opt.get('chars',6000)]
                m['text']=text
                if not text: m['warning']='Sans texte lisible'
                if 'date' not in m and (d:=date_in(text)): m.update(date=d,source='Contenu')
                if re.search(r'(?i)\b(?:IBAN|numéro de sécurité sociale|confidentiel|mot de passe|secret médical|carte nationale d.identité)\b',text):
                    m['sensibilité']='Document potentiellement sensible'
                    m.setdefault('warning','À vérifier • sensible')
                for k,pat in [('emetteur',r'(?:émetteur|fournisseur)\s*:\s*([^\n]{1,60})'),('reference',r'(?:référence|facture)\s*(?:n°|:|#)\s*([\w.-]+)'),('montant',r'(\d+(?:[.,]\d{2})?\s*(?:€|EUR|USD))')]:
                    if match:=re.search(pat,text,re.I): m[k]=match[1]
    except Exception as e:
        m['warning']='À vérifier • '+str(e)[:100]
    if 'date' not in m and (d:=date_in(p.stem)): m.update(date=d,source='Nom')
    hay=(p.stem+' '+m.get('text','')).lower()
    for topic in opt.get('topics',TOPICS):
        if topic.lower().rstrip('s') in hay:
            m['categorie']=topic
            break
    return m
