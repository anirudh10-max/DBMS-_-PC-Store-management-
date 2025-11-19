"""
Admin Module - Dashboard, Inventory, Orders, Reports
File: admin_module.py
Patched: standardized execute_procedure usage and fixed fragile callproc + SELECT @_sp_* patterns
"""

import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime


def _parse_proc_results(res):
    """
    Helper to normalize execute_procedure output.
    Accepts either:
      - dict {'results': [...], 'out_params': (...)}
      - older list-of-resultsets format: [...]
    Returns (results_list, out_params_tuple)
    """
    if isinstance(res, dict):
        results = res.get('results', [])
        out_params = res.get('out_params', ())
        return results, out_params
    else:
        # assume older format: list of resultsets, no out params
        return (res or []), ()

class AdminDashboard:
    """Admin Dashboard with comprehensive statistics"""
    
    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        self.db = app.db
        
        self.create_ui()
    
    def create_ui(self):
        """Create dashboard UI with stats cards"""
        # Title
        ttk.Label(self.parent, text="📊 Admin Dashboard", 
                 style='Title.TLabel').pack(pady=20)
        
        try:
            # Execute stored procedure to get dashboard stats
            raw = self.db.execute_procedure('sp_get_dashboard_stats')
            results, out = _parse_proc_results(raw)
            
            if not results or len(results) < 1:
                ttk.Label(self.parent, text="Failed to load dashboard data", 
                         style='Info.TLabel').pack()
                return
            
            # Most SPs return multiple resultsets; defensive parsing:
            stats = results[0][0] if results and results[0] else {}
            recent_orders = results[1] if len(results) > 1 else []
            top_products = results[2] if len(results) > 2 else []
            
            # Create main container
            main_container = ttk.Frame(self.parent)
            main_container.pack(fill='both', expand=True, padx=20, pady=10)
            
            # Stats cards section
            stats_frame = ttk.LabelFrame(main_container, text="Key Metrics", padding=15)
            stats_frame.pack(fill='x', pady=(0, 10))
            
            # Define stat items with icons
            stat_items = [
                ("👥 Total Customers", stats.get('total_customers', 0), '#3498db'),
                ("📦 Total Orders", stats.get('total_orders', 0), '#9b59b6'),
                ("⏳ Pending Orders", stats.get('pending_orders', 0), '#f39c12'),
                ("🔄 Processing", stats.get('processing_orders', 0), '#e67e22'),
                ("🚚 Shipped Orders", stats.get('shipped_orders', 0), '#27ae60'),
                ("💰 Total Revenue", f"₹{float(stats.get('total_revenue', 0)):,.2f}", '#2ecc71'),
                ("⚠️ Low Stock Items", stats.get('low_stock_items', 0), '#e74c3c'),
                ("✅ Active Products", stats.get('active_products', 0), '#16a085'),
            ]
            
            # Create stat cards in grid
            row, col = 0, 0
            for label, value, color in stat_items:
                card = ttk.LabelFrame(stats_frame, text=label, padding=10)
                card.grid(row=row, column=col, padx=5, pady=5, sticky='ew')
                
                value_label = ttk.Label(card, text=str(value), 
                                       font=('Arial', 16, 'bold'))
                value_label.pack()
                
                # Configure column weights for responsive layout
                stats_frame.columnconfigure(col, weight=1)
                
                col += 1
                if col >= 4:
                    col = 0
                    row += 1
            
            # Create notebook for detailed views
            notebook = ttk.Notebook(main_container)
            notebook.pack(fill='both', expand=True, pady=10)
            
            # Recent Orders Tab
            orders_tab = ttk.Frame(notebook)
            notebook.add(orders_tab, text="📋 Recent Orders")
            self.create_recent_orders_view(orders_tab, recent_orders)
            
            # Top Products Tab
            products_tab = ttk.Frame(notebook)
            notebook.add(products_tab, text="🏆 Top Products")
            self.create_top_products_view(products_tab, top_products)
            
            # Quick Actions Tab
            actions_tab = ttk.Frame(notebook)
            notebook.add(actions_tab, text="⚡ Quick Actions")
            self.create_quick_actions(actions_tab)
            
        except Exception as e:
            messagebox.showerror("Dashboard Error", 
                               f"Failed to load dashboard: {str(e)}")
    
    def create_recent_orders_view(self, parent, recent_orders):
        """Create recent orders treeview"""
        ttk.Label(parent, text="Recent Orders (Last 10)", 
                 style='Heading.TLabel').pack(pady=10)
        
        # Treeview frame
        tree_frame = ttk.Frame(parent)
        tree_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Define columns
        columns = ('Order ID', 'Customer', 'Date', 'Status', 'Total', 'Warehouse')
        tree = ttk.Treeview(tree_frame, columns=columns, show='headings', height=10)
        
        # Configure columns
        column_widths = {'Order ID': 80, 'Customer': 150, 'Date': 120, 
                        'Status': 100, 'Total': 100, 'Warehouse': 150}
        
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=column_widths.get(col, 100))
        
        # Add data with status colors
        status_tags = {
            'PENDING': 'pending',
            'CONFIRMED': 'confirmed',
            'PROCESSING': 'processing',
            'SHIPPED': 'shipped',
            'DELIVERED': 'delivered',
            'CANCELLED': 'cancelled'
        }
        
        for order in (recent_orders or []):
            status = order.get('status', 'PENDING')
            tree.insert('', 'end', values=(
                order.get('order_id', 'N/A'),
                order.get('customer_name', 'N/A'),
                str(order.get('order_date', ''))[:16],
                status,
                f"₹{float(order.get('total', 0)):,.2f}",
                order.get('warehouse', 'N/A')
            ), tags=(status_tags.get(status, ''),))
        
        # Configure tag colors
        tree.tag_configure('pending', foreground='#f39c12')
        tree.tag_configure('confirmed', foreground='#3498db')
        tree.tag_configure('processing', foreground='#9b59b6')
        tree.tag_configure('shipped', foreground='#27ae60')
        tree.tag_configure('delivered', foreground='#2ecc71')
        tree.tag_configure('cancelled', foreground='#e74c3c')
        
        # Add scrollbars
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(tree_frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        
        tree.grid(row=0, column=0, sticky='nsew')
        vsb.grid(row=0, column=1, sticky='ns')
        hsb.grid(row=1, column=0, sticky='ew')
        
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)
        
        # Add double-click handler
        def on_double_click(event):
            selection = tree.selection()
            if selection:
                item = tree.item(selection[0])
                order_id = item['values'][0]
                self.view_order_details(order_id)
        
        tree.bind('<Double-1>', on_double_click)
    
    def create_top_products_view(self, parent, top_products):
        """Create top selling products view"""
        ttk.Label(parent, text="Top Selling Products (Last 30 Days)", 
                 style='Heading.TLabel').pack(pady=10)
        
        # Create frame for products
        products_frame = ttk.Frame(parent)
        products_frame.pack(fill='both', expand=True, padx=20, pady=10)
        
        if not top_products:
            ttk.Label(products_frame, text="No sales data available", 
                     style='Info.TLabel').pack(pady=50)
            return
        
        # Create product cards
        for idx, product in enumerate(top_products[:10], 1):
            # Product card
            card = ttk.LabelFrame(products_frame, padding=10)
            card.pack(fill='x', pady=5)
            
            # Rank badge
            rank_text = {1: "🥇", 2: "🥈", 3: "🥉"}.get(idx, f"#{idx}")
            ttk.Label(card, text=rank_text, 
                     font=('Arial', 16, 'bold')).pack(side='left', padx=10)
            
            # Product details
            details_frame = ttk.Frame(card)
            details_frame.pack(side='left', fill='both', expand=True)
            
            ttk.Label(details_frame, text=product.get('name', 'Unknown Product'),
                     font=('Arial', 11, 'bold')).pack(anchor='w')
            
            ttk.Label(details_frame, 
                     text=f"Category: {product.get('category', 'N/A')} | "
                          f"Units Sold: {product.get('units_sold', 0)} | "
                          f"Revenue: ₹{float(product.get('revenue', 0)):,.2f}",
                     style='Info.TLabel').pack(anchor='w')
    
    def create_quick_actions(self, parent):
        """Create quick actions panel"""
        ttk.Label(parent, text="Quick Actions", 
                 style='Heading.TLabel').pack(pady=10)
        
        # Actions frame
        actions_frame = ttk.Frame(parent)
        actions_frame.pack(pady=20)
        
        # Define quick actions
        actions = [
            ("📦 Receive Stock", self.quick_receive_stock),
            ("🔧 Assemble Products", self.quick_assemble),
            ("📊 Generate Report", self.quick_report),
            ("⚠️ Check Low Stock", self.check_low_stock),
            ("🔄 Refresh Dashboard", self.refresh_dashboard)
        ]
        
        for text, command in actions:
            ttk.Button(actions_frame, text=text, command=command,
                      width=20).pack(pady=5)
    
    def view_order_details(self, order_id):
        """Open order details dialog"""
        from customer_module import OrderDetailsDialog
        OrderDetailsDialog(self.parent, self.app, order_id)
    
    def quick_receive_stock(self):
        """Quick access to stock receipt"""
        self.app.show_inventory_mgmt()
    
    def quick_assemble(self):
        """Quick access to product assembly"""
        self.app.show_inventory_mgmt()
    
    def quick_report(self):
        """Quick access to reports"""
        self.app.show_reports()
    
    def check_low_stock(self):
        """Check low stock items"""
        self.app.show_inventory_mgmt()
    
    def refresh_dashboard(self):
        """Refresh dashboard data"""
        self.app.show_admin_dashboard()


