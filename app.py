from flask import Flask, render_template, jsonify, request, redirect, url_for
from flask_login import LoginManager, login_user, login_required, logout_user, current_user, UserMixin
from flask_sqlalchemy import SQLAlchemy
from dotenv import load_dotenv
import secrets
import hashlib
import json
import os

# Load environment variables from .env file
load_dotenv()

app = Flask(__name__)
# Get SECRET_KEY from environment variable, fallback to a generated one for local dev
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', secrets.token_hex(32))
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///users.db"
db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"


def hash_password(password, salt):
    return hashlib.sha256((password + salt).encode()).hexdigest()


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String, unique=True, nullable=False)
    email = db.Column(db.String, unique=True, nullable=False)
    salt = db.Column(db.String, nullable=False)
    HashedPassword = db.Column(db.String, nullable=False)
    active = db.Column(db.Boolean, default=True)
    role = db.Column(db.String, default="student")

    def __init__(self, username, email, password, role="student"):
        self.username = username
        self.email = email
        self.salt = secrets.token_hex(16)
        self.HashedPassword = hash_password(password, self.salt)
        self.role = role

    @property
    def is_active(self):
        return self.active
    
    def get_id(self):
        return str(self.id)

    def check_password(self, password):
        return self.HashedPassword == hash_password(password, self.salt)
    
    def __repr__(self):
        return f"{self.username} ({self.role})"

class Enrollment(db.Model):
    __tablename__ = "enrollment"

    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('course.id', ondelete='CASCADE'), primary_key=True)
    grade = db.Column(db.Integer, nullable=True)

    student = db.relationship("User", backref=db.backref("enrollments", cascade="all, delete-orphan"))
    course = db.relationship("Course", backref=db.backref("enrollments", cascade="all, delete-orphan"))

    def __init__(self, studentID, courseID, grade=None):
        self.user_id = studentID
        self.course_id = courseID
        self.grade = grade


class Course(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String, unique=True, nullable=False)
    time = db.Column(db.String, nullable=False)
    capacity = db.Column(db.Integer, nullable=False)

    teacher_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    teacher = db.relationship('User', backref=db.backref('courses_teaching', cascade="all, delete-orphan"))

    def __init__(self, name, teacher, meeting_time, capacity=30):
        self.name = name
        self.teacher = teacher
        self.time = meeting_time
        self.capacity = capacity

    @property
    def student_count(self):
        return len(self.enrollments)
    
    @property
    def students(self):
        return [enrollment.student for enrollment in self.enrollments]
    
    def __repr__(self):
        return self.name


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


@app.route("/")
def home():
    if current_user.is_authenticated:
        # Redirect admins to admin panel
        if current_user.role == "admin":
            return redirect(url_for('admin.index'))
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        # Redirect admins to admin panel
        if current_user.role == "admin":
            return redirect(url_for('admin.index'))
        return redirect(url_for('dashboard'))

    if request.method == "POST":
        data = request.get_json()
        user = User.query.filter_by(username=data["username"]).first()

        if user is None or not user.check_password(data["password"]):
            return {"error": "Invalid username or password"}, 401

        login_user(user)
        # Redirect admins directly to admin panel
        if user.role == "admin":
            return redirect(url_for('admin.index'))
        return redirect(url_for('dashboard'))

    return render_template('login.html')


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == "POST":
        data = request.get_json()

        if not data.get("username") or not data.get("email") or not data.get("password"):
            return {"error": "Missing data fields"}, 400
    
        if data.get("role") not in ["student", "teacher"]:
            return {"error": "Must be student or teacher"}, 400

        if User.query.filter_by(username=data["username"]).first():
            return {"error": "username already in use"}, 401
        
        if User.query.filter_by(email=data["email"]).first():
            return {"error": "email already in use"}, 401
        
        new_user = User(
            username=data["username"],
            email=data["email"],
            password=data["password"],
            role=data["role"]
        )

        db.session.add(new_user)
        db.session.commit()

        login_user(new_user)
        # Redirect admins directly to admin panel
        if new_user.role == "admin":
            return redirect(url_for('admin.index'))
        return redirect(url_for('dashboard'))

    return render_template('signup.html')


