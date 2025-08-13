from flask import render_template, request, redirect, url_for, session, jsonify, flash
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import datetime, timedelta
from app import app, db, limiter, store_status
from models import User, MenuItem, Order, Review, Coupon, DeliveryZone, Notification
from utils import *
import json
from sqlalchemy import func, extract, desc

# Decorators
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login to access this page.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        user = User.query.get(session['user_id'])
        if not user or not user.is_admin:
            flash('Access denied. Admin privileges required.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

def delivery_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        user = User.query.get(session['user_id'])
        if not user or not user.is_delivery:
            flash('Access denied. Delivery team privileges required.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

# Context processor for current user
@app.context_processor
def inject_current_user():
    def get_current_user():
        if 'user_id' in session:
            return User.query.get(session['user_id'])
        return None
    
    def get_cart_count():
        cart = session.get('cart', {})
        return sum(item['quantity'] for item in cart.values())
    
    return dict(get_current_user=get_current_user, get_cart_count=get_cart_count, store_status=store_status)

# Main Routes
@app.route('/')
def index():
    featured_items = MenuItem.query.filter_by(in_stock=True).order_by(MenuItem.popularity_score.desc()).limit(6).all()
    categories = db.session.query(MenuItem.category).distinct().all()
    categories = [cat[0] for cat in categories]
    
    return render_template('index.html', 
                         featured_items=featured_items,
                         categories=categories,
                         title='Biryani Club - Authentic Indian Cuisine')

@app.route('/menu')
def menu():
    category_filter = request.args.get('category', '')
    search_query = request.args.get('search', '')
    sort_by = request.args.get('sort', 'name')
    
    query = MenuItem.query.filter_by(in_stock=True)
    
    if category_filter:
        query = query.filter(MenuItem.category == category_filter)
    
    if search_query:
        query = query.filter(MenuItem.name.contains(search_query))
    
    if sort_by == 'price_low':
        query = query.order_by(MenuItem.price.asc())
    elif sort_by == 'price_high':
        query = query.order_by(MenuItem.price.desc())
    elif sort_by == 'popularity':
        query = query.order_by(MenuItem.popularity_score.desc())
    else:
        query = query.order_by(MenuItem.name.asc())
    
    menu_items = query.all()
    categories = db.session.query(MenuItem.category).distinct().all()
    categories = [cat[0] for cat in categories]
    
    # Group items by category
    menu_by_category = {}
    for item in menu_items:
        if item.category not in menu_by_category:
            menu_by_category[item.category] = []
        menu_by_category[item.category].append(item)
    
    return render_template('menu.html', 
                         menu_by_category=menu_by_category,
                         categories=categories,
                         current_category=category_filter,
                         search_query=search_query,
                         sort_by=sort_by,
                         title='Menu - Biryani Club')

@app.route('/add_to_cart', methods=['POST'])
@limiter.limit("10 per minute")
def add_to_cart():
    if not store_status['open']:
        return jsonify({'success': False, 'message': 'Store is currently closed'})
    
    item_id = request.form.get('item_id')
    quantity = int(request.form.get('quantity', 1))
    
    menu_item = MenuItem.query.get_or_404(item_id)
    
    if not menu_item.in_stock:
        return jsonify({'success': False, 'message': 'Item is out of stock'})
    
    cart = session.get('cart', {})
    
    if str(item_id) in cart:
        cart[str(item_id)]['quantity'] += quantity
    else:
        cart[str(item_id)] = {
            'name': menu_item.name,
            'price': menu_item.price,
            'quantity': quantity,
            'emoji': menu_item.emoji
        }
    
    session['cart'] = cart
    cart_count = sum(item['quantity'] for item in cart.values())
    
    return jsonify({
        'success': True, 
        'message': f'{menu_item.name} added to cart',
        'cart_count': cart_count
    })

@app.route('/cart')
def cart():
    cart_items = session.get('cart', {})
    total = sum(item['price'] * item['quantity'] for item in cart_items.values())
    
    return render_template('cart.html', 
                         cart_items=cart_items,
                         total=total,
                         title='Shopping Cart - Biryani Club')

@app.route('/remove_from_cart', methods=['POST'])
def remove_from_cart():
    item_id = request.form.get('item_id')
    cart = session.get('cart', {})
    
    if str(item_id) in cart:
        del cart[str(item_id)]
        session['cart'] = cart
        flash('Item removed from cart', 'success')
    
    return redirect(url_for('cart'))

@app.route('/update_cart', methods=['POST'])
def update_cart():
    item_id = request.form.get('item_id')
    quantity = int(request.form.get('quantity', 0))
    
    cart = session.get('cart', {})
    
    if str(item_id) in cart:
        if quantity > 0:
            cart[str(item_id)]['quantity'] = quantity
        else:
            del cart[str(item_id)]
        
        session['cart'] = cart
    
    return redirect(url_for('cart'))

@app.route('/checkout')
def checkout():
    cart_items = session.get('cart', {})
    
    if not cart_items:
        flash('Your cart is empty', 'warning')
        return redirect(url_for('menu'))
    
    if not store_status['open']:
        flash('Store is currently closed', 'danger')
        return redirect(url_for('cart'))
    
    subtotal = sum(item['price'] * item['quantity'] for item in cart_items.values())
    delivery_zones = DeliveryZone.query.filter_by(is_active=True).all()
    
    return render_template('checkout.html',
                         cart_items=cart_items,
                         subtotal=subtotal,
                         delivery_zones=delivery_zones,
                         title='Checkout - Biryani Club')

@app.route('/apply_coupon', methods=['POST'])
def apply_coupon_route():
    coupon_code = request.form.get('coupon_code', '').strip()
    subtotal = float(request.form.get('subtotal', 0))
    
    discount, message = apply_coupon(subtotal, coupon_code)
    
    if discount > 0:
        session['applied_coupon'] = {
            'code': coupon_code,
            'discount': discount
        }
        return jsonify({'success': True, 'discount': discount, 'message': message})
    else:
        return jsonify({'success': False, 'message': message})

@app.route('/place_order', methods=['POST'])
@limiter.limit("5 per minute")
def place_order():
    if not store_status['open']:
        flash('Store is currently closed', 'danger')
        return redirect(url_for('cart'))
    
    cart_items = session.get('cart', {})
    if not cart_items:
        flash('Your cart is empty', 'warning')
        return redirect(url_for('menu'))
    
    # Get form data
    customer_name = request.form.get('customer_name')
    customer_phone = request.form.get('customer_phone')
    customer_email = request.form.get('customer_email', '')
    customer_address = request.form.get('customer_address')
    delivery_zone_id = request.form.get('delivery_zone')
    payment_method = request.form.get('payment_method')
    special_instructions = request.form.get('special_instructions', '')
    
    # Validate required fields
    if not all([customer_name, customer_phone, customer_address, payment_method]):
        flash('Please fill in all required fields', 'danger')
        return redirect(url_for('checkout'))
    
    # Calculate totals
    subtotal = sum(item['price'] * item['quantity'] for item in cart_items.values())
    
    # Apply delivery fee
    delivery_fee = 0
    if delivery_zone_id:
        zone = DeliveryZone.query.get(delivery_zone_id)
        if zone:
            delivery_fee = zone.delivery_fee
            if subtotal < zone.min_order_amount:
                flash(f'Minimum order amount for this area is ₹{zone.min_order_amount}', 'danger')
                return redirect(url_for('checkout'))
    
    # Apply coupon if exists
    discount = 0
    coupon_code = None
    applied_coupon = session.get('applied_coupon')
    if applied_coupon:
        discount = applied_coupon['discount']
        coupon_code = applied_coupon['code']
        # Update coupon usage
        coupon = Coupon.query.filter_by(code=coupon_code).first()
        if coupon:
            coupon.used_count += 1
            db.session.commit()
    
    # Calculate final total
    tax_amount = (subtotal - discount) * 0.05  # 5% tax
    total = subtotal + delivery_fee + tax_amount - discount
    
    # Create order
    order_id = generate_order_id()
    estimated_delivery = calculate_delivery_time(list(cart_items.values()), delivery_zone_id)
    
    order = Order(
        order_id=order_id,
        customer_name=customer_name,
        customer_phone=customer_phone,
        customer_email=customer_email,
        customer_address=customer_address,
        items_json=json.dumps(cart_items),
        subtotal=subtotal,
        tax_amount=tax_amount,
        discount=discount,
        delivery_fee=delivery_fee,
        total=total,
        payment_method=payment_method,
        coupon_code=coupon_code,
        special_instructions=special_instructions,
        estimated_delivery=estimated_delivery,
        user_id=session.get('user_id')
    )
    
    db.session.add(order)
    db.session.commit()
    
    # Clear cart and applied coupon
    session.pop('cart', None)
    session.pop('applied_coupon', None)
    
    # Add loyalty points if user is logged in
    if 'user_id' in session:
        user = User.query.get(session['user_id'])
        if user:
            points_earned = calculate_loyalty_points(total)
            user.loyalty_points += points_earned
            db.session.commit()
            
            # Create notification
            notification = Notification(
                user_id=user.id,
                title='Order Placed Successfully',
                message=f'Your order #{order_id} has been placed. Earned {points_earned} loyalty points!',
                type='success',
                action_url=url_for('order_status', order_id=order_id)
            )
            db.session.add(notification)
            db.session.commit()
    
    if payment_method == 'upi':
        return redirect(url_for('payment', order_id=order_id))
    else:
        flash(f'Order placed successfully! Order ID: {order_id}', 'success')
        return redirect(url_for('order_status', order_id=order_id))

@app.route('/payment/<order_id>')
def payment(order_id):
    order = Order.query.filter_by(order_id=order_id).first_or_404()
    
    # Generate UPI QR code
    qr_code, upi_string = generate_upi_qr_code(order.total, order_id)
    
    if not qr_code:
        flash('Error generating payment QR code', 'danger')
        return redirect(url_for('order_status', order_id=order_id))
    
    return render_template('payment.html',
                         order=order,
                         qr_code=qr_code,
                         upi_string=upi_string,
                         title=f'Payment - Order #{order_id}')

@app.route('/payment_confirm/<order_id>', methods=['POST'])
def payment_confirm(order_id):
    order = Order.query.filter_by(order_id=order_id).first_or_404()
    
    transaction_id = request.form.get('transaction_id', '')
    
    if transaction_id:
        order.payment_status = 'paid'
        order.transaction_id = transaction_id
        order.status = 'confirmed'
        db.session.commit()
        
        flash('Payment confirmed! Your order is being prepared.', 'success')
    else:
        order.payment_status = 'pending'
        order.status = 'pending'
        db.session.commit()
        
        flash('Payment is pending. Please complete the payment.', 'warning')
    
    return redirect(url_for('order_status', order_id=order_id))

@app.route('/order_status/<order_id>')
def order_status(order_id):
    order = Order.query.filter_by(order_id=order_id).first_or_404()
    timeline = get_order_status_timeline()
    
    return render_template('user/orders.html',
                         order=order,
                         timeline=timeline,
                         single_order=True,
                         title=f'Order Status - #{order_id}')

# Authentication Routes
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter(
            (User.username == username) | (User.email == username)
        ).first()
        
        if user and check_password_hash(user.password_hash, password):
            if not user.is_active:
                flash('Your account has been deactivated', 'danger')
                return render_template('auth/login.html')
            
            session['user_id'] = user.id
            user.last_login = datetime.utcnow()
            db.session.commit()
            
            flash(f'Welcome back, {user.full_name or user.username}!', 'success')
            
            # Redirect based on user type
            if user.is_admin:
                return redirect(url_for('admin_dashboard'))
            elif user.is_delivery:
                return redirect(url_for('delivery_dashboard'))
            else:
                return redirect(url_for('index'))
        else:
            flash('Invalid username or password', 'danger')
    
    return render_template('auth/login.html', title='Login - Biryani Club')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        full_name = request.form.get('full_name')
        phone = request.form.get('phone')
        
        # Validation
        if password != confirm_password:
            flash('Passwords do not match', 'danger')
            return render_template('auth/register.html')
        
        if User.query.filter_by(username=username).first():
            flash('Username already exists', 'danger')
            return render_template('auth/register.html')
        
        if User.query.filter_by(email=email).first():
            flash('Email already registered', 'danger')
            return render_template('auth/register.html')
        
        # Create new user
        user = User(
            username=username,
            email=email,
            password_hash=generate_password_hash(password),
            full_name=full_name,
            phone=phone,
            loyalty_points=50  # Welcome bonus
        )
        
        db.session.add(user)
        db.session.commit()
        
        session['user_id'] = user.id
        flash('Registration successful! Welcome to Biryani Club!', 'success')
        return redirect(url_for('index'))
    
    return render_template('auth/register.html', title='Register - Biryani Club')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out successfully', 'info')
    return redirect(url_for('index'))

# User Profile Routes
@app.route('/profile')
@login_required
def profile():
    user = User.query.get(session['user_id'])
    recent_orders = Order.query.filter_by(user_id=user.id).order_by(Order.created_at.desc()).limit(5).all()
    unread_notifications = Notification.query.filter_by(user_id=user.id, is_read=False).count()
    
    return render_template('user/profile.html',
                         user=user,
                         recent_orders=recent_orders,
                         unread_notifications=unread_notifications,
                         title='My Profile - Biryani Club')

@app.route('/update_profile', methods=['POST'])
@login_required
def update_profile():
    user = User.query.get(session['user_id'])
    
    user.full_name = request.form.get('full_name')
    user.phone = request.form.get('phone')
    user.address = request.form.get('address')
    
    new_password = request.form.get('new_password')
    if new_password:
        user.password_hash = generate_password_hash(new_password)
    
    db.session.commit()
    flash('Profile updated successfully', 'success')
    return redirect(url_for('profile'))

@app.route('/orders')
@login_required
def user_orders():
    page = request.args.get('page', 1, type=int)
    orders = Order.query.filter_by(user_id=session['user_id']).order_by(Order.created_at.desc()).paginate(
        page=page, per_page=10, error_out=False
    )
    
    return render_template('user/orders.html',
                         orders=orders,
                         title='My Orders - Biryani Club')

# Admin Routes
@app.route('/admin')
@admin_required
def admin_dashboard():
    # Get statistics
    total_orders = Order.query.count()
    total_revenue = db.session.query(func.sum(Order.total)).filter(Order.payment_status == 'paid').scalar() or 0
    total_customers = User.query.filter_by(is_admin=False, is_delivery=False).count()
    pending_orders = Order.query.filter_by(status='pending').count()
    
    # Recent orders
    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(10).all()
    
    # Top selling items
    popular_items = MenuItem.query.order_by(MenuItem.popularity_score.desc()).limit(5).all()
    
    # Monthly revenue data for chart
    monthly_revenue = db.session.query(
        extract('month', Order.created_at).label('month'),
        func.sum(Order.total).label('revenue')
    ).filter(
        Order.payment_status == 'paid',
        Order.created_at >= datetime.now() - timedelta(days=365)
    ).group_by(extract('month', Order.created_at)).all()
    
    return render_template('admin/dashboard.html',
                         total_orders=total_orders,
                         total_revenue=total_revenue,
                         total_customers=total_customers,
                         pending_orders=pending_orders,
                         recent_orders=recent_orders,
                         popular_items=popular_items,
                         monthly_revenue=monthly_revenue,
                         title='Admin Dashboard - Biryani Club')

@app.route('/admin/orders')
@admin_required
def admin_orders():
    status_filter = request.args.get('status', '')
    page = request.args.get('page', 1, type=int)
    
    query = Order.query
    if status_filter:
        query = query.filter(Order.status == status_filter)
    
    orders = query.order_by(Order.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    return render_template('admin/orders.html',
                         orders=orders,
                         status_filter=status_filter,
                         title='Manage Orders - Admin')

@app.route('/admin/update_order_status', methods=['POST'])
@admin_required
def update_order_status():
    order_id = request.form.get('order_id')
    new_status = request.form.get('status')
    
    order = Order.query.get_or_404(order_id)
    order.status = new_status
    order.updated_at = datetime.utcnow()
    
    if new_status == 'delivered':
        order.actual_delivery = datetime.utcnow()
    
    db.session.commit()
    
    # Create notification for customer
    if order.user_id:
        notification = Notification(
            user_id=order.user_id,
            title='Order Status Updated',
            message=f'Your order #{order.order_id} is now {new_status.replace("_", " ").title()}',
            type='info',
            action_url=url_for('order_status', order_id=order.order_id)
        )
        db.session.add(notification)
        db.session.commit()
    
    flash(f'Order status updated to {new_status}', 'success')
    return redirect(url_for('admin_orders'))

@app.route('/admin/users')
@admin_required
def admin_users():
    page = request.args.get('page', 1, type=int)
    users = User.query.filter_by(is_admin=False).order_by(User.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    return render_template('admin/users.html',
                         users=users,
                         title='Manage Users - Admin')

@app.route('/admin/toggle_user_status', methods=['POST'])
@admin_required
def toggle_user_status():
    user_id = request.form.get('user_id')
    user = User.query.get_or_404(user_id)
    
    user.is_active = not user.is_active
    db.session.commit()
    
    status = 'activated' if user.is_active else 'deactivated'
    flash(f'User {user.username} has been {status}', 'success')
    return redirect(url_for('admin_users'))

@app.route('/admin/menu')
@admin_required
def admin_menu():
    menu_items = MenuItem.query.order_by(MenuItem.category, MenuItem.name).all()
    categories = db.session.query(MenuItem.category).distinct().all()
    categories = [cat[0] for cat in categories]
    
    return render_template('admin/menu.html',
                         menu_items=menu_items,
                         categories=categories,
                         title='Manage Menu - Admin')

@app.route('/admin/toggle_item_stock', methods=['POST'])
@admin_required
def toggle_item_stock():
    item_id = request.form.get('item_id')
    item = MenuItem.query.get_or_404(item_id)
    
    item.in_stock = not item.in_stock
    db.session.commit()
    
    status = 'in stock' if item.in_stock else 'out of stock'
    flash(f'{item.name} is now {status}', 'success')
    return redirect(url_for('admin_menu'))

@app.route('/admin/analytics')
@admin_required
def admin_analytics():
    # Get order analytics for charts
    # Daily revenue for last 30 days
    daily_revenue = db.session.query(
        func.date(Order.created_at).label('date'),
        func.sum(Order.total).label('revenue')
    ).filter(
        Order.payment_status == 'paid',
        Order.created_at >= datetime.now() - timedelta(days=30)
    ).group_by(func.date(Order.created_at)).all()
    
    # Category wise sales
    category_sales = db.session.query(
        MenuItem.category,
        func.count(Order.id).label('orders')
    ).join(Order, Order.items_json.contains(MenuItem.name)).group_by(MenuItem.category).all()
    
    # Monthly orders
    monthly_orders = db.session.query(
        extract('month', Order.created_at).label('month'),
        func.count(Order.id).label('orders')
    ).filter(
        Order.created_at >= datetime.now() - timedelta(days=365)
    ).group_by(extract('month', Order.created_at)).all()
    
    return render_template('admin/analytics.html',
                         daily_revenue=daily_revenue,
                         category_sales=category_sales,
                         monthly_orders=monthly_orders,
                         title='Analytics - Admin')

@app.route('/admin/toggle_store', methods=['POST'])
@admin_required
def toggle_store():
    store_status['open'] = not store_status['open']
    status = 'opened' if store_status['open'] else 'closed'
    flash(f'Store has been {status}', 'success')
    return redirect(url_for('admin_dashboard'))

# Delivery Routes
@app.route('/delivery')
@delivery_required
def delivery_dashboard():
    delivery_person = User.query.get(session['user_id'])
    
    # Get assigned orders
    assigned_orders = Order.query.filter_by(
        delivery_person_id=delivery_person.id,
        status='out_for_delivery'
    ).all()
    
    # Get available orders for pickup
    available_orders = Order.query.filter_by(
        delivery_person_id=None,
        status='ready'
    ).all()
    
    # Get completed deliveries today
    today = datetime.now().date()
    completed_today = Order.query.filter(
        Order.delivery_person_id == delivery_person.id,
        Order.status == 'delivered',
        func.date(Order.actual_delivery) == today
    ).count()
    
    return render_template('delivery/dashboard.html',
                         assigned_orders=assigned_orders,
                         available_orders=available_orders,
                         completed_today=completed_today,
                         title='Delivery Dashboard')

@app.route('/delivery/assign_order', methods=['POST'])
@delivery_required
def assign_order():
    order_id = request.form.get('order_id')
    order = Order.query.get_or_404(order_id)
    
    order.delivery_person_id = session['user_id']
    order.status = 'out_for_delivery'
    db.session.commit()
    
    flash(f'Order #{order.order_id} assigned to you', 'success')
    return redirect(url_for('delivery_dashboard'))

# API Routes for AJAX calls
@app.route('/api/cart_count')
def api_cart_count():
    cart = session.get('cart', {})
    count = sum(item['quantity'] for item in cart.values())
    return jsonify({'count': count})

@app.route('/api/notifications')
@login_required
def api_notifications():
    notifications = Notification.query.filter_by(
        user_id=session['user_id']
    ).order_by(Notification.created_at.desc()).limit(10).all()
    
    notifications_data = []
    for notif in notifications:
        notifications_data.append({
            'id': notif.id,
            'title': notif.title,
            'message': notif.message,
            'type': notif.type,
            'is_read': notif.is_read,
            'created_at': notif.created_at.strftime('%Y-%m-%d %H:%M'),
            'action_url': notif.action_url
        })
    
    return jsonify({'notifications': notifications_data})

@app.route('/api/mark_notification_read', methods=['POST'])
@login_required
def mark_notification_read():
    notification_id = request.json.get('notification_id')
    notification = Notification.query.filter_by(
        id=notification_id,
        user_id=session['user_id']
    ).first()
    
    if notification:
        notification.is_read = True
        db.session.commit()
        return jsonify({'success': True})
    
    return jsonify({'success': False})

@app.route('/api/payment_status/<order_id>')
def api_payment_status(order_id):
    order = Order.query.filter_by(order_id=order_id).first()
    if order:
        return jsonify({'status': order.payment_status})
    return jsonify({'status': 'not_found'})

# Error handlers
@app.errorhandler(404)
def not_found(error):
    return render_template('errors/404.html', title='Page Not Found'), 404

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('errors/500.html', title='Server Error'), 500

@app.errorhandler(403)
def forbidden(error):
    return render_template('errors/403.html', title='Access Forbidden'), 403
