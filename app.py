from flask import Flask, render_template, redirect, url_for, request, flash, session, send_file,jsonify, make_response
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from reportlab.lib.pagesizes import letter
from collections import Counter
from captcha.image import ImageCaptcha
import random , os , csv, io, string

# Initialize Flask app
app = Flask(__name__)
app.secret_key = 'your_secret_key_here'

# Configure database
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# File upload configs
app.config['UPLOAD_FOLDER_NOTES'] = 'static/uploads/notes'
app.config['UPLOAD_FOLDER_PREVIEWS'] = 'static/uploads/previews'
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # Max 16MB file size

# Create folders if not exist
os.makedirs(app.config['UPLOAD_FOLDER_NOTES'], exist_ok=True)
os.makedirs(app.config['UPLOAD_FOLDER_PREVIEWS'], exist_ok=True)

# Initialize DB and login manager
db = SQLAlchemy(app)

# Initialize LoginManager
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'  # This can be adjusted based on the login route for users

@login_manager.user_loader
def load_user(user_id):
    try:
        role, id = user_id.split("-")
        id = int(id)
        if role == "admin":
            return db.session.get(Admin, id)
        elif role == "staff":
            return Staff.query.get(id)
        elif role == "student":
            return Student.query.get(id)
    except Exception as e:
        print("Failed to load user:", e)
    return None

# Admin Model
class Admin(db.Model, UserMixin):
    __tablename__ = 'admin'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def get_id(self):
        return f"admin-{self.id}"


