"""
Online Quiz Management System
A Flask-based quiz application with user authentication and admin panel.
"""

from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
import os

# Initialize Flask application
app = Flask(__name__)
app.secret_key = 'your_secret_key_here'  # Change this for production

# Database configuration
DATABASE = 'database.db'


def get_db_connection():
    """Create a database connection and return it."""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row  # Allow accessing columns by name
    return conn


def init_database():
    """Initialize the database with tables and sample data."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Create users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            is_admin INTEGER DEFAULT 0
        )
    ''')
    
    # Create questions table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT NOT NULL,
            option1 TEXT NOT NULL,
            option2 TEXT NOT NULL,
            option3 TEXT NOT NULL,
            option4 TEXT NOT NULL,
            answer INTEGER NOT NULL
        )
    ''')
    
    # Create results table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            score INTEGER NOT NULL,
            total INTEGER NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    # Check if admin user exists, if not create one
    cursor.execute('SELECT * FROM users WHERE username = ?', ('admin',))
    admin = cursor.fetchone()
    if not admin:
        # Create admin user with hashed password
        hashed_password = generate_password_hash('admin123')
        cursor.execute(
            'INSERT INTO users (username, password, is_admin) VALUES (?, ?, ?)',
            ('admin', hashed_password, 1)
        )
        print("Admin user created: username='admin', password='admin123'")
    
    # Check if questions exist, if not add sample questions
    cursor.execute('SELECT COUNT(*) FROM questions')
    count = cursor.fetchone()[0]
    if count == 0:
        sample_questions = [
            {
                'question': 'What is the capital of France?',
                'option1': 'London',
                'option2': 'Berlin',
                'option3': 'Paris',
                'option4': 'Madrid',
                'answer': 3
            },
            {
                'question': 'Which programming language is known as the "language of the web"?',
                'option1': 'Python',
                'option2': 'JavaScript',
                'option3': 'Java',
                'option4': 'C++',
                'answer': 2
            },
            {
                'question': 'What does HTML stand for?',
                'option1': 'Hyper Text Markup Language',
                'option2': 'High Tech Modern Language',
                'option3': 'Hyper Transfer Markup Language',
                'option4': 'Home Tool Markup Language',
                'answer': 1
            },
            {
                'question': 'Which company developed the Python programming language?',
                'option1': 'Microsoft',
                'option2': 'Google',
                'option3': 'Python Software Foundation',
                'option4': 'Oracle',
                'answer': 3
            },
            {
                'question': 'What is the result of 2 + "2" in Python?',
                'option1': '4',
                'option2': '22',
                'option3': 'Error',
                'option4': 'None',
                'answer': 2
            }
        ]
        
        for q in sample_questions:
            cursor.execute('''
                INSERT INTO questions (question, option1, option2, option3, option4, answer)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (q['question'], q['option1'], q['option2'], q['option3'], q['option4'], q['answer']))
        
        print(f"{len(sample_questions)} sample questions added to the database.")
    
    conn.commit()
    conn.close()


def is_logged_in():
    """Check if user is logged in."""
    return 'user_id' in session


def is_admin():
    """Check if current user is admin."""
    return is_logged_in() and session.get('is_admin', 0) == 1


# ==================== ROUTES ====================

@app.route('/')
def index():
    """Home page route."""
    return render_template('index.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    """User registration route."""
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        
        # Validate password match
        if password != confirm_password:
            flash('Passwords do not match!', 'danger')
            return redirect(url_for('register'))
        
        # Check if username already exists
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM users WHERE username = ?', (username,))
        existing_user = cursor.fetchone()
        
        if existing_user:
            flash('Username already exists!', 'danger')
            conn.close()
            return redirect(url_for('register'))
        
        # Hash password and create user
        hashed_password = generate_password_hash(password)
        cursor.execute(
            'INSERT INTO users (username, password) VALUES (?, ?)',
            (username, hashed_password)
        )
        conn.commit()
        conn.close()
        
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login route."""
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM users WHERE username = ?', (username,))
        user = cursor.fetchone()
        conn.close()
        
        # Check if user exists and password matches
        if user and check_password_hash(user['password'], password):
            # Set session variables
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['is_admin'] = user['is_admin']
            
            flash(f'Welcome back, {user["username"]}!', 'success')
            
            # Redirect admin to admin panel, others to quiz
            if user['is_admin'] == 1:
                return redirect(url_for('admin'))
            else:
                return redirect(url_for('quiz'))
        else:
            flash('Invalid username or password!', 'danger')
    
    return render_template('login.html')


@app.route('/logout')
def logout():
    """User logout route."""
    # Clear session data
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))


