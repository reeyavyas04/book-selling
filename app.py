from flask import flash, Flask, jsonify, render_template, request, redirect, url_for, session
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from functools import wraps
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "your_secret_key"  # Required for session management

# Database Configuration
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///books.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)
migrate = Migrate(app, db)

# Run db.create_all() to ensure tables exist
with app.app_context():
    db.create_all()

# Admin Credentials
ADMIN_USERNAME = "SHREE"
ADMIN_PASSWORD = "Shree@123"

# ======================== MODELS ========================

class Book(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    author = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Float, nullable=False)
    category = db.Column(db.String(100), nullable=False)  
    image_url = db.Column(db.String(255), nullable=False)  

class Author(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    image_url = db.Column(db.String(255), nullable=False)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    orders = db.relationship('Order', backref='user', lazy=True)

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    total_price = db.Column(db.Float, nullable=False)
    order_date = db.Column(db.DateTime, default=datetime.utcnow)
    items = db.relationship('OrderItem', backref='order', lazy=True)

class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    book_id = db.Column(db.Integer, db.ForeignKey('book.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    book = db.relationship('Book', backref='order_items', lazy=True)

# ======================== DECORATORS ========================

def admin_required(f):
    """Decorator to protect admin routes"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'admin' not in session:
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function

def login_required(f):
    """Decorator to ensure user is logged in"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("You need to be logged in to access this page.", "error")
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# ======================== CLEAR SESSION ON START ========================

@app.before_request
def clear_session():
    """Clear session data when the server starts"""
    if not session.get('initialized'):
        session.clear()
        session['initialized'] = True

# ======================== USER ROUTES ========================

@app.route('/')
def index():
    page = request.args.get('page', 1, type=int)
    per_page = 12  # Number of books per page
    search_query = request.args.get('search')

    query = Book.query
    if search_query:
        query = query.filter((Book.name.ilike(f'%{search_query}%')) | (Book.author.ilike(f'%{search_query}%')))

    books = query.paginate(page=page, per_page=per_page)
    authors = Author.query.all()

    # Debugging: Check if authors exist
    if not authors:
        print("⚠️ No authors found in the database!")

    categories = set(book.category for book in Book.query.all())
    cart_count = len(session.get('cart', []))
    return render_template("index.html", books=books.items, pagination=books, categories=categories, authors=authors, user=session.get('user'), cart_count=cart_count)

@app.route('/book/<int:book_id>')
def book_details(book_id):
    book = Book.query.get_or_404(book_id)
    cart_count = len(session.get('cart', []))
    return render_template("book_details.html", book=book, cart_count=cart_count)

@app.route('/category/<category_name>')
def category_books(category_name):
    filtered_books = Book.query.filter_by(category=category_name).all()
    categories = set(book.category for book in Book.query.all())
    cart_count = len(session.get('cart', []))
    return render_template("index.html", books=filtered_books, categories=categories, user=session.get('user'), cart_count=cart_count)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()

        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id
            session['username'] = user.username
            flash("Login successful!", "success")
            return redirect(url_for('index'))
        else:
            flash("Invalid username or password.", "error")

    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']

        # Check if passwords match
        if password != confirm_password:
            flash("Passwords do not match!", "error")
            return redirect(url_for('register'))

        # Check if username or email already exists
        existing_user = User.query.filter((User.username == username) | (User.email == email)).first()
        if existing_user:
            flash("Username or Email already taken. Try another.", "error")
            return redirect(url_for('register'))

        # Hash the password using a valid method
        hashed_password = generate_password_hash(password, method='pbkdf2:sha256')

        # Save user to the database
        new_user = User(username=username, email=email, password=hashed_password)
        db.session.add(new_user)
        db.session.commit()

        flash("Registration successful! You can now log in.", "success")
        return redirect(url_for('login'))

    return render_template('register.html')

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    session.pop('username', None)
    flash("You have been logged out.", "success")
    return redirect(url_for('index'))

@app.route("/add_to_cart/<int:book_id>", methods=["POST"])
def add_to_cart(book_id):
    if "cart" not in session:
        session["cart"] = []
    if book_id not in session["cart"]:
        session["cart"].append(book_id)
    session.modified = True
    return redirect(request.referrer or url_for("cart"))

@app.route("/cart")
def cart():
    cart_items = [Book.query.get(book_id) for book_id in session.get("cart", [])]
    total_price = sum(book.price for book in cart_items)
    cart_count = len(session.get('cart', []))
    return render_template("cart.html", cart_items=cart_items, total_price=total_price, cart_count=cart_count)

@app.route("/remove_from_cart/<int:book_id>")
def remove_from_cart(book_id):
    if "cart" in session:
        session["cart"] = [id for id in session["cart"] if id != book_id]
        session.modified = True
    return redirect(url_for("cart"))

@app.route('/order_history')
@login_required
def order_history():
    user_id = session.get('user_id')
    # Fetch the user's orders
    user_orders = Order.query.filter_by(user_id=user_id).order_by(Order.order_date.desc()).all()
    cart_count = len(session.get('cart', []))
    return render_template('order_history.html', orders=user_orders, cart_count=cart_count)

# ======================== ADMIN PANEL ROUTES ========================

@app.route('/admin_login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session['admin'] = True  
            return redirect(url_for('add_book'))
    return render_template('admin_login.html')

@app.route('/admin_logout')
def admin_logout():
    session.pop('admin', None)
    return redirect(url_for('admin_login'))

@app.route('/add_book', methods=['GET', 'POST'])
@admin_required
def add_book():
    if request.method == 'POST':
        name = request.form.get('name')
        author = request.form.get('author')
        price = request.form.get('price')
        category = request.form.get('category')
        image_url = request.form.get('image_url', 'https://example.com/default.jpg')

        if not name or not author or not price or not category:
            return jsonify({"error": "All fields are required"}), 400

        try:
            price = float(price)
        except ValueError:
            return jsonify({"error": "Invalid price format"}), 400

        new_book = Book(name=name, author=author, price=price, category=category, image_url=image_url)
        db.session.add(new_book)
        db.session.commit()
        return redirect(url_for('books'))
    
    return render_template('add_books.html')

@app.route('/update_book/<int:book_id>', methods=['GET', 'POST'])
@admin_required
def update_book(book_id):
    book = Book.query.get_or_404(book_id)
    if request.method == 'POST':
        book.name = request.form.get('name')
        book.author = request.form.get('author')
        book.price = float(request.form.get('price'))
        book.category = request.form.get('category')
        book.image_url = request.form.get('image_url', book.image_url)
        db.session.commit()
        return redirect(url_for('books'))
    return render_template('update_book.html', book=book)

@app.route('/delete_book/<int:book_id>', methods=['GET'])
@admin_required
def confirm_delete(book_id):
    book = Book.query.get_or_404(book_id)
    return render_template('delete_book.html', book=book)

@app.route('/delete_book/<int:book_id>', methods=['POST'])
@admin_required
def delete_book(book_id):
    book = Book.query.get_or_404(book_id)
    db.session.delete(book)
    db.session.commit()
    return redirect(url_for('books'))

@app.route('/books')
def books():
    all_books = Book.query.all()
    cart_count = len(session.get('cart', []))
    return render_template('books.html', books=all_books, cart_count=cart_count)

@app.route('/categories', methods=['GET', 'POST'])
def categories():
    categories = set(book.category for book in Book.query.all())
    selected_category = request.form.get('category') if request.method == 'POST' else None
    books = Book.query.filter_by(category=selected_category).all() if selected_category else []
    cart_count = len(session.get('cart', []))
    return render_template('categories.html', categories=categories, selected_category=selected_category, books=books, cart_count=cart_count)

@app.route('/add_author', methods=['GET', 'POST'])
@admin_required
def add_author():
    if request.method == 'POST':
        name = request.form.get('name')
        image_url = request.form.get('image_url', 'https://example.com/default.jpg')
        if not name or not image_url:
            return jsonify({"error": "All fields are required"}), 400
        new_author = Author(name=name, image_url=image_url)
        db.session.add(new_author)
        db.session.commit()
        return redirect(url_for('authors'))
    return render_template('add_author.html')

@app.route('/authors')
def authors():
    all_authors = Author.query.all()
    cart_count = len(session.get('cart', []))
    return render_template('authors.html', authors=all_authors, cart_count=cart_count)

@app.route("/checkout")
@login_required
def checkout():
    cart_items = [Book.query.get(book_id) for book_id in session.get("cart", [])]
    total_price = sum(book.price for book in cart_items)
    cart_count = len(session.get('cart', []))
    return render_template("checkout.html", cart_items=cart_items, total_price=total_price, cart_count=cart_count)

@app.route("/process_checkout", methods=["POST"])
@login_required
def process_checkout():
    user_id = session.get('user_id')

    # Get cart items
    cart_items = [Book.query.get(book_id) for book_id in session.get("cart", [])]
    if not cart_items:
        flash("Your cart is empty.", "error")
        return redirect(url_for('cart'))

    # Calculate total price
    total_price = sum(book.price for book in cart_items)

    # Create a new order
    new_order = Order(user_id=user_id, total_price=total_price)
    db.session.add(new_order)
    db.session.commit()

    # Add order items
    for book in cart_items:
        order_item = OrderItem(order_id=new_order.id, book_id=book.id, quantity=1)
        db.session.add(order_item)

    db.session.commit()

    # Clear the cart
    session.pop("cart", None)
    session.modified = True

    flash("Your order has been placed successfully!", "success")
    return redirect(url_for("index"))

if __name__ == '__main__':
    app.run(debug=True)