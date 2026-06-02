import mysql.connector

# Database Connection
db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="",          # MySQL password here
    database="attendance_system"
)

# Cursor
cursor = db.cursor()

# Test Connection
try:
    if db.is_connected():
        print("MySQL Database Connected Successfully")
except Exception as e:
    print("Database Connection Error")
    print(e)
