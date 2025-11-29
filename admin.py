from flask_admin import Admin, AdminIndexView
from flask_admin.contrib.sqla import ModelView
from flask_login import current_user
from wtforms import PasswordField, validators
import secrets
import hashlib

# Models will be passed in during initialization
User = None
Course = None
Enrollment = None


def hash_password(password, salt):
    # Hash password with salt using SHA256
    return hashlib.sha256((password + salt).encode()).hexdigest()


class AdminHomeView(AdminIndexView):
    # Admin home page that requires admin role
    def is_accessible(self):
        return current_user.is_authenticated and current_user.role == "admin" and current_user.role == "admin"


class UserModelView(ModelView):
    # ModelView for managing User accounts with password handling
    column_list = ['id', 'username', 'email', 'role', 'active']
    column_searchable_list = ['username', 'email']
    column_filters = ['role', 'active']
    column_editable_list = ['active', 'role']
    
    form_columns = ['username', 'email', 'password', 'role', 'active']
    form_excluded_columns = ['salt', 'HashedPassword', 'enrollments', 'courses_teaching']
    
    form_extra_fields = {
        'password': PasswordField('Password', description='Required when creating new user. Leave blank when editing to keep current password.')
    }
    
    def create_form(self, obj=None):
        # When creating (obj is None), make password required
        form = super().create_form(obj)
        if obj is None and hasattr(form, 'password'):  # Creating new user
            form.password.validators = [validators.DataRequired(message='Password is required when creating a new user.')]
        return form
    
    def edit_form(self, obj=None):
        # When editing, password is optional
        form = super().edit_form(obj)
        if obj is not None and hasattr(form, 'password'):  # Editing existing user
            form.password.validators = []  # No validators - optional
        return form
    
    def on_model_change(self, form, model, is_created):
        # Handle password hashing when creating or updating users
        if is_created:
            # For new users, password is required
            if not form.password.data:
                raise ValueError('Password is required when creating a new user.')
            model.salt = secrets.token_hex(16)
            model.HashedPassword = hash_password(form.password.data, model.salt)
        elif hasattr(form, 'password') and form.password.data:
            # For existing users, only update password if provided
            model.salt = secrets.token_hex(16)
            model.HashedPassword = hash_password(form.password.data, model.salt)
    
    def on_form_prefill(self, form, id):
        # Clear password field when editing
        if hasattr(form, 'password'):
            form.password.data = ''
    
    def is_accessible(self):
        return current_user.is_authenticated and current_user.role == "admin"


class CourseModelView(ModelView):
    # ModelView for managing Courses
    column_list = ['id', 'name', 'time', 'capacity', 'teacher', 'student_count']
    column_searchable_list = ['name', 'time']
    column_filters = ['capacity', 'teacher']
    column_editable_list = ['name', 'time', 'capacity']
    
    form_columns = ['name', 'time', 'capacity', 'teacher']
    
    # Filter teacher dropdown to only show users with role="teacher"
    form_args = {
        'teacher': {
            'query_factory': lambda: User.query.filter_by(role='teacher')
        }
    }
    
    def _student_count_formatter(view, context, model, name):
        # Format student_count as a readable property
        return model.student_count
    
    def _teacher_formatter(view, context, model, name):
        # Display teacher username instead of <User X>
        return model.teacher.username if model.teacher else 'N/A'
    
    column_formatters = {
        'student_count': _student_count_formatter,
        'teacher': _teacher_formatter
    }
    
    def is_accessible(self):
        return current_user.is_authenticated and current_user.role == "admin"


class EnrollmentModelView(ModelView):
    # ModelView for managing Enrollments
    column_list = ['student', 'course', 'grade']
    column_searchable_list = ['student.username', 'course.name']
    column_filters = ['course', 'grade']
    column_editable_list = ['grade']
    
    form_columns = ['student', 'course', 'grade']
    
    # Filter student dropdown to only show users with role="student"
    form_args = {
        'student': {
            'query_factory': lambda: User.query.filter_by(role='student')
        }
    }
    
    def create_model(self, form):
        # Check if enrollment already exists before creating
        try:
            user_id = form.student.data.id if hasattr(form.student.data, 'id') else form.student.data
            course_id = form.course.data.id if hasattr(form.course.data, 'id') else form.course.data
            grade = form.grade.data
            
            # Check if enrollment already exists
            existing = Enrollment.query.filter_by(
                user_id=user_id,
                course_id=course_id
            ).first()
            
            if existing:
                # Update existing enrollment instead of creating duplicate
                existing.grade = grade
                self.session.commit()
                # Return None to prevent creation, but Flask-Admin expects a model
                # So we'll return the existing one
                return existing
        except Exception as e:
            # If there's an error in our check, fall through to normal creation
            pass
        
        # Normal creation if no duplicate exists
        return super().create_model(form)
    
    def _student_formatter(view, context, model, name):
        # Display student username instead of <User X>
        return model.student.username if model.student else 'N/A'
    
    def _course_formatter(view, context, model, name):
        # Display course name instead of <Course X>
        return model.course.name if model.course else 'N/A'
    
    column_formatters = {
        'student': _student_formatter,
        'course': _course_formatter
    }
    
    def is_accessible(self):
        return current_user.is_authenticated and current_user.role == "admin"


def init_admin(app_instance, db_instance, UserModel, CourseModel, EnrollmentModel):
    # Initialize Flask-Admin with all model views
    global User, Course, Enrollment
    User = UserModel
    Course = CourseModel
    Enrollment = EnrollmentModel
    
    # Create custom admin with dashboard link
    admin = Admin(app_instance, name='Admin Panel', index_view=AdminHomeView(name='Home'))
    
    admin.add_view(UserModelView(User, db_instance.session, name='Users', category='Data'))
    admin.add_view(CourseModelView(Course, db_instance.session, name='Courses', category='Data'))
    admin.add_view(EnrollmentModelView(Enrollment, db_instance.session, name='Enrollments', category='Data'))
    
    return admin

