import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from indexer import scan, connect, Control
from intelligence import CATEGORIES, PROMPT
from operations import plan, classement


class Hybrid(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(dir=Path.cwd().parent)
        self.addCleanup(temp.cleanup)
        root=Path(temp.name)
        self.src=root/'source'
        self.src.mkdir()
        self.target=root/'dest'
        self.target.mkdir()
        self.db=root/'index'
        self.c=connect(self.db)
        self.addCleanup(self.c.close)
        self.cfg=dict(provider='Ollama',model='ministral-3:8b',categories=CATEGORIES,text=False,prompt=PROMPT)
        self.stats={}
        self.opts=dict(config=self.cfg,stats=self.stats,cutoff=80)
        self.answer=dict(categorie='Voyages',indices='Trajet',confiance=.92,nom_propose='Billet')

    def add(self,name,data='test'):
        f=self.src/name
        f.parent.mkdir(exist_ok=True)
        f.write_text(data,'utf8')

    def run_scan(self,enabled=True):
        self.assertEqual(scan(self.db,[self.src],dict(hybrid=self.opts if enabled else None),Control()),[])
        return {r['name']:r for r in self.c.execute('SELECT * FROM files')}

    def test_selective(self):
        for name in ['facture.txt','film.mp4','lot/film.mkv','lot/film.srt','lot/doc.txt','règle.txt','123.txt']:
            self.add(name)
        self.add('secret.txt','confidentiel')
        self.add('billet_TGV.txt','extrait privé')
        self.opts['rules']=[dict(conditions=[['name','=','règle.txt']],target='Priorité')]
        with patch('intelligence.verified',return_value=self.cfg),patch('intelligence.request',return_value=self.answer) as model:
            self.run_scan()
            rows=self.run_scan()
            model.assert_called_once()
            payload=json.loads(model.call_args.args[1])
            self.assertEqual(payload['nom'],'billet_TGV.txt')
            self.assertNotIn('extrait',payload)
            self.assertNotIn(str(self.src),str(payload))
            self.assertEqual(self.stats['accepted'],1)
            decisions=plan([rows['billet_TGV.txt'],rows['facture.txt'],rows['règle.txt']],self.target,
                           dict(mode='Simulation',rules=self.opts['rules']))
            self.assertEqual([Path(t['dst']).relative_to(self.target).parts[0] for t in decisions],
                             ['Voyages','Factures','Priorité'])
            self.assertEqual(Path(decisions[0]['dst']).name,'billet_TGV.txt')
            self.assertNotIn('tri',json.loads(self.run_scan(False)['billet_TGV.txt']['extra']))

    def test_no_server_needed(self):
        self.add('devis.txt')
        self.add('piste.flac')
        with patch('intelligence.verified',side_effect=AssertionError):
            self.run_scan()

    def test_unavailable(self):
        self.add('document Alpha.txt')
        self.add('document Beta.txt')
        with patch('intelligence.verified',side_effect=ConnectionError('absent')) as check:
            self.assertEqual(len(self.run_scan()),2)
            check.assert_called_once()
            self.assertEqual(self.stats['review'],2)
            self.assertEqual(self.stats['offline'],'absent')

    def test_threshold(self):
        self.add('billet.txt')
        with patch('intelligence.verified',return_value=self.cfg),patch('intelligence.request',return_value=self.answer):
            self.run_scan()
            self.opts['cutoff']=95
            row=self.run_scan()['billet.txt']
            self.assertEqual(classement(row,json.loads(row['extra'])),row['kind'])

    def test_conflict(self):
        self.add('facture_devis.txt')
        with patch('intelligence.verified',return_value=self.cfg),patch('intelligence.request',return_value=dict(self.answer,confiance=.3)):
            row=self.run_scan()['facture_devis.txt']
            self.assertEqual(self.stats['requested'],1)
            self.assertEqual(classement(row,json.loads(row['extra'])),row['kind'])

    def test_invalid(self):
        self.add('billet.txt')
        with patch('intelligence.verified',return_value=self.cfg),patch('intelligence.request',side_effect=ValueError):
            row=self.run_scan()['billet.txt']
            self.assertFalse(json.loads(row['extra'])['tri']['retenue'])
