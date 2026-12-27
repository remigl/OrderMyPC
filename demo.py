from pathlib import Path
import tempfile,zipfile
from PIL import Image,ImageDraw

def create(base):
    src=base/'À trier'
    src.mkdir()
    (base/'Résultat').mkdir()
    text="Facture n° TEST-35\nÉmetteur : Atelier de démonstration\nDate 15/03/2025\nTotal 45 EUR"
    for name in ['facture.txt','autre nom.txt','version.txt']:
        (src/name).write_text(text.replace('45','48') if name=='version.txt' else text,encoding='utf8')
    im=Image.new('RGB',(480,320),'#006c73')
    ImageDraw.Draw(im).ellipse((80,45,300,265),fill='#ffd887')
    im.save(src/'Photo 2025-03-26.jpg')
    im.resize((240,160)).save(src/'Miniature.png')
    im.save(src/'Scan.pdf')
    (src/'vide.tmp').touch()
    (src/'dossier vide').mkdir()
    with zipfile.ZipFile(src/'note.docx','w') as f:
        f.writestr('word/document.xml','<document><t>Contrat de démonstration du 2024-12-01</t></document>')
    return src

if __name__=='__main__':
    folder=Path(tempfile.mkdtemp(prefix='DemoSmartSorter-',dir=Path.cwd().parent))
    print(create(folder))
