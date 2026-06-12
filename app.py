from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from sqlalchemy import func
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'school-secret-key-2026'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///school.db'
db = SQLAlchemy(app)

login_manager = LoginManager(app)
login_manager.login_view = 'login'

# --- МОДЕЛИ ДАННЫХ ---
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(20), nullable=False) # 'teacher' или 'student'
    grade_level = db.Column(db.String(10)) # Напр: '6А'

class Grade(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    subject = db.Column(db.String(50), nullable=False)
    value = db.Column(db.Integer, nullable=False)

class Homework(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    grade_level = db.Column(db.String(10), nullable=False)
    subject = db.Column(db.String(50), nullable=False)
    content = db.Column(db.Text, nullable=False)
    deadline = db.Column(db.String(20))

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Функция для расчета среднего балла
def get_average_grade(student_id):
    avg = db.session.query(func.avg(Grade.value)).filter(Grade.student_id == student_id).scalar()
    return round(avg, 2) if avg else "—"

# --- МАРШРУТЫ (ROUTES) ---

@app.route('/')
@login_required
def index():
    if current_user.role == 'teacher':
        total_students = User.query.filter_by(role='student').count()
        
        # Считаем данные для ЖИВОГО ГРАФИКА
        all_grades = Grade.query.all()
        stats = {
            '5': len([g for g in all_grades if g.value == 5]),
            '4': len([g for g in all_grades if g.value == 4]),
            '3': len([g for g in all_grades if g.value == 3]),
            '2': len([g for g in all_grades if g.value == 2]),
        }
        return render_template('index.html', total_students=total_students, stats=stats)
    
    # Вид для ученика
    grades = Grade.query.filter_by(student_id=current_user.id).all()
    avg = get_average_grade(current_user.id)
    hws = Homework.query.filter_by(grade_level=current_user.grade_level).all()
    return render_template('index.html', grades=grades, avg=avg, hws=hws)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form.get('username')).first()
        if user and user.password == request.form.get('password'):
            login_user(user)
            return redirect(url_for('index'))
        flash('Неверный логин или пароль')
    return render_template('login.html')

@app.route('/journal', methods=['GET', 'POST'])
@login_required
def journal():
    if current_user.role != 'teacher':
        return redirect('/')
    
    if request.method == 'POST':
        new_grade = Grade(
            student_id=request.form.get('student_id'),
            subject=request.form.get('subject'),
            value=int(request.form.get('value'))
        )
        db.session.add(new_grade)
        db.session.commit()
        flash('Оценка успешно выставлена!')

    students = User.query.filter_by(role='student').all()
    students_data = [{'user': s, 'avg': get_average_grade(s.id)} for s in students]
    return render_template('journal.html', students=students_data)

@app.route('/homework', methods=['GET', 'POST'])
@login_required
def homework_manage():
    if current_user.role != 'teacher':
        return redirect('/')
    
    if request.method == 'POST':
        new_hw = Homework(
            grade_level=request.form.get('grade_level'),
            subject=request.form.get('subject'),
            content=request.form.get('content'),
            deadline=request.form.get('deadline')
        )
        db.session.add(new_hw)
        db.session.commit()
        flash('Задание опубликовано')

    hws = Homework.query.all()
    return render_template('homework.html', hws=hws)

@app.route('/classes')
@login_required
def classes_list():
    if current_user.role != 'teacher':
        return redirect('/')
    all_s = User.query.filter_by(role='student').all()
    classes = {}
    for s in all_s:
        if s.grade_level not in classes:
            classes[s.grade_level] = []
        classes[s.grade_level].append(s)
    return render_template('classes.html', classes=classes)

@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('login'))

# --- ИНИЦИАЛИЗАЦИЯ БАЗЫ ---
def setup_database():
    with app.app_context():
        db.create_all()
        # Создаем учителя, если его нет
        if not User.query.filter_by(username='teacher1').first():
            db.session.add(User(username='teacher1', password='password123', role='teacher'))
            # Создаем тестовых учеников для разных классов (160 человек)
            classes = ['6А', '6Б', '7А', '7Б', '8А', '8Б', '9А', '9Б']
            for c in classes:
                for i in range(1, 21):
                    db.session.add(User(
                        username=f'student_{c}_{i}', 
                        password='123', 
                        role='student', 
                        grade_level=c
                    ))
            db.session.commit()
            print("База данных успешно создана и заполнена!")

setup_database()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)