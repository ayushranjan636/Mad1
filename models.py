from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import enum

db = SQLAlchemy()

class UserRole(enum.Enum):
    ADMIN = 'admin'
    USER = 'user'

class SpotStatus(enum.Enum):
    AVAILABLE = 'Available'
    OCCUPIED = 'Occupied'

class User(db.Model):
    """Represents a user in the system (can be a regular user or an admin)."""
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.Enum(UserRole), nullable=False, default=UserRole.USER)
    
    reservations = db.relationship('Reservation', backref='user', lazy=True)

    def __repr__(self):
        return f'<User {self.username}>'

class ParkingLot(db.Model):
    """Represents a physical parking lot with multiple spots."""
    __tablename__ = 'parking_lots'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    address = db.Column(db.String(200), nullable=False)
    pincode = db.Column(db.String(10), nullable=False)
    price_per_hour = db.Column(db.Float, nullable=False)
    capacity = db.Column(db.Integer, nullable=False)
    
    spots = db.relationship('ParkingSpot', backref='parking_lot', lazy='dynamic', cascade="all, delete-orphan")

    def __repr__(self):
        return f'<ParkingLot {self.name}>'

class ParkingSpot(db.Model):
    """Represents a single parking spot within a lot."""
    __tablename__ = 'parking_spots'
    id = db.Column(db.Integer, primary_key=True)
    spot_number = db.Column(db.String(20), nullable=False)
    lot_id = db.Column(db.Integer, db.ForeignKey('parking_lots.id'), nullable=False)
    status = db.Column(db.Enum(SpotStatus), nullable=False, default=SpotStatus.AVAILABLE)

    reservations = db.relationship('Reservation', backref='parking_spot', lazy=True)

    def __repr__(self):
        return f'Spot {self.spot_number} in Lot {self.lot_id}'

class Reservation(db.Model):
    """Represents a booking of a spot by a user."""
    __tablename__ = 'reservations'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    spot_id = db.Column(db.Integer, db.ForeignKey('parking_spots.id'), nullable=False)
    
    check_in_time = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    check_out_time = db.Column(db.DateTime, nullable=True) 
    total_cost = db.Column(db.Float, nullable=True) # Null until calculated at checkout
    
    # A flag to easily find the current active booking for a user.
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    def __repr__(self):
        return f'<Reservation {self.id} for User {self.user_id}>'