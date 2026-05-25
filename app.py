from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import os
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import database
import razorpay
import qrcode
import random
import smtplib
import ssl
from datetime import datetime, timezone
from email.message import EmailMessage

# Load environment variables from .env file
load_dotenv(override=True)

# Initialize Razorpay client using environment variables
RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID")
RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET")

razorpay_client = razorpay.Client(
    auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET)
)

# Flag to check if Razorpay is properly configured
RAZORPAY_CONFIGURED = bool(RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET)

# Email OTP credentials – loaded from .env, never hardcoded
EMAIL_ADDRESS = os.getenv("EMAIL_ADDRESS")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")
EMAIL_CONFIGURED = bool(EMAIL_ADDRESS and EMAIL_PASSWORD)

# Debug: confirm credential loading status at startup
print("Razorpay Key Loaded:", bool(RAZORPAY_KEY_ID))
print("Razorpay Secret Loaded:", bool(RAZORPAY_KEY_SECRET))
print("Email configured:", bool(EMAIL_ADDRESS and EMAIL_PASSWORD))

app = Flask(__name__)
app.secret_key ='change_this_to_a_long_random_college_project_key_2026'

# Initialize DB on start
database.init_db()

@app.before_request
def ensure_cart():
    if 'cart' not in session:
        
        session['cart'] = {}

# Decorators for auth

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("Please log in to access this page.", "error")
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def role_required(role):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if session.get('role') != role:
                flash("Access Denied: Unauthorized role.", "error")
                return redirect(url_for('index'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# ---- PUBLIC ROUTES ----
@app.route('/')
def index():
    featured = database.get_featured_products(3)
    return render_template('index.html', featured_products=featured)

@app.route('/products')
def products():
    q = request.args.get('q', '')
    v_type = request.args.get('vehicle_type', '')
    cat = request.args.get('category', '')
    cond = request.args.get('condition', '')
    
    parts = database.search_products(q, v_type, cat, cond)
    categories = database.get_distinct_categories()
    
    return render_template('products.html', products=parts, categories=categories)

# ---- AUTH ROUTES ----
@app.route('/login', methods=('GET', 'POST'))
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = database.get_user_by_username(username)
        
        if user is None or not check_password_hash(user['password'], password):
            flash('Invalid username or password.', 'error')
        else:
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            flash(f"Welcome back, {user['username']}!", 'success')
            if user['role'] == 'admin':
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('index'))

            
    return render_template('login.html')

@app.route('/user/<username>')
def user_profile(username):
    user = database.get_user_by_username(username)
    if not user:
        flash("User not found.", "error")
        return redirect(url_for('products'))
        
    listings = database.get_products_by_seller(user['id'])
    return render_template('user_profile.html', profile_user=user, listings=listings)

# ── Email OTP helpers ────────────────────────────────────────────────────────

def _generate_otp():
    """Return a random 6-digit string."""
    return str(random.randint(100000, 999999))


def send_otp_email(receiver_email, otp):
    try:
        msg = EmailMessage()
        msg["Subject"] = "MotoSpare OTP Verification"
        msg["From"] = EMAIL_ADDRESS
        msg["To"] = receiver_email
        msg.set_content(
            f"Your MotoSpare verification OTP is: {otp}\n\n"
            "This OTP is valid for 5 minutes.\n"
            "If you did not request this, please ignore this email."
        )

        context = ssl.create_default_context()
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context) as smtp:
            smtp.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
            smtp.send_message(msg)
        return True
    except Exception as e:
        print("SMTP Error:", e)
        return False


# ── Registration with OTP ─────────────────────────────────────────────────────

@app.route('/register', methods=('GET', 'POST'))
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        email    = request.form['email']
        phone    = request.form['phone']
        role     = request.form.get('role', 'buyer')

        # Check for duplicate username before sending OTP
        if database.get_user_by_username(username):
            flash(f"Username '{username}' is already taken.", "error")
            return render_template('register.html')

        # Generate OTP and cache registration data in session
        otp = _generate_otp()
        session['pending_registration'] = {
            'username': username,
            'password': generate_password_hash(password),
            'email':    email,
            'phone':    phone,
            'role':     role,
        }
        session['otp']            = otp
        session['otp_created_at'] = datetime.now(timezone.utc).isoformat()
        # Force Flask to serialise the updated session (nested dict mutation fix)
        session.modified = True

        if EMAIL_CONFIGURED:
            sent = send_otp_email(email, otp)
            if sent:
                flash(f"A verification code has been sent to {email}.", "success")
            else:
                flash("SMTP Authentication Failed: Please check your Gmail App Password.", "error")
        else:
            flash("Email verification service unavailable", "error")

        return redirect(url_for('verify_otp'))

    return render_template('register.html')


