"""Form operasional unit HP: Purchase Order, opname, klaim garansi, laba per unit."""
from PyQt5.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QTabWidget,QWidget,QFormLayout,
    QLineEdit,QComboBox,QSpinBox,QDoubleSpinBox,QTextEdit,QPushButton,QTableWidget,
    QTableWidgetItem,QMessageBox,QInputDialog,QLabel)
from PyQt5.QtCore import Qt
from src.database import db
from src import session
from src import phone_store_service as svc

class PhoneOperationsDialog(QDialog):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setWindowTitle('Operasional Unit HP - BGAP POS v6.6')
        self.resize(1050,680)
        root=QVBoxLayout(self); self.tabs=QTabWidget(); root.addWidget(self.tabs)
        self._build_po(); self._build_opname(); self._build_claim(); self._build_profit()
        close=QPushButton('Tutup'); close.clicked.connect(self.accept); root.addWidget(close)

    def _run(self,fn,refresh=None):
        try:
            result=fn()
            if refresh: refresh()
            return result
        except Exception as exc:
            QMessageBox.warning(self,'Operasional HP',str(exc)); return None

    def _build_po(self):
        w=QWidget(); lay=QVBoxLayout(w); form=QFormLayout()
        self.po_no=QLineEdit('PO-'+__import__('datetime').datetime.now().strftime('%Y%m%d-%H%M%S'))
        self.po_supplier=QComboBox()
        for x in db.fetchall('SELECT id,nama FROM supplier ORDER BY nama'):
            self.po_supplier.addItem(x['nama'],x['id'])
        self.po_barang=QComboBox()
        for x in db.fetchall('SELECT id,kode,nama FROM barang ORDER BY nama'):
            self.po_barang.addItem('%s - %s'%(x['kode'],x['nama']),x['id'])
        self.po_qty=QSpinBox(); self.po_qty.setRange(1,100000); self.po_qty.setValue(1)
        self.po_harga=QDoubleSpinBox(); self.po_harga.setMaximum(999999999); self.po_harga.setDecimals(2)
        self.po_note=QLineEdit()
        form.addRow('Nomor PO',self.po_no); form.addRow('Supplier',self.po_supplier); form.addRow('Barang',self.po_barang)
        form.addRow('Qty',self.po_qty); form.addRow('Harga satuan',self.po_harga); form.addRow('Catatan',self.po_note)
        lay.addLayout(form)
        row=QHBoxLayout(); b=QPushButton('Buat PO Draft'); b.clicked.connect(self._create_po); row.addWidget(b)
        a=QPushButton('Setujui PO terpilih'); a.clicked.connect(self._approve_po); row.addWidget(a)
        rec=QPushButton('Terima PO terpilih'); rec.clicked.connect(self._receive_po); row.addWidget(rec)
        r=QPushButton('Muat ulang'); r.clicked.connect(self._load_po); row.addWidget(r); lay.addLayout(row)
        self.po_table=QTableWidget(0,6); self.po_table.setHorizontalHeaderLabels(['ID','Nomor PO','Supplier','Status','Subtotal','Tanggal']); self.po_table.setColumnHidden(0,True); self.po_table.horizontalHeader().setStretchLastSection(True); lay.addWidget(self.po_table)
        self.tabs.addTab(w,'Purchase Order'); self._load_po()

    def _create_po(self):
        if self.po_supplier.currentData() is None or self.po_barang.currentData() is None:
            QMessageBox.warning(self,'PO','Data supplier dan barang harus tersedia.'); return
        def go():
            return svc.create_purchase_order(self.po_no.text().strip(),int(self.po_supplier.currentData()),
                [{'barang_id':int(self.po_barang.currentData()),'qty':self.po_qty.value(),'harga':self.po_harga.value()}],
                self.po_note.text(),operator=session.get_username())
        if self._run(go,self._load_po) is not None: QMessageBox.information(self,'PO','Purchase Order draft berhasil dibuat.')

    def _load_po(self):
        rows=db.fetchall('''SELECT p.id,p.no_po,s.nama AS supplier,p.status,p.subtotal,p.tanggal FROM purchase_order p JOIN supplier s ON s.id=p.supplier_id ORDER BY p.id DESC LIMIT 300''')
        self.po_table.setRowCount(len(rows))
        for r,row in enumerate(rows):
            for c,key in enumerate(['id','no_po','supplier','status','subtotal','tanggal']): self.po_table.setItem(r,c,QTableWidgetItem(str(row.get(key,''))))

    def _approve_po(self):
        row=self.po_table.currentRow()
        if row<0: return
        poid=int(self.po_table.item(row,0).text())
        if self._run(lambda:svc.set_purchase_order_status(poid,'approved',operator=session.get_username()),self._load_po):
            QMessageBox.information(self,'PO','PO disetujui. Penerimaan unit/IMEI bertahap dapat dilakukan melalui proses penerimaan berikutnya.')

    def _receive_po(self):
        poid=self._selected_id(self.po_table)
        if not poid: return
        po=db.fetchone('SELECT status FROM purchase_order WHERE id=%s',(poid,))
        if not po or po['status']!='approved':
            QMessageBox.warning(self,'PO','PO harus berstatus approved.'); return
        details=db.fetchall('''SELECT d.id,d.qty,d.diterima,d.harga,b.nama,b.is_serial FROM purchase_order_detail d JOIN barang b ON b.id=d.barang_id WHERE d.po_id=%s AND d.diterima<d.qty''',(poid,))
        if not details: QMessageBox.information(self,'PO','Tidak ada sisa barang yang perlu diterima.'); return
        labels=['%s | sisa %s | %s'%(x['nama'],int(x['qty'])-int(x['diterima']),('Serial/IMEI' if x.get('is_serial')=='Y' else 'Non-serial')) for x in details]
        label,ok=QInputDialog.getItem(self,'Penerimaan PO','Pilih detail barang',labels,0,False)
        if not ok:return
        detail=details[labels.index(label)]; remain=int(detail['qty'])-int(detail['diterima'])
        if detail.get('is_serial')=='Y':
            units=[]
            for idx in range(remain):
                imei,ok=QInputDialog.getText(self,'IMEI unit %d'%(idx+1),'Masukkan IMEI 1:')
                if not ok:return
                imei2,_=QInputDialog.getText(self,'IMEI 2','Masukkan IMEI 2 (boleh kosong):')
                serial,_=QInputDialog.getText(self,'Serial Number','Masukkan Serial Number (boleh kosong):')
                units.append({'imei':imei.strip(),'imei2':imei2.strip() or None,'serial_number':serial.strip() or None})
            payload=[{'detail_id':detail['id'],'qty':len(units),'units':units}]
        else:
            qty,ok=QInputDialog.getInt(self,'Jumlah diterima','Qty diterima:',remain,1,remain)
            if not ok:return
            payload=[{'detail_id':detail['id'],'qty':qty}]
        result=self._run(lambda:svc.receive_purchase_order(poid,payload,operator=session.get_username()),self._load_po)
        if result: QMessageBox.information(self,'PO','Penerimaan berhasil. Status PO: '+str(result))

    def _build_opname(self):
        w=QWidget(); lay=QVBoxLayout(w); form=QFormLayout()
        self.op_no=QLineEdit('OP-'+__import__('datetime').datetime.now().strftime('%Y%m%d-%H%M%S'))
        self.op_note=QLineEdit(); form.addRow('Nomor opname',self.op_no); form.addRow('Catatan',self.op_note); lay.addLayout(form)
        row=QHBoxLayout(); b=QPushButton('Mulai sesi'); b.clicked.connect(self._start_op); row.addWidget(b)
        c=QPushButton('Tambah hitung barang'); c.clicked.connect(self._add_count); row.addWidget(c)
        d=QPushButton('Tutup & sesuaikan stok'); d.clicked.connect(self._close_op); row.addWidget(d); lay.addLayout(row)
        self.op_table=QTableWidget(0,5); self.op_table.setHorizontalHeaderLabels(['ID','Nomor','Status','Catatan','Tanggal']); self.op_table.setColumnHidden(0,True); lay.addWidget(self.op_table)
        self.tabs.addTab(w,'Stock Opname'); self._load_op()

    def _load_op(self):
        rows=db.fetchall('SELECT id,no_opname,status,catatan,tanggal FROM stock_opname ORDER BY id DESC LIMIT 200')
        self.op_table.setRowCount(len(rows))
        for r,row in enumerate(rows):
            for c,k in enumerate(['id','no_opname','status','catatan','tanggal']): self.op_table.setItem(r,c,QTableWidgetItem(str(row.get(k,''))))

    def _selected_id(self,table):
        r=table.currentRow()
        return int(table.item(r,0).text()) if r>=0 and table.item(r,0) else None

    def _start_op(self):
        result=self._run(lambda:svc.start_stock_opname(self.op_no.text().strip(),self.op_note.text(),operator=session.get_username()),self._load_op)
        if result: QMessageBox.information(self,'Opname','Sesi opname dibuat. Pilih sesi tersebut sebelum menambah hitungan.')

    def _add_count(self):
        oid=self._selected_id(self.op_table)
        if not oid: QMessageBox.warning(self,'Opname','Pilih sesi opname.'); return
        items=db.fetchall('SELECT id,kode,nama,stok FROM barang ORDER BY nama')
        if not items: return
        labels=['%s | %s | stok sistem %s'%(x['kode'],x['nama'],x['stok']) for x in items]
        label,ok=QInputDialog.getItem(self,'Pilih barang','Barang',labels,0,False)
        if not ok:return
        item=items[labels.index(label)]
        qty,ok=QInputDialog.getInt(self,'Stok fisik','Masukkan jumlah fisik:',int(item['stok'] or 0),0,1000000)
        if not ok:return
        imei=''
        if QMessageBox.question(self,'Identitas unit','Apakah hitungan ini berdasarkan IMEI?')==QMessageBox.Yes:
            imei,ok=QInputDialog.getText(self,'IMEI','Masukkan IMEI (opsional untuk barang non-serial):')
            if not ok:return
        self._run(lambda:svc.add_stock_opname_count(oid,item['id'],qty,imei or None),self._load_op)

    def _close_op(self):
        oid=self._selected_id(self.op_table)
        if not oid:return
        if QMessageBox.question(self,'Konfirmasi','Menutup opname akan mengubah stok sistem sesuai hitungan. Lanjutkan?')!=QMessageBox.Yes:return
        if self._run(lambda:svc.close_stock_opname(oid,operator=session.get_username()),self._load_op): QMessageBox.information(self,'Opname','Stock opname ditutup dan penyesuaian stok diterapkan.')

    def _build_claim(self):
        w=QWidget(); lay=QVBoxLayout(w); form=QFormLayout()
        self.claim_no=QLineEdit('KLM-'+__import__('datetime').datetime.now().strftime('%Y%m%d-%H%M%S'))
        self.claim_imei=QLineEdit(); self.claim_imei.setPlaceholderText('IMEI 1')
        self.claim_type=QComboBox(); self.claim_type.addItems(['toko','distributor','produsen'])
        self.claim_issue=QTextEdit(); self.claim_issue.setMaximumHeight(75)
        form.addRow('Nomor klaim',self.claim_no); form.addRow('IMEI',self.claim_imei); form.addRow('Jenis garansi',self.claim_type); form.addRow('Keluhan',self.claim_issue); lay.addLayout(form)
        row=QHBoxLayout(); b=QPushButton('Buat klaim'); b.clicked.connect(self._create_claim); row.addWidget(b)
        u=QPushButton('Perbarui status klaim terpilih'); u.clicked.connect(self._update_claim); row.addWidget(u); lay.addLayout(row)
        self.claim_table=QTableWidget(0,6); self.claim_table.setHorizontalHeaderLabels(['ID','Nomor','IMEI','Status','Keluhan','Tanggal']); self.claim_table.setColumnHidden(0,True); self.claim_table.horizontalHeader().setStretchLastSection(True); lay.addWidget(self.claim_table)
        self.tabs.addTab(w,'Klaim Garansi'); self._load_claims()

    def _load_claims(self):
        rows=db.fetchall('''SELECT c.id,c.no_klaim,i.imei,c.status,c.keluhan,c.tanggal FROM warranty_claim c JOIN imei i ON i.id=c.imei_id ORDER BY c.id DESC LIMIT 300''')
        self.claim_table.setRowCount(len(rows))
        for r,row in enumerate(rows):
            for c,k in enumerate(['id','no_klaim','imei','status','keluhan','tanggal']): self.claim_table.setItem(r,c,QTableWidgetItem(str(row.get(k,''))))

    def _create_claim(self):
        def go(): return svc.create_warranty_claim(self.claim_no.text().strip(),self.claim_imei.text().strip(),self.claim_issue.toPlainText().strip(),self.claim_type.currentText(),operator=session.get_username())
        if self._run(go,self._load_claims): QMessageBox.information(self,'Garansi','Klaim berhasil dibuat.')

    def _update_claim(self):
        cid=self._selected_id(self.claim_table)
        if not cid:return
        statuses=['diajukan','dikirim_supplier','diproses','selesai_diperbaiki','ditukar','ditolak','ditutup']
        status,ok=QInputDialog.getItem(self,'Status klaim','Pilih status',statuses,0,False)
        if not ok:return
        result=self._run(lambda:svc.update_warranty_claim(cid,status,operator=session.get_username()),self._load_claims)
        if result: QMessageBox.information(self,'Garansi','Status klaim diperbarui.')

    def _build_profit(self):
        w=QWidget(); lay=QVBoxLayout(w); b=QPushButton('Muat laporan keuntungan per unit'); b.clicked.connect(self._load_profit); lay.addWidget(b)
        self.profit_summary=QLabel('Laporan berdasarkan unit terjual dan modal unit tersimpan.'); lay.addWidget(self.profit_summary)
        self.profit_table=QTableWidget(0,8); self.profit_table.setHorizontalHeaderLabels(['IMEI','Barang','Tanggal jual','Modal','Harga jual','Laba','Faktur','Operator']); self.profit_table.horizontalHeader().setStretchLastSection(True); lay.addWidget(self.profit_table)
        self.tabs.addTab(w,'Laba per Unit'); self._load_profit()

    def _load_profit(self):
        data=svc.profit_per_phone()
        rows=data['rows']; self.profit_table.setRowCount(len(rows))
        for r,row in enumerate(rows):
            vals=[row.get('imei'),row.get('nama'),row.get('tgl_jual'),row.get('modal'),row.get('harga_jual'),row.get('laba'),row.get('no_faktur'),row.get('operator')]
            for c,v in enumerate(vals): self.profit_table.setItem(r,c,QTableWidgetItem(str(v or '')))
        self.profit_summary.setText('Unit: %d | Total modal: Rp %,.0f | Penjualan: Rp %,.0f | Laba: Rp %,.0f'%(len(rows),data['total_modal'],data['total_penjualan'],data['total_laba']))
