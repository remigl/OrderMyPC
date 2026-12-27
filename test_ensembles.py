from pathlib import Path
import tempfile,unittest
from unittest.mock import patch
from indexer import scan,Control,connect
from operations import plan,execute,undo
from intelligence import batch
from ensembles import group_of,inspect_tree

class Groups(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(dir=Path.cwd().parent)
        self.addCleanup(temp.cleanup)
        self.p=Path(temp.name)
        self.src=self.p/'sources'
        self.src.mkdir()
        self.out=self.p/'cible'
        self.out.mkdir()
        self.db=self.p/'db'
        self.c=connect(self.db)
        self.addCleanup(self.c.close)
        self.ctl=Control()
    def create(self,folder,names):
        d=self.src/folder
        for n in names:
            f=d/n
            f.parent.mkdir(parents=True,exist_ok=True)
            f.write_bytes(('fictif-'+n).encode())
        return d
    def example(self):
        return self.create('1974 Artiste - Titre (1996) {Edition}',[
            'Artiste - Titre.cue','Artiste - Titre.flac','Artiste - Titre.log','NOTES.txt',
            'Scans/back.jpg','Scans/booklet 2-3.png','Scans/booklet 4-1.png','Scans/cd.png',
            'Scans/front.png','folder.jpg','exemple.url'])
    def rows(self,**kw):
        scan(self.db,[self.src],kw,self.ctl)
        return list(self.c.execute('select * from files order by path'))
    def make(self,rows,mode='Simulation'):
        return plan(rows,self.out,dict(mode=mode,name='IGNORÉ',tree='{annee}/{type}'))
    def test_example(self):
        d=self.example()
        rows=self.rows()
        self.assertEqual(len(rows),11)
        with self.assertRaisesRegex(ValueError,'10 fichiers retenus sur 11'): self.make(rows[1:])
        items=self.make(rows)
        self.assertEqual(len(items),1)
        self.assertEqual(Path(items[0]['dst']),self.out/'Musiques'/d.name)
        self.assertEqual(len(items[0]['ensemble']['files']),11)
        with patch('intelligence.api',side_effect=AssertionError):
            result=batch(self.c,self.ctl,{},[r['path'] for r in rows])
            self.assertTrue(all(x['ensemble'] for x in result.values()))
    def test_families(self):
        pairs=[['film.mkv','film.fr.srt'],['DSC_1234.nef','DSC_1234.xmp'],
               ['partie.7z.001','partie.7z.002'],['ville.shp','ville.dbf'],
               ['index.html','index_files/image.png'],['table.db','table.db-wal'],
               ['objet.obj','objet.mtl'],['image.heic','image.mov']]
        for i,pair in enumerate(pairs): self.create(str(i),pair)
        self.assertEqual(len(self.make(self.rows())),len(pairs))
    def test_link_text(self):
        d=self.create('web',['index.html','assets/123.png'])
        (d/'index.html').write_text('<img src="assets/123.png">')
        self.assertEqual(len(self.make(self.rows())),1)
    def test_unrelated(self):
        self.create('divers',['facture.pdf','note.txt','image.jpg','autre.flac','bande.wav'])
        self.assertEqual(len(self.make(self.rows())),5)
    def test_rename_quarantine(self):
        self.example()
        for mode in ('Renommage','Quarantaine'):
            with self.assertRaisesRegex(ValueError,'protégé'): self.make(self.rows(),mode)
    def test_filter(self):
        self.example()
        with self.assertRaisesRegex(ValueError,'incomplet'): self.make(self.rows(only=['flac']))
    def test_move_restore(self):
        folder=self.example()
        (folder/'vide').mkdir()
        tree=inspect_tree(folder,hashes=True)
        items=self.make(self.rows(),'Déplacement')
        self.assertFalse(execute(self.c,items,self.ctl))
        self.assertFalse(folder.exists())
        self.assertEqual(inspect_tree(Path(items[0]['dst']),hashes=True),tree)
        undo(self.c,1)
        self.assertEqual(inspect_tree(folder,hashes=True),tree)
    def test_copy_restore(self):
        folder=self.example()
        items=self.make(self.rows(),'Copie')
        dst=Path(items[0]['dst'])
        self.assertFalse(execute(self.c,items,self.ctl))
        self.assertEqual(inspect_tree(folder,hashes=True),inspect_tree(dst,hashes=True))
        undo(self.c,1)
        self.assertFalse(dst.exists())
        self.assertTrue(folder.exists())
    def test_race(self):
        folder=self.example()
        items=self.make(self.rows(),'Déplacement')
        (folder/'added').touch()
        self.assertTrue(execute(self.c,items,self.ctl))
        self.assertTrue(folder.exists())
        self.assertFalse(Path(items[0]['dst']).exists())
    def test_collision(self):
        folder=self.example()
        old=self.out/'Musiques'/folder.name
        old.mkdir(parents=True)
        items=self.make(self.rows(),'Copie')
        self.assertEqual(Path(items[0]['dst']).name,folder.name+' (2)')
        self.assertFalse(execute(self.c,items,self.ctl))
        (Path(items[0]['dst'])/'added').touch()
        with self.assertRaises(ValueError): undo(self.c,1)
        self.assertFalse(list(old.iterdir()))
    def test_force(self):
        self.create('dossier A',['alpha.txt','images/beta.jpg'])
        self.create('dossier B',['gamma.pdf','delta.json'])
        self.assertEqual(len(self.make(self.rows(structure=1))),1)
        self.assertEqual(len(self.make(self.rows(structure=2))),2)
        self.assertEqual(len(self.make(self.rows())),4)
    def test_overlap(self):
        folder=self.example()
        scan(self.db,[folder/'Scans',folder,self.src],{},self.ctl)
        rows=self.c.execute('select * from files').fetchall()
        self.assertEqual(len(rows),11)
        self.assertEqual(len(self.make(rows)),1)
