import qrcode
from io import BytesIO
import base64
from PIL import Image, ImageDraw, ImageFont
import uuid
from datetime import datetime, timedelta
from models import MenuItem, User, Coupon, DeliveryZone
from app import db
from werkzeug.security import generate_password_hash
import json
import os

def generate_order_id():
    """Generate a unique order ID"""
    timestamp = datetime.now().strftime("%Y%m%d")
    random_part = str(uuid.uuid4())[:8].upper()
    return f"BC{timestamp}{random_part}"

def generate_upi_qr_code(amount, order_id, merchant_name="Biryani Club", merchant_upi=None):
    """Generate UPI QR code for payment"""
    try:
        if merchant_upi is None:
            merchant_upi = os.environ.get("UPI_ID", "biryaniclub@paytm")
        
        # Create UPI payment string
        upi_string = f"upi://pay?pa={merchant_upi}&pn={merchant_name}&am={amount}&cu=INR&tn=Order%20{order_id}"
        
        # Create QR code
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(upi_string)
        qr.make(fit=True)
        
        # Create QR code image
        qr_img = qr.make_image(fill_color="black", back_color="white")
        
        # Convert to base64 for web display
        buffer = BytesIO()
        qr_img.save(buffer, format='PNG')
        buffer.seek(0)
        qr_base64 = base64.b64encode(buffer.getvalue()).decode()
        
        return qr_base64, upi_string
    except Exception as e:
        print(f"Error generating QR code: {e}")
        return None, None

def calculate_delivery_time(order_items, delivery_zone_id=None):
    """Calculate estimated delivery time based on items and location"""
    base_time = 30  # Base preparation time
    
    # Add time based on items
    for item in order_items:
        if 'Biryani' in item.get('name', ''):
            base_time += 15  # Biryani takes longer
        elif 'Roll' in item.get('name', ''):
            base_time += 5
    
    # Add delivery time based on zone
    if delivery_zone_id:
        zone = DeliveryZone.query.get(delivery_zone_id)
        if zone:
            base_time += zone.estimated_delivery_time
    else:
        base_time += 30  # Default delivery time
    
    return datetime.now() + timedelta(minutes=base_time)

def apply_coupon(order_total, coupon_code):
    """Apply coupon discount to order"""
    coupon = Coupon.query.filter_by(code=coupon_code.upper(), is_active=True).first()
    
    if not coupon:
        return 0, "Invalid coupon code"
    
    if coupon.valid_until and coupon.valid_until < datetime.now():
        return 0, "Coupon has expired"
    
    if coupon.usage_limit and coupon.used_count >= coupon.usage_limit:
        return 0, "Coupon usage limit exceeded"
    
    if order_total < coupon.min_order_amount:
        return 0, f"Minimum order amount is ₹{coupon.min_order_amount}"
    
    if coupon.discount_type == 'percentage':
        discount = (order_total * coupon.discount_value) / 100
        if coupon.max_discount:
            discount = min(discount, coupon.max_discount)
    else:
        discount = coupon.discount_value
    
    return discount, "Coupon applied successfully"

def get_order_status_timeline():
    """Get order status progression timeline"""
    return [
        {'status': 'pending', 'label': 'Order Placed', 'icon': 'fa-clock'},
        {'status': 'confirmed', 'label': 'Confirmed', 'icon': 'fa-check'},
        {'status': 'preparing', 'label': 'Preparing', 'icon': 'fa-utensils'},
        {'status': 'ready', 'label': 'Ready', 'icon': 'fa-bell'},
        {'status': 'out_for_delivery', 'label': 'Out for Delivery', 'icon': 'fa-truck'},
        {'status': 'delivered', 'label': 'Delivered', 'icon': 'fa-flag-checkered'}
    ]

def calculate_loyalty_points(order_total):
    """Calculate loyalty points for an order (1 point per ₹10)"""
    return int(order_total / 10)

def format_currency(amount):
    """Format amount as Indian currency"""
    return f"₹{amount:.2f}"

