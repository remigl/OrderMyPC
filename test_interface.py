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
            finally: w.close()
    def test_schema(self):
        item=dict.fromkeys(FIELDS)
        item.update(confiance=.8,verification_requise=True)
        self.assertEqual(validate(item),item)
        with self.assertRaises(ValueError): validate(dict(item,action='delete'))
        with self.assertRaises(ValueError): request({'url':'https://example.invalid'},'')
    def test_ai_cache(self):
        c=connect(':memory:')
        with patch('intelligence.request',return_value={'categorie':'Factures'}) as f:
            for i in range(2): classify(c,{},'','Facture fictive')
            self.assertEqual(f.call_count,1)
        c.close()
    def test_office(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd().parent) as t:
            p=create(Path(t))
            meta=inspect_file(p/'note.docx',{})
            self.assertEqual(meta['date'],'2024-12-01')
            self.assertEqual(meta['categorie'],'Contrats')
            self.assertEqual(inspect_file(p/'Photo 2025-03-26.jpg',{})['dimensions'],'480 × 320')

    def test_api(self):
        from http.server import BaseHTTPRequestHandler,HTTPServer
        import threading
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args): pass
            def do_POST(self):
                req=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                assert req['messages'][-1]['content']=='Extrait artificiel'
                answer=dict.fromkeys(FIELDS)
                answer.update(confiance=.9,verification_requise=True,categorie='Devis')
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps({'choices':[{'message':{'content':json.dumps(answer)}}]}).encode())
        try: server=HTTPServer(('127.0.0.1',0),Handler)
        except OSError as e: self.skipTest(str(e))
        with server:
            th=threading.Thread(target=server.handle_request,daemon=True)
            th.start()
            cfg=dict(provider='Ollama',url=f'http://127.0.0.1:{server.server_port}/v1',model='test',prompt=PROMPT,temp=.1,tokens=500)
            self.assertEqual(request(cfg,'','Extrait artificiel')['categorie'],'Devis')
            th.join(1)
    def test_media(self):
        from documents import media_signature
        with patch('documents.run',return_value=bytes(range(72))*3):
            self.assertEqual(media_signature('artificiel',True),[0,0,0])
        with patch('documents.run',return_value=bytes(400)+b'\x02\x00'*200):
            self.assertEqual(len(media_signature('artificiel',False)),2)
