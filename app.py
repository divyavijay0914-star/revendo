from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3, random, os, socket
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "revendo123"
# --- ADDED ONLY FOR PHOTO UPLOAD ---
app.config['UPLOAD_FOLDER'] = 'static/uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

def get_db():
    conn = sqlite3.connect('revendo.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.execute('CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE, password TEXT, phone TEXT)')
    conn.execute('CREATE TABLE IF NOT EXISTS products (id INTEGER PRIMARY KEY, name TEXT, price INTEGER, old_price INTEGER, category TEXT, description TEXT, image TEXT, seller TEXT, stock TEXT)')
    conn.execute('CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY, user TEXT, product TEXT, price INTEGER, seller TEXT, status TEXT)')
    conn.execute('CREATE TABLE IF NOT EXISTS complaints (id INTEGER PRIMARY KEY, name TEXT, msg TEXT)')
    count = conn.execute('SELECT COUNT(*) FROM products').fetchone()[0]
    if count == 0:
        defaults = [
            ('HP Laptop - For Students', 14500, 45000, 'Students', 'Best for study and coding. Exchange offer available.', 'https://images.unsplash.com/photo-1496181133206-80ce9b88a853?w=500', 'Revendo Admin', 'Available'),
            ('Gold Necklace - Repair and Sell', 22000, 18000, 'Repair Before Sell', 'Repair first, then sell at higher price. Technician available.', 'https://images.unsplash.com/photo-1515562141207-7a88fb7ce338?w=500', 'Revendo Admin', 'Available'),
            ('Water Pump - For Farmers On Rent', 500, 15000, 'Farmers', 'Rent per day Rs.500. Buying price Rs.8000. For farmers.', 'https://images.unsplash.com/photo-1625246333195-78d9c38ad449?w=500', 'Revendo Admin', 'Available On Rent'),
            ('Sewing Machine - Local Worker', 3500, 9000, 'Local Workers', 'Best for tailors. Free repair service.', 'https://images.unsplash.com/photo-1590736969955-71cc94901144?w=500', 'Revendo Admin', 'Available'),
            ('Old Mobile - E-Waste Recycle', 2500, 12000, 'E-Waste', 'Buy or recycle, Get Green Points.', 'https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?w=500', 'Revendo Admin', 'Available'),
            ('Cycle - Student Exchange', 1800, 6000, 'Students', 'Exchange Offer: Give old cycle, take new one.', 'https://images.unsplash.com/photo-1485965120184-e220f721d03e?w=500', 'Revendo Admin', 'Available'),
        ]
        conn.executemany('INSERT INTO products (name,price,old_price,category,description,image,seller,stock) VALUES (?,?,?,?,?,?,?,?)', defaults)
    conn.commit()
    conn.close()

init_db()

def ai_price_estimate(condition, base_price):
    # AI Price Estimation Logic
    if condition == "excellent":
        return int(base_price * 0.75)
    elif condition == "good":
        return int(base_price * 0.55)
    else:
        return int(base_price * 0.35)

# ---------- MODULE 3 : HOME + SEARCH + CATEGORY FILTER ----------
@app.route('/')
def home():
    search = request.args.get('q', '')
    conn = get_db()
    if search:
        products = conn.execute("SELECT * FROM products WHERE name LIKE ? OR category LIKE ? OR seller LIKE ?", ('%'+search+'%', '%'+search+'%', '%'+search+'%')).fetchall()
    else:
        products = conn.execute('SELECT * FROM products').fetchall()
    conn.close()
    return render_template('index.html', products=products, user=session.get('user'), search=search)

@app.route('/category/<cat>')
def category_page(cat):
    # Filter Products By Category
    conn = get_db()
    products = conn.execute('SELECT * FROM products WHERE category LIKE ?', ('%'+cat+'%',)).fetchall()
    conn.close()
    return render_template('index.html', products=products, user=session.get('user'), search=cat)

# ---------- MODULE 1 : USER MANAGEMENT ----------
@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        try:
            conn = get_db()
            conn.execute('INSERT INTO users (name,email,password,phone) VALUES (?,?,?,?)', (request.form['name'], request.form['email'], request.form['password'], request.form['phone']))
            conn.commit(); conn.close()
            flash('Registration Successful! Now Please Login.')
            return redirect('/login')
        except:
            flash('This Email Is Already Registered!')
    return render_template('register.html')

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        conn = get_db()
        user = conn.execute('SELECT * FROM users WHERE email=? AND password=?', (request.form['email'], request.form['password'])).fetchone()
        conn.close()
        if user:
            session['user'] = user['name']
            session['email'] = user['email']
            return redirect('/')
        else:
            flash('Email Or Password Is Wrong!')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

