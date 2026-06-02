from flask import Flask, render_template, request, redirect, send_from_directory
import mysql.connector
import os
import base64
from datetime import datetime
import cv2
import numpy as np

app = Flask(__name__)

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

@app.route('/')
def home():
    return redirect('/dashboard')

@app.route('/dashboard')
def dashboard():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. Fetch Total Students Safely
    cursor.execute("SELECT COUNT(*) FROM students")
    total_students = int(cursor.fetchone()[0]) # Cast strictly to integer

    # 2. Fetch Today's Present Counter Safely
    today = datetime.now().strftime('%Y-%m-%d')
    cursor.execute("SELECT COUNT(*) FROM attendance WHERE attendance_date=%s AND status='Present'", (today,))
    total_attendance = int(cursor.fetchone()[0]) # Cast strictly to integer

    # 3. Prevent mathematical mismatch operations
    absent_students = total_students - total_attendance
    if absent_students < 0:
        absent_students = 0

    # 4. CRITICAL FIX: Direct Tuple Mapping with Explicit String Output Checking
    sql = """
        SELECT 
            s.id, 
            s.name, 
            s.student_code, 
            s.department, 
            s.image,
            CASE 
                WHEN a.status IS NOT NULL THEN 'Present'
                ELSE 'Absent'
            END as today_status
        FROM students s
        LEFT JOIN attendance a 
            ON s.id = a.student_id AND a.attendance_date = %s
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
    if request.method == 'POST':
        name = request.form['name']
        student_code = request.form['student_code'].strip()
        department = request.form['department']
        image_data = request.form.get('image_data')

        if not image_data or "," not in image_data:
            return "Please Capture Face First", 400

        conn = get_db_connection()
        cursor = conn.cursor()

        # CHECK 1: Text Check (Kya Student ID/Code pehle se database me hai?)
        cursor.execute("SELECT * FROM students WHERE student_code = %s", (student_code,))
        duplicate_id = cursor.fetchone()
        if duplicate_id:
            cursor.close()
            conn.close()
            return f"Registration Failed: Student Code '{student_code}' Pehle Se Exist Karta Hai!", 400

        try:
            # Base64 camera frame decode logic
            raw_image_str = image_data.split(",")[1]
            image_bytes = base64.b64decode(raw_image_str)
            
            # Live pixel structure analysis via OpenCV
            nparr = np.frombuffer(image_bytes, np.uint8)
            live_img = cv2.imdecode(nparr, cv2.IMREAD_GRAYSCALE)
            
            if live_img is None:
                return "Registration Failed: Invalid Image Capture Frame", 400

            # CHECK 2: Biometric Duplicate Face Verification Check
            cursor.execute("SELECT name, image FROM students")
            all_students = cursor.fetchall()

            for student in all_students:
                db_name, db_filename = student
                db_img_path = os.path.join(app.config['UPLOAD_FOLDER'], db_filename)

                if os.path.exists(db_img_path):
                    db_img = cv2.imread(db_img_path, cv2.IMREAD_GRAYSCALE)
                    if db_img is None:
                        continue

                    # Dynamic structural dimension alignment check
                    db_img_resized = cv2.resize(db_img, (200, 200))
                    live_img_resized = cv2.resize(live_img, (200, 200))

                    # Normalized template cross-correlation tracking matrix algorithm
                    res = cv2.matchTemplate(live_img_resized, db_img_resized, cv2.TM_CCOEFF_NORMED)
                    _, max_val, _, _ = cv2.minMaxLoc(res)

                    # Agar similarity threshold 60% se zyada hai to duplicate face cancel block throw karein
                    if max_val > 0.60:
                        cursor.close()
                        conn.close()
                        return f"Registration Failed: Yeh Chehra Pehle Se '{db_name}' Ke Naam Se Registered Hai!", 400

            # Safe verified writing context file dump execution
            filename = f"{student_code}.png"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            with open(filepath, "wb") as f:
                f.write(image_bytes)

        except Exception as e:
            cursor.close()
            conn.close()
            return f"Image saving failed processing metrics: {str(e)}", 500

        # Data Insertion after bypassing validation metrics filters
        sql = "INSERT INTO students (name, student_code, department, image) VALUES (%s, %s, %s, %s)"
        values = (name, student_code, department, filename)
        cursor.execute(sql, values)
        conn.commit()
        
        cursor.close()
        conn.close()
        return redirect('/dashboard')

    return render_template('register.html')


# ==========================================================
# 🆕 CRITICAL FIX: EXACT REGISTERED ROUTE FOR EDIT BUTTON
# ==========================================================
@app.route('/edit-student/<int:id>', methods=['GET', 'POST'])
def edit_student(id):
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

    # GET request: Jab button click hota hai data read karne ke liye
    cursor.execute("SELECT * FROM students WHERE id=%s", (id,))
    student = cursor.fetchone()
    
    cursor.close()
    conn.close()

    if not student:
        return "Student Not Found Inside Database", 404

    return render_template('edit_student.html', student=student)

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
            s_id, s_name, s_img_name = student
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

@app.route('/delete-student/<int:id>')
def delete_student(id):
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

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001, debug=True)