class InventoryManagement:
    """Comprehensive Inventory Management Module"""
    
    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        self.db = app.db
        
        self.create_ui()
    
    def create_ui(self):
        """Create inventory management UI"""
        ttk.Label(self.parent, text="📦 Inventory Management", 
                 style='Title.TLabel').pack(pady=20)
        
        # Create notebook for different inventory functions
        notebook = ttk.Notebook(self.parent)
        notebook.pack(pady=10, padx=20, fill='both', expand=True)
        
        # Stock Receipt Tab
        receipt_frame = ttk.Frame(notebook, padding=20)
        notebook.add(receipt_frame, text="📥 Receive Stock")
        self.create_stock_receipt_tab(receipt_frame)
        
        # Product Assembly Tab
        assembly_frame = ttk.Frame(notebook, padding=20)
        notebook.add(assembly_frame, text="🔧 Assemble Products")
        self.create_assembly_tab(assembly_frame)
        
        # Low Stock Alerts Tab
        low_stock_frame = ttk.Frame(notebook, padding=20)
        notebook.add(low_stock_frame, text="⚠️ Low Stock Alerts")
        self.create_low_stock_tab(low_stock_frame)
        
        # Warehouse Report Tab
        report_frame = ttk.Frame(notebook, padding=20)
        notebook.add(report_frame, text="📊 Warehouse Report")
        self.create_warehouse_report_tab(report_frame)
        
        # Inventory Adjustments Tab
        adjust_frame = ttk.Frame(notebook, padding=20)
        notebook.add(adjust_frame, text="🔄 Adjustments")
        self.create_adjustments_tab(adjust_frame)
    
    def create_stock_receipt_tab(self, parent):
        """Create stock receipt form"""
        ttk.Label(parent, text="Receive Stock from Supplier", 
                 style='Heading.TLabel').pack(pady=10)
        
        # Form frame
        form_frame = ttk.Frame(parent)
        form_frame.pack(pady=20)
        
        # Supplier selection
        ttk.Label(form_frame, text="Supplier:*").grid(row=0, column=0, padx=5, pady=5, sticky='w')
        suppliers = self.db.execute_query(
            "SELECT supplier_id, name FROM supplier WHERE is_active = TRUE ORDER BY name"
        )
        self.supplier_var = tk.StringVar()
        supplier_combo = ttk.Combobox(form_frame, textvariable=self.supplier_var, 
                                     width=30, state='readonly')
        supplier_combo['values'] = [f"{s['supplier_id']}: {s['name']}" for s in suppliers]
        supplier_combo.grid(row=0, column=1, padx=5, pady=5)
        
        # Warehouse selection
        ttk.Label(form_frame, text="Warehouse:*").grid(row=1, column=0, padx=5, pady=5, sticky='w')
        warehouses = self.db.execute_query(
            "SELECT warehouse_id, name, city FROM warehouse WHERE is_active = TRUE ORDER BY name"
        )
        self.warehouse_var = tk.StringVar()
        warehouse_combo = ttk.Combobox(form_frame, textvariable=self.warehouse_var, 
                                      width=30, state='readonly')
        warehouse_combo['values'] = [f"{w['warehouse_id']}: {w['name']} ({w['city']})" 
                                     for w in warehouses]
        warehouse_combo.grid(row=1, column=1, padx=5, pady=5)
        
        # Component selection
        ttk.Label(form_frame, text="Component:*").grid(row=2, column=0, padx=5, pady=5, sticky='w')
        components = self.db.execute_query(
            "SELECT component_id, name, type, brand FROM component ORDER BY type, name"
        )
        self.component_var = tk.StringVar()
        component_combo = ttk.Combobox(form_frame, textvariable=self.component_var, 
                                      width=30, state='readonly')
        component_combo['values'] = [f"{c['component_id']}: {c['name']} ({c['type']})" 
                                     for c in components]
        component_combo.grid(row=2, column=1, padx=5, pady=5)
        
        # Quantity
        ttk.Label(form_frame, text="Quantity:*").grid(row=3, column=0, padx=5, pady=5, sticky='w')
        self.qty_var = tk.IntVar(value=1)
        qty_spinbox = ttk.Spinbox(form_frame, from_=1, to=10000, textvariable=self.qty_var, 
                                  width=28)
        qty_spinbox.grid(row=3, column=1, padx=5, pady=5)
        
        # Unit cost
        ttk.Label(form_frame, text="Unit Cost (₹):*").grid(row=4, column=0, padx=5, pady=5, sticky='w')
        self.cost_var = tk.DoubleVar(value=0.0)
        cost_entry = ttk.Entry(form_frame, textvariable=self.cost_var, width=30)
        cost_entry.grid(row=4, column=1, padx=5, pady=5)
        
        # Received by
        ttk.Label(form_frame, text="Received By:*").grid(row=5, column=0, padx=5, pady=5, sticky='w')
        self.received_by_var = tk.StringVar(value="Admin")
        ttk.Entry(form_frame, textvariable=self.received_by_var, 
                 width=30).grid(row=5, column=1, padx=5, pady=5)
        
        # Notes
        ttk.Label(form_frame, text="Notes:").grid(row=6, column=0, padx=5, pady=5, sticky='nw')
        self.notes_text = tk.Text(form_frame, width=35, height=3)
        self.notes_text.grid(row=6, column=1, padx=5, pady=5)
        
        # Buttons
        button_frame = ttk.Frame(form_frame)
        button_frame.grid(row=7, column=0, columnspan=2, pady=20)
        
        ttk.Button(button_frame, text="📥 Receive Stock", 
                  command=self.receive_stock, 
                  style='Success.TButton').pack(side='left', padx=5)
        ttk.Button(button_frame, text="Clear Form", 
                  command=self.clear_receipt_form).pack(side='left', padx=5)
        
        # Recent receipts
        ttk.Label(parent, text="Recent Stock Receipts", 
                 style='Heading.TLabel').pack(pady=(20, 10))
        self.create_recent_receipts_view(parent)
    
    def create_recent_receipts_view(self, parent):
        """Show recent stock receipts"""
        tree_frame = ttk.Frame(parent)
        tree_frame.pack(fill='both', expand=True, padx=10)
        
        columns = ('Receipt ID', 'Date', 'Supplier', 'Component', 'Qty', 'Cost', 'Total')
        self.receipts_tree = ttk.Treeview(tree_frame, columns=columns, 
                                          show='headings', height=6)
        
        for col in columns:
            self.receipts_tree.heading(col, text=col)
            self.receipts_tree.column(col, width=100)
        
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.receipts_tree.yview)
        self.receipts_tree.configure(yscrollcommand=vsb.set)
        
        self.receipts_tree.pack(side='left', fill='both', expand=True)
        vsb.pack(side='right', fill='y')
        
        self.load_recent_receipts()
    
    def load_recent_receipts(self):
        """Load recent receipts"""
        for item in self.receipts_tree.get_children():
            self.receipts_tree.delete(item)
        
        receipts = self.db.execute_query("""
            SELECT r.receipt_id, r.received_date, s.name as supplier_name,
                   c.name as component_name, r.quantity_received, 
                   r.unit_cost, (r.quantity_received * r.unit_cost) as total
            FROM stock_receipt r
            JOIN supplier s ON r.supplier_id = s.supplier_id
            JOIN component c ON r.component_id = c.component_id
            ORDER BY r.received_date DESC
            LIMIT 10
        """)
        
        for receipt in receipts:
            self.receipts_tree.insert('', 'end', values=(
                receipt['receipt_id'],
                str(receipt['received_date'])[:16],
                receipt['supplier_name'],
                receipt['component_name'],
                receipt['quantity_received'],
                f"₹{receipt['unit_cost']:,.2f}",
                f"₹{receipt['total']:,.2f}"
            ))
    
    def receive_stock(self):
        """Process stock receipt"""
        # Validation
        if not all([self.supplier_var.get(), self.warehouse_var.get(), 
                   self.component_var.get(), self.received_by_var.get()]):
            messagebox.showwarning("Missing Information", 
                                  "Please fill all required fields marked with *")
            return
        
        if self.qty_var.get() <= 0:
            messagebox.showwarning("Invalid Quantity", 
                                  "Quantity must be greater than 0")
            return
        
        if self.cost_var.get() < 0:
            messagebox.showwarning("Invalid Cost", 
                                  "Unit cost cannot be negative")
            return
        
        try:
            # Parse IDs
            supplier_id = int(self.supplier_var.get().split(':')[0])
            warehouse_id = int(self.warehouse_var.get().split(':')[0])
            component_id = int(self.component_var.get().split(':')[0])
            
            # Execute stored procedure via helper
            args = [
                supplier_id, warehouse_id, component_id,
                self.qty_var.get(), self.cost_var.get(),
                self.received_by_var.get(), None  # OUT placeholder
            ]
            
            raw = self.db.execute_procedure('sp_receive_stock', args)
            results, out = _parse_proc_results(raw)
            
            receipt_id = None
            if out:
                try:
                    receipt_id = int(out[-1])
                except Exception:
                    for v in out:
                        try:
                            receipt_id = int(v); break
                        except Exception:
                            pass
            
            # If stored proc returns a resultset with receipt info, handle that too
            if not receipt_id and results and results[0]:
                # try to extract from first row
                first_row = results[0][0] if results[0] else {}
                receipt_id = first_row.get('receipt_id') or first_row.get('id')
            
            if not receipt_id:
                # it's possible SP didn't return id but succeeded; still inform user
                messagebox.showinfo("Success", "✅ Stock received successfully!")
            else:
                messagebox.showinfo("Success", 
                                  f"✅ Stock received successfully!\nReceipt ID: {receipt_id}")
            
            # Clear form and reload receipts
            self.clear_receipt_form()
            self.load_recent_receipts()
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to receive stock: {str(e)}")
    
    def clear_receipt_form(self):
        """Clear receipt form"""
        self.supplier_var.set('')
        self.warehouse_var.set('')
        self.component_var.set('')
        self.qty_var.set(1)
        self.cost_var.set(0.0)
        self.received_by_var.set('Admin')
        self.notes_text.delete('1.0', tk.END)
    
    def create_assembly_tab(self, parent):
        """Create product assembly form"""
        ttk.Label(parent, text="Assemble Products from Components", 
                 style='Heading.TLabel').pack(pady=10)
        
        # Form frame
        form_frame = ttk.Frame(parent)
        form_frame.pack(pady=20)
        
        # Product selection
        ttk.Label(form_frame, text="Product:*").grid(row=0, column=0, padx=5, pady=5, sticky='w')
        products = self.db.execute_query(
            "SELECT product_id, name, category FROM product WHERE is_active = TRUE ORDER BY name"
        )
        self.product_var = tk.StringVar()
        product_combo = ttk.Combobox(form_frame, textvariable=self.product_var, 
                                    width=30, state='readonly')
        product_combo['values'] = [f"{p['product_id']}: {p['name']} ({p['category']})" 
                                   for p in products]
        product_combo.grid(row=0, column=1, padx=5, pady=5)
        product_combo.bind('<<ComboboxSelected>>', self.on_product_selected)
        
        # Warehouse selection
        ttk.Label(form_frame, text="Warehouse:*").grid(row=1, column=0, padx=5, pady=5, sticky='w')
        warehouses = self.db.execute_query(
            "SELECT warehouse_id, name, city FROM warehouse WHERE is_active = TRUE ORDER BY name"
        )
        self.asm_warehouse_var = tk.StringVar()
        warehouse_combo = ttk.Combobox(form_frame, textvariable=self.asm_warehouse_var, 
                                      width=30, state='readonly')
        warehouse_combo['values'] = [f"{w['warehouse_id']}: {w['name']} ({w['city']})" 
                                     for w in warehouses]
        warehouse_combo.grid(row=1, column=1, padx=5, pady=5)
        warehouse_combo.bind('<<ComboboxSelected>>', self.check_component_availability)
        
        # Quantity
        ttk.Label(form_frame, text="Quantity:*").grid(row=2, column=0, padx=5, pady=5, sticky='w')
        self.asm_qty_var = tk.IntVar(value=1)
        self.asm_qty_spinbox = ttk.Spinbox(form_frame, from_=1, to=100, 
                                           textvariable=self.asm_qty_var, width=28)
        self.asm_qty_spinbox.grid(row=2, column=1, padx=5, pady=5)
        self.asm_qty_spinbox.bind('<KeyRelease>', lambda e: self.check_component_availability())
        
        # Assembled by
        ttk.Label(form_frame, text="Assembled By:*").grid(row=3, column=0, padx=5, pady=5, sticky='w')
        self.asm_by_var = tk.StringVar(value="Assembly Team")
        ttk.Entry(form_frame, textvariable=self.asm_by_var, 
                 width=30).grid(row=3, column=1, padx=5, pady=5)
        
        # Component availability display
        self.availability_frame = ttk.LabelFrame(form_frame, text="Component Availability", 
                                                 padding=10)
        self.availability_frame.grid(row=4, column=0, columnspan=2, pady=10, sticky='ew')
        
        # Buttons
        button_frame = ttk.Frame(form_frame)
        button_frame.grid(row=5, column=0, columnspan=2, pady=20)
        
        self.assemble_button = ttk.Button(button_frame, text="🔧 Assemble Product", 
                                          command=self.assemble_product, 
                                          style='Success.TButton')
        self.assemble_button.pack(side='left', padx=5)
        
        ttk.Button(button_frame, text="Clear Form", 
                  command=self.clear_assembly_form).pack(side='left', padx=5)
    
    def on_product_selected(self, event=None):
        """Handle product selection"""
        self.check_component_availability()
    
    def check_component_availability(self, event=None):
        """Check if components are available for assembly"""
        # Clear availability display
        for widget in self.availability_frame.winfo_children():
            widget.destroy()
        
        if not self.product_var.get() or not self.asm_warehouse_var.get():
            ttk.Label(self.availability_frame, 
                     text="Select product and warehouse to check availability").pack()
            return
        
        try:
            product_id = int(self.product_var.get().split(':')[0])
            warehouse_id = int(self.asm_warehouse_var.get().split(':')[0])
            qty_needed = self.asm_qty_var.get()
            
            # Get BOM for product via stored procedure
            raw_bom = self.db.execute_procedure('sp_get_product_bom', [product_id])
            bom_results, _ = _parse_proc_results(raw_bom)
            bom = bom_results[0] if bom_results and bom_results[0] else []
            
            if not bom:
                ttk.Label(self.availability_frame, text="No BOM defined for this product",
                         foreground='red').pack()
                self.assemble_button.config(state='disabled')
                return
            
            # Check each component
            all_available = True
            for component in bom:
                comp_frame = ttk.Frame(self.availability_frame)
                comp_frame.pack(fill='x', pady=2)
                
                # Get current stock
                stock_query = """
                    SELECT (quantity_on_hand - reserved_quantity) as available
                    FROM inventory
                    WHERE warehouse_id = %s AND component_id = %s
                """
                stock_result = self.db.execute_query(stock_query, 
                                                    (warehouse_id, component['component_id']))
                available = stock_result[0]['available'] if stock_result else 0
                required = component.get('qty_required', 1) * qty_needed
                
                # Display status
                status_color = 'green' if available >= required else 'red'
                status_text = "✅" if available >= required else "❌"
                
                ttk.Label(comp_frame, 
                         text=f"{status_text} {component.get('component_name','Unnamed')}: "
                              f"Need {required}, Have {available}",
                         foreground=status_color).pack(side='left')
                
                if available < required:
                    all_available = False
            
            # Enable/disable assembly button
            self.assemble_button.config(state='normal' if all_available else 'disabled')
            
            if not all_available:
                ttk.Label(self.availability_frame, 
                         text="⚠️ Insufficient components for assembly",
                         foreground='red', font=('Arial', 10, 'bold')).pack(pady=5)
            else:
                ttk.Label(self.availability_frame, 
                         text="✅ All components available!",
                         foreground='green', font=('Arial', 10, 'bold')).pack(pady=5)
            
        except Exception as e:
            ttk.Label(self.availability_frame, 
                     text=f"Error checking availability: {str(e)}",
                     foreground='red').pack()
            self.assemble_button.config(state='disabled')
    
    def assemble_product(self):
        """Process product assembly"""
        if not all([self.product_var.get(), self.asm_warehouse_var.get(),
                   self.asm_by_var.get()]):
            messagebox.showwarning("Missing Information", 
                                  "Please fill all required fields")
            return
        
        if self.asm_qty_var.get() <= 0:
            messagebox.showwarning("Invalid Quantity", 
                                  "Quantity must be greater than 0")
            return
        
        try:
            product_id = int(self.product_var.get().split(':')[0])
            warehouse_id = int(self.asm_warehouse_var.get().split(':')[0])
            
            # Execute stored procedure via helper
            args = [
                product_id, warehouse_id,
                self.asm_qty_var.get(),
                self.asm_by_var.get(), None  # OUT placeholder
            ]
            raw = self.db.execute_procedure('sp_assemble_product', args)
            results, out = _parse_proc_results(raw)
            
            assembly_id = None
            if out:
                try:
                    assembly_id = int(out[-1])
                except Exception:
                    for v in out:
                        try:
                            assembly_id = int(v); break
                        except Exception:
                            pass
            
            if not assembly_id and results and results[0]:
                assembly_id = results[0][0].get('assembly_id') or results[0][0].get('id')
            
            if not assembly_id:
                messagebox.showinfo("Success", "✅ Product assembled successfully!")
            else:
                messagebox.showinfo("Success", 
                                  f"✅ Product assembled successfully!\nAssembly ID: {assembly_id}")
            
            # Clear form
            self.clear_assembly_form()
            
        except Exception as e:
            messagebox.showerror("Error", f"Assembly failed: {str(e)}")
    
    def clear_assembly_form(self):
        """Clear assembly form"""
        self.product_var.set('') if hasattr(self, 'product_var') else None
        self.asm_warehouse_var.set('') if hasattr(self, 'asm_warehouse_var') else None
        self.asm_qty_var.set(1)
        self.asm_by_var.set('Assembly Team')
        for widget in getattr(self, 'availability_frame', []).winfo_children():
            widget.destroy()
        ttk.Label(self.availability_frame, 
                 text="Select product and warehouse to check availability").pack()
    
    def create_low_stock_tab(self, parent):
        """Create low stock alerts display"""
        ttk.Label(parent, text="⚠️ Low Stock Alerts", 
                 style='Heading.TLabel').pack(pady=10)
        
        # Filter frame
        filter_frame = ttk.Frame(parent)
        filter_frame.pack(pady=10)
        
        ttk.Label(filter_frame, text="Warehouse:").pack(side='left', padx=5)
        warehouses = self.db.execute_query(
            "SELECT warehouse_id, name FROM warehouse WHERE is_active = TRUE"
        )
        self.alert_warehouse_var = tk.StringVar()
        warehouse_combo = ttk.Combobox(filter_frame, textvariable=self.alert_warehouse_var, 
                                      width=25, state='readonly')
        warehouse_combo['values'] = ['All'] + [f"{w['warehouse_id']}: {w['name']}" 
                                               for w in warehouses]
        warehouse_combo.set('All')
        warehouse_combo.pack(side='left', padx=5)
        
        ttk.Button(filter_frame, text="🔄 Load Alerts", 
                  command=self.load_low_stock_alerts).pack(side='left', padx=5)
        
        ttk.Button(filter_frame, text="📊 Export to CSV", 
                  command=self.export_alerts).pack(side='left', padx=5)
        
        # Results frame
        results_frame = ttk.Frame(parent)
        results_frame.pack(pady=10, fill='both', expand=True)
        
        # Treeview
        columns = ('Warehouse', 'Component', 'Type', 'On Hand', 
                  'Reserved', 'Available', 'Reorder Level', 'Shortage')
        self.alerts_tree = ttk.Treeview(results_frame, columns=columns, show='headings')
        
        for col in columns:
            self.alerts_tree.heading(col, text=col)
            self.alerts_tree.column(col, width=100)
        
        vsb = ttk.Scrollbar(results_frame, orient="vertical", command=self.alerts_tree.yview)
        hsb = ttk.Scrollbar(results_frame, orient="horizontal", command=self.alerts_tree.xview)
        self.alerts_tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        
        self.alerts_tree.grid(row=0, column=0, sticky='nsew')
        vsb.grid(row=0, column=1, sticky='ns')
        hsb.grid(row=1, column=0, sticky='ew')
        
        results_frame.grid_rowconfigure(0, weight=1)
        results_frame.grid_columnconfigure(0, weight=1)
        
        # Load initial alerts
        self.load_low_stock_alerts()
    
    def load_low_stock_alerts(self):
        """Load low stock alerts"""
        # Clear existing
        for item in self.alerts_tree.get_children():
            self.alerts_tree.delete(item)
        
        # Get warehouse filter
        warehouse_id = None
        if getattr(self, 'alert_warehouse_var', None) and self.alert_warehouse_var.get() != 'All':
            warehouse_id = int(self.alert_warehouse_var.get().split(':')[0])
        
        try:
            # Execute stored procedure
            raw = self.db.execute_procedure('sp_get_low_stock_alerts', [warehouse_id])
            results, _ = _parse_proc_results(raw)
            alerts = results[0] if results and results[0] else []
            
            if not alerts:
                self.alerts_tree.insert('', 'end', values=(
                    '', '✅ No low stock alerts', '', '', '', '', '', ''
                ))
                return
            
            # Add alerts to tree
            for alert in alerts:
                shortage = alert.get('shortage', 0)
                tag = 'critical' if shortage > 50 else ('warning' if shortage > 0 else 'ok')
                
                self.alerts_tree.insert('', 'end', values=(
                    alert.get('warehouse_name'),
                    alert.get('component_name'),
                    alert.get('type'),
                    alert.get('quantity_on_hand'),
                    alert.get('reserved_quantity'),
                    alert.get('available'),
                    alert.get('reorder_level'),
                    shortage
                ), tags=(tag,))
            
            # Configure tags
            self.alerts_tree.tag_configure('critical', background='#ffcccc')
            self.alerts_tree.tag_configure('warning', background='#fff3cd')
            self.alerts_tree.tag_configure('ok', background='#d4edda')
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load alerts: {str(e)}")
    
    def export_alerts(self):
        """Export alerts to CSV"""
        messagebox.showinfo("Export", "Export functionality would be implemented here")
    
    def create_warehouse_report_tab(self, parent):
        """Create warehouse inventory report"""
        ttk.Label(parent, text="📊 Warehouse Inventory Report", 
                 style='Heading.TLabel').pack(pady=10)
        
        # Warehouse selection
        select_frame = ttk.Frame(parent)
        select_frame.pack(pady=10)
        
        ttk.Label(select_frame, text="Select Warehouse:").pack(side='left', padx=5)
        warehouses = self.db.execute_query(
            "SELECT warehouse_id, name, city FROM warehouse WHERE is_active = TRUE"
        )
        self.report_warehouse_var = tk.StringVar()
        warehouse_combo = ttk.Combobox(select_frame, textvariable=self.report_warehouse_var, 
                                      width=30, state='readonly')
        warehouse_combo['values'] = [f"{w['warehouse_id']}: {w['name']} ({w['city']})" 
                                     for w in warehouses]
        warehouse_combo.pack(side='left', padx=5)
        
        ttk.Button(select_frame, text="📊 Generate Report", 
                  command=self.generate_warehouse_report,
                  style='Primary.TButton').pack(side='left', padx=5)
        
        # Results notebook
        self.report_notebook = ttk.Notebook(parent)
        self.report_notebook.pack(pady=10, fill='both', expand=True)
    
    def generate_warehouse_report(self):
        """Generate warehouse inventory report"""
        if not getattr(self, 'report_warehouse_var', None) or not self.report_warehouse_var.get():
            messagebox.showwarning("Select Warehouse", "Please select a warehouse")
            return
        
        warehouse_id = int(self.report_warehouse_var.get().split(':')[0])
        
        # Clear existing tabs
        for tab in self.report_notebook.tabs():
            self.report_notebook.forget(tab)
        
        try:
            # Execute stored procedure
            raw = self.db.execute_procedure('sp_warehouse_inventory_report', [warehouse_id])
            results, _ = _parse_proc_results(raw)
            
            if not results or len(results) < 1:
                messagebox.showinfo("No Data", "No inventory data available for this warehouse")
                return
            
            components = results[0] if results and results[0] else []
            products = results[1] if len(results) > 1 else []
            
            # Components tab
            if components:
                comp_frame = ttk.Frame(self.report_notebook)
                self.report_notebook.add(comp_frame, text=f"Components ({len(components)})")
                self.create_components_report(comp_frame, components)
            
            # Products tab
            if products:
                prod_frame = ttk.Frame(self.report_notebook)
                self.report_notebook.add(prod_frame, text=f"Products ({len(products)})")
                self.create_products_report(prod_frame, products)
            
            # Summary tab
            summary_frame = ttk.Frame(self.report_notebook)
            self.report_notebook.add(summary_frame, text="Summary")
            self.create_inventory_summary(summary_frame, components, products)
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to generate report: {str(e)}")
    
    def create_components_report(self, parent, components):
        """Create components inventory report"""
        # Treeview
        columns = ('Name', 'Category', 'Brand', 'On Hand', 'Reserved', 
                  'Available', 'Reorder', 'Status', 'Value')
        tree = ttk.Treeview(parent, columns=columns, show='headings')
        
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=100)
        
        for comp in components:
            status = comp.get('stock_status', '')
            tag = 'low' if status == 'LOW STOCK' else ('out' if status == 'OUT OF STOCK' else 'ok')
            
            tree.insert('', 'end', values=(
                comp.get('item_name'),
                comp.get('category'),
                comp.get('brand', 'N/A'),
                comp.get('quantity_on_hand'),
                comp.get('reserved_quantity'),
                comp.get('available'),
                comp.get('reorder_level', 'N/A'),
                status,
                f"₹{float(comp.get('total_value', 0)):,.2f}"
            ), tags=(tag,))
        
        # Configure tags
        tree.tag_configure('low', foreground='orange')
        tree.tag_configure('out', foreground='red')
        tree.tag_configure('ok', foreground='green')
        
        # Scrollbars
        vsb = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(parent, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        
        tree.grid(row=0, column=0, sticky='nsew')
        vsb.grid(row=0, column=1, sticky='ns')
        hsb.grid(row=1, column=0, sticky='ew')
        
        parent.grid_rowconfigure(0, weight=1)
        parent.grid_columnconfigure(0, weight=1)
    
    def create_products_report(self, parent, products):
        """Create products inventory report"""
        # Treeview
        columns = ('Name', 'Category', 'Brand', 'Available', 'Reserved', 'Status', 'Value')
        tree = ttk.Treeview(parent, columns=columns, show='headings')
        
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=120)
        
        for prod in products:
            status = prod.get('stock_status', '')
            tag = 'low' if 'LOW' in status else ('out' if 'OUT' in status else 'ok')
            
            tree.insert('', 'end', values=(
                prod.get('item_name'),
                prod.get('category'),
                prod.get('brand', 'N/A'),
                prod.get('available'),
                prod.get('reserved_quantity'),
                status,
                f"₹{float(prod.get('total_value', 0)):,.2f}"
            ), tags=(tag,))
        
        # Configure tags
        tree.tag_configure('low', foreground='orange')
        tree.tag_configure('out', foreground='red')
        tree.tag_configure('ok', foreground='green')
        
        # Scrollbars
        vsb = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(parent, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        
        tree.grid(row=0, column=0, sticky='nsew')
        vsb.grid(row=0, column=1, sticky='ns')
        hsb.grid(row=1, column=0, sticky='ew')
        
        parent.grid_rowconfigure(0, weight=1)
        parent.grid_columnconfigure(0, weight=1)
    
    def create_inventory_summary(self, parent, components, products):
        """Create inventory summary"""
        summary_frame = ttk.Frame(parent, padding=20)
        summary_frame.pack(fill='both', expand=True)
        
        # Calculate totals
        comp_total_value = sum(float(c.get('total_value', 0)) for c in components)
        comp_low_stock = sum(1 for c in components if c.get('stock_status') == 'LOW STOCK')
        comp_out_stock = sum(1 for c in components if c.get('stock_status') == 'OUT OF STOCK')
        
        prod_total_value = sum(float(p.get('total_value', 0)) for p in products)
        prod_low_stock = sum(1 for p in products if 'LOW' in (p.get('stock_status') or ''))
        prod_out_stock = sum(1 for p in products if 'OUT' in (p.get('stock_status') or ''))
        
        # Display summary
        ttk.Label(summary_frame, text="Inventory Summary", 
                 style='Title.TLabel').pack(pady=20)
        
        # Components summary
        comp_frame = ttk.LabelFrame(summary_frame, text="Components", padding=15)
        comp_frame.pack(fill='x', pady=10)
        
        comp_text = f"""Total Items: {len(components)}
Total Value: ₹{comp_total_value:,.2f}
Low Stock Items: {comp_low_stock}
Out of Stock Items: {comp_out_stock}"""
        
        ttk.Label(comp_frame, text=comp_text, justify='left').pack()
        
        # Products summary
        prod_frame = ttk.LabelFrame(summary_frame, text="Products", padding=15)
        prod_frame.pack(fill='x', pady=10)
        
        prod_text = f"""Total Items: {len(products)}
Total Value: ₹{prod_total_value:,.2f}
Low Stock Items: {prod_low_stock}
Out of Stock Items: {prod_out_stock}"""
        
        ttk.Label(prod_frame, text=prod_text, justify='left').pack()
        
        # Grand total
        total_frame = ttk.LabelFrame(summary_frame, text="Grand Total", padding=15)
        total_frame.pack(fill='x', pady=10)
        
        ttk.Label(total_frame, 
                 text=f"Total Inventory Value: ₹{(comp_total_value + prod_total_value):,.2f}",
                 style='Price.TLabel', font=('Arial', 14, 'bold')).pack()
    
    def create_adjustments_tab(self, parent):
        """Create inventory adjustments tab"""
        ttk.Label(parent, text="Inventory Adjustments", 
                 style='Heading.TLabel').pack(pady=10)
        
        ttk.Label(parent, text="Manual inventory adjustments for corrections, damage, etc.",
                 style='Info.TLabel').pack()
        
        # Form would go here
        ttk.Label(parent, text="[Adjustment form would be implemented here]",
                 foreground='gray').pack(pady=50)


class OrderManagement:
    """Order Management Module"""
    
    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        self.db = app.db
        
        self.create_ui()
    
    def create_ui(self):
        """Create order management UI"""
        ttk.Label(self.parent, text="🚚 Order Management", 
                 style='Title.TLabel').pack(pady=20)
        
        # Filter frame
        filter_frame = ttk.LabelFrame(self.parent, text="Filters", padding=10)
        filter_frame.pack(pady=10, padx=20, fill='x')
        
        # Status filter
        ttk.Label(filter_frame, text="Status:").grid(row=0, column=0, padx=5, pady=5)
        self.status_var = tk.StringVar()
        status_combo = ttk.Combobox(filter_frame, textvariable=self.status_var, 
                                   width=15, state='readonly')
        status_combo['values'] = ['All', 'PENDING', 'CONFIRMED', 'PROCESSING', 
                                  'SHIPPED', 'DELIVERED', 'CANCELLED']
        status_combo.set('All')
        status_combo.grid(row=0, column=1, padx=5, pady=5)
        
        # Date range
        ttk.Label(filter_frame, text="From Date:").grid(row=0, column=2, padx=5, pady=5)
        self.from_date_var = tk.StringVar()
        ttk.Entry(filter_frame, textvariable=self.from_date_var, 
                 width=12).grid(row=0, column=3, padx=5, pady=5)
        
        ttk.Label(filter_frame, text="To Date:").grid(row=0, column=4, padx=5, pady=5)
        self.to_date_var = tk.StringVar()
        ttk.Entry(filter_frame, textvariable=self.to_date_var, 
                 width=12).grid(row=0, column=5, padx=5, pady=5)
        
        # Search button
        ttk.Button(filter_frame, text="🔍 Search", 
                  command=self.load_orders).grid(row=0, column=6, padx=10, pady=5)
        
        ttk.Button(filter_frame, text="🔄 Refresh", 
                  command=self.refresh_orders).grid(row=0, column=7, padx=5, pady=5)
        
        # Orders tree
        tree_frame = ttk.Frame(self.parent)
        tree_frame.pack(pady=10, padx=20, fill='both', expand=True)
        
        columns = ('Order ID', 'Customer', 'Date', 'Status', 'Items', 'Total', 'Balance', 'Warehouse')
        self.order_tree = ttk.Treeview(tree_frame, columns=columns, show='headings')
        
        # Configure columns
        column_widths = {
            'Order ID': 80, 'Customer': 150, 'Date': 120, 
            'Status': 100, 'Items': 60, 'Total': 100, 
            'Balance': 100, 'Warehouse': 120
        }
        
        for col in columns:
            self.order_tree.heading(col, text=col)
            self.order_tree.column(col, width=column_widths.get(col, 100))
        
        # Scrollbars
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.order_tree.yview)
        hsb = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.order_tree.xview)
        self.order_tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        
        self.order_tree.grid(row=0, column=0, sticky='nsew')
        vsb.grid(row=0, column=1, sticky='ns')
        hsb.grid(row=1, column=0, sticky='ew')
        
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)
        
        # Action buttons
        btn_frame = ttk.Frame(self.parent)
        btn_frame.pack(pady=10)
        
        ttk.Button(btn_frame, text="📝 Update Status", 
                  command=self.update_status).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="👁️ View Details", 
                  command=self.view_details).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="🖨️ Print Invoice", 
                  command=self.print_invoice).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="📧 Send Email", 
                  command=self.send_email).pack(side='left', padx=5)
        
        # Double-click handler
        self.order_tree.bind('<Double-1>', lambda e: self.view_details())
        
        # Load initial orders
        self.load_orders()
    
    def load_orders(self):
        """Load orders with filters"""
        # Clear existing
        for item in self.order_tree.get_children():
            self.order_tree.delete(item)
        
        try:
            # Build query
            status = None if self.status_var.get() == 'All' else self.status_var.get()
            
            query = """
                SELECT o.order_id, 
                       CONCAT(c.first_name, ' ', c.last_name) as customer_name,
                       o.order_date, o.status,
                       COUNT(ol.product_id) as item_count,
                       fn_order_total(o.order_id) as total,
                       fn_order_balance(o.order_id) as balance,
                       w.name as warehouse_name
                FROM `order` o
                JOIN customer c ON o.customer_id = c.customer_id
                JOIN warehouse w ON o.warehouse_id = w.warehouse_id
                LEFT JOIN order_line ol ON o.order_id = ol.order_id
                WHERE 1=1
            """
            
            params = []
            
            if status:
                query += " AND o.status = %s"
                params.append(status)
            
            if self.from_date_var.get():
                query += " AND o.order_date >= %s"
                params.append(self.from_date_var.get())
            
            if self.to_date_var.get():
                query += " AND o.order_date <= %s"
                params.append(self.to_date_var.get() + ' 23:59:59')
            
            query += " GROUP BY o.order_id ORDER BY o.order_date DESC LIMIT 100"
            
            orders = self.db.execute_query(query, tuple(params) if params else None)
            
            # Add to tree with status colors
            status_tags = {
                'PENDING': 'pending',
                'CONFIRMED': 'confirmed',
                'PROCESSING': 'processing',
                'SHIPPED': 'shipped',
                'DELIVERED': 'delivered',
                'CANCELLED': 'cancelled'
            }
            
            for order in orders:
                status = order['status']
                self.order_tree.insert('', 'end', values=(
                    order['order_id'],
                    order['customer_name'],
                    str(order['order_date'])[:16],
                    status,
                    order['item_count'],
                    f"₹{float(order['total']):,.2f}",
                    f"₹{float(order['balance']):,.2f}",
                    order['warehouse_name']
                ), tags=(status_tags.get(status, ''),))
            
            # Configure tags
            self.order_tree.tag_configure('pending', foreground='#f39c12')
            self.order_tree.tag_configure('confirmed', foreground='#3498db')
            self.order_tree.tag_configure('processing', foreground='#9b59b6')
            self.order_tree.tag_configure('shipped', foreground='#27ae60')
            self.order_tree.tag_configure('delivered', foreground='#2ecc71')
            self.order_tree.tag_configure('cancelled', foreground='#e74c3c')
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load orders: {str(e)}")
    
    def refresh_orders(self):
        """Refresh orders list"""
        self.status_var.set('All')
        self.from_date_var.set('')
        self.to_date_var.set('')
        self.load_orders()
    
    def update_status(self):
        """Update order status"""
        selection = self.order_tree.selection()
        if not selection:
            messagebox.showwarning("Select Order", "Please select an order to update")
            return
        
        item = self.order_tree.item(selection[0])
        order_id = item['values'][0]
        current_status = item['values'][3]
        
        UpdateOrderStatusDialog(self.parent, self.app, order_id, current_status, self.load_orders)
    
    def view_details(self):
        """View order details"""
        selection = self.order_tree.selection()
        if not selection:
            messagebox.showwarning("Select Order", "Please select an order to view")
            return
        
        item = self.order_tree.item(selection[0])
        order_id = item['values'][0]
        
        from customer_module import OrderDetailsDialog
        OrderDetailsDialog(self.parent, self.app, order_id)
    
    def print_invoice(self):
        """Print order invoice"""
        selection = self.order_tree.selection()
        if not selection:
            messagebox.showwarning("Select Order", "Please select an order")
            return
        
        messagebox.showinfo("Print", "Invoice printing would be implemented here")
    
    def send_email(self):
        """Send order email"""
        selection = self.order_tree.selection()
        if not selection:
            messagebox.showwarning("Select Order", "Please select an order")
            return
        
        messagebox.showinfo("Email", "Email functionality would be implemented here")