@app.route('/profile')
def profile():
    if 'user' not in session:
        return redirect('/login')
    conn = get_db()
    my_products = conn.execute('SELECT * FROM products WHERE seller=?', (session['user'],)).fetchall()
    total_members = conn.execute('SELECT COUNT(*) FROM users').fetchone()[0]
    active_sellers = conn.execute('SELECT COUNT(DISTINCT seller) FROM products').fetchone()[0]
    green_points = len(my_products) * 50
    u = conn.execute('SELECT * FROM users WHERE email=?', (session.get('email'),)).fetchone()
    conn.close()
    if u is None:
        u = {'name': session.get('user'), 'email': session.get('email'), 'phone': 'Not Added'}
    return render_template('profile.html', user=session['user'], products=my_products, total_members=total_members, active_sellers=active_sellers, green_points=green_points, u=u)

@app.route('/edit_profile', methods=['GET','POST'])
def edit_profile():
    # Update User Profile - Name And Phone
    if 'user' not in session:
        return redirect('/login')
    conn = get_db()
    if request.method == 'POST':
        conn.execute('UPDATE users SET name=?, phone=? WHERE email=?', (request.form['name'], request.form['phone'], session.get('email')))
        conn.commit(); session['user'] = request.form['name']; conn.close()
        return redirect('/profile')
    u = conn.execute('SELECT * FROM users WHERE email=?', (session.get('email'),)).fetchone()
    conn.close()
    return render_template('edit_profile.html', u=u, user=session.get('user'))

@app.route('/product/<int:pid>')
def product_detail(pid):
    conn = get_db()
    p = conn.execute('SELECT * FROM products WHERE id=?', (pid,)).fetchone()
    conn.close()
    if p is None:
        flash('This Product Not Found / Deleted!')
        return redirect('/')
    old = p['old_price'] if p['old_price'] else p['price']
    ai_price = ai_price_estimate("good", old)
    return render_template('product.html', p=p, ai_price=ai_price, user=session.get('user'))

# ---------- MODULE 2 : PRODUCT MANAGEMENT - ADD / UPDATE / DELETE ----------
@app.route('/add_product', methods=['GET','POST'])
def add_product():
    if 'user' not in session:
        flash('Please Login First!')
        return redirect('/login')
    if request.method == 'POST':
        # --- ADDED ONLY FOR PHOTO UPLOAD ---
        img = request.form.get('image', '')
        if 'photo' in request.files:
            file = request.files['photo']
            if file and file.filename != '':
                filename = secure_filename(file.filename)
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                img = '/static/uploads/' + filename
        if not img:
            img = 'https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=500'
        conn = get_db()
        conn.execute('INSERT INTO products (name,price,old_price,category,description,image,seller,stock) VALUES (?,?,?,?,?,?,?,?)', (request.form['name'], request.form['price'], request.form['price'], request.form['category'], request.form['description'], img, session['user'], 'Available'))
        conn.commit(); conn.close()
        return redirect('/')
    return render_template('add_product.html', user=session.get('user'))

@app.route('/add', methods=['GET','POST'])
def add_page():
    return redirect('/add_product')

@app.route('/edit_product/<int:pid>', methods=['GET','POST'])
def edit_product(pid):
    # Update Product Details
    if 'user' not in session:
        return redirect('/login')
    conn = get_db()
    if request.method == 'POST':
        # --- ADDED ONLY FOR PHOTO UPLOAD ---
        img = request.form.get('image', '')
        if 'photo' in request.files:
            file = request.files['photo']
            if file and file.filename != '':
                filename = secure_filename(file.filename)
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                img = '/static/uploads/' + filename
        if not img:
            old_p = conn.execute('SELECT image FROM products WHERE id=?', (pid,)).fetchone()
            img = old_p['image'] if old_p else 'https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=500'
        conn.execute('UPDATE products SET name=?, price=?, old_price=?, category=?, description=?, image=?, stock=? WHERE id=?',
        (request.form['name'], request.form['price'], request.form['price'], request.form['category'], request.form['description'], img, request.form.get('stock','Available'), pid))
        conn.commit(); conn.close()
        return redirect('/')
    p = conn.execute('SELECT * FROM products WHERE id=?', (pid,)).fetchone()
    conn.close()
    if p is None:
        return redirect('/')
    return render_template('edit_product.html', p=p, user=session.get('user'))

@app.route('/delete_product/<int:pid>')
def delete_product(pid):
    if 'user' not in session:
        return redirect('/login')
    conn = get_db()
    conn.execute('DELETE FROM products WHERE id=?', (pid,))
    conn.commit(); conn.close()
    return redirect('/')

# ---------- MODULE 4 : BUYING AND SELLING - CART / ORDER ----------
@app.route('/add_to_cart/<int:pid>')
def add_to_cart(pid):
    if 'user' not in session:
        return redirect('/login')
    conn = get_db()
    p = conn.execute('SELECT * FROM products WHERE id=?', (pid,)).fetchone()
    if p is None:
        conn.close()
        flash('Product Not Found!')
        return redirect('/')
    conn.execute('INSERT INTO orders (user,product,price,seller,status) VALUES (?,?,?,?,?)', (session['user'], p['name'], p['price'], p['seller'], 'Order Placed'))
    conn.commit(); conn.close()
    return redirect('/my_orders')

