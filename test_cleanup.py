from pathlib import Path
import tempfile
import unittest

from indexer import scan,connect,Control
from operations import cleanup_plan,execute,purge_cleanup,undo,VAULT


class Cleanup(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(dir=Path.cwd().parent)
        self.addCleanup(temp.cleanup)
        base=Path(temp.name)
        self.root=base/'sources'
        self.root.mkdir()
        self.c=connect(base/'db')
        self.addCleanup(self.c.close)
        self.ctl=Control()
        self.first=self.add('exemple.TMP')

    def add(self,name):
        f=self.root/name
        f.parent.mkdir(parents=True,exist_ok=True)
        f.write_bytes(b'original')
        return f

    def rows(self,recursive=True):
        rows=[]
        self.assertEqual(scan(None,[self.root],dict(inventory=rows,recursive=recursive),self.ctl),[])
        return rows

    def quarantine(self):
        rows=self.rows()
        items=cleanup_plan(self.c,self.root,rows,self.ctl)
        self.assertFalse(execute(self.c,items,self.ctl))
        return list(self.c.execute('SELECT * FROM log ORDER BY id'))

    def test_inventory(self):
        self.add('second/exemple.tmp')
        self.add('sans_extension')
        self.add(VAULT+'/ignore.tmp')
        self.assertEqual(len(self.rows(False)),2)
        self.assertEqual(sorted(r['ext'] for r in self.rows()),['','tmp','tmp'])
        self.assertTrue(self.first.exists())
        self.assertEqual(self.c.execute('SELECT count(*) FROM files').fetchone()[0],0)

    def test_restore_and_purge(self):
        self.add('second/exemple.TMP')
        a,b=self.quarantine()
        self.assertNotEqual(a['dst'],b['dst'])
        self.assertFalse(self.rows())
        undo(self.c,a['id'])
        self.assertTrue(purge_cleanup(self.c,[a],self.ctl))
        self.assertEqual(Path(a['src']).read_bytes(),b'original')
        self.assertFalse(purge_cleanup(self.c,[b],self.ctl))
        self.assertFalse(Path(b['dst']).exists())
        self.assertFalse(Path(b['src']).exists())
        with self.assertRaises(ValueError): undo(self.c,b['id'])

    def test_stale(self):
        rows=self.rows()
        self.first.write_bytes(b'change')
        with self.assertRaises(ValueError): cleanup_plan(self.c,self.root,rows,self.ctl)
        self.assertTrue(self.first.exists())
        record=self.quarantine()[0]
        dest=Path(record['dst'])
        dest.write_bytes(b'modifie')
        self.assertTrue(purge_cleanup(self.c,[record],self.ctl))
        self.assertTrue(dest.exists())

    def test_replaced_same_content(self):
        record=self.quarantine()[0]
        dest=Path(record['dst'])
        dest.rename(dest.with_suffix('.original'))
        dest.write_bytes(b'original')
        self.assertTrue(purge_cleanup(self.c,[record],self.ctl))
        self.assertTrue(dest.exists())

    def test_dependencies(self):
        self.add('film.mkv')
        old=self.rows()
        self.add('film.srt')
        for rows in [old,self.rows()]:
            with self.assertRaises(ValueError): cleanup_plan(self.c,self.root,rows,self.ctl)
        self.assertTrue(self.first.exists())

    def test_other_action(self):
        r=self.quarantine()[0]
        self.c.execute("UPDATE log SET action='Quarantaine'")
        other=self.c.execute("SELECT * FROM log").fetchone()
        self.assertTrue(purge_cleanup(self.c,[other],self.ctl))
        self.assertTrue(Path(r['dst']).exists())

    def test_flat_collisions(self):
        existing=self.add(VAULT+'/exemple.TMP')
        other=self.add('autre/exemple.TMP')
        records=self.quarantine()
        self.assertEqual({Path(r['dst']) for r in records},
                         {self.root/VAULT/f'exemple ({i}).TMP' for i in (2,3)})
        self.assertTrue(all(x.is_file() for x in existing.parent.iterdir()))
        for r in records: undo(self.c,r['id'])
        for f in (existing,self.first,other): self.assertEqual(f.read_bytes(),b'original')

    def test_legacy_vault(self):
        from operations import validate_vault
        legacy=self.root/VAULT/('a'*32)/self.first.name
        validate_vault(self.first,legacy)
        for path in (legacy.parent/'autre.tmp',self.root/VAULT/'autre.tmp',self.root/'mauvais'/self.first.name):
            with self.assertRaises(ValueError): validate_vault(self.first,path)

    def test_empty_tree(self):
        from operations import empty_folders,remove_empty
        parent=self.root/'parent'
        child=parent/'vide'
        child.mkdir(parents=True)
        for name in ['.cache',VAULT,'projet/.git','projet/enfant','lié/vide']:
            (self.root/name).mkdir(parents=True)
        self.add('lié/film.srt')
        self.add('lié/film.mkv')
        self.add('conservé/.invisible')
        found,errors=empty_folders(self.c,self.root,True,self.ctl)
        self.assertFalse(errors)
        self.assertEqual(set(found),{parent,child})
        self.assertFalse(empty_folders(self.c,self.root,False,self.ctl)[0])
        self.assertFalse(remove_empty(self.c,self.root,found,True,self.ctl))
        self.assertFalse(parent.exists())
        self.assertTrue(self.root.exists())
        for key, in self.c.execute("SELECT id FROM log ORDER BY id DESC").fetchall():
            undo(self.c,key)
        self.assertTrue(child.is_dir())

    def test_empty_race(self):
        from operations import empty_folders,remove_empty
        empty=self.root/'vide'
        empty.mkdir()
        found,_=empty_folders(self.c,self.root,False,self.ctl)
        self.assertEqual(set(found),{empty})
        f=self.add('vide/nouveau')
        self.assertTrue(remove_empty(self.c,self.root,found,False,self.ctl))
        self.assertEqual(f.read_bytes(),b'original')
        self.assertTrue(remove_empty(self.c,self.root,{self.root:((0,0),())},True,self.ctl))
        self.assertTrue(self.root.exists())
