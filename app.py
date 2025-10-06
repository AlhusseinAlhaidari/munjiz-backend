#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Munjiz Backend API
==================

Flask-based REST API for the Munjiz home services marketplace application.
Provides authentication, user management, project management, and basic chat functionality.

Author: Manus AI
Created: 2024
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
import sqlite3
import bcrypt
import datetime
import uuid
import os
import json

# Initialize Flask app
app = Flask(__name__)
app.config['JWT_SECRET_KEY'] = 'munjiz-super-secret-key-2024'  # Change this in production
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = datetime.timedelta(days=7)

# Initialize extensions
jwt = JWTManager(app)
CORS(app)

# Database configuration
DATABASE_PATH = 'munjiz.db'

def init_database():
    """Initialize the SQLite database with required tables."""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    # Users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            first_name TEXT NOT NULL,
            last_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            phone_number TEXT,
            user_type TEXT NOT NULL CHECK (user_type IN ('client', 'service_provider')),
            status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'inactive', 'suspended')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            profile_data TEXT  -- JSON string for additional profile data
        )
    ''')
    
    # Projects table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS projects (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            category_id TEXT NOT NULL,
            budget REAL NOT NULL,
            priority TEXT NOT NULL CHECK (priority IN ('low', 'medium', 'high', 'urgent')),
            status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'published', 'in_progress', 'completed', 'cancelled')),
            client_id TEXT NOT NULL,
            assigned_provider_id TEXT,
            location_data TEXT,  -- JSON string for location data
            start_date TIMESTAMP,
            end_date TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (client_id) REFERENCES users (id),
            FOREIGN KEY (assigned_provider_id) REFERENCES users (id)
        )
    ''')
    
    # Service categories table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS service_categories (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT,
            icon TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Chat conversations table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS conversations (
            id TEXT PRIMARY KEY,
            client_id TEXT NOT NULL,
            provider_id TEXT NOT NULL,
            project_id TEXT,
            last_message TEXT,
            last_message_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (client_id) REFERENCES users (id),
            FOREIGN KEY (provider_id) REFERENCES users (id),
            FOREIGN KEY (project_id) REFERENCES projects (id)
        )
    ''')
    
    # Chat messages table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id TEXT PRIMARY KEY,
            conversation_id TEXT NOT NULL,
            sender_id TEXT NOT NULL,
            message_text TEXT NOT NULL,
            message_type TEXT DEFAULT 'text' CHECK (message_type IN ('text', 'image', 'file', 'location')),
            is_read BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (conversation_id) REFERENCES conversations (id),
            FOREIGN KEY (sender_id) REFERENCES users (id)
        )
    ''')
    
    # Reviews table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS reviews (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL,
            client_id TEXT NOT NULL,
            provider_id TEXT NOT NULL,
            rating INTEGER NOT NULL CHECK (rating >= 1 AND rating <= 5),
            comment TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (project_id) REFERENCES projects (id),
            FOREIGN KEY (client_id) REFERENCES users (id),
            FOREIGN KEY (provider_id) REFERENCES users (id)
        )
    ''')
    
    # Insert default service categories
    default_categories = [
        ('cleaning', 'تنظيف المنزل', 'خدمات التنظيف الشامل للمنازل والمكاتب', 'cleaning'),
        ('electrical', 'كهرباء', 'خدمات الكهرباء والصيانة الكهربائية', 'electrical'),
        ('plumbing', 'سباكة', 'خدمات السباكة وإصلاح الأنابيب', 'plumbing'),
        ('carpentry', 'نجارة', 'خدمات النجارة وصناعة الأثاث', 'carpentry'),
        ('painting', 'دهان', 'خدمات الدهان والديكور', 'painting'),
        ('ac_repair', 'تكييف', 'خدمات صيانة وإصلاح التكييف', 'ac_repair')
    ]
    
    for category_id, name, description, icon in default_categories:
        cursor.execute('''
            INSERT OR IGNORE INTO service_categories (id, name, description, icon)
            VALUES (?, ?, ?, ?)
        ''', (category_id, name, description, icon))
    
    conn.commit()
    conn.close()

def get_db_connection():
    """Get a database connection."""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def hash_password(password):
    """Hash a password using bcrypt."""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_password(password, hashed):
    """Verify a password against its hash."""
    return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))

# Error handlers
@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Resource not found'}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({'error': 'Internal server error'}), 500

# Authentication endpoints
@app.route('/api/auth/register', methods=['POST'])
def register():
    """Register a new user."""
    try:
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['firstName', 'lastName', 'email', 'password', 'userType']
        for field in required_fields:
            if field not in data or not data[field]:
                return jsonify({'error': f'Missing required field: {field}'}), 400
        
        # Validate user type
        if data['userType'] not in ['client', 'service_provider']:
            return jsonify({'error': 'Invalid user type'}), 400
        
        # Check if email already exists
        conn = get_db_connection()
        existing_user = conn.execute(
            'SELECT id FROM users WHERE email = ?', (data['email'],)
        ).fetchone()
        
        if existing_user:
            conn.close()
            return jsonify({'error': 'Email already registered'}), 409
        
        # Create new user
        user_id = str(uuid.uuid4())
        password_hash = hash_password(data['password'])
        
        # Prepare profile data
        profile_data = {
            'address': data.get('address', ''),
            'city': data.get('city', ''),
            'country': data.get('country', 'السعودية'),
        }
        
        # Add service provider specific data
        if data['userType'] == 'service_provider':
            profile_data['serviceProviderProfile'] = {
                'averageRating': 0.0,
                'yearsOfExperience': data.get('yearsOfExperience', 0),
                'hourlyRate': data.get('hourlyRate', 0.0),
                'categories': data.get('categories', []),
                'isAvailable': True,
                'bio': data.get('bio', ''),
                'skills': data.get('skills', [])
            }
        
        conn.execute('''
            INSERT INTO users (id, first_name, last_name, email, password_hash, 
                             phone_number, user_type, profile_data)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            user_id,
            data['firstName'],
            data['lastName'],
            data['email'],
            password_hash,
            data.get('phoneNumber', ''),
            data['userType'],
            json.dumps(profile_data)
        ))
        
        conn.commit()
        conn.close()
        
        # Create access token
        access_token = create_access_token(identity=user_id)
        
        return jsonify({
            'message': 'User registered successfully',
            'user': {
                'id': user_id,
                'firstName': data['firstName'],
                'lastName': data['lastName'],
                'email': data['email'],
                'userType': data['userType']
            },
            'accessToken': access_token
        }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/auth/login', methods=['POST'])
def login():
    """Authenticate user and return access token."""
    try:
        data = request.get_json()
        
        # Validate required fields
        if not data.get('email') or not data.get('password'):
            return jsonify({'error': 'Email and password are required'}), 400
        
        # Find user by email
        conn = get_db_connection()
        user = conn.execute('''
            SELECT id, first_name, last_name, email, password_hash, user_type, 
                   status, profile_data
            FROM users WHERE email = ?
        ''', (data['email'],)).fetchone()
        
        conn.close()
        
        if not user or not verify_password(data['password'], user['password_hash']):
            return jsonify({'error': 'Invalid email or password'}), 401
        
        if user['status'] != 'active':
            return jsonify({'error': 'Account is not active'}), 403
        
        # Create access token
        access_token = create_access_token(identity=user['id'])
        
        # Parse profile data
        profile_data = json.loads(user['profile_data']) if user['profile_data'] else {}
        
        return jsonify({
            'message': 'Login successful',
            'user': {
                'id': user['id'],
                'firstName': user['first_name'],
                'lastName': user['last_name'],
                'email': user['email'],
                'userType': user['user_type'],
                'status': user['status'],
                'profile': profile_data
            },
            'accessToken': access_token
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/auth/me', methods=['GET'])
@jwt_required()
def get_current_user():
    """Get current user information."""
    try:
        user_id = get_jwt_identity()
        
        conn = get_db_connection()
        user = conn.execute('''
            SELECT id, first_name, last_name, email, user_type, status, 
                   phone_number, profile_data, created_at
            FROM users WHERE id = ?
        ''', (user_id,)).fetchone()
        
        conn.close()
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Parse profile data
        profile_data = json.loads(user['profile_data']) if user['profile_data'] else {}
        
        return jsonify({
            'user': {
                'id': user['id'],
                'firstName': user['first_name'],
                'lastName': user['last_name'],
                'email': user['email'],
                'userType': user['user_type'],
                'status': user['status'],
                'phoneNumber': user['phone_number'],
                'profile': profile_data,
                'createdAt': user['created_at']
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Project endpoints
@app.route('/api/projects', methods=['GET'])
@jwt_required()
def get_projects():
    """Get projects for the current user."""
    try:
        user_id = get_jwt_identity()
        
        conn = get_db_connection()
        
        # Get user type to determine which projects to show
        user = conn.execute('SELECT user_type FROM users WHERE id = ?', (user_id,)).fetchone()
        
        if user['user_type'] == 'client':
            # Show projects created by this client
            projects = conn.execute('''
                SELECT p.*, u.first_name as provider_first_name, u.last_name as provider_last_name
                FROM projects p
                LEFT JOIN users u ON p.assigned_provider_id = u.id
                WHERE p.client_id = ?
                ORDER BY p.created_at DESC
            ''', (user_id,)).fetchall()
        else:
            # Show published projects for service providers
            projects = conn.execute('''
                SELECT p.*, u.first_name as client_first_name, u.last_name as client_last_name
                FROM projects p
                JOIN users u ON p.client_id = u.id
                WHERE p.status = 'published'
                ORDER BY p.created_at DESC
            ''', ).fetchall()
        
        conn.close()
        
        # Convert to list of dictionaries
        projects_list = []
        for project in projects:
            project_dict = dict(project)
            # Parse location data if exists
            if project_dict['location_data']:
                project_dict['location'] = json.loads(project_dict['location_data'])
            else:
                project_dict['location'] = None
            del project_dict['location_data']
            projects_list.append(project_dict)
        
        return jsonify({'projects': projects_list}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/projects', methods=['POST'])
@jwt_required()
def create_project():
    """Create a new project."""
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['title', 'description', 'categoryId', 'budget']
        for field in required_fields:
            if field not in data or not data[field]:
                return jsonify({'error': f'Missing required field: {field}'}), 400
        
        # Validate priority
        priority = data.get('priority', 'medium')
        if priority not in ['low', 'medium', 'high', 'urgent']:
            return jsonify({'error': 'Invalid priority'}), 400
        
        # Create new project
        project_id = str(uuid.uuid4())
        
        # Prepare location data
        location_data = None
        if data.get('location'):
            location_data = json.dumps(data['location'])
        
        conn = get_db_connection()
        conn.execute('''
            INSERT INTO projects (id, title, description, category_id, budget, 
                                priority, client_id, location_data, start_date)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            project_id,
            data['title'],
            data['description'],
            data['categoryId'],
            float(data['budget']),
            priority,
            user_id,
            location_data,
            data.get('startDate')
        ))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'message': 'Project created successfully',
            'projectId': project_id
        }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/projects/<project_id>/publish', methods=['POST'])
@jwt_required()
def publish_project(project_id):
    """Publish a project to make it visible to service providers."""
    try:
        user_id = get_jwt_identity()
        
        conn = get_db_connection()
        
        # Check if project exists and belongs to current user
        project = conn.execute('''
            SELECT id, client_id, status FROM projects 
            WHERE id = ? AND client_id = ?
        ''', (project_id, user_id)).fetchone()
        
        if not project:
            conn.close()
            return jsonify({'error': 'Project not found'}), 404
        
        if project['status'] != 'draft':
            conn.close()
            return jsonify({'error': 'Project is already published'}), 400
        
        # Update project status to published
        conn.execute('''
            UPDATE projects SET status = 'published', updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        ''', (project_id,))
        
        conn.commit()
        conn.close()
        
        return jsonify({'message': 'Project published successfully'}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Service categories endpoints
@app.route('/api/categories', methods=['GET'])
def get_categories():
    """Get all service categories."""
    try:
        conn = get_db_connection()
        categories = conn.execute('''
            SELECT id, name, description, icon FROM service_categories
            ORDER BY name
        ''').fetchall()
        conn.close()
        
        categories_list = [dict(category) for category in categories]
        
        return jsonify({'categories': categories_list}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Chat endpoints
@app.route('/api/conversations', methods=['GET'])
@jwt_required()
def get_conversations():
    """Get conversations for the current user."""
    try:
        user_id = get_jwt_identity()
        
        conn = get_db_connection()
        conversations = conn.execute('''
            SELECT c.*, 
                   u1.first_name as client_first_name, u1.last_name as client_last_name,
                   u2.first_name as provider_first_name, u2.last_name as provider_last_name,
                   p.title as project_title
            FROM conversations c
            JOIN users u1 ON c.client_id = u1.id
            JOIN users u2 ON c.provider_id = u2.id
            LEFT JOIN projects p ON c.project_id = p.id
            WHERE c.client_id = ? OR c.provider_id = ?
            ORDER BY c.last_message_at DESC
        ''', (user_id, user_id)).fetchall()
        
        conn.close()
        
        conversations_list = [dict(conv) for conv in conversations]
        
        return jsonify({'conversations': conversations_list}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/conversations/<conversation_id>/messages', methods=['GET'])
@jwt_required()
def get_messages(conversation_id):
    """Get messages for a conversation."""
    try:
        user_id = get_jwt_identity()
        
        conn = get_db_connection()
        
        # Check if user is part of this conversation
        conversation = conn.execute('''
            SELECT id FROM conversations 
            WHERE id = ? AND (client_id = ? OR provider_id = ?)
        ''', (conversation_id, user_id, user_id)).fetchone()
        
        if not conversation:
            conn.close()
            return jsonify({'error': 'Conversation not found'}), 404
        
        # Get messages
        messages = conn.execute('''
            SELECT m.*, u.first_name, u.last_name
            FROM messages m
            JOIN users u ON m.sender_id = u.id
            WHERE m.conversation_id = ?
            ORDER BY m.created_at ASC
        ''', (conversation_id,)).fetchall()
        
        conn.close()
        
        messages_list = [dict(message) for message in messages]
        
        return jsonify({'messages': messages_list}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/conversations/<conversation_id>/messages', methods=['POST'])
@jwt_required()
def send_message(conversation_id):
    """Send a message in a conversation."""
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        
        if not data.get('messageText'):
            return jsonify({'error': 'Message text is required'}), 400
        
        conn = get_db_connection()
        
        # Check if user is part of this conversation
        conversation = conn.execute('''
            SELECT id FROM conversations 
            WHERE id = ? AND (client_id = ? OR provider_id = ?)
        ''', (conversation_id, user_id, user_id)).fetchone()
        
        if not conversation:
            conn.close()
            return jsonify({'error': 'Conversation not found'}), 404
        
        # Create new message
        message_id = str(uuid.uuid4())
        message_type = data.get('messageType', 'text')
        
        conn.execute('''
            INSERT INTO messages (id, conversation_id, sender_id, message_text, message_type)
            VALUES (?, ?, ?, ?, ?)
        ''', (message_id, conversation_id, user_id, data['messageText'], message_type))
        
        # Update conversation last message
        conn.execute('''
            UPDATE conversations 
            SET last_message = ?, last_message_at = CURRENT_TIMESTAMP
            WHERE id = ?
        ''', (data['messageText'], conversation_id))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'message': 'Message sent successfully',
            'messageId': message_id
        }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Health check endpoint
@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    return jsonify({
        'status': 'healthy',
        'message': 'Munjiz Backend API is running',
        'timestamp': datetime.datetime.now().isoformat()
    }), 200

# Initialize database when app starts
if __name__ == '__main__':
    init_database()
    print("🚀 Munjiz Backend API starting...")
    print("📊 Database initialized successfully")
    print("🔗 API endpoints available at: http://localhost:5000/api/")
    print("📋 Health check: http://localhost:5000/api/health")
    
    app.run(host='0.0.0.0', port=5000, debug=True)
