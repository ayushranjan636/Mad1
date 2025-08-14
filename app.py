from flask import Flask, render_template, request, redirect, session, flash, url_for
from os import path
from functools import wraps
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

from models import db, User, ParkingLot, ParkingSpot, Reservation, UserRole, SpotStatus

DB_NAME = "parking_reservation.db"
app = Flask(__name__)
app.config['SECRET_KEY'] = 'a_simple_secret_key_for_a_new_dev' #for session management
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{DB_NAME}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

with app.app_context():
    db_path = path.join(path.dirname(path.abspath(__file__)), DB_NAME)
    if not path.exists(db_path):
        db.create_all()
        print("Database Created Successfully!")
        
        admin_user = User.query.filter_by(role=UserRole.ADMIN).first()
        if not admin_user:
            hashed_password = generate_password_hash('admin123')
            new_admin = User(username='admin', password_hash=hashed_password, role=UserRole.ADMIN)
            db.session.add(new_admin)
            db.session.commit()
            print("Default Admin User ('admin'/'admin123') Created!")

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        user_id = session.get('user_id')
        user = User.query.get(user_id)
        if user and user.role != UserRole.ADMIN:
            flash('You do not have permission to access this page.', 'danger')
            return redirect(url_for('user_dashboard'))
        return f(*args, **kwargs)
    return decorated_function

@app.route("/")
def home():
    return render_template("home.html")

