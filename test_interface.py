import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import unittest,tempfile,sys,time,json
from pathlib import Path
from app import *
from demo import create
from unittest.mock import patch

class Interface(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
    def tearDown(self):
        import gc
        gc.collect()
        QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
        self.app.processEvents()
    def test_journey(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd().parent) as t:
            p=Path(t)
            src=create(p)
            w=Window(p/'prefs')
            errors=[]
            w.info=errors.append
            w.confirm=lambda s:True
            def wait():
                limit=time.monotonic()+40
                while w.job and time.monotonic()<limit:
                    self.app.processEvents()
                    time.sleep(.01)
                self.assertIsNone(w.job)
                self.assertFalse(errors,errors)
            try:
                w.show()
                w.go(1)
                w.addRoot(str(src))
                w.hybrid.setChecked(False)
                w.analyze()
                wait()
                self.assertEqual(len(w.results),8)
                w.search.setText("photos de 2025")
                w.refresh()
                self.assertEqual(len(w.results),1)
                w.search.setText("Atelier")
                w.refresh()
                self.assertEqual(len(w.results),3)
                w.reset()
                for i in range(len(NAV)):
                    w.go(i)
                    self.app.processEvents()
                w.go(5)
                w.compare()
                wait()
                self.assertGreaterEqual(len(w.results),2)
                w.go(4)
                self.assertEqual(len(w.results),2)
                w.markAll()
                w.organize()
                w.dest.setText(str(p/'Résultat'))
                w.calculate()
                wait()
                self.assertEqual(len(w.items),1)
                w.apply()
                wait()
                self.assertEqual(w.events[0]['state'],'Réussi')
                w.go(11)
                w.logs.selectRow(0)
                w.restore()
                wait()
                self.assertTrue((src/'facture.txt').exists())
                self.assertTrue((src/'autre nom.txt').exists())
                w.go(0)
                self.assertEqual(len(w.groups[0]),4)
                self.assertFalse(w.grab().isNull())
            finally:
                w.close()
                w.deleteLater()
                QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
                self.app.processEvents()
    def test_office(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd().parent) as t:
            p=create(Path(t))
            meta=inspect_file(p/'note.docx',{})
            self.assertEqual(meta['date'],'2024-12-01')
            self.assertEqual(meta['categorie'],'Contrats')
            self.assertEqual(inspect_file(p/'Photo 2025-03-26.jpg',{})['dimensions'],'480 × 320')

    def test_media(self):
        from documents import media_signature
        with patch('documents.run',return_value=bytes(range(72))*3):
            self.assertEqual(media_signature('artificiel',True),[0,0,0])
        with patch('documents.run',return_value=bytes(400)+b'\x02\x00'*200):
            self.assertEqual(len(media_signature('artificiel',False)),2)

    def test_local_model(self):
        cfg=dict(provider='Ollama',port=11434,model='qwen2.5:7b',prompt=PROMPT,categories=CATEGORIES,text=False)
        answer=dict(categorie='Factures',nom_propose='Facture mars',confiance=.94,indices='Mot facture')
        self.assertEqual(validate(answer),answer)
        for changes in (dict(action='delete'),dict(confiance=True),dict(categorie='../../test')):
            with self.assertRaises(ValueError): validate(dict(answer,**changes))
        with self.assertRaises(ValueError): endpoint(dict(cfg,provider='OpenAI'))
        self.assertEqual(endpoint(dict(cfg,url='https://invalid.invalid')),'http://127.0.0.1:11434')
        with patch('intelligence.api',return_value={'models':[dict(name='foo:cloud',digest='a',size=100000000)]}):
            with self.assertRaises(ValueError): verified(cfg)
        c=connect(':memory:')
        with patch('intelligence.request',return_value=answer) as model:
            for name in ['titre','titre','titre2']: classify(c,cfg,name)
            self.assertEqual(model.call_count,2)
        c.close()

    def test_local_sort(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory(dir=Path.cwd().parent) as t:
            p=Path(t)
            src=p/'source'
            src.mkdir()
            out=p/'dest'
            out.mkdir()
            f=src/'EDF_facture_2025-03-04.txt'
            f.write_text('Texte très privé','utf8')
            (src/'inconnu.xyz').touch()
            w=Window(p/'prefs')
            errors=[]
            w.info=errors.append
            w.confirm=lambda _:True
            def wait():
                limit=time.monotonic()+15
                while w.job and time.monotonic()<limit:
                    self.app.processEvents()
                    time.sleep(.01)
                self.assertIsNone(w.job)
                self.assertFalse(errors,errors)
            def local(cfg,path,payload=None):
                if path=='/api/tags': return {'models':[dict(name='qwen2.5:7b',digest='123',size=5000000000)]}
                if path=='/api/show': return {}
                data=json.loads(payload['messages'][1]['content'])
                self.assertNotIn('extrait',data)
                self.assertNotIn(str(src),str(data))
                self.assertIn('création',data)
                answer=dict(categorie='Factures',nom_propose='Facture EDF',confiance=.95 if 'EDF' in data['nom'] else .3,indices='EDF')
                return dict(message=dict(content=json.dumps(answer)))
            try:
                w.show()
                w.addRoot(str(src))
                trip=src/'billet_TGV.txt'
                trip.write_text('test')
                def hybrid(cfg,path,payload=None):
                    if path!='/api/chat': return local(cfg,path,payload)
                    data=json.loads(payload['messages'][1]['content'])
                    self.assertEqual(data['nom'],trip.name)
                    self.assertNotIn('extrait',data)
                    answer=dict(categorie='Voyages',nom_propose='Trajet',confiance=.97,indices='TGV')
                    return dict(message=dict(content=json.dumps(answer)))
                with patch('intelligence.api',side_effect=hybrid):
                    w.analyze()
                    wait()
                i=next(i for i,r in enumerate(w.results) if r['name']==trip.name)
                self.assertEqual(w.files.item(i,3).text(),'Voyages')
                w.files.selectRow(i)
                self.assertIn('97%',w.details.toPlainText())
                w.marked={str(trip)}
                w.organize()
                w.dest.setText(str(out))
                w.calculate()
                wait()
                self.assertEqual(Path(w.items[0]['dst']).relative_to(out).parts[0],'Voyages')
                trip.unlink()
                with patch('intelligence.api',side_effect=AssertionError):
                    w.analyze()
                    wait()
                w.go(7)
                self.assertEqual(len(w.aiPaths),2)
                with patch('intelligence.api',side_effect=local):
                    w.listModels()
                    wait()
                    w.runAI()
                    wait()
                w.renameAI.setChecked(True)
                w.useResults()
                w.dest.setText(str(out))
                w.calculate()
                wait()
                self.assertEqual(len(w.items),1)
                self.assertEqual(w.settingsPlan(),w.frozen)
                self.assertEqual(Path(w.items[0]['dst']),out/'Factures'/'2025'/'Facture EDF.txt')
                self.assertFalse(list(out.iterdir()))
                w.mode.setCurrentIndex(1)
                w.calculate()
                wait()
                w.apply()
                wait()
                self.assertTrue(f.exists())
                self.assertEqual((out/'Factures'/'2025'/'Facture EDF.txt').read_bytes(),f.read_bytes())
            finally:
                w.close()
                w.deleteLater()
                QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
                self.app.processEvents()
    def test_metadata_year(self):
        r=dict(name="scan001.docx",source="Modification",date="2026-03-01",extra=json.dumps(dict(titre="Bulletin de salaire février 2025")))
        self.assertEqual(filing_year(r),("2025","Titre"))
        r.update(extra=json.dumps(dict(titre="Bilans 2024 et 2025")))
        self.assertEqual(filing_year(r),("2026","Modification"))
    def test_ministral(self):
        cfg=dict(provider='Ollama',port=11434,model='ministral-3:8b',prompt=PROMPT,categories=CATEGORIES,text=False)
        self.assertIn(cfg['model'],PRESETS)
        answer=dict(categorie='Factures',nom_propose='Facture',confiance=.94,indices='Mot facture')
        with patch('intelligence.api',side_effect=[{'models':[dict(name=cfg['model'],digest='abc',size=6000000000)]},{},{'message':{'content':json.dumps(answer)}}]) as api_call:
            self.assertEqual(request(verified(cfg),'{"nom":"facture.pdf"}'),answer)
            self.assertEqual(api_call.call_args.args[2]['model'],'ministral-3:8b')
        with patch('intelligence.models',side_effect=[{}, {cfg['model']:'abc'}]),patch('intelligence.urllib.request.build_opener') as opener:
            import io
            opener.return_value.open.return_value=io.BytesIO(b'{"status":"success"}')
            self.assertIn(cfg['model'],install_model(cfg,Control()))
            req=opener.return_value.open.call_args.args[0]
            self.assertEqual(req.full_url,'http://127.0.0.1:11434/api/pull')
            self.assertEqual(json.loads(req.data),{'model':'ministral-3:8b','stream':True})
    def test_group_ui(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd().parent) as t:
            p=Path(t)
            src=p/'dossier'
            src.mkdir()
            (src/'film.mkv').touch()
            (src/'film.fr.srt').touch()
            (src/'sous-dossier').mkdir()
            (src/'sous-dossier'/'a.txt').write_text('test')
            dest=p/'cible'
            dest.mkdir()
            w=Window(p/'prefs')
            errors=[]
            w.info=errors.append
            w.confirm=lambda _:True
            def wait():
                limit=time.monotonic()+15
                while w.job and time.monotonic()<limit:
                    self.app.processEvents()
                    time.sleep(.01)
                self.assertIsNone(w.job)
                self.assertFalse(errors,errors)
            try:
                w.show()
                w.addRoot(str(src))
                w.analyze()
                wait()
                self.assertIn("Dossier lié",w.details.toPlainText())
                with patch('app.QInputDialog') as dialog:
                    dialog.getText.return_value=('Films',True)
                    w.wholeFolder()
                self.assertEqual(len(w.marked),3)
                w.dest.setText(str(dest))
                w.calculate()
                wait()
                self.assertEqual(w.planTable.rowCount(),1)
                self.assertEqual(w.planTable.item(0,1).text(),'Dossier × 3')
                self.assertEqual(Path(w.items[0]['dst']),dest/'Films'/'dossier')
                self.assertEqual(list(dest.iterdir()),[])
            finally:
                w.close()
                w.deleteLater()
                QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
                self.app.processEvents()

    def test_quick_copy(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd().parent) as t:
            p=Path(t)
            out=p/'dest'
            out.mkdir()
            w=Window(p/'prefs')
            errors=[]
            w.info=errors.append
            try:
                w.show()
                w.go(1)
                for i,name in enumerate(['avant.txt','limite.txt','apres.txt','ignore.csv']):
                    src=p/str(i)
                    src.mkdir()
                    w.addRoot(str(src))
                    f=src/name
                    f.write_bytes(b'test')
                    stamp=datetime(2025,12,31,12).timestamp() if not i else datetime(2026,1,i,12).timestamp()
                    os.utime(f,(stamp,stamp))
                w.hybrid.setChecked(False)
                w.period.setCurrentIndex(1)
                w.since.setDate(QDate(2026,1,1))
                w.only.setText('.TXT, jpg')
                w.copyTarget.setText(str(out))
                w.analyze(copy=True)
                limit=time.monotonic()+15
                while w.job and time.monotonic()<limit:
                    self.app.processEvents()
                    time.sleep(.01)
                self.assertIsNone(w.job)
                self.assertFalse(errors,errors)
                self.assertEqual(w.mode.currentText(),'Copie')
                self.assertEqual([Path(i['dst']) for i in w.items],[out/'2026'/'01'/'Documents texte'/'apres.txt'])
                self.assertFalse(list(out.iterdir()))
                self.assertEqual(w.settingsPlan(),w.frozen)
            finally:
                w.close()
                w.deleteLater()
                QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
                self.app.processEvents()

    def test_cleanup_ui(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd().parent) as t:
            p=Path(t)
            src=p/'sources'
            src.mkdir()
            (src/'test.tmp').write_bytes(b'tmp')
            (src/'note.txt').write_bytes(b'garder')
            linked=src/'film'
            linked.mkdir()
            for name in ('film.mkv','film.srt','test.tmp'): (linked/name).touch()
            w=Window(p/'prefs')
            errors=[]
            w.info=errors.append
            def wait():
                limit=time.monotonic()+15
                while w.job and time.monotonic()<limit:
                    self.app.processEvents()
                    time.sleep(.01)
                self.assertIsNone(w.job)
                self.assertFalse(errors,errors)
            try:
                w.show()
                w.go(8)
                w.cleanRoot.setText(str(src))
                w.listCleanup()
                wait()
                self.assertEqual(len(w.cleanRows),5)
                self.assertFalse(w.countCleanup())
                w.cleanFilter.setText('.TMP')
                self.assertEqual(w.cleanTree.topLevelItemCount(),1)
                group=w.cleanTree.topLevelItem(0)
                self.assertEqual(group.child(0).text(1),'2')
                group.setCheckState(0,Qt.Checked)
                self.assertEqual([r['path'] for r in w.countCleanup()],[str(src/'test.tmp')])
                w.cleanupDialog=lambda *args:False
                w.reviewCleanup()
                self.assertTrue((src/'test.tmp').exists())
                w.cleanupDialog=lambda *args:True
                w.reviewCleanup()
                wait()
                self.assertEqual(w.nav.currentRow(),11)
                self.assertEqual(len(w.events),1)
                self.assertTrue((linked/'test.tmp').exists())
                self.assertTrue((src/'note.txt').exists())
                w.logs.selectRow(0)
                w.purgeCleanup()
                wait()
                self.assertFalse(w.events)
            finally:
                w.close()
                w.deleteLater()
                QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
                self.app.processEvents()

    def test_lazy_cleanup(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd().parent) as t:
            w=Window(Path(t)/'prefs')
            try:
                w.go(8)
                w.cleanRows=[dict(name=str(i),path=str(Path(t)/str(i)),kind='Autres',ext='tmp',
                    date='2026-01-01',size=2,links=1,status='',extra='{}') for i in range(510)]
                w.drawCleanup()
                group=w.cleanTree.topLevelItem(0)
                self.assertEqual(len(w.cleanPages),3)
                page=w.cleanPages[0]
                self.assertEqual(page.childCount(),0)
                group.setCheckState(0,Qt.Checked)
                self.assertEqual(len(w.countCleanup()),510)
                w.expandCleanup(page)
                self.assertEqual(page.childCount(),250)
                page.child(0).setCheckState(0,Qt.Unchecked)
                self.assertEqual(len(w.countCleanup()),509)
                w.clearCleanup()
                self.assertFalse(w.countCleanup())
            finally:
                w.close()
                w.deleteLater()
                QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
                self.app.processEvents()

    def test_empty_dialog(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd().parent) as t:
            w=Window(Path(t)/'prefs')
            try:
                w.show()
                w.go(8)
                found={Path(t)/'vide':((1,2),())}
                def choose(dlg):
                    listing=dlg.findChild(QListWidget)
                    self.assertEqual(listing.item(0).checkState(),Qt.Unchecked)
                    listing.item(0).setCheckState(Qt.Checked)
                    return QDialog.Accepted
                with patch.object(QDialog,'exec_',choose):
                    self.assertEqual(w.chooseEmpty(found),found)
                with patch.object(QDialog,'exec_',lambda dlg:QDialog.Rejected):
                    self.assertFalse(w.chooseEmpty(found))
            finally:
                w.close()
                w.deleteLater()
                QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
                self.app.processEvents()
