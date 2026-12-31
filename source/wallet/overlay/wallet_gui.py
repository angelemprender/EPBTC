#!/usr/bin/env python3
"""EPBTC native desktop rehearsal wallet (Tk, no server, no telemetry)."""
import argparse, json, os, pathlib, queue, threading
import wallet_store as R
import recovery_text as T
import wallet_i18n as L
from wallet_i18n import tr
try:
    import tkinter as tk
    from tkinter import ttk, messagebox, filedialog, simpledialog
except ImportError:
    raise SystemExit("Falta Tkinter. Instala python3-tk desde el gestor de paquetes de Linux Mint.")
import epbtc_sdk as S
import wallet_model as M

def info_box(title,msg,**kw):return messagebox.showinfo(tr(title),tr(msg),**kw)
def error_box(title,msg,**kw):return messagebox.showerror(tr(title),tr(msg),**kw)
def yesno_box(title,msg,**kw):return messagebox.askyesno(tr(title),tr(msg),**kw)
class PasswordDialog(simpledialog._QueryString):
    def buttonbox(self):
        box=tk.Frame(self)
        tk.Button(box,text=tr('Aceptar'),width=10,command=self.ok,default='active').pack(side='left',padx=5,pady=5)
        tk.Button(box,text=tr('Cancelar'),width=10,command=self.cancel).pack(side='left',padx=5,pady=5)
        self.bind('<Return>',self.ok);self.bind('<Escape>',self.cancel);box.pack()
def ask_string(title,msg,**kw):return PasswordDialog(tr(title),tr(msg),**kw).result
def dialog_kwargs(kw):
    if 'title' in kw:kw['title']=tr(kw['title'])
    if 'filetypes' in kw:kw['filetypes']=[(tr(a),b) for a,b in kw['filetypes']]
    return kw
def ask_directory(**kw):return filedialog.askdirectory(**dialog_kwargs(kw))
def ask_open(**kw):return filedialog.askopenfilename(**dialog_kwargs(kw))
def ask_save(**kw):return filedialog.asksaveasfilename(**dialog_kwargs(kw))
def safe_error(e):
    msg=str(e)
    return tr(msg) if msg in L.EN else tr('Operación no completada. Revisa el nodo, la ruta o la autorización.')
