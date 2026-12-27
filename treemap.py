from PyQt5.QtCore import Qt, QRect, pyqtSignal
from PyQt5.QtGui import QPainter,QColor
from PyQt5.QtWidgets import QWidget,QToolTip

class Treemap(QWidget):
    jump=pyqtSignal(int)
    colors=['#14675f','#225178','#72519d','#a04840','#216890','#7e5b26','#3f5873']
    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self.setMinimumHeight(155)
        self.data=[]
        self.boxes=[]
    def setData(self,data):
        self.data=data
        self.update()
    def paintEvent(self,event):
        painter=QPainter(self)
        self.boxes=[]
        def draw(items,rect):
            if not items or rect.width()<2 or rect.height()<2: return
            if len(items)==1:
                idx,n=items[0]
                rect=rect.adjusted(1,1,-1,-1)
                painter.fillRect(rect,QColor(self.colors[idx%len(self.colors)]))
                painter.setPen(Qt.white)
                if rect.width()>55 and rect.height()>25:
                    text=painter.fontMetrics().elidedText(str(self.data[idx][0]),Qt.ElideMiddle,rect.width()-14)
                    painter.drawText(rect,Qt.AlignCenter,text)
                self.boxes.append((idx,rect))
                return
            total=sum(v for _,v in items)
            acc=0
            for cut,(_,v) in enumerate(items[:-1],1):
                acc+=v
                if acc>=total/2: break
            a,b=QRect(rect),QRect(rect)
            if rect.width()>=rect.height():
                a.setWidth(round(rect.width()*acc/total))
                b.setLeft(a.right()+1)
            else:
                a.setHeight(round(rect.height()*acc/total))
                b.setTop(a.bottom()+1)
            draw(items[:cut],a)
            draw(items[cut:],b)
        try:
            draw([(i,r[2]) for i,r in enumerate(self.data) if r[2]],self.rect())
        finally:
            painter.end()
            del draw
    def mouseMoveEvent(self,e):
        for i,box in self.boxes:
            if box.contains(e.pos()):
                key,count,value=self.data[i]
                QToolTip.showText(e.globalPos(),f'{key} • {count} fichiers • {value:,} octets',self)
                break
    def mousePressEvent(self,e):
        for i,box in self.boxes:
            if box.contains(e.pos()):
                self.jump.emit(i)
                break
