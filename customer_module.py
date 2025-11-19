"""
Customer Module - Login, Registration, Profile, Orders
File: customer_module.py (FIXED - Proper Rupee Symbol)

Changes:
- Password fields in registration (sha256 hashing)
- Email/Phone + Password login (replaces selection login)
- Deactivate account (soft-delete) button in profile
- Orders cancel uses sp_cancel_order(order_id, reason)
- Defensive parsing of execute_procedure results/out_params
- FIXED: All rupee symbols now show correctly as ₹ (not broken â‚¹)
"""

import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
import re
import hashlib


def _valid_email(s): return re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", s or "") is not None
def _valid_phone(s): return re.match(r"^[0-9]{7,15}$", s or "") is not None
def _valid_date(y,m,d):
    try:
        from datetime import date
        date(int(y), int(m), int(d)); return True
    except:
        return False


class CustomerModule:
    """Customer Login/Registration Module"""
    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        self.db = app.db
        self.create_ui()


    def create_ui(self):
        """Create login/registration UI"""
        ttk.Label(self.parent, text="Customer Login / Registration", style='Title.TLabel').pack(pady=20)
        notebook = ttk.Notebook(self.parent)
        notebook.pack(pady=20, padx=20, fill='both', expand=True)


        login_frame = ttk.Frame(notebook, padding=20)
        notebook.add(login_frame, text="Login")
        self.create_login_tab(login_frame)


        register_frame = ttk.Frame(notebook, padding=20)
        notebook.add(register_frame, text="Register")
        self.create_register_tab(register_frame)


    def create_login_tab(self, parent):
        """Create login form (email/phone + password)"""
        ttk.Label(parent, text="Login with Email or Phone", style='Heading.TLabel').pack(pady=10)
        frame = ttk.Frame(parent)
        frame.pack(pady=10)


        ttk.Label(frame, text="Email or Phone:").grid(row=0, column=0, padx=5, pady=5, sticky='w')
        self.login_identifier_var = tk.StringVar()
        ttk.Entry(frame, textvariable=self.login_identifier_var, width=36).grid(row=0, column=1, padx=5, pady=5)


        ttk.Label(frame, text="Password:").grid(row=1, column=0, padx=5, pady=5, sticky='w')
        self.login_password_var = tk.StringVar()
        ttk.Entry(frame, textvariable=self.login_password_var, show="*", width=36).grid(row=1, column=1, padx=5, pady=5)


        ttk.Button(frame, text="Login", command=self.login_customer_with_password, style='Success.TButton').grid(row=2, column=0, columnspan=2, pady=12)
        ttk.Label(parent, text="If you don't have an account, use the Register tab.", style='Info.TLabel').pack(pady=6)


    def login_customer_with_password(self):
        ident = (self.login_identifier_var.get() or "").strip()
        pw = (self.login_password_var.get() or "")


        if not ident or not pw:
            messagebox.showwarning("Missing", "Please enter email/phone and password")
            return


        q = """
        SELECT c.customer_id, CONCAT(c.first_name, ' ', c.last_name) AS name, c.password
        FROM customer c
        LEFT JOIN customer_email ce ON c.customer_id = ce.customer_id AND ce.is_primary = TRUE
        LEFT JOIN customer_phone cp ON c.customer_id = cp.customer_id AND cp.is_primary = TRUE
           WHERE ce.email = %s OR cp.phone = %s
        LIMIT 1
        """
        try:
            rec = self.db.execute_query(q, (ident, ident))
            row = rec[0] if rec else None
        except Exception as e:
            messagebox.showerror("Error", f"Login failed: {e}")
            return


        if not row:
            messagebox.showerror("Login failed", "No active account found for that email/phone")
            return


        stored_hash = (row.get('password') or "")
        given_hash = hashlib.sha256(pw.encode('utf-8')).hexdigest()
        if stored_hash == given_hash:
            cid = row.get('customer_id')
            name = row.get('name') or "Customer"
            self.app.set_current_customer(cid, name)
            messagebox.showinfo("Logged in", f"Welcome {name}")
            self.app.show_home_screen()
        else:
            messagebox.showerror("Login failed", "Invalid credentials")


    def create_register_tab(self, parent):
        """Create registration form with validation"""
        ttk.Label(parent, text="Register New Customer", style='Heading.TLabel').pack(pady=10)
        form_frame = ttk.Frame(parent)
        form_frame.pack(pady=10)


        # First Name
        ttk.Label(form_frame, text="First Name:*").grid(row=0, column=0, padx=5, pady=5, sticky='w')
        self.first_name_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=self.first_name_var, width=30).grid(row=0, column=1, padx=5, pady=5)


        # Middle Name
        ttk.Label(form_frame, text="Middle Name:").grid(row=1, column=0, padx=5, pady=5, sticky='w')
        self.middle_name_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=self.middle_name_var, width=30).grid(row=1, column=1, padx=5, pady=5)


        # Last Name
        ttk.Label(form_frame, text="Last Name:*").grid(row=2, column=0, padx=5, pady=5, sticky='w')
        self.last_name_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=self.last_name_var, width=30).grid(row=2, column=1, padx=5, pady=5)


        # Date of Birth
        ttk.Label(form_frame, text="Date of Birth:").grid(row=3, column=0, padx=5, pady=5, sticky='w')
        dob_frame = ttk.Frame(form_frame)
        dob_frame.grid(row=3, column=1, padx=5, pady=5, sticky='w')
        self.dob_year_var = tk.StringVar()
        self.dob_month_var = tk.StringVar()
        self.dob_day_var = tk.StringVar()
        ttk.Label(dob_frame, text="YYYY:").pack(side='left', padx=2)
        ttk.Entry(dob_frame, textvariable=self.dob_year_var, width=6).pack(side='left', padx=2)
        ttk.Label(dob_frame, text="MM:").pack(side='left', padx=2)
        ttk.Entry(dob_frame, textvariable=self.dob_month_var, width=4).pack(side='left', padx=2)
        ttk.Label(dob_frame, text="DD:").pack(side='left', padx=2)
        ttk.Entry(dob_frame, textvariable=self.dob_day_var, width=4).pack(side='left', padx=2)


        # Email
        ttk.Label(form_frame, text="Email:*").grid(row=4, column=0, padx=5, pady=5, sticky='w')
        self.email_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=self.email_var, width=30).grid(row=4, column=1, padx=5, pady=5)


        # Phone
        ttk.Label(form_frame, text="Phone:*").grid(row=5, column=0, padx=5, pady=5, sticky='w')
        self.phone_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=self.phone_var, width=30).grid(row=5, column=1, padx=5, pady=5)


        # Password fields
        ttk.Label(form_frame, text="Password:*").grid(row=6, column=0, padx=5, pady=5, sticky='w')
        self.password_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=self.password_var, show='*', width=30).grid(row=6, column=1, padx=5, pady=5)


        ttk.Label(form_frame, text="Confirm Password:*").grid(row=7, column=0, padx=5, pady=5, sticky='w')
        self.confirm_password_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=self.confirm_password_var, show='*', width=30).grid(row=7, column=1, padx=5, pady=5)


        ttk.Label(form_frame, text="* Required fields", style='Info.TLabel').grid(row=8, column=0, columnspan=2, pady=10)
        ttk.Button(form_frame, text="Register", command=self.register_customer, style='Success.TButton').grid(row=9, column=0, columnspan=2, pady=12)


    def register_customer(self):
        """Register new customer with validation and password storage"""
        if not all([self.first_name_var.get(), self.last_name_var.get(), self.email_var.get(), self.phone_var.get()]):
            messagebox.showwarning("Missing Information", "Please fill all required fields")
            return


        if not _valid_email(self.email_var.get()):
            messagebox.showwarning("Invalid email", "Please enter a valid email address")
            return


        if not _valid_phone(self.phone_var.get()):
            messagebox.showwarning("Invalid phone", "Please enter 7-15 digits only")
            return


        # password validation
        pw = (self.password_var.get() or "")
        pw2 = (self.confirm_password_var.get() or "")
        if not pw:
            messagebox.showwarning("Missing password", "Please enter a password")
            return
        if pw != pw2:
            messagebox.showwarning("Password mismatch", "Passwords do not match")
            return
        if len(pw) < 6:
            messagebox.showwarning("Weak password", "Password should be at least 6 characters")
            return


        # Date validation
        if any([self.dob_year_var.get(), self.dob_month_var.get(), self.dob_day_var.get()]) and \
           not _valid_date(self.dob_year_var.get(), self.dob_month_var.get(), self.dob_day_var.get()):
            messagebox.showwarning("Invalid DOB", "Please enter a valid date (YYYY-MM-DD)")
            return


        # Prepare dob string
        dob = None
        if all([self.dob_year_var.get(), self.dob_month_var.get(), self.dob_day_var.get()]):
            dob = f"{self.dob_year_var.get()}-{self.dob_month_var.get().zfill(2)}-{self.dob_day_var.get().zfill(2)}"


        # Hash password (SHA-256 to match existing DB values)
        pw_hash = hashlib.sha256(pw.encode('utf-8')).hexdigest()


        # Call sp_register_customer with password
        try:
            args = [
                self.first_name_var.get(),
                self.middle_name_var.get() or None,
                self.last_name_var.get(),
                dob,
                self.email_var.get(),
                self.phone_var.get(),
                pw_hash,    # hashed password as IN param
                None        # OUT placeholder for customer_id
            ]
            res = self.db.execute_procedure('sp_register_customer', args)

            out = res.get('out_params') if isinstance(res, dict) else {}
            customer_id = None

            # out_params is a dictionary: {'sp_register_customer_arg1': value, ..., 'sp_register_customer_arg8': customer_id}
            # The last argument (arg8) is the OUT parameter with customer_id
            if isinstance(out, dict) and len(out) > 0:
                try:
                    # Get the last value from the dictionary (should be the OUT parameter)
                    customer_id = int(out.get('sp_register_customer_arg8', 0))
                except Exception:
                    # If that specific key doesn't work, try to find any integer value
                    for key, v in out.items():
                        try:
                            if v is not None and isinstance(v, int):
                                customer_id = v
                                break
                        except Exception:
                            pass


            if not customer_id:
                raise Exception(f"Registration did not return a new customer id. Response: {res}")


            messagebox.showinfo("Success", f"Registration successful! Your Customer ID is: {customer_id}")
            # Auto-login
            customer_name = f"{self.first_name_var.get()} {self.last_name_var.get()}"
            self.app.set_current_customer(int(customer_id), customer_name)
            self.app.show_home_screen()


        except Exception as e:
            messagebox.showerror("Error", f"Registration failed: {str(e)}")


