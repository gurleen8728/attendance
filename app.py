from flask import Flask, render_template, request, redirect, send_from_directory, session, Response
import mysql.connector
import os
import base64
from datetime import datetime
import cv2
import numpy as np
import pandas as pd  # Pipeline extraction matching format sheets sheets layer

app = Flask(__name__)
app.secret_key = 'ai_attendance_system_secret_key_2026'

UPLOAD_FOLDER = 'uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

def get_db_connection():
    return mysql.connector.connect(
        host="localhost", user="root", password="", database="attendance_system"
    )

def is_admin_logged_in():
    return session.get('admin_logged_in') == True

# AUTOMATIC DAILY BASE INITIALIZATION ENGINE (Sunday Exclusion Checked)
# ==============================================================================
# UPDATED AUTOMATIC DAILY BASE INITIALIZATION ENGINE (REPLACE YOUR OLD FUNCTION WITH THIS)
# ==============================================================================
# ==============================================================================
# FINAL FIXED AUTOMATIC DAILY BASE INITIALIZATION ENGINE (REPLACE YOUR OLD ONE)
# ==============================================================================
def initialize_daily_absent_sheet(cursor, conn):
    now = datetime.now()

    # Sunday skip
    if now.weekday() == 6:
        return

    today = now.strftime('%Y-%m-%d')

    # Sab students lao
    cursor.execute("SELECT id FROM students")
    students = cursor.fetchall()

    for student in students:
        student_id = student[0]

        # Check karo student ki today attendance already hai ya nahi
        cursor.execute("""
            SELECT id FROM attendance
            WHERE student_id=%s AND attendance_date=%s
        """, (student_id, today))

        existing = cursor.fetchone()

        # Agar attendance nahi hai to absent insert karo
        if not existing:
            cursor.execute("""
                INSERT INTO attendance
                (student_id, attendance_date, attendance_time, status)
                VALUES (%s, %s, %s, %s)
            """, (student_id, today, '00:00:00', 'Absent'))

    conn.commit()
# ==========================================================
# STUDENT PORTAL GATEWAY (Landing Page Root Element)
# ==========================================================
@app.route('/')
def home():
    return render_template('index.html')

