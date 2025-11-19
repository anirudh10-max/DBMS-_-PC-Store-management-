"""
PC Store Management System - Main Application (patched)
File: main.py
Run this file to start the application

Changes:
- execute_procedure now returns {'results': [...], 'out_params': (...) }
  so OUT parameters are accessible in a stable way.
- set_current_customer now safely converts IDs to int and logs debug trace.
- get_dashboard_stats adapted to new execute_procedure return format.
Everything else left intact from your original file.
"""

import tkinter as tk
from tkinter import ttk, messagebox
import mysql.connector
from datetime import datetime
import sys
import time

# Database Configuration
DB_CONFIG = {
    'host': 'localhost',
    'user': 'anirudh10',          # Update to your MySQL user
    'password': 'MyNewPass',      # Update to your MySQL password
    'database': 'pc_store',
    'autocommit': True
}

class DatabaseConnection:
    """Singleton database connection manager"""
    _instance = None
    _connection = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(DatabaseConnection, cls).__new__(cls)
        return cls._instance

    def connect(self):
        """Establish or re-establish database connection (with retry)"""
        try:
            if self._connection is None or not self._connection.is_connected():
                self._connection = mysql.connector.connect(**DB_CONFIG)
            return self._connection
        except mysql.connector.Error:
            time.sleep(0.3)
            self._connection = mysql.connector.connect(**DB_CONFIG)
            return self._connection

    def _ensure(self):
        """Ensure live connection before operations"""
        try:
            if self._connection is None or not self._connection.is_connected():
                self._connection = mysql.connector.connect(**DB_CONFIG)
        except mysql.connector.Error:
            self._connection = mysql.connector.connect(**DB_CONFIG)

    def get_cursor(self):
        """Get database cursor (dict)"""
        self._ensure()
        return self._connection.cursor(dictionary=True)

    def execute_query(self, query, params=None):
        """Execute SELECT query"""
        self._ensure()
        cursor = self.get_cursor()
        try:
            cursor.execute(query, params or ())
            return cursor.fetchall()
        except mysql.connector.Error as err:
            messagebox.showerror("Query Error", str(err))
            return []
        finally:
            cursor.close()

    def execute_procedure(self, proc_name, params=None):
        """
        Execute stored procedure and collect result sets.

        Returns a dict:
            {
                'results': [ <rows from each stored_result()> ],
                'out_params': <tuple returned by cursor.callproc(...)>
            }

        Note: mysql.connector's cursor.callproc(...) returns the full parameter tuple
        with OUT params replaced in-place — capturing that tuple gives a stable way
        to get OUT parameters instead of relying on SELECT @_sp_... session vars.
        """
        self._ensure()
        cursor = self.get_cursor()
        try:
            # Ensure params is a list/tuple (mysql connector expects a sequence)
            params_seq = tuple(params) if params is not None else tuple()
            # callproc returns the modified sequence (tuple) with OUT params filled
            returned_params = cursor.callproc(proc_name, params_seq)
            results = []
            # collect any resultsets
            for result in cursor.stored_results():
                results.append(result.fetchall())
            # commit changes if any
            try:
                self._connection.commit()
            except Exception:
                pass
            return {'results': results, 'out_params': returned_params}
        except mysql.connector.Error as err:
            messagebox.showerror("Procedure Error", str(err))
            return {'results': [], 'out_params': tuple()}
        finally:
            cursor.close()

    def close(self):
        """Close database connection"""
        if self._connection and self._connection.is_connected():
            self._connection.close()

