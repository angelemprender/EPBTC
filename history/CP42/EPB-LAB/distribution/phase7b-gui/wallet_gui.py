#!/usr/bin/env python3
"""EPBTC native desktop rehearsal wallet (Tk, no server, no telemetry)."""
import argparse, os, pathlib, queue, threading
try:
    import tkinter as tk
    from tkinter import ttk, messagebox, filedialog, simpledialog
except ImportError:
    raise SystemExit("Falta Tkinter. Instala python3-tk desde el gestor de paquetes de Linux Mint.")
import epbtc_sdk as S
import wallet_model as M

DARK={'bg':'#0B1728','panel':'#14263C','line':'#304157','gold':'#D4AF37','accent':'#22D3C5','text':'#F1F5F9','muted':'#94A3B8','input':'#0F1E31','error':'#FCA5A5','goldink':'#0B1728'}
LIGHT={'bg':'#F1F5F9','panel':'#FFFFFF','line':'#CBD5E1','gold':'#8C6819','accent':'#087E75','text':'#14263C','muted':'#52647A','input':'#F8FAFC','error':'#B42318','goldink':'#FFFFFF'}
FONT='DejaVu Sans'
class App:
    def __init__(self,root,model=None):
        self.root=root;self.model=model if model is not None else M.WalletModel()
        self.theme='dark';self.c=DARK;self.page='Resumen';self.busy=False
        self.messages=queue.Queue();self.buttons=[];self.balance=None;self.history=None;self.notice='Billetera de ensayo · sin valor real';self.outgoing=None
        self.root.title('EPBTC Wallet — ensayo');self.root.geometry('1100x760');self.root.minsize(920,690);self.root.protocol('WM_DELETE_WINDOW',self.close)
        self.root.after(80,self.poll);self.render()
    def close(self):
        if self.busy:
            messagebox.showinfo('EPBTC','Espera a que termine la operación actual.',parent=self.root);return
        self.model.clear_draft();self.root.destroy()
    def frame(self,parent,bg=None,**kw):return tk.Frame(parent,bg=bg or self.c['bg'],**kw)
    def label(self,parent,text='',size=11,weight='normal',color=None,bg=None,**kw):
        return tk.Label(parent,text=text,fg=color or self.c['text'],bg=bg or self.c['bg'],font=(FONT,size,weight),anchor='w',justify='left',**kw)
    def button(self,parent,text,command,primary=False,quiet=False):
        bg=self.c['gold'] if primary else self.c['panel'] if not quiet else self.c['bg']
        fg=self.c['goldink'] if primary else self.c['text']
        btn=tk.Button(parent,text=text,command=command,bg=bg,fg=fg,activebackground=self.c['accent'],activeforeground=self.c['goldink'],disabledforeground=self.c['muted'],font=(FONT,10,'bold'),relief='flat',bd=0,padx=15,pady=10,cursor='hand2',anchor='center',highlightthickness=0)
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
        self.label(sidebar,'RED DE ENSAYO',9,'bold',self.c['gold'],self.c['panel']).pack(fill='x',pady=(0,5))
        self.label(sidebar,'Sin valor real.\nCustodia local. Sin cuenta central.',9,color=self.c['muted'],bg=self.c['panel'],wraplength=183).pack(fill='x',pady=(0,12))
        self.button(sidebar,'Modo claro' if self.theme=='dark' else 'Modo oscuro',self.toggle).pack(fill='x')
        body=self.frame(shell,padx=27,pady=24);body.pack(side='left',fill='both',expand=True)
        header=self.frame(body);header.pack(fill='x',pady=(0,20))
        titles=self.frame(header);titles.pack(side='left',fill='x',expand=True)
        self.label(titles,self.page,25,'bold').pack(fill='x')
        self.label(titles,'Red EPBTC · referencia de escritorio',10,color=self.c['muted']).pack(fill='x',pady=(5,0))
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
        self.label(h,'SALDO GASTABLE CONFIRMADO',10,'bold',self.c['muted'],bg).pack(fill='x')
        row=self.frame(h,bg);row.pack(fill='x',pady=(9,7))
        value=M.amount_text(B['spendable_polym']) if B else '—'
        self.label(row,value,30,'bold',self.c['gold'],bg).pack(side='left')
        self.label(row,'EPBTC',14,'bold',self.c['gold'],bg).pack(side='left',anchor='s',padx=8,pady=(0,4))
        self.label(h,(f"{B['spendable_polym']:,}".replace(',',' ')+' Polym') if B else 'Conecta tu nodo y actualiza para consultar el saldo.',11,color=self.c['muted'],bg=bg).pack(fill='x')
        self.line(h)
        status=('Altura de consulta: '+str(B['snapshot_next_height']-1)) if B else 'Saldo aún no consultado'
        self.label(h,status,10,color=self.c['accent'],bg=bg).pack(side='left')
        self.label(h,'ENSAYO',9,'bold',self.c['gold'],bg).pack(side='right')
        actions=self.frame(self.content);actions.pack(fill='x',pady=(0,15))
        for index,(name,p) in enumerate((('Enviar EPBTC','Enviar'),('Recibir EPBTC','Recibir'),('Movimientos','Historial'))):
            actions.columnconfigure(index,weight=1);self.button(actions,name,lambda p=p:self.change_page(p),primary=index==0).grid(row=0,column=index,sticky='ew',padx=(0,8) if index<2 else 0)
        cards=self.frame(self.content);cards.pack(fill='x',pady=(0,17));cards.columnconfigure(0,weight=1);cards.columnconfigure(1,weight=1)
        imm=M.amount_text(B['confirmed_unspent_polym']-B['spendable_polym'])+' EPBTC' if B else '—'
        self.info(cards,'Recompensas inmaduras',imm,'No gastables hasta la madurez.').grid(row=0,column=0,sticky='nsew',padx=(0,8))
        self.info(cards,'Suite criptográfica',i['suite_text'] if i else 'Sin billetera','Identidad local de la dirección.').grid(row=0,column=1,sticky='nsew')
        box,d=self.card(self.content,16);box.pack(fill='both',expand=True)
        self.label(d,'Billetera activa',13,'bold',bg=bg).pack(fill='x')
        self.label(d,i['address'] if i else 'Todavía no hay una identidad seleccionada.',10,color=self.c['muted'],bg=bg,wraplength=700).pack(fill='x',pady=(10,12))
        row=self.frame(d,bg);row.pack(fill='x')
        self.button(row,'Abrir billetera',self.open_wallet).pack(side='left',padx=(0,9))
        self.button(row,'Crear billetera',self.create_wallet).pack(side='left')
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
            self.button(actions,'Abrir billetera',self.open_wallet,primary=True).pack(side='left',padx=(0,8))
            self.button(actions,'Crear billetera',self.create_wallet).pack(side='left')
        self.label(h,'Dirección de ensayo Bech32m · no válida en Bitcoin ni en una futura red definitiva.',10,color=self.c['muted'],bg=bg,wraplength=700).pack(fill='x',pady=(18,0))
    def send_page(self):
        bg=self.c['panel'];f,h=self.card(self.content,23);f.pack(fill='x')
        self.label(h,'Nueva transferencia',17,'bold',bg=bg).pack(fill='x')
        self.label(h,'La transacción no se firma ni se transmite hasta que la autorices.',10,color=self.c['muted'],bg=bg,wraplength=700).pack(fill='x',pady=(7,17))
        self.label(h,'Dirección de destino (EPBTC de ensayo)',11,'bold',bg=bg).pack(fill='x')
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
        info='Índice no seleccionado' if self.model.index is None else 'Índice local: '+self.model.index.name
        if self.history:
            tip=self.history['snapshot'].get('indexed_tip') or {}
            info += ' · altura '+str(tip.get('height','—'))
        self.label(h,info,10,color=self.c['muted'],bg=bg,wraplength=715).pack(fill='x',pady=(9,12))
        style=ttk.Style(self.root);style.theme_use('clam')
        style.configure('EPB.Treeview',background=self.c['input'],fieldbackground=self.c['input'],foreground=self.c['text'],rowheight=34,font=(FONT,10),borderwidth=0)
        style.configure('EPB.Treeview.Heading',background=self.c['panel'],foreground=self.c['muted'],font=(FONT,10,'bold'),relief='flat')
        style.map('EPB.Treeview',background=[('selected',self.c['line'])],foreground=[('selected',self.c['text'])])
        table_frame=self.frame(h,bg);table_frame.pack(fill='both',expand=True)
        tree=ttk.Treeview(table_frame,columns=('txid','out','amt','state'),show='headings',style='EPB.Treeview',height=6)
        for key,label,width in (('txid','Transacción',245),('out','Salida',65),('amt','EPBTC',155),('state','Estado',130)):
            tree.heading(key,text=label);tree.column(key,width=width,minwidth=50,anchor='w')
        sb=ttk.Scrollbar(table_frame,orient='vertical',command=tree.yview);tree.configure(yscrollcommand=sb.set);sb.pack(side='right',fill='y');tree.pack(side='left',fill='both',expand=True)
        if self.history:
            for out in self.history['history']['outputs']:
                tree.insert('','end',values=(out['txid'],out['n'],M.amount_text(out['polym']),'Gastada' if out['spent_by'] else 'Sin gastar'))
        self.label(h,'Vista del índice local; puede estar atrasado. Las salidas gastadas no son un historial contable completo.',9,color=self.c['muted'],bg=bg,wraplength=700).pack(fill='x',pady=(10,8))
        self.button(h,'Copiar TXID seleccionado',lambda:self.copy(tree.item(tree.selection()[0])['values'][0]) if tree.selection() else None).pack(anchor='w')
    def settings(self):
        bg=self.c['panel'];f,h=self.card(self.content,18);f.pack(fill='x',pady=(0,12))
        self.label(h,'Custodia y billetera',14,'bold',bg=bg).pack(fill='x')
        self.label(h,str(self.model.wallet) if self.model.wallet else 'Sin billetera seleccionada',10,color=self.c['muted'],bg=bg,wraplength=700).pack(fill='x',pady=(5,9))
        r=self.frame(h,bg);r.pack(fill='x')
        self.button(r,'Crear',self.create_wallet,primary=True).pack(side='left',padx=(0,7));self.button(r,'Abrir',self.open_wallet).pack(side='left',padx=(0,7));self.button(r,'Verificar respaldo',self.recover).pack(side='left',padx=(0,7))
        self.button(r,'Importar rol económico',self.import_role).pack(side='left')
        self.label(h,'Respalda todo el directorio privado (public.json y vault.gpg). No hay frase semilla ni recuperación remota.',9,color=self.c['muted'],bg=bg,wraplength=700).pack(fill='x',pady=(10,0))
        f,h=self.card(self.content,18);f.pack(fill='x',pady=(0,12))
        self.label(h,'Nodo local de ensayo',14,'bold',bg=bg).pack(fill='x')
        self.label(h,str(self.model.node_path) if self.model.node_path else 'No conectado',10,color=self.c['muted'],bg=bg,wraplength=700).pack(fill='x',pady=(5,8))
        r=self.frame(h,bg);r.pack(fill='x')
        self.button(r,'Conectar nodo',self.attach).pack(side='left',padx=(0,8));self.button(r,'Desconectar',self.detach).pack(side='left')
        f,h=self.card(self.content,18);f.pack(fill='x')
        self.label(h,'Explorador independiente',14,'bold',bg=bg).pack(fill='x')
        self.label(h,str(self.model.index) if self.model.index else 'Índice SQLite no seleccionado',10,color=self.c['muted'],bg=bg,wraplength=700).pack(fill='x',pady=(5,8))
        self.button(h,'Seleccionar índice',self.select_index).pack(anchor='w')
    def copy(self,text):
        self.root.clipboard_clear();self.root.clipboard_append(str(text));self.notice='Copiado al portapapeles.';self.status.configure(text=self.notice)
    def job(self,description,work,done):
        if self.busy:return
        self.busy=True;self.notice=description
        for b in self.buttons:b.configure(state='disabled')
        self.status.configure(text=description,fg=self.c['muted'])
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
                    self.model.clear_draft();self.notice='Operación no completada. Revisa el nodo, la ruta o la autorización.'
                    self.render()
                    messagebox.showerror('EPBTC',str(error)[:350],parent=self.root)
                else:done(value)
            except Exception as e:
                self.model.clear_draft();self.notice='Operación no completada.'
                self.render();messagebox.showerror('EPBTC',str(e)[:350],parent=self.root)
        self.root.after(80,self.poll)
    def finish(self,notice):
        self.notice=notice;self.render()
    def reset_wallet(self,_):
        self.balance=None;self.history=None;self.outgoing=None;self.page='Resumen';self.finish('Billetera abierta. Actualiza para consultar el saldo.')
    def open_wallet(self):
        p=filedialog.askdirectory(parent=self.root,title='Seleccionar directorio de billetera')
        if not p:return
        self.job('Abriendo billetera...',lambda:self.model.open(p),self.reset_wallet)
    def new_path(self):
        p=filedialog.askdirectory(parent=self.root,title='Seleccionar carpeta para la nueva billetera')
        if not p:return
        name=simpledialog.askstring('Nueva billetera','Nombre de carpeta nueva:',parent=self.root)
        if not name:return
        if name in ('.','..') or '/' in name or '\\' in name:raise ValueError('Nombre de carpeta no válido.')
        return pathlib.Path(p)/name
    def get_secret(self,confirm=False):
        p=simpledialog.askstring('Contraseña local','Contraseña de la bóveda (mínimo 16 caracteres):',show='●',parent=self.root)
        if p is None:return None
        if len(p.encode())<16 or len(p.encode())>1024 or '\n' in p or '\r' in p:
            messagebox.showerror('EPBTC','Contraseña de 16 a 1024 bytes, sin saltos de línea.',parent=self.root);return None
        if confirm:
            q=simpledialog.askstring('Confirmación','Repite la contraseña:',show='●',parent=self.root)
            if q!=p:messagebox.showerror('EPBTC','Las contraseñas no coinciden.',parent=self.root);return None
        return p
    def create_wallet(self):
        try:p=self.new_path()
        except ValueError as e:messagebox.showerror('EPBTC',str(e),parent=self.root);return
        if p is None:return
        suite=simpledialog.askinteger('Suite criptográfica','1: ML-DSA-65\n2: SLH-DSA-SHAKE-128f\n3: ML-DSA-87 (predeterminada)\nTodas con Ed25519.',initialvalue=3,minvalue=1,maxvalue=3,parent=self.root)
        if suite is None:return
        pw=self.get_secret(True)
        if pw is None:return
        self.job('Creando bóveda cifrada...',lambda:self.model.create(p,suite,pw),self.reset_wallet)
    def import_role(self):
        if not messagebox.askyesno('Rol económico','Solo credenciales económicas de ensayo 01 o 02; no importar credenciales definitivas ni de autoridad. ¿Continuar?',parent=self.root):return
        pub=filedialog.askopenfilename(parent=self.root,title='Documento público de rol',filetypes=[('JSON','*.json')])
        if not pub:return
        vault=filedialog.askopenfilename(parent=self.root,title='Bóveda cifrada del rol',filetypes=[('GPG','*.gpg')])
        if not vault:return
        try:p=self.new_path()
        except ValueError as e:messagebox.showerror('EPBTC',str(e),parent=self.root);return
        if p is None:return
        pw=self.get_secret()
        if pw is None:return
        self.job('Verificando rol económico...',lambda:self.model.import_role(p,pub,vault,pw),self.reset_wallet)
    def recover(self):
        if self.model.wallet is None:messagebox.showinfo('EPBTC','Primero abre la billetera del respaldo.',parent=self.root);return
        pw=self.get_secret()
        if pw is not None:self.job('Verificando bóveda cifrada...',lambda:self.model.recover(pw),lambda ok:self.finish('Respaldo verificado.' if ok else 'Respaldo no verificado.'))
    def attach(self):
        p=filedialog.askdirectory(parent=self.root,title='Directorio del nodo local en ejecución')
        if p:self.job('Comprobando identidad del nodo...',lambda:self.model.attach(p),lambda _:self.attached())
    def attached(self):
        self.balance=None;self.history=None;self.finish('Nodo local verificado. Actualiza para consultar el saldo.')
    def detach(self):
        self.model.disconnect();self.balance=None;self.finish('Nodo desconectado.')
    def refresh(self):
        if self.model.doc is None or self.model.node is None:
            self.notice='Abre una billetera y conecta un nodo en Configuración.';self.status.configure(text=self.notice);return
        # Discard old balance before requesting a fresh snapshot.
        self.balance=None
        if self.page=='Resumen':self.render()
        self.job('Consultando UTXO confirmados...',self.model.refresh,self.refreshed)
    def refreshed(self,b):
        self.balance=b;self.finish('Saldo consultado en altura '+str(b['snapshot_next_height']-1)+'.')
    def select_index(self):
        p=filedialog.asksaveasfilename(parent=self.root,title='Crear o seleccionar índice local',defaultextension='.sqlite',filetypes=[('SQLite','*.sqlite *.db *.sqlite3')],confirmoverwrite=False)
        if not p:return
        try:self.model.set_index(p)
        except Exception as e:messagebox.showerror('EPBTC',str(e),parent=self.root);return
        self.history=None;self.finish('Índice seleccionado. Sincronízalo en Historial.')
    def sync_history(self):
        if self.model.index is None:
            self.select_index()
            if self.model.index is None:return
        def work():
            self.model.sync_index();return self.model.history()
        self.job('Sincronizando índice local (por lotes)...',work,lambda result:self.history_done(result))
    def history_done(self,result):
        self.history=result;self.finish('Índice local actualizado por lote.')
    def prepare_send(self):
        # Capture all values before worker; Tk is never used outside main thread.
        dest=self.dest.get().strip();amt=self.amount.get().strip();fee=self.fee.get().strip()
        self.job('Preparando transacción sin firmar...',lambda:self.model.prepare(dest,amt,fee),self.confirm_plan)
    def confirm_plan(self,p):
        text=(f"Destino completo:\n{p['destination']}\n\n"
              f"Importe: {p['amount']} EPBTC ({p['amount_polym']} Polym)\n"
              f"Comisión: {p['fee']} EPBTC ({p['fee_polym']} Polym)\n"
              f"Total: {p['total']} EPBTC\nCambio a tu dirección: {p['change']} EPBTC\n"
              f"Entradas: {p['inputs']} · altura candidata: {p['height']}\n\n¿Autorizar firma híbrida?")
        if not messagebox.askyesno('Revisar y firmar · ensayo',text,parent=self.root):self.model.clear_draft();self.finish('Firma cancelada.');return
        pw=self.get_secret()
        if pw is None:self.model.clear_draft();self.finish('Firma cancelada.');return
        self.job('Firmando y verificando en el nodo...',lambda:self.model.sign(pw,authorized=True),self.confirm_broadcast)
    def confirm_broadcast(self,s):
        p=s['summary']
        text=f"El nodo admite la transacción firmada de ensayo.\n\nDestino: {p['destination']}\nTotal: {p['total']} EPBTC\nComisión: {p['fee']} EPBTC\nTXID: {s['txid']}\n\n¿Transmitir ahora? Aún no implica confirmación en bloque."
        if not messagebox.askyesno('Autorizar transmisión · ensayo',text,parent=self.root):self.model.clear_draft();self.finish('Transmisión cancelada.');return
        self.job('Transmitiendo al nodo local...',lambda:self.model.broadcast(approved=True),self.broadcast_done)
    def broadcast_done(self,txid):
        self.outgoing=txid;self.balance=None;self.history=None;self.finish('Aceptada en el nodo; pendiente de confirmación en bloque.')
def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description='Billetera gráfica de ensayo EPBTC (sin valor real)')
    p.add_argument('--wallet');p.add_argument('--node');p.add_argument('--db')
    a=p.parse_args();root=tk.Tk();app=App(root)
    # No implicit connection or scan; preselected data must be verified explicitly.
    if a.wallet or a.node or a.db:
        def load():
            if a.wallet:app.model.open(a.wallet)
            if a.node:app.model.attach(a.node)
            if a.db:app.model.set_index(a.db)
        root.after(200,lambda:app.job('Comprobando datos locales...',load,lambda _:app.reset_wallet(None)))
    root.mainloop()
if __name__=='__main__':
    try:main()
    except (tk.TclError,ImportError) as e:
        raise SystemExit('No se pudo iniciar el escritorio Tk. Ejecuta en una sesión gráfica Linux con python3-tk instalado.') from e
