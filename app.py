from flask import Flask, render_template, request, redirect, url_for, flash, session, send_file
from config import Config
from models import mysql, init_db, create_tables, create_admin_if_missing, get_overdue_transactions
import MySQLdb.cursors
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import date, timedelta, datetime
from utils_reports import transactions_to_csv, transactions_to_pdf
import io

app = Flask(__name__)
app.config.from_object(Config)
init_db(app)

with app.app_context():
    create_tables()
    create_admin_if_missing()  # creates default admin if none; change creds after first run

# ---------- Authentication ----------
def admin_required(f):
    from functools import wraps
    @wraps(f)
    def wrapped(*args, **kwargs):
        if 'admin' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return wrapped

@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username','').strip()
        password = request.form.get('password','').strip()
        cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cur.execute("SELECT * FROM admins WHERE username=%s", (username,))
        admin = cur.fetchone()
        cur.close()
        if admin and check_password_hash(admin['password_hash'], password):
            session['admin'] = admin['username']
            flash('Logged in successfully', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid credentials', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('admin', None)
    flash('Logged out', 'info')
    return redirect(url_for('login'))

# ---------- Dashboard ----------
@app.route('/dashboard')
@admin_required
def dashboard():
    # some stats
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cur.execute("SELECT COUNT(*) AS total_books FROM books")
    total_books = cur.fetchone()['total_books']
    cur.execute("SELECT COUNT(*) AS borrowed_books FROM books WHERE status='borrowed'")
    borrowed_books = cur.fetchone()['borrowed_books']
    cur.execute("SELECT COUNT(*) AS total_borrowers FROM borrowers")
    total_borrowers = cur.fetchone()['total_borrowers']
    cur.close()

    overdue = get_overdue_transactions()
    return render_template('dashboard.html',
                           total_books=total_books,
                           borrowed_books=borrowed_books,
                           total_borrowers=total_borrowers,
                           overdue=overdue)

# ---------- BOOKS ----------
@app.route('/books')
@admin_required
def list_books():
    q = request.args.get('q','').strip()
    filter_status = request.args.get('status','')
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    base = "SELECT * FROM books WHERE 1=1 "
    params = []
    if q:
        base += " AND (title LIKE %s OR author LIKE %s OR isbn LIKE %s OR category LIKE %s) "
        like = f"%{q}%"
        params.extend([like, like, like, like])
    if filter_status:
        base += " AND status=%s "
        params.append(filter_status)
    cur.execute(base, tuple(params))
    books = cur.fetchall()
    cur.close()
    return render_template('books.html', books=books, q=q, status=filter_status)

@app.route('/books/add', methods=['GET','POST'])
@admin_required
def add_book():
    if request.method == 'POST':
        form = request.form
        title = form.get('title','').strip()
        author = form.get('author','').strip()
        isbn = form.get('isbn','').strip()
        category = form.get('category','').strip()
        publisher = form.get('publisher','').strip() or None
        year = form.get('published_year') or None
        if not (title and author and isbn and category):
            flash('Please fill required fields', 'danger')
            return redirect(url_for('add_book'))
        cur = mysql.connection.cursor()
        try:
            cur.execute("""
                INSERT INTO books (title, author, isbn, category, publisher, published_year)
                VALUES (%s,%s,%s,%s,%s,%s)
            """, (title, author, isbn, category, publisher, year))
            mysql.connection.commit()
            flash('Book added', 'success')
        except Exception as e:
            mysql.connection.rollback()
            flash('Error adding book: ' + str(e), 'danger')
        finally:
            cur.close()
        return redirect(url_for('list_books'))
    return render_template('add_book.html')

@app.route('/books/delete/<int:book_id>', methods=['POST'])
@admin_required
def delete_book(book_id):
    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM books WHERE id=%s", (book_id,))
    mysql.connection.commit()
    cur.close()
    flash('Book deleted', 'info')
    return redirect(url_for('list_books'))

# ---------- BORROWERS ----------
@app.route('/borrowers')
@admin_required
def list_borrowers():
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cur.execute("SELECT * FROM borrowers ORDER BY registration_date DESC")
    borrowers = cur.fetchall()
    cur.close()
    return render_template('borrowers.html', borrowers=borrowers)

@app.route('/borrowers/add', methods=['GET','POST'])
@admin_required
def add_borrower():
    if request.method == 'POST':
        name = request.form.get('name','').strip()
        unique_id = request.form.get('unique_id','').strip()
        contact = request.form.get('contact','').strip() or None
        reg_date = request.form.get('registration_date') or date.today().isoformat()
        if not (name and unique_id):
            flash('Name and Unique ID required', 'danger')
            return redirect(url_for('add_borrower'))
        cur = mysql.connection.cursor()
        try:
            cur.execute("""
                INSERT INTO borrowers (name, unique_id, contact, registration_date)
                VALUES (%s,%s,%s,%s)
            """, (name, unique_id, contact, reg_date))
            mysql.connection.commit()
            flash('Borrower added', 'success')
        except Exception as e:
            mysql.connection.rollback()
            flash('Error: ' + str(e), 'danger')
        finally:
            cur.close()
        return redirect(url_for('list_borrowers'))
    return render_template('add_borrower.html')

# ---------- BORROW / RETURN ----------
@app.route('/transactions')
@admin_required
def transactions():
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cur.execute("""
        SELECT t.*, b.title AS book_title, br.name AS borrower_name, b.status
        FROM transactions t
        JOIN books b ON t.book_id=b.id
        JOIN borrowers br ON t.borrower_id=br.id
        ORDER BY t.borrow_date DESC
    """)
    rows = cur.fetchall()
    cur.close()
    return render_template('transactions.html', rows=rows)

@app.route('/borrow', methods=['GET','POST'])
@admin_required
def borrow():
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    if request.method == 'POST':
        borrower_id = request.form.get('borrower_id')
        book_id = request.form.get('book_id')
        days = int(request.form.get('days') or 14)
        if not borrower_id or not book_id:
            flash('Select borrower and book', 'danger')
            return redirect(url_for('borrow'))

        borrow_date = date.today()
        due_date = borrow_date + timedelta(days=days)
        try:
            # create transaction
            cur.execute("""
                INSERT INTO transactions (borrower_id, book_id, borrow_date, due_date)
                VALUES (%s,%s,%s,%s)
            """, (borrower_id, book_id, borrow_date, due_date))
            # update book status
            cur.execute("UPDATE books SET status='borrowed' WHERE id=%s", (book_id,))
            mysql.connection.commit()
            flash('Book borrowed', 'success')
        except Exception as e:
            mysql.connection.rollback()
            flash('Error borrowing book: ' + str(e), 'danger')
        finally:
            cur.close()
        return redirect(url_for('transactions'))

    # GET: show available books + borrowers
    cur.execute("SELECT id, name, unique_id FROM borrowers")
    borrowers = cur.fetchall()
    cur.execute("SELECT id, title, author FROM books WHERE status='available'")
    books = cur.fetchall()
    cur.close()
    return render_template('borrow.html', borrowers=borrowers, books=books)

@app.route('/return/<int:transaction_id>', methods=['POST'])
@admin_required
def return_book(transaction_id):
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # fetch transaction and compute late fees if any
        cur.execute("SELECT * FROM transactions WHERE id=%s", (transaction_id,))
        tr = cur.fetchone()
        if not tr:
            flash('Transaction not found', 'danger')
            return redirect(url_for('transactions'))
        if tr['return_date'] is not None:
            flash('Already returned', 'info')
            return redirect(url_for('transactions'))

        today = date.today()
        late_days = (today - tr['due_date']).days if today > tr['due_date'] else 0
        late_fee = 0.00
        if late_days > 0:
            # simple late fee: 0.50 per day (change as required)
            late_fee = round(late_days * 0.50, 2)

        # set return_date and late_fee
        cur.execute("UPDATE transactions SET return_date=%s, late_fee=%s WHERE id=%s",
                    (today, late_fee, transaction_id))
        # set book available
        cur.execute("UPDATE books SET status='available' WHERE id=%s", (tr['book_id'],))
        mysql.connection.commit()
        flash(f'Book returned. Late fee: {late_fee:.2f}', 'success')
    except Exception as e:
        mysql.connection.rollback()
        flash('Error during return: ' + str(e), 'danger')
    finally:
        cur.close()
    return redirect(url_for('transactions'))

# ---------- REPORTS ----------
@app.route('/reports', methods=['GET'])
@admin_required
def reports():
    # show options and quick stats
    return render_template('reports.html')

@app.route('/reports/export/transactions.csv')
@admin_required
def export_transactions_csv():
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cur.execute("""
        SELECT t.id, br.name AS borrower_name, b.title AS book_title,
               t.borrow_date, t.due_date, t.return_date, t.late_fee
        FROM transactions t
        JOIN borrowers br ON t.borrower_id = br.id
        JOIN books b ON t.book_id = b.id
        ORDER BY t.borrow_date DESC
    """)
    rows = cur.fetchall()
    cur.close()
    csv_buf = transactions_to_csv(rows)
    return send_file(io.BytesIO(csv_buf.getvalue().encode('utf-8')),
                     mimetype='text/csv',
                     as_attachment=True,
                     download_name='transactions.csv')

@app.route('/reports/export/transactions.pdf')
@admin_required
def export_transactions_pdf():
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cur.execute("""
        SELECT t.id, br.name AS borrower_name, b.title AS book_title,
               t.borrow_date, t.due_date, t.return_date, t.late_fee
        FROM transactions t
        JOIN borrowers br ON t.borrower_id = br.id
        JOIN books b ON t.book_id = b.id
        ORDER BY t.borrow_date DESC
    """)
    rows = cur.fetchall()
    cur.close()
    pdf_buffer = transactions_to_pdf(rows)
    return send_file(pdf_buffer, mimetype='application/pdf', as_attachment=True, download_name='transactions.pdf')

# ---------- Overdue API (for Cron/JS) ----------
@app.route('/api/overdue')
@admin_required
def api_overdue():
    rows = get_overdue_transactions()
    return {'overdue_count': len(rows), 'items': rows}

# ---------- Run ----------
if __name__ == '__main__':
    app.run(debug=True)