@app.route('/quiz')
def quiz():
    """Quiz page route - shows all questions."""
    if not is_logged_in():
        flash('Please login to take the quiz!', 'warning')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    questions = conn.execute('SELECT * FROM questions').fetchall()
    conn.close()
    
    return render_template('quiz.html', questions=questions)


@app.route('/submit_quiz', methods=['POST'])
def submit_quiz():
    """Process quiz submission and calculate score."""
    if not is_logged_in():
        flash('Please login to submit the quiz!', 'warning')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    questions = conn.execute('SELECT * FROM questions').fetchall()
    
    score = 0
    total = len(questions)
    
    # Calculate score by comparing user answers with correct answers
    for question in questions:
        question_id = str(question['id'])
        user_answer = request.form.get(question_id)
        
        if user_answer and int(user_answer) == question['answer']:
            score += 1
    
    # Save result to database
    conn.execute(
        'INSERT INTO results (user_id, score, total) VALUES (?, ?, ?)',
        (session['user_id'], score, total)
    )
    conn.commit()
    conn.close()
    
    # Calculate percentage
    percentage = (score / total) * 100 if total > 0 else 0
    
    return render_template('result.html', score=score, total=total, percentage=percentage)


@app.route('/admin')
def admin():
    """Admin panel route."""
    if not is_admin():
        flash('Access denied! Admin privileges required.', 'danger')
        return redirect(url_for('index'))
    
    conn = get_db_connection()
    questions = conn.execute('SELECT * FROM questions').fetchall()
    results = conn.execute('''
        SELECT r.*, u.username 
        FROM results r 
        JOIN users u ON r.user_id = u.id 
        ORDER BY r.id DESC
    ''').fetchall()
    conn.close()
    
    return render_template('admin.html', questions=questions, results=results)


@app.route('/add_question', methods=['POST'])
def add_question():
    """Add new question (admin only)."""
    if not is_admin():
        flash('Access denied!', 'danger')
        return redirect(url_for('index'))
    
    question = request.form['question']
    option1 = request.form['option1']
    option2 = request.form['option2']
    option3 = request.form['option3']
    option4 = request.form['option4']
    answer = int(request.form['answer'])
    
    conn = get_db_connection()
    conn.execute('''
        INSERT INTO questions (question, option1, option2, option3, option4, answer)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (question, option1, option2, option3, option4, answer))
    conn.commit()
    conn.close()
    
    flash('Question added successfully!', 'success')
    return redirect(url_for('admin'))


@app.route('/edit_question/<int:id>', methods=['GET', 'POST'])
def edit_question(id):
    """Edit existing question (admin only)."""
    if not is_admin():
        flash('Access denied!', 'danger')
        return redirect(url_for('index'))
    
    conn = get_db_connection()
    
    if request.method == 'POST':
        question = request.form['question']
        option1 = request.form['option1']
        option2 = request.form['option2']
        option3 = request.form['option3']
        option4 = request.form['option4']
        answer = int(request.form['answer'])
        
        conn.execute('''
            UPDATE questions 
            SET question = ?, option1 = ?, option2 = ?, option3 = ?, option4 = ?, answer = ?
            WHERE id = ?
        ''', (question, option1, option2, option3, option4, answer, id))
        conn.commit()
        conn.close()
        
        flash('Question updated successfully!', 'success')
        return redirect(url_for('admin'))
    
    # GET request - show edit form
    question = conn.execute('SELECT * FROM questions WHERE id = ?', (id,)).fetchone()
    conn.close()
    
    if question is None:
        flash('Question not found!', 'danger')
        return redirect(url_for('admin'))
    
    return render_template('edit_question.html', question=question)


@app.route('/delete_question/<int:id>')
def delete_question(id):
    """Delete question (admin only)."""
    if not is_admin():
        flash('Access denied!', 'danger')
        return redirect(url_for('index'))
    
    conn = get_db_connection()
    conn.execute('DELETE FROM questions WHERE id = ?', (id,))
    conn.commit()
    conn.close()
    
    flash('Question deleted successfully!', 'success')
    return redirect(url_for('admin'))


# ==================== MAIN ====================

if __name__ == '__main__':
    # Initialize database on first run
    if not os.path.exists(DATABASE):
        print("Initializing database...")
    
    init_database()
    
    # Run the Flask application
    print("\n" + "="*50)
    print("Online Quiz Management System")
    print("="*50)
    print("Server running at: http://127.0.0.1:5000")
    print("\nDefault Admin Credentials:")
    print("  Username: admin")
    print("  Password: admin123")
    print("="*50 + "\n")
    
    app.run(debug=True)