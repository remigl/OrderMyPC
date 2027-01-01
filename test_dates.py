from datetime import datetime
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from indexer import scan, connect, Control, file_day, LATEST
from operations import CHRONO, plan, check_destination, execute


class Dates(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(dir=Path.cwd().parent)
        self.addCleanup(temp.cleanup)
        base=Path(temp.name)
        self.src=base/'entrée'
        self.out=base/'copie'
        self.out.mkdir()
        self.db=base/'index'
        self.c=connect(self.db)
        self.addCleanup(self.c.close)
        self.ctl=Control()

    def add(self,name,day):
        f=self.src/name
        f.parent.mkdir(exist_ok=True,parents=True)
        f.write_bytes(b'original')
        timestamp=datetime.fromisoformat(day+'T14:00:00').timestamp()
        os.utime(f,(timestamp,timestamp))
        return f

    def rows(self,**opt):
        self.assertFalse(scan(self.db,[self.src],opt,self.ctl))
        return list(self.c.execute('SELECT * FROM files ORDER BY date'))

    def test_bounds(self):
        self.add('ancien.txt','2025-12-31')
        self.add('limite.txt','2026-01-01')
        self.add('nom_2020-03-01.txt','2026-01-02')
        self.add('fin.txt','2026-01-03')
        opts=dict(start='2026-01-01',end='2026-01-02',date='Modification')
        self.assertEqual(len(self.rows(**opts)),2)
        rows=self.rows(**opts,strict=True)
        self.assertEqual([(r['date'],r['source']) for r in rows],[('2026-01-02','Modification')])
        with self.assertRaises(ValueError): self.rows(start='2026-05-01',end='2026-01-01')

    def test_birth_time(self):
        s=SimpleNamespace(st_birthtime=datetime(2026,1,2).timestamp(),st_mtime=datetime(2025,12,31).timestamp(),st_ctime=0)
        self.assertEqual(file_day(s,'Création'),('2026-01-02','Création'))
        self.assertEqual(file_day(s,LATEST),('2026-01-02','Création'))
        s.st_mtime=datetime(2026,2,1).timestamp()
        self.assertEqual(file_day(s,LATEST),('2026-02-01','Modification'))

    @unittest.skipUnless(os.name=='nt','Date de création Windows')
    def test_windows_creation_filter(self):
        self.add('rapport.txt','2020-01-01')
        self.assertEqual(len(self.rows(date='Création',start='2024-01-01')),1)
        self.assertFalse(self.rows(date='Modification',start='2024-01-01'))
        self.assertEqual(self.rows(date=LATEST,start='2024-01-01')[0]['source'],'Création')

    def test_copy(self):
        src=self.add('sous/rapport.txt','2026-02-04')
        existing=self.out/'2026'/'02'/'Documents texte'/'rapport.txt'
        existing.parent.mkdir(parents=True)
        existing.write_bytes(b'present')
        rows=self.rows(date='Modification')
        items=plan(rows,self.out,dict(mode='Copie',tree=CHRONO))
        self.assertTrue(items[0]['conflict'])
        self.assertFalse(execute(self.c,items,self.ctl))
        self.assertEqual(existing.read_bytes(),b'present')
        self.assertEqual(existing.with_name('rapport (2).txt').read_bytes(),src.read_bytes())
        with self.assertRaises(ValueError): check_destination([self.src],self.src/'sous')

    def test_group(self):
        self.add('film/video.mkv','2025-12-01')
        self.add('film/video.srt','2026-01-02')
        self.add('autre.txt','2026-01-03')
        opts=dict(mode='Copie',tree=CHRONO,skipped=[])
        items=plan(self.rows(start='2026-01-01'),self.out,opts)
        self.assertEqual(opts['skipped'],[str(self.src/'film')])
        self.assertEqual(len(items),1)
        items=plan(self.rows(date='Modification'),self.out,opts)
        self.assertEqual(Path(items[0]['dst']),self.out/'2026'/'01'/'Vidéos'/'film')