class CustomerProfileView:
    """Customer Profile View"""
    def __init__(self, parent, app, customer_id):
        self.parent = parent
        self.app = app
        self.db = app.db
        self.customer_id = int(customer_id)
        self.create_ui()


    def create_ui(self):
        """Create profile UI"""
        ttk.Label(self.parent, text="My Profile", style='Title.TLabel').pack(pady=20)


        try:
            res = self.db.execute_procedure('sp_get_customer_profile', [self.customer_id])
            results = res.get('results') if isinstance(res, dict) else res
        except Exception as e:
            results = None


        if not results or len(results) < 1:
            ttk.Label(self.parent, text="Failed to load profile", style='Info.TLabel').pack()
            return


        customer = results[0][0] if results[0] else {}
        emails = results[1] if len(results) > 1 else []
        phones = results[2] if len(results) > 2 else []
        addresses = results[3] if len(results) > 3 else []


        # Scrollable frame
        canvas = tk.Canvas(self.parent)
        scrollbar = ttk.Scrollbar(self.parent, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)
        scrollable_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)


        # Customer Info
        info_frame = ttk.LabelFrame(scrollable_frame, text="Customer Information", padding=10)
        info_frame.pack(pady=10, padx=10, fill='x')


        info_text = f"""Customer ID: {customer.get('customer_id', 'N/A')}
Name: {customer.get('full_name', 'N/A')}
Date of Birth: {customer.get('dob', 'N/A')}
Loyalty Status: {customer.get('loyalty_status', 'N/A')}
Loyalty Discount: {customer.get('loyalty_discount_pct', 0)}%
Member Since: {str(customer.get('created_at', 'N/A'))[:10]}
Total Orders: {customer.get('total_orders', 0)}
Lifetime Value: ₹{(customer.get('lifetime_value') or 0):,.2f}"""


        ttk.Label(info_frame, text=info_text, justify='left').pack()


        # Emails
        email_frame = ttk.LabelFrame(scrollable_frame, text="Email Addresses", padding=10)
        email_frame.pack(pady=10, padx=10, fill='x')
        for email in emails:
            primary = " (Primary)" if email.get('is_primary') else ""
            ttk.Label(email_frame, text=f"• {email.get('email')}{primary}").pack(anchor='w', pady=2)


        # Phones
        phone_frame = ttk.LabelFrame(scrollable_frame, text="Phone Numbers", padding=10)
        phone_frame.pack(pady=10, padx=10, fill='x')
        for phone in phones:
            primary = " (Primary)" if phone.get('is_primary') else ""
            ttk.Label(phone_frame, text=f"• {phone.get('phone')}{primary}").pack(anchor='w', pady=2)


        # Addresses
        addr_frame = ttk.LabelFrame(scrollable_frame, text="Addresses", padding=10)
        addr_frame.pack(pady=10, padx=10, fill='x')
        if addresses:
            for addr in addresses:
                default = " (Default)" if addr.get('is_default') else ""
                label = addr.get('label', 'Address')
                addr_text = f"• {label}{default}:\n  {addr.get('full_address')}"
                ttk.Label(addr_frame, text=addr_text, wraplength=600).pack(anchor='w', pady=5)
        else:
            ttk.Label(addr_frame, text="No addresses saved").pack()


        # Add Address Button
        ttk.Button(scrollable_frame, text="Add New Address", command=self.add_address).pack(pady=10)


        # Deactivate account button
        ttk.Button(scrollable_frame, text="Deactivate Account", style='Danger.TButton', command=self.deactivate_account).pack(pady=10)


        canvas.pack(side="left", fill="both", expand=True, padx=10, pady=10)
        scrollbar.pack(side="right", fill="y")


    def add_address(self):
        """Open add address dialog"""
        AddAddressDialog(self.parent, self.app, self.customer_id)


    def deactivate_account(self):
        if not messagebox.askyesno("Confirm", "Deactivate your account? You will be logged out."):
            return
        try:
            # Try calling stored proc if exists, else fallback to UPDATE
            try:
                self.db.execute_procedure('sp_delete_customer', [self.customer_id, "Deactivated via UI"])
            except Exception:
                self.db.execute_update("UPDATE customer SET is_active = FALSE WHERE customer_id = %s", (self.customer_id,))
            messagebox.showinfo("Deactivated", "Your account has been deactivated.")
            self.app.customer_logout()
        except Exception as e:
            messagebox.showerror("Error", f"Could not deactivate account: {e}")


