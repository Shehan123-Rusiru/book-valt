from flask_mysqldb import MySQL
import MySQLdb
import MySQLdb.cursors
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import date

mysql = MySQL()

def init_db(app):
    mysql.init_app(app)

def create_tables():
    cur = mysql.connection.cursor()
    # books
    cur.execute("""
    CREATE TABLE IF NOT EXISTS books (
      id INT AUTO_INCREMENT PRIMARY KEY,
      title VARCHAR(255) NOT NULL,
      author VARCHAR(255) NOT NULL,
      isbn VARCHAR(100) NOT NULL UNIQUE,
      category VARCHAR(100) NOT NULL,
      publisher VARCHAR(255),
      published_year INT,
      status ENUM('available', 'borrowed', 'reserved') DEFAULT 'available',
      cover_image VARCHAR(255)
    ) ENGINE=InnoDB;
    """)
    # borrowers
    cur.execute("""
    CREATE TABLE IF NOT EXISTS borrowers (
      id INT AUTO_INCREMENT PRIMARY KEY,
      name VARCHAR(255) NOT NULL,
      unique_id VARCHAR(100) NOT NULL UNIQUE,
      contact VARCHAR(100),
      registration_date DATE
    ) ENGINE=InnoDB;
    """)
    # transactions
    cur.execute("""
    CREATE TABLE IF NOT EXISTS transactions (
      id INT AUTO_INCREMENT PRIMARY KEY,
      borrower_id INT NOT NULL,
      book_id INT NOT NULL,
      borrow_date DATE NOT NULL,
      due_date DATE NOT NULL,
      return_date DATE DEFAULT NULL,
      late_fee DECIMAL(8,2) DEFAULT 0.00,
      FOREIGN KEY (borrower_id) REFERENCES borrowers(id) ON DELETE CASCADE,
      FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE
    ) ENGINE=InnoDB;
    """)
    # admins
    cur.execute("""
    CREATE TABLE IF NOT EXISTS admins (
      id INT AUTO_INCREMENT PRIMARY KEY,
      username VARCHAR(100) UNIQUE,
      password_hash VARCHAR(255)
    ) ENGINE=InnoDB;
    """)
    mysql.connection.commit()
    cur.close()

def create_admin_if_missing(username='admin', password='admin123'):
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cur.execute("SELECT * FROM admins LIMIT 1")
    one = cur.fetchone()
    if not one:
        pw_hash = generate_password_hash(password)
        cur.execute("INSERT INTO admins (username, password_hash) VALUES (%s, %s)", (username, pw_hash))
        mysql.connection.commit()
    cur.close()

# small helper to compute overdue items
def get_overdue_transactions():
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cur.execute("""
        SELECT t.*, b.title AS book_title, br.name AS borrower_name
        FROM transactions t
        JOIN books b ON t.book_id = b.id
        JOIN borrowers br ON t.borrower_id = br.id
        WHERE t.return_date IS NULL AND t.due_date < CURDATE()
    """)
    rows = cur.fetchall()
    cur.close()
    return rows