@app.route('/buy_now/<int:pid>')
def buy_now(pid):
    if 'user' not in session:
        flash('Please Login First To Buy!')
        return redirect('/login')
    conn = get_db()
    p = conn.execute('SELECT * FROM products WHERE id=?', (pid,)).fetchone()
    if p is None:
        conn.close()
        flash('Product Not Found!')
        return redirect('/')
    conn.execute('INSERT INTO orders (user,product,price,seller,status) VALUES (?,?,?,?,?)', (session['user'], p['name'], p['price'], p['seller'], 'Order Placed'))
    conn.commit(); conn.close()
    flash('Order Placed Successfully!')
    return redirect('/my_orders')

@app.route('/delete_order/<int:oid>')
def delete_order(oid):
    if 'user' not in session:
        return redirect('/login')
    conn = get_db()
    conn.execute('DELETE FROM orders WHERE id=?', (oid,))
    conn.commit(); conn.close()
    return redirect('/my_orders')

@app.route('/my_orders')
def my_orders():
    if 'user' not in session:
        return redirect('/login')
    conn = get_db()
    orders = conn.execute('SELECT * FROM orders WHERE user=?', (session['user'],)).fetchall()
    conn.close()
    return render_template('my_orders.html', orders=orders, user=session.get('user'))

@app.route('/seller_orders')
def seller_orders():
    if 'user' not in session:
        return redirect('/login')
    conn = get_db()
    orders = conn.execute('SELECT * FROM orders WHERE seller=?', (session['user'],)).fetchall()
    conn.close()
    return render_template('seller_orders.html', orders=orders, user=session.get('user'))

@app.route('/orders')
def orders_page():
    if 'user' not in session:
        return redirect('/login')
    return redirect('/my_orders')

@app.route('/cart')
def cart():
    if 'user' not in session:
        return redirect('/login')
    conn = get_db()
    orders = conn.execute('SELECT * FROM orders WHERE user=?', (session['user'],)).fetchall()
    conn.close()
    return render_template('cart.html', orders=orders, user=session.get('user'))

@app.route('/checkout', methods=['GET','POST'])
def checkout():
    # Checkout And Place Order
    if 'user' not in session:
        return redirect('/login')
    if request.method == 'POST':
        flash('Order Placed Successfully! Seller Will Contact You Soon.')
        return redirect('/my_orders')
    return render_template('checkout.html', user=session.get('user'))

@app.route('/tracking')
def tracking():
    if 'user' not in session:
        return redirect('/login')
    conn = get_db()
    orders = conn.execute('SELECT * FROM orders WHERE user=?', (session['user'],)).fetchall()
    conn.close()
    return render_template('tracking.html', orders=orders, user=session.get('user'))

@app.route('/repair')
def repair():
    return render_template('repair.html', user=session.get('user'))

@app.route('/ai_price', methods=['GET','POST'])
def ai_price_page():
    result = None
    if request.method == 'POST':
        base = int(request.form['base'])
        cond = request.form['condition']
        result = ai_price_estimate(cond, base)
    return render_template('ai_price.html', result=result, user=session.get('user'))

# ---------- MODULE 5 : ADMIN AND COMPLAINT MANAGEMENT ----------
@app.route('/admin')
def admin():
    # Admin Dashboard - Manage Users, Products, Orders, Categories And Complaints
    if 'user' not in session:
        return redirect('/login')
    conn = get_db()
    users = conn.execute('SELECT * FROM users').fetchall()
    products = conn.execute('SELECT * FROM products').fetchall()
    orders = conn.execute('SELECT * FROM orders').fetchall()
    complaints = conn.execute('SELECT * FROM complaints').fetchall()
    categories = conn.execute('SELECT DISTINCT category FROM products').fetchall()
    conn.close()
    return render_template('admin.html', users=users, products=products, orders=orders, complaints=complaints, categories=categories, user=session.get('user'))

@app.route('/admin/delete_user/<int:uid>')
def admin_delete_user(uid):
    conn = get_db()
    conn.execute('DELETE FROM users WHERE id=?', (uid,))
    conn.commit(); conn.close()
    return redirect('/admin')

@app.route('/complaint', methods=['GET','POST'])
def complaint():
    if request.method == 'POST':
        conn = get_db()
        conn.execute('INSERT INTO complaints (name,msg) VALUES (?,?)', (request.form['name'], request.form['msg']))
        conn.commit(); conn.close()
        flash('Your Complaint Has Been Received. Admin Will Check Soon!')
        return redirect('/')
    return render_template('complaint.html', user=session.get('user'))

# ---------- IP ADDRESS FOR MOBILE ----------
def get_my_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return "127.0.0.1"

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    my_ip = get_my_ip()
    print("\n" + "="*50)
    print("REVENDO IS RUNNING!")
    print(f"Laptop Link : http://127.0.0.1:{port}")
    print(f"Mobile Link : http://{my_ip}:{port}")
    print("Mobile nalli ee Mobile Link hakri!")
    print("="*50 + "\n")
    app.run(host='0.0.0.0', port=port, debug=True)