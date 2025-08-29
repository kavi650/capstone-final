#!/usr/bin/env python3
"""
E-Bank Database Setup Script
This script creates the PostgreSQL database and tables for the E-Bank application.
"""

import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import sys
import os

# Database configuration
DB_HOST = 'localhost'
DB_PORT = '5433'
DB_NAME = 'ebank'
DB_USER = 'postgres'  # Change this to your PostgreSQL username
DB_PASSWORD = '852685'  # Change this to your PostgreSQL password

def create_database():
    """Create the ebank database if it doesn't exist."""
    try:
        # Connect to PostgreSQL server
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = conn.cursor()
        
        # Check if database exists
        cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", (DB_NAME,))
        if cursor.fetchone():
            print(f"Database '{DB_NAME}' already exists.")
        else:
            # Create database
            cursor.execute(f"CREATE DATABASE {DB_NAME}")
            print(f"Database '{DB_NAME}' created successfully.")
        
        cursor.close()
        conn.close()
        
    except psycopg2.Error as e:
        print(f"Error creating database: {e}")
        return False
    
    return True

def create_tables():
    """Create the necessary tables for the E-Bank application."""
    try:
        # Connect to the ebank database
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD
        )
        cursor = conn.cursor()
        
        # Create users table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS "user" (
                id SERIAL PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                mobile VARCHAR(15) UNIQUE NOT NULL,
                address TEXT NOT NULL,
                date_of_birth DATE NOT NULL,
                aadhar VARCHAR(12) UNIQUE NOT NULL,
                account_number VARCHAR(8) UNIQUE NOT NULL,
                pin VARCHAR(4) NOT NULL,
                account_balance FLOAT DEFAULT 0.0,
                wallet_balance FLOAT DEFAULT 0.0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        
        # Create transactions table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS transaction (
                id SERIAL PRIMARY KEY,
                account_number VARCHAR(8) REFERENCES "user"(account_number),
                transaction_type VARCHAR(20) NOT NULL,
                amount FLOAT NOT NULL,
                details TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                balance_after FLOAT NOT NULL
            );
        """)
        
        # Create indexes for better performance
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_user_mobile ON "user"(mobile);
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_user_account_number ON "user"(account_number);
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_transaction_account_number ON transaction(account_number);
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_transaction_timestamp ON transaction(timestamp);
        """)
        
        conn.commit()
        print("Tables created successfully.")
        
        cursor.close()
        conn.close()
        
    except psycopg2.Error as e:
        print(f"Error creating tables: {e}")
        return False
    
    return True

def create_sample_data():
    """Create some sample data for testing."""
    try:
        # Connect to the ebank database
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD
        )
        cursor = conn.cursor()
        
        # Check if sample data already exists
        cursor.execute("SELECT COUNT(*) FROM \"user\"")
        user_count = cursor.fetchone()[0]
        
        if user_count > 0:
            print("Sample data already exists.")
            cursor.close()
            conn.close()
            return True
        
        # Create sample users
        sample_users = [
            ('John Doe', '1234567890', '123 Main St, City, State', '1990-01-15', '123456789012', '12345678', '1234', 5000.00, 500.00),
            ('Jane Smith', '9876543210', '456 Oak Ave, City, State', '1985-05-20', '987654321098', '87654321', '5678', 3000.00, 200.00),
            ('Mike Johnson', '5555555555', '789 Pine Rd, City, State', '1992-11-30', '555666777888', '11111111', '9999', 7500.00, 1000.00)
        ]
        
        for user in sample_users:
            cursor.execute("""
                INSERT INTO "user" (name, mobile, address, date_of_birth, aadhar, account_number, pin, account_balance, wallet_balance)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, user)
        
        # Create sample transactions
        sample_transactions = [
            ('12345678', 'deposit', 1000.00, 'Initial deposit', 5000.00),
            ('87654321', 'deposit', 500.00, 'Salary deposit', 3000.00),
            ('11111111', 'withdraw', 250.00, 'ATM withdrawal', 7250.00),
            ('12345678', 'transfer', -200.00, 'Transfer to 87654321', 4800.00),
            ('87654321', 'transfer', 200.00, 'Transfer from 12345678', 3200.00)
        ]
        
        for transaction in sample_transactions:
            cursor.execute("""
                INSERT INTO transaction (account_number, transaction_type, amount, details, balance_after)
                VALUES (%s, %s, %s, %s, %s)
            """, transaction)
        
        conn.commit()
        print("Sample data created successfully.")
        
        # Display sample credentials
        print("\n" + "="*50)
        print("SAMPLE USER CREDENTIALS FOR TESTING:")
        print("="*50)
        print("User 1:")
        print("  Mobile: 1234567890")
        print("  PIN: 1234")
        print("  Account: 12345678")
        print("")
        print("User 2:")
        print("  Mobile: 9876543210")
        print("  PIN: 5678")
        print("  Account: 87654321")
        print("")
        print("User 3:")
        print("  Mobile: 5555555555")
        print("  PIN: 9999")
        print("  Account: 11111111")
        print("="*50)
        
        cursor.close()
        conn.close()
        
    except psycopg2.Error as e:
        print(f"Error creating sample data: {e}")
        return False
    
    return True

def update_config_file():
    """Update the Flask app configuration with database details."""
    config_line = f"app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}'"
    
    print(f"\nUpdate your app.py file with the following database configuration:")
    print("-" * 60)
    print(config_line)
    print("-" * 60)

def main():
    """Main setup function."""
    print("E-Bank Database Setup")
    print("=" * 30)
    
    # Check if psycopg2 is installed
    try:
        import psycopg2
    except ImportError:
        print("Error: psycopg2 is not installed.")
        print("Install it using: pip install psycopg2-binary")
        sys.exit(1)
    
    print(f"Setting up database '{DB_NAME}' on {DB_HOST}:{DB_PORT}")
    print(f"Using PostgreSQL user: {DB_USER}")
    
    # Create database
    if not create_database():
        print("Failed to create database. Exiting.")
        sys.exit(1)
    
    # Create tables
    if not create_tables():
        print("Failed to create tables. Exiting.")
        sys.exit(1)
    
    # Create sample data
    create_sample = input("\nDo you want to create sample data for testing? (y/n): ")
    if create_sample.lower() in ['y', 'yes']:
        if not create_sample_data():
            print("Failed to create sample data.")
        
    update_config_file()
    
    print("\nDatabase setup completed successfully!")
    print("\nNext steps:")
    print("1. Update the database configuration in app.py")
    print("2. Install Python dependencies: pip install -r requirements.txt")
    print("3. Run the application: python app.py")

if __name__ == "__main__":
    main()