@app.route("/dashboard")
@login_required
def dashboard():
    # Redirect admins to admin panel
    if current_user.role == "admin":
        return redirect(url_for('admin.index'))
    elif current_user.role == "student":
        return render_template("student_dashboard.html",
                               username=current_user.username,
                               role=current_user.role)
    elif current_user.role == "teacher":
        return render_template("teacher_dashboard.html",
                               username=current_user.username,
                               role=current_user.role)
    else:
        return f"Dashboard for role: {current_user.role}"


@app.route("/courses", methods=["GET"])
@login_required
def GetAllCourses():
    all_courses = Course.query.all()

    course_data = []
    for course in all_courses:
        course_data.append({
            "id": course.id,
            "name": course.name,
            "time": course.time,
            "capacity": course.capacity,
            "teacher": course.teacher.username,
            "student_count": course.student_count
        })

    return jsonify(course_data)


@app.route("/courses/taking", methods=["GET"])
@login_required
def GetCoursesTaking():

    if current_user.role != "student":
        return jsonify({"error": "Must be a student"}), 403

    course_data = []

    for enrollment in current_user.enrollments:
        course = enrollment.course

        course_data.append({
            "id": course.id,
            "name": course.name,
            "time": course.time,
            "capacity": course.capacity,
            "teacher": course.teacher.username,
            "student_count": course.student_count,
            "grade": enrollment.grade
        })

    return jsonify(course_data)


@app.route("/courses/taking/<int:courseID>", methods=["POST"])
@login_required
def AddCourse(courseID):

    if current_user.role != "student":
        return jsonify({"error": "Must be a student"}), 403
    
    course = Course.query.filter_by(id=courseID).first()

    if not course:
        return jsonify({"error": "Course not found"}), 404
    
    if course.capacity == course.student_count:
        return jsonify({"error": "Course is full"}), 403
    
    existing = Enrollment.query.filter_by(user_id=current_user.id, course_id=courseID).first()
    if existing:
        return jsonify({"error": "Already enrolled"}), 400

    newEnrollment = Enrollment(current_user.id, course.id, grade=None)
    db.session.add(newEnrollment)
    db.session.commit()

    return jsonify({"message": f"Enrolled in {course.name} successfully!"})


@app.route("/courses/taking/<int:courseID>", methods=["DELETE"])
@login_required
def RemoveCourse(courseID):
    """Remove a student from a course."""
    if current_user.role != "student":
        return jsonify({"error": "Must be a student"}), 403
    
    course = Course.query.filter_by(id=courseID).first()
    if not course:
        return jsonify({"error": "Course not found"}), 404
    
    enrollment = Enrollment.query.filter_by(user_id=current_user.id, course_id=courseID).first()
    if not enrollment:
        return jsonify({"error": "Not enrolled in this course"}), 404
    
    db.session.delete(enrollment)
    db.session.commit()
    
    return jsonify({"message": f"Dropped {course.name} successfully!"})


@app.route("/courses/teaching", methods=["GET"])
@login_required
def GetCoursesTeaching():

    if current_user.role != "teacher":
        return jsonify({"error": "Must be a teacher"}), 403

    course_data = []

    for course in current_user.courses_teaching:
        course_data.append({
            "id": course.id,
            "name": course.name,
            "time": course.time,
            "capacity": course.capacity,
            "teacher": course.teacher.username,
            "student_count": course.student_count
        })

    return jsonify(course_data)


@app.route("/teacher/course/<int:courseID>")
@login_required
def TeacherCourseDetail(courseID):
    """Display the teacher course detail page."""
    if current_user.role != "teacher":
        return redirect(url_for('dashboard'))
    
    course = Course.query.filter_by(id=courseID).first()
    if not course:
        return "Course not found", 404
    
    if course.teacher != current_user:
        return "You are not the teacher of this course", 403
    
    return render_template("teacher_course_detail.html",
                         username=current_user.username,
                         course=course,
                         role=current_user.role)


