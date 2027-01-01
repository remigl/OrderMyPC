import sys, csv, traceback
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from PyQt5.QtWidgets import *
from indexer import *
from operations import *
from intelligence import *
from documents import TOPICS
from treemap import Treemap

NAV=['Tableau de bord','Nouvelle analyse','Explorateur','Rangement automatique','Doublons','Fichiers similaires','Renommage intelligent','Analyse IA','Nettoyage','Règles personnalisées','Historique','Quarantaine','Paramètres']
def size(n):
    n=n or 0
    for u in ['o','Ko','Mo','Go','To']:
        if n<1024: break
        n/=1024
    return f'{n:,.1f} {u}'.replace(',',' ').replace('.',',')

def button(label,fn,primary=False):
    b=QPushButton(label)
    b.clicked.connect(lambda:fn())
    b.setCursor(Qt.PointingHandCursor)
    if primary: b.setObjectName('accent')
    return b

def row(*items):
    w=QWidget()
    l=QHBoxLayout(w)
    l.setContentsMargins(0,0,0,0)
    for x in items:
        if x is None: l.addStretch()
        else: l.addWidget(QLabel(x) if type(x)==str else x)
    return w

def combo(items):
    w=QComboBox()
    w.addItems(items)
    return w

def table(headers):
    t=QTableWidget(0,len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.verticalHeader().hide()
    t.horizontalHeader().setStretchLastSection(True)
    t.setSelectionBehavior(t.SelectRows)
    t.setSelectionMode(t.ExtendedSelection)
    t.setEditTriggers(t.NoEditTriggers)
    t.setShowGrid(False)
    t.setAlternatingRowColors(True)
    t.setSortingEnabled(False)
    return t

def fill(t,rows):
    t.setUpdatesEnabled(False)
    t.setRowCount(0)
    for i,values in enumerate(rows):
        t.insertRow(i)
        for j,v in enumerate(values):
            item=QTableWidgetItem(str(v))
            item.setToolTip(str(v))
            t.setItem(i,j,item)
    t.setUpdatesEnabled(True)

def selected(t):
    return sorted(x.row() for x in t.selectionModel().selectedRows())

class Worker(QThread):
    progress=pyqtSignal(str,int)
    def __init__(self,fn):
        super().__init__()
        self.fn=fn
        self.ctl=Control()
        self.ctl.report=self.progress.emit
        self.error=''
        self.result=None
    def run(self):
        try: self.result=self.fn(self.ctl)
        except Stop: self.error='Interrompu. Consultez l’historique avant de reprendre.'
        except Exception as e: self.error=str(e) or repr(e)

class Window(QMainWindow):
    def __init__(self,home):
        super().__init__()
        self.home=Path(home)
        self.home.mkdir(exist_ok=True,parents=True)
        self.db=self.home/'index.sqlite'
        self.c=connect(self.db)
        self.cfg=self.home/'preferences.json'
        try:
            self.prefs=json.loads(self.cfg.read_text('utf8')) if self.cfg.exists() else {}
        except (ValueError,OSError):
            self.prefs={}
            self.cfg=self.home/'preferences-recuperees.json'
        self.setWindowTitle('SmartSorter 0.3.1  •  OrderMyPC')
        self.resize(1240,790)
        self.setAcceptDrops(True)
        self.setMinimumSize(980,670)
        self.job=None
        self.offset=0
        self.marked=set()
        self.manual={}
        self.filters=''
        self.results=[]
        self.page=QStackedWidget()
        self.nav=QListWidget()
        self.nav.setObjectName('nav')
        self.nav.setFixedWidth(225)
        self.nav.addItems(NAV)
        side=QWidget()
        side.setObjectName('side')
        sl=QVBoxLayout(side)
        logo=QLabel('  ◈   SmartSorter')
        logo.setObjectName('logo')
        sl.addWidget(logo)
        sl.addWidget(self.nav)
        self.dark=QCheckBox('  Thème sombre')
        self.dark.setChecked(self.prefs.get('dark',False))
        self.dark.toggled.connect(self.styleApp)
        sl.addWidget(self.dark)
        outer=QWidget()
        body=QHBoxLayout(outer)
        body.setContentsMargins(0,0,0,0)
        body.addWidget(side)
        main=QVBoxLayout()
        main.setContentsMargins(18,18,22,18)
        body.addLayout(main,1)
        self.title=QLabel()
        self.title.setObjectName('title')
        main.addWidget(row(self.title,None,button('＋  Nouvelle analyse',lambda:self.go(1),True)))
        main.addWidget(self.page,1)
        self.status=QLabel('Prêt   •   Traitement local')
        self.pause=button('Pause',self.toggle)
        self.stop=button('Arrêter',self.cancel)
        self.busy=QProgressBar()
        self.busy.setRange(0,0)
        self.busy.setFixedWidth(100)
        main.addWidget(row(self.status,None,self.busy,self.pause,self.stop))
        self.setCentralWidget(outer)
        self.views={}
        for i in [0,1,2,3,7,8,9,10,12]:
            panel=QWidget()
            self.views[i]=QVBoxLayout(panel)
            if i==1:
                self.scanScroll=QScrollArea()
                self.scanScroll.setWidgetResizable(True)
                self.scanScroll.setWidget(panel)
                self.page.addWidget(self.scanScroll)
            else: self.page.addWidget(panel)
        self.setupScan()
        self.setupBrowser()
        self.setupPlan()
        self.setupSettings()
        self.setupAI()
        self.setupCleanup()
        self.setupHistory()
        self.styleApp()
        self.nav.currentRowChanged.connect(self.showPage)
        self.go(0)
        self.lock(False)
        if self.c.execute("SELECT 1 FROM log WHERE state='En cours' LIMIT 1").fetchone():
            self.status.setText('Opération interrompue • ouvrez Historique puis Vérifier les interruptions')
        QShortcut(QKeySequence('Ctrl+N'),self,activated=lambda:self.go(1))
        QShortcut(QKeySequence('Ctrl+F'),self,activated=self.focusSearch)
        QShortcut(QKeySequence('Ctrl+H'),self,activated=lambda:self.go(10))
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.scheduled)
        self.timer.start(60000)
        self.last=time.monotonic()

    def styleApp(self):
        dark=self.dark.isChecked()
        bg,card,fg,border,alt=('#101b29','#18283b','#ebf2fc','#304459','#1d3046') if dark else ('#f3f6fb','#ffffff','#172e48','#d9e3ee','#f7faff')
        self.setStyleSheet("""
        QWidget {font: 10pt "Segoe UI";color:%s;background:%s}
        QWidget#side,QListWidget#nav,QLabel#logo,QWidget#side QCheckBox {background:#122740;color:#e5efff;border:0}
        QLabel#logo {font: bold 17pt "Segoe UI"; padding:16px 0}
        QListWidget#nav::item {padding:10px 12px;border-radius:6px}
        QListWidget#nav::item:selected {background:#225273;color:white}
        QLabel#title {font:bold 20pt "Segoe UI"}
        QTableWidget,QListWidget,QLineEdit,QComboBox,QPlainTextEdit,QTextEdit,QSpinBox,QPushButton,QHeaderView::section,QMenu,QTreeWidget {background:%s;border:1px solid %s;border-radius:6px;padding:6px;alternate-background-color:%s;selection-background-color:#246ab5;selection-color:white}
        QPushButton {padding:8px 13px;font-weight:600}
        QPushButton:hover {border-color:#168f99;color:#168f99}
        QPushButton#accent {background:#007a75;color:white;border:1px solid #007a75}
        QPushButton#accent:hover {background:#00645e}
        QHeaderView::section {font-weight:600;border-radius:0}
        QToolTip {color:#142645;background:white}
        """%(fg,bg,card,border,alt))
    def go(self,i):
        if self.job: return
        if self.nav.currentRow()==i: self.showPage(i)
        else: self.nav.setCurrentRow(i)
    def showPage(self,i):
        self.title.setText(NAV[i])
        k={4:2,5:2,6:3,11:10}.get(i,i)
        self.page.setCurrentWidget(self.scanScroll if k==1 else self.views[k].parentWidget())
        if k==8 and not self.cleanRoot.text() and self.sources():
            self.cleanRoot.setText(self.sources()[0])
        if k==7: self.loadAI()
        if k==0: self.dashboard()
        if k==2:
            self.filters={4:'dup=1',5:"similar<>''"}.get(i,'')
            self.search.clear()
            self.ext.clear()
            self.when.clear()
            self.kind.clear()
            self.kind.addItems(['Tous les types']+[r[0] for r in self.c.execute("SELECT DISTINCT kind FROM files ORDER BY kind")])
            self.comparison.setVisible(i==5)
            self.refresh()
        if k==3:
            self.quickCopy=False
            if '{categorie_ia}' in self.tree.currentText(): self.tree.setEditText(DEFAULT)
            if '{nom_ia}' in self.naming.currentText(): self.naming.setEditText('{nom_original}')
            self.mode.setCurrentIndex(3 if i==6 else 0)
            self.items=[]
            self.frozen=None
            self.planTable.setRowCount(0)
            self.summary.setText(f'{len(self.marked)} fichiers retenus')
        if k==10: self.history()
    def info(self,msg):
        QMessageBox.information(self,'SmartSorter',str(msg)[:3500])
    def confirm(self,msg):
        return QMessageBox.question(self,'Vérification',msg,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes
    def lock(self,value):
        self.page.setDisabled(value)
        self.nav.setDisabled(value)
        for w in [self.pause,self.stop,self.busy]: w.setVisible(value)
    def start(self,fn,done):
        if self.job: return
        self.lock(True)
        self.status.setToolTip('')
        self.status.setText('Préparation…')
        self.started=time.monotonic()
        self.job=Worker(fn)
        self.job.progress.connect(self.progress)
        def finish():
            job=self.job
            job.wait()
            job.ctl.report=None
            job.fn=None
            job.finished.disconnect(finish)
            self.job=None
            self.lock(False)
            self.pause.setText('Pause')
            self.status.setText(f'Terminé en {time.monotonic()-self.started:.1f} s')
            if job.error: self.info(job.error)
            else: done(job.result)
            job.deleteLater()
        self.job.finished.connect(finish)
        self.job.start()
    def progress(self,step,count):
        if step.startswith('Téléchargement de '):
            self.status.setText(f'{step} • {count} % du composant')
            return
        dt=time.monotonic()-self.started
        self.status.setText(f'{step}   •   {count} fichiers   •   {count/max(.01,dt):.0f}/s   •   {dt:.0f} s')
    def toggle(self):
        if self.job:
            self.job.ctl.pause=not self.job.ctl.pause
            self.pause.setText('Reprendre' if self.job.ctl.pause else 'Pause')
    def cancel(self):
        if self.job: self.job.ctl.stop=True
    def closeEvent(self,event):
        if self.job:
            self.cancel()
            event.ignore()
        else:
            try: self.save()
            except (OSError,ValueError) as e:
                if not self.confirm(f'Préférences non sauvegardées ({e}). Fermer quand même ?'):
                    event.ignore()
                    return
            self.c.close()
    def work(self,fn,done):
        db=self.db
        def run(ctl):
            c=connect(db)
            try: return fn(c,ctl)
            finally: c.close()
        self.start(run,done)
    def setupScan(self):
        v=self.views[1]
        v.addWidget(QLabel('1   Dossiers à analyser     ›     2   Options de rangement     ›     3   Vérification'))
        self.roots=QListWidget()
        self.roots.addItems(self.prefs.get('roots',[]))
        v.addWidget(self.roots)
        v.addWidget(row(button('Ajouter un dossier',lambda:self.addRoot(QFileDialog.getExistingDirectory(self,'Dossier source'))),
            button('Retirer',lambda:self.roots.takeItem(self.roots.currentRow())),None,'Glissez vos dossiers ici'))
        self.rec=QCheckBox('Sous-dossiers')
        self.rec.setChecked(True)
        self.hidden=QCheckBox('Fichiers cachés')
        self.ocr=QCheckBox('OCR • Tesseract')
        self.media=QCheckBox('Médias • ffprobe')
        self.profile=combo([f'{label} • {worker_count(i)} fil(s)' for i,label in enumerate(['Équilibré','Économique','Performance maximale'])])
        self.profile.setCurrentIndex(self.prefs.get('profile',0))
        v.addWidget(QLabel('Moteur Rust multicœur • Rayon' if Engine else 'Moteur Python • extension Rust absente'))
        v.addWidget(row(self.rec,self.hidden,self.ocr,self.media,None,self.profile))
        self.groupMode=combo(['Détecter les fichiers liés','Garder chaque dossier source entier','Garder chaque sous-dossier direct entier'])
        self.groupMode.setToolTip('Les dossiers conservés gardent tous leurs fichiers et sous-dossiers. Les protections système restent actives.')
        v.addWidget(row('Structure',self.groupMode,None))
        self.hybrid=QCheckBox('IA locale en cas de doute • nom et métadonnées')
        self.hybrid.setChecked(self.prefs.get('hybrid',True))
        self.scanModel=QLabel()
        v.addWidget(row(self.hybrid,self.scanModel,None,button('Configurer',lambda:self.go(7))))
        self.date=combo(['Modification','Création',LATEST,'Automatique'])
        self.date.setToolTip('Création ou modification utilise la plus récente des deux. Automatique privilégie les métadonnées hors filtre.')
        self.period=combo(['Toutes les dates','Après le','Depuis le (inclus)','Entre le et le (inclus)'])
        self.since=QDateEdit(QDate(2026,1,1))
        self.until=QDateEdit(QDate.currentDate())
        for widget in (self.since,self.until):
            widget.setCalendarPopup(True)
            widget.setDisplayFormat('dd/MM/yyyy')
        def dates(i):
            self.since.setVisible(i>0)
            self.until.setVisible(i==3)
            if i and self.date.currentText()=='Automatique': self.date.setCurrentIndex(0)
            self.date.model().item(3).setEnabled(not i)
        self.period.currentIndexChanged.connect(dates)
        dates(0)
        self.date.setCurrentText('Automatique')
        v.addWidget(row('Date',self.date,self.period,self.since,self.until,None))
        self.only=QLineEdit()
        self.only.setPlaceholderText('Toutes les extensions ou par exemple pdf, jpg, docx')
        v.addWidget(row('Extensions à copier ou analyser',self.only))
        self.copyTarget=QLineEdit()
        self.copyTarget.setToolTip('Copie par année / mois / type, sans règles personnalisées. En mode automatique la date de modification est utilisée.')
        self.copyTarget.setPlaceholderText('Destination de la copie • année / mois / type')
        def browse():
            folder=QFileDialog.getExistingDirectory(self,'Destination de la copie')
            if folder: self.copyTarget.setText(folder)
        v.addWidget(row(self.copyTarget,button('Parcourir',browse),button('Préparer la copie',lambda:self.analyze(copy=True),True)))
        self.expert=QCheckBox('Mode expert')
        v.addWidget(self.expert)
        fields=QWidget()
        form=QFormLayout(fields)
        self.inputs={}
        for key,label in [('ignore','Ignorer les extensions'),('exclude','Exclure les noms (séparés par des virgules)'),('min','Taille minimale en octets'),('max','Taille maximale en octets')]:
            self.inputs[key]=QLineEdit()
            form.addRow(label,self.inputs[key])
        v.addWidget(fields)
        fields.hide()
        self.expert.toggled.connect(fields.setVisible)
        self.groupMode.currentIndexChanged.connect(lambda i:self.rec.setChecked(True) if i else None)
        v.addWidget(row('Lecture seule   •   Liens et projets protégés exclus',None,button('Analyser les dossiers  →',self.analyze,True)))
    def addRoot(self,p):
        if p and Path(p).is_dir() and not self.roots.findItems(p,Qt.MatchExactly): self.roots.addItem(p)
    def dragEnterEvent(self,e):
        if not self.job and e.mimeData().hasUrls(): e.acceptProposedAction()
    def dropEvent(self,e):
        self.go(1)
        for u in e.mimeData().urls(): self.addRoot(u.toLocalFile())
    def sources(self):
        return [self.roots.item(i).text() for i in range(self.roots.count())]
    def scheduled(self):
        if self.interval.value() and not self.job and self.isActiveWindow() is False and not QApplication.activeModalWidget() and time.monotonic()-self.last>self.interval.value()*60 and self.sources():
            self.analyze(True)
    def analyze(self,auto=False,copy=False):
        roots=self.sources()
        if not roots: return self.info('Ajoutez un dossier à analyser.')
        target=self.copyTarget.text().strip()
        if copy:
            if not target: return self.info('Choisissez une destination de copie.')
            try: check_destination(roots,target)
            except (OSError,ValueError) as err: return self.info(str(err))
        period=self.period.currentIndex()
        basis=self.date.currentText()
        if basis=='Automatique' and (copy or period):
            basis='Modification'
            self.date.setCurrentText(basis)
        opt=dict(date=basis,only=[x.lower().lstrip('.') for x in re.split(r'[,;\s]+',self.only.text()) if x])
        if period:
            opt.update(start=self.since.date().toString(Qt.ISODate),strict=period==1)
            if period==3:
                opt['end']=self.until.date().toString(Qt.ISODate)
                if opt['start']>opt['end']: return self.info('La date de fin précède le début.')
        if self.expert.isChecked():
            for k,w in self.inputs.items():
                s=w.text().strip()
                if k in ['min','max']:
                    if s and not s.isdecimal(): return self.info('Indiquez une taille en octets.')
                    opt[k]=int(s or 0)
                else: opt[k]=[x.strip().lower() for x in s.split(',') if x.strip()]
        opt.update(structure=self.groupMode.currentIndex(),hidden=self.hidden.isChecked(),recursive=self.rec.isChecked(),workers=worker_count(self.profile.currentIndex()),
            types=json.loads(self.types.toPlainText()),extract=dict(json.loads(self.extract.toPlainText()),ocr=self.ocr.isChecked(),media=self.media.isChecked()))
        stats={}
        if self.hybrid.isChecked():
            opt['hybrid']=dict(config=dict(self.aiConfig(),text=False),cutoff=self.cutoff.value(),
                rules=json.loads(self.rules.toPlainText()),topics=opt['extract'].get('topics',TOPICS),stats=stats)
        self.save()
        self.last=time.monotonic()
        self.marked.clear()
        self.manual.clear()
        self.aiPlan={}
        self.aiResults={}
        self.aiOffset=0
        self.aiPaths=[]
        self.drawAI()
        def done(errors):
            self.go(0 if auto else 2)
            if copy:
                self.marked={r[0] for r in self.c.execute("SELECT path FROM files WHERE links=1 AND status!='Lecture impossible'")}
                if self.marked:
                    self.go(3)
                    self.quickCopy=True
                    self.mode.setCurrentText('Copie')
                    self.dest.setText(target)
                    self.tree.setCurrentText(CHRONO)
                    self.naming.setCurrentText('{nom_original}')
                    for field in (self.find,self.replace,self.prefix,self.suffix,self.spaces): field.clear()
                    for option in (self.keep,self.regex,self.lower,self.accents): option.setChecked(False)
                    self.length.setValue(180)
                    self.calculate()
                else: self.info('Aucun fichier admissible pour cette copie.')
            if stats:
                note=f"IA locale • {stats['accepted']} classements retenus • {stats['review']} sans décision"
                if stats['offline']: note+=' • Modèle indisponible, classement classique conservé'
                self.status.setText(note)
                self.status.setToolTip(stats['offline'])
            if errors: self.info(f'{len(errors)} remarques\n'+'\n'.join(errors[:12]))
        self.start(lambda ctl:scan(self.db,roots,opt,ctl),done)

    def dashboard(self):
        v=self.views[0]
        while v.count():
            widget=v.takeAt(0).widget()
            if widget: widget.deleteLater()
        count,total,dups,review,big=self.c.execute("SELECT count(*),sum(size),sum(dup),sum(status<>'Indexé'),sum(size>=1073741824) FROM files").fetchone()
        gain=self.c.execute("SELECT sum(g) FROM (SELECT (count(*)-1)*size g FROM files WHERE dup=1 GROUP BY sha)").fetchone()[0]
        dirs,empty=self.c.execute("SELECT count(*),sum(empty) FROM folders").fetchone()
        v.addWidget(row(button(f'Fichiers\n{count:,}',lambda:self.go(2)),button('Volume\n'+size(total),lambda:self.go(2)),
            button(f'En double\n{dups or 0}',lambda:self.go(4)),button('Gain potentiel\n'+size(gain),lambda:self.go(4))))
        if not count:
            v.addStretch()
            label=QLabel('Un premier inventaire, sans déplacer vos fichiers.\n\nSélectionnez un ou plusieurs dossiers pour découvrir leur contenu.')
            label.setAlignment(Qt.AlignCenter)
            v.addWidget(label)
            v.addWidget(row(None,button('Choisir mes dossiers   →',lambda:self.go(1),True),None))
            v.addStretch()
            return
        v.addWidget(QLabel(f'{dirs} dossiers  •  {empty or 0} vides  •  {review or 0} signalements  •  {big or 0} fichiers de 1 Go ou plus'))
        self.chart=combo(['Catégorie','Année','Mois','Taille','20 plus gros fichiers','20 plus gros dossiers','Dossiers vides'])
        v.addWidget(row('Répartition',self.chart,None,'Double-clic pour explorer'))
        grid=table(['Groupe','Fichiers','Taille','Part du volume'])
        grid.setColumnWidth(0,320)
        tree=Treemap()
        v.addWidget(tree)
        v.addWidget(grid)
        def draw():
            i=self.chart.currentIndex()
            expr=["kind","substr(date,1,4)","substr(date,1,7)","CASE WHEN size<1048576 THEN '< 1 Mo' WHEN size<1073741824 THEN '1 Mo à 1 Go' ELSE '1 Go ou plus' END","path","substr(path,1,length(path)-length(name))","path"][i]
            data=list(self.c.execute("SELECT path,0,0 FROM folders WHERE empty=1 LIMIT 500" if i==6 else f"SELECT {expr},count(*),sum(size) FROM files GROUP BY 1 ORDER BY 3 DESC LIMIT {20 if i in (4,5) else 500}"))
            fill(grid,[(a,b,size(d),'') for a,b,d in data])
            for j,(a,b,d) in enumerate(data):
                bar=QProgressBar()
                bar.setValue(round(100*d/max(1,total)))
                bar.setStyleSheet('QProgressBar{border:0;text-align:center}QProgressBar::chunk{background:#45bcab;border-radius:4px}')
                grid.setCellWidget(j,3,bar)
            self.groups=data,expr
            tree.setVisible(i!=6)
            tree.setData(data)
        def explore(idx):
            data,expr=self.groups
            key=data[idx.row()][0]
            if self.chart.currentIndex()==6: return QApplication.clipboard().setText(key)
            self.go(2)
            self.filters=expr+"="+self.c.execute("select quote(?)",(key,)).fetchone()[0]
            self.refresh()
        self.chart.currentIndexChanged.connect(draw)
        grid.doubleClicked.connect(explore)
        tree.jump.connect(lambda i:explore(grid.model().index(i,0)))
        draw()
        last=self.c.execute("SELECT at,action,state FROM log ORDER BY id DESC LIMIT 1").fetchone()
        if last: v.addWidget(button('Dernière opération   •   '+'    '.join(last),lambda:self.go(10)))
    def setupBrowser(self):
        v=self.views[2]
        self.search=QLineEdit()
        self.search.setPlaceholderText('Nom, contenu ou « images de 2025 »   Ctrl+F')
        self.search.returnPressed.connect(self.refresh)
        self.kind=combo([])
        self.ext=QLineEdit()
        self.ext.setMaximumWidth(76)
        self.ext.setPlaceholderText('Ext.')
        self.ext.returnPressed.connect(self.refresh)
        self.kind.activated.connect(lambda:self.refresh())
        self.when=QLineEdit()
        self.when.setPlaceholderText('AAAA-MM')
        self.when.setMaximumWidth(110)
        self.when.returnPressed.connect(self.refresh)
        v.addWidget(row(self.search,self.kind,self.ext,self.when,button('Filtrer',self.refresh),button('Réinitialiser',self.reset)))
        self.threshold=QSpinBox()
        self.threshold.setRange(50,100)
        self.threshold.setValue(88)
        self.comparison=row('Seuil en %',self.threshold,button('Comparer les contenus',self.compare),None,'Aucune suppression automatique')
        v.addWidget(self.comparison)
        split=QSplitter(Qt.Vertical)
        self.files=table(['Nom','Taille','Type','Classement','Date','Source','État','Doublon','Chemin'])
        self.files.setColumnWidth(0,215)
        self.files.setColumnWidth(2,145)
        self.files.setColumnWidth(3,165)
        self.files.itemSelectionChanged.connect(self.preview)
        self.files.setToolTip('Ctrl ou Maj pour sélectionner plusieurs lignes. Clic droit pour les options.')
        self.files.setContextMenuPolicy(Qt.CustomContextMenu)
        self.files.customContextMenuRequested.connect(self.menu)
        split.addWidget(self.files)
        self.details=QPlainTextEdit()
        self.details.setReadOnly(True)
        split.addWidget(self.details)
        split.setSizes([350,145])
        v.addWidget(split)
        self.count=QLabel()
        v.addWidget(row(self.count,None,button('‹',lambda:self.refresh(-200)),button('›',lambda:self.refresh(200)),button('Exporter',self.export)))
        self.badge=QLabel()
        v.addWidget(row(button('Ajouter la sélection',self.mark),button('Tous les résultats',self.markAll),button('Vider',self.clearMarks),self.badge,None,button('Dossier entier',self.wholeFolder),button('IA locale',self.openAI),button('Organiser  →',self.organize,True)))
    def focusSearch(self):
        self.go(2)
        self.search.setFocus()
    def reset(self):
        self.ext.clear()
        self.when.clear()
        self.go(self.nav.currentRow())
    def query(self):
        sql=' WHERE ('+(self.filters or '1')+')'
        args=[]
        if self.search.text():
            term=self.search.text().strip()
            natural=re.fullmatch(r'(images|photos|vidéos|musiques|pdf|archives|documents|doublons|fichiers)(?: de| en)? (\d{4})',term.lower())
            if natural:
                category,year=natural.groups()
                sql+=' AND substr(date,1,4)=?'
                args.append(year)
                if category=='doublons': sql+=' AND dup=1'
                elif category!='fichiers':
                    sql+=' AND lower(kind) LIKE ?'
                    args.append({'photos':'images','pdf':'documents pdf'}.get(category,category)+'%')
            else:
                sql+=" AND (instr(lower(path),lower(?)) OR instr(lower(json_extract(extra,\'$.text\')),lower(?)) OR instr(lower(status),lower(?)))"
                args+=[term]*3
        if self.kind.currentIndex()>0:
            sql+=' AND kind=?'
            args.append(self.kind.currentText())
        if self.ext.text():
            sql+=' AND ext=?'
            args.append(self.ext.text().strip().lstrip('.').lower())
        if self.when.text():
            sql+=' AND date LIKE ?'
            args.append(self.when.text()+'%')
        return sql,args
    def refresh(self,delta=0):
        sql,args=self.query()
        n,total=self.c.execute("SELECT count(*),sum(size) FROM files"+sql,args).fetchone()
        self.offset=min(max(0,self.offset+delta),max(0,(n-1)//200*200)) if delta else 0
        self.results=list(self.c.execute('SELECT * FROM files'+sql+' ORDER BY sha,path LIMIT 200 OFFSET ?',[*args,self.offset]))
        self.count.setText(f'{min(n,self.offset+1)}–{self.offset+len(self.results)} sur {n}   •   {size(total)}')
        fill(self.files,[(r['name'],size(r['size']),r['kind'],classement(r,json.loads(r['extra'])),r['date'],r['source'],r['status'],'Oui' if r['dup'] else '',r['path']) for r in self.results])
        self.badge.setText(f'{len(self.marked)} retenus')
        if self.results: self.files.selectRow(0)
        else: self.details.setPlainText('Aucun fichier correspondant.')
    def preview(self):
        entries=[]
        for i in selected(self.files)[:3]:
            if i>=len(self.results): continue
            r=self.results[i]
            m=json.loads(r['extra'])
            lines=[r['path'],r['similar']]
            tri=m.get('tri')
            if m.get('conflit_tri'): lines.append('Plusieurs thèmes possibles • classement à vérifier')
            if tri and not m.get('ensemble'):
                state='retenu' if tri['retenue'] else 'non retenu'
                lines.append(f"IA locale • {tri['modele']} • {tri['motif']} • {state}")
                if 'proposition' in tri: lines.append(f"{tri['proposition']} • {tri['confiance']:.0%}")
                lines.append(tri['indices'])
            if group:=m.get('ensemble'):
                lines.extend(['Dossier lié • '+group['dossier'],group['indice'],'Destination • '+group['categorie']+' / '+Path(group['dossier']).name,'Utilisez « Dossier entier » pour conserver les noms et la structure.'])
            if r['dup']:
                copies=list(self.c.execute("SELECT path FROM files WHERE sha=? ORDER BY mtime,path",(r['sha'],)))
                lines+=[f"{len(copies)} exemplaires • {size((len(copies)-1)*r['size'])} récupérables • SHA-256 {r['sha']}",'À conserver (plus ancien) : '+copies[0][0]]
            lines+= [f'{k}  •  {x}' for k,x in m.items() if k not in ('options','text','dhash','audio','video','ensemble','tri')]
            lines.append(m.get('text',''))
            entries.append('\n'.join(filter(bool,lines)))
        self.details.setPlainText('\n\n'.join(entries))
    def menu(self,point):
        ids=selected(self.files)
        if not ids: return
        p=Path(self.results[ids[0]]['path'])
        menu=QMenu(self)
        menu.addAction('Garder le dossier entier',self.wholeFolder)
        menu.addAction('Copier le chemin',lambda:QApplication.clipboard().setText(str(p)))
        menu.addAction('Afficher le dossier',lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(guard(p.parent)))))
        menu.addAction('Analyser la sélection avec l’IA locale',self.prepareAI)
        r=self.results[ids[0]]
        if r['dup']:
            def protect():
                self.manual[r['sha']]=str(p)
                self.status.setText('Original choisi • '+p.name)
            menu.addAction('Toujours conserver cet exemplaire pour cette analyse',protect)
        menu.addAction('Retirer de la sélection',lambda:self.mark(False))
        menu.exec_(self.files.viewport().mapToGlobal(point))
    def wholeFolder(self):
        ids=selected(self.files)
        if not ids: return self.info('Sélectionnez un fichier du dossier.')
        r=self.results[ids[0]]
        group=group_of(r)
        root=Path(group['dossier']) if group else Path(r['path']).parent
        if not group:
            options=[]
            for d in Path(r['path']).parents:
                if d.parent==d or d==Path.home() or not d.is_relative_to(Path(r['root'])): break
                options.append(str(d))
            if not options: return self.info('Sélectionnez un sous-dossier, hors racine du disque.')
            chosen,ok=QInputDialog.getItem(self,'Garder ensemble','Dossier à préserver, sous-dossiers compris',options,0,False)
            if not ok: return
            root=Path(chosen)
        category,ok=QInputDialog.getText(self,'Dossier entier','Dossier de destination sous la cible',text=group['categorie'] if group else 'Ensembles')
        if not ok: return
        category=clean(category)
        prefix=str(root)+os.sep
        rows=list(self.c.execute('SELECT path,extra FROM files WHERE substr(path,1,?)=?',(len(prefix),prefix)))
        paths={x['path'] for x in rows}
        if not paths: return self.info('Relancez l’analyse.')
        for record in rows:
            other=group_of(record)
            if other and not Path(other['dossier']).is_relative_to(root):
                return self.info('Ce dossier appartient à un ensemble plus large. Sélectionnez son dossier parent.')
        if not self.confirm(f'Garder ensemble les {len(paths)} fichiers indexés de ce dossier ?\n{root}\n\nLa sélection sera remplacée. Destination prévue : {category}/{root.name}\nAucun fichier ne sera déplacé maintenant.'): return
        group=dict(group or {'dossier':str(root),'indice':'Dossier choisi manuellement'},categorie=category)
        with self.c:
            self.c.executemany("UPDATE files SET extra=json_set(extra,'$.ensemble',json(?)),status='Dossier lié' WHERE path=?",
                               [(json.dumps(group),p) for p in paths])
        self.marked=paths
        self.aiResults.clear()
        self.aiPlan.clear()
        self.refresh()
        self.go(3)
        self.summary.setText(f'1 dossier entier • {len(paths)} fichiers • noms et sous-dossiers conservés')


    def mark(self,add=True):
        for i in selected(self.files):
            (self.marked.add if add else self.marked.discard)(self.results[i]['path'])
        self.badge.setText(f'{len(self.marked)} retenus')
    def markAll(self):
        sql,args=self.query()
        self.marked.update(r[0] for r in self.c.execute("SELECT path FROM files"+sql,args))
        self.badge.setText(f'{len(self.marked)} retenus')
    def clearMarks(self):
        self.marked.clear()
        self.badge.setText('0 retenu')
    def openAI(self):
        if not self.marked: self.mark()
        self.go(7)
    def organize(self):
        if not self.marked: self.mark()
        dup=self.nav.currentRow()==4
        self.go(3)
        if dup: self.mode.setCurrentIndex(4)
    def export(self):
        logs=self.nav.currentRow() in [10,11]
        path,_=QFileDialog.getSaveFileName(self,'Exporter','','CSV (*.csv);;JSON (*.json)')
        if not path: return
        sql,args=self.query()
        data=self.c.execute('SELECT * FROM log' if logs else 'SELECT * FROM files'+sql,[] if logs else args)
        with open(path,'x',encoding='utf-8-sig' if path.endswith('.csv') else 'utf8',newline='') as f:
            if path.endswith('.csv'):
                writer=csv.writer(f,delimiter=';')
                writer.writerow([d[0] for d in data.description])
                for r in data: writer.writerow(["'"+x if isinstance(x,str) and x.lstrip().startswith(('=','+','-','@')) else x for x in r])
            else: json.dump([dict(r) for r in data],f,ensure_ascii=False)
    def compare(self):
        n=self.threshold.value()
        self.work(lambda c,ctl:similar(c,n,ctl),lambda n:self.refresh())

    def setupPlan(self):
        v=self.views[3]
        self.quickCopy=False
        self.mode=combo(MODES)
        self.mode.setToolTip('Choisissez Simulation pour prévisualiser sans rien modifier.')
        self.dest=QLineEdit()
        self.dest.setPlaceholderText('Destination existante • inutile pour le renommage')
        v.addWidget(row('2   Mode',self.mode,self.dest,button('Parcourir',lambda:self.dest.setText(QFileDialog.getExistingDirectory(self,'Destination')))))
        self.tree=combo([DEFAULT,CHRONO,'{type}/{annee}/{mois_numero} - {mois_nom}','{annee}/{type}/{mois}','{categorie}/{emetteur}/{annee}','{type}/{artiste}/{album}',''])
        self.tree.setEditable(True)
        self.tree.setToolTip('{classement} combine règles locales et IA. {type} conserve le type du fichier. En année/mois/type, les dossiers liés utilisent leur date la plus récente. Leur contenu reste intact.')
        self.keep=QCheckBox('Garder les sous-dossiers')
        v.addWidget(row('Dossiers',self.tree,self.keep,None))
        self.naming=combo(['{nom_original}','{date} - {categorie} - {compteur}','{date} - {emetteur} - {reference}'])
        self.naming.setEditable(True)
        self.naming.setToolTip('Extension conservée automatiquement')
        self.keeper=combo(['Plus ancien','Plus récent','Nom le plus long','Dossier prioritaire'])
        v.addWidget(row('Nom',self.naming,None,'Conserver',self.keeper))
        self.priority=QLineEdit()
        self.priority.setPlaceholderText('Chemin prioritaire')
        self.find=QLineEdit()
        self.find.setPlaceholderText('Remplacer')
        self.replace=QLineEdit()
        self.replace.setPlaceholderText('Par')
        self.regex=QCheckBox('Regex')
        self.lower=QCheckBox('Minuscules')
        self.accents=QCheckBox('Sans accents')
        v.addWidget(row(self.find,self.replace,self.regex,self.lower,self.accents,self.priority))
        self.prefix=QLineEdit()
        self.suffix=QLineEdit()
        self.spaces=QLineEdit()
        self.length=QSpinBox()
        self.length.setRange(1,180)
        self.length.setValue(180)
        v.addWidget(row('Préfixe',self.prefix,'Suffixe',self.suffix,'Espaces par',self.spaces,'Longueur',self.length))
        self.summary=QLabel('Sélectionnez des fichiers dans l’explorateur.')
        self.summary.setWordWrap(True)
        v.addWidget(row(button('←  Sélection',lambda:self.go(2)),button('Calculer l’aperçu',self.calculate,True),self.summary))
        self.planTable=table(['Source','Action','Destination proposée','Original'])
        self.planTable.setColumnWidth(2,325)
        self.planTable.setColumnWidth(3,200)
        self.planTable.setColumnWidth(0,275)
        self.planTable.setColumnWidth(1,145)
        self.planTable.setColumnHidden(3,True)
        self.mode.currentTextChanged.connect(lambda m:self.planTable.setColumnHidden(3,m!='Quarantaine'))
        self.planTable.doubleClicked.connect(self.editName)
        v.addWidget(self.planTable)
        v.addWidget(row('Double-clic pour voir le dossier ou corriger un nom',None,button('Retirer les lignes',self.removeItems),button('3   Vérifier et appliquer',self.apply,True)))
        self.items=[]
        self.frozen=None
    def settingsPlan(self):
        opt=dict(prefix=self.prefix.text(),suffix=self.suffix.text(),spaces=self.spaces.text(),length=self.length.value(),mode=self.mode.currentText(),tree=self.tree.currentText(),name=self.naming.currentText(),
            keep=self.keep.isChecked(),rules=json.loads(self.rules.toPlainText()),find=self.find.text(),
            replace=self.replace.text(),regex=self.regex.isChecked(),lower=self.lower.isChecked(),
            accents=self.accents.isChecked(),priority=self.priority.text(),keepmode=self.keeper.currentIndex(),target=self.dest.text())
        if self.quickCopy and opt['mode']=='Copie' and opt['tree']==CHRONO:
            opt.update(quick=True,rules=[])
        if '{categorie_ia}' in opt['tree'] or '{annee_ia}' in opt['tree'] or '{nom_ia}' in opt['name']:
            opt['ai']=self.aiPlan
            opt['rules']=[]
        return opt
    def calculate(self):
        if not self.c.execute('PRAGMA user_version').fetchone()[0]:
            return self.info('Cet index est antérieur à la protection des ensembles. Relancez une analyse.')
        if not self.marked: return self.info("Ajoutez d’abord des fichiers à la sélection dans l’explorateur.")
        opt=self.settingsPlan()
        skipped=[]
        if opt.get('quick'):
            try: check_destination(self.sources(),opt['target'])
            except (OSError,ValueError) as err: return self.info(str(err))
        paths=sorted(self.marked)
        def run(c,ctl):
            rows=[]
            keepers={}
            for p in paths:
                ctl.check()
                r=c.execute("SELECT * FROM files WHERE path=?",(p,)).fetchone()
                if not r: raise ValueError("Relancez l’analyse.")
                rows.append(r)
                if opt['mode']=='Quarantaine' and r['dup'] and r['sha'] not in keepers:
                    group=c.execute("SELECT * FROM files WHERE sha=? AND dup=1 ORDER BY path",(r['sha'],))
                    key=[lambda x:x['mtime'],lambda x:-x['mtime'],lambda x:-len(x['name']),lambda x:not Path(x['path']).is_relative_to(opt['priority'])][opt['keepmode']]
                    keepers[r['sha']]=self.manual.get(r['sha']) or min(group,key=key)['path']
            settings=dict(opt,keepers=keepers)
            if opt.get('quick'): settings['skipped']=skipped
            return plan(rows,opt['target'],settings,ctl)
        def done(items):
            self.items=items
            self.frozen=opt
            self.redraw()
            if opt.get('quick'):
                self.summary.setText('Copie par date et type • règles désactivées • '+self.summary.text())
            if skipped:
                self.info(f'{len(skipped)} dossiers liés incomplets ignorés pour éviter de les séparer.\n'+'\n'.join(skipped[:12]))
        self.work(run,done)
    def redraw(self):
        fill(self.planTable,[(r['src'],(f"Dossier × {len(r['ensemble']['files'])}" if 'ensemble' in r else r['mode']),r['dst'],r['keeper'] or '—') for r in self.items])
        folders={p for r in self.items for p in Path(r['dst']).parents if not p.exists()}
        volume=sum(t['size'] for t in self.items)
        self.summary.setText(f"{len(self.items)} opérations • {size(volume)} • {len(folders)} dossiers à créer • {sum(r['conflict'] for r in self.items)} conflits résolus")
    def removeItems(self):
        for i in reversed(selected(self.planTable)): self.items.pop(i)
        self.redraw()
    def editName(self,index):
        t=self.items[index.row()]
        if 'ensemble' in t:
            return self.info('Contenu conservé dans son arborescence :\n'+'\n'.join(sorted(t['ensemble']['files'])))
        if t['keeper']: return self.info('Original conservé : '+t['keeper'])
        p=Path(t['dst'])
        value,ok=QInputDialog.getText(self,'Corriger','Nom sans extension',text=p.stem)
        if ok:
            new=p.with_name(clean(value)+p.suffix)
            if new.exists() or any(Path(x['dst'])==new for x in self.items if x!=t): return self.info('Nom occupé.')
            t['dst']=str(new)
            self.redraw()
    def apply(self):
        if not self.items or self.settingsPlan()!=self.frozen: return self.info('Calculez un aperçu à jour.')
        action=self.frozen['mode']
        if action=='Simulation': return self.info('Simulation uniquement. Aucun fichier ne sera modifié.')
        required=sum(t['size'] for t in self.items if action=='Copie' or Path(t['src']).stat().st_dev!=Path(t['base']).stat().st_dev)
        if required and shutil.disk_usage(self.items[0]['base']).free<required: return self.info('Espace insuffisant')
        groups=[x for x in self.items if 'ensemble' in x]
        note=(f"\n{len(groups)} dossiers entiers, {sum(len(x['ensemble']['files']) for x in groups)} fichiers liés. Vérifiez le contenu par double-clic." if groups else '')
        if not self.confirm(action+' • '+self.summary.text()+note+'\nEspace nécessaire : '+size(required)+'\nConfirmer les opérations affichées ?'): return
        items=self.items[:]
        self.work(lambda c,ctl:execute(c,items,ctl),self.applied)
    def applied(self,errors):
        self.items=[]
        self.redraw()
        self.clearMarks()
        self.go(10)
        if errors: self.info('\n'.join(errors[:10]))
    def setupCleanup(self):
        v=self.views[8]
        self.cleanRoot=QLineEdit()
        self.cleanRoot.setPlaceholderText('Répertoire à examiner')
        self.cleanRecursive=QCheckBox('Sous-dossiers')
        self.cleanRecursive.setChecked(True)
        def choose():
            path=QFileDialog.getExistingDirectory(self,'Répertoire à examiner')
            if path: self.cleanRoot.setText(path)
        v.addWidget(row(self.cleanRoot,button('Parcourir',choose),self.cleanRecursive,
                        button('Dossiers vides',self.listEmpty),button('Lister les fichiers',self.listCleanup,True)))
        self.cleanFilter=QLineEdit()
        self.cleanFilter.setPlaceholderText('Types ou extensions exacts • Images, tmp, bak, log')
        self.suggestions=QCheckBox('Suggestions uniquement')
        self.suggestions.setToolTip('Fichiers vides, anciens, volumineux, installateurs ou extensions tmp, bak, part')
        v.addWidget(row(self.cleanFilter,self.suggestions,button('Tout décocher',self.clearCleanup)))
        helpText=QLabel('Dépliez un type puis une extension pour examiner les chemins. Les changements de filtre effacent les coches. Les fichiers liés restent protégés.')
        helpText.setWordWrap(True)
        v.addWidget(helpText)
        self.cleanTree=QTreeWidget()
        self.cleanTree.setHeaderLabels(['Type / extension / fichier','Nombre','Volume','Modification','Chemin ou protection'])
        for i,width in enumerate([255,78,95,115]): self.cleanTree.setColumnWidth(i,width)
        self.cleanTree.setUniformRowHeights(True)
        self.cleanTree.setAlternatingRowColors(True)
        v.addWidget(self.cleanTree,1)
        self.cleanCount=QLabel()
        self.cleanCount.setWordWrap(True)
        self.cleanAction=button('Examiner la sélection',self.reviewCleanup,True)
        v.addWidget(row(self.cleanCount,None,button('Quarantaine',lambda:self.go(11)),self.cleanAction))
        self.cleanTree.itemExpanded.connect(self.expandCleanup)
        self.cleanTree.itemChanged.connect(self.cleanupChanged)
        self.cleanRoot.textChanged.connect(self.resetCleanup)
        self.cleanRecursive.toggled.connect(self.resetCleanup)
        self.cleanFilter.textChanged.connect(self.drawCleanup)
        self.suggestions.toggled.connect(self.drawCleanup)
        self.resetCleanup()

    def resetCleanup(self):
        self.cleanRows=[]
        self.cleanProtected=set()
        self.drawCleanup()

    def listEmpty(self):
        raw=self.cleanRoot.text().strip()
        if not raw or not Path(raw).is_absolute(): return self.info('Choisissez un répertoire existant.')
        root=Path(raw)
        recursive=self.cleanRecursive.isChecked()
        def done(result):
            found,errors=result
            if errors: self.info('Accès impossibles • dossiers ignorés\n'+'\n'.join(errors[:10]))
            if not found: return self.info('Aucun dossier vide admissible.')
            chosen=self.chooseEmpty(found)
            if not chosen: return
            self.resetCleanup()
            def finished(failures):
                self.go(10)
                if failures: self.info('Dossiers ignorés\n'+'\n'.join(failures[:10]))
            self.work(lambda c,ctl:remove_empty(c,root,chosen,recursive,ctl),finished)
        self.work(lambda c,ctl:empty_folders(c,root,recursive,ctl),done)

    def chooseEmpty(self,found):
        dlg=QDialog(self)
        dlg.setWindowTitle('Supprimer des dossiers vides')
        dlg.resize(780,480)
        layout=QVBoxLayout(dlg)
        note=QLabel('Le répertoire choisi est conservé. Un parent ne sera supprimé que si tous ses sous-dossiers sont cochés et retirés. Historique permet de recréer les dossiers.')
        note.setWordWrap(True)
        layout.addWidget(note)
        listing=QListWidget()
        layout.addWidget(listing)
        paths=sorted(found,key=lambda p:str(p).casefold())
        for path in paths:
            label='Vide après retrait des enfants' if found[path][1] else 'Vide'
            item=QListWidgetItem(f'{label}  •  {path}',listing)
            item.setToolTip(str(path))
            item.setCheckState(Qt.Unchecked)
        def selectAll(state):
            listing.blockSignals(True)
            for i in range(listing.count()): listing.item(i).setCheckState(state)
            listing.blockSignals(False)
            refresh()
        def refresh():
            count=sum(listing.item(i).checkState()==Qt.Checked for i in range(listing.count()))
            remove.setText(f'Supprimer la sélection ({count})')
            remove.setEnabled(count>0)
        remove=button('Supprimer la sélection',dlg.accept)
        remove.setAutoDefault(False)
        cancel=button('Annuler',dlg.reject)
        cancel.setDefault(True)
        layout.addWidget(row(button('Tout cocher',lambda:selectAll(Qt.Checked)),
            button('Tout décocher',lambda:selectAll(Qt.Unchecked)),None,cancel,remove))
        listing.itemChanged.connect(refresh)
        refresh()
        if dlg.exec_()!=QDialog.Accepted: return {}
        return {p:found[p] for i,p in enumerate(paths) if listing.item(i).checkState()==Qt.Checked}

    def listCleanup(self):
        raw=self.cleanRoot.text().strip()
        if not raw or not Path(raw).is_absolute(): return self.info('Choisissez un répertoire existant.')
        self.resetCleanup()
        rows=[]
        options=dict(inventory=rows,recursive=self.cleanRecursive.isChecked(),types=json.loads(self.types.toPlainText()))
        def done(errors):
            self.cleanRows=rows
            self.cleanProtected=protected_roots(self.c)
            self.drawCleanup()
            if errors: self.info('Éléments ignorés\n'+'\n'.join(errors[:12]))
        self.start(lambda ctl:scan(None,[raw],options,ctl),done)

    def drawCleanup(self):
        terms={x.strip().casefold().lstrip('.') for x in re.split('[,;]',self.cleanFilter.text()) if x.strip()}
        only=self.suggestions.isChecked()
        cutoff=(time.time()-730*86400)*1e9
        tree=self.cleanTree
        tree.blockSignals(True)
        tree.clear()
        self.cleanPages=[]
        groups={}
        total=locked=volume=0
        for r in self.cleanRows:
            ext=r['ext'] or 'Sans extension'
            if terms and ext.casefold() not in terms and r['kind'].casefold() not in terms: continue
            if only and not (r['size']==0 or r['size']>=1073741824 or r['ext'] in ('tmp','bak','part','msi','exe') or r['mtime']<cutoff): continue
            total+=1
            volume+=r['size']
            reason=cleanup_reason(r,self.cleanProtected)
            locked+=bool(reason)
            parent=tree
            for key,label in [((r['kind'],),r['kind']),((r['kind'],ext),'.'+ext if r['ext'] else ext)]:
                if key not in groups:
                    node=QTreeWidgetItem(parent,[label])
                    groups[key]=[node,0,0,0]
                data=groups[key]
                data[1]+=1
                data[2]+=r['size']
                data[3]+=bool(reason)
                parent=data[0]
            if not hasattr(parent,'records'): parent.records=[]
            parent.records.append((r,reason))
        for key,(node,n,_,_) in groups.items():
            if len(key)!=2: continue
            if n<=250:
                self.cleanPages.append(node)
                node.setChildIndicatorPolicy(QTreeWidgetItem.ShowIndicator)
            else:
                for start in range(0,n,250):
                    part=node.records[start:start+250]
                    page=QTreeWidgetItem(node,[f'{start+1}–{start+len(part)}',str(len(part)),size(sum(r['size'] for r,_ in part))])
                    page.records=part
                    page.setChildIndicatorPolicy(QTreeWidgetItem.ShowIndicator)
                    if any(not reason for _,reason in part): page.setCheckState(0,Qt.Unchecked)
                    else: page.setFlags(page.flags() & ~Qt.ItemIsUserCheckable)
                    self.cleanPages.append(page)
                del node.records
        for node,n,b,k in reversed(list(groups.values())):
            node.setText(1,str(n))
            node.setText(2,size(b))
            if k: node.setText(4,f'{k} protégés')
            if n>k:
                node.setFlags(node.flags() | Qt.ItemIsUserCheckable)
                node.setCheckState(0,Qt.Unchecked)
            else: node.setFlags(node.flags() & ~Qt.ItemIsUserCheckable)
        tree.expandToDepth(0)
        tree.blockSignals(False)
        self.cleanTotal=f'{total} fichiers • {size(volume)} • {locked} protégés'
        self.countCleanup()

    def expandCleanup(self,node):
        if node.childCount() or not hasattr(node,'records'): return
        self.cleanTree.blockSignals(True)
        try:
            state=node.checkState(0)
            for r,reason in node.records:
                leaf=QTreeWidgetItem(node,[r['name'],'',size(r['size']),r['date'],reason or r['path']])
                leaf.setToolTip(0,r['path'])
                leaf.setToolTip(4,r['path'])
                if reason: leaf.setFlags(leaf.flags() & ~Qt.ItemIsUserCheckable)
                else: leaf.setCheckState(0,state)
        finally: self.cleanTree.blockSignals(False)

    def cleanupChanged(self,item,column):
        if column!=0: return
        tree=self.cleanTree
        tree.blockSignals(True)
        def eligible_children(node):
            for i in range(node.childCount()):
                child=node.child(i)
                if child.flags() & Qt.ItemIsUserCheckable: yield child
        def apply(node,state):
            for child in eligible_children(node):
                child.setCheckState(0,state)
                apply(child,state)
        try:
            apply(item,item.checkState(0))
            parent=item.parent()
            while parent:
                states={child.checkState(0) for child in eligible_children(parent)}
                parent.setCheckState(0,states.pop() if len(states)==1 else Qt.PartiallyChecked)
                parent=parent.parent()
        finally: tree.blockSignals(False)
        self.countCleanup()

    def clearCleanup(self):
        self.drawCleanup()

    def countCleanup(self):
        chosen=[]
        for page in self.cleanPages:
            state=page.checkState(0)
            if state==Qt.Unchecked: continue
            chosen.extend(r for i,(r,reason) in enumerate(page.records)
                          if not reason and (state==Qt.Checked or page.child(i).checkState(0)==Qt.Checked))
        self.cleanCount.setText(self.cleanTotal+f" • {len(chosen)} cochés ({size(sum(r['size'] for r in chosen))})")
        self.cleanAction.setEnabled(bool(chosen))
        return chosen

    def reviewCleanup(self):
        rows=self.countCleanup()
        if not rows: return
        root=Path(self.cleanRoot.text().strip())
        text=f"{len(rows)} fichiers • {size(sum(r['size'] for r in rows))}\nDéplacement restaurable dans {root/VAULT}. Aucun espace libéré avant la suppression définitive."
        if not self.cleanupDialog(text,[r['path'] for r in rows]): return
        def run(c,ctl):
            return execute(c,cleanup_plan(c,root,rows,ctl),ctl)
        self.resetCleanup()
        self.clearMarks()
        def done(errors):
            self.go(11)
            if errors: self.info('\n'.join(errors[:10]))
        self.work(run,done)

    def cleanupDialog(self,text,paths,permanent=False):
        dlg=QDialog(self)
        dlg.setWindowTitle('Suppression définitive' if permanent else 'Vérifier la sélection')
        dlg.resize(740,420)
        layout=QVBoxLayout(dlg)
        note=QLabel(text)
        note.setTextFormat(Qt.PlainText)
        note.setWordWrap(True)
        layout.addWidget(note)
        listing=QPlainTextEdit()
        listing.setReadOnly(True)
        listing.setPlainText('\n'.join(paths))
        layout.addWidget(listing)
        accept=button('Supprimer définitivement' if permanent else 'Mettre en quarantaine',dlg.accept)
        accept.setAutoDefault(False)
        if permanent:
            verify=QLineEdit()
            verify.setPlaceholderText('Tapez SUPPRIMER pour activer la suppression')
            verify.textChanged.connect(lambda s:accept.setEnabled(s=='SUPPRIMER'))
            accept.setEnabled(False)
            layout.addWidget(verify)
        cancel=button('Annuler',dlg.reject)
        cancel.setDefault(True)
        layout.addWidget(row(None,cancel,accept))
        return dlg.exec_()==QDialog.Accepted

    def purgeCleanup(self):
        rows=[self.events[i] for i in selected(self.logs)]
        if self.nav.currentRow()!=11 or not rows or any(r['action']!=CLEANUP or r['state']!='Réussi' for r in rows):
            return self.info('Sélectionnez uniquement des fichiers issus du Nettoyage.')
        note=f'{len(rows)} fichiers seront supprimés définitivement, sans passer par la corbeille. Aucune restauration possible.'
        if not self.cleanupDialog(note,[r['src']+'  →  '+r['dst'] for r in rows],True): return
        def done(errors):
            self.history()
            if errors: self.info('\n'.join(errors[:10]))
        self.work(lambda c,ctl:purge_cleanup(c,rows,ctl),done)

    def setupHistory(self):
        v=self.views[10]
        self.logs=table(['Date','Action','État','Origine','Destination','Erreur','Session'])
        self.logs.setColumnWidth(0,170)
        v.addWidget(self.logs)
        self.purgeButton=button('Supprimer définitivement la sélection de nettoyage',self.purgeCleanup)
        v.addWidget(self.purgeButton)
        v.addWidget(row(button('Exporter le journal',self.export),button('Vérifier les interruptions',lambda:self.work(recover,self.applied)),None,button('Annuler la session',lambda:self.restore(True)),button('Annuler / Restaurer',self.restore,True)))
    def history(self):
        quarantine=self.nav.currentRow()==11
        self.purgeButton.setVisible(quarantine)
        sql=" WHERE action IN ('Quarantaine','Nettoyage') AND state='Réussi'" if quarantine else ''
        self.events=list(self.c.execute("SELECT * FROM log"+sql+" ORDER BY id DESC"+("" if quarantine else " LIMIT 2000")))
        fill(self.logs,[[r[k] for k in ('at','action','state','src','dst','error','session')] for r in self.events])
    def restore(self,batch=False):
        ids=selected(self.logs)
        if not ids: return self.info('Choisissez une ligne.')
        keys=[self.events[i]['id'] for i in ids]
        if batch: keys=[r[0] for r in self.c.execute("SELECT id FROM log WHERE session=? AND state='Réussi' ORDER BY id DESC",(self.events[ids[0]]['session'],))]
        if not self.confirm(f'Annuler {len(keys)} opération(s) ? Les copies seront supprimées uniquement si leur source est identique. Relancez ensuite l’analyse.'): return
        def run(c,ctl):
            errors=[]
            for key in keys:
                ctl.check()
                try: undo(c,key)
                except Exception as e: errors.append(str(e))
            return errors
        self.work(run,self.applied)
    def setupSettings(self):
        v=self.views[12]
        self.types=QPlainTextEdit(self.prefs.get('types',json.dumps(GROUPS,ensure_ascii=False,indent=2)))
        self.extract=QPlainTextEdit(self.prefs.get('extract',json.dumps(dict(text=True,chars=6000,pages=3,slides=3,rows=30,ocrpages=2,topics=TOPICS),ensure_ascii=False,indent=2)))
        self.interval=QSpinBox()
        self.interval.setRange(0,10080)
        self.interval.setValue(self.prefs.get('interval',0))
        v.addWidget(row('Analyse en arrière-plan toutes les (minutes, 0 = non)',self.interval,None))
        v.addWidget(QLabel('Catégories et extensions   •   JSON'))
        v.addWidget(self.types)
        v.addWidget(QLabel('Extraction et catégories documentaires   •   JSON'))
        v.addWidget(self.extract)
        v.addWidget(row(button('Importer',self.importPrefs),button('Exporter',self.exportPrefs),None,button('Enregistrer',self.save,True)))
        v=self.views[9]
        self.rules=QPlainTextEdit(self.prefs.get('rules','[]'))
        v.addWidget(QLabel('Priorité de haut en bas. La première règle active satisfaite détermine le dossier.'))
        self.field=combo(['ext','name','path','kind','text','size','date'])
        self.op=combo(['contient','=','>'])
        self.value=QLineEdit()
        self.target=QLineEdit('Factures/{annee}')
        v.addWidget(row('Si',self.field,self.op,self.value,'Alors',self.target,button('Ajouter',self.addRule)))
        v.addWidget(self.rules)
        v.addWidget(row('Pour combiner, ajoutez des conditions dans la liste et choisissez ET ou OU.',None,button('Enregistrer',self.save,True)))
    def addRule(self):
        rules=json.loads(self.rules.toPlainText())
        rules.append(dict(active=True,mode='ET',conditions=[[self.field.currentText(),self.op.currentText(),self.value.text()]],target=self.target.text()))
        self.rules.setPlainText(json.dumps(rules,ensure_ascii=False,indent=2))
    def save(self):
        prefs=dict(profile=self.profile.currentIndex(),hybrid=self.hybrid.isChecked(),provider=self.provider.currentText(),port=self.port.value(),
                   model=self.model.currentText(),cutoff=self.cutoff.value(),roots=self.sources(),dark=self.dark.isChecked(),interval=self.interval.value())
        for key in ('rules','types','extract'):
            s=getattr(self,key).toPlainText()
            parsed=json.loads(s)
            if not isinstance(parsed,list if key=='rules' else dict): raise ValueError('Format de configuration invalide • '+key)
            prefs[key]=s
        tmp=self.cfg.with_suffix('.'+uuid.uuid4().hex+'.tmp')
        with tmp.open('x',encoding='utf8') as f: json.dump(prefs,f,ensure_ascii=False)
        tmp.replace(self.cfg)
        self.status.setText('Préférences enregistrées')
    def exportPrefs(self):
        self.save()
        p,_=QFileDialog.getSaveFileName(self,'Profil','','JSON (*.json)')
        if p:
            with open(p,'xb') as f: f.write(self.cfg.read_bytes())
    def importPrefs(self):
        p,_=QFileDialog.getOpenFileName(self,'Profil','','JSON (*.json)')
        if p:
            data=json.loads(Path(p).read_text('utf8'))
            for k in ('rules','types','extract'): getattr(self,k).setPlainText(data[k])
            self.dark.setChecked(data['dark'])
            self.interval.setValue(0)
            self.roots.clear()
            for root in data['roots']: self.addRoot(root)

    def setupAI(self):
        v=self.views[7]
        self.aiResults={}
        self.aiOffset=0
        self.aiPaths=[]
        self.provider=combo(list(SERVERS))
        self.port=QSpinBox()
        self.port.setRange(1,65535)
        self.port.setValue(11434)
        self.model=combo(PRESETS)
        self.model.setEditable(True)
        self.model.setMinimumWidth(180)
        self.provider.currentTextChanged.connect(self.changeServer)
        v.addWidget(row('Sur ce PC',self.provider,'Port',self.port,self.model,button('Actualiser',self.listModels),button('Démarrer Ollama',self.startOllama)))
        self.installAI=button('Installer le modèle sélectionné',self.pullAI)
        self.modelNote=QLabel()
        self.model.currentTextChanged.connect(self.updateModelNote)
        self.updateModelNote()
        v.addWidget(row(self.modelNote,None,self.installAI))
        self.addText=QCheckBox('Inclure un extrait du contenu')
        self.addText.toggled.connect(self.aiPreview)
        self.cutoff=QSpinBox()
        self.cutoff.setRange(0,100)
        self.cutoff.setValue(80)
        self.cutoff.setSuffix(' %')
        self.cutoff.valueChanged.connect(self.drawAI)
        v.addWidget(row('Nom et métadonnées',self.addText,None,'Seuil de confiance',self.cutoff))
        self.prompt=QPlainTextEdit(PROMPT)
        self.prompt.setMaximumHeight(90)
        self.prompt.hide()
        self.advanced=QCheckBox('Modifier la consigne')
        self.advanced.toggled.connect(self.prompt.setVisible)
        self.aiCount=QLabel()
        v.addWidget(row(self.aiCount,button('‹',lambda:self.aiPage(-200)),button('›',lambda:self.aiPage(200)),None,self.advanced,button('Analyser localement',self.runAI,True)))
        v.addWidget(self.prompt)
        self.aiTable=table(['Fichier','Catégorie proposée','Confiance','Nom suggéré','Année et source','Indices'])
        for col,width in enumerate([175,145,95,160,140,225]): self.aiTable.setColumnWidth(col,width)
        self.aiTable.itemSelectionChanged.connect(self.aiPreview)
        self.aiDetails=QPlainTextEdit()
        self.aiDetails.setReadOnly(True)
        self.aiDetails.setMaximumHeight(130)
        v.addWidget(self.aiTable,1)
        v.addWidget(QLabel('Données du fichier fournies au modèle local • sans chemin complet'))
        v.addWidget(self.aiDetails)
        self.renameAI=QCheckBox('Utiliser les noms suggérés')
        v.addWidget(row(button('← Explorateur',lambda:self.go(2)),self.renameAI,None,button('Simuler le classement',self.useResults,True)))
        self.aiPlan={}
        for signal in (self.model.currentTextChanged,self.provider.currentTextChanged,self.port.valueChanged,
                       self.prompt.textChanged,self.addText.toggled):
            signal.connect(self.invalidateAI)

        self.provider.setCurrentText(self.prefs.get('provider','Ollama'))
        self.port.setValue(self.prefs.get('port',self.port.value()))
        self.model.setCurrentText(self.prefs.get('model',self.model.currentText()))
        self.cutoff.setValue(self.prefs.get('cutoff',80))
        def updateScan(*args):
            self.scanModel.setText(f"{self.provider.currentText()} • {self.model.currentText()} • {self.cutoff.value()} %")
        for signal in (self.model.currentTextChanged,self.provider.currentTextChanged,self.cutoff.valueChanged):
            signal.connect(updateScan)
        updateScan()

    def invalidateAI(self):
        if self.aiResults:
            self.aiResults={}
            self.drawAI()

    def updateModelNote(self):
        name=self.model.currentText()
        ollama=self.provider.currentText()=='Ollama'
        self.installAI.setVisible(ollama and name in PRESETS)
        self.modelNote.setText({'ministral-3:8b':'Ministral 3 (8B) • environ 6 Go','qwen2.5:7b':'Qwen 2.5 (7B) • environ 4,7 Go'}.get(name,'Modèle local') if ollama else 'Chargez le modèle dans LM Studio.')

    def pullAI(self):
        cfg=self.aiConfig()
        if not self.confirm(f"Télécharger {cfg['model']} via Ollama depuis son registre ? Seul le modèle est demandé, sans données de fichiers. Une connexion Internet est nécessaire."): return
        def done(available):
            self.showModels(available)
            self.status.setText('Modèle disponible sur ce PC • '+cfg['model'])
        self.start(lambda ctl:install_model(cfg,ctl),done)

    def changeServer(self,s):
        self.port.setValue(11434 if s=='Ollama' else 1234)
        self.model.clear()
        if s=='Ollama': self.model.addItems(PRESETS)

    def aiConfig(self):
        return dict(provider=self.provider.currentText(),port=self.port.value(),model=self.model.currentText().strip(),
                    prompt=self.prompt.toPlainText(),categories=CATEGORIES,text=self.addText.isChecked())

    def startOllama(self):
        import subprocess
        exe=Path.home()/'AppData'/'Local'/'Programs'/'Ollama'/'ollama.exe'
        if not exe.is_file():
            return self.info('Ouvrez Ollama depuis le menu Démarrer, puis cliquez sur Actualiser.')
        self.provider.setCurrentText('Ollama')
        cfg=self.aiConfig()
        def launch(ctl):
            try: return models(cfg)
            except ConnectionError: pass
            env=dict(os.environ,OLLAMA_HOST='127.0.0.1:'+str(cfg['port']),OLLAMA_NO_CLOUD='1')
            proc=subprocess.Popen([str(exe),'serve'],cwd=exe.parent,env=env,creationflags=subprocess.CREATE_NO_WINDOW,
                stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            for _ in range(40):
                ctl.check()
                time.sleep(.5)
                try: return models(cfg)
                except ConnectionError:
                    if proc.poll() is not None: break
            raise ValueError('Impossible de joindre Ollama. Vérifiez le port et cliquez sur Actualiser.')
        self.start(launch,self.showModels)

    def showModels(self,available):
        old=self.model.currentText()
        choices=list(available)
        if self.provider.currentText()=='Ollama':
            choices.extend(name for name in PRESETS if name not in available)
        self.model.clear()
        self.model.addItems(choices)
        if old in choices: self.model.setCurrentText(old)
        self.status.setText('Modèles installés • '+(', '.join(available) or 'aucun'))

    def listModels(self):
        cfg=self.aiConfig()
        self.start(lambda ctl:models(cfg),self.showModels)

    def prepareAI(self):
        self.marked={self.results[i]['path'] for i in selected(self.files)}
        self.go(7)

    def aiPage(self,step):
        self.aiOffset=max(0,min(self.aiOffset+step,max(0,(len(self.aiPaths)-1)//200*200)))
        self.drawAI()

    def loadAI(self):
        self.aiOffset=0
        self.aiPaths=sorted(self.marked)
        if not self.aiPaths:
            self.aiPaths=[r[0] for r in self.c.execute("SELECT path FROM files WHERE links=1 ORDER BY path")]
        self.drawAI()

    def aiPreview(self):
        ids=selected(self.aiTable)
        self.aiDetails.clear()
        if not ids or ids[0]>=len(self.aiPaths): return
        path=self.aiPaths[self.aiOffset+ids[0]]
        r=self.c.execute('SELECT * FROM files WHERE path=?',(path,)).fetchone()
        if r and (group:=group_of(r)):
            self.aiDetails.setPlainText('Pas de requête IA individuelle. Dossier lié • '+group['dossier']+'\n'+group['indice'])
            return
        if r: self.aiDetails.setPlainText(json.dumps(json.loads(evidence(r,self.addText.isChecked())),ensure_ascii=False,indent=2))

    def eligible(self,p):
        item=self.aiResults.get(p)
        return bool(item and (item.get('ensemble') or item['categorie']!='À vérifier' and item['confiance']*100>=self.cutoff.value()))

    def drawAI(self):
        data=[]
        if not hasattr(self,'aiTable'): return
        self.aiTable.blockSignals(True)
        visible=self.aiPaths[self.aiOffset:self.aiOffset+200]
        for p in visible:
            item=self.aiResults.get(p)
            if not item: data.append((Path(p).name,'En attente','','','',''))
            else:
                if item.get('ensemble'):
                    data.append((Path(p).name,item['categorie'],'Dossier lié','Conservé','—',item['indices']))
                    continue
                category=item['categorie'] if self.eligible(p) else 'À vérifier • '+item['categorie']
                data.append((Path(p).name,category,f"{item['confiance']:.0%}",item['nom_propose'],f"{item.get('annee','')} {item.get('source','')}",item['indices']))
        fill(self.aiTable,data)
        for i,p in enumerate(visible): self.aiTable.item(i,0).setToolTip(p)
        self.aiTable.blockSignals(False)
        scope='sélection' if self.marked else 'inventaire'
        self.aiCount.setText(f'{scope.capitalize()} • {self.aiOffset+int(bool(data))}–{self.aiOffset+len(data)}/{len(self.aiPaths)} • {sum(self.eligible(p) for p in self.aiPaths)} retenus')
        if data: self.aiTable.selectRow(0)
        else: self.aiDetails.clear()

    def runAI(self):
        if not self.aiPaths: return self.info('Lancez une analyse de dossiers au préalable.')
        cfg=self.aiConfig()
        if not cfg['model']: return self.info('Choisissez un modèle installé.')
        fields='noms et métadonnées' + (' et extraits' if cfg['text'] else '')
        if not self.confirm(f"Analyser {len(self.aiPaths)} fichiers avec {cfg['model']} sur {endpoint(cfg)} ?\nDonnées : {fields}.\nLes dossiers liés gardent leur structure, sans analyse IA individuelle. Aucun déplacement."): return
        paths=self.aiPaths[:]
        self.aiResults={}
        self.drawAI()
        def done(results):
            self.aiResults=results
            self.drawAI()
        self.work(lambda c,ctl:batch(c,ctl,cfg,paths),done)

    def useResults(self):
        usable={p:self.aiResults[p] for p in self.aiPaths if self.eligible(p)}
        if not usable: return self.info('Aucune proposition au-dessus du seuil. Analysez les fichiers ou vérifiez les résultats.')
        self.aiPlan=usable
        self.marked=set(usable)
        self.go(3)
        self.tree.setEditText('{categorie_ia}/{annee_ia}')
        self.naming.setEditText('{nom_ia}' if self.renameAI.isChecked() else '{nom_original}')
        self.keep.setChecked(False)
        self.lower.setChecked(False)
        self.accents.setChecked(False)
        self.length.setValue(180)
        for field in [self.prefix,self.suffix,self.find,self.replace,self.spaces]: field.clear()
        self.summary.setText(f'{len(usable)} fichiers • choisissez la destination puis calculez l’aperçu.')



def main():
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    app=QApplication(sys.argv)
    app.setStyle('Fusion')
    translator=QTranslator()
    translator.load('qtbase_fr',QLibraryInfo.location(QLibraryInfo.TranslationsPath))
    app.installTranslator(translator)
    home=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'SmartSorter'/'data'
    if '--portable' in sys.argv: home=Path(__file__).resolve().parent/'.smartsorter'
    if '--smoke' in sys.argv:
        import tempfile
        tmp=tempfile.TemporaryDirectory()
        home=Path(tmp.name)
    win=Window(home)
    if '--smoke' not in sys.argv: sys.excepthook=lambda typ,value,tb:win.info(str(value))
    win.show()
    if '--smoke' in sys.argv:
        for i in range(len(NAV)): win.go(i)
        QTimer.singleShot(200,win.close)
    code=app.exec_()
    sys.excepthook=sys.__excepthook__
    return code

if __name__=='__main__': sys.exit(main())