# ==========================================================
# ADMIN SECURE LOGIN PORTAL SECURITY SYSTEM ROUTES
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
# PROTECTED ADMINISTRATOR ROUTE CONTROLLERS LAYER
# ==========================================================
@app.route('/dashboard')
def dashboard():
    if not is_admin_logged_in(): 
        return redirect('/admin')
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Run automatic base sheets calculation maps daily updates
    initialize_daily_absent_sheet(cursor, conn)
    
    cursor.execute("SELECT COUNT(*) FROM students")
    total_students = int(cursor.fetchone()[0]) 

    today = datetime.now().strftime('%Y-%m-%d')
    cursor.execute("SELECT COUNT(*) FROM attendance WHERE attendance_date=%s AND status='Present'", (today,))
    total_attendance = int(cursor.fetchone()[0]) 

    absent_students = total_students - total_attendance
    if absent_students < 0: absent_students = 0

    sql = """
        SELECT s.id, s.name, s.student_code, s.department, s.image, IFNULL(a.status, 'Absent') as today_status
        FROM students s
        LEFT JOIN attendance a ON s.id = a.student_id AND a.attendance_date = %s
        ORDER BY s.id DESC
    """
    cursor.execute(sql, (today,))
    students = cursor.fetchall()
    
    cursor.close()
    conn.close()
    return render_template('dashboard.html', total_students=total_students, total_attendance=total_attendance, absent_students=absent_students, students=students)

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

            # ❌ Invalid image check
            if live_img is None:
                cursor.close()
                conn.close()
                return "Registration Failed: Invalid Image Capture Frame", 400

            # ❌ Blank / dark image check
            mean_val = np.mean(live_img)
            if mean_val < 20:
                cursor.close()
                conn.close()
                return "Registration Failed: Blank Camera Image Detected!", 400

            # ❌ Face detection check
            face_cascade = cv2.CascadeClassifier(
                cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            )

            faces = face_cascade.detectMultiScale(
                live_img,
                scaleFactor=1.1,
                minNeighbors=5,
                minSize=(100, 100)
            )

            if len(faces) == 0:
                cursor.close()
                conn.close()
                return "Registration Failed: Face Detect Nahi Hua!", 400

            if len(faces) > 1:
                cursor.close()
                conn.close()
                return "Registration Failed: Sirf Ek Face Show Karein!", 400

            # Duplicate face check (your original logic)
            cursor.execute("SELECT name, image FROM students")
            all_students = cursor.fetchall()

            for student in all_students:
                db_name, db_filename = student[0], student[1]

                db_img_path = os.path.join(app.config['UPLOAD_FOLDER'], db_filename)

                if os.path.exists(db_img_path):

                    db_img = cv2.imread(db_img_path, cv2.IMREAD_GRAYSCALE)

                    if db_img is None:
                        continue

                    res = cv2.matchTemplate(
                        cv2.resize(live_img, (200, 200)),
                        cv2.resize(db_img, (200, 200)),
                        cv2.TM_CCOEFF_NORMED
                    )

                    _, max_val, _, _ = cv2.minMaxLoc(res)

                    if max_val > 0.60:
                        cursor.close()
                        conn.close()
                        return f"Registration Failed: Yeh Chehra Pehle Se '{db_name}' Ke Naam Se Registered Hai!", 400

            # Save image
            filename = f"{student_code}.png"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)

            with open(filepath, "wb") as f:
                f.write(image_bytes)

        except Exception as e:
            cursor.close()
            conn.close()
            return f"Error matrix operations failed processing profiles: {str(e)}", 500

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
        cursor.execute("UPDATE students SET name=%s, student_code=%s, department=%s WHERE id=%s", (name, student_code, department, id))
        conn.commit()
        cursor.close()
        conn.close()
        return redirect('/dashboard')

    cursor.execute("SELECT * FROM students WHERE id=%s", (id,))
    student = cursor.fetchone()
    cursor.close()
    conn.close()
    return render_template('edit_student.html', student=student)

@app.route('/delete-student/<int:id>')
def delete_student(id):
    if not is_admin_logged_in(): 
        return redirect('/admin')
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT image FROM students WHERE id=%s", (id,))
    student = cursor.fetchone()
    if student and os.path.exists(os.path.join(app.config['UPLOAD_FOLDER'], student[0])):
        try: os.remove(os.path.join(app.config['UPLOAD_FOLDER'], student[0]))
        except OSError: pass
    cursor.execute("DELETE FROM attendance WHERE student_id=%s", (id,))
    cursor.execute("DELETE FROM students WHERE id=%s", (id,))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect('/dashboard')

# ==========================================================
# PUBLIC FREE GATEWAYS LAYERS (No Admin Auth Needed)
# ==========================================================

