"""Reglas y persistencia de Tienda Yiyo. Solo biblioteca estándar de Python."""
from pathlib import Path
from datetime import datetime, date
from decimal import Decimal, InvalidOperation
import sqlite3
import hashlib
import secrets
import hmac


class RuleError(Exception):
    pass


def money(cents):
    return '$ ' + f'{cents / 100:,.2f}'.replace(',', '_').replace('.', ',').replace('_', '.')


def parse_money(text):
    """Entrada sin separador de miles: 100000 o 100000,50."""
    try:
        s = text.strip().replace(' ', '')
        if not s or (',' in s and '.' in s):
            raise ValueError()
        d = Decimal(s.replace(',', '.'))
        if not d.is_finite() or d <= 0 or d > Decimal('9999999999.99') or d * 100 != (d * 100).to_integral_value():
            raise ValueError()
        return int(d * 100)
    except (ValueError, InvalidOperation):
        raise RuleError('Escribe un valor mayor que cero, sin puntos de miles y con máximo dos decimales. Ejemplo: 25000 o 25000,50.')


def password_hash(password, salt):
    return hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), 240000).hex()


SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS usuario (
 id INTEGER PRIMARY KEY, nombre TEXT NOT NULL UNIQUE, sal TEXT NOT NULL,
 clave TEXT NOT NULL, rol TEXT NOT NULL CHECK(rol IN ('Propietario','Vendedor')), activo INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS fiador (
 id INTEGER PRIMARY KEY, documento TEXT UNIQUE NOT NULL, nombre TEXT NOT NULL,
 direccion TEXT NOT NULL DEFAULT '', telefono TEXT NOT NULL, activo INTEGER NOT NULL DEFAULT 1 CHECK(activo IN (0,1)));
CREATE TABLE IF NOT EXISTS movimiento (
 id INTEGER PRIMARY KEY, fiador_id INTEGER NOT NULL REFERENCES fiador(id),
 usuario_id INTEGER NOT NULL REFERENCES usuario(id), tipo TEXT NOT NULL CHECK(tipo IN ('Cargo','Abono')),
 fecha TEXT NOT NULL, valor INTEGER NOT NULL CHECK(valor>0), descripcion TEXT NOT NULL DEFAULT '',
 creado TEXT NOT NULL, anulado INTEGER NOT NULL DEFAULT 0 CHECK(anulado IN (0,1)),
 anulado_por INTEGER REFERENCES usuario(id), anulado_en TEXT);
CREATE INDEX IF NOT EXISTS idx_mov_fiador ON movimiento(fiador_id,id);
CREATE TABLE IF NOT EXISTS configuracion (clave TEXT PRIMARY KEY, valor TEXT NOT NULL);
CREATE VIEW IF NOT EXISTS vw_saldo_fiador AS
 SELECT f.*, COALESCE(SUM(CASE WHEN m.anulado=0 AND m.tipo='Cargo' THEN m.valor ELSE 0 END),0) total_cargos,
 COALESCE(SUM(CASE WHEN m.anulado=0 AND m.tipo='Abono' THEN m.valor ELSE 0 END),0) total_abonos,
 COALESCE(SUM(CASE WHEN m.anulado=0 THEN CASE WHEN m.tipo='Cargo' THEN m.valor ELSE -m.valor END ELSE 0 END),0) saldo
 FROM fiador f LEFT JOIN movimiento m ON m.fiador_id=f.id GROUP BY f.id;
"""


class Store:
    def __init__(self, path, seed=True):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.executescript(SCHEMA)
        self.dirty = False
        if seed and not self.db.execute('SELECT 1 FROM usuario').fetchone():
            self.seed()

    def seed(self):
        with self.db:
            for name, password, role in [('dueno', 'Yiyo2026!', 'Propietario'), ('vendedor', 'Venta2026!', 'Vendedor')]:
                salt = secrets.token_hex(16)
                self.db.execute('INSERT INTO usuario(nombre,sal,clave,rol) VALUES(?,?,?,?)', (name,salt,password_hash(password,salt),role))
            for doc, name, address, phone, active in [
                ('DEMO001','Carlos Ramírez','Calle de ejemplo 15','3000000001',1),
                ('DEMO002','Luz Marina Pardo','Carrera de ejemplo 8','3000000002',1),
                ('DEMO003','Paola Gómez','Calle de ejemplo 22','3000000003',1),
                ('DEMO004','Juan Rodríguez','Carrera de ejemplo 10','3000000004',0)]:
                self.db.execute('INSERT INTO fiador(documento,nombre,direccion,telefono,activo) VALUES(?,?,?,?,?)',(doc,name,address,phone,active))
            for fid, kind, value, desc in [(1,'Cargo',5500000,'Compra de víveres'),(1,'Cargo',4250000,'Compra de aseo'),(1,'Abono',3000000,'Pago parcial'),(2,'Cargo',12000000,'Compra de mercado'),(4,'Cargo',2500000,'Saldo de demostración')]:
                self.db.execute('INSERT INTO movimiento(fiador_id,usuario_id,tipo,fecha,valor,descripcion,creado) VALUES(?,1,?,?,?,?,?)',(fid,kind,date.today().isoformat(),value,desc,datetime.now().isoformat(timespec='microseconds')))
        self.dirty = True

    def login(self, name, password):
        row = self.db.execute('SELECT * FROM usuario WHERE nombre=? AND activo=1',(name.strip(),)).fetchone()
        if row and hmac.compare_digest(row['clave'], password_hash(password,row['sal'])):
            return {'id': row['id'], 'nombre': row['nombre'], 'rol': row['rol']}
        raise RuleError('Usuario o contraseña incorrectos.')

    def local_operator(self):
        """Operador interno para uso local sin pantalla de autenticación.

        Conserva las referencias de usuarios de bases anteriores y respaldos.
        No verifica contraseñas ni cambia clientes o movimientos existentes.
        """
        row=self.db.execute("SELECT id,nombre,rol FROM usuario WHERE rol='Propietario' AND activo=1 ORDER BY id LIMIT 1").fetchone()
        if row:
            return dict(row)
        salt=secrets.token_hex(16)
        with self.db:
            uid=self.db.execute('INSERT INTO usuario(nombre,sal,clave,rol) VALUES(?,?,?,?)',
                ('operador_local_'+secrets.token_hex(4),salt,password_hash(secrets.token_hex(32),salt),'Propietario')).lastrowid
        self.dirty=True
        return dict(self.db.execute('SELECT id,nombre,rol FROM usuario WHERE id=?',(uid,)).fetchone())

    def authorize(self, actor, owner=False):
        row = self.db.execute('SELECT * FROM usuario WHERE id=? AND activo=1',(actor['id'],)).fetchone() if actor else None
        if row is None or (owner and row['rol'] != 'Propietario'):
            raise RuleError('Esta acción requiere una cuenta de propietario.' if owner else 'Debes iniciar sesión.')

    def clients(self, term=''):
        s = '%' + term.strip() + '%'
        return self.db.execute('SELECT * FROM vw_saldo_fiador WHERE documento LIKE ? OR nombre LIKE ? ORDER BY nombre',(s,s)).fetchall()

    def client(self, fid):
        row = self.db.execute('SELECT * FROM vw_saldo_fiador WHERE id=?',(fid,)).fetchone()
        if row is None:
            raise RuleError('Cliente no encontrado.')
        return row

    def save_client(self, actor, fid, documento, nombre, direccion, telefono, initial_debt=0):
        self.authorize(actor, owner=True)
        if type(initial_debt) is not int or not 0<=initial_debt<=999999999999:
            raise RuleError('La deuda inicial debe ser un importe válido y no negativo.')
        if fid and initial_debt:
            raise RuleError('La deuda inicial solo se puede añadir al crear un cliente nuevo.')
        documento, nombre, direccion, telefono = [s.strip() for s in (documento,nombre,direccion,telefono)]
        if not documento or not nombre or not telefono:
            raise RuleError('Documento, nombre y teléfono son obligatorios.')
        if len(documento)>20 or len(nombre)>100 or len(direccion)>150 or len(telefono)>15:
            raise RuleError('Máximos: documento 20, nombre 100, dirección 150 y teléfono 15 caracteres.')
        if not all(c.isdigit() or c in '+ -()' for c in telefono) or sum(c.isdigit() for c in telefono)<7:
            raise RuleError('Escribe un teléfono válido con al menos 7 dígitos.')
        try:
            with self.db:
                if fid:
                    self.client(fid)
                    self.db.execute('UPDATE fiador SET documento=?,nombre=?,direccion=?,telefono=? WHERE id=?',(documento,nombre,direccion,telefono,fid))
                else:
                    fid = self.db.execute('INSERT INTO fiador(documento,nombre,direccion,telefono) VALUES(?,?,?,?)',(documento,nombre,direccion,telefono)).lastrowid
                    if initial_debt:
                        self.db.execute('INSERT INTO movimiento(fiador_id,usuario_id,tipo,fecha,valor,descripcion,creado) VALUES(?,?,?,?,?,?,?)',
                            (fid,actor['id'],'Cargo',date.today().isoformat(),initial_debt,'Deuda inicial',datetime.now().isoformat(timespec='microseconds')))
        except sqlite3.IntegrityError:
            raise RuleError('Ya existe un cliente con ese documento.')
        self.dirty = True
        return fid

    def set_active(self, actor, fid, active):
        self.authorize(actor, owner=True)
        self.client(fid)
        with self.db:
            self.db.execute('UPDATE fiador SET activo=? WHERE id=?',(int(active),fid))
        self.dirty = True

    def add(self, actor, fid, kind, day, cents, description='', expected_balance=None):
        self.authorize(actor)
        if kind not in ('Cargo','Abono') or type(cents) is not int or not 0<cents<=999999999999:
            raise RuleError('Movimiento o monto inválido.')
        try:
            parsed = date.fromisoformat(day)
            if parsed.isoformat()!=day or parsed>date.today():
                raise ValueError()
        except ValueError:
            raise RuleError('Usa una fecha válida AAAA-MM-DD que no sea futura.')
        if len(description.strip())>150:
            raise RuleError('La descripción admite máximo 150 caracteres.')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            f = self.client(fid)
            if expected_balance is not None and f['saldo'] != expected_balance:
                raise RuleError('El saldo cambió. Revisa de nuevo antes de confirmar.')
            if kind=='Cargo' and not f['activo']:
                raise RuleError('Un cliente inactivo puede pagar su deuda, pero no recibir cargos nuevos.')
            if kind=='Abono' and cents>f['saldo']:
                raise RuleError('El abono no puede superar el saldo pendiente.')
            mid = self.db.execute('INSERT INTO movimiento(fiador_id,usuario_id,tipo,fecha,valor,descripcion,creado) VALUES(?,?,?,?,?,?,?)',
                                 (fid,actor['id'],kind,day,cents,description.strip(),datetime.now().isoformat(timespec='microseconds'))).lastrowid
        self.dirty=True
        return mid

    def history(self, fid):
        self.client(fid)
        return self.db.execute('SELECT m.*,u.nombre usuario FROM movimiento m JOIN usuario u ON u.id=m.usuario_id WHERE fiador_id=? ORDER BY m.fecha DESC,m.id DESC',(fid,)).fetchall()

    def latest(self, fid):
        return self.db.execute('SELECT * FROM movimiento WHERE fiador_id=? AND anulado=0 ORDER BY id DESC LIMIT 1',(fid,)).fetchone()

    def undo(self, actor, fid, expected_id):
        self.authorize(actor,owner=True)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            m = self.latest(fid)
            if not m or m['id']!=expected_id:
                raise RuleError('El último movimiento cambió. Actualiza la consulta.')
            self.db.execute('UPDATE movimiento SET anulado=1,anulado_por=?,anulado_en=? WHERE id=?',
                            (actor['id'],datetime.now().isoformat(timespec='microseconds'),m['id']))
            if self.client(fid)['saldo']<0:
                raise RuleError('No se puede anular: el saldo quedaría negativo.')
        self.dirty=True
        return dict(m)

    def change_password(self, actor, current, new):
        self.authorize(actor)
        self.login(actor['nombre'],current)
        if len(new)<8 or len(new)>128:
            raise RuleError('La nueva contraseña debe tener entre 8 y 128 caracteres.')
        salt=secrets.token_hex(16)
        with self.db:
            self.db.execute('UPDATE usuario SET sal=?,clave=? WHERE id=?',(salt,password_hash(new,salt),actor['id']))
        self.dirty=True

    def backup(self, folder):
        folder=Path(folder)
        folder.mkdir(parents=True,exist_ok=True)
        path=folder / ('yiyo_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.sqlite3')
        with sqlite3.connect(path) as target:
            self.db.backup(target)
        # La conexión de sqlite no se cierra al salir del bloque de transacción.
        target.close()
        self.dirty=False
        return path

    def restore(self, actor, source, safety_folder):
        self.authorize(actor,owner=True)
        source=Path(source).resolve()
        if source==self.path.resolve() or not source.is_file():
            raise RuleError('Selecciona una copia de seguridad distinta de la base actual.')
        other=None
        try:
            other=sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)
            if other.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
                raise RuleError('La copia está dañada.')
            # Exige el esquema de esta versión y relaciones válidas antes de reemplazar.
            for table, cols in {'usuario':{'id','nombre','sal','clave','rol','activo'},'fiador':{'id','documento','nombre','direccion','telefono','activo'},'movimiento':{'id','fiador_id','usuario_id','tipo','fecha','valor','descripcion','creado','anulado','anulado_por','anulado_en'},'configuracion':{'clave','valor'}}.items():
                actual={r[1] for r in other.execute('PRAGMA table_info('+table+')')}
                if actual!=cols:
                    raise RuleError('La copia no corresponde a esta versión de Tienda Yiyo.')
            if other.execute('PRAGMA foreign_key_check').fetchone() or not other.execute("SELECT 1 FROM usuario WHERE rol='Propietario' AND activo=1").fetchone():
                raise RuleError('La copia contiene datos inconsistentes.')
            other.execute('SELECT id,saldo,total_cargos,total_abonos FROM vw_saldo_fiador').fetchall()
            safety=self.backup(safety_folder)
            other.backup(self.db)
            self.dirty=True
            return safety
        except sqlite3.DatabaseError:
            raise RuleError('El archivo no es una copia válida de Tienda Yiyo.')
        finally:
            if other:
                other.close()

    def setting(self,key,default=''):
        row=self.db.execute('SELECT valor FROM configuracion WHERE clave=?',(key,)).fetchone()
        return row[0] if row else default

    def set_setting(self,actor,key,value):
        self.authorize(actor,owner=True)
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO configuracion VALUES(?,?)',(key,value))
        self.dirty=True
