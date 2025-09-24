import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import date, timedelta

# --- DB CONFIG ---
DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "",
    "database": "bookvault"
}

def db_connect():
    return mysql.connector.connect(**DB_CONFIG)

# ----------------- ADMIN -----------------
def get_admin(username):
    conn = db_connect(); cur = conn.cursor(dictionary=True)
    cur.execute("SELECT * FROM admins WHERE username=%s", (username,))
    row = cur.fetchone()
    cur.close(); conn.close()
    return row

def check_admin_login(username, password):
    admin = get_admin(username)
    return admin and check_password_hash(admin['password_hash'], password)

def create_admin(username, password):
    pw_hash = generate_password_hash(password)
    conn = db_connect(); cur = conn.cursor()
    cur.execute("INSERT INTO admins (username, password_hash) VALUES (%s,%s)",
                (username, pw_hash))
    conn.commit(); cur.close(); conn.close()

# ----------------- DASHBOARD -----------------
def dashboard_stats():
    conn = db_connect(); cur = conn.cursor(dictionary=True)
    cur.execute("SELECT COUNT(*) AS total_books FROM books")
    total_books = cur.fetchone()['total_books']
    cur.execute("SELECT COUNT(*) AS borrowed_books FROM books WHERE status='borrowed'")
    borrowed_books = cur.fetchone()['borrowed_books']
    cur.execute("SELECT COUNT(*) AS total_borrowers FROM borrowers")
    total_borrowers = cur.fetchone()['total_borrowers']
    cur.close(); conn.close()
    return total_books, borrowed_books, total_borrowers

def get_overdue_transactions():
    today = date.today()
    conn = db_connect(); cur = conn.cursor(dictionary=True)
    cur.execute("""SELECT t.*, b.title AS book_title, br.name AS borrower_name
                   FROM transactions t
                   JOIN books b ON t.book_id=b.id
                   JOIN borrowers br ON t.borrower_id=br.id
                   WHERE t.due_date < %s AND t.return_date IS NULL""", (today,))
    rows = cur.fetchall()
    cur.close(); conn.close()
    return rows

# ----------------- BOOKS -----------------
def list_books(q=None, status=None):
    conn = db_connect(); cur = conn.cursor(dictionary=True)
    sql = "SELECT * FROM books WHERE 1=1 "
    params = []
    if q:
        like = f"%{q}%"
        sql += " AND (title LIKE %s OR author LIKE %s OR isbn LIKE %s OR category LIKE %s)"
        params += [like, like, like, like]
    if status:
        sql += " AND status=%s"
        params.append(status)
    cur.execute(sql, tuple(params))
    rows = cur.fetchall()
    cur.close(); conn.close()
    return rows

def add_book(title, author, isbn, category, publisher=None, year=None):
    conn = db_connect(); cur = conn.cursor()
    cur.execute("""INSERT INTO books (title, author, isbn, category, publisher, published_year)
                   VALUES (%s,%s,%s,%s,%s,%s)""",
                (title, author, isbn, category, publisher, year))
    conn.commit(); cur.close(); conn.close()

def delete_book(book_id):
    conn = db_connect(); cur = conn.cursor()
    cur.execute("DELETE FROM books WHERE id=%s", (book_id,))
    conn.commit(); cur.close(); conn.close()

# ----------------- BORROWERS -----------------
def list_borrowers():
    conn = db_connect(); cur = conn.cursor(dictionary=True)
    cur.execute("SELECT * FROM borrowers ORDER BY registration_date DESC")
    rows = cur.fetchall()
    cur.close(); conn.close()
    return rows

def add_borrower(name, unique_id, contact=None, reg_date=None):
    if not reg_date:
        reg_date = date.today()
    conn = db_connect(); cur = conn.cursor()
    cur.execute("""INSERT INTO borrowers (name, unique_id, contact, registration_date)
                   VALUES (%s,%s,%s,%s)""", (name, unique_id, contact, reg_date))
    conn.commit(); cur.close(); conn.close()

def delete_borrower(borrower_id):
    conn = db_connect(); cur = conn.cursor()
    cur.execute("DELETE FROM borrowers WHERE id=%s", (borrower_id,))
    conn.commit(); cur.close(); conn.close()

# ----------------- TRANSACTIONS -----------------
def list_transactions():
    conn = db_connect(); cur = conn.cursor(dictionary=True)
    cur.execute("""SELECT t.*, b.title AS book_title, br.name AS borrower_name
                   FROM transactions t
                   JOIN books b ON t.book_id=b.id
                   JOIN borrowers br ON t.borrower_id=br.id
                   ORDER BY t.borrow_date DESC""")
    rows = cur.fetchall()
    cur.close(); conn.close()
    return rows

def borrow_book(borrower_id, book_id, days=14):
    borrow_date = date.today()
    due_date = borrow_date + timedelta(days=days)
    conn = db_connect(); cur = conn.cursor()
    cur.execute("""INSERT INTO transactions (borrower_id, book_id, borrow_date, due_date)
                   VALUES (%s,%s,%s,%s)""",
                (borrower_id, book_id, borrow_date, due_date))
    cur.execute("UPDATE books SET status='borrowed' WHERE id=%s", (book_id,))
    conn.commit(); cur.close(); conn.close()

def return_book(transaction_id):
    today = date.today()
    conn = db_connect(); cur = conn.cursor(dictionary=True)
    cur.execute("SELECT * FROM transactions WHERE id=%s", (transaction_id,))
    tr = cur.fetchone()
    if not tr:
        cur.close(); conn.close()
        return None
    if tr['return_date']:
        cur.close(); conn.close()
        return "Already returned"
    late_days = (today - tr['due_date']).days if today > tr['due_date'] else 0
    late_fee = round(late_days * 10, 2) if late_days > 0 else 0.00
    cur2 = conn.cursor()
    cur2.execute("UPDATE transactions SET return_date=%s, late_fee=%s WHERE id=%s",
                 (today, late_fee, transaction_id))
    cur2.execute("UPDATE books SET status='available' WHERE id=%s", (tr['book_id'],))
    conn.commit()
    cur2.close(); cur.close(); conn.close()
    return late_fee