from flask import Flask, render_template, request, redirect, url_for, session, jsonify, send_file
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash
from datetime import datetime, timedelta
import random
import string
import pandas as pd
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
import os
import json
import base64
import io
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

app = Flask(__name__)
app.secret_key = 'your-secret-key-here'

# Database configuration
# Update these credentials with your PostgreSQL details
app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://kavi:852685@localhost:5433/ebank'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    'pool_pre_ping': True,
    'pool_recycle': 300,
}

db = SQLAlchemy(app)

# Database Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    mobile = db.Column(db.String(15), unique=True, nullable=False)
    address = db.Column(db.Text, nullable=False)
    date_of_birth = db.Column(db.Date, nullable=False)
    aadhar = db.Column(db.String(12), unique=True, nullable=False)
    account_number = db.Column(db.String(8), unique=True, nullable=False)
    pin = db.Column(db.String(4), nullable=False)
    account_balance = db.Column(db.Float, default=0.0)
    wallet_balance = db.Column(db.Float, default=0.0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    account_number = db.Column(db.String(8), db.ForeignKey('user.account_number'), nullable=False)
    transaction_type = db.Column(db.String(20), nullable=False)  # deposit, withdraw, transfer
    amount = db.Column(db.Float, nullable=False)
    details = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    balance_after = db.Column(db.Float, nullable=False)

# Helper functions
def generate_account_number():
    return ''.join(random.choices(string.digits, k=8))

def is_admin_logged_in():
    return session.get('admin_logged_in', False)

def is_user_logged_in():
    return 'user_account' in session

def get_current_user():
    if 'user_account' in session:
        return User.query.filter_by(account_number=session['user_account']).first()
    return None

# Routes
@app.route('/')
def landing_page():
    return render_template('landing.html')

@app.route('/admin_login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        if username == 'admin' and password == 'a123':
            session['admin_logged_in'] = True
            return redirect(url_for('admin_dashboard'))
        else:
            return render_template('landing.html', admin_error='Invalid credentials')
    
    return redirect(url_for('landing_page'))

@app.route('/user_login', methods=['GET', 'POST'])
def user_login():
    if request.method == 'POST':
        mobile = request.form['mobile']
        pin = request.form['pin']
        
        user = User.query.filter_by(mobile=mobile, pin=pin).first()
        if user:
            session['user_account'] = user.account_number
            session['user_name'] = user.name
            return redirect(url_for('customer_dashboard'))
        else:
            return render_template('landing.html', user_error='Invalid mobile number or PIN')
    
    return redirect(url_for('landing_page'))

@app.route('/admin_dashboard')
def admin_dashboard():
    if not is_admin_logged_in():
        return redirect(url_for('landing_page'))
    
    total_customers = User.query.count()
    total_bank_balance = db.session.query(db.func.sum(User.account_balance)).scalar() or 0
    total_wallet_balance = db.session.query(db.func.sum(User.wallet_balance)).scalar() or 0
    
    return render_template('admin_dashboard.html', 
                         total_customers=total_customers,
                         total_bank_balance=total_bank_balance,
                         total_wallet_balance=total_wallet_balance)

@app.route('/create_account', methods=['GET', 'POST'])
def create_account():
    if not is_admin_logged_in():
        return redirect(url_for('landing_page'))
    
    if request.method == 'POST':
        name = request.form['name']
        mobile = request.form['mobile']
        address = request.form['address']
        dob = datetime.strptime(request.form['dob'], '%Y-%m-%d').date()
        aadhar = request.form['aadhar']
        pin = request.form['pin']
        
        account_number = generate_account_number()
        while User.query.filter_by(account_number=account_number).first():
            account_number = generate_account_number()
        
        new_user = User(
            name=name,
            mobile=mobile,
            address=address,
            date_of_birth=dob,
            aadhar=aadhar,
            account_number=account_number,
            pin=pin
        )
        
        try:
            db.session.add(new_user)
            db.session.commit()
            return render_template('create_account.html', 
                                 success=True, 
                                 account_number=account_number,
                                 pin=pin)
        except Exception as e:
            db.session.rollback()
            return render_template('create_account.html', error='Account creation failed')
    
    return render_template('create_account.html')

@app.route('/analytics')
def analytics():
    if not is_admin_logged_in():
        return redirect(url_for('landing_page'))
    return render_template('analytics.html')

@app.route('/analytics_data/<period>')
def analytics_data(period):
    if not is_admin_logged_in():
        return jsonify({'error': 'Unauthorized'})
    
    # Generate analytics data based on period (weekly, monthly, yearly)
    end_date = datetime.now()
    
    if period == 'weekly':
        start_date = end_date - timedelta(weeks=12)
        group_format = '%Y-W%U'
    elif period == 'monthly':
        start_date = end_date - timedelta(days=365)
        group_format = '%Y-%m'
    else:  # yearly
        start_date = end_date - timedelta(days=365*5)
        group_format = '%Y'
    
    transactions = Transaction.query.filter(Transaction.timestamp >= start_date).all()
    
    data = {}
    for transaction in transactions:
        period_key = transaction.timestamp.strftime(group_format)
        if period_key not in data:
            data[period_key] = {'deposits': 0, 'withdrawals': 0, 'transfers': 0}
        
        if transaction.transaction_type == 'deposit':
            data[period_key]['deposits'] += transaction.amount
        elif transaction.transaction_type == 'withdraw':
            data[period_key]['withdrawals'] += transaction.amount
        elif transaction.transaction_type == 'transfer':
            data[period_key]['transfers'] += transaction.amount
    
    return jsonify(data)

@app.route('/transaction_reports', methods=['GET', 'POST'])
def transaction_reports():
    if not is_admin_logged_in():
        return redirect(url_for('landing_page'))
    
    transactions = []
    if request.method == 'POST':
        account_number = request.form.get('account_number', '').strip()
        from_date = request.form.get('from_date', '').strip()
        to_date = request.form.get('to_date', '').strip()
        
        query = Transaction.query
        
        if account_number:
            query = query.filter_by(account_number=account_number)
        
        if from_date:
            try:
                from_date_obj = datetime.strptime(from_date, '%Y-%m-%d')
                query = query.filter(Transaction.timestamp >= from_date_obj)
            except ValueError:
                pass  # Ignore invalid date format
        
        if to_date:
            try:
                to_date_obj = datetime.strptime(to_date, '%Y-%m-%d') + timedelta(days=1)
                query = query.filter(Transaction.timestamp < to_date_obj)
            except ValueError:
                pass  # Ignore invalid date format
        
        transactions = query.order_by(Transaction.timestamp.desc()).all()
    
    return render_template('transaction_reports.html', transactions=transactions)

@app.route('/search_profiles', methods=['GET', 'POST'])
def search_profiles():
    if not is_admin_logged_in():
        return redirect(url_for('landing_page'))
    
    user = None
    if request.method == 'POST':
        account_number = request.form['account_number']
        user = User.query.filter_by(account_number=account_number).first()
    
    return render_template('search_profiles.html', user=user)

@app.route('/users_management')
def users_management():
    if not is_admin_logged_in():
        return redirect(url_for('landing_page'))
    
    users = User.query.all()
    total_customers = len(users)
    total_bank_balance = sum(user.account_balance for user in users)
    total_wallet_balance = sum(user.wallet_balance for user in users)
    
    return render_template('users_management.html', 
                         users=users,
                         total_customers=total_customers,
                         total_bank_balance=total_bank_balance,
                         total_wallet_balance=total_wallet_balance)

@app.route('/customer_dashboard')
def customer_dashboard():
    if not is_user_logged_in():
        return redirect(url_for('landing_page'))
    
    user = get_current_user()
    return render_template('customer_dashboard.html', user=user)

@app.route('/operations', methods=['GET', 'POST'])
def operations():
    if not is_user_logged_in():
        return redirect(url_for('landing_page'))
    
    user = get_current_user()
    message = None
    
    if request.method == 'POST':
        try:
            operation = request.form['operation']
            amount = float(request.form['amount'])
            pin = request.form['pin']
            
            if pin != user.pin:
                message = "Invalid PIN"
            elif amount <= 0:
                message = "Amount must be greater than zero"
            elif operation == 'deposit':
                user.account_balance += amount
                transaction = Transaction(
                    account_number=user.account_number,
                    transaction_type='deposit',
                    amount=amount,
                    details='Deposit to account',
                    balance_after=user.account_balance
                )
                message = f"Successfully deposited ${amount:.2f}"
                
            elif operation == 'withdraw':
                if amount <= user.account_balance:
                    user.account_balance -= amount
                    user.wallet_balance += amount
                    transaction = Transaction(
                        account_number=user.account_number,
                        transaction_type='withdraw',
                        amount=amount,
                        details='Withdraw to wallet',
                        balance_after=user.account_balance
                    )
                    message = f"Successfully withdrew ${amount:.2f} to wallet"
                else:
                    message = "Insufficient balance"
                    
            elif operation == 'transfer':
                to_account = request.form['to_account']
                to_user = User.query.filter_by(account_number=to_account).first()
                
                if not to_user:
                    message = "Recipient account not found"
                elif amount > user.account_balance:
                    message = "Insufficient balance"
                else:
                    user.account_balance -= amount
                    to_user.account_balance += amount
                    
                    # Create transactions for both users
                    transaction1 = Transaction(
                        account_number=user.account_number,
                        transaction_type='transfer',
                        amount=-amount,
                        details=f'Transfer to {to_account}',
                        balance_after=user.account_balance
                    )
                    transaction2 = Transaction(
                        account_number=to_account,
                        transaction_type='transfer',
                        amount=amount,
                        details=f'Transfer from {user.account_number}',
                        balance_after=to_user.account_balance
                    )
                    db.session.add(transaction1)
                    db.session.add(transaction2)
                    message = f"Successfully transferred ${amount:.2f} to {to_account}"
            
            if operation in ['deposit', 'withdraw']:
                db.session.add(transaction)
            
            db.session.commit()
            
        except ValueError:
            message = "Invalid amount entered"
        except Exception as e:
            db.session.rollback()
            message = "Transaction failed. Please try again."
    
    return render_template('operations.html', user=user, message=message)

@app.route('/profile')
def profile():
    if not is_user_logged_in():
        return redirect(url_for('landing_page'))
    
    user = get_current_user()
    return render_template('profile.html', user=user)

@app.route('/history')
def history():
    if not is_user_logged_in():
        return redirect(url_for('landing_page'))
    
    user = get_current_user()
    transactions = Transaction.query.filter_by(account_number=user.account_number).order_by(Transaction.timestamp.desc()).all()
    return render_template('history.html', user=user, transactions=transactions)

@app.route('/chatbot', methods=['GET', 'POST'])
def chatbot():
    if not is_user_logged_in():
        return redirect(url_for('landing_page'))
    
    user = get_current_user()
    response = None
    
    if request.method == 'POST':
        query = request.form['query'].lower()
        
        if 'balance' in query:
            response = f"Your account balance is ${user.account_balance:.2f} and wallet balance is ${user.wallet_balance:.2f}"
        elif 'account number' in query:
            response = f"Your account number is {user.account_number}"
        elif 'mobile' in query or 'phone' in query:
            response = f"Your registered mobile number is {user.mobile}"
        elif 'address' in query:
            response = f"Your address is {user.address}"
        elif 'birth' in query or 'dob' in query:
            response = f"Your date of birth is {user.date_of_birth}"
        elif 'aadhar' in query:
            response = f"Your Aadhar number is {user.aadhar}"
        elif 'transaction' in query or 'history' in query:
            recent_transactions = Transaction.query.filter_by(account_number=user.account_number).order_by(Transaction.timestamp.desc()).limit(5).all()
            response = "Your recent transactions:\n"
            for t in recent_transactions:
                response += f"- {t.timestamp.strftime('%Y-%m-%d')}: {t.transaction_type.title()} of ${t.amount:.2f}\n"
        else:
            response = "I can help you with account balance, account details, transaction history, and general banking information."
    
    return render_template('chatbot.html', user=user, response=response)
@app.route('/scan_and_pay', methods=['GET', 'POST'])
def scan_and_pay():
    if not is_user_logged_in():
        return redirect(url_for('landing_page'))
    
    user = get_current_user()
    message = None
    
    if request.method == 'POST':
        try:
            qr_data = request.form.get('qr_data')
            pin = request.form.get('pin')
            
            if pin != user.pin:
                message = "Invalid PIN"
            elif qr_data:
                # Parse QR data (expected format: account_number:amount:description)
                try:
                    parts = qr_data.split(':')
                    if len(parts) >= 2:
                        to_account = parts[0]
                        amount = float(parts[1])
                        description = parts[2] if len(parts) > 2 else "QR Payment"
                        
                        to_user = User.query.filter_by(account_number=to_account).first()
                        
                        if not to_user:
                            message = "Invalid QR code: Recipient account not found"
                        elif amount <= 0:
                            message = "Invalid amount in QR code"
                        elif amount > user.wallet_balance:
                            message = "Insufficient wallet balance for this payment"
                        else:
                            # Process payment from wallet
                            user.wallet_balance -= amount
                            to_user.account_balance += amount
                            
                            # Create transactions
                            transaction1 = Transaction(
                                account_number=user.account_number,
                                transaction_type='transfer',
                                amount=-amount,
                                details=f'QR Payment to {to_account}: {description}',
                                balance_after=user.account_balance
                            )
                            transaction2 = Transaction(
                                account_number=to_account,
                                transaction_type='transfer',
                                amount=amount,
                                details=f'QR Payment from {user.account_number}: {description}',
                                balance_after=to_user.account_balance
                            )
                            
                            db.session.add(transaction1)
                            db.session.add(transaction2)
                            db.session.commit()
                            
                            message = f"Payment successful! ${amount:.2f} sent to {to_account}"
                    else:
                        message = "Invalid QR code format"
                except ValueError:
                    message = "Invalid QR code: Amount must be a number"
                except Exception as e:
                    db.session.rollback()
                    message = "Payment failed. Please try again."
            else:
                message = "No QR code data received"
                
        except Exception as e:
            message = "An error occurred. Please try again."
    
    return render_template('scan_and_pay.html', user=user, message=message)

@app.route('/generate_qr')
def generate_qr():
    if not is_user_logged_in():
        return redirect(url_for('landing_page'))
    
    user = get_current_user()
    amount = request.args.get('amount', '0')
    description = request.args.get('description', 'Payment Request')
    
    # Generate QR data
    qr_data = f"{user.account_number}:{amount}:{description}"
    
    return render_template('generate_qr.html', 
                         user=user, 
                         qr_data=qr_data, 
                         amount=amount, 
                         description=description)
@app.route('/budgeting')
def budgeting():
    if not is_user_logged_in():
        return redirect(url_for('landing_page'))
    
    user = get_current_user()
    if not user:
        return redirect(url_for('landing_page'))
    
    # Get transaction data for last 30 days
    thirty_days_ago = datetime.now() - timedelta(days=30)
    transactions = Transaction.query.filter(
        Transaction.account_number == user.account_number,
        Transaction.timestamp >= thirty_days_ago
    ).all()
    
    # Calculate totals safely
    deposits = sum(t.amount for t in transactions if t.transaction_type == 'deposit' and t.amount > 0)
    withdrawals = sum(t.amount for t in transactions if t.transaction_type == 'withdraw' and t.amount > 0)
    transfers = sum(abs(t.amount) for t in transactions if t.transaction_type == 'transfer' and t.amount != 0)
    
    # Generate suggestions
    suggestions = []
    if withdrawals > deposits and deposits > 0:
        suggestions.append("Consider reducing your spending as your withdrawals exceed deposits.")
    if user.account_balance < 1000:
        suggestions.append("Your account balance is low. Consider making a deposit.")
    if user.wallet_balance > user.account_balance:
        suggestions.append("You have more money in your wallet than your main account.")
    if len(transactions) == 0:
        suggestions.append("Start using your account to see personalized budgeting insights.")
    
    chart_data = {
        'deposits': float(deposits),
        'withdrawals': float(withdrawals),
        'transfers': float(transfers),
        'account_balance': float(user.account_balance)
    }
    
    return render_template('budgeting.html', user=user, chart_data=chart_data, suggestions=suggestions)

@app.route('/download_statement/<statement_type>')
def download_statement(statement_type):
    if not (is_admin_logged_in() or is_user_logged_in()):
        return redirect(url_for('landing_page'))
    
    # Generate PDF statement
    buffer = io.BytesIO()
    p = canvas.Canvas(buffer, pagesize=letter)
    
    # Add content to PDF
    p.setFont("Helvetica-Bold", 16)
    p.drawString(50, 750, "E-Bank Statement")
    
    if is_user_logged_in():
        user = get_current_user()
        account_number = user.account_number
    else:
        account_number = request.args.get('account', 'ALL')
    
    # Add statement details based on type
    end_date = datetime.now()
    if statement_type == 'weekly':
        start_date = end_date - timedelta(weeks=1)
    elif statement_type == 'monthly':
        start_date = end_date - timedelta(days=30)
    else:  # yearly
        start_date = end_date - timedelta(days=365)
    
    p.setFont("Helvetica", 12)
    p.drawString(50, 720, f"Period: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
    
    if account_number != 'ALL':
        p.drawString(50, 700, f"Account Number: {account_number}")
    
    # Get transactions
    query = Transaction.query.filter(Transaction.timestamp >= start_date)
    if account_number != 'ALL':
        query = query.filter_by(account_number=account_number)
    
    transactions = query.order_by(Transaction.timestamp.desc()).all()
    
    y_position = 650
    p.drawString(50, y_position, "Date")
    p.drawString(150, y_position, "Type")
    p.drawString(250, y_position, "Amount")
    p.drawString(350, y_position, "Details")
    
    y_position -= 20
    for transaction in transactions:
        if y_position < 50:
            p.showPage()
            y_position = 750
        
        p.drawString(50, y_position, transaction.timestamp.strftime('%Y-%m-%d'))
        p.drawString(150, y_position, transaction.transaction_type)
        p.drawString(250, y_position, f"${transaction.amount:.2f}")
        p.drawString(350, y_position, transaction.details or '')
        y_position -= 20
    
    p.save()
    buffer.seek(0)
    
    return send_file(
        buffer,
        as_attachment=True,
        download_name=f'statement_{statement_type}_{datetime.now().strftime("%Y%m%d")}.pdf',
        mimetype='application/pdf'
    )

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('landing_page'))

@app.route('/delete_user/<account_number>')
def delete_user(account_number):
    if not is_admin_logged_in():
        return redirect(url_for('landing_page'))
    
    user = User.query.filter_by(account_number=account_number).first()
    if user:
        # Delete associated transactions first
        Transaction.query.filter_by(account_number=account_number).delete()
        db.session.delete(user)
        db.session.commit()
    
    return redirect(url_for('users_management'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