DARK={'bg':'#0B1728','panel':'#14263C','line':'#304157','gold':'#D4AF37','accent':'#22D3C5','text':'#F1F5F9','muted':'#94A3B8','input':'#0F1E31','error':'#FCA5A5','goldink':'#0B1728'}
LIGHT={'bg':'#F1F5F9','panel':'#FFFFFF','line':'#CBD5E1','gold':'#8C6819','accent':'#087E75','text':'#14263C','muted':'#52647A','input':'#F8FAFC','error':'#B42318','goldink':'#FFFFFF'}
FONT='DejaVu Sans'
class App:
    def __init__(self,root,model=None):
        self.root=root;self.model=model if model is not None else M.WalletModel()
        self.lang=self.model.store.language() or L.detect();L.set_lang(self.lang)
        self.set_tk_lang()
        self.theme='dark';self.c=DARK;self.page='Resumen';self.busy=False
        self.messages=queue.Queue();self.buttons=[];self.balance=None;self.history=None;self.notice='Billetera lista.';self.outgoing=None
        self.root.title('EPBTC Wallet');self.root.geometry('1100x760');self.root.minsize(1050,720);self.root.protocol('WM_DELETE_WINDOW',self.close)
        self._poll_id=self.root.after(80,self.poll);self.render()
    def set_tk_lang(self):
        try:self.root.tk.call('::msgcat::mclocale',self.lang)
        except tk.TclError:pass
    def close(self):
        if self.busy:
            info_box('EPBTC','Espera a que termine la operación actual.',parent=self.root);return
        self.model.clear_draft();self.root.after_cancel(self._poll_id);self.root.destroy()
    def frame(self,parent,bg=None,**kw):return tk.Frame(parent,bg=bg or self.c['bg'],**kw)
    def label(self,parent,text='',size=11,weight='normal',color=None,bg=None,**kw):
        return tk.Label(parent,text=tr(text),fg=color or self.c['text'],bg=bg or self.c['bg'],font=(FONT,size,weight),anchor='w',justify='left',**kw)
    def button(self,parent,text,command,primary=False,quiet=False):
        bg=self.c['gold'] if primary else self.c['panel'] if not quiet else self.c['bg']
        fg=self.c['goldink'] if primary else self.c['text']
        btn=tk.Button(parent,text=tr(text),command=command,bg=bg,fg=fg,activebackground=self.c['accent'],activeforeground=self.c['goldink'],disabledforeground=self.c['muted'],font=(FONT,10,'bold'),relief='flat',bd=0,padx=15,pady=10,cursor='hand2',anchor='center',highlightthickness=0)
        self.buttons.append(btn)
        if self.busy:btn.configure(state='disabled')
        return btn
    def card(self,parent,pad=18):
        shell=tk.Frame(parent,bg=self.c['line'],padx=1,pady=1)
        inner=self.frame(shell,self.c['panel'],padx=pad,pady=pad);inner.pack(fill='both',expand=True)
        return shell,inner
    def line(self,parent,bg=None):self.frame(parent,bg or self.c['line'],height=1).pack(fill='x',pady=11)
    def entry(self,parent,initial='',secret=False):
        e=tk.Entry(parent,bg=self.c['input'],fg=self.c['text'],insertbackground=self.c['text'],font=(FONT,11),relief='flat',highlightbackground=self.c['line'],highlightcolor=self.c['accent'],highlightthickness=1,bd=8,show='●' if secret else '')
        e.insert(0,initial);return e
    def info(self,parent,title,value,detail=None):
        f,inner=self.card(parent,15);bg=self.c['panel']
        self.label(inner,title,10,color=self.c['muted'],bg=bg).pack(fill='x')
        self.label(inner,value,15,'bold',bg=bg,wraplength=310).pack(fill='x',pady=(7,3))
        if detail:self.label(inner,detail,9,color=self.c['muted'],bg=bg,wraplength=310).pack(fill='x')
        return f
    def change_page(self,p):
        if self.busy:return
        self.model.clear_draft();self.page=p;self.render()
    def toggle(self):
        if self.busy:return
        self.theme='light' if self.theme=='dark' else 'dark';self.c=LIGHT if self.theme=='light' else DARK;self.render()
    def identity(self):
        return self.model.identity() if self.model.doc is not None else None
    def render(self):
        for child in self.root.winfo_children():child.destroy()
        self.buttons=[];self.root.configure(bg=self.c['bg'])
        shell=self.frame(self.root);shell.pack(fill='both',expand=True)
        sidebar=self.frame(shell,self.c['panel'],width=224,padx=18,pady=23);sidebar.pack(side='left',fill='y');sidebar.pack_propagate(False)
        brand=self.frame(sidebar,self.c['panel']);brand.pack(fill='x')
        mark=tk.Canvas(brand,width=44,height=44,bg=self.c['panel'],highlightthickness=0)
        mark.create_polygon(22,2,41,12,41,32,22,42,3,32,3,12,fill=self.c['gold'],outline='')
        mark.create_text(22,22,text='E',font=(FONT,23,'bold'),fill=self.c['goldink']);mark.pack(side='left',padx=(0,8))
        name=self.frame(brand,self.c['panel']);name.pack(side='left',fill='both')
        self.label(name,'EPBTC',18,'bold',bg=self.c['panel']).pack(anchor='w')
        self.label(name,'WALLET',9,'bold',self.c['muted'],self.c['panel']).pack(anchor='w')
        self.label(sidebar,'Evolutionary Polymorphic\nBitcoin',9,color=self.c['muted'],bg=self.c['panel']).pack(fill='x',pady=(12,27))
        for p in ('Resumen','Recibir','Enviar','Historial','Configuración'):
            b=self.button(sidebar,p,lambda p=p:self.change_page(p));b.configure(anchor='w',pady=13)
            if self.page==p:b.configure(bg=self.c['input'],fg=self.c['accent'],highlightthickness=1,highlightbackground=self.c['line'])
            b.pack(fill='x',pady=3)
        self.frame(sidebar,self.c['panel']).pack(fill='both',expand=True)
        self.label(sidebar,'RED EPBTC',9,'bold',self.c['gold'],self.c['panel']).pack(fill='x',pady=(0,5))
        self.label(sidebar,'Custodia propia.',9,color=self.c['muted'],bg=self.c['panel'],wraplength=183).pack(fill='x',pady=(0,12))
        self.button(sidebar,'Modo claro' if self.theme=='dark' else 'Modo oscuro',self.toggle).pack(fill='x')
        body=self.frame(shell,padx=27,pady=24);body.pack(side='left',fill='both',expand=True)
        header=self.frame(body);header.pack(fill='x',pady=(0,20))
        titles=self.frame(header);titles.pack(side='left',fill='x',expand=True)
        self.label(titles,self.page,25,'bold').pack(fill='x')
        self.label(titles,'Evolutionary Polymorphic Bitcoin',10,color=self.c['muted']).pack(fill='x',pady=(5,0))
        self.button(header,'Actualizar',self.refresh).pack(side='right',anchor='n')
        footer=self.frame(body);footer.pack(side='bottom',fill='x',pady=(12,0))
        self.frame(footer,self.c['line'],height=1).pack(fill='x',pady=(0,12))
        self.status=self.label(footer,self.notice,10,color=self.c['accent'] if not self.busy else self.c['muted'],wraplength=795)
        self.status.pack(fill='x')
        self.content=self.frame(body);self.content.pack(fill='both',expand=True)
        getattr(self,{'Resumen':'summary','Recibir':'receive','Enviar':'send_page','Historial':'history_page','Configuración':'settings'}[self.page])()
    def summary(self):
        i=self.identity();bg=self.c['panel'];B=self.balance
        hero,h=self.card(self.content,24);hero.pack(fill='x',pady=(0,15))
        self.label(h,'SALDO DISPONIBLE',10,'bold',self.c['muted'],bg).pack(fill='x')
        row=self.frame(h,bg);row.pack(fill='x',pady=(9,7))
        value=M.amount_text(B['spendable_polym']) if B else '—'
        self.label(row,value,30,'bold',self.c['gold'],bg).pack(side='left')
        self.label(row,'EPBTC',14,'bold',self.c['gold'],bg).pack(side='left',anchor='s',padx=8,pady=(0,4))
        self.label(h,(f"{B['spendable_polym']:,}".replace(',',' ')+' Polym') if B else 'Conecta tu nodo y actualiza para consultar el saldo.',11,color=self.c['muted'],bg=bg).pack(fill='x')
        if not B:self.label(h,'Saldo aún no consultado',10,color=self.c['accent'],bg=bg).pack(fill='x',pady=(8,0))
        actions=self.frame(self.content);actions.pack(fill='x',pady=(0,15))
        for index,(name,p) in enumerate((('Enviar EPBTC','Enviar'),('Recibir EPBTC','Recibir'),('Movimientos','Historial'))):
            actions.columnconfigure(index,weight=1);self.button(actions,name,lambda p=p:self.change_page(p),primary=index==0).grid(row=0,column=index,sticky='ew',padx=(0,8) if index<2 else 0)
        cards=self.frame(self.content);cards.pack(fill='x',pady=(0,17));cards.columnconfigure(0,weight=1);cards.columnconfigure(1,weight=1)
        imm=M.amount_text(B['confirmed_unspent_polym']-B['spendable_polym'])+' EPBTC' if B else '—'
        self.info(cards,'Recompensas inmaduras',imm,'No gastables hasta la madurez.').grid(row=0,column=0,sticky='nsew',padx=(0,8))
        self.info(cards,'Suite criptográfica',i['suite_text'] if i else 'Sin billetera').grid(row=0,column=1,sticky='nsew')
        box,d=self.card(self.content,16);box.pack(fill='both',expand=True)
        self.label(d,'Billetera activa',13,'bold',bg=bg).pack(fill='x')
        self.label(d,i['address'] if i else 'Todavía no hay una identidad seleccionada.',10,color=self.c['muted'],bg=bg,wraplength=700).pack(fill='x',pady=(10,12))
        row=self.frame(d,bg);row.pack(fill='x')
        self.button(row,'Importar billetera',self.import_wallet).pack(side='left',padx=(0,9))
        self.button(row,'Crear billetera',self.create_wallet).pack(side='left',padx=(0,9))
        self.button(row,'Agregar dirección minero',self.add_miner).pack(side='left')
        self.button(d,'Seleccionar identidad registrada',self.select_wallet).pack(anchor='w',pady=(8,0))
        if i:self.button(d,'Información de la billetera',self.wallet_info).pack(anchor='w',pady=(5,0))
        if i and i['watch_only']:
            self.label(d,'Solo consulta · envío deshabilitado',10,'bold',self.c['accent'],bg).pack(fill='x',pady=6)
    def receive(self):
        bg=self.c['panel'];i=self.identity()
        f,h=self.card(self.content,24);f.pack(fill='x')
        self.label(h,'Tu dirección de recepción',17,'bold',bg=bg).pack(fill='x')
        self.label(h,'Comparte únicamente la dirección pública. No compartas la bóveda ni la contraseña.',10,color=self.c['muted'],bg=bg,wraplength=700).pack(fill='x',pady=(8,18))
        if i:
            addr=self.entry(h,i['address']);addr.configure(state='readonly',readonlybackground=self.c['input']);addr.pack(fill='x',pady=(0,12),ipady=5)
            self.button(h,'Copiar dirección',lambda:self.copy(i['address']),primary=True).pack(anchor='w')
            self.label(h,i['suite_text'],11,'bold',self.c['accent'],bg).pack(fill='x',pady=(22,0))
        else:
            actions=self.frame(h,bg);actions.pack(fill='x')
            self.button(actions,'Importar billetera',self.import_wallet,primary=True).pack(side='left',padx=(0,8))
            self.button(actions,'Crear billetera',self.create_wallet).pack(side='left')
        self.label(h,'Dirección EPBTC Bech32m · no válida en Bitcoin.',10,color=self.c['muted'],bg=bg,wraplength=700).pack(fill='x',pady=(18,0))
    def send_page(self):
        bg=self.c['panel'];f,h=self.card(self.content,23);f.pack(fill='x')
        self.label(h,'Nueva transferencia',17,'bold',bg=bg).pack(fill='x')
        if self.model.watch_only:
            self.label(h,'Identidad de solo consulta. Importa su código privado de recuperación para poder enviar.',11,color=self.c['muted'],bg=bg,wraplength=700).pack(fill='x',pady=12)
            self.button(h,'Importar billetera',self.import_wallet,primary=True).pack(anchor='w');return
        self.label(h,'La transacción no se firma ni se transmite hasta que la autorices.',10,color=self.c['muted'],bg=bg,wraplength=700).pack(fill='x',pady=(7,17))
        self.label(h,'Dirección de destino (EPBTC)',11,'bold',bg=bg).pack(fill='x')
        self.dest=self.entry(h);self.dest.pack(fill='x',pady=(7,15),ipady=4)
        r=self.frame(h,bg);r.pack(fill='x');r.columnconfigure(0,weight=1);r.columnconfigure(1,weight=1)
        for j,label,attr,default in ((0,'Importe (EPBTC)','amount',''),(1,'Comisión (EPBTC)','fee','0.00100000')):
            field=self.frame(r,bg);field.grid(row=0,column=j,sticky='ew',padx=(0,10) if j==0 else 0)
            self.label(field,label,11,'bold',bg=bg).pack(fill='x');e=self.entry(field,default);e.pack(fill='x',pady=(7,0),ipady=4);setattr(self,attr,e)
        self.label(h,'Hasta 8 decimales. Escribe el importe con punto decimal.',10,color=self.c['muted'],bg=bg).pack(fill='x',pady=(10,19))
        self.button(h,'Revisar transferencia',self.prepare_send,primary=True).pack(anchor='w')
        if self.outgoing:
            self.line(h);self.label(h,'Última transmisión aceptada por el nodo',11,'bold',bg=bg).pack(fill='x')
            self.label(h,self.outgoing,10,color=self.c['muted'],bg=bg,wraplength=700).pack(fill='x',pady=7)
            self.button(h,'Copiar TXID',lambda:self.copy(self.outgoing)).pack(anchor='w')
    def history_page(self):
        bg=self.c['panel'];f,h=self.card(self.content,17);f.pack(fill='both',expand=True)
        top=self.frame(h,bg);top.pack(fill='x')
        self.label(top,'Salidas confirmadas',15,'bold',bg=bg).pack(side='left')
        self.button(top,'Sincronizar índice',self.sync_history).pack(side='right')
        info='Historial de salidas de la billetera'
        self.label(h,info,10,color=self.c['muted'],bg=bg,wraplength=715).pack(fill='x',pady=(9,12))
        style=ttk.Style(self.root);style.theme_use('clam')
        style.configure('EPB.Treeview',background=self.c['input'],fieldbackground=self.c['input'],foreground=self.c['text'],rowheight=34,font=(FONT,10),borderwidth=0)
        style.configure('EPB.Treeview.Heading',background=self.c['panel'],foreground=self.c['muted'],font=(FONT,10,'bold'),relief='flat')
        style.map('EPB.Treeview',background=[('selected',self.c['line'])],foreground=[('selected',self.c['text'])])
        table_frame=self.frame(h,bg);table_frame.pack(fill='both',expand=True)
        tree=ttk.Treeview(table_frame,columns=('txid','out','amt','state'),show='headings',style='EPB.Treeview',height=6)
        for key,label,width in (('txid','Transacción',245),('out','Salida',65),('amt','EPBTC',155),('state','Estado',130)):
            tree.heading(key,text=tr(label));tree.column(key,width=width,minwidth=50,anchor='w')
        sb=ttk.Scrollbar(table_frame,orient='vertical',command=tree.yview);tree.configure(yscrollcommand=sb.set);sb.pack(side='right',fill='y');tree.pack(side='left',fill='both',expand=True)
        if self.history:
            for out in self.history['history']['outputs']:
                tree.insert('','end',values=(out['txid'],out['n'],M.amount_text(out['polym']),tr('Gastada' if out['spent_by'] else 'Sin gastar')))
        self.label(h,'El historial puede estar atrasado; no constituye un registro contable completo.',9,color=self.c['muted'],bg=bg,wraplength=700).pack(fill='x',pady=(10,8))
        self.button(h,'Copiar TXID seleccionado',lambda:self.copy(tree.item(tree.selection()[0])['values'][0]) if tree.selection() else None).pack(anchor='w')
    def settings(self):
        # Scrollable on small screens, without resizing existing application pages.
        canvas=tk.Canvas(self.content,bg=self.c['bg'],highlightthickness=0)
        scroll=ttk.Scrollbar(self.content,orient='vertical',command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True)
        area=self.frame(canvas);window=canvas.create_window((0,0),window=area,anchor='nw')
        area.bind('<Configure>',lambda _:canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>',lambda e:canvas.itemconfigure(window,width=e.width))
        bg=self.c['panel'];f,h=self.card(area,13);f.pack(fill='x',pady=(0,8))
        self.label(h,'Idioma',14,'bold',bg=bg).pack(side='left')
        self.button(h,'Español' if self.lang=='es' else 'English',self.change_language).pack(side='right')
        f,h=self.card(area,18);f.pack(fill='x',pady=(0,12))
        self.label(h,'Custodia y billetera',14,'bold',bg=bg).pack(fill='x')
        self.label(h,str(self.model.wallet) if self.model.wallet else 'Sin billetera seleccionada',10,color=self.c['muted'],bg=bg,wraplength=700).pack(fill='x',pady=(5,9))
        r=self.frame(h,bg);r.pack(fill='x')
        self.button(r,'Crear billetera',self.create_wallet,primary=True).pack(side='left',padx=(0,7))
        self.button(r,'Importar billetera',self.import_wallet).pack(side='left',padx=(0,7))
        self.button(r,'Identidades',self.select_wallet).pack(side='left')
        r=self.frame(h,bg);r.pack(fill='x',pady=(6,0))
        self.button(r,'Información de la billetera',self.wallet_info).pack(side='left',padx=(0,7))
        if self.model.doc and not self.model.watch_only:
            self.button(r,'Respaldo cifrado',self.export_backup).pack(side='left')
        self.label(h,'La bóveda se cifra antes de almacenarse. Guarda el código y su contraseña por separado.',9,color=self.c['muted'],bg=bg,wraplength=700).pack(fill='x',pady=(10,0))
        f,h=self.card(area,18);f.pack(fill='x',pady=(0,12))
        self.label(h,'Nodo EPBTC',14,'bold',bg=bg).pack(fill='x')
        self.label(h,str(self.model.node_path) if self.model.node_path else 'No conectado',10,color=self.c['muted'],bg=bg,wraplength=700).pack(fill='x',pady=(5,8))
        self.label(h,tr('Altura del nodo: {height}').format(height=self.balance['snapshot_next_height']-1) if self.balance else 'Altura no consultada.',10,color=self.c['muted'],bg=bg).pack(fill='x')
        self.label(h,'Conexión de laboratorio local; sin lanzamiento público.',9,color=self.c['muted'],bg=bg,wraplength=700).pack(fill='x')
        r=self.frame(h,bg);r.pack(fill='x')
        self.button(r,'Conectar nodo',self.attach).pack(side='left',padx=(0,8));self.button(r,'Desconectar',self.detach).pack(side='left')
        f,h=self.card(area,18);f.pack(fill='x')
        self.label(h,'Explorador independiente',14,'bold',bg=bg).pack(fill='x')
        self.label(h,str(self.model.index) if self.model.index else 'Índice SQLite no seleccionado',10,color=self.c['muted'],bg=bg,wraplength=700).pack(fill='x',pady=(5,8))
        self.label(h,tr('Altura del índice: {height}').format(height=(self.history['snapshot'].get('indexed_tip') or {}).get('height','—')) if self.history else 'Sin índice consultado.',10,color=self.c['muted'],bg=bg).pack(fill='x')
        self.label(h,'Índice automático; consulta local autenticada BPQA. No hay conexión pública habilitada.',9,color=self.c['muted'],bg=bg,wraplength=700).pack(fill='x')
    def copy(self,text):
        self.root.clipboard_clear();self.root.clipboard_append(str(text));self.notice='Copiado al portapapeles.';self.status.configure(text=tr(self.notice))
    def job(self,description,work,done):
        if self.busy:return
        self.busy=True;self.notice=description
        for b in self.buttons:b.configure(state='disabled')
        self.status.configure(text=tr(description),fg=self.c['muted'])
        def worker():
            try:self.messages.put((done,work(),None))
            except Exception as e:self.messages.put((done,None,e))
        threading.Thread(target=worker,daemon=True).start()
    def poll(self):
        try:done,value,error=self.messages.get_nowait()
        except queue.Empty:pass
        else:
            self.busy=False
            for b in self.buttons:
                if b.winfo_exists():b.configure(state='normal')
            try:
                if error:
                    if isinstance(error,R.RecoveryWriteError):
                        active=self.model.store.active()
                        if active:self.model.open(active)
                        self.balance=None;self.history=None;self.outgoing=None;self.page='Resumen'
                    self.model.clear_draft();self.notice='Operación no completada. Revisa el nodo, la ruta o la autorización.'
                    self.render()
                    error_box('EPBTC',safe_error(error),parent=self.root)
                else:done(value)
            except Exception as e:
                self.model.clear_draft();self.notice='Operación no completada.'
                self.render();error_box('EPBTC',safe_error(e),parent=self.root)
        self._poll_id=self.root.after(80,self.poll)
    def finish(self,notice):
        self.notice=notice;self.render()
    def reset_wallet(self,result=None):
        self.balance=None;self.history=None;self.outgoing=None;self.page='Resumen'
        notice=result if isinstance(result,str) else 'Identidad activa.'
        self.finish(notice)
        if isinstance(result,str):info_box('Importación',result,parent=self.root)
        if self.model.node is not None:self.refresh()
        else:self.finish(tr(notice)+' '+tr('Conecta tu nodo en Configuración para consultar fondos.'))
    def choices(self,title,options):
        win=tk.Toplevel(self.root);win.title(tr(title));win.transient(self.root);win.grab_set()
        result=[]
        def pick(val):result.append(val);win.destroy()
        for name,val in options:
            tk.Button(win,text=tr(name),command=lambda v=val:pick(v),padx=18,pady=10,anchor='w').pack(fill='x',padx=12,pady=4)
        tk.Button(win,text=tr('Cancelar'),command=win.destroy).pack(pady=10)
        self.root.wait_window(win);return result[0] if result else None
    def select_wallet(self):
        opts=[(p.name,p) for p in self.model.store.entries()]
        if not opts:info_box('EPBTC','No hay identidades administradas.',parent=self.root);return
        p=self.choices('Seleccionar identidad',opts)
        if p:self.job('Seleccionando identidad...',lambda:self.model.open(p),self.reset_wallet)
    def get_secret(self,confirm=False):
        p=ask_string('Contraseña de recuperación','Contraseña de recuperación / bóveda (mínimo 16 caracteres):',show='●',parent=self.root)
        if p is None:return None
        if len(p.encode())<16 or len(p.encode())>1024 or '\n' in p or '\r' in p:
            error_box('EPBTC','Contraseña de 16 a 1024 bytes, sin saltos de línea.',parent=self.root);return None
        if confirm:
            q=ask_string('Confirmación','Repite la contraseña:',show='●',parent=self.root)
            if q!=p:error_box('EPBTC','Las contraseñas no coinciden.',parent=self.root);return None
        return p
    def create_wallet(self):
        pw=self.get_secret(True)
        if pw is None:return
        def work():
            self.model.create(3,pw,self.lang);return self.model.recovery_info(pw,self.lang)
        def done(info):
            self.balance=None;self.history=None;self.outgoing=None;self.page='Resumen';self.finish('Datos de recuperación guardados.')
            self.present_recovery(info);self.reset_wallet()
        self.job('Generando y cifrando identidad Ed25519 + ML-DSA-87...',work,done)
    def import_wallet(self):
        mode=self.choices('Importar billetera',[('Mover carpeta de wallet','folder'),('Respaldo cifrado','backup'),('Propias de la red','network')])
        if mode=='folder':self.import_folder()
        if mode=='backup':self.import_backup()
        if mode=='network':self.network_restore()
    def import_folder(self):
        p=ask_directory(parent=self.root,title='Carpeta de wallet: public.json y vault.gpg')
        if not p:return
        pw=self.get_secret()
        if pw is None:return
        move=yesno_box('Traslado seguro','¿Mover la carpeta original a un respaldo cifrado interno después de verificar la copia? No elimina claves. Si eliges No, conserva la ubicación original.',parent=self.root)
        self.job('Verificando y trasladando bóveda cifrada...',lambda:self.model.import_folder(p,pw,move,self.lang),self.reset_wallet)
    def import_backup(self):
        path=ask_open(parent=self.root,title='Selecciona respaldo cifrado EPBTC',filetypes=[('Respaldo EPBTC','*.epbtc-recovery.json'),('JSON','*.json')])
        if not path:return
        pw=self.get_secret()
        if pw is not None:self.job('Recuperando respaldo cifrado...',lambda:self.model.import_backup(path,pw,self.lang),self.reset_wallet)
    def network_restore(self,watch=False):
        dialog=IdentityDialog(self.root,watch)
        if dialog.result is None:return
        doc,addr,code,pw,created=dialog.result;dialog.result=None
        if watch:work=lambda:self.model.add_watch(doc,addr)
        else:work=lambda:self.model.recover_network(doc,addr,code,pw,self.lang,created)
        self.job('Validando coincidencia de identidad criptográfica...',work,self.reset_wallet)
    def add_miner(self):
        mode=self.choices('Agregar dirección minero',[('Solo consulta · información pública','watch'),('Incorporar carpeta cifrada de minero','folder'),('Incorporar respaldo cifrado','backup'),('Recuperar identidad privada · código','network')])
        if mode=='watch':self.network_restore(watch=True)
        if mode=='folder':self.import_folder()
        if mode=='backup':self.import_backup()
        if mode=='network':self.network_restore()
    def change_language(self):
        lang=self.choices('Selecciona idioma',[('Español','es'),('English','en')])
        if lang:
            self.model.store.set_language(lang);self.lang=lang;L.set_lang(lang);self.set_tk_lang()
            self.finish('Idioma actualizado.')
    def wallet_info(self):
        if self.model.doc is None:info_box('EPBTC','Primero selecciona una identidad.',parent=self.root);return
        options=[('Información pública','public'),('Claves públicas','pubkeys'),('Exportar información pública','exportpub')]
        if not self.model.watch_only:options.extend([('Ver claves privadas','private'),('Código de recuperación','code'),('Exportar datos de recuperación','export')])
        mode=self.choices('Información de la billetera',options)
        if mode=='public':self.show_public()
        elif mode=='pubkeys':
            self.show_text('Claves públicas',self.public_key_fields())
        elif mode=='exportpub':self.export_public()
        elif mode=='private':self.show_private()
        elif mode=='code':self.show_recovery()
        elif mode=='export':self.export_txt()
    def public_key_fields(self):
        i=self.model.identity()
        return [('Ed25519',self.model.doc['classical_public']),(i['suite_text'].split(' + ')[1],self.model.doc['pq_public'])]
    def show_text(self,title,fields,sensitive=False,export=None):
        win=tk.Toplevel(self.root);win.title(tr(title));win.transient(self.root);win.grab_set();win.geometry('760x590')
        if sensitive:tk.Label(win,text=tr('Confidencial: no publiques ni captures estos datos. Guarda la contraseña por separado.'),wraplength=700,fg='#9E2C2C').pack(pady=8)
        copied=[None];timer=[None]
        def clip(value):
            win.clipboard_clear();win.clipboard_append(value);copied[0]=value
        for label,value in fields:
            row=tk.Frame(win);row.pack(fill='x',padx=12,pady=(6,2))
            tk.Label(row,text=tr(label),anchor='w',font=(FONT,10,'bold')).pack(side='left')
            tk.Button(row,text=tr('Copiar'),command=lambda value=value:clip(value)).pack(side='right')
            field=tk.Text(win,height=4 if label!='Información pública (JSON)' else 8,wrap='char',font=('DejaVu Sans Mono',10),exportselection=False)
            field.insert('1.0',value);field.configure(state='disabled');field.pack(fill='both',expand=True,padx=12)
        def close():
            if timer[0] is not None:
                try:win.after_cancel(timer[0])
                except tk.TclError:pass
            if sensitive:
                try:
                    # Clear only the value copied by this dialog, not unrelated clipboard content.
                    if copied[0] is not None and win.clipboard_get()==copied[0]:win.clipboard_clear()
                except tk.TclError:pass
            win.destroy()
        row=tk.Frame(win);row.pack(pady=10)
        if export:tk.Button(row,text=tr('Guardar datos de recuperación (.txt)'),command=lambda:(close(),export())).pack(side='left',padx=5)
        tk.Button(row,text=tr('Cerrar'),command=close).pack(side='left',padx=5)
        win.protocol('WM_DELETE_WINDOW',close)
        if sensitive:timer[0]=win.after(120000,close)
        self.root.wait_window(win)
    def show_public(self):
        if self.model.doc is None:info_box('EPBTC','Primero selecciona una identidad.',parent=self.root);return
        i=self.model.identity()
        self.show_text('Información pública',[('Seudónimo',i['address']),('Información pública (JSON)',json.dumps(self.model.doc,ensure_ascii=True,separators=(',',':')))])
    def export_public(self):
        p=ask_save(parent=self.root,title='Guardar documento público',defaultextension='.json',initialfile='EPBTC_PUBLIC_'+self.model.identity()['address']+'.json',confirmoverwrite=True)
        if p:
            try:
                target=pathlib.Path(p).expanduser().absolute()
                R.require(target==target.resolve() and self.model.store.root not in target.parents and S.ROOT not in target.parents,'Elige archivo nuevo, sin enlaces')
                R.put(target,R.canonical(self.model.doc));R.sync_dir(target.parent);self.finish('Información pública guardada.')
            except Exception as e:error_box('EPBTC',safe_error(e),parent=self.root)
    def show_private(self):
        if self.model.watch_only:info_box('EPBTC','Solo consulta: no hay claves privadas almacenadas.',parent=self.root);return
        if not yesno_box('Claves privadas',tr('Las claves privadas permiten gastar los fondos. No las compartas ni las fotografíes.')+'\n\n'+tr('¿Mostrar las claves privadas en pantalla?'),parent=self.root):return
        pw=self.get_secret()
        if pw is None:return
        suite=self.model.identity()['suite_text'].split(' + ')[1]
        self.job('Validando autorización local...',lambda:self.model.private_keys(pw),lambda keys:self.show_text('Claves privadas',[('Ed25519 (hex)',keys['classical']),(suite+' (hex)',keys['pq'])],True))
    def present_recovery(self,info):
        def save_copy():
            p=ask_save(parent=self.root,title='Guardar copia de recuperación (.txt)',defaultextension='.txt',initialfile=pathlib.Path(info['path']).name,confirmoverwrite=True)
            if not p:return
            try:
                raw=R.read_private(info['path'],T.MAX_TEXT)
                saved,_=T.decode(raw)
                R.require(saved=={k:v for k,v in info.items() if k!='path'},'Archivo de recuperación inválido.')
                self.model.store.copy_recovery(p,raw)
                info_box('Datos de recuperación','Copia exportada. Guarda la contraseña por separado.',parent=self.root)
            except Exception as e:error_box('EPBTC',safe_error(e),parent=self.root)
        self.show_text('Datos de recuperación',[('Seudónimo',info['address']),('Ruta del archivo de recuperación',info['path']),('Código cifrado de recuperación',info['code'])],True,save_copy)
        info_box('Datos de recuperación',tr('Datos de recuperación guardados.')+'\n'+info['path']+'\n\n'+tr('El archivo incluye el código cifrado y la información pública, no la contraseña.'),parent=self.root)
    def show_recovery(self):
        pw=self.get_secret()
        if pw is not None:self.job('Validando autorización local...',lambda:self.model.recovery_info(pw,self.lang),lambda info:(self.present_recovery(info),self.finish('Código consultado localmente.')))
    def export_txt(self):
        pw=self.get_secret()
        if pw is None:return
        name=self.model.store.recovery_path(self.model.wallet).name
        p=ask_save(parent=self.root,title='Guardar copia de recuperación (.txt)',defaultextension='.txt',initialfile=name,confirmoverwrite=True)
        if p:self.job('Validando autorización local...',lambda:self.model.export_text(pw,p,self.lang),lambda _:self.finish('Copia exportada. Guarda la contraseña por separado.'))
    def export_backup(self):
        pw=self.get_secret()
        if pw is None:return
        p=ask_save(parent=self.root,title='Guardar respaldo cifrado',defaultextension='.epbtc-recovery.json',initialdir=str(self.model.store.backups),initialfile='respaldo.epbtc-recovery.json',confirmoverwrite=True)
        if p:self.job('Exportando respaldo cifrado...',lambda:self.model.export(pw,p),lambda _:self.finish('Respaldo cifrado guardado. Conserva la contraseña aparte.'))
    def attach(self):
        p=ask_directory(parent=self.root,title='Directorio del nodo local en ejecución')
        if p:self.job('Comprobando identidad del nodo...',lambda:self.model.attach(p),lambda _:self.attached())
    def attached(self):
        self.balance=None;self.history=None;self.finish('Nodo verificado.')
        if self.model.doc is not None:self.refresh()
    def detach(self):
        self.model.disconnect();self.balance=None;self.history=None;self.finish('Nodo desconectado.')
    def refresh(self):
        if self.model.doc is None or self.model.node is None:
            self.notice='Importa o crea una billetera y conecta un nodo en Configuración.';self.status.configure(text=tr(self.notice));return
        # Discard old balance before requesting a fresh snapshot.
        self.balance=None;self.history=None
        if self.page=='Resumen':self.render()
        def work():
            b=self.model.refresh()
            try:
                self.model.sync_index()
                return b,self.model.history(),None
            except Exception:
                return b,None,'Historial no disponible.'
        self.job('Actualizando saldo e historial...',work,self.refreshed)
    def refreshed(self,result):
        b,h,note=result;self.balance=b;self.history=h
        self.finish('Saldo actualizado. Historial pendiente o no disponible.' if note else 'Saldo actualizado correctamente.')
    def select_index(self):
        p=ask_save(parent=self.root,title='Crear o seleccionar índice local',defaultextension='.sqlite',filetypes=[('SQLite','*.sqlite *.db *.sqlite3')],confirmoverwrite=False)
        if not p:return
        try:self.model.set_index(p)
        except Exception as e:error_box('EPBTC',safe_error(e),parent=self.root);return
        self.history=None;self.finish('Índice seleccionado. Sincronízalo en Historial.')
    def sync_history(self):
        if self.model.index is None:
            self.select_index()
            if self.model.index is None:return
        def work():
            self.model.sync_index();return self.model.history()
        self.job('Sincronizando historial...',work,lambda result:self.history_done(result))
    def history_done(self,result):
        self.history=result;self.finish('Historial actualizado; puede estar atrasado respecto al nodo.')
    def prepare_send(self):
        # Capture all values before worker; Tk is never used outside main thread.
        dest=self.dest.get().strip();amt=self.amount.get().strip();fee=self.fee.get().strip()
        self.job('Preparando transacción sin firmar...',lambda:self.model.prepare(dest,amt,fee),self.confirm_plan)
    def confirm_plan(self,p):
        text=tr('review_transfer').format(**p)
        if not yesno_box('Revisar y firmar · EPBTC',text,parent=self.root):self.model.clear_draft();self.finish('Firma cancelada.');return
        pw=self.get_secret()
        if pw is None:self.model.clear_draft();self.finish('Firma cancelada.');return
        self.job('Firmando y verificando en el nodo...',lambda:self.model.sign(pw,authorized=True),self.confirm_broadcast)
    def confirm_broadcast(self,s):
        p=s['summary']
        text=tr('broadcast_transfer').format(**p,txid=s['txid'])
        if not yesno_box('Autorizar transmisión · EPBTC',text,parent=self.root):self.model.clear_draft();self.finish('Transmisión cancelada.');return
        self.job('Transmitiendo al nodo...',lambda:self.model.broadcast(approved=True),self.broadcast_done)
    def broadcast_done(self,txid):
        self.outgoing=txid;self.balance=None;self.history=None;self.finish('Aceptada en el nodo; pendiente de confirmación en bloque.')
class IdentityDialog(simpledialog.Dialog):
    def __init__(self,parent,watch):
        self.created=None;self.watch=watch;super().__init__(parent,title=tr('Agregar dirección · solo consulta' if watch else 'Propias de la red'))
    def body(self,master):
        tk.Label(master,text=tr('Información pública (JSON)')).grid(row=0,column=0,sticky='w')
        self.pub=tk.Text(master,height=8,width=75,wrap='char');self.pub.grid(row=1,column=0,sticky='ew',pady=4)
        def select():
            p=ask_open(parent=self,title='Información pública JSON',filetypes=[('JSON','*.json')])
            if p:
                try:
                    b=R.read_external(p,R.MAX_PUBLIC).decode()
                    self.pub.delete('1.0','end');self.pub.insert('1.0',b)
                except Exception:error_box('EPBTC','Documento público inválido.',parent=self)
        tk.Button(master,text=tr('Cargar documento público'),command=select).grid(row=2,column=0,sticky='w')
        tk.Label(master,text=tr('Seudónimo (dirección EPBTC)')).grid(row=3,column=0,sticky='w')
        self.addr=tk.Entry(master,width=75);self.addr.grid(row=4,column=0,sticky='ew',pady=4)
        if not self.watch:
            tk.Label(master,text=tr('Código privado de recuperación cifrado (EPBTC1...)')).grid(row=5,column=0,sticky='w')
            self.code=tk.Entry(master,width=75,show='●');self.code.grid(row=6,column=0,sticky='ew',pady=4)
            tk.Label(master,text=tr('Contraseña de recuperación')).grid(row=7,column=0,sticky='w')
            self.pw=tk.Entry(master,width=75,show='●');self.pw.grid(row=8,column=0,sticky='ew',pady=4)
        if not self.watch:
            def load_txt():
                p=ask_open(parent=self,title='Archivo de recuperación TXT',filetypes=[('TXT','*.txt')])
                if not p:return
                try:
                    info,created=T.decode(R.read_external(p,T.MAX_TEXT))
                    R.canonical(info['public']);R.vault_from(info['code'])
                    S.need(S.address(S.public_script(info['public']))==info['address'],'Seudónimo no coincide')
                    self.pub.delete('1.0','end');self.pub.insert('1.0',json.dumps(info['public'],ensure_ascii=True))
                    self.addr.delete(0,'end');self.addr.insert(0,info['address'])
                    self.code.delete(0,'end');self.code.insert(0,info['code'])
                    self.created=created;self.loaded=(info['address'],info['code']);self.pw.focus_set()
                except Exception:error_box('EPBTC','Archivo de recuperación inválido.',parent=self)
            tk.Button(master,text=tr('Cargar recuperación TXT'),command=load_txt).grid(row=9,column=0,sticky='w')
        return self.pub
    def buttonbox(self):
        box=tk.Frame(self)
        tk.Button(box,text=tr('Aceptar'),width=10,command=self.ok,default='active').pack(side='left',padx=5,pady=5)
        tk.Button(box,text=tr('Cancelar'),width=10,command=self.cancel).pack(side='left',padx=5,pady=5)
        self.bind('<Return>',self.ok);self.bind('<Escape>',self.cancel);box.pack()
    def validate(self):
        try:
            raw=self.pub.get('1.0','end').strip();S.need(len(raw.encode())<=R.MAX_PUBLIC,'Documento demasiado grande')
            doc=json.loads(raw);addr=self.addr.get().strip()
            S.need(S.address(S.public_script(doc))==addr,'La información pública no coincide con el seudónimo.')
            code=pw=None
            if not self.watch:
                code=self.code.get();R.vault_from(code);pw=self.pw.get()
                S.need(16<=len(pw.encode())<=1024 and '\n' not in pw and '\r' not in pw,'Contraseña no válida')
            self.result=(doc,addr,code,pw,self.created if getattr(self,'loaded',None)==(addr,code) else None);return True
        except Exception:
            error_box('EPBTC','Revisa JSON, seudónimo, código cifrado y contraseña.',parent=self);return False
    def apply(self):pass

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description='EPBTC Wallet')
    p.add_argument('--wallet');p.add_argument('--node');p.add_argument('--db')
    a=p.parse_args();root=tk.Tk();app=App(root)
    if a.wallet:
        info_box('EPBTC','Para incorporar una carpeta externa, utiliza Importar billetera. No se abre ni mueve automáticamente.',parent=root)
    node=a.node or app.model.store.node()
    if node:
        def load():
            app.model.attach(node)
            if a.db:app.model.set_index(a.db)
        root.after(200,lambda:app.job('Comprobando nodo guardado...',load,lambda _:app.attached()))
    root.mainloop()
if __name__=='__main__':main()
