#!/usr/bin/env python3
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash, session
import sqlite3
from datetime import datetime
import os
import hashlib
import logging
from functools import wraps
import time

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('stock_manager.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Try to import Waitress for production server
try:
    from waitress import serve
    HAS_WAITRESS = True
except ImportError:
    HAS_WAITRESS = False

app = Flask(__name__)

# Environment variables for production
app.secret_key = os.environ.get('SECRET_KEY', 'your-secret-key-here-change-in-production')
DEBUG_MODE = os.environ.get('DEBUG_MODE', 'False').lower() == 'true'
DB_PATH = os.environ.get('DB_PATH', 'stock.db')
BACKUP_INTERVAL = int(os.environ.get('BACKUP_INTERVAL', '3600'))  # seconds

# Rate limiting storage
rate_limits = {}

def hash_password(password):
    """Hash password using SHA-256"""
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(password, hashed):
    """Verify password against hash"""
    return hashlib.sha256(password.encode()).hexdigest() == hashed

def rate_limit(max_requests=100, window=60):
    """Rate limiting decorator"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            client_ip = request.environ.get('HTTP_X_FORWARDED_FOR', request.remote_addr)
            now = time.time()
            
            if client_ip not in rate_limits:
                rate_limits[client_ip] = []
            
            # Remove old requests outside the window
            rate_limits[client_ip] = [req_time for req_time in rate_limits[client_ip] if now - req_time < window]
            
            if len(rate_limits[client_ip]) >= max_requests:
                logger.warning(f"Rate limit exceeded for IP: {client_ip}")
                return jsonify({'error': 'Rate limit exceeded'}), 429
            
            rate_limits[client_ip].append(now)
            return f(*args, **kwargs)
        return decorated_function
    return decorator

@app.context_processor
def inject_now():
    return {'now': datetime.now()}

# Initialize database
def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS materials (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            barcode TEXT UNIQUE,
            quantity INTEGER DEFAULT 0,
            min_quantity INTEGER DEFAULT 5,
            unit TEXT DEFAULT 'copë',
            category TEXT DEFAULT 'Përgjithshme',
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS usage_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            material_id INTEGER,
            quantity_used INTEGER,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            notes TEXT,
            user_id INTEGER DEFAULT 1,
            FOREIGN KEY (material_id) REFERENCES materials (id)
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            description TEXT
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT DEFAULT 'user',
            full_name TEXT
        )
    ''')
    
    # Insert default admin user
    cursor.execute('SELECT COUNT(*) FROM users WHERE username = "admin"')
    if cursor.fetchone()[0] == 0:
        cursor.execute('INSERT INTO users (username, password, role, full_name) VALUES (?, ?, ?, ?)', 
                      ('admin', 'admin123', 'admin', 'Administrator'))
    
    # Insert default categories
    cursor.execute('SELECT COUNT(*) FROM categories')
    if cursor.fetchone()[0] == 0:
        categories = ['Materiale Ndërtimi', 'Materiale Elektrike', 'Materiale Sanitare', 'Mjetet e Punës', 'Të tjera']
        for cat in categories:
            cursor.execute('INSERT INTO categories (name) VALUES (?)', (cat,))
    
    conn.commit()
    conn.close()

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def backup_database():
    """Create a backup of the database"""
    try:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_file = f'backup_{timestamp}.db'
        
        # Copy database file
        import shutil
        shutil.copy2(DB_PATH, backup_file)
        
        logger.info(f"Database backed up to {backup_file}")
        return backup_file
    except Exception as e:
        logger.error(f"Backup failed: {e}")
        return None

def create_user(username, password, role='user', full_name=''):
    """Create a new user with hashed password"""
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        hashed_password = hash_password(password)
        cursor.execute('''
            INSERT INTO users (username, password, role, full_name) 
            VALUES (?, ?, ?, ?)
        ''', (username, hashed_password, role, full_name))
        
        conn.commit()
        conn.close()
        
        logger.info(f"User {username} created successfully")
        return True
    except Exception as e:
        logger.error(f"Failed to create user {username}: {e}")
        return False

def has_permission(permission):
    """Check if current user has a specific permission"""
    if 'user_id' not in session:
        return False
    
    user_id = session['user_id']
    conn = get_db()
    cursor = conn.cursor()
    
    # Check permission in database
    cursor.execute('''
        SELECT permission_value FROM user_permissions 
        WHERE user_id = ? AND permission_key = ?
    ''', (user_id, permission))
    
    result = cursor.fetchone()
    conn.close()
    
    return result and result[0] if result and result[0] else False

@app.route('/')
def index():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    conn = get_db()
    cursor = conn.cursor()
    
    # Get dashboard stats
    cursor.execute('SELECT COUNT(*) FROM materials')
    total_materials = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(*) FROM materials WHERE quantity < min_quantity AND quantity > 0')
    low_stock = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(*) FROM materials WHERE quantity <= 0')
    out_stock = cursor.fetchone()[0]
    
    # Get recent activity
    cursor.execute('''
        SELECT m.name, ul.quantity_used, ul.timestamp, u.full_name
        FROM usage_log ul
        JOIN materials m ON ul.material_id = m.id
        JOIN users u ON ul.user_id = u.id
        ORDER BY ul.timestamp DESC
        LIMIT 10
    ''')
    recent_activity = cursor.fetchall()
    
    # Get materials that need ordering
    cursor.execute('''
        SELECT name, quantity, min_quantity, unit 
        FROM materials 
        WHERE quantity < min_quantity 
        ORDER BY (min_quantity - quantity) DESC
        LIMIT 5
    ''')
    needed_materials = cursor.fetchall()
    
    conn.close()
    
    return render_template('index.html', 
                         total_materials=total_materials,
                         low_stock=low_stock,
                         out_stock=out_stock,
                         recent_activity=recent_activity,
                         needed_materials=needed_materials)

@app.route('/login', methods=['GET', 'POST'])
@rate_limit(max_requests=10, window=300)  # 10 login attempts per 5 minutes
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM users WHERE username = ?', (username,))
        user = cursor.fetchone()
        conn.close()
        
        if user and verify_password(password, user['password']):
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            logger.info(f"User {username} logged in successfully")
            flash('Login i suksesshëm!', 'success')
            return redirect(url_for('index'))
        else:
            logger.warning(f"Failed login attempt for username: {username}")
            flash('Username ose password i gabuar!', 'error')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/categories')
def categories():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM categories ORDER BY name')
    categories = cursor.fetchall()
    conn.close()
    
    return render_template('categories.html', categories=categories)

@app.route('/add_category', methods=['POST'])
def add_category():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    name = request.form['name'].strip()
    description = request.form.get('description', '').strip()
    
    if name:
        conn = get_db()
        cursor = conn.cursor()
        try:
            cursor.execute('INSERT INTO categories (name, description) VALUES (?, ?)', (name, description))
            conn.commit()
            flash('Kategoria u shtua me sukses!', 'success')
        except sqlite3.IntegrityError:
            flash('Kategoria ekziston tashmë!', 'error')
        finally:
            conn.close()
    
    return redirect(url_for('categories'))

@app.route('/edit_category/<int:category_id>', methods=['GET', 'POST'])
def edit_category(category_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    conn = get_db()
    cursor = conn.cursor()
    
    if request.method == 'POST':
        name = request.form['name'].strip()
        description = request.form.get('description', '').strip()
        
        if name:
            try:
                cursor.execute('UPDATE categories SET name = ?, description = ? WHERE id = ?', 
                             (name, description, category_id))
                conn.commit()
                flash('Kategoria u përditësua me sukses!', 'success')
                return redirect(url_for('categories'))
            except sqlite3.IntegrityError:
                flash('Kategoria ekziston tashmë!', 'error')
    
    cursor.execute('SELECT * FROM categories WHERE id = ?', (category_id,))
    category = cursor.fetchone()
    conn.close()
    
    if not category:
        flash('Kategoria nuk u gjet!', 'error')
        return redirect(url_for('categories'))
    
    return render_template('edit_category.html', category=category)

@app.route('/delete_category/<int:category_id>', methods=['POST'])
def delete_category(category_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    conn = get_db()
    cursor = conn.cursor()
    
    # Check if category has materials
    cursor.execute('SELECT COUNT(*) FROM materials WHERE category = (SELECT name FROM categories WHERE id = ?)', (category_id,))
    materials_count = cursor.fetchone()[0]
    
    if materials_count > 0:
        flash('Nuk mund të fshini kategorinë që ka materiale të lidhura!', 'error')
    else:
        cursor.execute('DELETE FROM categories WHERE id = ?', (category_id,))
        conn.commit()
        flash('Kategoria u fshi me sukses!', 'success')
    
    conn.close()
    return redirect(url_for('categories'))

@app.route('/add_user', methods=['POST'])
def add_user():
    username = request.form['username'].strip()
    password = request.form['password'].strip()
    role = request.form['role']
    full_name = request.form.get('full_name', '').strip()
    
    if username and password:
        if create_user(username, password, role, full_name):
            flash('Përdoruesi u shtua me sukses!', 'success')
        else:
            flash('Gabim gjatë shtimit të përdoruesit!', 'error')
    
    return redirect(url_for('users'))

@app.route('/edit_user/<int:user_id>', methods=['GET', 'POST'])
def edit_user(user_id):
    conn = get_db()
    cursor = conn.cursor()
    
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password'].strip()
        full_name = request.form['full_name'].strip()
        role = request.form['role']
        
        if username:
            try:
                if password:
                    cursor.execute('''
                        UPDATE users 
                        SET username = ?, password = ?, full_name = ?, role = ? 
                        WHERE id = ?
                    ''', (username, password, full_name, role, user_id))
                else:
                    cursor.execute('''
                        UPDATE users 
                        SET username = ?, full_name = ?, role = ? 
                        WHERE id = ?
                    ''', (username, full_name, role, user_id))
                
                conn.commit()
                flash('Përdoruesi u përditësua me sukses!', 'success')
                return redirect(url_for('users'))
            except sqlite3.IntegrityError:
                flash('Username ekziston tashmë!', 'error')
    
    cursor.execute('SELECT * FROM users WHERE id = ?', (user_id,))
    user = cursor.fetchone()
    conn.close()
    
    if not user:
        flash('Përdoruesi nuk u gjet!', 'error')
        return redirect(url_for('users'))
    
    return render_template('edit_user.html', user=user)

@app.route('/delete_user/<int:user_id>', methods=['POST'])
def delete_user(user_id):
    conn = get_db()
    cursor = conn.cursor()
    
    # Don't allow deletion of admin user or yourself
    cursor.execute('SELECT username FROM users WHERE id = ?', (user_id,))
    user = cursor.fetchone()
    
    if not user:
        flash('Përdoruesi nuk u gjet!', 'error')
    elif user['username'] == 'admin':
        flash('Nuk mund të fshini përdoruesin admin!', 'error')
    elif user_id == session.get('user_id'):
        flash('Nuk mund të fshini llogarinë tuaj!', 'error')
    else:
        cursor.execute('DELETE FROM users WHERE id = ?', (user_id,))
        conn.commit()
        flash('Përdoruesi u fshi me sukses!', 'success')
    
    conn.close()
    return redirect(url_for('users'))

@app.route('/orders')
def orders():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT name, quantity, min_quantity, unit 
        FROM materials 
        WHERE quantity < min_quantity 
        ORDER BY (min_quantity - quantity) DESC
    ''')
    needed_materials = cursor.fetchall()
    conn.close()
    
    return render_template('orders.html', needed_materials=needed_materials)

@app.route('/history')
def history():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT m.name, ul.quantity_used, ul.timestamp, ul.notes, u.full_name
        FROM usage_log ul
        JOIN materials m ON ul.material_id = m.id
        JOIN users u ON ul.user_id = u.id
        ORDER BY ul.timestamp DESC
        LIMIT 100
    ''')
    history = cursor.fetchall()
    conn.close()
    
    return render_template('history.html', history=history)

@app.route('/reports')
def reports():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    # Check if user has permission to view reports
    if not has_permission('view_reports'):
        flash('Nuk keni leje për këtë faqe!', 'error')
        return redirect(url_for('index'))
    
    return render_template('reports.html')

@app.route('/api/reports/stock')
def api_report_stock():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT name, barcode, quantity, min_quantity, unit, category, last_updated
        FROM materials 
        ORDER BY category, name
    ''')
    materials = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    return jsonify({
        'materials': materials,
        'total_materials': len(materials),
        'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    })

@app.route('/api/reports/usage')
def api_report_usage():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT ul.timestamp, ul.quantity_used, m.name, m.barcode, u.username
        FROM usage_log ul
        JOIN materials m ON ul.material_id = m.id
        JOIN users u ON ul.user_id = u.id
        ORDER BY ul.timestamp DESC
        LIMIT 100
    ''')
    usage = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    return jsonify({
        'usage': usage,
        'total_usage': len(usage),
        'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    })

@app.route('/api/reports/categories')
def api_report_categories():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT category, COUNT(*) as material_count, SUM(quantity) as total_quantity
        FROM materials 
        GROUP BY category
        ORDER BY category
    ''')
    categories = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    return jsonify({
        'categories': categories,
        'total_categories': len(categories),
        'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    })

@app.route('/api/reports/low_stock')
def api_report_low_stock():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT name, barcode, quantity, min_quantity, unit, category,
               (min_quantity - quantity) as needed
        FROM materials 
        WHERE quantity < min_quantity
        ORDER BY needed DESC
    ''')
    low_stock = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    return jsonify({
        'low_stock': low_stock,
        'total_low_stock': len(low_stock),
        'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    })

@app.route('/users')
def users():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users ORDER BY username')
    users = cursor.fetchall()
    conn.close()
    
    return render_template('users.html', users=users)

@app.route('/permissions')
def permissions():
    return render_template('permissions.html')

@app.route('/settings')
def settings():
    
    return render_template('settings.html')

@app.route('/scan', methods=['GET', 'POST'])
def scan():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    # Check if user has permission to scan
    if not has_permission('scan_barcode'):
        flash('Nuk keni leje për këtë veprim!', 'error')
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        barcode = request.form.get('barcode', '').strip()
        quantity = int(request.form.get('quantity', 1))
        
        if barcode:
            conn = get_db()
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM materials WHERE barcode = ?', (barcode,))
            material = cursor.fetchone()
            
            if material:
                # Update quantity
                cursor.execute('UPDATE materials SET quantity = quantity - ?, last_updated = CURRENT_TIMESTAMP WHERE id = ?', 
                              (quantity, material['id']))
                
                # Log usage
                cursor.execute('INSERT INTO usage_log (material_id, quantity_used, user_id) VALUES (?, ?, ?)', 
                              (material['id'], quantity, session['user_id']))
                
                conn.commit()
                conn.close()
                
                flash(f'U regjistrua përdorimi: {quantity} x {material["name"]}', 'success')
            else:
                flash(f'Material me barkod "{barcode}" nuk u gjet!', 'error')
        
        return redirect(url_for('index'))
    
    return render_template('scan.html')

@app.route('/scan_camera')
def scan_camera():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    return render_template('scan_camera.html')

@app.route('/quick_scan')
def quick_scan():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    return render_template('quick_scan.html')

@app.route('/add_material', methods=['GET', 'POST'])
def add_material():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        name = request.form['name'].strip()
        barcode = request.form['barcode'].strip()
        quantity = int(request.form['quantity'])
        min_quantity = int(request.form['min_quantity'])
        unit = request.form['unit'].strip()
        category = request.form['category']
        
        if name and barcode:
            conn = get_db()
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    INSERT INTO materials (name, barcode, quantity, min_quantity, unit, category)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (name, barcode, quantity, min_quantity, unit, category))
                
                conn.commit()
                conn.close()
                
                flash('Materiali u shtua me sukses!', 'success')
                return redirect(url_for('index'))
            except sqlite3.IntegrityError:
                flash('Barkodi ekziston tashmë!', 'error')
            finally:
                conn.close()
    
    # Get categories for dropdown
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM categories ORDER BY name')
    categories = cursor.fetchall()
    conn.close()
    
    return render_template('add_material.html', categories=categories)

@app.route('/api/materials')
@rate_limit(max_requests=100, window=60)  # 100 requests per minute
def api_materials():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM materials ORDER BY name')
    materials = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    logger.info(f"API materials accessed by user {session.get('username', 'unknown')}")
    return jsonify(materials)

@app.route('/api/users')
def api_users():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users ORDER BY username')
    users = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    return jsonify(users)

@app.route('/edit_material/<int:material_id>', methods=['GET', 'POST'])
def edit_material(material_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    conn = get_db()
    cursor = conn.cursor()
    
    if request.method == 'POST':
        name = request.form['name'].strip()
        barcode = request.form['barcode'].strip()
        quantity = int(request.form['quantity'])
        min_quantity = int(request.form['min_quantity'])
        unit = request.form['unit'].strip()
        category = request.form['category']
        
        if name and barcode:
            try:
                cursor.execute('''
                    UPDATE materials 
                    SET name = ?, barcode = ?, quantity = ?, min_quantity = ?, unit = ?, category = ?, last_updated = CURRENT_TIMESTAMP
                    WHERE id = ?
                ''', (name, barcode, quantity, min_quantity, unit, category, material_id))
                
                conn.commit()
                flash('Materiali u përditësua me sukses!', 'success')
                return redirect(url_for('index'))
            except sqlite3.IntegrityError:
                flash('Barkodi ekziston tashmë!', 'error')
    
    # Get material details
    cursor.execute('SELECT * FROM materials WHERE id = ?', (material_id,))
    material = cursor.fetchone()
    
    # Get categories
    cursor.execute('SELECT * FROM categories ORDER BY name')
    categories = cursor.fetchall()
    
    conn.close()
    
    if not material:
        flash('Materiali nuk u gjet!', 'error')
        return redirect(url_for('index'))
    
    return render_template('edit_material.html', material=material, categories=categories)

@app.route('/delete_material/<int:material_id>', methods=['POST'])
def delete_material(material_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    conn = get_db()
    cursor = conn.cursor()
    
    # Check if material has usage logs
    cursor.execute('SELECT COUNT(*) FROM usage_log WHERE material_id = ?', (material_id,))
    usage_count = cursor.fetchone()[0]
    
    if usage_count > 0:
        cursor.execute('UPDATE materials SET quantity = 0 WHERE id = ?', (material_id,))
        message = 'Materiali u fshi nga stoku (mbeti në historik)'
    else:
        cursor.execute('DELETE FROM materials WHERE id = ?', (material_id,))
        message = 'Materiali u fshi plotësisht'
    
    conn.commit()
    conn.close()
    
    flash(message, 'success')
    return redirect(url_for('index'))

@app.route('/materials')
def materials_list():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM materials ORDER BY name')
    materials = cursor.fetchall()
    conn.close()
    
    return render_template('materials_list.html', materials=materials)

@app.route('/api/generate_order')
def api_generate_order():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT name, quantity, min_quantity, unit 
        FROM materials 
        WHERE quantity < min_quantity 
        ORDER BY (min_quantity - quantity) DESC
    ''')
    
    materials = cursor.fetchall()
    
    if not materials:
        return jsonify({'message': 'Nuk ka materiale për porositë'})
    
    order_list = "LISTË POROSIE - " + datetime.now().strftime("%d/%m/%Y %H:%M") + "\n"
    order_list += "=" * 50 + "\n\n"
    
    for material in materials:
        needed = material['min_quantity'] - material['quantity']
        order_list += f"{material['name']}: {needed} {material['unit']} (Aktuale: {material['quantity']}, Min: {material['min_quantity']})\n"
    
    # Save to file
    filename = f"porosi_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    with open(filename, "w") as f:
        f.write(order_list)
    
    conn.close()
    
    return jsonify({'message': f'Lista e porosisë u ruajt në: {filename}', 'filename': filename})

# Backup scheduler
import threading
import time

def backup_scheduler():
    """Run backup scheduler in background"""
    while True:
        time.sleep(BACKUP_INTERVAL)
        backup_database()

if __name__ == '__main__':
    init_db()
    
    # Start backup scheduler
    backup_thread = threading.Thread(target=backup_scheduler, daemon=True)
    backup_thread.start()
    logger.info("Backup scheduler started")
    
    import argparse
    parser = argparse.ArgumentParser(description='Stock Manager Server')
    parser.add_argument('--no-ssl', action='store_true', help='Disable SSL (use HTTP)')
    args = parser.parse_args()
    
    # Check for SSL certificates
    cert_file = 'server.crt'
    key_file = 'server.key'
    
    logger.info(f"Starting Stock Manager with DEBUG_MODE={DEBUG_MODE}")
    logger.info(f"Database path: {DB_PATH}")
    logger.info(f"Backup interval: {BACKUP_INTERVAL} seconds")
    
    if args.no_ssl:
        logger.info("Starting HTTP server (no SSL)...")
        logger.info("Access the app at: http://localhost:5000")
        logger.info("For localtunnel/ngrok: Use the provided HTTPS URL")
        app.run(host='0.0.0.0', port=5000, debug=DEBUG_MODE, threaded=True)
    elif os.path.exists(cert_file) and os.path.exists(key_file):
        logger.info("Starting HTTPS server...")
        logger.info("Access the app at: https://localhost:5000")
        logger.info("Note: First load may be slow due to SSL handshake.")
        
        # Use optimized Flask SSL configuration
        app.run(host='0.0.0.0', port=5000, debug=DEBUG_MODE, 
                ssl_context=(cert_file, key_file), 
                threaded=True, 
                use_reloader=False)  # Disable reloader for better performance
    else:
        logger.info("SSL certificates not found. Starting HTTP server...")
        logger.info("Access the app at: http://localhost:5000")
        logger.info("For localtunnel/ngrok: Use the provided HTTPS URL")
        app.run(host='0.0.0.0', port=5000, debug=DEBUG_MODE, threaded=True)
