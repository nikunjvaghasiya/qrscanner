from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timezone

db = SQLAlchemy()

class Bag(db.Model):
    __tablename__ = 'bags'

    bag_id = db.Column(db.String(20), primary_key=True) # e.g., BAG001
    name = db.Column(db.String(100), unique=True, nullable=False)
    qty = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    
    # Relationships
    qr_codes = db.relationship('QRCode', backref='bag', lazy=True)
    dispatch_logs = db.relationship('DispatchLog', backref='bag', lazy=True)

class QRCode(db.Model):
    __tablename__ = 'qr_codes'

    qr_id = db.Column(db.String(50), primary_key=True) # e.g., BAG001-0042
    bag_id = db.Column(db.String(20), db.ForeignKey('bags.bag_id'), nullable=False)
    status = db.Column(db.String(20), default='CREATED') # CREATED, DISPATCHED, RETURNED
    amount = db.Column(db.String(50), nullable=True) # Custom amount or text on QR
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    # Relationships
    scan_logs = db.relationship('ScanLog', backref='qr_code', lazy=True)

class DispatchLog(db.Model):
    __tablename__ = 'dispatch_log'

    id = db.Column(db.Integer, primary_key=True)
    bag_id = db.Column(db.String(20), db.ForeignKey('bags.bag_id'), nullable=False)
    vendor_id = db.Column(db.String(50), nullable=False)
    dispatched_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

class ScanLog(db.Model):
    __tablename__ = 'scan_log'

    id = db.Column(db.Integer, primary_key=True)
    qr_id = db.Column(db.String(50), db.ForeignKey('qr_codes.qr_id'), nullable=False)
    scanned_by = db.Column(db.String(50), nullable=False) # User or system who scanned
    scan_count = db.Column(db.Integer, default=1)
    flag = db.Column(db.String(50), nullable=True) # E.g., 'duplicate', 'wrong_vendor'
    scanned_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