@app.route("/register", methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user_exists = User.query.filter_by(username=username).first()
        if user_exists:
            flash('Username already exists.', 'danger')
            return redirect(url_for('register'))

        hashed_password = generate_password_hash(password)
        new_user = User(username=username, password_hash=hashed_password, role=UserRole.USER)
        db.session.add(new_user)
        db.session.commit()
        
        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route("/login", methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password_hash, password):
            session['user_id'] = user.id
            session['user_role'] = user.role.value
            flash('Logged in successfully!', 'success')
            
            if user.role == UserRole.ADMIN:
                return redirect(url_for('admin_dashboard'))
            else:
                return redirect(url_for('user_dashboard'))
        else:
            flash('Invalid username or password.', 'danger')
            return redirect(url_for('login'))
            
    return render_template('login.html')

@app.route("/logout")
@login_required
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

# ADMIN-CRUD
@app.route("/admin/dashboard")
@login_required
@admin_required
def admin_dashboard():
    lots = ParkingLot.query.all()
    return render_template('admin_dashboard.html', lots=lots)

@app.route("/admin/lots/create", methods=['POST'])
@login_required
@admin_required
def create_lot():
    name = request.form.get('name')
    address = request.form.get('address')
    pincode = request.form.get('pincode')
    price = float(request.form.get('price'))
    capacity = int(request.form.get('capacity'))
    
    new_lot = ParkingLot(name=name, address=address, pincode=pincode, price_per_hour=price, capacity=capacity)
    db.session.add(new_lot)
    db.session.commit()

    for i in range(1, capacity + 1):
        spot = ParkingSpot(spot_number=f'S{i}', lot_id=new_lot.id)
        db.session.add(spot)
    
    db.session.commit()
    flash('New parking lot created successfully!', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route("/admin/lots/<int:lot_id>/edit", methods=['GET', 'POST'])
@login_required
@admin_required
def edit_lot(lot_id):
    lot = ParkingLot.query.get_or_404(lot_id)
    
    if request.method == 'POST':
        #Update
        lot.name = request.form.get('name')
        lot.address = request.form.get('address')
        lot.pincode = request.form.get('pincode')
        lot.price_per_hour = float(request.form.get('price'))
        
        #Capacity Change
        new_capacity = int(request.form.get('capacity'))
        current_capacity = lot.capacity
        
        if new_capacity > current_capacity:
            #Add new spots
            spots_to_add = new_capacity - current_capacity
            last_spot_number = db.session.query(db.func.max(ParkingSpot.id)).filter_by(lot_id=lot.id).scalar() or 0
            for i in range(spots_to_add):
                new_spot_number = last_spot_number + 1 + i
                spot = ParkingSpot(spot_number=f'S{new_spot_number}', lot_id=lot.id)
                db.session.add(spot)
            lot.capacity = new_capacity
            flash(f'Successfully added {spots_to_add} spots.', 'success')

        elif new_capacity < current_capacity:
            spots_to_remove_count = current_capacity - new_capacity
            
            available_spots_to_delete = ParkingSpot.query.filter_by(
                lot_id=lot.id, 
                status=SpotStatus.AVAILABLE
            ).order_by(ParkingSpot.id.desc()).limit(spots_to_remove_count).all()

            if len(available_spots_to_delete) < spots_to_remove_count:
                flash(f'Cannot reduce capacity by {spots_to_remove_count}. Not enough available spots to remove.', 'danger')
            else:
                for spot in available_spots_to_delete:
                    db.session.delete(spot)
                lot.capacity = new_capacity
                flash(f'Successfully removed {spots_to_remove_count} spots.', 'success')
        
        db.session.commit()
        return redirect(url_for('admin_dashboard'))

    return render_template('edit_lot.html', lot=lot)

@app.route("/admin/lots/<int:lot_id>/delete", methods=['POST'])
@login_required
@admin_required
def delete_lot(lot_id):
    lot = ParkingLot.query.get_or_404(lot_id)
    if lot.spots.filter_by(status=SpotStatus.OCCUPIED).count() > 0:
        flash(f'Cannot delete {lot.name}. It has occupied spots.', 'danger')
        return redirect(url_for('admin_dashboard'))
    db.session.delete(lot)
    db.session.commit()
    flash(f'Parking Lot {lot.name} has been deleted.', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route("/admin/users")
@login_required
@admin_required
def view_users():
    users = User.query.filter_by(role=UserRole.USER).all()
    return render_template('admin_view_users.html', users=users)

@app.route("/admin/spots_status")
@login_required
@admin_required
def spots_status():
    lots = ParkingLot.query.all()
    return render_template('admin_spots_status.html', lots=lots)

@app.route("/dashboard")
@login_required
def user_dashboard():
    user_id = session['user_id']
    active_reservation = Reservation.query.filter_by(user_id=user_id, is_active=True).first()
    lots = ParkingLot.query.all()
    for lot in lots:
        lot.available_spots = lot.spots.filter_by(status=SpotStatus.AVAILABLE).count()
    return render_template('user_dashboard.html', lots=lots, reservation=active_reservation)

@app.route("/lots/<int:lot_id>/book", methods=['POST'])
@login_required
def book_spot(lot_id):
    user_id = session['user_id']
    if Reservation.query.filter_by(user_id=user_id, is_active=True).first():
        flash('You already have an active reservation.', 'warning')
        return redirect(url_for('user_dashboard'))
    available_spot = ParkingSpot.query.filter_by(lot_id=lot_id, status=SpotStatus.AVAILABLE).first()
    if not available_spot:
        flash('Sorry, no spots are available in this lot right now.', 'danger')
        return redirect(url_for('user_dashboard'))
    available_spot.status = SpotStatus.OCCUPIED
    new_reservation = Reservation(user_id=user_id, spot_id=available_spot.id)
    db.session.add(new_reservation)
    db.session.commit()
    flash(f'Success! You have been allotted Spot {available_spot.spot_number}.', 'success')
    return redirect(url_for('user_dashboard'))

@app.route("/reservations/<int:res_id>/release", methods=['POST'])
@login_required
def release_spot(res_id):
    reservation = Reservation.query.get_or_404(res_id)
    if reservation.user_id != session['user_id']:
        flash('You do not have permission to perform this action.', 'danger')
        return redirect(url_for('user_dashboard'))
    reservation.is_active = False
    reservation.check_out_time = datetime.utcnow()
    duration_seconds = (reservation.check_out_time - reservation.check_in_time).total_seconds()
    duration_hours = duration_seconds / 3600
    price_per_hour = reservation.parking_spot.parking_lot.price_per_hour
    reservation.total_cost = max(price_per_hour * 0.25, round(duration_hours * price_per_hour, 2))
    reservation.parking_spot.status = SpotStatus.AVAILABLE
    db.session.commit()
    flash(f'Spot released. Your total cost is ₹{reservation.total_cost:.2f}.', 'success')
    return redirect(url_for('user_dashboard'))

@app.route("/history")
@login_required
def parking_history():
    user_id = session['user_id']
    past_reservations = Reservation.query.filter_by(user_id=user_id, is_active=False).order_by(Reservation.check_in_time.desc()).all()
    return render_template('parking_history.html', reservations=past_reservations)

if __name__ == '__main__':
    app.run(debug=False, port=5000)