class PCStoreApp:
    """Main Application Window"""

    def __init__(self, root):
        self.root = root
        self.root.title("PC Store Management System")
        try:
            self.root.state('zoomed')  # Windows
        except Exception:
            self.root.geometry("1280x800")  # Fallback

        # Initialize database
        self.db = DatabaseConnection()
        self.db.connect()

        # Session state
        self.current_customer_id = None
        self.admin_authenticated = False

        # UI
        self.setup_styles()
        self.create_menu()
        self.create_main_layout()
        self.create_shortcuts()
        self.show_home_screen()

        # Handle window close
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def debug(self, *args):
        # simple debug helper; you can later switch this to logging if you like
        print("[DEBUG]", *args)

    def setup_styles(self):
        """Configure ttk styles"""
        style = ttk.Style()
        try:
            style.theme_use('clam')
        except Exception:
            pass
        style.configure('Title.TLabel', font=('Arial', 24, 'bold'), foreground='#2c3e50')
        style.configure('Heading.TLabel', font=('Arial', 14, 'bold'), foreground='#34495e')
        style.configure('Info.TLabel', font=('Arial', 10), foreground='#7f8c8d')
        style.configure('Price.TLabel', font=('Arial', 12, 'bold'), foreground='#27ae60')
        style.configure('Primary.TButton', font=('Arial', 10, 'bold'))
        style.configure('Success.TButton', font=('Arial', 10, 'bold'))
        style.configure('Danger.TButton', font=('Arial', 10, 'bold'))

    def create_menu(self):
        """Create menu bar with Home and sections"""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)

        # Home
        home_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Home", menu=home_menu)
        home_menu.add_command(label="Go to Home", accelerator="Ctrl+H", command=self.show_home_screen)

        # Customer Menu
        customer_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Customer", menu=customer_menu)
        customer_menu.add_command(label="Login/Register", command=self.show_customer_login)
        customer_menu.add_command(label="My Profile", command=self.show_customer_profile)
        customer_menu.add_command(label="My Orders", command=self.show_customer_orders)
        customer_menu.add_separator()
        customer_menu.add_command(label="Logout", command=self.customer_logout)

        # Products Menu
        products_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Products", menu=products_menu)
        products_menu.add_command(label="Browse Products", command=self.show_products_browse)
        products_menu.add_command(label="Custom PC Builder", command=self.show_pc_builder)
        products_menu.add_command(label="Check Stock", command=self.show_stock_checker)

        # Admin Menu (guarded)
        admin_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Admin", menu=admin_menu)
        admin_menu.add_command(label="Dashboard", command=self.show_admin_dashboard)
        admin_menu.add_command(label="Inventory Management", command=self.show_inventory_mgmt)
        admin_menu.add_command(label="Order Management", command=self.show_order_mgmt)
        admin_menu.add_command(label="Reports", command=self.show_reports)

        # Help Menu
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="About", command=self.show_about)
        help_menu.add_command(label="Exit", command=self.on_closing)

    def create_main_layout(self):
        """Create main layout with header, content, and status bar"""
        self.header_frame = ttk.Frame(self.root, relief='raised', padding=10)
        self.header_frame.pack(side='top', fill='x')

        ttk.Button(self.header_frame, text="Home", command=self.show_home_screen).pack(side='left')
        ttk.Label(self.header_frame, text="🖥️ PC STORE", style='Title.TLabel').pack(side='left', padx=20)

        self.user_label = ttk.Label(self.header_frame, text="Guest User", style='Info.TLabel')
        self.user_label.pack(side='right', padx=20)

        self.content_frame = ttk.Frame(self.root, padding=20)
        self.content_frame.pack(side='top', fill='both', expand=True)

        self.status_bar = ttk.Label(self.root, text="Ready", relief='sunken', anchor='w')
        self.status_bar.pack(side='bottom', fill='x')

    def create_shortcuts(self):
        """Keyboard shortcuts"""
        self.root.bind("<Control-h>", lambda e: self.show_home_screen())
        self.root.bind("<Escape>", lambda e: self.show_home_screen())

    def clear_content(self):
        """Clear main content area"""
        for widget in self.content_frame.winfo_children():
            widget.destroy()

    def update_status(self, message):
        """Update status bar"""
        self.status_bar.config(text=f"{datetime.now().strftime('%H:%M:%S')} - {message}")

    # ==================== SCREENS ====================

    def show_home_screen(self):
        """Display home/welcome screen"""
        self.clear_content()
        self.update_status("Home")
        welcome_frame = ttk.Frame(self.content_frame)
        welcome_frame.pack(pady=50)
        ttk.Label(welcome_frame, text="Welcome to PC Store", style='Title.TLabel').pack(pady=20)
        ttk.Label(welcome_frame, text="Your One-Stop Shop for Custom PC Builds", style='Heading.TLabel').pack(pady=10)

        actions_frame = ttk.Frame(self.content_frame)
        actions_frame.pack(pady=30)
        ttk.Button(actions_frame, text="Browse Products", width=20, command=self.show_products_browse, style='Primary.TButton').grid(row=0, column=0, padx=10, pady=10)
        ttk.Button(actions_frame, text="Build Custom PC", width=20, command=self.show_pc_builder, style='Primary.TButton').grid(row=0, column=1, padx=10, pady=10)
        ttk.Button(actions_frame, text="Customer Login", width=20, command=self.show_customer_login, style='Success.TButton').grid(row=1, column=0, padx=10, pady=10)
        ttk.Button(actions_frame, text="Admin Dashboard", width=20, command=self.show_admin_dashboard, style='Success.TButton').grid(row=1, column=1, padx=10, pady=10)

        stats = self.get_dashboard_stats()
        if stats:
            stats_frame = ttk.LabelFrame(self.content_frame, text="Store Statistics", padding=20)
            stats_frame.pack(pady=20)
            ttk.Label(stats_frame, text=f"Active Products: {stats.get('active_products', 0)}", style='Info.TLabel').grid(row=0, column=0, padx=20)
            ttk.Label(stats_frame, text=f"Total Orders: {stats.get('total_orders', 0)}", style='Info.TLabel').grid(row=0, column=1, padx=20)
            ttk.Label(stats_frame, text=f"Total Customers: {stats.get('total_customers', 0)}", style='Info.TLabel').grid(row=0, column=2, padx=20)

    # Customer
    def show_customer_login(self):
        from customer_module import CustomerModule
        self.clear_content()
        self.update_status("Customer • Login/Register")
        CustomerModule(self.content_frame, self)

    def show_customer_profile(self):
        if not self.current_customer_id:
            messagebox.showwarning("Not Logged In", "Please login to view profile")
            self.show_customer_login()
            return
        from customer_module import CustomerProfileView
        self.clear_content()
        self.update_status("Customer • Profile")
        CustomerProfileView(self.content_frame, self, self.current_customer_id)

    def show_customer_orders(self):
        if not self.current_customer_id:
            messagebox.showwarning("Not Logged In", "Please login to view orders")
            self.show_customer_login()
            return
        from customer_module import CustomerOrdersView
        self.clear_content()
        self.update_status("Customer • Orders")
        CustomerOrdersView(self.content_frame, self, self.current_customer_id)

    # Products
    def show_products_browse(self):
        from product_module import ProductBrowseModule
        self.clear_content()
        self.update_status("Products • Browse")
        ProductBrowseModule(self.content_frame, self)

    def show_pc_builder(self):
        from product_module import PCBuilderModule
        self.clear_content()
        self.update_status("Products • PC Builder")
        PCBuilderModule(self.content_frame, self)

    def show_stock_checker(self):
        from product_module import StockCheckerModule
        self.clear_content()
        self.update_status("Products • Stock Checker")
        StockCheckerModule(self.content_frame, self)

    # Admin (guarded)
    def require_admin(self):
        if self.admin_authenticated:
            return True
        AdminLoginDialog(self.root, on_success=lambda: setattr(self, "admin_authenticated", True))
        return self.admin_authenticated

    def show_admin_dashboard(self):
        if not self.require_admin(): return
        from admin_module import AdminDashboard
        self.clear_content()
        self.update_status("Admin • Dashboard")
        AdminDashboard(self.content_frame, self)

    def show_inventory_mgmt(self):
        if not self.require_admin(): return
        from admin_module import InventoryManagement
        self.clear_content()
        self.update_status("Admin • Inventory Management")
        InventoryManagement(self.content_frame, self)

    def show_order_mgmt(self):
        if not self.require_admin(): return
        from admin_module import OrderManagement
        self.clear_content()
        self.update_status("Admin • Order Management")
        OrderManagement(self.content_frame, self)

    def show_reports(self):
        if not self.require_admin(): return
        from admin_module import ReportsModule
        self.clear_content()
        self.update_status("Admin • Reports")
        ReportsModule(self.content_frame, self)

    def show_about(self):
        messagebox.showinfo(
            "About",
            "PC Store Management System\nVersion 1.1\n\nPython + Tkinter + MySQL"
        )

    # Helpers
    def get_dashboard_stats(self):
        res = self.db.execute_procedure('sp_get_dashboard_stats')
        if res and isinstance(res, dict):
            # results -> list of resultsets; we expect first resultset with one row (dict)
            results = res.get('results', [])
            if results and len(results) > 0 and len(results[0]) > 0:
                return results[0][0]
        else:
            # backward compatibility: older format returned list of resultsets directly
            if res and len(res) > 0:
                return res[0][0] if res[0] else {}
        return {}

    def customer_logout(self):
        self.current_customer_id = None
        self.user_label.config(text="Guest User")
        self.admin_authenticated = False
        self.show_home_screen()
        self.update_status("Logged out successfully")

    def set_current_customer(self, customer_id, customer_name):
        """
        Safely set current customer ID and update UI.
        Convert numeric-like IDs to int where possible to avoid 'None' or string issues.
        """
        parsed_id = None
        try:
            if customer_id is None or customer_id == '':
                parsed_id = None
            else:
                parsed_id = int(customer_id)
        except Exception:
            # sometimes OUT params come as strings; try to coerce
            try:
                parsed_id = int(str(customer_id).strip())
            except Exception:
                parsed_id = None

        self.current_customer_id = parsed_id
        # protect against None names
        display_name = customer_name or f"#{parsed_id}" if parsed_id else "Guest User"
        self.user_label.config(text=f"👤 {display_name}")
        self.update_status(f"Logged in as {display_name}")
        self.debug("set_current_customer ->", "id:", self.current_customer_id, "name:", customer_name)

    def on_closing(self):
        if messagebox.askokcancel("Quit", "Do you want to exit?"):
            self.db.close()
            self.root.destroy()

class AdminLoginDialog:
    """Modal admin login"""
    def __init__(self, parent, on_success):
        self.on_success = on_success
        self.result = False
        dlg = tk.Toplevel(parent)
        dlg.title("Admin Login")
        dlg.transient(parent)
        dlg.grab_set()
        ttk.Label(dlg, text="Username").grid(row=0, column=0, padx=8, pady=8)
        ttk.Label(dlg, text="Password").grid(row=1, column=0, padx=8, pady=8)
        self.u = tk.StringVar(); self.p = tk.StringVar()
        ttk.Entry(dlg, textvariable=self.u).grid(row=0, column=1, padx=8, pady=8)
        ttk.Entry(dlg, textvariable=self.p, show="*").grid(row=1, column=1, padx=8, pady=8)
        def ok():
            if self.u.get()=="admin" and self.p.get()=="admin123":
                self.result = True
                self.on_success()
                dlg.destroy()
            else:
                messagebox.showerror("Login failed", "Invalid admin credentials")
        ttk.Button(dlg, text="Login", command=ok).grid(row=2, column=0, columnspan=2, pady=10)

def main():
    root = tk.Tk()
    app = PCStoreApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
