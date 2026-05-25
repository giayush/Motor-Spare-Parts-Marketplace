import sqlite3
import os
from werkzeug.security import generate_password_hash

DATABASE = 'database.db'

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    if not os.path.exists(DATABASE):
        conn = get_db()
        c = conn.cursor()
        c.execute('''CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, 
            username TEXT UNIQUE NOT NULL, 
            password TEXT NOT NULL, 
            role TEXT NOT NULL,
            email TEXT,
            phone TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )''')
        c.execute('''CREATE TABLE products (
            id INTEGER PRIMARY KEY AUTOINCREMENT, 
            seller_id INTEGER, 
            name TEXT NOT NULL, 
            description TEXT, 
            price REAL, 
            image TEXT,
            vehicle_type TEXT, 
            category TEXT, 
            condition TEXT, 
            brand TEXT, 
            location TEXT
        )''')
        c.execute('''CREATE TABLE orders (id INTEGER PRIMARY KEY AUTOINCREMENT, buyer_id INTEGER, name TEXT, address TEXT, total REAL, payment_method TEXT, payment_id TEXT, status TEXT)''')
        c.execute('''CREATE TABLE order_items (id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER, product_id INTEGER, seller_id INTEGER, quantity INTEGER, price REAL)''')
        
        # Default admin
        c.execute('INSERT INTO users (username, password, role) VALUES (?, ?, ?)', 
                  ("admin", generate_password_hash("admin123"), "admin"))
                  
        # Dummy Seller
        c.execute('INSERT INTO users (username, password, role) VALUES (?, ?, ?)', 
                  ("seller_one", generate_password_hash("seller123"), "seller"))
        seller_id = c.lastrowid
        
        # Dummy products
        products = [
            (seller_id, 'Carbon Fiber Helmet X1', 'Premium lightweight helmet.', 12500.00, 'Helmet2.jpg', 'Bike', 'Accessories', 'New', 'Steelbird', 'Mumbai'),
            (seller_id, 'V8 Engine Block', 'Used V8 engine block in good condition.', 45000.00, 'Engine2.jpeg', 'Car', 'Engine', 'Used', 'Ford', 'Delhi'),
            (seller_id, 'Michelin Pilot Sport 4', 'High performance car tire.', 8500.00, 'Tire2.jpeg', 'Car', 'Tires', 'New', 'Michelin', 'Bangalore'),
            (seller_id, 'LED Headlight for Activa', 'Bright white LED for scooty.', 1200.00, 'Headlight2.jpeg', 'Scooty', 'Lighting', 'New', 'Philips', 'Pune'),
            (seller_id, 'Racing Exhaust System', 'Performance exhaust.', 21500.00, 'exhaust2.jpeg', 'Bike', 'Exhaust', 'New', 'Akrapovic', 'Mumbai'),
            (seller_id, 'Sport Brake Pads', 'High friction brake pads.', 2500.00, 'brake2.jpeg', 'Car', 'Brakes', 'New', 'Brembo', 'Delhi'),
            (seller_id, 'Leather Riding Jacket', 'Armor-infused jacket.', 9500.00, 'jacket2.jpeg', 'Bike', 'Accessories', 'New', 'Alpinestars', 'Bangalore'),
            (seller_id, 'Performance Air Filter', 'High flow air filter.', 1800.00, 'filter2.jpeg', 'Car', 'Engine', 'New', 'K&N', 'Chennai')
        ]
        c.executemany('INSERT INTO products (seller_id, name, description, price, image, vehicle_type, category, condition, brand, location) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)', products)
        conn.commit()
        conn.close()

# --- DATABASE QUERY FUNCTIONS ---

def query_db(query, args=(), one=False):
    conn = get_db()
    cur = conn.execute(query, args)
    rv = cur.fetchall()
    conn.commit()
    conn.close()
    return (rv[0] if rv else None) if one else rv

def execute_db(query, args=()):
    conn = get_db()
    cur = conn.cursor()
    cur.execute(query, args)
    lastrowid = cur.lastrowid
    conn.commit()
    conn.close()
    return lastrowid

# User Queries
def get_user_by_username(username):
    return query_db('SELECT * FROM users WHERE username = ?', (username,), one=True)

def get_user_by_id(user_id):
    return query_db('SELECT * FROM users WHERE id = ?', (user_id,), one=True)

def get_user_by_phone(phone):
    return query_db('SELECT * FROM users WHERE phone = ?', (phone,), one=True)

def create_user(username, password, role, email, phone):
    return execute_db('INSERT INTO users (username, password, role, email, phone) VALUES (?, ?, ?, ?, ?)',
                     (username, password, role, email, phone))

