from indexer import *
from operations import *
import unittest,tempfile

class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=Path.cwd().parent)
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)
        self.db=self.base/'test.sqlite'
        self.c=connect(self.db)
        self.addCleanup(self.c.close)
        self.a=self.base/'entrée'
        self.a.mkdir()
        self.out=self.base/'sortie'
        self.out.mkdir()
        self.ctl=Control()
        self.file=self.a/'Facture 2024-03-16.txt'
        self.file.write_bytes(b'xyz')
    def rows(self,**kw):
        scan(self.db,[self.a],kw,self.ctl)
        return self.c.execute("SELECT * FROM files ORDER BY name").fetchall()
    def test_filter(self):
        (self.a/'abc.jpg').touch()
        self.assertEqual(len(self.rows(only=['txt'])),1)
        self.assertEqual(self.rows()[0]['date'],'2024-03-16')
        self.assertEqual(len(self.rows(ignore=['txt'])),1)
    def test_protect(self):
        (self.a/'.git').mkdir()
        with self.assertRaises(ValueError): self.rows()
    def test_links(self):
        try: os.link(self.file,self.a/'lien')
        except PermissionError: self.skipTest("Liens interdits dans le bac à sable")
        self.assertEqual([r['links'] for r in self.rows()],[2,2])
        self.assertFalse(any(r['dup'] for r in self.rows()))
    def test_links_simulated(self):
        (self.a/'copy').write_bytes(b'xyz')
        self.rows()
        self.c.execute("update files set links=2")
        duplicates(self.c,self.ctl)
        self.assertFalse(self.c.execute("select sum(dup) from files").fetchone()[0])
    def test_duplicates(self):
        twin=self.a/'z'
        twin.write_bytes(b'xyz')
        (self.a/'other').write_bytes(b'abc')
        rows=self.rows()
        self.assertEqual(sum(r['dup'] for r in rows),2)
        keep={rows[0]['sha']:str(self.file)}
        items=plan(rows,self.out,dict(mode='Quarantaine',keepers=keep))
        self.assertEqual(len(items),1)
        self.assertFalse(execute(self.c,items,self.ctl))
        self.assertTrue(self.file.exists())
        self.assertFalse(twin.exists())
        undo(self.c,1)
        self.assertEqual(twin.read_bytes(),b'xyz')
        twin.write_bytes(b'123')
        self.assertFalse(any(r['dup'] for r in self.rows()))
    def test_partial(self):
        self.file.write_bytes(bytes(30000))
        (self.a/'other').write_bytes(bytes(7000)+b'x'+bytes(22999))
        x,y=self.rows()
        self.assertEqual(x['sample'],y['sample'])
        self.assertNotEqual(x['sha'],y['sha'])
        self.assertFalse(x['dup'])
    def test_move(self):
        items=plan(self.rows(),self.out,dict(mode='Déplacement'))
        self.assertFalse(execute(self.c,items,self.ctl))
        self.file.touch()
        with self.assertRaises(FileExistsError): undo(self.c,1)
        self.file.unlink()
        undo(self.c,1)
        self.assertEqual(self.file.read_bytes(),b'xyz')
    def test_copy(self):
        items=plan(self.rows(),self.out,dict(mode='Copie',tree=''))
        self.assertFalse(execute(self.c,items,self.ctl))
        self.assertTrue(self.file.exists())
        dst=Path(items[0]['dst'])
        self.assertEqual(dst.read_bytes(),b'xyz')
        undo(self.c,1)
        self.assertFalse(dst.exists())
    def test_conflict(self):
        items=plan(self.rows(),self.out,dict(mode='Copie',tree=''))
        dst=Path(items[0]['dst'])
        dst.write_bytes(b'KEEP')
        self.assertTrue(execute(self.c,items,self.ctl))
        self.assertEqual(dst.read_bytes(),b'KEEP')
    def test_safety(self):
        rows=self.rows()
        for bad in ['../X','/absolute','C:/Windows','a/../../b']:
            with self.assertRaises(ValueError): plan(rows,self.out,dict(mode='Copie',tree=bad))
        items=plan(rows,self.out,dict(mode='Renommage',name='CON'))
        self.assertTrue(items[0]['dst'].endswith('_CON.txt'))
        self.file.write_bytes(b'changed')
        self.assertTrue(execute(self.c,items,self.ctl))
        self.assertTrue(self.file.exists())
    def test_simulation(self):
        with self.assertRaises(ValueError):
            execute(self.c,plan(self.rows(),self.out,dict(mode='Simulation')),self.ctl)
        self.assertFalse(list(self.out.iterdir()))

    def test_recovery(self):
        items=plan(self.rows(),self.out,dict(mode='Déplacement'))
        self.assertFalse(execute(self.c,items,self.ctl))
        self.c.execute("update log set state='En cours'")
        self.assertFalse(recover(self.c,self.ctl))
        undo(self.c,1)
        self.assertTrue(self.file.exists())
    def test_rename(self):
        items=plan(self.rows(),'',dict(mode='Renommage',name='{date} - {compteur}'))
        self.assertFalse(execute(self.c,items,self.ctl))
        self.assertTrue((self.a/'2024-03-16 - 001.txt').exists())
        undo(self.c,1)
        self.assertTrue(self.file.exists())
    def test_rule(self):
        rule=dict(conditions=[['ext','=','txt'],['text','contient','xyz']],target='Archives/{annee}')
        items=plan(self.rows(),self.out,dict(mode='Copie',rules=[rule]))
        self.assertEqual(Path(items[0]['dst']).parent,self.out/'Archives'/'2024')
    def test_keeper_changed(self):
        twin=self.a/'z'
        twin.write_bytes(b'xyz')
        rows=self.rows()
        items=plan(rows,self.out,dict(mode='Quarantaine',keepers={rows[0]['sha']:str(self.file)}))
        self.file.write_bytes(b'123')
        self.assertTrue(execute(self.c,items,self.ctl))
        self.assertTrue(twin.exists())
    def test_cancel(self):
        self.rows()
        self.ctl.stop=True
        with self.assertRaises(Stop): self.rows()
        self.assertEqual(self.c.execute('select count(*) from files').fetchone()[0],1)
    def test_cross_device(self):
        from unittest.mock import patch
        original=rename
        def fake(a,b):
            if a==self.file: raise OSError(errno.EXDEV,'autre volume')
            original(a,b)
        with patch('operations.rename',fake):
            items=plan(self.rows(),self.out,dict(mode='Déplacement'))
            self.assertFalse(execute(self.c,items,self.ctl))
        self.assertFalse(self.file.exists())
        self.assertEqual(Path(items[0]['dst']).read_bytes(),b'xyz')
    def test_copy_changed(self):
        items=plan(self.rows(),self.out,dict(mode='Copie'))
        self.assertFalse(execute(self.c,items,self.ctl))
        output=Path(items[0]['dst'])
        output.write_bytes(b'abc')
        with self.assertRaises(ValueError): undo(self.c,1)
        self.assertEqual(output.read_bytes(),b'abc')
