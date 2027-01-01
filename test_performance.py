import os
from pathlib import Path
import tempfile
import unittest
from indexer import scan,connect,digest,Control,Engine,Stop,worker_count


class Performance(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(dir=Path.cwd().parent)
        self.addCleanup(temp.cleanup)
        self.base=Path(temp.name)
        self.src=self.base/'entrée'
        self.src.mkdir()

    def snapshot(self,db,native):
        self.assertEqual(scan(self.base/db,[self.src],dict(native=native,workers=3),Control()),[])
        c=connect(self.base/db)
        try: return list(map(tuple,c.execute('SELECT * FROM files ORDER BY path')))
        finally: c.close()

    def test_cache(self):
        for i in range(260):
            (self.src/f'{i}.txt').write_bytes(b'facture 2025' if i%2 else b'test')
        initial=self.snapshot('a',True)
        self.assertEqual(initial,self.snapshot('a',True))
        self.assertEqual(initial,self.snapshot('b',False))
        (self.src/'127.txt').unlink()
        (self.src/'128.txt').write_bytes(b'modified')
        self.assertEqual(self.snapshot('a',True),self.snapshot('c',False))

    def test_profiles(self):
        self.assertEqual(worker_count(1),1)
        self.assertTrue(1<=worker_count()<=worker_count(2)<=16)

    @unittest.skipUnless(Engine,'Module Rust requis')
    def test_rust(self):
        engine=Engine(4)
        paths=[]
        for n in (0,1,16,4095,4096,4097,8193,64001,1048577,5000000):
            p=self.src/f'image é {n}.bin'
            p.write_bytes(os.urandom(n))
            paths.append(str(p))
        for sample in (False,True):
            self.assertEqual(engine.hashes(paths,sample,Control().check),[digest(p,sample) for p in paths])
        self.assertEqual(engine.prefixes([(p,True) for p in paths]),[Path(p).read_bytes()[:64000] for p in paths])
        self.assertEqual(engine.prefixes([(paths[-1],False)]),[Path(paths[-1]).read_bytes()[:16]])
        self.assertEqual(engine.hashes([str(self.src/'absent')],True,Control().check),[None])
        ctl=Control()
        ctl.stop=True
        with self.assertRaises(Stop): engine.hashes(paths,False,ctl.check)