class AddAddressDialog:
    """Add address dialog"""
    def __init__(self, parent, app, customer_id):
        self.app = app
        self.customer_id = int(customer_id)
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("Add New Address")
        self.dialog.geometry("500x500")
        self.dialog.transient(parent)
        self.dialog.grab_set()
        self.create_ui()


    def create_ui(self):
        """Create address form"""
        ttk.Label(self.dialog, text="Add New Address", style='Heading.TLabel').pack(pady=10)
        form_frame = ttk.Frame(self.dialog)
        form_frame.pack(pady=20, padx=20, fill='both', expand=True)


        # Label
        ttk.Label(form_frame, text="Label:").grid(row=0, column=0, padx=5, pady=5, sticky='w')
        self.label_var = tk.StringVar(value="Home")
        ttk.Entry(form_frame, textvariable=self.label_var, width=30).grid(row=0, column=1, padx=5, pady=5)


        # Line 1
        ttk.Label(form_frame, text="Address Line 1:*").grid(row=1, column=0, padx=5, pady=5, sticky='w')
        self.line1_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=self.line1_var, width=30).grid(row=1, column=1, padx=5, pady=5)


        # Line 2
        ttk.Label(form_frame, text="Address Line 2:").grid(row=2, column=0, padx=5, pady=5, sticky='w')
        self.line2_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=self.line2_var, width=30).grid(row=2, column=1, padx=5, pady=5)


        # City
        ttk.Label(form_frame, text="City:*").grid(row=3, column=0, padx=5, pady=5, sticky='w')
        self.city_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=self.city_var, width=30).grid(row=3, column=1, padx=5, pady=5)


        # State
        ttk.Label(form_frame, text="State:*").grid(row=4, column=0, padx=5, pady=5, sticky='w')
        self.state_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=self.state_var, width=30).grid(row=4, column=1, padx=5, pady=5)


        # Pincode
        ttk.Label(form_frame, text="Pincode:*").grid(row=5, column=0, padx=5, pady=5, sticky='w')
        self.pincode_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=self.pincode_var, width=30).grid(row=5, column=1, padx=5, pady=5)


        # Country
        ttk.Label(form_frame, text="Country:*").grid(row=6, column=0, padx=5, pady=5, sticky='w')
        self.country_var = tk.StringVar(value="India")
        ttk.Entry(form_frame, textvariable=self.country_var, width=30).grid(row=6, column=1, padx=5, pady=5)


        # Default
        self.is_default_var = tk.BooleanVar()
        ttk.Checkbutton(form_frame, text="Set as default address", variable=self.is_default_var).grid(row=7, column=0, columnspan=2, pady=10)


        # Buttons
        btn_frame = ttk.Frame(self.dialog)
        btn_frame.pack(pady=10)
        ttk.Button(btn_frame, text="Save Address", command=self.save_address, style='Success.TButton').pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Cancel", command=self.dialog.destroy).pack(side='left', padx=5)


    def save_address(self):
        """Save address using stored procedure via execute_procedure"""
        if not all([self.line1_var.get(), self.city_var.get(), self.state_var.get(), self.pincode_var.get(), self.country_var.get()]):
            messagebox.showwarning("Missing Information", "Please fill all required fields")
            return


        try:
            args = [
                self.customer_id,
                self.label_var.get(),
                self.line1_var.get(),
                self.line2_var.get() or None,
                self.city_var.get(),
                self.state_var.get(),
                self.pincode_var.get(),
                self.country_var.get(),
                int(bool(self.is_default_var.get())),
                None  # OUT placeholder
            ]


            res = self.app.db.execute_procedure('sp_add_customer_address', args)
            out = res.get('out_params') if isinstance(res, dict) else {}
            address_id = None

            # out_params is a dictionary - extract the last parameter which should be the OUT parameter
            if isinstance(out, dict) and len(out) > 0:
                try:
                    # Get the last argument (arg10 for sp_add_customer_address)
                    address_id = int(out.get('sp_add_customer_address_arg10', 0))
                except Exception:
                    # If that doesn't work, try to find any integer value
                    for key, v in out.items():
                        try:
                            if v is not None and isinstance(v, int):
                                address_id = v
                                break
                        except Exception:
                            pass


            if not address_id:
                raise Exception("Address procedure did not return an id")


            messagebox.showinfo("Success", f"Address saved successfully! Address ID: {address_id}")
            self.dialog.destroy()
            # Refresh profile
            self.app.show_customer_profile()


        except Exception as e:
            messagebox.showerror("Error", f"Failed to save address: {str(e)}")