class UpdateOrderStatusDialog:
    """Dialog for updating order status"""
    
    def __init__(self, parent, app, order_id, current_status, callback):
        self.app = app
        self.order_id = order_id
        self.current_status = current_status
        self.callback = callback
        
        self.dialog = tk.Toplevel(parent)
        self.dialog.title(f"Update Order #{order_id}")
        self.dialog.geometry("500x450")
        self.dialog.transient(parent)
        self.dialog.grab_set()
        
        self.create_ui()
    
    def create_ui(self):
        """Create status update form"""
        # Title
        ttk.Label(self.dialog, text=f"Update Order #{self.order_id}", 
                 style='Heading.TLabel').pack(pady=10)
        
        # Current status
        ttk.Label(self.dialog, text=f"Current Status: {self.current_status}",
                 style='Info.TLabel').pack(pady=5)
        
        # Status selection
        status_frame = ttk.LabelFrame(self.dialog, text="New Status", padding=10)
        status_frame.pack(pady=10, padx=10, fill='x')
        
        self.status_var = tk.StringVar()
        
        # Define valid status transitions
        valid_transitions = {
            'PENDING': ['CONFIRMED', 'CANCELLED'],
            'CONFIRMED': ['PROCESSING', 'CANCELLED'],
            'PROCESSING': ['SHIPPED', 'CANCELLED'],
            'SHIPPED': ['DELIVERED'],
            'DELIVERED': [],
            'CANCELLED': []
        }
        
        next_statuses = valid_transitions.get(self.current_status, [])
        
        if not next_statuses:
            ttk.Label(status_frame, text="This order cannot be updated further",
                     foreground='red').pack()
        else:
            for status in next_statuses:
                ttk.Radiobutton(status_frame, text=status, 
                               variable=self.status_var, 
                               value=status).pack(anchor='w', pady=2)
            
            if next_statuses:
                self.status_var.set(next_statuses[0])
        
        # Tracking number (for SHIPPED status)
        tracking_frame = ttk.LabelFrame(self.dialog, text="Tracking Information", padding=10)
        tracking_frame.pack(pady=10, padx=10, fill='x')
        
        ttk.Label(tracking_frame, text="Tracking Number (required for SHIPPED):").pack(anchor='w')
        self.tracking_var = tk.StringVar()
        ttk.Entry(tracking_frame, textvariable=self.tracking_var, 
                 width=40).pack(fill='x', pady=5)
        
        # Notes
        notes_frame = ttk.LabelFrame(self.dialog, text="Notes", padding=10)
        notes_frame.pack(pady=10, padx=10, fill='x')
        
        self.notes_text = tk.Text(notes_frame, height=3, width=50)
        self.notes_text.pack()
        
        # Info text
        info_text = """Status Flow:
PENDING → CONFIRMED → PROCESSING → SHIPPED → DELIVERED

⚠️ SHIPPED: Inventory will be deducted
⚠️ CANCELLED: Reserved inventory will be released"""
        
        ttk.Label(self.dialog, text=info_text, justify='left', 
                 foreground='blue', font=('Arial', 9)).pack(pady=10)
        
        # Buttons
        btn_frame = ttk.Frame(self.dialog)
        btn_frame.pack(pady=20)
        
        if next_statuses:
            ttk.Button(btn_frame, text="✅ Update", 
                      command=self.update_status, 
                      style='Success.TButton').pack(side='left', padx=5)
        
        ttk.Button(btn_frame, text="Cancel", 
                  command=self.dialog.destroy).pack(side='left', padx=5)
    
    def update_status(self):
        """Update order status"""
        if not self.status_var.get():
            messagebox.showwarning("Select Status", "Please select a new status")
            return
        
        # Validate tracking number for SHIPPED
        if self.status_var.get() == 'SHIPPED' and not self.tracking_var.get().strip():
            messagebox.showwarning("Tracking Required", 
                                  "Tracking number is required for SHIPPED status")
            return
        
        try:
            # Execute stored procedure
            self.app.db.execute_procedure('sp_update_order_status', [
                self.order_id,
                self.status_var.get(),
                self.tracking_var.get().strip() or None
            ])
            
            messagebox.showinfo("Success", 
                              f"✅ Order #{self.order_id} status updated to {self.status_var.get()}!")
            
            self.dialog.destroy()
            self.callback()  # Refresh parent list
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to update status:\n{str(e)}")