@app.route('/verify_otp', methods=['GET', 'POST'])
def verify_otp():
    pending = session.get('pending_registration')
    if not pending:
        flash("No pending registration found. Please register first.", "error")
        return redirect(url_for('register'))

    if request.method == 'POST':
        entered_otp     = request.form.get('otp', '').strip()
        stored_otp      = session.get('otp')
        otp_created_at  = session.get('otp_created_at')

        # Check expiry (5 minutes)
        if otp_created_at:
            created = datetime.fromisoformat(otp_created_at)
            elapsed = (datetime.now(timezone.utc) - created).total_seconds()
            if elapsed > 300:
                session.pop('otp', None)
                session.pop('otp_created_at', None)
                flash("OTP expired. Please request a new one.", "error")
                return render_template('verify_otp.html', email=pending['email'])

        if entered_otp == stored_otp:
            try:
                database.create_user(
                    pending['username'],
                    pending['password'],  # already hashed during /register POST
                    pending['role'],
                    pending['email'],
                    pending['phone'],
                )
                print(f"User registered successfully: {pending['username']}")
            except Exception as e:
                print(f"Registration insertion error for '{pending['username']}': {e}")
                flash("Account creation failed – username may already exist.", "error")
                return redirect(url_for('register'))

            # Clean up session
            session.pop('pending_registration', None)
            session.pop('otp', None)
            session.pop('otp_created_at', None)

            flash("Account verified successfully! Please log in.", "success")
            return redirect(url_for('login'))
        else:
            flash("Invalid OTP. Please try again.", "error")

    return render_template('verify_otp.html', email=pending['email'])


@app.route('/resend_otp', methods=['POST'])
def resend_otp():
    pending = session.get('pending_registration')
    if not pending:
        flash("Session expired. Please register again.", "error")
        return redirect(url_for('register'))

    otp = _generate_otp()
    session['otp']            = otp
    session['otp_created_at'] = datetime.now(timezone.utc).isoformat()

    if EMAIL_CONFIGURED:
        sent = send_otp_email(pending['email'], otp)
        if sent:
            flash("A new OTP has been sent to your email.", "success")
        else:
            flash("SMTP Authentication Failed: Please check your Gmail App Password.", "error")
    else:
        flash("Email verification service unavailable", "error")

    return redirect(url_for('verify_otp'))

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    user = database.get_user_by_id(session['user_id'])
    
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        phone = request.form['phone']
        new_password = request.form.get('new_password')
        
        try:
            if new_password:
                database.update_user_profile(session['user_id'], username, email, phone, generate_password_hash(new_password))
            else:
                database.update_user_profile(session['user_id'], username, email, phone)
            session['username'] = username
            flash("Profile updated successfully!", "success")
            return redirect(url_for('profile'))
        except Exception:
            flash("Username already taken.", "error")
    
    return render_template('profile.html', user=user)

@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        phone = request.form['phone']
        user = database.get_user_by_phone(phone)
        
        if user:
            flash("User verified. Please set your new password.", "success")
            return redirect(url_for('reset_password', user_id=user['id']))
        else:
            flash("Phone number not found.", "error")
            
    return render_template('forgot_password.html')

@app.route('/reset_password/<int:user_id>', methods=['GET', 'POST'])
def reset_password(user_id):
    if request.method == 'POST':
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        
        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return redirect(url_for('reset_password', user_id=user_id))
            
        database.update_password(user_id, generate_password_hash(password))
        flash("Password reset successfully! Please login.", "success")
        return redirect(url_for('login'))
        
    return render_template('reset_password.html', user_id=user_id)

@app.route('/logout')
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for('index'))