class CustomerOrdersView:
    """Customer Orders View with Cancel Order functionality"""
    def __init__(self, parent, app, customer_id):
        self.parent = parent
        self.app = app
        self.db = app.db
        self.customer_id = int(customer_id)
        self.create_ui()


    def create_ui(self):
        """Create orders view"""
        ttk.Label(self.parent, text="My Orders", style='Title.TLabel').pack(pady=20)


        try:
            res = self.db.execute_procedure('sp_get_customer_orders', [self.customer_id])
            results = res.get('results') if isinstance(res, dict) else res
            orders = results[0] if results and results[0] else []
        except Exception:
            # fallback to safe empty list if proc fails
            orders = []


        if not orders:
            ttk.Label(self.parent, text="No orders found", style='Info.TLabel').pack(pady=50)
            return


        # Orders tree
        tree_frame = ttk.Frame(self.parent)
        tree_frame.pack(pady=10, padx=20, fill='both', expand=True)


        columns = ('Order ID', 'Date', 'Status', 'Subtotal', 'Tax', 'Total', 'Balance', 'Warehouse')
        self.tree = ttk.Treeview(tree_frame, columns=columns, show='headings')


        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=100)


        for order in orders:
            # defensive numeric extraction
            try:
                subtotal = float(order.get('subtotal') or order.get('sub_total') or 0)
            except Exception:
                subtotal = 0.0
            try:
                tax = float(order.get('tax') or 0)
            except Exception:
                tax = 0.0
            try:
                total = float(order.get('total') or order.get('grand_total') or (subtotal + tax))
            except Exception:
                total = subtotal + tax
            try:
                balance = float(order.get('balance') or 0)
            except Exception:
                balance = 0.0


            self.tree.insert('', 'end', values=(
                order.get('order_id'),
                str(order.get('order_date'))[:16] if order.get('order_date') else '',
                order.get('status'),
                f"₹{subtotal:,.2f}",
                f"₹{tax:,.2f}",
                f"₹{total:,.2f}",
                f"₹{balance:,.2f}",
                order.get('warehouse_name') or order.get('warehouse') or 'N/A'
            ))


        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side='left', fill='both', expand=True)
        vsb.pack(side='right', fill='y')


        # Buttons
        btn_frame = ttk.Frame(self.parent)
        btn_frame.pack(pady=10)


        ttk.Button(btn_frame, text="View Details", command=self.view_details).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Cancel Order", command=self.cancel_selected, style='Danger.TButton').pack(side='left', padx=5)


    def view_details(self):
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("Select Order", "Please select an order")
            return
        item = self.tree.item(selection[0])
        order_id = item['values'][0]
        OrderDetailsDialog(self.parent, self.app, order_id)


    def cancel_selected(self):
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("Select Order", "Please select an order to cancel")
            return


        item = self.tree.item(selection[0])
        order_id = item['values'][0]
        status = item['values'][2]


        if status not in ['CART', 'PENDING', 'CONFIRMED', 'PROCESSING']:
            messagebox.showwarning("Cannot Cancel", f"Orders with status '{status}' cannot be cancelled")
            return


        if not messagebox.askyesno("Cancel Order", f"Are you sure you want to cancel Order #{order_id}?\n\nThis action cannot be undone."):
            return


        try:
            # pass reason as second param (many procs expect this)
            self.db.execute_procedure('sp_cancel_order', [int(order_id), "Cancelled by customer"])
            messagebox.showinfo("Success", f"Order #{order_id} has been cancelled successfully")
            # Refresh the view - call parent method if present, else just reload this view by recreating
            try:
                self.app.show_customer_orders()
            except Exception:
                # fallback: clear tree and reload
                for r in self.tree.get_children():
                    self.tree.delete(r)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to cancel order: {str(e)}")