# Staff Model
class Staff(db.Model, UserMixin):
    __tablename__ = 'staff'
    id = db.Column(db.Integer, primary_key=True)
    staff_id = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    department = db.Column(db.String(100), nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def get_id(self):
        return f"staff-{self.id}"


# Student Model
class Student(db.Model, UserMixin):
    __tablename__ = 'students'
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(150), unique=True, nullable=False)
    student_name = db.Column(db.String(150), nullable=False)  # NEW
    dob = db.Column(db.String(20), nullable=False)   
    password_hash = db.Column(db.String(256), nullable=False)
    department = db.Column(db.String(100), nullable=False)
    class_name = db.Column(db.String(100), nullable=False)
    semester = db.Column(db.Integer, nullable=False)
    year = db.Column(db.Integer, nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def get_id(self):
        return f"student-{self.id}"


class Note(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(100), nullable=False)  # Name of the note file
    thumbnail = db.Column(db.String(200))  # Path to preview image
    filepath = db.Column(db.String(200), nullable=False)  # Full file path or relative path to download
    uploaded_by = db.Column(db.String(100), nullable=False)  # Staff user ID or name
    uploaded_at = db.Column(db.String(30), nullable = False)  # Timestamp
    department = db.Column(db.String(50), nullable=False)
    year = db.Column(db.String(10), nullable=False)
    semester = db.Column(db.String(20), nullable=False)
    subject_name = db.Column(db.String(100), nullable=False)



class Subject(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)  # e.g., Digital Signal Processing
    code = db.Column(db.String(50), nullable=False)  # e.g., ECE504
    department = db.Column(db.String(100), nullable=False)  # e.g., ECE
    year = db.Column(db.Integer, nullable=False)  # e.g., 3
    semester = db.Column(db.Integer, nullable=False)  # e.g., 5

    __table_args__ = (db.UniqueConstraint('code', 'department', name='uix_code_department'),)

    def __repr__(self):
        return f"<Subject {self.name} ({self.code})>"


class Exam(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    exam_name = db.Column(db.String(100), nullable=False)
    year = db.Column(db.Integer, nullable=False)
    scheduled = db.Column(db.Boolean, default=False)
    results_published = db.Column(db.Boolean, default=False)
    max_subjects = db.Column(db.Integer, nullable=False)  

    def __repr__(self):
        return f"<Exam {self.exam_name} ({self.year})>"



# Halls Table
class Hall(db.Model):
    __tablename__ = 'halls'
    id = db.Column(db.Integer, primary_key=True)
    hall_name = db.Column(db.String(150), unique=True, nullable=False)
    seat_type = db.Column(db.Enum('desk', 'bench', name='seat_type_enum'), nullable=False)
    rows = db.Column(db.Integer, nullable=False)
    columns = db.Column(db.Integer, nullable=False)
    capacity = db.Column(db.Integer, nullable=False) 

class Seats(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    seat_id = db.Column(db.String(10), nullable = False)
    hall_id = db.Column(db.Integer, db.ForeignKey('halls.id'), nullable=False)  # Reference to Hall
    column = db.Column(db.Integer, nullable=False)  # Seat column
    row = db.Column(db.Integer, nullable=False)  # Seat row
    desk = db.Column(db.Integer, nullable=True)  # True if desk, False if bench
    bench_id = db.Column(db.Integer, nullable=True)  # True if bench, False if desk
    left_corner = db.Column(db.Boolean, nullable=True)  # Corner seat, nullable
    middle = db.Column(db.Boolean, nullable=True)  # Middle seat, nullable
    right_corner = db.Column(db.Boolean, nullable=True)  # Corner seat, nullable

    hall = db.relationship('Hall', backref='seats')  # Reference to the Hall model

    def __repr__(self):
        return f"<Seat {self.id} - Hall {self.hall_id} - Row {self.row} Column {self.column}>"


class Slot(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    slot_id = db.Column(db.String(50), unique=True, nullable=False)  # example: "Slot 1"
    exams = db.Column(db.Text, nullable=False)  # store exams as comma-separated names or IDs
    dates = db.Column(db.String(100), nullable=False)  # single or multiple dates
    session = db.Column(db.String(2), nullable=False)  # "FN" or "AN"
    students_count = db.Column(db.Integer, nullable=False)
    schedule_allocation_status = db.Column(db.Boolean, default=False)

class Allocation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    slot_id = db.Column(db.Integer, db.ForeignKey('slot.id'), nullable=False)
    student_id = db.Column(db.Integer, nullable=False)
    subject_codes = db.Column(db.Text, nullable=False) 
    year = db.Column(db.String(10), nullable=False)
    department = db.Column(db.String(100), nullable=False)
    hall_id = db.Column(db.Integer, nullable=True)
    seat_id = db.Column(db.String(20), nullable=True)

    slot_ref = db.relationship('Slot', backref='allocations')

class Allocated(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(50), nullable=False)
    student_name = db.Column(db.String(100), nullable=False)
    year = db.Column(db.String(10), nullable=False)
    department = db.Column(db.String(100), nullable=False)
    hall_id = db.Column(db.Integer, nullable=False)
    seat_id = db.Column(db.String(10), nullable=False)
    slot_id = db.Column(db.Integer, nullable=False)
    row = db.Column(db.Integer, nullable=True)
    column = db.Column(db.Integer, nullable=True)
    bench_id = db.Column(db.String(10), nullable=True)



class Mark(db.Model):
    __tablename__ = 'marks'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(50), nullable=False)
    student_name = db.Column(db.String(100), nullable=False)
    subject_code = db.Column(db.String(20), nullable=False)
    subject_name = db.Column(db.String(100), nullable=False)
    exam_name = db.Column(db.String(50), nullable = False)
    department = db.Column(db.String(50), nullable=False)
    year = db.Column(db.Integer, nullable=False)
    semester = db.Column(db.Integer, nullable=False)
    marks_obtained = db.Column(db.Integer, nullable=True)
    updated_by = db.Column(db.String(100), nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_published = db.Column(db.Boolean, default=False)

    def __repr__(self):
        return f"<Mark {self.student_id} - {self.subject_code}>"


@app.route('/get_subjects/<department>/<year>/<semester>')
def get_subjects(department, year, semester):
    subjects = Subject.query.filter_by(
        department=department,
        year=year,
        semester=semester
    ).all()

    subject_list = [
        {
            "id": subject.id,
            "name": subject.name,
            "code": subject.code
        }
        for subject in subjects
    ]

    return jsonify(subject_list)

# GET: Return exams for selected year
@app.route('/get_exams/<int:year>')
def get_exams(year):
    exams = Exam.query.filter_by(year=year).all()
    exam_list = [{'id': e.id, 'name': e.exam_name} for e in exams]
    return jsonify(exam_list)

@app.route('/get_classes/<department>/<int:year>/<int:semester>')
def get_classes(department, year, semester):
    classes = db.session.query(Student.class_name)\
        .filter_by(department=department, year=year, semester=semester)\
        .distinct().all()
    
    # Flatten the result into a simple list
    class_list = [cls[0] for cls in classes]
    
    return jsonify(class_list)

@app.route('/captcha_image')
def captcha_image():
    captcha_text = ''.join(random.choices(string.ascii_uppercase + string.digits, k=5))
    session['captcha'] = captcha_text

    image = ImageCaptcha(width=200, height=60)
    data = image.generate(captcha_text)

    return send_file(data, mimetype='image/png')

@app.route('/toggle_result/<int:exam_id>', methods=['POST'])
def toggle_result(exam_id):
    exam = Exam.query.get_or_404(exam_id)

    # Toggle exam publish state
    exam.results_published = not exam.results_published

    # ✅ Sync all related Mark records
    Mark.query.filter_by(exam_name=exam.exam_name).update({'is_published': exam.results_published})

    # Commit changes
    db.session.commit()

    return redirect(url_for('admin_exams'))



@app.route('/')
def index():
    return render_template('index.html')

@app.route('/admin_login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        admin = Admin.query.filter_by(username=username).first()
        if admin and admin.check_password(password):
            login_user(admin)
            return redirect(url_for('admin_dashboard'))  # This will redirect to admin dashboard
        flash('Incorrect credentials', 'danger')
        return redirect(url_for('admin_login'))  # This will redirect to the admin login page on failure
    return render_template('admin_login.html')

@app.route('/admin_dashboard', methods=['GET'])
@login_required
def admin_dashboard():
    if not isinstance(current_user, Admin):
        return redirect(url_for('admin_login'))

    # Get filter parameters from request
    selected_staff_department = request.args.get('staff_department')
    selected_student_department = request.args.get('student_department')
    selected_semester = request.args.get('semester')
    selected_year = request.args.get('year')
    selected_class = request.args.get('class_name')

    # Distinct filter values
    staff_departments = [row[0] for row in db.session.query(Staff.department).distinct().all()]
    student_departments = [row[0] for row in db.session.query(Student.department).distinct().all()]
    semesters = [row[0] for row in db.session.query(Student.semester).distinct().all()]
    years = [row[0] for row in db.session.query(Student.year).distinct().all()]
    classes = [row[0] for row in db.session.query(Student.class_name).distinct().all()]

    # Filter staff
    staff_query = Staff.query
    if selected_staff_department:
        staff_query = staff_query.filter_by(department=selected_staff_department)
    staff_list = staff_query.all()

    # Filter students
    student_query = Student.query
    if selected_student_department:
        student_query = student_query.filter_by(department=selected_student_department)
    if selected_semester:
        student_query = student_query.filter_by(semester=selected_semester)
    if selected_year:
        student_query = student_query.filter_by(year=selected_year)
    if selected_class:
        student_query = student_query.filter_by(class_name=selected_class)
    student_list = student_query.all()

    # Fetch counts for the dashboard cards
    total_halls = db.session.query(Hall).count()  # Assuming you have a 'Hall' model
    total_students = db.session.query(Student).count()
    total_exams = db.session.query(Exam).count()
    total_staff = db.session.query(Staff).count()

    return render_template('admin_dashboard.html',
                           staff_list=staff_list,
                           student_list=student_list,
                           staff_departments=staff_departments,
                           student_departments=student_departments,
                           semesters=semesters,
                           years=years,
                           classes=classes,
                           selected_staff_department=selected_staff_department,
                           selected_student_department=selected_student_department,
                           selected_semester=selected_semester,
                           selected_year=selected_year,
                           selected_class=selected_class,
                           staff_to_delete=None,
                           student_to_delete=None,
                           search_performed=False,
                           total_halls=total_halls,
                           total_students=total_students,
                           total_exams=total_exams,
                           total_staff=total_staff)


@app.route("/admin/students")
@login_required
def admin_students():
    selected_student_department = request.args.get('student_department')
    selected_semester = request.args.get('semester')
    selected_year = request.args.get('year')
    selected_class = request.args.get('class_name')

    # Distinct values for filters
    student_departments = [row[0] for row in db.session.query(Student.department).distinct().all()]
    semesters = [row[0] for row in db.session.query(Student.semester).distinct().all()]
    years = [row[0] for row in db.session.query(Student.year).distinct().all()]
    classes = [row[0] for row in db.session.query(Student.class_name).distinct().all()]

    # Query with filters
    student_query = Student.query
    if selected_student_department:
        student_query = student_query.filter_by(department=selected_student_department)
    if selected_semester:
        student_query = student_query.filter_by(semester=selected_semester)
    if selected_year:
        student_query = student_query.filter_by(year=selected_year)
    if selected_class:
        student_query = student_query.filter_by(class_name=selected_class)

    student_list = student_query.all()

    return render_template("admin_student.html",
                           student_list=student_list,
                           student_departments=student_departments,
                           semesters=semesters,
                           years=years,
                           classes=classes,
                           selected_student_department=selected_student_department,
                           selected_semester=selected_semester,
                           selected_year=selected_year,
                           selected_class=selected_class)


@app.route("/admin/staffs")
@login_required
def admin_staffs():
    selected_staff_department = request.args.get("staff_department")

    staff_departments = [row[0] for row in db.session.query(Staff.department).distinct().all()]

    staff_query = Staff.query
    if selected_staff_department:
        staff_query = staff_query.filter_by(department=selected_staff_department)
    staff_list = staff_query.all()

    return render_template("admin_staff.html",
                           staff_list=staff_list,
                           staff_departments=staff_departments,
                           selected_staff_department=selected_staff_department)


# Add Staff
@app.route('/add_staff', methods=['POST'])
def add_staff():
    staff_id = request.form['staff_id']
    password = request.form['staff_password']
    department = request.form['department']

    # Check if staff already exists
    existing_staff = Staff.query.filter_by(staff_id=staff_id).first()
    if existing_staff:
        flash('Staff ID already exists!', 'danger')
        return redirect(url_for('admin_staffs'))

    # Hash password and add new staff
    hashed_pw = generate_password_hash(password)
    new_staff = Staff(staff_id=staff_id, password_hash=hashed_pw, department=department)

    db.session.add(new_staff)
    db.session.commit()
    flash('New staff added successfully!', 'success')
    return redirect(url_for('admin_staffs'))

@app.route('/admin/search_staff', methods=['POST'])
@login_required
def search_staff():
    if not isinstance(current_user, Admin):
        return redirect(url_for('admin_login'))

    search_id = request.form.get('search_staff_id')
    staff = Staff.query.filter_by(staff_id=search_id).first()
    student_list = Student.query.all()
    staff_list = Staff.query.all()

    return render_template('admin_staff.html',
                           staff_to_delete=staff,
                           search_performed=True,
                           staff_list=staff_list,
                           student_list=student_list)


# Delete Staff
@app.route('/admin/delete_staff/<int:id>', methods=['POST'])
@login_required
def delete_staff(id):
    if not isinstance(current_user, Admin):
        return redirect(url_for('admin_login'))

    staff = Staff.query.get(id)
    if staff:
        db.session.delete(staff)
        db.session.commit()
        flash('Staff deleted successfully!', 'success')
    else:
        flash('Staff member not found.', 'danger')

    return redirect(url_for('admin_staffs'))

@app.route('/add_student', methods=['POST'])
def add_student():
    if not isinstance(current_user, Admin):
        return redirect(url_for('admin_login'))

    student_id = request.form['student_id']
    student_name = request.form['student_name']
    dob_converted = request.form['dob']
    student_password = request.form['student_password']
    department = request.form['department']
    class_name = request.form['class_name']
    semester = request.form['semester']
    year = request.form['year']

    dob = datetime.strptime(dob_converted, "%Y-%m-%d").strftime("%d-%m-%Y")

    student = Student(
        student_id=student_id,
        student_name=student_name,
        dob=dob,
        department=department,
        class_name=class_name,
        semester=semester,
        year=year
    )
    student.set_password(student_password)

    db.session.add(student)
    db.session.commit()

    flash("New student added successfully!", "success")
    return redirect(url_for('admin_students'))



@app.route('/admin/students/bulk_add_students', methods=['POST'])
@login_required
def bulk_add_students():
    csv_file = request.files.get('csv_file')

    if not csv_file:
        flash('No file uploaded.', 'danger')
        return redirect(url_for('admin_students'))


    stream = io.StringIO(csv_file.read().decode("utf-8"))
    csv_reader = csv.DictReader(stream) 
    added_count = 0
    for row in csv_reader:
        #print("Processing student:", row)
        student = Student(
            student_id=row['student_id'].strip(),
            student_name=row['student_name'].strip(),
            department=row['department'].strip(),
            class_name=row['class_name'].strip(),
            year=int(row['year']),
            semester=int(row['semester']),
            dob=row.get('dob', '').strip()
                
        )
        student.set_password(row['password'].strip())
        db.session.add(student)
        added_count += 1
        #print("CSV Columns:", row.keys())

    db.session.commit()
    flash(f'Successfully added {added_count} students.', 'success')

    return redirect(url_for('admin_students'))

@app.route('/admin/search_student', methods=['POST'])
@login_required
def search_student():
    if not isinstance(current_user, Admin):
        return redirect(url_for('admin_login'))

    search_id = request.form.get('search_student_id')
    student = Student.query.filter_by(student_id=search_id).first()
    student_list = Student.query.all()
    staff_list = Staff.query.all()  # You'll also need to include this so the full dashboard works

    return render_template('admin_student.html',
                           staff_list=staff_list,
                           student_list=student_list,
                           student_to_delete=student,
                           search_performed=True)


# Delete Student
@app.route('/admin/delete_student/<int:student_id>', methods=['POST'])
@login_required
def delete_student(student_id):
    if not isinstance(current_user, Admin):
        return redirect(url_for('admin_login'))

    student = Student.query.get_or_404(student_id)
    try:
        db.session.delete(student)
        db.session.commit()
        flash('Student deleted successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Something went wrong while deleting the student.', 'danger')
    
    return redirect(url_for('admin_students'))

@app.route("/admin/exams")
@login_required
def admin_exams():
    if not isinstance(current_user, Admin):
        return redirect(url_for('admin_login'))

    selected_year = request.args.get("year")
    
    years = [row[0] for row in db.session.query(Exam.year).distinct().all()]
    exam_query = Exam.query
    if selected_year:
        exam_query = exam_query.filter_by(year=selected_year)
    exams = exam_query.order_by(Exam.exam_name).all()

    return render_template("admin_exam.html",
                           exams=exams,
                           years=years,
                           selected_year=selected_year)


@app.route('/admin/add_exam', methods=['POST'])
@login_required
def add_exam():
    if not isinstance(current_user, Admin):
        return redirect(url_for('admin_login'))

    exam_name = request.form['exam_name']
    year = request.form['year']
    scheduled = True if request.form.get('scheduled') == 'on' else False
    results_published = True if request.form.get('results_published') == 'on' else False

    # Query to get the maximum number of subjects per department and semester for the given year
    max_subjects_per_department = db.session.query(
        Subject.department,
        Subject.semester,
        func.count(Subject.id).label('subject_count')
    ).filter(Subject.year == year).group_by(
        Subject.department,
        Subject.semester
    ).all()

    # Find the maximum subject count across all departments and semesters for the given year
    max_subject_count = 0
    for department, semester, subject_count in max_subjects_per_department:
        if subject_count > max_subject_count:
            max_subject_count = subject_count

    # Create a new exam entry with the calculated total_subjects value
    new_exam = Exam(exam_name=exam_name,
                    year=year,
                    scheduled=scheduled,
                    results_published=results_published,
                    max_subjects=max_subject_count)

    db.session.add(new_exam)
    db.session.commit()
    flash('New exam added successfully!', 'success')
    return redirect(url_for('admin_exams'))


@app.route('/admin/delete_exam', methods=['POST'])
@login_required
def delete_exam():
    if not isinstance(current_user, Admin):
        return redirect(url_for('admin_login'))

    exam_name = request.form['exam_name'].strip()

    exam = Exam.query.filter_by(exam_name=exam_name).first()
    if exam:
        db.session.delete(exam)
        db.session.commit()
        flash(f'Exam "{exam_name}" deleted successfully!', 'success')
    else:
        flash(f'No exam found with name "{exam_name}".', 'warning')

    return redirect(url_for('admin_exams'))


@app.route("/admin/slot/add", methods=["POST"])
@login_required
def add_slot():
    if not isinstance(current_user, Admin):
        return redirect(url_for('admin_login'))

    slot_id = request.form.get('slot_id')
    selected_exams = request.form.getlist('exams')
    dates = request.form.get('dates')
    session = request.form.get('session')

    # Fetch max_subjects for selected exams
    max_subjects_values = []
    for exam_id in selected_exams:
        exam = Exam.query.get(int(exam_id))
        if exam:
            max_subjects_values.append(exam.max_subjects)

    required_dates = max(max_subjects_values) if max_subjects_values else 0

    selected_dates = [date.strip() for date in dates.split(',')]

    # Validation for dates
    if len(selected_dates) < required_dates:
        flash(f"Please select at least {required_dates} dates.", "error")
        return redirect(url_for("view_slots"))
    if len(selected_dates) > required_dates:
        flash(f"Please select at most {required_dates} dates.", "error")
        return redirect(url_for("view_slots"))

    # Check for conflicts
    conflicting_slot = Slot.query.filter(
        Slot.dates.like(f"%{selected_dates[0]}%")
    ).filter(
        Slot.session == session
    ).first()

    if conflicting_slot:
        flash(f"Cannot add slot with session {session} for the same dates. Please select different dates for the session.", "error")
        return redirect(url_for("view_slots"))

    exams_string = ",".join(selected_exams)

    # 🛠 NEW LOGIC: Calculate students count
    students_query = Student.query.filter(
        Student.year.in_([Exam.query.get(int(exam_id)).year for exam_id in selected_exams if Exam.query.get(int(exam_id))])
    )

    students_count = students_query.count()

    new_slot = Slot(
        slot_id=slot_id,
        exams=exams_string,
        dates=dates,
        session=session,
        students_count=students_count,  # <--- correctly set now!
        schedule_allocation_status=False
    )

    db.session.add(new_slot)

    # Mark selected exams as scheduled
    for exam_id in selected_exams:
        exam = Exam.query.get(int(exam_id))
        if exam:
            exam.scheduled = True

    db.session.commit()
    flash("Slot added successfully and exams marked as scheduled!", "success")

    return redirect(url_for('view_slots'))


@app.route("/admin/slots")
@login_required
def view_slots():
    if not isinstance(current_user, Admin):
        return redirect(url_for('admin_login'))

    slots = Slot.query.order_by(Slot.slot_id).all()
    available_exams = Exam.query.filter_by(scheduled=False).all()  # ✅ keep unscheduled exams safe

    # Expand exam IDs to exam names
    slot_data = []
    for slot in slots:
        exam_ids = [eid.strip() for eid in slot.exams.split(",") if eid.strip()]
        slot_exams = Exam.query.filter(Exam.id.in_(exam_ids)).all()  # ✅ use another name
        exam_names = [exam.exam_name for exam in slot_exams]
        slot_data.append({
            "id": slot.id,
            "slot_id": slot.slot_id,
            "exams": ", ".join(exam_names),
            "dates": slot.dates,
            "session": slot.session,
            "students_count": slot.students_count,
            "schedule_allocation_status": slot.schedule_allocation_status
        })

    return render_template("admin_slot.html", slots=slot_data, exams=available_exams)

@app.route("/admin/slot/delete/<int:slot_id>", methods=["POST"])
@login_required
def delete_slot(slot_id):
    if not isinstance(current_user, Admin):
        return redirect(url_for('admin_login'))

    slot = Slot.query.get_or_404(slot_id)

    # 🛠 Reset 'scheduled' for exams associated with this slot
    exam_ids = slot.exams.split(",")  # Stored as comma-separated IDs
    for exam_id in exam_ids:
        exam = Exam.query.get(int(exam_id))
        if exam:
            exam.scheduled = False

    Allocation.query.filter_by(slot_id=slot.id).delete()

    db.session.delete(slot)
    db.session.commit()

    flash("Slot and its allocations deleted!", "warning")
    return redirect(url_for("view_slots"))


@app.route('/allocate_slot/<int:slot_id>', methods=['POST'])
def allocate_slot(slot_id):
    try:
        # Step 1: Get Slot by slot_id
        slot = Slot.query.get_or_404(slot_id)

        # Step 2: Extract exam IDs (comma-separated)
        exam_ids = [int(eid.strip()) for eid in slot.exams.split(',') if eid.strip().isdigit()]

        if not exam_ids:
            flash('No valid exams linked to this slot.', 'warning')
            return redirect(request.referrer or url_for('some_default_page'))

        # Step 3: Get Exam years
        exams = Exam.query.filter(Exam.id.in_(exam_ids)).all()
        years = list({exam.year for exam in exams})  # use set to avoid duplicates

        if not years:
            flash('No years found for exams.', 'warning')
            return redirect(request.referrer or url_for('some_default_page'))

        # Step 4: Get Students for these years
        students = Student.query.filter(Student.year.in_(years)).all()

        if not students:
            flash('No students found for the given year(s).', 'warning')
            return redirect(request.referrer or url_for('some_default_page'))

        # Step 5: Allocate each student
        for student in students:
            # Get subjects for the student's department, year, and semester
            subjects = Subject.query.filter_by(
                department=student.department,
                year=student.year,
                semester=student.semester
            ).all()

            subject_codes = ','.join(subject.code for subject in subjects)

            # Create Allocation entry
            allocation = Allocation(
                slot_id=slot.id,
                student_id=student.student_id,
                subject_codes=subject_codes,
                year=student.year,
                department=student.department,
                hall_id=None,     # Setting Hall ID as None for now
                seat_id=None      # Setting Seat ID as None for now
            )

            db.session.add(allocation)

        db.session.commit()

        # Step 6: After allocating students, allocate seats
        allocate_seat(slot_id)
        fill_allocated_table(slot_id)

        flash('Slot and Seats allocated successfully!', 'success')
        return redirect(request.referrer or url_for('view_slots'))

    except Exception as e:
        db.session.rollback()
        flash(f'An error occurred during allocation: {str(e)}', 'danger')
        return redirect(request.referrer or url_for('view_slots'))

def allocate_seat(slot_id):
    try:
        # Step 1: Fetch all allocations for the given slot, who don't have a seat assigned yet
        allocations = Allocation.query.filter_by(slot_id=slot_id, seat_id=None).order_by(Allocation.student_id.asc()).all()

        if not allocations:
            print("No students to allocate seats for.")
            return

        # Step 2: Fetch all halls ordered by ID (you can randomize if you want)
        halls = Hall.query.order_by(Hall.id.asc()).all()

        if not halls:
            print("No halls found.")
            return

        student_index = 0  # index of allocations list

        for hall in halls:
            if student_index >= len(allocations):
                break  # all students allocated

            seats = Seats.query.filter_by(hall_id=hall.id).order_by(Seats.column.asc(), Seats.row.asc()).all()

            if hall.seat_type == 'desk':
                # Desk logic: simply fill seat by seat
                for seat in seats:
                    if student_index >= len(allocations):
                        break
                    allocations[student_index].hall_id = hall.id
                    allocations[student_index].seat_id = seat.seat_id
                    student_index += 1

            elif hall.seat_type == 'bench':
                # Bench logic
                benches = {}
                for seat in seats:
                    benches.setdefault(seat.bench_id, []).append(seat)

                for bench_seats in benches.values():
                    if student_index >= len(allocations):
                        break

                    # Sort bench seats: left, middle, right
                    bench_seats.sort(key=lambda s: (s.left_corner is True, s.middle is True, s.right_corner is True), reverse=True)

                    # Make sure left, middle, right seats are available if possible
                    left_seat = next((s for s in bench_seats if s.left_corner), None)
                    middle_seat = next((s for s in bench_seats if s.middle), None)
                    right_seat = next((s for s in bench_seats if s.right_corner), None)

                    # Prepare available seats list
                    available_seats = [seat for seat in [left_seat, middle_seat, right_seat] if seat]

                    if not available_seats:
                        continue  # no usable seats in this bench

                    # How many students can we seat?
                    seats_available = len(available_seats)
                    students_remaining = len(allocations) - student_index

                    to_allocate = min(seats_available, students_remaining)

                    if to_allocate == 3:
                        # Try to allocate three students normally
                        allocations[student_index].hall_id = hall.id
                        allocations[student_index].seat_id = left_seat.seat_id

                        allocations[student_index + 1].hall_id = hall.id
                        allocations[student_index + 1].seat_id = middle_seat.seat_id

                        allocations[student_index + 2].hall_id = hall.id
                        allocations[student_index + 2].seat_id = right_seat.seat_id

                        student_index += 3

                    elif to_allocate == 2:
                        # Allocate to left and right corners if possible, leave middle empty
                        if left_seat and right_seat:
                            allocations[student_index].hall_id = hall.id
                            allocations[student_index].seat_id = left_seat.seat_id

                            allocations[student_index + 1].hall_id = hall.id
                            allocations[student_index + 1].seat_id = right_seat.seat_id

                        else:
                            # fallback: allocate to any two available seats
                            allocations[student_index].hall_id = hall.id
                            allocations[student_index].seat_id = available_seats[0].seat_id

                            allocations[student_index + 1].hall_id = hall.id
                            allocations[student_index + 1].seat_id = available_seats[1].seat_id

                        student_index += 2

                    elif to_allocate == 1:
                        # Only one student, assign to left if possible, else any seat
                        seat_to_use = left_seat or available_seats[0]
                        allocations[student_index].hall_id = hall.id
                        allocations[student_index].seat_id = seat_to_use.seat_id
                        student_index += 1

        db.session.commit()
        print("Seats allocated successfully!")

    except Exception as e:
        db.session.rollback()
        print(f"Error in allocate_seat: {str(e)}")


def fill_allocated_table(slot_id):
    allocations = Allocation.query.filter_by(slot_id=slot_id).all()

    if not allocations:
        return

    for alloc in allocations:
        student = Student.query.filter_by(student_id=alloc.student_id).first()
        if not student:
            continue  # skip if student not found

        seat = Seats.query.filter_by(hall_id=alloc.hall_id, seat_id=alloc.seat_id).first()
        if not seat:
            continue  # skip if seat not found

        new_alloc = Allocated(
            student_id=alloc.student_id,
            student_name=student.student_name,
            year=alloc.year,
            department=alloc.department,
            hall_id=alloc.hall_id,
            seat_id=alloc.seat_id,
            slot_id=alloc.slot_id,
            row=seat.row,
            column=seat.column,
            bench_id=seat.bench_id
        )
        db.session.add(new_alloc)

    db.session.commit()


@app.route('/admin_allocation')
def admin_allocation():
    halls = Hall.query.all()
    data = {}

    for hall in halls:
        allocations = Allocated.query.filter_by(hall_id=hall.id).all()
        data[hall.hall_name] = allocations

    return render_template('allocated_halls.html', data=data)


@app.route("/admin/halls")
@login_required
def admin_halls():
    if not isinstance(current_user, Admin):
        return redirect(url_for('admin_login'))

    selected_seat_type = request.args.get("seat_type")

    seat_types = ['desk', 'bench']

    hall_query = Hall.query
    if selected_seat_type:
        hall_query = hall_query.filter_by(seat_type=selected_seat_type)
    halls = hall_query.order_by(Hall.hall_name).all()

    return render_template("admin_hall.html",
                            hall_list=halls,
                            seat_types=seat_types,
                            selected_seat_type=selected_seat_type)


@app.route('/admin/add_hall', methods=['POST'])
@login_required
def add_hall():
    if not isinstance(current_user, Admin):
        return redirect(url_for('admin_login'))

    hall_name = request.form['hall_name'].strip()
    seat_type = request.form['seat_type']
    rows = int(request.form['rows'])
    columns = int(request.form['columns'])

    if seat_type == 'bench':
        capacity = columns * rows * 3  # Each bench has 3 seats
    elif seat_type == 'desk':
        capacity = columns * rows
    else:
        flash('Invalid seat type selected!', 'danger')
        return redirect(url_for('admin_halls'))

    # Check if hall already exists
    existing_hall = Hall.query.filter_by(hall_name=hall_name).first()
    if existing_hall:
        flash('Hall with this name already exists!', 'danger')
        return redirect(url_for('admin_halls'))

    new_hall = Hall(
        hall_name=hall_name,
        seat_type=seat_type,
        rows=rows,
        columns=columns,
        capacity=capacity
    )

    db.session.add(new_hall)
    db.session.commit()  # Commit to generate new_hall.id

    # Now generate Seats for this hall
    if seat_type == 'desk':
        desk_counter = 1
        for row in range(1, rows + 1):
            for col in range(1, columns + 1):
                seat_id = f"{chr(96 + col)}{row}"  # 'a1', 'b1', etc.
                new_seat = Seats(
                    seat_id=seat_id,
                    hall_id=new_hall.id,
                    row=row,
                    column=col,
                    desk=desk_counter
                )
                db.session.add(new_seat)
                desk_counter += 1

    elif seat_type == 'bench':
        bench_counter = 1
        for col in range(1, columns + 1):
            for row in range(1, rows + 1):
                seat_prefix = chr(96 + col)  # 'a', 'b', 'c', etc.

                # For each bench, add 3 seats: left, middle, right
                for pos_index, (left, middle, right) in enumerate([
                    (True, False, False),    # left_corner
                    (False, True, False),    # middle
                    (False, False, True)     # right_corner
                ], start=1):
                    seat_id = f"{seat_prefix}{(row - 1) * 3 + pos_index}"

                    new_seat = Seats(
                        seat_id=seat_id,
                        hall_id=new_hall.id,
                        row=row,
                        column=col,
                        bench_id=bench_counter,
                        left_corner=left,
                        middle=middle,
                        right_corner=right
                    )
                    db.session.add(new_seat)

                bench_counter += 1

    db.session.commit()

    flash('New hall and seats added successfully!', 'success')
    return redirect(url_for('admin_halls'))


@app.route('/admin/search_hall', methods=['POST'])
@login_required
def search_hall():
    if not isinstance(current_user, Admin):
        return redirect(url_for('admin_login'))

    search_name = request.form.get('search_hall_name').strip()

    hall = Hall.query.filter(Hall.hall_name.ilike(f"%{search_name}%")).first()

    halls = Hall.query.order_by(Hall.hall_name).all()
    seat_types = ['desk', 'bench']

    return render_template('admin_hall.html',
                            halls=halls,
                            seat_types=seat_types,
                            selected_seat_type=None,
                            hall_to_delete=hall,
                            search_performed=True)

@app.route('/admin/delete_hall/<int:id>', methods=['POST'])
@login_required
def delete_hall(id):
    if not isinstance(current_user, Admin):
        return redirect(url_for('admin_login'))

    hall = Hall.query.get(id)
    if hall:
        # Delete all corresponding seats first
        seats_to_delete = Seats.query.filter_by(hall_id=id).all()
        for seat in seats_to_delete:
            db.session.delete(seat)
        
        # Now delete the hall itself
        db.session.delete(hall)
        db.session.commit()

        flash('Hall and corresponding seats deleted successfully!', 'success')
    else:
        flash('Hall not found.', 'danger')

    return redirect(url_for('admin_halls'))


@app.route('/staff/subjects', methods=['GET', 'POST'])
@login_required
def staff_subjects():
    if not isinstance(current_user, Staff):
        return redirect(url_for('staff_login'))

    # Get filter values from form
    selected_year = request.form.get('year')
    selected_semester = request.form.get('semester')
    selected_department = request.form.get('department')

    # Query base
    query = Subject.query

    if selected_year:
        query = query.filter_by(year=int(selected_year))
    if selected_semester:
        query = query.filter_by(semester=int(selected_semester))
    if selected_department:
        query = query.filter_by(department=selected_department)

    subjects = query.order_by(Subject.year, Subject.semester, Subject.department).all()

    # For dropdowns
    all_subjects = Subject.query.all()
    years = sorted(set(s.year for s in all_subjects))
    semesters = sorted(set(s.semester for s in all_subjects))
    departments = sorted(set(s.department for s in all_subjects))

    return render_template("staff_subject.html", subjects=subjects, years=years,
                           semesters=semesters, departments=departments,
                           selected_year=selected_year, selected_semester=selected_semester,
                           selected_department=selected_department)


@app.route('/staff/subjects/add', methods=['POST'])
@login_required
def add_subject():
    if not isinstance(current_user, Staff):
        return redirect(url_for('staff_login'))

    name = request.form['name'].strip()
    code = request.form['code'].strip().upper()
    department = request.form['department'].strip()
    year = int(request.form['year'])
    semester = int(request.form['semester'])

    # Remove the check for duplicate subject codes across departments
    existing = Subject.query.filter_by(code=code, department=department).first()
    if existing:
        flash("Subject with this code already exists in the selected department.", "danger")
    else:
        new_subject = Subject(name=name, code=code, department=department, year=year, semester=semester)
        db.session.add(new_subject)
        db.session.commit()
        flash("Subject added successfully!", "success")

    return redirect(url_for('staff_subjects'))

@app.route('/staff/subjects/import_subjects', methods=['POST', 'GET'])
@login_required
def import_subjects():
    csv_file = request.files.get('csv_file')

    if not csv_file:
        flash('No file uploaded.', 'danger')
        return redirect(url_for('staff_subjects'))  # Redirect to staff subject management page, not admin_subjects

    # Read CSV file into a StringIO stream for processing
    stream = io.StringIO(csv_file.read().decode("utf-8"))
    csv_reader = csv.DictReader(stream)
    added_count = 0

    for row in csv_reader:
        try:
            subject = Subject(
                name=row['name'].strip(),
                code=row['code'].strip().upper(),
                department=row['department'].strip(),
                year=int(row['year']),
                semester=int(row['semester'])
            )
            
            # Check if subject already exists in the department (optional check)
            existing_subject = Subject.query.filter_by(code=subject.code, department=subject.department).first()
            if existing_subject:
                continue  # Skip if subject already exists

            db.session.add(subject)
            added_count += 1
        except Exception as e:
            flash(f"Error processing row {row}: {e}", 'danger')
            continue

    db.session.commit()
    flash(f'Successfully added {added_count} subjects.', 'success')

    return redirect(url_for('staff_subjects'))  # Redirect back to staff subject management page


@app.route('/staff/subjects/delete', methods=['POST'])
@login_required
def delete_subject():
    if not isinstance(current_user, Staff):
        return redirect(url_for('staff_login'))

    subject_code = request.form.get('code', '').strip().upper()

    if not subject_code:
        flash("Please enter a subject code.", "warning")
        return redirect(url_for('staff_subjects'))

    subject = Subject.query.filter_by(code=subject_code).first()

    if subject:
        db.session.delete(subject)
        db.session.commit()
        flash(f"Subject '{subject.name}' deleted successfully!", "success")
    else:
        flash("No subject found with the provided code.", "danger")

    return redirect(url_for('staff_subjects'))


@app.route('/staff_marks', methods=['GET', 'POST'])
@login_required
def staff_marks():
    students = []
    selected_dept = selected_year = selected_sem = selected_class = selected_subject_code = selected_exam_name = None
    marks_dict = {}

    if request.method == 'POST':
        # Fetch filter selections
        selected_dept = request.form.get('department')
        selected_year = int(request.form.get('year', 0))
        selected_sem = int(request.form.get('semester', 0))
        selected_class = request.form.get('class_name')
        selected_subject_code = request.form.get('subject_code')
        selected_exam_name = request.form.get('exam')

        # Get subject name from subject_code
        subject = Subject.query.filter_by(code=selected_subject_code).first()
        subject_name = subject.name if subject else "-"

        # Fetch students in that class
        students = Student.query.filter_by(
            department=selected_dept,
            year=selected_year,
            semester=selected_sem,
            class_name=selected_class
        ).all()

        # Check if form was submitted with marks
        if students and any(f'marks_{s.student_id}' in request.form for s in students):
            updated_by = session.get('user_name', getattr(current_user, 'staff_id', 'staff'))

            for student in students:
                marks_key = f'marks_{student.student_id}'
                marks_val = request.form.get(marks_key)

                if marks_val and marks_val.strip() != "":
                    marks_val = int(marks_val)

                    # Check for existing mark
                    existing_mark = Mark.query.filter_by(
                        student_id=student.student_id,
                        subject_code=selected_subject_code,
                        exam_name=selected_exam_name
                    ).first()

                    if existing_mark:
                        existing_mark.marks_obtained = marks_val
                        existing_mark.updated_by = updated_by
                        existing_mark.updated_at = datetime.now()
                    else:
                        new_mark = Mark(
                            student_id=student.student_id,
                            student_name=student.student_name,
                            subject_code=selected_subject_code,
                            subject_name=subject_name,
                            exam_name=selected_exam_name,
                            department=selected_dept,
                            year=selected_year,
                            semester=selected_sem,
                            marks_obtained=marks_val,
                            updated_by=updated_by,
                            updated_at=datetime.now(),
                            is_published=False
                        )
                        db.session.add(new_mark)

            db.session.commit()
            flash("Marks updated successfully.", "success")
            return redirect(url_for('staff_marks'))

        # Just displaying existing data
        for student in students:
            mark = Mark.query.filter_by(
                student_id=student.student_id,
                subject_code=selected_subject_code,
                exam_name=selected_exam_name
            ).first()
            if mark:
                marks_dict[student.student_id] = mark

    return render_template(
        'staff_mark.html',
        students=students,
        department=selected_dept,
        year=selected_year,
        semester=selected_sem,
        class_name=selected_class,
        subject_code=selected_subject_code,
        exam=selected_exam_name,
        marks=marks_dict
    )

@app.route('/student_index')
def student_index():
    return render_template('student_index.html')


def generate_captcha(length=5):
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=length))

@app.route('/result_login', methods=['GET', 'POST'])
def result_login():
    if request.method == 'POST':
        student_id = request.form['student_id']
        dob = request.form['dob']
        captcha_input = request.form['captcha']
        captcha_session = session.get('captcha')
        dob_converted = datetime.strptime(dob, "%Y-%m-%d").strftime("%d-%m-%Y")

        # Check CAPTCHA
        if captcha_input.upper() != captcha_session:
            return render_template('result_login.html', captcha_text=generate_captcha(), error='Invalid captcha!')

        # Validate student credentials
        student = Student.query.filter_by(student_id=student_id, dob=dob_converted).first()
        print(student_id, dob_converted)
        if student:
            login_user(student)
            return redirect(url_for('results'))  # Or results page
        else:
            return render_template('result_login.html', captcha_text=generate_captcha(), error='Invalid ID or DOB')

    # GET request
    captcha = generate_captcha()
    session['captcha'] = captcha
    return render_template('result_login.html', captcha_text=captcha)

@app.route('/results', methods=['GET', 'POST'])
@login_required
def results():
    student = current_user
    selected_exam = request.values.get('exam')

    grade_points = {'O': 10, 'A+': 9, 'A': 8, 'B+': 7, 'B': 6, 'C': 5, 'RA': 0}

    def calculate_grade(marks):
        if marks >= 90:
            return 'O'
        elif marks >= 80:
            return 'A+'
        elif marks >= 70:
            return 'A'
        elif marks >= 60:
            return 'B+'
        elif marks >= 50:
            return 'B'
        elif marks >= 40:
            return 'C'
        else:
            return 'RA'

    available_exams = Exam.query.filter_by(year=student.year).order_by(Exam.exam_name).all()
    available_exam_names = [exam.exam_name for exam in available_exams]

    if not selected_exam and available_exam_names:
        selected_exam = available_exam_names[0]

    student_marks = Mark.query.filter_by(student_id=student.student_id, exam_name=selected_exam).all()

    is_published = all(m.is_published for m in student_marks) if student_marks else False

    total_points = 0
    subject_count = 0
    for mark in student_marks:
        grade = calculate_grade(mark.marks_obtained)
        setattr(mark, 'temp_grade', grade)
        setattr(mark, 'temp_status', 'Pass' if grade != 'RA' else 'Fail')
        total_points += grade_points.get(grade, 0)
        subject_count += 1


    gpa = round(total_points / subject_count, 2) if subject_count > 0 else 0.0

    return render_template('result.html',
                           student=student,
                           selected_exam=selected_exam,
                           exams=available_exams,
                           marks=student_marks,
                           is_published=is_published,
                           gpa=gpa
                           )


@app.route('/download_results_pdf')
@login_required
def download_results_pdf():
    student = current_user
    exam = request.args.get('exam')

    if not exam:
        return "Exam not selected", 400

    student_marks = Mark.query.filter_by(student_id=student.student_id, exam_name=exam).all()

    grade_points = {'O': 10, 'A+': 9, 'A': 8, 'B+': 7, 'B': 6, 'C': 5, 'RA': 0}

    def calculate_grade(marks):
        if marks >= 90:
            return 'O'
        elif marks >= 80:
            return 'A+'
        elif marks >= 70:
            return 'A'
        elif marks >= 60:
            return 'B+'
        elif marks >= 50:
            return 'B'
        elif marks >= 40:
            return 'C'
        else:
            return 'RA'

    total_points = 0
    subject_count = 0
    for mark in student_marks:
        grade = calculate_grade(mark.marks_obtained)
        setattr(mark, 'temp_grade', grade)
        setattr(mark, 'temp_status', 'Pass' if grade != 'RA' else 'Fail')
        total_points += grade_points.get(grade, 0)
        subject_count += 1

    gpa = round(total_points / subject_count, 2) if subject_count > 0 else 0.0

    return render_template("result.html",
                           student=student,
                           selected_exam=exam,
                           exams=[],  # don't show exam switcher
                           marks=student_marks,
                           is_published=True,
                           gpa=gpa,
                           hide_download=True,
                           hide_logout = True)




@app.route('/student_login', methods=['GET', 'POST'])
def student_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        student = Student.query.filter_by(student_id=username).first()
        if student and student.check_password(password):
            login_user(student)
            return redirect(url_for('student_dashboard'))  # Redirect after successful login
        flash('Incorrect credentials', 'danger')
        return redirect(url_for('student_login'))  # Redirect after invalid credentials
    return render_template('student_login.html')

@app.route('/student/notes', methods=['GET', 'POST'])
@login_required
def student_notes_download():
    if not isinstance(current_user, Student):
        return redirect(url_for('student_login'))

    # Get filter values from form (POST) or use defaults from student profile
    selected_year = request.form.get('year') or current_user.year
    selected_semester = request.form.get('semester') or current_user.semester
    selected_department = request.form.get('department') or current_user.department
    selected_subject = request.form.get('subject_name')  # Optional

    # Query base
    query = Note.query

    # Apply filters only if not set to "All"
    if selected_subject and selected_subject != "All":
        query = query.filter_by(subject_name=selected_subject)
    if selected_department and selected_department != "All":
        query = query.filter_by(department=selected_department)
    if selected_year and selected_year != "All":
        query = query.filter_by(year=selected_year)
    if selected_semester and selected_semester != "All":
        query = query.filter_by(semester=int(selected_semester))

    notes = query.order_by(Note.subject_name, Note.department, Note.semester, Note.year).all()

    for note in notes:
        try:
            size_bytes = os.path.getsize(note.filepath)
            size_kb = size_bytes / 1024

            if size_kb >= 1024:
                note.size_display = f"{round(size_kb / 1024, 2)} MB"
            else:
                note.size_display = f"{round(size_kb, 2)} KB"
        except:
            note.size_display = "N/A"

    # For dropdowns
    all_notes = Note.query.all()
    subjects = sorted(set(s.subject_name for s in all_notes))
    departments = sorted(set(s.department for s in all_notes))
    semesters = sorted(set(s.semester for s in all_notes))
    years = sorted(set(s.year for s in all_notes))

    return render_template(
        "student_download.html",
        notes=notes,
        subjects=["All"] + subjects,
        departments=["All"] + departments,
        semesters=["All"] + [str(s) for s in sorted(set(int(sm) for sm in semesters))],
        years=["All"] + years,
        selected_subject=selected_subject,
        selected_department=selected_department,
        selected_year=selected_year,
        selected_semester=str(selected_semester)
    )


@app.route('/student_dashboard')
@login_required
def student_dashboard():
    if isinstance(current_user, Student):  # Check if the logged-in user is a student
        # Fetch student's name from the Student table
        student_name = current_user.student_name
        
        # Fetch hall and seat number from the allocation table using student_id
        allocation = db.session.query(Allocation).filter_by(student_id=current_user.student_id).first()

        hall = allocation.hall_id if allocation else 'Not Assigned'
        seat_no = allocation.seat_id if allocation else 'Not Assigned'

        # Render the student dashboard with the fetched data
        return render_template('student_dashboard.html', student_name=student_name, hall=hall, seat_no=seat_no)
    
    return redirect(url_for('student_login'))  # Redirect to student login if not logged in as student


@app.route('/staff_login', methods=['GET', 'POST'])
def staff_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        staff = Staff.query.filter_by(staff_id=username).first()
        if staff and staff.check_password(password):
            login_user(staff)
            return redirect(url_for('staff_dashboard'))  # Redirect to staff dashboard
        flash('Incorrect credentials', 'danger')
        return redirect(url_for('staff_login'))
    return render_template('staff_login.html')

@app.route('/staff_dashboard')
@login_required
def staff_dashboard():
    if not isinstance(current_user, Staff):
        return redirect(url_for('staff_login'))
    total_subjects = Subject.query.filter_by(department=current_user.department).count()  # Total subjects for the student's department
    total_notes = Note.query.filter_by(department=current_user.department).count()  # Total notes for the student's department
    return render_template("staff_dashboard.html", total_subjects=total_subjects, total_notes=total_notes)
    

@app.route('/staff/notes', methods=['GET','POST'])
@login_required
def staff_notes():
    if not isinstance(current_user, Staff):
        return redirect(url_for('staff_login'))
    
    # Filter values
    selected_year = request.form.get('year')
    selected_semester = request.form.get('semester')
    selected_department = request.form.get('department')
    selected_subject = request.form.get('subject_name')

    # Query base 
    query = Note.query

    if selected_subject:
        query = query.filter_by(subject_name=selected_subject)
    if selected_department:
        query = query.filter_by(department=selected_department)
    if selected_year:
        query = query.filter_by(year=int(selected_year))
    if selected_semester:
        query = query.filter_by(semester=int(selected_semester))
    
    notes = query.order_by(Note.subject_name, Note.department, Note.semester, Note.year).all()

    # Add file size display property
    for note in notes:
        try:
            size_bytes = os.path.getsize(note.filepath)
            size_kb = size_bytes / 1024

            if size_kb >= 1024:
                note.size_display = f"{round(size_kb / 1024, 2)} MB"
            else:
                note.size_display = f"{round(size_kb, 2)} KB"
        except:
            note.size_display = "N/A"

    # For Dropdowns
    all_notes = Note.query.all()
    subjects = sorted(set(s.subject_name for s in all_notes))
    departments = sorted(set(s.department for s in all_notes))
    semesters = sorted(set(s.semester for s in all_notes))
    years = sorted(set(s.year for s in all_notes))

    return render_template("staff_note.html", notes=notes, subjects=subjects,
                           departments=departments, semesters=semesters, years=years,
                           selected_department=selected_department, selected_subject=selected_subject,
                           selected_semester=selected_semester, selected_year=selected_year)

    
    
@app.route('/staff/notes/add', methods=['POST'])
@login_required
def add_note():
    if not isinstance(current_user, Staff):
        return redirect(url_for('staff_login'))

    title = request.form['title'].strip()
    subject_name = request.form['subject_name'].strip()
    department = request.form['department'].strip()
    year = request.form['year'].strip()
    semester = int(request.form['semester'])
    file = request.files['file']
    thumbnail = request.files.get('thumbnail')

    if file:
        file_name = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER_NOTES'], file_name)
        file.save(filepath)

        thumbnail_path = None
        if thumbnail and thumbnail.filename:
            thumbnail_name = secure_filename(thumbnail.filename)
            thumbnail_path = os.path.join(app.config['UPLOAD_FOLDER_PREVIEWS'], thumbnail_name)
            thumbnail.save(thumbnail_path)

        uploaded_at = datetime.now().strftime("%d-%m-%Y %H:%M:%S")

        new_note = Note(
            filename=title,
            filepath=filepath,
            thumbnail=thumbnail_path,
            uploaded_by=current_user.staff_id,
            department=department,
            semester=semester,
            year=year,
            subject_name=subject_name,
            uploaded_at=uploaded_at
        )
        db.session.add(new_note)
        db.session.commit()

        flash('Note uploaded successfully!', 'success')
        return redirect(url_for('staff_notes'))


@app.route('/staff/notes/delete', methods=['POST'])
@login_required
def delete_note():
    if not isinstance(current_user, Staff):
        return redirect(url_for('staff_login'))

    title_to_delete = request.form['filename'].strip()

    # Match against the filename column, since you're storing the title there
    note = Note.query.filter_by(filename=title_to_delete).first()

    if note:
        # Delete the actual file
        if os.path.exists(note.filepath):
            os.remove(note.filepath)

        # Delete the thumbnail if it exists
        if note.thumbnail and os.path.exists(note.thumbnail):
            os.remove(note.thumbnail)

        db.session.delete(note)
        db.session.commit()
        flash("Note deleted successfully.", "success")
    else:
        flash("No note found with that title.", "danger")

    return redirect(url_for('staff_notes'))


@app.route('/change_password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'POST':
        current_pwd = request.form['current_password']
        new_pwd = request.form['new_password']
        confirm_pwd = request.form['confirm_password']

        if new_pwd != confirm_pwd:
            flash('New passwords do not match.', 'danger')
            return redirect(url_for('change_password'))

        if not current_user.check_password(current_pwd):
            flash('Current password is incorrect.', 'danger')
            return redirect(url_for('change_password'))

        current_user.set_password(new_pwd)
        db.session.commit()
        flash('Password changed successfully!', 'success')

        # Redirect based on user type
        if isinstance(current_user, Admin):
            return redirect(url_for('admin_dashboard'))
        elif isinstance(current_user, Staff):
            return redirect(url_for('staff_dashboard'))
        elif isinstance(current_user, Student):
            return redirect(url_for('student_dashboard'))

    return render_template('change_password.html')

@app.route('/result_logout', methods=['POST'])
def result_logout():
    logout_user()
    session.clear()
    return render_template('result_login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))




@app.route('/reset')
def reset():
    # Reset the database
    db.drop_all()
    db.create_all()

    # Create admin
    new_admin = Admin(username="admin")
    new_admin.set_password("admin123")
    db.session.add(new_admin)
    db.session.commit()

    return "Reset to initial state.\nusername : admin\npassword : admin123"

if __name__ == "__main__":
    app.run(debug=True)