def update_user_profile(user_id, username, email, phone, password=None):
    if password:
        execute_db('UPDATE users SET username = ?, email = ?, phone = ?, password = ? WHERE id = ?',
                  (username, email, phone, password, user_id))
    else:
        execute_db('UPDATE users SET username = ?, email = ?, phone = ? WHERE id = ?',
                  (username, email, phone, user_id))

def update_password(user_id, hashed_password):
    execute_db('UPDATE users SET password = ? WHERE id = ?', (hashed_password, user_id))

def get_all_users():
    return query_db('SELECT * FROM users')

# Product Queries
def get_featured_products(limit=3):
    return query_db('SELECT * FROM products LIMIT ?', (limit,))

def get_product_by_id(product_id):
    return query_db('SELECT * FROM products WHERE id = ?', (product_id,), one=True)

def search_products(q='', vehicle_type='', category='', condition=''):
    query = 'SELECT p.*, u.username as seller_name FROM products p JOIN users u ON p.seller_id = u.id WHERE 1=1'
    params = []
    if q:
        query += ' AND (p.name LIKE ? OR p.description LIKE ? OR p.brand LIKE ?)'
        params.extend([f'%{q}%', f'%{q}%', f'%{q}%'])
    if vehicle_type:
        query += ' AND p.vehicle_type = ?'
        params.append(vehicle_type)
    if category:
        query += ' AND p.category = ?'
        params.append(category)
    if condition:
        query += ' AND p.condition = ?'
        params.append(condition)
    return query_db(query, params)


def get_distinct_categories():
    return [r['category'] for r in query_db('SELECT DISTINCT category FROM products')]

def get_products_by_seller(seller_id):
    return query_db('SELECT * FROM products WHERE seller_id = ?', (seller_id,))

def add_product(seller_id, name, description, price, image, vehicle_type, category, condition, brand, location):
    return execute_db('''
        INSERT INTO products (seller_id, name, description, price, image, vehicle_type, category, condition, brand, location) 
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (seller_id, name, description, price, image, vehicle_type, category, condition, brand, location))

def get_all_products_with_sellers():
    return query_db('SELECT p.*, u.username as seller_name FROM products p JOIN users u ON p.seller_id = u.id')

# Admin/Maintenance Queries
def delete_product(product_id):
    execute_db('DELETE FROM products WHERE id = ?', (product_id,))

def delete_user(user_id):
    execute_db('DELETE FROM users WHERE id = ?', (user_id,))

def update_order_status(order_id, status):
    execute_db('UPDATE orders SET status = ? WHERE id = ?', (status, order_id))

def create_order(buyer_id, name, address, total, payment_method, payment_id="", status="Pending"):
    return execute_db('INSERT INTO orders (buyer_id, name, address, total, payment_method, payment_id, status) VALUES (?, ?, ?, ?, ?, ?, ?)', 
                     (buyer_id, name, address, total, payment_method, payment_id, status))

def clear_all_orders():
    execute_db('DELETE FROM order_items')
    execute_db('DELETE FROM orders')


def add_order_item(order_id, product_id, seller_id, quantity, price):
    execute_db('INSERT INTO order_items (order_id, product_id, seller_id, quantity, price) VALUES (?, ?, ?, ?, ?)',
              (order_id, product_id, seller_id, quantity, price))

def get_orders_by_buyer(buyer_id):
    return query_db('SELECT * FROM orders WHERE buyer_id = ? ORDER BY id DESC', (buyer_id,))

def get_sales_by_seller(seller_id):
    return query_db('''
        SELECT oi.*, o.name as buyer_name, o.address as buyer_address, o.status, p.name as product_name
        FROM order_items oi
        JOIN orders o ON oi.order_id = o.id
        JOIN products p ON oi.product_id = p.id
        WHERE oi.seller_id = ?
        ORDER BY o.id DESC
    ''', (seller_id,))

def get_all_orders_with_buyers():
    return query_db('SELECT o.*, u.username as buyer_username FROM orders o JOIN users u ON o.buyer_id = u.id')

def get_admin_buyer_activity():
    return query_db('''
        SELECT 
            u.username as buyer_name, 
            o.id as order_id, 
            p.name as product_name, 
            oi.quantity, 
            (oi.quantity * oi.price) as item_total,
            o.status
        FROM order_items oi
        JOIN orders o ON oi.order_id = o.id
        JOIN products p ON oi.product_id = p.id
        JOIN users u ON o.buyer_id = u.id
        ORDER BY o.id DESC
    ''')

def get_admin_seller_activity():
    return query_db('''
        SELECT 
            u.username as seller_name, 
            p.name as product_name, 
            p.price, 
            p.vehicle_type, 
            p.condition
        FROM products p
        JOIN users u ON p.seller_id = u.id
        ORDER BY p.id DESC
    ''')
