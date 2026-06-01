import sqlite3
import json
from datetime import datetime

DB_PATH = 'candle.db'

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS formulas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            base_wax REAL NOT NULL,
            container_type TEXT NOT NULL,
            fragrances TEXT NOT NULL,
            active INTEGER DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS batches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            formula_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            production_date TEXT NOT NULL,
            materials TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (formula_id) REFERENCES formulas(id)
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS shipments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_id INTEGER NOT NULL,
            channel TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price INTEGER NOT NULL,
            shipment_date TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (batch_id) REFERENCES batches(id)
        )
    ''')
    
    conn.commit()
    conn.close()

def add_formula(name, base_wax, container_type, fragrances):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO formulas (name, base_wax, container_type, fragrances) VALUES (?, ?, ?, ?)',
        (name, base_wax, container_type, json.dumps(fragrances, ensure_ascii=False))
    )
    conn.commit()
    formula_id = cursor.lastrowid
    conn.close()
    return formula_id

def get_formulas(active_only=False):
    conn = get_connection()
    cursor = conn.cursor()
    if active_only:
        cursor.execute('SELECT * FROM formulas WHERE active = 1 ORDER BY id DESC')
    else:
        cursor.execute('SELECT * FROM formulas ORDER BY id DESC')
    rows = cursor.fetchall()
    conn.close()
    result = []
    for row in rows:
        item = dict(row)
        item['fragrances'] = json.loads(item['fragrances'])
        result.append(item)
    return result

def get_formula(formula_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM formulas WHERE id = ?', (formula_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        item = dict(row)
        item['fragrances'] = json.loads(item['fragrances'])
        return item
    return None

def update_formula_status(formula_id, active):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE formulas SET active = ? WHERE id = ?', (1 if active else 0, formula_id))
    conn.commit()
    conn.close()

def add_batch(formula_id, quantity, production_date):
    formula = get_formula(formula_id)
    if not formula:
        return False, '配方不存在'
    if not formula['active']:
        return False, '配方已停用，无法创建生产批次'
    
    materials = {
        'base_wax': formula['base_wax'] * quantity,
        'fragrances': []
    }
    for frag in formula['fragrances']:
        materials['fragrances'].append({
            'name': frag['name'],
            'amount': frag['amount'] * quantity
        })
    
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO batches (formula_id, quantity, production_date, materials) VALUES (?, ?, ?, ?)',
        (formula_id, quantity, production_date, json.dumps(materials, ensure_ascii=False))
    )
    conn.commit()
    batch_id = cursor.lastrowid
    conn.close()
    return True, batch_id

def get_batches(formula_id=None):
    conn = get_connection()
    cursor = conn.cursor()
    if formula_id:
        cursor.execute('''
            SELECT b.*, f.name as formula_name 
            FROM batches b 
            JOIN formulas f ON b.formula_id = f.id 
            WHERE b.formula_id = ? 
            ORDER BY b.id DESC
        ''', (formula_id,))
    else:
        cursor.execute('''
            SELECT b.*, f.name as formula_name 
            FROM batches b 
            JOIN formulas f ON b.formula_id = f.id 
            ORDER BY b.id DESC
        ''')
    rows = cursor.fetchall()
    conn.close()
    result = []
    for row in rows:
        item = dict(row)
        item['materials'] = json.loads(item['materials'])
        result.append(item)
    return result

def get_batch(batch_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT b.*, f.name as formula_name 
        FROM batches b 
        JOIN formulas f ON b.formula_id = f.id 
        WHERE b.id = ?
    ''', (batch_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        item = dict(row)
        item['materials'] = json.loads(item['materials'])
        return item
    return None

def get_batch_remaining(batch_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT quantity FROM batches WHERE id = ?', (batch_id,))
    batch = cursor.fetchone()
    if not batch:
        return 0
    cursor.execute('SELECT SUM(quantity) as total FROM shipments WHERE batch_id = ?', (batch_id,))
    shipped = cursor.fetchone()
    conn.close()
    shipped_total = shipped['total'] if shipped['total'] else 0
    return batch['quantity'] - shipped_total

def add_shipment(batch_id, channel, quantity, unit_price, shipment_date):
    remaining = get_batch_remaining(batch_id)
    if quantity > remaining:
        return False, f'出货数量超过剩余库存，当前可出货数量为 {remaining} 个'
    
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO shipments (batch_id, channel, quantity, unit_price, shipment_date) VALUES (?, ?, ?, ?, ?)',
        (batch_id, channel, quantity, unit_price, shipment_date)
    )
    conn.commit()
    conn.close()
    return True, cursor.lastrowid

def get_shipments(batch_id=None):
    conn = get_connection()
    cursor = conn.cursor()
    if batch_id:
        cursor.execute('''
            SELECT s.*, f.name as formula_name 
            FROM shipments s 
            JOIN batches b ON s.batch_id = b.id 
            JOIN formulas f ON b.formula_id = f.id 
            WHERE s.batch_id = ? 
            ORDER BY s.id DESC
        ''', (batch_id,))
    else:
        cursor.execute('''
            SELECT s.*, f.name as formula_name, b.production_date 
            FROM shipments s 
            JOIN batches b ON s.batch_id = b.id 
            JOIN formulas f ON b.formula_id = f.id 
            ORDER BY s.id DESC
        ''')
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_formula_batch_stats(formula_id):
    batches = get_batches(formula_id)
    result = []
    for batch in batches:
        shipments = get_shipments(batch['id'])
        total_shipped = sum(s['quantity'] for s in shipments)
        total_revenue = sum(s['quantity'] * s['unit_price'] for s in shipments)
        remaining = get_batch_remaining(batch['id'])
        result.append({
            'batch_id': batch['id'],
            'production_date': batch['production_date'],
            'total_quantity': batch['quantity'],
            'shipped_quantity': total_shipped,
            'remaining_quantity': remaining,
            'revenue': total_revenue
        })
    return result

def get_monthly_channel_summary(year, month):
    conn = get_connection()
    cursor = conn.cursor()
    date_prefix = f'{year}-{month:02d}'
    cursor.execute('''
        SELECT channel, SUM(quantity) as total_quantity, SUM(quantity * unit_price) as total_revenue
        FROM shipments 
        WHERE shipment_date LIKE ?
        GROUP BY channel
    ''', (f'{date_prefix}%',))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]
