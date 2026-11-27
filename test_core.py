import uuid
import unittest
from pathlib import Path
from datetime import date, timedelta
from core import Store, RuleError, parse_money


class BusinessTests(unittest.TestCase):
    def setUp(self):
        self.root=Path(__file__).parent/'test-runs'/uuid.uuid4().hex
        self.root.mkdir(parents=True)
        self.s=Store(self.root/'test.sqlite3')
        self.owner=self.s.login('dueno','Yiyo2026!')
        self.seller=self.s.login('vendedor','Venta2026!')
        self.day=date.today().isoformat()

    def tearDown(self):
        self.s.db.close()

    def test_login_and_permissions(self):
        with self.assertRaises(RuleError): self.s.login('dueno','mala')
        with self.assertRaises(RuleError): self.s.save_client(self.seller,None,'XYZ','Prueba','','3001111111')
        forged=dict(self.seller,rol='Propietario')
        with self.assertRaises(RuleError): self.s.set_active(forged,1,False)
        m=self.s.add(self.seller,3,'Cargo',self.day,50000)
        with self.assertRaises(RuleError): self.s.undo(self.seller,3,m)
        self.s.change_password(self.owner,'Yiyo2026!','NuevaClave123')
        self.assertEqual(self.s.login('dueno','NuevaClave123')['rol'],'Propietario')

    def test_cents_and_invalid_values(self):
        self.assertEqual(parse_money('10000,35'),1000035)
        self.assertEqual(parse_money('0.01'),1)
        for value in ['0','-1','NaN','Infinity','0,001','1.000,50','abc','10000000000']:
            with self.subTest(value=value),self.assertRaises(RuleError): parse_money(value)

    def test_inactive_client_can_pay_but_not_buy(self):
        self.s.add(self.owner,4,'Abono',self.day,2500000)
        self.assertEqual(self.s.client(4)['saldo'],0)
        with self.assertRaises(RuleError): self.s.add(self.owner,4,'Cargo',self.day,100)
        with self.assertRaises(RuleError): self.s.add(self.owner,4,'Abono',self.day,100)

    def test_credit_limit_is_only_informative(self):
        self.s.add(self.seller,3,'Cargo',self.day,20000000)
        self.assertEqual(self.s.client(3)['saldo'],20000000)
        with self.assertRaises(RuleError): self.s.add(self.seller,3,'Abono',self.day,20000001)
        self.assertEqual(self.s.client(3)['saldo'],20000000)

    def test_undo_preserves_history_and_replacement(self):
        m=self.s.add(self.owner,3,'Cargo',self.day,150000)
        self.s.undo(self.owner,3,m)
        self.assertEqual(self.s.client(3)['saldo'],0)
        self.assertTrue(self.s.history(3)[0]['anulado'])
        self.s.add(self.owner,3,'Cargo',self.day,100000)
        self.assertEqual(self.s.client(3)['saldo'],100000)
        self.assertEqual(len(self.s.history(3)),2)
        with self.assertRaises(RuleError): self.s.undo(self.owner,3,m)

    def test_dates_and_stale_balance(self):
        with self.assertRaises(RuleError): self.s.add(self.owner,3,'Cargo','2026-02-30',100)
        with self.assertRaises(RuleError): self.s.add(self.owner,3,'Cargo',(date.today()+timedelta(days=1)).isoformat(),100)
        self.s.add(self.owner,3,'Cargo',self.day,100)
        with self.assertRaises(RuleError): self.s.add(self.owner,3,'Abono',self.day,100,expected_balance=0)
        self.assertEqual(self.s.client(3)['saldo'],100)

    def test_unique_and_state(self):
        with self.assertRaises(RuleError): self.s.save_client(self.owner,None,'DEMO001','Duplicado','','3001111111')
        fid=self.s.save_client(self.owner,None,'DEMO005','Ana Prueba','','3001111111')
        self.s.set_active(self.owner,fid,False)
        self.s.set_active(self.owner,fid,True)
        self.assertEqual(self.s.client(fid)['activo'],1)

    def test_backup_restore_and_persistence(self):
        baseline=self.s.client(1)['saldo']
        backup=self.s.backup(self.root/'copies')
        self.s.add(self.owner,1,'Cargo',self.day,12345)
        safety=self.s.restore(self.owner,backup,self.root/'before')
        self.assertTrue(safety.exists())
        self.assertEqual(self.s.client(1)['saldo'],baseline)
        again=Store(self.s.path)
        self.assertEqual(again.client(1)['saldo'],baseline)
        again.db.close()
        bad=self.root/'bad.sqlite3'
        bad.write_text('no soy una base de datos')
        with self.assertRaises(RuleError): self.s.restore(self.owner,bad,self.root/'before')
        self.assertEqual(self.s.client(1)['saldo'],baseline)

    def test_new_client_and_initial_debt_are_one_operation(self):
        fid=self.s.save_client(self.owner,None,'NEW01','Cliente inicial','','3001111111',initial_debt=1234567)
        self.assertEqual(self.s.client(fid)['saldo'],1234567)
        rows=self.s.history(fid)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['tipo'],'Cargo')
        self.assertEqual(rows[0]['descripcion'],'Deuda inicial')
        self.assertEqual(rows[0]['fecha'],self.day)
        self.s.undo(self.owner,fid,rows[0]['id'])
        self.assertEqual(self.s.client(fid)['saldo'],0)

    def test_initial_debt_validation_leaves_no_partial_client(self):
        count=len(self.s.clients())
        for amount in [-1,1.5,True,1000000000000]:
            with self.subTest(amount=amount),self.assertRaises(RuleError):
                self.s.save_client(self.owner,None,'BAD','Prueba','','3001111111',initial_debt=amount)
        self.assertEqual(len(self.s.clients()),count)
        with self.assertRaises(RuleError):
            self.s.save_client(self.owner,1,'DEMO001','Carlos','','3001111111',initial_debt=100)
        with self.s.db:
            self.s.db.execute("CREATE TRIGGER no_initial BEFORE INSERT ON movimiento BEGIN SELECT RAISE(ABORT,'Fallo de prueba'); END")
        with self.assertRaises(RuleError):
            self.s.save_client(self.owner,None,'ROLLBACK','Cliente prueba','','3001111111',initial_debt=100)
        self.assertEqual(len(self.s.clients()),count)
        self.assertEqual(len(self.s.clients('ROLLBACK')),0)

    def test_operator_keeps_old_data_and_does_not_need_password(self):
        self.s.change_password(self.owner,'Yiyo2026!','OtraClave123')
        owner=self.s.local_operator()
        self.assertEqual(owner['id'],self.owner['id'])
        self.assertEqual(len(self.s.clients()),4)
        self.assertEqual(self.s.client(1)['saldo'],6750000)
        with self.s.db:
            self.s.db.execute("UPDATE usuario SET activo=0 WHERE rol='Propietario'")
        replacement=self.s.local_operator()
        self.s.authorize(replacement,owner=True)
        self.assertNotEqual(replacement['id'],owner['id'])
        self.assertEqual(self.s.client(1)['saldo'],6750000)


if __name__=='__main__': unittest.main(verbosity=2)