@app.route('/change_password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'POST':
        current_password = request.form.get('current_password', '')
        new_password     = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')

        # Always resolve the account from the session — never from form data
        uid  = session['user_id']
        user = database.get_user_by_id(uid)

        if user is None:
            flash("Session error. Please log in again.", "error")
            return redirect(url_for('login'))

        # Verify current password belongs to the logged-in user
        if not check_password_hash(user['password'], current_password):
            flash("Current password is incorrect.", "error")
            return redirect(url_for('change_password'))

        # Ensure new passwords match
        if new_password != confirm_password:
            flash("New passwords do not match.", "error")
            return redirect(url_for('change_password'))

        if len(new_password) < 6:
            flash("New password must be at least 6 characters.", "error")
            return redirect(url_for('change_password'))

        # Update only the session owner's account using existing hash + DB helper
        database.update_password(uid, generate_password_hash(new_password))
        flash("Password changed successfully!", "success")
        return redirect(url_for('profile'))

    return render_template('change_password.html')


# ---- SHOPPING CART & BUYER ROUTES ----
@app.route('/cart')
@login_required
def cart():
    cart_sess = session.get('cart', {})
    products_in_cart = []
    total = 0
    for prod_id, quantity in cart_sess.items():
        product = database.get_product_by_id(prod_id)
        if product:
            subtotal = product['price'] * quantity
            products_in_cart.append({
                'product': product,
                'quantity': quantity,
                'subtotal': subtotal
            })
            total += subtotal
    return render_template('cart.html', cart_items=products_in_cart, total=total)

@app.route('/add_to_cart/<int:product_id>')
@login_required
def add_to_cart(product_id):
    if session.get('role') == 'admin':
        flash("Admins cannot purchase items.", "error")
        return redirect(url_for('products'))
        
    cart_sess = session.get('cart', {})
    if str(product_id) not in cart_sess:
        cart_sess[str(product_id)] = 1
        session['cart'] = cart_sess
        flash("Item added to cart.", "success")
    else:
        flash("Item is already in your cart.", "info")
    return redirect(request.referrer or url_for('products'))

@app.route('/remove_from_cart/<int:product_id>')
@login_required
def remove_from_cart(product_id):
    cart_sess = session.get('cart', {})
    if str(product_id) in cart_sess:
        del cart_sess[str(product_id)]
    session['cart'] = cart_sess
    return redirect(url_for('cart'))

@app.route('/cancel_order/<int:order_id>')
@login_required
def cancel_order(order_id):
    order = database.query_db('SELECT * FROM orders WHERE id = ?', (order_id,), one=True)
    if order and order['buyer_id'] == session['user_id'] and order['status'] == 'Pending':
        database.update_order_status(order_id, 'Cancelled')
        flash("Order has been cancelled.", "success")
    else:
        flash("Unable to cancel this order.", "error")
    return redirect(url_for('orders'))


@app.route('/create_payment_order', methods=['POST'])
@login_required
def create_payment_order():
    cart_sess = session.get('cart', {})
    total = 0
    for prod_id, quantity in cart_sess.items():
        product = database.get_product_by_id(prod_id)
        if product:
            total += product['price'] * quantity
            
    if total <= 0:
        return {"error": "Invalid amount"}, 400

    try:
        order = razorpay_client.order.create({
            "amount": int(total * 100),
            "currency": "INR",
            "payment_capture": 1
        })
        return jsonify({
            "order_id": order["id"],
            "key": RAZORPAY_KEY_ID
        })
    except Exception as e:
        print("Razorpay authentication failed. Check API keys or environment variables.")
        return {"error": str(e)}, 500

@app.route('/generate_qr_payment', methods=['POST'])
@login_required
def generate_qr_payment():
    cart_sess = session.get('cart', {})
    total = 0
    for prod_id, quantity in cart_sess.items():
        product = database.get_product_by_id(prod_id)
        if product:
            total += product['price'] * quantity
            
    if total <= 0:
        return {"error": "Invalid amount or empty cart"}, 400

    # Generate UPI Payment Link
    # upi://pay?pa=demo@upi&pn=MotoSpare&am=TOTAL&cu=INR
    upi_link = f"upi://pay?pa={RAZORPAY_KEY_ID}@upi&pn=MotoSpare&am={total}&cu=INR"
    
    try:
        # Create QR code
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(upi_link)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        
        # Save to static directory
        qr_path = os.path.join(app.root_path, 'static', 'qr_payment.png')
        img.save(qr_path)
        
        # We can still use a unique ID for simulation purposes
        import uuid
        import time
        session['pending_qr_id'] = str(uuid.uuid4())
        session['qr_creation_time'] = time.time()
        
        return {
            "qr_url": "/static/qr_payment.png",
            "amount": total
        }
    except Exception as e:
        return {"error": str(e)}, 500

@app.route('/check_payment_status', methods=['GET'])
@login_required
def check_payment_status():
    qr_id = session.get('pending_qr_id')
    if not qr_id:
        return {"status": "not_found"}, 404
        
    # FOR DEMO PURPOSES: Simulate a 5-second wait before marking as Paid
    # In a real app, you would check a database or webhook for actual payment
    import time
    creation_time = session.get('qr_creation_time', 0)
    if time.time() - creation_time > 5:
        return {"status": "Paid", "payment_id": "SIMULATED_" + qr_id}
    
    return {"status": "Pending"}

@app.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    if session.get('role') == 'admin':
        flash("Admins cannot perform checkout.", "error")
        return redirect(url_for('products'))

    cart_sess = session.get('cart', {})
    if not cart_sess:
        flash("Your cart is empty.", "error")
        return redirect(url_for('products'))

    total = 0
    items_to_process = []
    for prod_id, quantity in cart_sess.items():
        product = database.get_product_by_id(prod_id)
        if product:
            total += product['price'] * quantity
            items_to_process.append((product, quantity))

    if request.method == 'POST':
        name = request.form['name']
        address = request.form['address']
        payment_method = request.form.get('payment_method')
        
        # Determine payment_id and status based on method
        status = "Pending"
        payment_id = ""
        
        if payment_method == 'ONLINE':
            payment_id = request.form.get('razorpay_payment_id')
            if not payment_id:
                flash("Razorpay payment verification failed.", "error")
                return redirect(url_for('checkout'))
            status = "Paid"
        elif payment_method == 'UPI_QR':
            payment_id = request.form.get('payment_id') # From QR polling
            if not payment_id:
                flash("QR payment verification failed.", "error")
                return redirect(url_for('checkout'))
            status = "Paid"
        
        # Step 1: Create the order record
        order_id = database.create_order(session['user_id'], name, address, total, payment_method, payment_id, status)
        
        # Step 2: Add all items from cart to order_items table
        if order_id:
            for product, qty in items_to_process:
                database.add_order_item(order_id, product['id'], product['seller_id'], qty, product['price'])
                           
        # Step 3: Clear cart and show success
        session.pop('cart', None)
        session.pop('pending_qr_id', None)
        session.pop('qr_creation_time', None)
        
        success_msg = "Order placed successfully! Please pay on delivery." if payment_method == 'COD' else "Payment Successful! Order placed successfully."
        flash(success_msg, "success")
        return redirect(url_for('orders'))

    return render_template(
        'checkout.html',
        total=total,
        razorpay_enabled=RAZORPAY_CONFIGURED,
        razorpay_key_id=RAZORPAY_KEY_ID or ""
    )

@app.route('/orders')
@login_required
def orders():
    if session.get('role') == 'admin':
        return redirect(url_for('admin_dashboard'))
    user_orders = database.get_orders_by_buyer(session['user_id'])
    return render_template('orders.html', orders=user_orders)

# ---- SELLER ROUTES ----
@app.route('/seller_dashboard')
@login_required
@role_required('seller')
def seller_dashboard():
    my_products = database.get_products_by_seller(session['user_id'])
    my_sales = database.get_sales_by_seller(session['user_id'])
    return render_template('seller_dashboard.html', products=my_products, sales=my_sales)

@app.route('/add_product', methods=['POST'])
@login_required
@role_required('seller')
def add_product():

    name = request.form['name']
    description = request.form['description']
    price = request.form['price']
    v_type = request.form['vehicle_type']
    category = request.form['category']
    condition = request.form['condition']
    brand = request.form['brand']
    location = request.form['location']
    
    database.add_product(session['user_id'], name, description, float(price), 'custom_part.jpg', v_type, category, condition, brand, location)
    flash("Product added successfully!", "success")
    return redirect(url_for('seller_dashboard'))


@app.route('/delete_product/<int:product_id>')
@login_required
def delete_product(product_id):
    # Ensure person is seller of product or admin
    product = database.get_product_by_id(product_id)
    if not product:
        flash("Product not found.", "error")
        return redirect(request.referrer)
    
    if session['role'] == 'admin' or product['seller_id'] == session['user_id']:
        database.delete_product(product_id)
        flash("Product listing removed.", "success")
    else:
        flash("Unauthorized action.", "error")
    return redirect(request.referrer)

# ---- ADMIN ROUTES ----
@app.route('/admin_dashboard')
@login_required
@role_required('admin')
def admin_dashboard():
    users = database.get_all_users()
    all_products = database.get_all_products_with_sellers()
    all_orders = database.get_all_orders_with_buyers()
    buyer_activity = database.get_admin_buyer_activity()
    seller_activity = database.get_admin_seller_activity()
    return render_template('admin_dashboard.html', 
                           users=users, 
                           products=all_products, 
                           orders=all_orders,
                           buyer_activity=buyer_activity,
                           seller_activity=seller_activity)

@app.route('/admin/delete_user/<int:user_id>')
@login_required
@role_required('admin')
def delete_user(user_id):
    database.delete_user(user_id)
    flash("User account deleted.", "success")
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/update_order/<int:order_id>/<status>')
@login_required
@role_required('admin')
def update_order(order_id, status):
    database.update_order_status(order_id, status)
    flash(f"Order #{order_id} status updated to {status}.", "success")
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/clear_orders')
@login_required
@role_required('admin')
def clear_orders():
    database.clear_all_orders()
    flash("Order history cleared successfully", "success")
    return redirect(url_for('admin_dashboard'))


if __name__ == '__main__':
    app.run(debug=True)
