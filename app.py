"""Interfaz de escritorio de Tienda Yiyo, basada en las maquetas del proyecto."""
from pathlib import Path
from datetime import date
import os
import sys
import sqlite3
import traceback
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from core import Store, RuleError, money, parse_money

BASE = Path(os.environ.get('YIYO_HOME', Path(__file__).resolve().parent))
BLUE='#203d61'
GREEN='#26795f'
AMBER='#a86c16'
RED='#b23c32'
BG='#f3f5f8'


class App(tk.Tk):
    def __init__(self, home=BASE):
        super().__init__()
        self.home=Path(home)
        self.title('Tienda Yiyo · Control de fiados')
        self.geometry('1150x750')
        self.minsize(1000,680)
        self.configure(bg=BG)
        self.option_add('*Font','{Segoe UI} 12')
        self.store=Store(self.home/'datos'/'yiyo.sqlite3')
        self.actor=self.store.local_operator()
        self.fid=None
        self.style_ui()
        self.protocol('WM_DELETE_WINDOW',self.close)
        self.menu()

    def style_ui(self):
        style=ttk.Style(self)
        style.theme_use('clam')
        style.configure('.',font=('Segoe UI',12),background=BG)
        style.configure('TFrame',background=BG)
        style.configure('TLabel',background=BG,foreground='#26374b')
        style.configure('TButton',padding=(12,7),background=BLUE,foreground='white')
        style.map('TButton',background=[('disabled','#c8ced5'),('active','#355a84')],foreground=[('disabled','#626a75')])
        style.configure('Green.TButton',background=GREEN)
        style.configure('Amber.TButton',background=AMBER)
        style.configure('Red.TButton',background=RED)
        style.configure('Treeview',rowheight=33,background='white',fieldbackground='white',font=('Segoe UI',12))
        style.configure('Treeview.Heading',background=BLUE,foreground='white',font=('Segoe UI',12,'bold'))
        style.map('Treeview',background=[('selected','#dbe8f7')],foreground=[('selected','#142e4e')])
        style.configure('TLabelframe',background=BG)
        style.configure('TLabelframe.Label',background=BG,foreground=BLUE,font=('Segoe UI',12,'bold'))
        style.configure('TEntry',padding=6)
        style.configure('Heading.TLabel',font=('Segoe UI',22,'bold'),foreground=BLUE)

    def report_callback_exception(self,typ,value,tb):
        if isinstance(value,(RuleError,sqlite3.IntegrityError)):
            messagebox.showwarning('Revisa los datos',str(value),parent=self)
        else:
            try:
                (self.home/'error.log').write_text(''.join(traceback.format_exception(typ,value,tb)),encoding='utf-8')
            except OSError:
                pass
            messagebox.showerror('No se pudo completar la acción','No se completó la acción. Revisa que la carpeta permita guardar archivos. El detalle se guardó en error.log.',parent=self)

    def clear(self,title,back=True):
        for w in self.winfo_children():
            w.destroy()
        header=tk.Frame(self,bg=BLUE,height=66)
        header.pack(fill='x')
        tk.Label(header,text=title,bg=BLUE,fg='white',font=('Segoe UI',17,'bold')).pack(side='left',padx=24,pady=17)
        if self.actor:
            tk.Label(header,text='Uso local · Acceso completo',bg=BLUE,fg='white',font=('Segoe UI',12)).pack(side='right',padx=24)
        footer=ttk.Frame(self)
        footer.pack(side='bottom',fill='x',padx=22,pady=10)
        ttk.Label(footer,text='Tienda Yiyo  |  Datos ficticios de demostración  |  Sin conexión',font=('Segoe UI',10)).pack(side='left')
        if back:
            ttk.Button(footer,text='Volver al menú',command=self.menu).pack(side='right')
        self.body=ttk.Frame(self,padding=18)
        self.body.pack(fill='both',expand=True)

    def field(self,parent,label,row,column=0,width=30,value=''):
        ttk.Label(parent,text=label).grid(row=row,column=column,sticky='w',padx=8,pady=(8,3))
        var=tk.StringVar(value=value)
        entry=ttk.Entry(parent,textvariable=var,width=width)
        entry.grid(row=row+1,column=column,sticky='ew',padx=8,pady=(0,8))
        return var,entry

    def menu(self):
        self.fid=None
        self.clear('Menú principal',False)
        rows=self.store.clients()
        total=sum(f['saldo'] for f in rows)
        ttk.Label(self.body,text='Las cuentas de tu tienda, en orden',style='Heading.TLabel').pack(anchor='w')
        ttk.Label(self.body,text=f"Por cobrar: {money(total)}     |     Clientes con deuda: {sum(f['saldo']>0 for f in rows)}").pack(anchor='w',pady=(10,20))
        grid=ttk.Frame(self.body)
        grid.pack(fill='both',expand=True)
        cards=[('Gestionar fiadores','Registrar, consultar, modificar e inactivar clientes.',self.clients_screen,BLUE),
               ('Registrar cargo','Anotar una compra fiada y actualizar el saldo.',lambda:self.movement_screen('Cargo'),GREEN),
               ('Registrar abono','Anotar un pago parcial o total de la deuda.',lambda:self.movement_screen('Abono'),AMBER),
               ('Consultar saldo','Ver saldos, historial y deshacer el último movimiento.',self.history_screen,BLUE)]
        for i,(title,desc,cmd,color) in enumerate(cards):
            card=tk.Frame(grid,bg='white',highlightbackground=color,highlightthickness=1)
            card.grid(row=i//2,column=i%2,sticky='nsew',padx=8,pady=8)
            tk.Frame(card,bg=color,width=5).pack(side='left',fill='y')
            inner=tk.Frame(card,bg='white')
            inner.pack(fill='both',expand=True,padx=20,pady=16)
            tk.Label(inner,text=title,bg='white',fg=color,font=('Segoe UI',16,'bold')).pack(anchor='w')
            tk.Label(inner,text=desc,bg='white',fg='#506174',wraplength=385,justify='left',font=('Segoe UI',12)).pack(anchor='w',pady=8)
            ttk.Button(inner,text='Abrir',command=cmd).pack(anchor='e')
        for i in range(2):
            grid.columnconfigure(i,weight=1)
            grid.rowconfigure(i,weight=1)
        bar=ttk.Frame(self.body)
        bar.pack(fill='x',pady=(18,0))
        if self.actor['rol']=='Propietario':
            ttk.Button(bar,text='Copias de seguridad',command=self.backup_screen).pack(side='left')
        ttk.Button(bar,text='Salir de la aplicación',command=self.close).pack(side='right')

    def table(self,parent,columns,height=6):
        frame=ttk.Frame(parent)
        frame.pack(fill='both',expand=True,pady=8)
        tree=ttk.Treeview(frame,columns=[c[0] for c in columns],show='headings',height=height,selectmode='browse')
        for key,title,width in columns:
            tree.heading(key,text=title)
            tree.column(key,width=width,minwidth=65,anchor='w')
        scrollbar=ttk.Scrollbar(frame,orient='vertical',command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right',fill='y')
        tree.pack(fill='both',expand=True)
        tree.tag_configure('odd',background='#f1f5fa')
        tree.tag_configure('void',foreground='#777777')
        return tree

    def search_clients(self,parent,on_select):
        bar=ttk.Frame(parent)
        bar.pack(fill='x')
        ttk.Label(bar,text='Buscar por documento o nombre:').pack(side='left')
        query=tk.StringVar()
        entry=ttk.Entry(bar,textvariable=query,width=32)
        entry.pack(side='left',padx=10)
        tree=self.table(parent,[('documento','Documento',130),('nombre','Nombre',250),('telefono','Teléfono',140),('estado','Estado',100),('saldo','Saldo pendiente',160)],height=3)
        def fill():
            tree.delete(*tree.get_children())
            for i,f in enumerate(self.store.clients(query.get())):
                tree.insert('', 'end',iid=str(f['id']),values=(f['documento'],f['nombre'],f['telefono'],'Activo' if f['activo'] else 'Inactivo',money(f['saldo'])),tags=('odd',) if i%2 else ())
        ttk.Button(bar,text='Buscar',command=fill).pack(side='left')
        ttk.Button(bar,text='Mostrar todos',command=lambda:(query.set(''),fill())).pack(side='left',padx=8)
        entry.bind('<Return>',lambda e:fill())
        def selected(e=None):
            if tree.selection():
                on_select(int(tree.selection()[0]))
        tree.bind('<<TreeviewSelect>>',selected)
        fill()
        return tree,fill

    def clients_screen(self):
        self.fid=None
        self.clear('Gestión de fiadores')
        bar=ttk.Frame(self.body)
        bar.pack(side='bottom',fill='x',pady=6)
        for text,cmd,style in [('Nuevo',self.new_client,'TButton'),('Guardar cambios',self.save_client,'Green.TButton'),('Inactivar / Reactivar',self.toggle_client,'Red.TButton')]:
            ttk.Button(bar,text=text,command=cmd,style=style).pack(side='left',padx=(0,10))
        self.client_tree,self.refresh_clients=self.search_clients(self.body,self.load_client)
        form=ttk.LabelFrame(self.body,text='Datos del fiador',padding=8)
        form.pack(fill='x',pady=12)
        form.columnconfigure(0,weight=1)
        form.columnconfigure(1,weight=1)
        self.client_fields={}
        for i,(key,label) in enumerate([('documento','Documento *'),('nombre','Nombre completo *'),('direccion','Dirección'),('telefono','Teléfono *')]):
            var,entry=self.field(form,label,(i//2)*2,i%2)
            self.client_fields[key]=var
            if self.actor['rol']!='Propietario':
                entry.configure(state='readonly')
        self.initial_debt_enabled=tk.BooleanVar(value=False)
        self.initial_debt_amount=tk.StringVar(value='')
        self.debt_box=ttk.Frame(form)
        self.debt_box.grid(row=4,column=0,columnspan=2,sticky='ew',padx=8,pady=4)
        ttk.Checkbutton(self.debt_box,text='Añadir deuda inicial (opcional)',variable=self.initial_debt_enabled,
                        command=self.toggle_initial_debt).pack(side='left')
        ttk.Label(self.debt_box,text='Valor COP:').pack(side='left',padx=(16,6))
        self.initial_debt_entry=ttk.Entry(self.debt_box,textvariable=self.initial_debt_amount,width=20,state='disabled')
        self.initial_debt_entry.pack(side='left')
        self.client_state=tk.StringVar(value='Nuevo cliente · Activo · Sin deuda inicial')
        ttk.Label(form,textvariable=self.client_state).grid(row=5,column=0,columnspan=2,sticky='w',padx=8,pady=6)
        ttk.Label(self.body,text='* Obligatorios. Montos sin puntos de miles. Los clientes inactivos pueden abonar.',wraplength=940).pack(anchor='w',pady=6)

    def toggle_initial_debt(self):
        enabled=self.initial_debt_enabled.get()
        self.initial_debt_entry.configure(state='normal' if enabled else 'disabled')
        self.client_state.set('Nuevo cliente · Activo · '+('Deuda inicial con fecha de hoy' if enabled else 'Sin deuda inicial'))
        if enabled:
            self.initial_debt_entry.focus_set()

    def load_client(self,fid):
        f=self.store.client(fid)
        self.fid=fid
        self.debt_box.grid_remove()
        self.initial_debt_enabled.set(False)
        self.initial_debt_amount.set('')
        for key,var in self.client_fields.items():
            var.set(f[key])
        self.client_state.set(('Activo' if f['activo'] else 'Inactivo')+' · Saldo: '+money(f['saldo']))

    def new_client(self):
        self.fid=None
        self.client_tree.selection_remove(self.client_tree.selection())
        for var in self.client_fields.values():
            var.set('')
        self.debt_box.grid()
        self.initial_debt_enabled.set(False)
        self.initial_debt_amount.set('')
        self.toggle_initial_debt()

    def save_client(self):
        debt=0
        if self.fid is None and self.initial_debt_enabled.get():
            debt=parse_money(self.initial_debt_amount.get())
            text=f"Cliente: {self.client_fields['nombre'].get().strip()}\nDocumento: {self.client_fields['documento'].get().strip()}\nDeuda inicial: {money(debt)}\nFecha: {date.today().isoformat()}\n\n¿Los datos y el monto son correctos?"
            if debt>10000000:
                text+='\n\nAviso: supera $ 100.000. Puedes guardar de todos modos.'
            if not messagebox.askyesno('Confirmar cliente y deuda inicial',text,parent=self):
                return
        fid=self.store.save_client(self.actor,self.fid,**{k:v.get() for k,v in self.client_fields.items()},initial_debt=debt)
        self.refresh_clients()
        self.client_tree.selection_set(str(fid))
        self.load_client(fid)
        messagebox.showinfo('Fiador guardado','Cliente y deuda inicial guardados correctamente.' if debt else 'Los datos se guardaron correctamente.',parent=self)

    def toggle_client(self):
        if not self.fid:
            raise RuleError('Selecciona un cliente primero.')
        f=self.store.client(self.fid)
        text=('Inactivar' if f['activo'] else 'Reactivar')+' a '+f['nombre']+'?'
        if f['activo']:
            text+='\nSaldo pendiente: '+money(f['saldo'])+'\nConservará su historial y podrá seguir abonando.'
        if messagebox.askyesno('Cambiar estado',text,parent=self):
            self.store.set_active(self.actor,self.fid,not f['activo'])
            self.refresh_clients()
            self.load_client(self.fid)

    def movement_screen(self,kind,fid=None,prefill=None):
        self.fid=None
        self.kind=kind
        self.clear('Registrar '+kind.lower())
        bar=ttk.Frame(self.body)
        bar.pack(side='bottom',fill='x',pady=8)
        ttk.Button(bar,text='Guardar '+kind.lower(),command=self.save_movement,style='Green.TButton' if kind=='Cargo' else 'Amber.TButton').pack(side='left')
        ttk.Button(bar,text='Limpiar formulario',command=lambda:self.movement_screen(kind)).pack(side='left',padx=10)
        self.warning=tk.StringVar(value='')
        ttk.Label(self.body,textvariable=self.warning,foreground=AMBER,wraplength=940).pack(side='bottom',anchor='w',pady=4)
        self.mov_tree,_=self.search_clients(self.body,self.select_movement_client)
        self.selected_label=tk.StringVar(value='Selecciona un cliente en la tabla.')
        ttk.Label(self.body,textvariable=self.selected_label,font=('Segoe UI',13,'bold'),wraplength=940).pack(anchor='w',pady=8)
        form=ttk.LabelFrame(self.body,text='Datos del '+kind.lower(),padding=10)
        form.pack(fill='x',pady=8)
        self.day,_=self.field(form,'Fecha (AAAA-MM-DD) *',0,0,value=date.today().isoformat(),width=18)
        self.amount,amount_entry=self.field(form,'Valor COP sin puntos de miles *',0,1,width=27)
        self.new_balance=tk.StringVar(value='Nuevo saldo: —')
        ttk.Label(form,textvariable=self.new_balance,font=('Segoe UI',13,'bold')).grid(row=1,column=2,padx=20,sticky='w')
        self.description,_=self.field(form,'Descripción (opcional, máximo 150 caracteres)',2,0,width=38)
        form.columnconfigure(0,weight=1)
        form.columnconfigure(1,weight=1)
        self.amount.trace_add('write',lambda *a:self.preview())
        if fid:
            self.mov_tree.selection_set(str(fid))
            self.mov_tree.see(str(fid))
            self.select_movement_client(fid)
        if prefill:
            self.day.set(prefill['fecha'])
            self.description.set(prefill['descripcion'])
            self.amount.set(f"{prefill['valor']/100:.2f}".replace('.',','))
            amount_entry.focus_set()

    def select_movement_client(self,fid):
        self.fid=fid
        f=self.store.client(fid)
        self.selected_label.set(f"{f['nombre']} · {f['documento']} · {'Activo' if f['activo'] else 'Inactivo'} · Saldo actual: {money(f['saldo'])}")
        self.preview()

    def preview(self):
        self.warning.set('')
        try:
            value=parse_money(self.amount.get())
            f=self.store.client(self.fid)
            new=f['saldo']+(value if self.kind=='Cargo' else -value)
            self.new_balance.set('Nuevo saldo: '+money(new))
            if self.kind=='Cargo' and not f['activo']:
                self.warning.set('Cliente inactivo: no admite cargos nuevos.')
            elif self.kind=='Cargo' and new>10000000:
                self.warning.set('Advertencia informativa: el saldo superará $ 100.000. Puedes guardar el cargo si decides fiar.')
            elif new<0:
                self.warning.set('El abono supera la deuda. Revisa el valor.')
        except RuleError:
            self.new_balance.set('Nuevo saldo: —')

    def save_movement(self):
        if not self.fid:
            raise RuleError('Selecciona el cliente en la tabla.')
        value=parse_money(self.amount.get())
        f=self.store.client(self.fid)
        new=f['saldo']+(value if self.kind=='Cargo' else -value)
        if self.kind=='Abono' and new<0:
            raise RuleError('El abono no puede superar el saldo pendiente.')
        if self.kind=='Cargo' and not f['activo']:
            raise RuleError('No puedes registrar cargos a un cliente inactivo.')
        text=f"Cliente: {f['nombre']} ({f['documento']})\n{self.kind}: {money(value)}\nSaldo anterior: {money(f['saldo'])}\nNuevo saldo: {money(new)}\n\n¿El cliente y el monto son correctos?"
        if self.kind=='Cargo' and new>10000000:
            text+='\n\nAviso: supera la referencia de crédito de $ 100.000. No impide guardar.'
        if messagebox.askyesno('Confirmar movimiento',text,parent=self):
            fid=self.fid
            self.store.add(self.actor,fid,self.kind,self.day.get(),value,self.description.get(),f['saldo'])
            self.history_screen(fid)
            messagebox.showinfo('Movimiento guardado','El saldo se actualizó correctamente.',parent=self)

    def history_screen(self,fid=None):
        self.fid=None
        self.clear('Consultar saldo e historial')
        tree,_=self.search_clients(self.body,self.load_history)
        self.history_label=tk.StringVar(value='Selecciona un cliente para consultar sus movimientos.')
        ttk.Label(self.body,textvariable=self.history_label,font=('Segoe UI',12,'bold')).pack(anchor='w',pady=6)
        self.totals=tk.StringVar(value='Total cargos: —     |     Total abonos: —     |     Saldo pendiente: —')
        ttk.Label(self.body,textvariable=self.totals,font=('Segoe UI',14,'bold'),foreground=BLUE).pack(anchor='w',pady=8)
        self.history_tree=self.table(self.body,[('fecha','Fecha',105),('tipo','Tipo',80),('descripcion','Descripción',260),('valor','Valor COP',135),('usuario','Registrado por',120),('estado','Estado',100)],height=4)
        bar=ttk.Frame(self.body)
        bar.pack(fill='x')
        ttk.Button(bar,text='Registrar cargo',command=lambda:self.go_movement('Cargo')).pack(side='left')
        ttk.Button(bar,text='Registrar abono',command=lambda:self.go_movement('Abono'),style='Amber.TButton').pack(side='left',padx=8)
        undo=ttk.Button(bar,text='Deshacer último movimiento',command=self.undo,style='Red.TButton')
        undo.pack(side='right')
        if self.actor['rol']!='Propietario':
            undo.state(['disabled'])
        if fid:
            tree.selection_set(str(fid))
            tree.see(str(fid))
            self.load_history(fid)

    def load_history(self,fid):
        self.fid=fid
        f=self.store.client(fid)
        self.history_label.set(f"{f['nombre']} · Documento: {f['documento']} · Teléfono: {f['telefono']} · {'Activo' if f['activo'] else 'Inactivo'}")
        self.totals.set(f"Cargos: {money(f['total_cargos'])}     |     Abonos: {money(f['total_abonos'])}     |     Saldo: {money(f['saldo'])}")
        self.history_tree.delete(*self.history_tree.get_children())
        rows=self.store.history(fid)
        for i,m in enumerate(rows):
            self.history_tree.insert('','end',iid=str(m['id']),values=(m['fecha'],m['tipo'],m['descripcion'],money(m['valor']),m['usuario'],'ANULADO' if m['anulado'] else 'Vigente'),tags=('void',) if m['anulado'] else (('odd',) if i%2 else ()))
        if not rows:
            self.history_label.set(self.history_label.get()+' · Sin movimientos')

    def go_movement(self,kind):
        if not self.fid:
            raise RuleError('Selecciona un cliente primero.')
        self.movement_screen(kind,self.fid)

    def undo(self):
        if not self.fid:
            raise RuleError('Selecciona un cliente primero.')
        m=self.store.latest(self.fid)
        if not m:
            raise RuleError('Este cliente no tiene movimientos vigentes para deshacer.')
        f=self.store.client(self.fid)
        if messagebox.askyesno('Deshacer último movimiento',f"{f['nombre']}\n{m['tipo']} de {money(m['valor'])} · {m['fecha']}\n\nSe marcará como anulado y se recalculará el saldo. Después podrás corregirlo y guardarlo de nuevo. ¿Continuar?",parent=self):
            fid=self.fid
            original=self.store.undo(self.actor,fid,m['id'])
            self.movement_screen(original['tipo'],fid,original)
            messagebox.showinfo('Movimiento deshecho','El movimiento anterior quedó anulado. Corrige el formulario y guarda para registrar su reemplazo. Si cancelas, la anulación se conserva.',parent=self)

    def backup_screen(self):
        self.store.authorize(self.actor,owner=True)
        self.clear('Copias de seguridad')
        ttk.Label(self.body,text='Conserva una copia fuera del computador',style='Heading.TLabel').pack(anchor='w',pady=12)
        ttk.Label(self.body,text='Al cerrar, si hubo cambios, se crea una copia local y se conservan las últimas 30.\nPuedes elegir una carpeta en una USB para copiar también allí al cerrar.\nSi la USB no está disponible, la aplicación avisará; la copia local se conserva.',wraplength=970,justify='left').pack(anchor='w',pady=12)
        self.backup_label=tk.StringVar(value='Carpeta externa: '+(self.store.setting('backup_folder') or 'Sin configurar'))
        ttk.Label(self.body,textvariable=self.backup_label,wraplength=970).pack(anchor='w',pady=16)
        ttk.Button(self.body,text='Elegir carpeta externa / USB',command=self.choose_backup_folder).pack(anchor='w',pady=8)
        ttk.Button(self.body,text='Crear copia ahora…',command=self.manual_backup,style='Green.TButton').pack(anchor='w',pady=8)
        ttk.Separator(self.body).pack(fill='x',pady=24)
        ttk.Label(self.body,text='Restaurar reemplaza los datos actuales y vuelve al menú.\nAntes de restaurar se guarda una copia de seguridad del estado actual.',justify='left').pack(anchor='w',pady=8)
        ttk.Button(self.body,text='Restaurar desde una copia…',command=self.restore,style='Red.TButton').pack(anchor='w',pady=8)

    def choose_backup_folder(self):
        path=filedialog.askdirectory(title='Selecciona una carpeta externa',parent=self)
        if path:
            self.store.set_setting(self.actor,'backup_folder',path)
            self.backup_label.set('Carpeta externa: '+path)

    def manual_backup(self):
        folder=filedialog.askdirectory(title='Dónde guardar la copia',parent=self)
        if folder:
            path=self.store.backup(folder)
            messagebox.showinfo('Copia creada',str(path),parent=self)

    def restore(self):
        path=filedialog.askopenfilename(title='Selecciona una copia de Tienda Yiyo',filetypes=[('Copias Yiyo','*.sqlite3')],parent=self)
        if path and messagebox.askyesno('Confirmar restauración','Se reemplazarán los datos actuales por los de la copia seleccionada. ¿Continuar?',parent=self):
            safety=self.store.restore(self.actor,path,self.home/'respaldos_previos')
            self.actor=self.store.local_operator()
            messagebox.showinfo('Restauración completa','Copia previa: '+str(safety)+'\nLos datos se restauraron correctamente.',parent=self)
            self.menu()

    def auto_backup(self):
        if not self.store.dirty:
            return
        external=self.store.setting('backup_folder')
        local=self.home/'respaldos'
        self.store.backup(local)
        files=sorted(local.glob('yiyo_*.sqlite3'))
        for old in files[:-30]:
            old.unlink()
        if external:
            try:
                if not Path(external).is_dir():
                    raise OSError('La carpeta externa no está disponible.')
                self.store.backup(external)
            except OSError:
                messagebox.showwarning('Copia externa pendiente','La copia local se guardó, pero no fue posible guardar en la carpeta externa. Conecta la USB y crea una copia desde el menú.',parent=self)

    def close(self):
        try:
            self.auto_backup()
        except (OSError,sqlite3.Error) as error:
            if not messagebox.askyesno('No se pudo crear el respaldo','Los movimientos ya están guardados, pero falló la copia de seguridad.\n'+str(error)+'\n¿Cerrar de todos modos?',parent=self):
                return
        self.store.db.close()
        self.destroy()


if __name__=='__main__':
    try:
        App().mainloop()
    except Exception:
        text=traceback.format_exc()
        try:
            (BASE/'error_inicio.log').write_text(text,encoding='utf-8')
        except OSError:
            pass
        messagebox.showerror('No se pudo abrir Tienda Yiyo','Copia la carpeta completa a una ubicación donde puedas guardar archivos, como el Escritorio.\n\n'+text.splitlines()[-1])
        sys.exit(1)
