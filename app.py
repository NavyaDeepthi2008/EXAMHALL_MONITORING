from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_cors import CORS
import os
import json
import re
from datetime import datetime
import base64

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-in-production'

# Configure CORS for single domain deployment
# Allow all origins for development, restrict in production
CORS(app, resources={
    r"/*": {
        "origins": "*",
        "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        "allow_headers": ["Content-Type", "Authorization", "X-Requested-With"]
    }
})

# Configure Flask for production
app.config['JSON_SORT_KEYS'] = False
app.config['JSONIFY_PRETTYPRINT_REGULAR'] = False

# In-memory storage (use database in production)
users_db = {
    'admin@exam.com': {'password': 'admin123', 'name': 'Admin User'},
    'invigilator@exam.com': {'password': 'invig123', 'name': 'Invigilator'},
    'student@exam.com': {'password': 'student123', 'name': 'Student'}
}

# Store exam sessions and violations
exam_sessions = {}
violations_log = []

@app.route('/')
def index():
    """Serve single-page website"""
    return render_template('index.html')

@app.route('/login')
def login():
    """Serve login page"""
    return render_template('index.html')

@app.route('/website')
def website():
    """Serve single-page website"""
    return render_template('index.html')

@app.route('/register')
def register():
    """Serve registration page"""
    return render_template('register.html')

@app.route('/api/login', methods=['POST'])
def api_login():
    """Handle login API request"""
    if not request.json:
        return jsonify({
            'success': False,
            'message': 'Invalid request. JSON data required.'
        }), 400
    
    data = request.json
    username = data.get('username', '').strip().lower()
    password = data.get('password', '')
    remember = data.get('remember', False)
    
    # Check if user exists
    if username not in users_db:
        return jsonify({
            'success': False,
            'message': 'Account not found. Please register first.',
            'suggest_register': True
        }), 401
    
    # Validate credentials
    if users_db[username]['password'] == password:
        session['username'] = username
        session['name'] = users_db[username]['name']
        session['logged_in'] = True
        
        return jsonify({
            'success': True,
            'message': 'Login successful',
            'username': username,
            'name': users_db[username]['name']
        }), 200
    else:
        return jsonify({
            'success': False,
            'message': 'Invalid password. Please check your credentials.'
        }), 401

@app.route('/dashboard')
def dashboard():
    """Serve dashboard page"""
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    username = session.get('username', '')
    name = session.get('name', '')
    
    return render_template('dashboard.html', username=username, name=name)

@app.route('/api/start-monitoring', methods=['POST'])
def start_monitoring():
    """Start monitoring session"""
    if not session.get('logged_in'):
        return jsonify({'success': False, 'message': 'Not authenticated'}), 401
    
    username = session.get('username')
    session_id = f"{username}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
    
    exam_sessions[session_id] = {
        'username': username,
        'start_time': datetime.now().isoformat(),
        'status': 'active',
        'violations': 0,
        'disqualified': False,
        'photos': []
    }
    
    return jsonify({
        'success': True,
        'session_id': session_id,
        'message': 'Monitoring started'
    }), 200

@app.route('/api/upload-surrounding-photo', methods=['POST'])
def upload_surrounding_photo():
    """Upload surrounding photo"""
    if not session.get('logged_in'):
        return jsonify({'success': False, 'message': 'Not authenticated'}), 401
    
    if not request.json:
        return jsonify({'success': False, 'message': 'Invalid request. JSON data required.'}), 400
    
    data = request.json
    photo_data = data.get('photo')
    session_id = data.get('session_id')
    
    if not photo_data or not session_id:
        return jsonify({'success': False, 'message': 'Missing photo or session_id'}), 400
    
    # Save photo (in production, save to file system or cloud storage)
    photo_info = {
        'timestamp': datetime.now().isoformat(),
        'data': photo_data,
        'type': 'surrounding'
    }
    
    if session_id in exam_sessions:
        exam_sessions[session_id]['photos'].append(photo_info)
    
    # Create uploads directory if it doesn't exist
    os.makedirs('uploads', exist_ok=True)
    
    # Save photo to file
    try:
        # Remove data URL prefix
        if ',' in photo_data:
            header, encoded = photo_data.split(',', 1)
            photo_bytes = base64.b64decode(encoded)
            
            filename = f"uploads/surrounding_{session_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}.jpg"
            with open(filename, 'wb') as f:
                f.write(photo_bytes)
            
            photo_info['filename'] = filename
    except Exception as e:
        print(f"Error saving photo: {e}")
    
    return jsonify({
        'success': True,
        'message': 'Photo uploaded successfully',
        'photo_info': photo_info
    }), 200

