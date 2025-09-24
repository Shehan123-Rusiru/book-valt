import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
import db_layer
from utils_reports import transactions_to_csv, transactions_to_pdf

# ------------------ Login ------------------
class LoginDialog:
    def __init__(self, parent):
        self.top = tk.Toplevel(parent)
        self.top.title("Admin Login")
        self.top.geometry("300x150")
        self.success = False

        tk.Label(self.top, text="Username").pack(pady=4)
        self.user_var = tk.StringVar()
        tk.Entry(self.top, textvariable=self.user_var).pack(fill="x", padx=10)

        tk.Label(self.top, text="Password").pack(pady=4)
        self.pw_var = tk.StringVar()
        tk.Entry(self.top, textvariable=self.pw_var, show="*").pack(fill="x", padx=10)

        tk.Button(self.top, text="Login", command=self.try_login).pack(pady=10)

        self.top.grab_set()
        parent.wait_window(self.top)

    def try_login(self):
        u, p = self.user_var.get().strip(), self.pw_var.get().strip()
        if db_layer.check_admin_login(u, p):
            self.success = True
            self.top.destroy()
        else:
            messagebox.showerror("Error", "Invalid credentials")

# ------------------ Main App ------------------
class BookVaultApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("BookVault - Library Management")
        self.geometry("950x600")

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True)

        # Tabs
        self.tab_dashboard = ttk.Frame(self.notebook)
        self.tab_books = ttk.Frame(self.notebook)
        self.tab_borrowers = ttk.Frame(self.notebook)
        self.tab_transactions = ttk.Frame(self.notebook)
        self.tab_reports = ttk.Frame(self.notebook)

        self.notebook.add(self.tab_dashboard, text="Dashboard")
        self.notebook.add(self.tab_books, text="Books")
        self.notebook.add(self.tab_borrowers, text="Borrowers")
        self.notebook.add(self.tab_transactions, text="Transactions")
        self.notebook.add(self.tab_reports, text="Reports")

        self.init_dashboard_tab()
        self.init_books_tab()
        self.init_borrowers_tab()
        self.init_transactions_tab()
        self.init_reports_tab()

    # ------------------ Dashboard ------------------
    def init_dashboard_tab(self):
        frame = self.tab_dashboard
        tk.Label(frame, text="Dashboard", font=("Arial", 16)).pack(pady=10)
        self.stats_label = tk.Label(frame, text="", justify="left")
        self.stats_label.pack(pady=5)

        tk.Label(frame, text="Overdue Books:", font=("Arial", 12)).pack(pady=5)
        self.overdue_list = tk.Listbox(frame, height=8, width=80)
        self.overdue_list.pack(padx=10, pady=5)

        tk.Button(frame, text="Refresh Dashboard", command=self.show_dashboard_stats).pack(pady=10)

        self.show_dashboard_stats()

    def show_dashboard_stats(self):
        total_books, borrowed_books, total_borrowers = db_layer.dashboard_stats()
        overdue = db_layer.get_overdue_transactions()
        self.stats_label.config(
            text=f"Total Books: {total_books}\n"
                 f"Borrowed Books: {borrowed_books}\n"
                 f"Total Borrowers: {total_borrowers}"
        )
        self.overdue_list.delete(0, "end")
        if overdue:
            for o in overdue:
                self.overdue_list.insert("end", f"{o['book_title']} — {o['borrower_name']} (due {o['due_date']})")
        else:
            self.overdue_list.insert("end", "No overdue items")

    # ------------------ Books ------------------
    def init_books_tab(self):
        frame = self.tab_books
        tk.Label(frame, text="Books", font=("Arial", 16)).pack(pady=10)

        # Search bar
        search_frame = tk.Frame(frame)
        search_frame.pack(fill="x", padx=10, pady=5)
        self.book_search_var = tk.StringVar()
        tk.Entry(search_frame, textvariable=self.book_search_var).pack(side="left", fill="x", expand=True)
        self.status_var = tk.StringVar()
        ttk.Combobox(search_frame, textvariable=self.status_var,
                     values=["", "available", "borrowed"]).pack(side="left", padx=5)
        tk.Button(search_frame, text="Search", command=self.refresh_books).pack(side="left")

        # Treeview
        cols = ("id", "title", "author", "isbn", "category", "status")
        self.books_tree = ttk.Treeview(frame, columns=cols, show="headings")
        for c in cols:
            self.books_tree.heading(c, text=c.title())
            self.books_tree.column(c, width=120)
        self.books_tree.pack(fill="both", expand=True, padx=10, pady=10)

        # Buttons
        btn_frame = tk.Frame(frame)
        btn_frame.pack(fill="x", pady=5)
        tk.Button(btn_frame, text="Add Book", command=self.add_book_dialog).pack(side="left", padx=5)
        tk.Button(btn_frame, text="Delete Selected", command=self.delete_book).pack(side="left", padx=5)

        self.refresh_books()

    def refresh_books(self):
        for row in self.books_tree.get_children():
            self.books_tree.delete(row)
        q = self.book_search_var.get().strip() or None
        status = self.status_var.get().strip() or None
        rows = db_layer.list_books(q, status)
        for r in rows:
            self.books_tree.insert("", "end",
                                   values=(r["id"], r["title"], r["author"],
                                           r["isbn"], r["category"], r["status"]))

    def add_book_dialog(self):
        dialog = tk.Toplevel(self)
        dialog.title("Add Book")
        fields = ["Title", "Author", "ISBN", "Category", "Publisher", "Year"]
        entries = {}
        for i, field in enumerate(fields):
            tk.Label(dialog, text=field).grid(row=i, column=0, sticky="w", padx=5, pady=5)
            ent = tk.Entry(dialog, width=40)
            ent.grid(row=i, column=1, padx=5, pady=5)
            entries[field.lower()] = ent
        def save():
            vals = {k: v.get().strip() for k,v in entries.items()}
            if not (vals["title"] and vals["author"] and vals["isbn"] and vals["category"]):
                messagebox.showerror("Error","Title, Author, ISBN, Category are required.")
                return
            db_layer.add_book(vals["title"], vals["author"], vals["isbn"], vals["category"],
                              vals.get("publisher") or None, vals.get("year") or None)
            dialog.destroy()
            self.refresh_books()
        tk.Button(dialog, text="Save", command=save).grid(row=len(fields), column=0, columnspan=2, pady=10)

    def delete_book(self):
        sel = self.books_tree.selection()
        if not sel: return
        book_id = self.books_tree.item(sel[0])["values"][0]
        if messagebox.askyesno("Confirm", "Delete selected book?"):
            db_layer.delete_book(book_id)
            self.refresh_books()

    # ------------------ Borrowers ------------------
    def init_borrowers_tab(self):
        frame = self.tab_borrowers
        tk.Label(frame, text="Borrowers", font=("Arial", 16)).pack(pady=10)

        cols = ("id", "name", "unique_id", "contact", "registration_date")
        self.borrowers_tree = ttk.Treeview(frame, columns=cols, show="headings")
        for c in cols:
            self.borrowers_tree.heading(c, text=c.title())
            self.borrowers_tree.column(c, width=150)
        self.borrowers_tree.pack(fill="both", expand=True, padx=10, pady=10)

        btn_frame = tk.Frame(frame)
        btn_frame.pack(fill="x", pady=5)
        tk.Button(btn_frame, text="Add Borrower", command=self.add_borrower_dialog).pack(side="left", padx=5)
        tk.Button(btn_frame, text="Delete Selected", command=self.delete_borrower).pack(side="left", padx=5)

        self.refresh_borrowers()

    def refresh_borrowers(self):
        for row in self.borrowers_tree.get_children():
            self.borrowers_tree.delete(row)
        rows = db_layer.list_borrowers()
        for r in rows:
            self.borrowers_tree.insert("", "end",
                values=(r["id"], r["name"], r["unique_id"], r["contact"], r["registration_date"]))

    def add_borrower_dialog(self):
        dialog = tk.Toplevel(self)
        dialog.title("Add Borrower")
        fields = ["Name", "Unique ID", "Contact"]
        entries = {}
        for i, field in enumerate(fields):
            tk.Label(dialog, text=field).grid(row=i, column=0, sticky="w", padx=5, pady=5)
            ent = tk.Entry(dialog, width=40)
            ent.grid(row=i, column=1, padx=5, pady=5)
            entries[field.lower().replace(" ","_")] = ent
        def save():
            vals = {k: v.get().strip() for k,v in entries.items()}
            if not (vals["name"] and vals["unique_id"]):
                messagebox.showerror("Error","Name and Unique ID are required.")
                return
            db_layer.add_borrower(vals["name"], vals["unique_id"], vals.get("contact"))
            dialog.destroy()
            self.refresh_borrowers()
        tk.Button(dialog, text="Save", command=save).grid(row=len(fields), column=0, columnspan=2, pady=10)

    def delete_borrower(self):
        sel = self.borrowers_tree.selection()
        if not sel: return
        borrower_id = self.borrowers_tree.item(sel[0])["values"][0]
        if messagebox.askyesno("Confirm", "Delete selected borrower?"):
            db_layer.delete_borrower(borrower_id)
            self.refresh_borrowers()

    # ------------------ Transactions ------------------
    def init_transactions_tab(self):
        frame = self.tab_transactions
        tk.Label(frame, text="Transactions", font=("Arial", 16)).pack(pady=10)

        cols = ("id", "book_title", "borrower_name", "borrow_date", "due_date", "return_date", "late_fee")
        self.trans_tree = ttk.Treeview(frame, columns=cols, show="headings")
        for c in cols:
            self.trans_tree.heading(c, text=c.replace("_"," ").title())
            self.trans_tree.column(c, width=120)
        self.trans_tree.pack(fill="both", expand=True, padx=10, pady=10)

        btn_frame = tk.Frame(frame)
        btn_frame.pack(fill="x", pady=5)
        tk.Button(btn_frame, text="Borrow Book", command=self.borrow_dialog).pack(side="left", padx=5)
        tk.Button(btn_frame, text="Return Selected", command=self.return_book).pack(side="left", padx=5)

        self.refresh_transactions()

    def refresh_transactions(self):
        for row in self.trans_tree.get_children():
            self.trans_tree.delete(row)
        rows = db_layer.list_transactions()
        for r in rows:
            self.trans_tree.insert("", "end",
                values=(r["id"], r["book_title"], r["borrower_name"],
                        r["borrow_date"], r["due_date"], r["return_date"], r.get("late_fee",0)))

    def borrow_dialog(self):
        dialog = tk.Toplevel(self)
        dialog.title("Borrow Book")

        tk.Label(dialog, text="Borrower").grid(row=0, column=0, padx=5, pady=5)
        borrowers = db_layer.list_borrowers()
        borrower_names = [f"{b['id']} - {b['name']}" for b in borrowers]
        borrower_var = tk.StringVar()
        ttk.Combobox(dialog, textvariable=borrower_var, values=borrower_names).grid(row=0, column=1, padx=5, pady=5)

        tk.Label(dialog, text="Book").grid(row=1, column=0, padx=5, pady=5)
        books = db_layer.list_books(status="available")
        book_names = [f"{b['id']} - {b['title']}" for b in books]
        book_var = tk.StringVar()
        ttk.Combobox(dialog, textvariable=book_var, values=book_names).grid(row=1, column=1, padx=5, pady=5)

        tk.Label(dialog, text="Days").grid(row=2, column=0, padx=5, pady=5)
        days_var = tk.IntVar(value=14)
        tk.Spinbox(dialog, from_=1, to=365, textvariable=days_var).grid(row=2, column=1, padx=5, pady=5)

        def borrow():
            if not borrower_var.get() or not book_var.get():
                messagebox.showerror("Error","Select borrower and book.")
                return
            borrower_id = int(borrower_var.get().split(" - ")[0])
            book_id = int(book_var.get().split(" - ")[0])
            db_layer.borrow_book(borrower_id, book_id, days_var.get())
            dialog.destroy()
            self.refresh_transactions()
            self.refresh_books()
        tk.Button(dialog, text="Borrow", command=borrow).grid(row=3, column=0, columnspan=2, pady=10)

    def return_book(self):
        sel = self.trans_tree.selection()
        if not sel: return
        tid = self.trans_tree.item(sel[0])["values"][0]
        fee = db_layer.return_book(tid)
        if fee is None:
            messagebox.showerror("Error","Transaction not found.")
        elif fee == "Already returned":
            messagebox.showinfo("Info","This book was already returned.")
        else:
            messagebox.showinfo("Returned", f"Book returned. Late fee: {fee}")
        self.refresh_transactions()
        self.refresh_books()

    # ------------------ Reports ------------------
    def init_reports_tab(self):
        frame = self.tab_reports
        tk.Label(frame, text="Reports", font=("Arial", 16)).pack(pady=10)
        tk.Button(frame, text="Export Transactions CSV", command=self.export_csv).pack(pady=5)
        tk.Button(frame, text="Export Transactions PDF", command=self.export_pdf).pack(pady=5)

    def export_csv(self):
        rows = db_layer.list_transactions()
        csv_buf = transactions_to_csv(rows)
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV","*.csv")])
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(csv_buf.getvalue())
            messagebox.showinfo("Export", f"Saved to {path}")

    def export_pdf(self):
        rows = db_layer.list_transactions()
        pdf_buf = transactions_to_pdf(rows)
        path = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF","*.pdf")])
        if path:
            with open(path, "wb") as f:
                f.write(pdf_buf.read())
            messagebox.showinfo("Export", f"Saved to {path}")

# ------------------ Run ------------------
if __name__ == "__main__":
    root = tk.Tk()
    root.withdraw()
    login = LoginDialog(root)
    if login.success:
        root.destroy()
        app = BookVaultApp()
        app.mainloop()
    else:
        root.destroy()
