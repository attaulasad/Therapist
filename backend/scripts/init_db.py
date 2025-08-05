#!/usr/bin/env python3
"""
Database initialization script for AI-Therapist
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app
from app.extensions import db
from app.models.user import User, TokenBlacklist, UserSession
from app.services.auth_service import AuthService
import click


def init_database():
    """Initialize the database with tables and sample data."""
    
    app = create_app()
    
    with app.app_context():
        print("Creating database tables...")
        
        # Create all tables
        db.create_all()
        
        # Create sample users for testing
        create_sample_users()
        
        print("Database initialized successfully!")


def create_sample_users():
    """Create sample users for testing."""
    
    # Create admin user
    admin_email = os.environ.get('ADMIN_EMAIL', 'admin@ai-therapist.com')
    admin = User.query.filter_by(email=admin_email).first()
    if not admin:
        admin = User(
            username='admin',
            email=admin_email,
            first_name='Admin',
            last_name='User',
            is_verified=True,
            is_active=True,
            privacy_level='standard'
        )
        admin.set_password(os.environ.get('ADMIN_PASSWORD', 'AdminPassword123!'))
        db.session.add(admin)
        print(f"Created admin user: {admin_email}")
    
    # Create test user
    test_user = User.query.filter_by(email='test@example.com').first()
    if not test_user:
        test_user = User(
            username='testuser',
            email='test@example.com',
            first_name='Test',
            last_name='User',
            is_verified=True,
            is_active=True,
            privacy_level='standard'
        )
        test_user.set_password('TestPassword123!')
        db.session.add(test_user)
        print("Created test user: test@example.com")
    
    # Create demo user with 2FA
    demo_user = User.query.filter_by(email='demo@example.com').first()
    if not demo_user:
        demo_user = User(
            username='demouser',
            email='demo@example.com',
            first_name='Demo',
            last_name='User',
            is_verified=True,
            is_active=True,
            is_2fa_enabled=False,  # Will be enabled manually
            privacy_level='high'
        )
        demo_user.set_password('DemoPassword123!')
        db.session.add(demo_user)
        print("Created demo user: demo@example.com")
    
    # Create sample anonymous user template
    anon_user = User.query.filter_by(email='anon@anonymous.local').first()
    if not anon_user:
        anon_user = User(
            username='anonymous',
            email='anon@anonymous.local',
            is_anonymous_user=True,
            is_verified=True,
            is_active=True,
            privacy_level='anonymous'
        )
        anon_user.set_password('RandomPassword123!')
        db.session.add(anon_user)
        print("Created anonymous user template")
    
    db.session.commit()
    print("Sample users created successfully!")


@click.command()
@click.option('--drop', is_flag=True, help='Drop existing tables before creating new ones')
@click.option('--sample-data', is_flag=True, default=True, help='Create sample data')
def main(drop, sample_data):
    """Initialize database with optional table dropping."""
    
    app = create_app()
    
    with app.app_context():
        if drop:
            print("Dropping existing tables...")
            db.drop_all()
        
        print("Creating database tables...")
        db.create_all()
        
        if sample_data:
            print("Creating sample users...")
            create_sample_users()
        
        print("\nDatabase initialization complete!")
        print("\nSample accounts created:")
        print("- Admin: admin@ai-therapist.com / AdminPassword123!")
        print("- Test User: test@example.com / TestPassword123!")
        print("- Demo User: demo@example.com / DemoPassword123!")
        print("\nYou can now start the application with: python run.py")


if __name__ == '__main__':
    main()