class OrderDetailsDialog:
    """Order details dialog (used by both customer and admin)"""
    def __init__(self, parent, app, order_id):
        self.app = app
        self.order_id = int(order_id)
        self.dialog = tk.Toplevel(parent)
        self.dialog.title(f"Order Details - #{order_id}")
        self.dialog.geometry("800x600")
        self.dialog.transient(parent)
        self.load_and_display()


    def load_and_display(self):
        """Load and display order details"""
        try:
            res = self.app.db.execute_procedure('sp_get_order_details', [self.order_id])
            results = res.get('results') if isinstance(res, dict) else res
        except Exception:
            results = None


        if not results or len(results) < 1:
            messagebox.showerror("Error", "Failed to load order details")
            self.dialog.destroy()
            return


        order_info = results[0][0] if results[0] else {}
        order_lines = results[1] if len(results) > 1 else []
        payments = results[2] if len(results) > 2 else []


        # Title
        ttk.Label(self.dialog, text=f"Order #{self.order_id} Details", style='Title.TLabel').pack(pady=10)


        # Scrollable frame
        canvas = tk.Canvas(self.dialog)
        scrollbar = ttk.Scrollbar(self.dialog, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)
        scrollable_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)


        # Order info
        info_frame = ttk.LabelFrame(scrollable_frame, text="Order Information", padding=10)
        info_frame.pack(pady=10, padx=10, fill='x')


        info_text = f"""Order ID: {order_info.get('order_id', 'N/A')}
Customer: {order_info.get('customer_name', 'N/A')}
Loyalty Status: {order_info.get('loyalty_status', 'N/A')}
Order Date: {str(order_info.get('order_date', 'N/A'))[:16]}
Status: {order_info.get('status', 'N/A')}
Warehouse: {order_info.get('warehouse_name', 'N/A')}
Shipping Address: {order_info.get('shipping_address', 'N/A')}
Billing Address: {order_info.get('billing_address', 'N/A')}
Tracking Number: {order_info.get('tracking_number', 'N/A')}
Shipped Date: {str(order_info.get('shipped_date', 'N/A'))[:16] if order_info.get('shipped_date') else 'N/A'}
Delivered Date: {str(order_info.get('delivered_date', 'N/A'))[:16] if order_info.get('delivered_date') else 'N/A'}"""


        ttk.Label(info_frame, text=info_text, justify='left').pack()


        # Order lines
        lines_frame = ttk.LabelFrame(scrollable_frame, text="Order Items", padding=10)
        lines_frame.pack(pady=10, padx=10, fill='both', expand=True)


        columns = ('Product', 'Category', 'Quantity', 'Unit Price', 'Discount', 'Total')
        lines_tree = ttk.Treeview(lines_frame, columns=columns, show='headings', height=5)


        for col in columns:
            lines_tree.heading(col, text=col)
            lines_tree.column(col, width=100)


        for line in order_lines:
            try:
                unit_price = float(line.get('unit_price_at_order') or line.get('unit_price') or 0)
            except Exception:
                unit_price = 0.0
            try:
                qty = float(line.get('quantity') or line.get('qty') or 0)
            except Exception:
                qty = 0.0
            try:
                line_total = float(line.get('line_total') or (qty * unit_price))
            except Exception:
                line_total = qty * unit_price
            try:
                discount = float(line.get('line_discount') or 0)
            except Exception:
                discount = 0.0


            lines_tree.insert('', 'end', values=(
                line.get('product_name') or line.get('name'),
                line.get('category'),
                int(qty),
                f"₹{unit_price:,.2f}",
                f"₹{discount:,.2f}",
                f"₹{line_total:,.2f}"
            ))


        lines_tree.pack(fill='both', expand=True)


        # Financial summary
        finance_frame = ttk.LabelFrame(scrollable_frame, text="Financial Summary", padding=10)
        finance_frame.pack(pady=10, padx=10, fill='x')


        try:
            subtotal = float(order_info.get('subtotal') or 0)
        except Exception:
            subtotal = 0.0
        try:
            tax = float(order_info.get('tax') or 0)
        except Exception:
            tax = 0.0
        try:
            total = float(order_info.get('total') or 0)
        except Exception:
            total = subtotal + tax
        try:
            balance = float(order_info.get('balance') or 0)
        except Exception:
            balance = 0.0


        finance_text = f"""Subtotal: ₹{subtotal:,.2f}
Tax (GST): ₹{tax:,.2f}
Total: ₹{total:,.2f}
Balance Due: ₹{balance:,.2f}"""


        ttk.Label(finance_frame, text=finance_text, justify='left', font=('Arial', 10, 'bold')).pack()


        # Payments
        payment_frame = ttk.LabelFrame(scrollable_frame, text="Payment History", padding=10)
        payment_frame.pack(pady=10, padx=10, fill='x')


        if payments:
            pay_columns = ('Payment ID', 'Method', 'Amount', 'Date', 'Status', 'Ref')
            pay_tree = ttk.Treeview(payment_frame, columns=pay_columns, show='headings', height=3)


            for col in pay_columns:
                pay_tree.heading(col, text=col)
                pay_tree.column(col, width=100)


            for payment in payments:
                try:
                    amt = float(payment.get('amount') or 0)
                except Exception:
                    amt = 0.0
                pay_tree.insert('', 'end', values=(
                    payment.get('payment_id'),
                    payment.get('method'),
                    f"₹{amt:,.2f}",
                    str(payment.get('paid_at'))[:16] if payment.get('paid_at') else '',
                    payment.get('status'),
                    payment.get('txn_ref', 'N/A')
                ))


            pay_tree.pack(fill='both', expand=True)
        else:
            ttk.Label(payment_frame, text="No payments recorded", style='Info.TLabel').pack()


        canvas.pack(side="left", fill="both", expand=True, padx=10, pady=10)
        scrollbar.pack(side="right", fill="y")


        # Payment button (if unpaid and not cancelled)
        status = order_info.get('status', '').upper()
        unpaid = (balance > 0.01)
        if unpaid and status not in ['CANCELLED', 'DELIVERED']:
            def open_payment():
                from product_module import PaymentDialog
                PaymentDialog(self.dialog, self.app, self.order_id)
            ttk.Button(self.dialog, text="Make Payment", command=open_payment, style='Success.TButton').pack(pady=10)
        ttk.Button(self.dialog, text="Close", command=self.dialog.destroy).pack(pady=10)