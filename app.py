from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.date import DateTrigger
from datetime import datetime, timedelta
import os
import atexit

from config import Config
from models import db, User, ScheduledMessage, MessageLog
from whatsapp_automation import whatsapp_automation

# Initialize Flask app
app = Flask(__name__)
app.config.from_object(Config)

# Initialize extensions
db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Initialize scheduler
scheduler = BackgroundScheduler()
scheduler.start()
atexit.register(lambda: scheduler.shutdown())

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def send_scheduled_message(message_id):
    """Function to send scheduled message"""
    with app.app_context():
        message = ScheduledMessage.query.get(message_id)
        if not message or message.status != 'pending':
            return
        
        try:
            # Ensure WhatsApp Web is ready
            if not whatsapp_automation.is_logged_in:
                if not whatsapp_automation.open_whatsapp_web():
                    raise Exception("Failed to connect to WhatsApp Web")
            
            # Send the message
            success = whatsapp_automation.send_message(
                message.recipient_phone,
                message.message_content
            )
            
            if success:
                message.status = 'sent'
                message.sent_at = datetime.utcnow()
                
                # Log success
                log = MessageLog(
                    user_id=message.user_id,
                    message_id=message.id,
                    action='sent',
                    details=f'Message sent to {message.recipient_phone}'
                )
            else:
                message.status = 'failed'
                message.error_message = 'Failed to send message'
                
                # Log failure
                log = MessageLog(
                    user_id=message.user_id,
                    message_id=message.id,
                    action='failed',
                    details='Failed to send message'
                )
            
            db.session.add(log)
            db.session.commit()
            
        except Exception as e:
            message.status = 'failed'
            message.error_message = str(e)
            
            # Log error
            log = MessageLog(
                user_id=message.user_id,
                message_id=message.id,
                action='failed',
                details=f'Error: {str(e)}'
            )
            
            db.session.add(log)
            db.session.commit()

@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user, remember=True)
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password', 'error')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        
        # Check if user exists
        if User.query.filter_by(username=username).first():
            flash('Username already exists', 'error')
            return render_template('login.html')
        
        if User.query.filter_by(email=email).first():
            flash('Email already exists', 'error')
            return render_template('login.html')
        
        # Create new user
        user = User(username=username, email=email)
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    # Get user's scheduled messages
    messages = ScheduledMessage.query.filter_by(user_id=current_user.id)\
        .order_by(ScheduledMessage.created_at.desc()).limit(10).all()
    
    # Get message statistics
    total_messages = ScheduledMessage.query.filter_by(user_id=current_user.id).count()
    sent_messages = ScheduledMessage.query.filter_by(user_id=current_user.id, status='sent').count()
    pending_messages = ScheduledMessage.query.filter_by(user_id=current_user.id, status='pending').count()
    failed_messages = ScheduledMessage.query.filter_by(user_id=current_user.id, status='failed').count()
    
    stats = {
        'total': total_messages,
        'sent': sent_messages,
        'pending': pending_messages,
        'failed': failed_messages
    }
    
    return render_template('dashboard.html', messages=messages, stats=stats)

@app.route('/compose')
@login_required
def compose():
    return render_template('compose.html')

@app.route('/schedule_message', methods=['POST'])
@login_required
def schedule_message():
    try:
        data = request.get_json()
        
        # Validate input
        if not all(key in data for key in ['phone', 'message', 'schedule_time']):
            return jsonify({'success': False, 'error': 'Missing required fields'})
        
        # Parse schedule time
        schedule_time = datetime.fromisoformat(data['schedule_time'].replace('Z', '+00:00'))
        
        # Create scheduled message
        message = ScheduledMessage(
            user_id=current_user.id,
            recipient_phone=data['phone'],
            recipient_name=data.get('name', ''),
            message_content=data['message'],
            scheduled_time=schedule_time,
            status='pending'
        )
        
        db.session.add(message)
        db.session.commit()
        
        # Schedule the message
        scheduler.add_job(
            func=send_scheduled_message,
            trigger=DateTrigger(run_date=schedule_time),
            args=[message.id],
            id=f'message_{message.id}'
        )
        
        # Log message creation
        log = MessageLog(
            user_id=current_user.id,
            message_id=message.id,
            action='created',
            details=f'Message scheduled for {schedule_time}'
        )
        db.session.add(log)
        db.session.commit()
        
        return jsonify({'success': True, 'message_id': message.id})
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/cancel_message/<int:message_id>', methods=['POST'])
@login_required
def cancel_message(message_id):
    message = ScheduledMessage.query.filter_by(
        id=message_id, 
        user_id=current_user.id
    ).first()
    
    if not message:
        return jsonify({'success': False, 'error': 'Message not found'})
    
    if message.status != 'pending':
        return jsonify({'success': False, 'error': 'Message cannot be cancelled'})
    
    # Cancel scheduled job
    try:
        scheduler.remove_job(f'message_{message_id}')
    except:
        pass
    
    # Update message status
    message.status = 'cancelled'
    
    # Log cancellation
    log = MessageLog(
        user_id=current_user.id,
        message_id=message.id,
        action='cancelled',
        details='Message cancelled by user'
    )
    
    db.session.add(log)
    db.session.commit()
    
    return jsonify({'success': True})

@app.route('/whatsapp_status')
@login_required
def whatsapp_status():
    """Check WhatsApp Web connection status"""
    try:
        if not whatsapp_automation.is_logged_in:
            # Try to open WhatsApp Web
            if whatsapp_automation.open_whatsapp_web():
                status = 'logged_in'
            else:
                status = 'login_required'
        else:
            status = 'logged_in'
        
        return jsonify({'status': status})
    except Exception as e:
        return jsonify({'status': 'error', 'error': str(e)})

@app.route('/connect_whatsapp')
@login_required
def connect_whatsapp():
    """Initialize WhatsApp Web connection"""
    try:
        if whatsapp_automation.open_whatsapp_web():
            return jsonify({'success': True, 'logged_in': whatsapp_automation.is_logged_in})
        else:
            return jsonify({'success': True, 'logged_in': False})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/messages')
@login_required
def api_messages():
    """API endpoint to get user's messages"""
    messages = ScheduledMessage.query.filter_by(user_id=current_user.id)\
        .order_by(ScheduledMessage.created_at.desc()).all()
    
    return jsonify({
        'messages': [{
            'id': msg.id,
            'phone': msg.recipient_phone,
            'name': msg.recipient_name,
            'content': msg.message_content,
            'scheduled_time': msg.scheduled_time.isoformat(),
            'status': msg.status,
            'created_at': msg.created_at.isoformat()
        } for msg in messages]
    })

if __name__ == '__main__':
    with app.app_context():
        # Create tables
        db.create_all()
        
        # Create admin user if not exists
        if not User.query.filter_by(username='admin').first():
            admin = User(username='admin', email='admin@example.com')
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
            print("Admin user created: username=admin, password=admin123")
    
    app.run(debug=True, host='0.0.0.0', port=5000)