# 🆕 FIXED MANDATORY GATEWAY: Render dynamic live camera attendance screen template
@app.route('/attendance')
def attendance():
    return render_template('attendance.html')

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
            return "NO MATCH: Processing extraction error image validation"

        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Ensure structural tables data base is updated dynamically
        initialize_daily_absent_sheet(cursor, conn)
        
        cursor.execute("SELECT id, name, image FROM students")
        registered_students = cursor.fetchall()
        matched_student_id, matched_student_name, best_match_val = None, None, 0.0

        for student in registered_students:
            s_id, s_name, s_img_name = student[0], student[1], student[2]
            db_img_path = os.path.join(app.config['UPLOAD_FOLDER'], s_img_name)
            if os.path.exists(db_img_path):
                db_img = cv2.imread(db_img_path, cv2.IMREAD_GRAYSCALE)
                if db_img is None: continue
                
                res = cv2.matchTemplate(cv2.resize(live_img, (200, 200)), cv2.resize(db_img, (200, 200)), cv2.TM_CCOEFF_NORMED)
                _, max_val, _, _ = cv2.minMaxLoc(res)
                if max_val > 0.45 and max_val > best_match_val:
                    best_match_val, matched_student_id, matched_student_name = max_val, s_id, s_name

        if matched_student_id:
            today = datetime.now().strftime('%Y-%m-%d')
            cursor.execute("SELECT status FROM attendance WHERE student_id=%s AND attendance_date=%s", (matched_student_id, today))
            current_status = cursor.fetchone()

            if current_status and current_status[0] == 'Present':
                cursor.close()
                conn.close()
                return f"MATCH: {matched_student_name} Ki Attendance Pehle Se Marked Hai"

            # Transform database row status configurations from Absent to Present with local time stamps
            current_time = datetime.now().strftime('%H:%M:%S')
            cursor.execute("UPDATE attendance SET status='Present', attendance_time=%s WHERE student_id=%s AND attendance_date=%s", (current_time, matched_student_id, today))
            conn.commit()
            cursor.close()
            conn.close()
            return f"MATCH: {matched_student_name} Ki Attendance Mark Ho Gayi"

        cursor.close()
        conn.close()
        return "NO MATCH: Database Se Face Match Nahi Hua"
    except Exception as e:
        print("Detailed log trace exception catch execution error mapping:", str(e))
        return "Internal Server Error Exception Processing Data", 500

# ==========================================================
# ADMINISTRATIVE REPORTS LOGS VIEW ENGINE AND EXTRACTIONS
# ==========================================================
@app.route('/report')
def report():
    if not is_admin_logged_in(): 
        return redirect('/admin')
    
    start_date = request.args.get('start_date', '')
    end_date = request.args.get('end_date', '')
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    sql = """
        SELECT students.name, students.student_code, students.department,
               attendance.attendance_date, attendance.attendance_time, attendance.status
        FROM attendance
        INNER JOIN students ON attendance.student_id = students.id
    """
    
    conditions = []
    values = []
    if start_date:
        conditions.append("attendance.attendance_date >= %s")
        values.append(start_date)
    if end_date:
        conditions.append("attendance.attendance_date <= %s")
        values.append(end_date)
        
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
        
    sql += " ORDER BY attendance.attendance_date DESC, attendance.attendance_time DESC"
    
    cursor.execute(sql, tuple(values))
    reports = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('report.html', reports=reports, start_date=start_date, end_date=end_date)

@app.route('/download-report')
def download_report():
    if not is_admin_logged_in(): 
        return redirect('/admin')
    
    start_date = request.args.get('start_date', '')
    end_date = request.args.get('end_date', '')
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    sql = """
        SELECT students.name AS 'Student Name', students.student_code AS 'Student ID', 
               students.department AS 'Department', attendance.attendance_date AS 'Date', 
               attendance.attendance_time AS 'Time Log', attendance.status AS 'Status'
        FROM attendance
        INNER JOIN students ON attendance.student_id = students.id
    """
    conditions = []
    values = []
    if start_date:
        conditions.append("attendance.attendance_date >= %s")
        values.append(start_date)
    if end_date:
        conditions.append("attendance.attendance_date <= %s")
        values.append(end_date)
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
        
    sql += " ORDER BY attendance.attendance_date DESC"
    
    cursor.execute(sql, tuple(values))
    
    columns = [desc[0] for desc in cursor.description]
    data = cursor.fetchall()
    cursor.close()
    conn.close()
    
    # Parse dynamic matrices buffer channel
    df = pd.DataFrame(data, columns=columns)
    filename = f"Attendance_Report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    df.to_excel(filepath, index=False, engine='openpyxl')
    
    return send_from_directory(UPLOAD_FOLDER, filename, as_attachment=True)

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


# if __name__ == '__main__':
#     app.run(host='0.0.0.0', port=5001, debug=True)

if __name__ == '__main__':
    import os
    port = int(os.environ.get("PORT", 5001))
    app.run(host='0.0.0.0', port=port)