@app.route("/courses/teaching/<int:courseID>", methods=["GET"])
@login_required
def GetStudentInfo(courseID):

    specificCourse = Course.query.filter_by(id=courseID).first()

    if not specificCourse:
        return jsonify({"error": "Course not found"}), 404

    if current_user.role != "teacher" or specificCourse.teacher != current_user:
        return jsonify({"error": "Must be the teacher of this course"}), 403

    student_data = []

    for enrollment in specificCourse.enrollments:
        specificStudent = enrollment.student
        student_data.append({
            "id": specificStudent.id,
            "name": specificStudent.username,
            "email": specificStudent.email,
            "grade": enrollment.grade
        })

    return jsonify(student_data)


@app.route("/courses/teaching/<int:courseID>/grade/<int:studentID>", methods=["PUT"])
@login_required
def UpdateStudentGrade(courseID, studentID):

    specificCourse = Course.query.filter_by(id=courseID).first()

    if not specificCourse:
        return jsonify({"error": "Course not found"}), 404

    if current_user.role != "teacher" or specificCourse.teacher != current_user:
        return jsonify({"error": "Must be the teacher of this course"}), 403

    enrollment = Enrollment.query.filter_by(course_id=courseID, user_id=studentID).first()
    if not enrollment:
        return jsonify({"error": "Student is not enrolled in this course"}), 404

    data = request.get_json()
    new_grade = data.get("grade")
    if new_grade is None:
        return jsonify({"error": "Missing grade"}), 400

    try:
        new_grade = int(new_grade)
    except ValueError:
        return jsonify({"error": "Grade must be an integer"}), 400

    enrollment.grade = new_grade
    db.session.commit()

    return jsonify({"message": f"Updated grade for {enrollment.student.username} to {new_grade}"})


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))


try:
    import admin
    admin.init_admin(app, db, User, Course, Enrollment)
except:
    pass


def load_courses_from_json(filename='course_data.json'):
    """Load courses and enrollments from JSON file and add them to the database."""
    if not os.path.exists(filename):
        print(f"Warning: {filename} not found. Skipping course data loading.")
        return
    
    with open(filename, 'r') as f:
        data = json.load(f)
    
    for course_data in data:
        # Find or create teacher
        teacher = User.query.filter_by(username=course_data['teacher_name']).first()
        if not teacher:
            teacher = User(
                username=course_data['teacher_name'],
                email=f"{course_data['teacher_name'].lower().replace(' ', '.')}@university.edu",
                password="defaultpassword",
                role="teacher"
            )
            db.session.add(teacher)
            db.session.flush()
        
        # Check if course already exists
        existing_course = Course.query.filter_by(name=course_data['course_name']).first()
        if existing_course:
            print(f"Course {course_data['course_name']} already exists. Skipping.")
            continue
        
        # Create course
        course = Course(
            name=course_data['course_name'],
            teacher=teacher,
            meeting_time=course_data['time'],
            capacity=course_data['capacity']
        )
        db.session.add(course)
        db.session.flush()
        
        # Create students and enrollments
        for student_data in course_data.get('students', []):
            # Find or create student
            student = User.query.filter_by(username=student_data['name']).first()
            if not student:
                student = User(
                    username=student_data['name'],
                    email=f"{student_data['name'].lower().replace(' ', '.')}@university.edu",
                    password="defaultpassword",
                    role="student"
                )
                db.session.add(student)
                db.session.flush()
            
            # Create enrollment
            enrollment = Enrollment(
                studentID=student.id,
                courseID=course.id,
                grade=student_data.get('grade')
            )
            db.session.add(enrollment)
    
    db.session.commit()
    print(f"Loaded {len(data)} courses from {filename}")


if __name__ == '__main__':
    with app.app_context():
        db.create_all()

        if not User.query.filter_by(username="alice").first():
            user = User(username="alice", email="fakeEmail@gmail.com", password="password123")
            db.session.add(user)
            db.session.commit()
        
        # Create default admin account
        if not User.query.filter_by(username="admin").first():
            admin_user = User(username="admin", email="admin@university.edu", password="admin", role="admin")
            db.session.add(admin_user)
            db.session.commit()
        
        # Load courses from JSON file
        load_courses_from_json()

    app.run()
