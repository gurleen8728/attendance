from flask import Flask, render_template, request, redirect, send_from_directory, session
import mysql.connector
import os
import base64
from datetime import datetime
import cv2
import numpy as np

app = Flask(__name__)

# Session encryption key
app.secret_key = 'ai_attendance_system_secret_key_2026'

UPLOAD_FOLDER = 'uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="attendance_system"
    )

# Helper: Check if admin is logged in
def is_admin_logged_in():
    return session.get('admin_logged_in') == True

# ==========================================================
# STUDENT PORTAL GATEWAY (Index/Landing Page)
# ==========================================================
@app.route('/')
def home():
    return render_template('index.html')

# ==========================================================
# ADMIN SECURE LOGIN SYSTEM ROUTES
# ==========================================================
@app.route('/admin', methods=['GET', 'POST'])
def admin_login():
    if is_admin_logged_in():
        return redirect('/dashboard')
        
    error = None
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password'].strip()
        
        if username == 'admin' and password == 'admin123':
            session['admin_logged_in'] = True
            return redirect('/dashboard')
        else:
            error = "Invalid Username or Password!"
            
    return render_template('login.html', error=error)

@app.route('/logout')
def logout():
    session.pop('admin_logged_in', None)
    return redirect('/admin')

# ==========================================================
# PROTECTED ROUTES (Admin Access Only)
# ==========================================================
@app.route('/dashboard')
def dashboard():
    if not is_admin_logged_in():
        return redirect('/admin')
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT COUNT(*) FROM students")
    total_students = int(cursor.fetchone()[0]) 

    today = datetime.now().strftime('%Y-%m-%d')
    cursor.execute("SELECT COUNT(*) FROM attendance WHERE attendance_date=%s AND status='Present'", (today,))
    total_attendance = int(cursor.fetchone()[0]) 

    absent_students = total_students - total_attendance
    if absent_students < 0: absent_students = 0

    sql = """
        SELECT s.id, s.name, s.student_code, s.department, s.image,
            CASE WHEN a.status IS NOT NULL THEN 'Present' ELSE 'Absent' END as today_status
        FROM students s
        LEFT JOIN attendance a ON s.id = a.student_id AND a.attendance_date = %s
        ORDER BY s.id DESC
    """
    cursor.execute(sql, (today,))
    students = cursor.fetchall()
    
    cursor.close()
    conn.close()

    return render_template(
        'dashboard.html',
        total_students=total_students,
        total_attendance=total_attendance,
        absent_students=absent_students,
        students=students
    )

@app.route('/register', methods=['GET', 'POST'])
def register():
    if not is_admin_logged_in():
        return redirect('/admin')
        
    if request.method == 'POST':
        name = request.form['name']
        student_code = request.form['student_code'].strip()
        department = request.form['department']
        image_data = request.form.get('image_data')

        if not image_data or "," not in image_data:
            return "Please Capture Face First", 400

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM students WHERE student_code = %s", (student_code,))
        if cursor.fetchone():
            cursor.close()
            conn.close()
            return f"Registration Failed: Student Code '{student_code}' Pehle Se Exist Karta Hai!", 400

        try:
            raw_image_str = image_data.split(",")[1]
            image_bytes = base64.b64decode(raw_image_str)
            
            nparr = np.frombuffer(image_bytes, np.uint8)
            live_img = cv2.imdecode(nparr, cv2.IMREAD_GRAYSCALE)
            
            if live_img is None: 
                return "Registration Failed: Invalid Image Capture Frame", 400

            cursor.execute("SELECT name, image FROM students")
            all_students = cursor.fetchall()

            for student in all_students:
                # ✅ FIXED: Correct index extraction matching the 2-column database fetch sequence
                db_name = student[0]
                db_filename = student[1]
                db_img_path = os.path.join(app.config['UPLOAD_FOLDER'], db_filename)

                if os.path.exists(db_img_path):
                    db_img = cv2.imread(db_img_path, cv2.IMREAD_GRAYSCALE)
                    if db_img is None: 
                        continue

                    db_img_resized = cv2.resize(db_img, (200, 200))
                    live_img_resized = cv2.resize(live_img, (200, 200))

                    res = cv2.matchTemplate(live_img_resized, db_img_resized, cv2.TM_CCOEFF_NORMED)
                    _, max_val, _, _ = cv2.minMaxLoc(res)

                    if max_val > 0.60:
                        cursor.close()
                        conn.close()
                        return f"Registration Failed: Yeh Chehra Pehle Se '{db_name}' Ke Naam Se Registered Hai!", 400

            filename = f"{student_code}.png"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            with open(filepath, "wb") as f: 
                f.write(image_bytes)

        except Exception as e:
            cursor.close()
            conn.close()
            return f"Image saving failed processing metrics: {str(e)}", 500

        sql = "INSERT INTO students (name, student_code, department, image) VALUES (%s, %s, %s, %s)"
        cursor.execute(sql, (name, student_code, department, filename))
        conn.commit()
        
        cursor.close()
        conn.close()
        return redirect('/dashboard')

    return render_template('register.html')

