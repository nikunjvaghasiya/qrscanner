from app import create_app
from models import db

app = create_app()

with app.app_context():
    print("Dropping tables...")
    db.drop_all()
    print("Creating tables...")
    db.create_all()
    print("Database tables recreated successfully!")
