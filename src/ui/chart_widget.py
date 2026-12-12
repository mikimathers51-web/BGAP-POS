from PyQt5.QtWidgets import QWidget
from PyQt5.QtGui import QPainter, QPen, QColor, QFont
from PyQt5.QtCore import Qt, QRectF

class SalesChart(QWidget):
    """Grafik batang sederhana tanpa dependensi QtCharts."""
    def __init__(self, parent=None):
        super().__init__(parent); self.values=[]; self.setMinimumHeight(210)
    def set_values(self, values): self.values=list(values or []); self.update()
    def paintEvent(self, event):
        p=QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor('#ffffff')); w=self.width(); h=self.height()
        p.setPen(QPen(QColor('#dfe6e9'),1)); p.drawLine(48,h-35,w-15,h-35)
        if not self.values:
            p.setPen(QColor('#636e72')); p.drawText(self.rect(),Qt.AlignCenter,'Belum ada data penjualan 7 hari terakhir'); return
        maxv=max([v[1] for v in self.values]+[1]); n=len(self.values); slot=(w-75)/max(n,1); bw=max(12,slot*.55)
        for i,(label,val) in enumerate(self.values):
            x=55+i*slot+(slot-bw)/2; bh=(h-75)*val/maxv
            p.setPen(Qt.NoPen); p.setBrush(QColor('#2980b9')); p.drawRoundedRect(QRectF(x,h-36-bh,bw,bh),3,3)
            p.setPen(QColor('#2d3436')); p.setFont(QFont('Arial',8)); p.drawText(QRectF(x-8,h-29,bw+16,22),Qt.AlignHCenter|Qt.AlignTop,label)
            p.drawText(QRectF(x-16,h-54-bh,bw+32,18),Qt.AlignCenter,('{:.1f}jt'.format(val/1e6) if val>=1e6 else '{:.0f}rb'.format(val/1e3)))
