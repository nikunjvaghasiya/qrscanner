import os

class Config:
    # Set standard SQLAlchemy configurations
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL', 'postgresql://nikunj:nikunj0045@localhost:5432/uniqueqr')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key')