class ReportsModule:
    """Reports and Analytics Module"""
    
    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        self.db = app.db
        
        self.create_ui()
    
    def create_ui(self):
        """Create reports UI"""
        ttk.Label(self.parent, text="📊 Reports & Analytics", 
                 style='Title.TLabel').pack(pady=20)
        
        # Create notebook for different reports
        notebook = ttk.Notebook(self.parent)
        notebook.pack(pady=10, padx=20, fill='both', expand=True)
        
        # Supplier Performance Report
        supplier_frame = ttk.Frame(notebook, padding=20)
        notebook.add(supplier_frame, text="📦 Supplier Performance")
        self.create_supplier_report(supplier_frame)
        
        # Product Profitability Report
        profit_frame = ttk.Frame(notebook, padding=20)
        notebook.add(profit_frame, text="💰 Product Profitability")
        self.create_profitability_report(profit_frame)
        
        # Sales Analysis
        sales_frame = ttk.Frame(notebook, padding=20)
        notebook.add(sales_frame, text="📈 Sales Analysis")
        self.create_sales_analysis(sales_frame)
        
        # Customer Analysis
        customer_frame = ttk.Frame(notebook, padding=20)
        notebook.add(customer_frame, text="👥 Customer Analysis")
        self.create_customer_analysis(customer_frame)
    
    def create_supplier_report(self, parent):
        """Create supplier performance report"""
        ttk.Label(parent, text="Supplier Performance Report", 
                 style='Heading.TLabel').pack(pady=10)
        
        # Time period selection
        period_frame = ttk.Frame(parent)
        period_frame.pack(pady=10)
        
        ttk.Label(period_frame, text="Time Period (days):").pack(side='left', padx=5)
        self.supplier_days_var = tk.IntVar(value=30)
        ttk.Spinbox(period_frame, from_=7, to=365, textvariable=self.supplier_days_var, 
                   width=10).pack(side='left', padx=5)
        
        ttk.Button(period_frame, text="📊 Generate Report", 
                  command=self.generate_supplier_report).pack(side='left', padx=10)
        
        # Results frame
        self.supplier_results_frame = ttk.Frame(parent)
        self.supplier_results_frame.pack(pady=10, fill='both', expand=True)
        
        # Generate initial report
        self.generate_supplier_report()
    
    def generate_supplier_report(self):
        """Generate supplier performance report"""
        # Clear previous results
        for widget in self.supplier_results_frame.winfo_children():
            widget.destroy()
        
        try:
            # Execute stored procedure
            raw = self.db.execute_procedure('sp_supplier_performance_report', 
                                               [self.supplier_days_var.get()])
            results, _ = _parse_proc_results(raw)
            suppliers = results[0] if results and results[0] else []
            
            if not suppliers:
                ttk.Label(self.supplier_results_frame, 
                         text="No supplier data available for this period", 
                         style='Info.TLabel').pack(pady=50)
                return
            
            # Create treeview
            columns = ('Supplier', 'Rating', 'Deliveries', 'Components', 
                      'Total Qty', 'Avg Cost', 'Total Value', 'Last Delivery')
            tree = ttk.Treeview(self.supplier_results_frame, columns=columns, show='headings')
            
            for col in columns:
                tree.heading(col, text=col)
                tree.column(col, width=100)
            
            # Add data
            for supplier in suppliers:
                tree.insert('', 'end', values=(
                    supplier.get('supplier_name'),
                    f"{float(supplier.get('rating', 0)):.1f}⭐",
                    supplier.get('total_deliveries', 0),
                    supplier.get('components_supplied', 0),
                    supplier.get('total_quantity_received', 0),
                    f"₹{float(supplier.get('avg_unit_cost', 0)):,.2f}",
                    f"₹{float(supplier.get('total_value', 0)):,.2f}",
                    str(supplier.get('last_delivery', 'N/A'))[:10]
                ))
            
            # Scrollbars
            vsb = ttk.Scrollbar(self.supplier_results_frame, orient="vertical", command=tree.yview)
            hsb = ttk.Scrollbar(self.supplier_results_frame, orient="horizontal", command=tree.xview)
            tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
            
            tree.grid(row=0, column=0, sticky='nsew')
            vsb.grid(row=0, column=1, sticky='ns')
            hsb.grid(row=1, column=0, sticky='ew')
            
            self.supplier_results_frame.grid_rowconfigure(0, weight=1)
            self.supplier_results_frame.grid_columnconfigure(0, weight=1)
            
        except Exception as e:
            ttk.Label(self.supplier_results_frame, 
                     text=f"Error generating report: {str(e)}", 
                     foreground='red').pack(pady=20)
    
    def create_profitability_report(self, parent):
        """Create product profitability analysis"""
        ttk.Label(parent, text="Product Profitability Analysis", 
                 style='Heading.TLabel').pack(pady=10)
        
        # Generate button
        ttk.Button(parent, text="📊 Generate Report", 
                  command=lambda: self.generate_profitability_report(parent)).pack(pady=10)
        
        # Results frame
        self.profit_results_frame = ttk.Frame(parent)
        self.profit_results_frame.pack(pady=10, fill='both', expand=True)
        
        # Generate initial report
        self.generate_profitability_report(parent)
    
    def generate_profitability_report(self, parent):
        """Generate profitability report"""
        # Clear previous results
        for widget in self.profit_results_frame.winfo_children():
            widget.destroy()
        
        try:
            # Execute stored procedure
            raw = self.db.execute_procedure('sp_product_profitability_analysis')
            results, _ = _parse_proc_results(raw)
            products = results[0] if results and results[0] else []
            
            if not products:
                ttk.Label(self.profit_results_frame, 
                         text="No product data available", 
                         style='Info.TLabel').pack(pady=50)
                return
            
            # Create treeview
            columns = ('Product', 'Category', 'Selling Price', 
                      'Component Cost', 'Gross Profit', 'Margin %')
            tree = ttk.Treeview(self.profit_results_frame, columns=columns, show='headings')
            
            for col in columns:
                tree.heading(col, text=col)
                tree.column(col, width=120)
            
            # Add data with color coding
            for product in products:
                margin = float(product.get('profit_margin_pct', 0))
                tag = 'high' if margin > 30 else ('medium' if margin > 15 else 'low')
                
                tree.insert('', 'end', values=(
                    product.get('product_name'),
                    product.get('category'),
                    f"₹{float(product.get('selling_price', 0)):,.2f}",
                    f"₹{float(product.get('component_cost', 0)):,.2f}",
                    f"₹{float(product.get('gross_profit', 0)):,.2f}",
                    f"{margin:.1f}%"
                ), tags=(tag,))
            
            # Configure tags
            tree.tag_configure('high', foreground='green')
            tree.tag_configure('medium', foreground='orange')
            tree.tag_configure('low', foreground='red')
            
            # Scrollbars
            vsb = ttk.Scrollbar(self.profit_results_frame, orient="vertical", command=tree.yview)
            hsb = ttk.Scrollbar(self.profit_results_frame, orient="horizontal", command=tree.xview)
            tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
            
            tree.grid(row=0, column=0, sticky='nsew')
            vsb.grid(row=0, column=1, sticky='ns')
            hsb.grid(row=1, column=0, sticky='ew')
            
            self.profit_results_frame.grid_rowconfigure(0, weight=1)
            self.profit_results_frame.grid_columnconfigure(0, weight=1)
            
            # Add legend
            legend_frame = ttk.Frame(parent)
            legend_frame.pack(pady=5)
            
            ttk.Label(legend_frame, text="Profit Margin: ", 
                     font=('Arial', 9, 'bold')).pack(side='left')
            ttk.Label(legend_frame, text="🟢 >30% Excellent  ", 
                     foreground='green').pack(side='left')
            ttk.Label(legend_frame, text="🟠 15-30% Good  ", 
                     foreground='orange').pack(side='left')
            ttk.Label(legend_frame, text="🔴 <15% Low", 
                     foreground='red').pack(side='left')
            
        except Exception as e:
            ttk.Label(self.profit_results_frame, 
                     text=f"Error generating report: {str(e)}", 
                     foreground='red').pack(pady=20)
    
    def create_sales_analysis(self, parent):
        """Create sales analysis report"""
        ttk.Label(parent, text="Sales Analysis", 
                 style='Heading.TLabel').pack(pady=10)
        
        # Period selection
        period_frame = ttk.Frame(parent)
        period_frame.pack(pady=10)
        
        ttk.Label(period_frame, text="Analysis Period:").pack(side='left', padx=5)
        self.sales_period_var = tk.StringVar(value="Last 30 Days")
        period_combo = ttk.Combobox(period_frame, textvariable=self.sales_period_var,
                                   width=20, state='readonly')
        period_combo['values'] = ['Last 7 Days', 'Last 30 Days', 'Last 90 Days', 
                                 'Last 365 Days', 'All Time']
        period_combo.pack(side='left', padx=5)
        
        ttk.Button(period_frame, text="📊 Generate", 
                  command=self.generate_sales_analysis).pack(side='left', padx=10)
        
        # Results
        self.sales_results_frame = ttk.Frame(parent)
        self.sales_results_frame.pack(fill='both', expand=True, pady=10)
        
        self.generate_sales_analysis()
    
    def generate_sales_analysis(self):
        """Generate sales analysis"""
        # Clear previous
        for widget in self.sales_results_frame.winfo_children():
            widget.destroy()
        
        # Create summary cards
        summary_frame = ttk.Frame(self.sales_results_frame)
        summary_frame.pack(fill='x', pady=10)
        
        # Get period days
        period_map = {
            'Last 7 Days': 7,
            'Last 30 Days': 30,
            'Last 90 Days': 90,
            'Last 365 Days': 365,
            'All Time': 9999
        }
        days = period_map.get(self.sales_period_var.get(), 30)
        
        # Query sales data
        query = """
            SELECT 
                COUNT(DISTINCT o.order_id) as total_orders,
                COUNT(DISTINCT o.customer_id) as unique_customers,
                SUM(ol.quantity) as total_items,
                SUM(ol.quantity * ol.unit_price_at_order - ol.line_discount) as revenue
            FROM `order` o
            JOIN order_line ol ON o.order_id = ol.order_id
            WHERE o.status NOT IN ('CART', 'CANCELLED')
                AND o.order_date >= DATE_SUB(NOW(), INTERVAL %s DAY)
        """
        
        results = self.db.execute_query(query, (days,))
        
        if results:
            data = results[0]
            
            # Display summary
            metrics = [
                ("Total Orders", data.get('total_orders', 0)),
                ("Unique Customers", data.get('unique_customers', 0)),
                ("Items Sold", data.get('total_items', 0)),
                ("Revenue", f"₹{float(data.get('revenue', 0)):,.2f}")
            ]
            
            for idx, (label, value) in enumerate(metrics):
                card = ttk.LabelFrame(summary_frame, text=label, padding=10)
                card.grid(row=0, column=idx, padx=5, pady=5, sticky='ew')
                ttk.Label(card, text=str(value), 
                         font=('Arial', 14, 'bold')).pack()
                summary_frame.columnconfigure(idx, weight=1)
    
    def create_customer_analysis(self, parent):
        """Create customer analysis report"""
        ttk.Label(parent, text="Customer Analysis", 
                 style='Heading.TLabel').pack(pady=10)
        
        # Top customers
        ttk.Label(parent, text="Top Customers by Lifetime Value",
                 style='Info.TLabel').pack(pady=5)
        
        # Query top customers
        query = """
            SELECT 
                c.customer_id,
                CONCAT(c.first_name, ' ', c.last_name) as name,
                c.loyalty_status,
                COUNT(DISTINCT o.order_id) as order_count,
                fn_customer_lifetime_value(c.customer_id) as lifetime_value
            FROM customer c
            LEFT JOIN `order` o ON c.customer_id = o.customer_id
            WHERE o.status NOT IN ('CART', 'CANCELLED')
            GROUP BY c.customer_id
            ORDER BY lifetime_value DESC
            LIMIT 10
        """
        
        customers = self.db.execute_query(query)
        
        # Create treeview
        tree_frame = ttk.Frame(parent)
        tree_frame.pack(fill='both', expand=True, pady=10)
        
        columns = ('Rank', 'Customer', 'Loyalty', 'Orders', 'Lifetime Value')
        tree = ttk.Treeview(tree_frame, columns=columns, show='headings', height=10)
        
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=120)
        
        # Add data
        for idx, customer in enumerate(customers, 1):
            tree.insert('', 'end', values=(
                idx,
                customer.get('name'),
                customer.get('loyalty_status'),
                customer.get('order_count'),
                f"₹{float(customer.get('lifetime_value', 0)):,.2f}"
            ))
        
        tree.pack(fill='both', expand=True)