def initialize_default_data():
    """Initialize default menu items, admin user, and other data"""
    
    # Check if menu items already exist
    if MenuItem.query.count() == 0:
        menu_data = {
            'Biryani': [
                {'name': 'Chicken Biryani', 'price': 299, 'description': 'Aromatic basmati rice with tender chicken pieces, slow-cooked with traditional spices', 'emoji': '🍛', 'is_spicy': True, 'preparation_time': 45, 'calories': 650},
                {'name': 'Mutton Biryani', 'price': 399, 'description': 'Premium mutton pieces with fragrant rice, cooked to perfection', 'emoji': '🍖', 'is_spicy': True, 'preparation_time': 60, 'calories': 750},
                {'name': 'Veg Biryani', 'price': 249, 'description': 'Mixed vegetables with saffron rice and aromatic spices', 'emoji': '🥬', 'is_vegetarian': True, 'preparation_time': 35, 'calories': 450},
                {'name': 'Prawns Biryani', 'price': 349, 'description': 'Fresh prawns with coastal spices and basmati rice', 'emoji': '🦐', 'is_spicy': True, 'preparation_time': 40, 'calories': 550},
                {'name': 'Egg Biryani', 'price': 199, 'description': 'Boiled eggs with spiced rice and traditional herbs', 'emoji': '🥚', 'is_vegetarian': True, 'preparation_time': 30, 'calories': 500}
            ],
            'Rolls & Snacks': [
                {'name': 'Chicken Roll', 'price': 149, 'description': 'Spicy chicken wrapped in soft paratha with mint chutney', 'emoji': '🌯', 'is_spicy': True, 'preparation_time': 15, 'calories': 350},
                {'name': 'Paneer Roll', 'price': 129, 'description': 'Cottage cheese with fresh vegetables and tangy sauce', 'emoji': '🧀', 'is_vegetarian': True, 'preparation_time': 12, 'calories': 300},
                {'name': 'Seekh Kebab', 'price': 179, 'description': 'Grilled minced meat skewers with aromatic spices', 'emoji': '🍢', 'is_spicy': True, 'preparation_time': 20, 'calories': 400},
                {'name': 'Samosa (2pcs)', 'price': 49, 'description': 'Crispy triangular pastries filled with spiced potatoes', 'emoji': '🥟', 'is_vegetarian': True, 'preparation_time': 5, 'calories': 200},
                {'name': 'Spring Roll', 'price': 89, 'description': 'Crispy vegetable rolls with sweet and sour sauce', 'emoji': '🥠', 'is_vegetarian': True, 'preparation_time': 10, 'calories': 150}
            ],
            'Beverages': [
                {'name': 'Lassi', 'price': 79, 'description': 'Traditional yogurt drink with cardamom and sugar', 'emoji': '🥤', 'is_vegetarian': True, 'preparation_time': 5, 'calories': 120},
                {'name': 'Fresh Lime', 'price': 59, 'description': 'Refreshing lime water with mint and black salt', 'emoji': '🍋', 'is_vegetarian': True, 'preparation_time': 3, 'calories': 50},
                {'name': 'Masala Chai', 'price': 39, 'description': 'Spiced Indian tea with cardamom and ginger', 'emoji': '☕', 'is_vegetarian': True, 'preparation_time': 8, 'calories': 80},
                {'name': 'Cold Coffee', 'price': 99, 'description': 'Iced coffee with cream and vanilla flavor', 'emoji': '🧊', 'is_vegetarian': True, 'preparation_time': 5, 'calories': 150},
                {'name': 'Buttermilk', 'price': 69, 'description': 'Spiced yogurt drink with cumin and coriander', 'emoji': '🥛', 'is_vegetarian': True, 'preparation_time': 3, 'calories': 90}
            ]
        }
        
        for category, items in menu_data.items():
            for item_data in items:
                menu_item = MenuItem(
                    name=item_data['name'],
                    category=category,
                    price=item_data['price'],
                    description=item_data['description'],
                    emoji=item_data['emoji'],
                    is_vegetarian=item_data.get('is_vegetarian', False),
                    is_spicy=item_data.get('is_spicy', False),
                    preparation_time=item_data.get('preparation_time', 30),
                    calories=item_data.get('calories', 0),
                    popularity_score=0.0
                )
                db.session.add(menu_item)
        
        db.session.commit()
    
    # Create default admin user if doesn't exist
    if not User.query.filter_by(is_admin=True).first():
        admin_user = User(
            username='admin',
            email='admin@biryaniclub.com',
            password_hash=generate_password_hash('admin123'),
            full_name='Admin User',
            phone='+91-9999999999',
            is_admin=True,
            is_active=True
        )
        db.session.add(admin_user)
        db.session.commit()
    
    # Create default delivery zones
    if DeliveryZone.query.count() == 0:
        zones = [
            {'name': 'City Center', 'pincode': '110001', 'delivery_fee': 30, 'min_order_amount': 200, 'estimated_delivery_time': 30},
            {'name': 'North Delhi', 'pincode': '110009', 'delivery_fee': 40, 'min_order_amount': 250, 'estimated_delivery_time': 45},
            {'name': 'South Delhi', 'pincode': '110016', 'delivery_fee': 35, 'min_order_amount': 200, 'estimated_delivery_time': 40},
            {'name': 'East Delhi', 'pincode': '110092', 'delivery_fee': 45, 'min_order_amount': 300, 'estimated_delivery_time': 50},
            {'name': 'West Delhi', 'pincode': '110027', 'delivery_fee': 40, 'min_order_amount': 250, 'estimated_delivery_time': 45}
        ]
        
        for zone_data in zones:
            zone = DeliveryZone(**zone_data)
            db.session.add(zone)
        
        db.session.commit()
    
    # Create sample coupons
    if Coupon.query.count() == 0:
        coupons = [
            {'code': 'WELCOME10', 'description': '10% off on first order', 'discount_type': 'percentage', 'discount_value': 10, 'min_order_amount': 200, 'max_discount': 100, 'usage_limit': 100},
            {'code': 'BIRYANI50', 'description': '₹50 off on orders above ₹500', 'discount_type': 'fixed', 'discount_value': 50, 'min_order_amount': 500, 'usage_limit': 50},
            {'code': 'FLAT20', 'description': '20% off on orders above ₹1000', 'discount_type': 'percentage', 'discount_value': 20, 'min_order_amount': 1000, 'max_discount': 200, 'usage_limit': 25}
        ]
        
        for coupon_data in coupons:
            coupon_data['valid_until'] = datetime.now() + timedelta(days=30)
            coupon = Coupon(**coupon_data)
            db.session.add(coupon)
        
        db.session.commit()