@app.route('/api/detect-violation', methods=['POST'])
def detect_violation():
    """Handle violation detection"""
    if not session.get('logged_in'):
        return jsonify({'success': False, 'message': 'Not authenticated'}), 401
    
    data = request.json
    session_id = data.get('session_id')
    violation_type = data.get('violation_type', 'movement')
    movement_data = data.get('movement_data', {})
    
    if not session_id or session_id not in exam_sessions:
        return jsonify({'success': False, 'message': 'Invalid session'}), 400
    
    session_data = exam_sessions[session_id]
    session_data['violations'] += 1
    
    violation_record = {
        'session_id': session_id,
        'username': session_data['username'],
        'violation_type': violation_type,
        'timestamp': datetime.now().isoformat(),
        'movement_data': movement_data,
        'violation_count': session_data['violations']
    }
    
    violations_log.append(violation_record)
    
    # Disqualify after 3 violations
    disqualified = False
    if session_data['violations'] >= 3:
        session_data['disqualified'] = True
        session_data['status'] = 'disqualified'
        disqualified = True
    
    return jsonify({
        'success': True,
        'violations': session_data['violations'],
        'disqualified': disqualified,
        'message': 'Violation detected' if not disqualified else 'Student disqualified from exam',
        'violation_record': violation_record
    }), 200

@app.route('/api/get-session-status', methods=['GET'])
def get_session_status():
    """Get current session status"""
    if not session.get('logged_in'):
        return jsonify({'success': False, 'message': 'Not authenticated'}), 401
    
    username = session.get('username')
    
    # Find active session for user
    active_session = None
    for session_id, session_data in exam_sessions.items():
        if session_data['username'] == username and session_data['status'] == 'active':
            active_session = {
                'session_id': session_id,
                **session_data
            }
            break
    
    return jsonify({
        'success': True,
        'session': active_session
    }), 200

@app.route('/api/register', methods=['POST'])
def api_register():
    """Handle registration API request"""
    if not request.json:
        return jsonify({
            'success': False,
            'message': 'Invalid request. JSON data required.'
        }), 400
    
    data = request.json
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')
    confirm_password = data.get('confirm_password', '')
    full_name = data.get('full_name', '').strip()
    
    # Validation
    if not email or not password or not confirm_password or not full_name:
        return jsonify({
            'success': False,
            'message': 'All fields are required'
        }), 400
    
    # Email validation
    email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if not re.match(email_pattern, email):
        return jsonify({
            'success': False,
            'message': 'Please enter a valid email address'
        }), 400
    
    # Check if user already exists
    if email in users_db:
        return jsonify({
            'success': False,
            'message': 'An account with this email already exists. Please login instead.'
        }), 400
    
    # Password validation
    if len(password) < 6:
        return jsonify({
            'success': False,
            'message': 'Password must be at least 6 characters long'
        }), 400
    
    # Password confirmation
    if password != confirm_password:
        return jsonify({
            'success': False,
            'message': 'Passwords do not match'
        }), 400
    
    # Name validation
    if len(full_name) < 3:
        return jsonify({
            'success': False,
            'message': 'Full name must be at least 3 characters long'
        }), 400
    
    # Create new user
    users_db[email] = {
        'password': password,
        'name': full_name
    }
    
    return jsonify({
        'success': True,
        'message': 'Registration successful! You can now login.',
        'email': email
    }), 200

@app.route('/api/logout', methods=['POST'])
def logout():
    """Handle logout"""
    session.clear()
    return jsonify({'success': True, 'message': 'Logged out successfully'}), 200

@app.route('/api/violations', methods=['GET'])
def get_violations():
    """Get all violations (for admin/invigilator)"""
    if not session.get('logged_in'):
        return jsonify({'success': False, 'message': 'Not authenticated'}), 401
    
    username = session.get('username')
    user_violations = [v for v in violations_log if v['username'] == username]
    
    return jsonify({
        'success': True,
        'violations': user_violations,
        'total': len(user_violations)
    }), 200

if __name__ == '__main__':
    # Create uploads directory
    os.makedirs('uploads', exist_ok=True)
    
    print("=" * 70)
    print(" " * 15 + "EXAM HALL MONITORING SYSTEM")
    print(" " * 10 + "Complete Website - Ready to Deploy")
    print("=" * 70)
    print("\n🌐 Website Routes:")
    print("  • Root:        http://127.0.0.1:5000/")
    print("  • Login:       http://127.0.0.1:5000/login")
    print("  • Register:    http://127.0.0.1:5000/register")
    print("  • Dashboard:   http://127.0.0.1:5000/dashboard")
    print("\n📋 API Endpoints:")
    print("  • POST /api/login")
    print("  • POST /api/register")
    print("  • POST /api/start-monitoring")
    print("  • POST /api/upload-surrounding-photo")
    print("  • POST /api/detect-violation")
    print("  • GET  /api/get-session-status")
    print("  • POST /api/logout")
    print("  • GET  /api/violations")
    print("\n🔑 Test Credentials:")
    print("  • Admin:       admin@exam.com / admin123")
    print("  • Invigilator: invigilator@exam.com / invig123")
    print("  • Student:     student@exam.com / student123")
    print("\n✅ Status: All pages connected and ready!")
    print("=" * 70 + "\n")
    
    app.run(debug=True, host='0.0.0.0', port=5000)