@app.route('/edit-student/<int:id>', methods=['GET', 'POST'])
def edit_student(id):
    if not is_admin_logged_in():
        return redirect('/admin')
        
    conn = get_db_connection()
    cursor = conn.cursor()

    if request.method == 'POST':
        name = request.form['name']
        student_code = request.form['student_code']
        department = request.form['department']

        sql = "UPDATE students SET name=%s, student_code=%s, department=%s WHERE id=%s"
        cursor.execute(sql, (name, student_code, department, id))
        conn.commit()

        cursor.close()
        conn.close()
        return redirect('/dashboard')

    cursor.execute("SELECT * FROM students WHERE id=%s", (id,))
    student = cursor.fetchone()
    
    cursor.close()
    conn.close()

    if not student: 
        return "Student Not Found Inside Database", 404
    return render_template('edit_student.html', student=student)

@app.route('/delete-student/<int:id>')
def delete_student(id):
    if not is_admin_logged_in():
        return redirect('/admin')
        
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT image FROM students WHERE id=%s", (id,))
    student = cursor.fetchone()

    if student:
        image_name = student[0]
        image_path = os.path.join(app.config['UPLOAD_FOLDER'], image_name)
        if os.path.exists(image_path):
            try: 
                os.remove(image_path)
            except OSError: 
                pass

    cursor.execute("SELECT * FROM students WHERE id=%s", (id,))
    if cursor.fetchone():
        cursor.execute("DELETE FROM attendance WHERE student_id=%s", (id,))
        cursor.execute("DELETE FROM students WHERE id=%s", (id,))
        conn.commit()

    cursor.close()
    conn.close()
    return redirect('/dashboard')

# ==========================================================
# NO AUTH ROUTE (Students can mark attendance freely)
# ==========================================================
@app.route('/recognize', methods=['POST'])
def recognize():
    try:
        data = request.get_json()
        if not data or 'image' not in data: 
            return "NO MATCH: Image data missing"

        raw_image_str = data['image']
        if "," in raw_image_str: 
            raw_image_str = raw_image_str.split(",")[1]
            
        image_bytes = base64.b64decode(raw_image_str)
        nparr = np.frombuffer(image_bytes, np.uint8)
        live_img = cv2.imdecode(nparr, cv2.IMREAD_GRAYSCALE)

        if live_img is None: 
            return "NO MATCH: Image validation error"

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, image FROM students")
        registered_students = cursor.fetchall()

        matched_student_id = None
        matched_student_name = None
        best_match_val = 0.0

        for student in registered_students:
            s_id = student[0]
            s_name = student[1]
            s_img_name = student[2]
            db_img_path = os.path.join(app.config['UPLOAD_FOLDER'], s_img_name)

            if os.path.exists(db_img_path):
                db_img = cv2.imread(db_img_path, cv2.IMREAD_GRAYSCALE)
                if db_img is None: 
                    continue

                db_img_resized = cv2.resize(db_img, (200, 200))
                live_img_resized = cv2.resize(live_img, (200, 200))

                res = cv2.matchTemplate(live_img_resized, db_img_resized, cv2.TM_CCOEFF_NORMED)
                _, max_val, _, _ = cv2.minMaxLoc(res)

                if max_val > 0.45 and max_val > best_match_val:
                    best_match_val = max_val
                    matched_student_id = s_id
                    matched_student_name = s_name

        if matched_student_id:
            today = datetime.now().strftime('%Y-%m-%d')
            cursor.execute("SELECT * FROM attendance WHERE student_id=%s AND attendance_date=%s", (matched_student_id, today))
            already = cursor.fetchone()

            if already:
                cursor.close()
                conn.close()
                return f"MATCH: {matched_student_name} Ki Attendance Pehle Se Marked Hai"

            current_time = datetime.now().strftime('%H:%M:%S')
            sql = "INSERT INTO attendance (student_id, attendance_date, attendance_time, status) VALUES (%s, %s, %s, %s)"
            cursor.execute(sql, (matched_student_id, today, current_time, 'Present'))
            conn.commit()

            cursor.close()
            conn.close()
            return f"MATCH: {matched_student_name} Ki Attendance Mark Ho Gayi"

        cursor.close()
        conn.close()
        return "NO MATCH: Database Se Face Match Nahi Hua"

    except Exception as e:
        print("Backend Parsing Error:", str(e))
        return f"Internal Server Error Exception", 500

@app.route('/attendance')
def attendance():
    return render_template('attendance.html')

@app.route('/report')
def report():
    if not is_admin_logged_in():
        return redirect('/admin')
    conn = get_db_connection()
    cursor = conn.cursor()
    sql = """
        SELECT students.name, students.student_code, students.department,
               attendance.attendance_date, attendance.attendance_time, attendance.status
        FROM attendance
        INNER JOIN students ON attendance.student_id = students.id
        ORDER BY attendance.id DESC
    """
    cursor.execute(sql)
    reports = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('report.html', reports=reports)

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001, debug=True)
