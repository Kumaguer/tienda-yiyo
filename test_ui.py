"""Pruebas de navegación y formularios con una base desechable."""
from pathlib import Path
from datetime import date
import uuid
import unittest
from unittest.mock import patch
from app import App


class InterfaceTests(unittest.TestCase):
    def setUp(self):
        self.root=Path(__file__).parent/'test-runs'/uuid.uuid4().hex
        self.app=App(self.root)
        self.errors=[]
        self.app.report_callback_exception=lambda *args:self.errors.append(str(args[1]))
        self.app.update()

    def tearDown(self):
        self.app.store.db.close()
        self.app.destroy()

    def test_screens_and_form_workflow(self):
        a=self.app
        self.assertEqual(a.actor['rol'],'Propietario')
        self.assertFalse(hasattr(a,'login_screen'))
        a.clients_screen(); a.update()
        a.new_client(); a.update()
        a.load_client(1); a.update()
        a.movement_screen('Cargo',1); a.update()
        a.amount.set('10000'); a.update()
        self.assertIn('77.500',a.new_balance.get())
        with patch('app.messagebox.askyesno',return_value=True),patch('app.messagebox.showinfo'):
            a.save_movement(); a.update()
            self.assertEqual(a.store.client(1)['saldo'],7750000)
            a.undo(); a.update()
            self.assertEqual(a.store.client(1)['saldo'],6750000)
            self.assertEqual(a.amount.get(),'10000,00')
            a.amount.set('5000')
            a.save_movement(); a.update()
            self.assertEqual(a.store.client(1)['saldo'],7250000)
        a.movement_screen('Abono',4); a.update()
        a.amount.set('25000')
        with patch('app.messagebox.askyesno',return_value=True),patch('app.messagebox.showinfo'):
            a.save_movement(); a.update()
        self.assertEqual(a.store.client(4)['saldo'],0)
        a.backup_screen(); a.update()
        a.menu(); a.update()
        a.auto_backup()
        self.assertTrue(list((self.root/'respaldos').glob('*.sqlite3')))
        self.assertFalse(self.errors,self.errors)

    def test_create_clients_with_optional_debt(self):
        a=self.app
        a.clients_screen(); a.update()
        for var,value in zip(a.client_fields.values(),['NUEVO1','Cliente sin deuda','','3001234567']): var.set(value)
        with patch('app.messagebox.showinfo'):
            a.save_client(); a.update()
        first=a.fid
        self.assertEqual(a.store.client(first)['saldo'],0)
        a.new_client(); a.update()
        for var,value in zip(a.client_fields.values(),['NUEVO2','Cliente con deuda','','3001234567']): var.set(value)
        a.initial_debt_enabled.set(True); a.toggle_initial_debt()
        a.initial_debt_amount.set('150000,50')
        with patch('app.messagebox.askyesno',return_value=False),patch('app.messagebox.showinfo'):
            a.save_client(); a.update()
        self.assertEqual(len(a.store.clients('NUEVO2')),0)
        with patch('app.messagebox.askyesno',return_value=True) as confirm,patch('app.messagebox.showinfo'):
            a.save_client(); a.update()
            self.assertIn('supera',confirm.call_args.args[1])
        second=a.fid
        self.assertEqual(a.store.client(second)['saldo'],15000050)
        self.assertFalse(a.debt_box.winfo_ismapped())
        a.client_fields['nombre'].set('Nombre corregido')
        with patch('app.messagebox.showinfo'):
            a.save_client(); a.update()
        self.assertEqual(len(a.store.history(second)),1)
        a.new_client(); a.update()
        self.assertTrue(a.debt_box.winfo_ismapped())
        self.assertFalse(a.initial_debt_enabled.get())
        self.assertEqual(a.initial_debt_amount.get(),'')
        self.assertFalse(self.errors,self.errors)

    def test_restore_returns_to_menu_without_login(self):
        a=self.app
        backup=a.store.backup(self.root/'old-backup')
        a.store.add(a.actor,1,'Cargo',date.today().isoformat(),100)
        a.backup_screen(); a.update()
        with patch('app.filedialog.askopenfilename',return_value=str(backup)),patch('app.messagebox.askyesno',return_value=True),patch('app.messagebox.showinfo'):
            a.restore(); a.update()
        self.assertEqual(a.store.client(1)['saldo'],6750000)
        self.assertEqual(a.actor['rol'],'Propietario')
        self.assertFalse(hasattr(a,'user'))

    def test_existing_data_and_changed_password_open_directly(self):
        a=self.app
        a.store.change_password(a.actor,'Yiyo2026!','CambioAnterior123')
        a.store.add(a.actor,3,'Cargo',date.today().isoformat(),800)
        a.store.db.close(); a.destroy()
        self.app=App(self.root)
        self.app.update()
        self.assertEqual(self.app.store.client(3)['saldo'],800)
        self.assertEqual(len(self.app.store.clients()),4)
        self.assertEqual(self.app.actor['rol'],'Propietario')

    def test_controls_fit_window(self):
        a=self.app
        def descendants(w):
            for c in w.winfo_children():
                yield c
                yield from descendants(c)
        for width,height in [(1150,750),(1000,680)]:
            a.geometry(f'{width}x{height}')
            for screen in [a.menu,a.clients_screen,lambda:a.movement_screen('Cargo',1),lambda:a.movement_screen('Abono',4),lambda:a.history_screen(1),a.backup_screen]:
                screen(); a.update()
                for w in descendants(a):
                    if w.winfo_class() in ('TButton','TEntry'):
                        x=w.winfo_rootx()-a.winfo_rootx()
                        y=w.winfo_rooty()-a.winfo_rooty()
                        self.assertTrue(w.winfo_ismapped(),(str(w),w.cget('text') if w.winfo_class()=='TButton' else '',screen,width,height))
                        self.assertLessEqual(x+w.winfo_width(),a.winfo_width()+1,(str(w),x,w.winfo_width()))
                        self.assertLessEqual(y+w.winfo_height(),a.winfo_height()+1,(str(w),y,w.winfo_height()))


if __name__=='__main__': unittest.main(verbosity=2)
