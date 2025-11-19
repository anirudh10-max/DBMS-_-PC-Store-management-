"""
Product Module - Browse, PC Builder, Stock Checker
File: product_module.py
Final patched version â€” defensive DB handling, normalized stored-proc parsing,
clearer UI flows, safer conversions, and helpful error messages.
"""

import tkinter as tk
from tkinter import ttk, messagebox
import random

# Helper to normalize execute_procedure outputs from your DatabaseConnection
def _parse_proc_results(res):
    """
    Normalize execute_procedure output.
    Accepts either:
      - dict {'results': [...], 'out_params': (...)}
      - older list-of-resultsets format: [...]
    Returns (results_list, out_params_tuple)
    """
    if isinstance(res, dict):
        results = res.get('results', [])
        outp = res.get('out_params', ())
        # out_params may be returned as a dict with named keys (e.g. 'sp_proc_arg1': val)
        # Normalize it to a tuple of values ordered by the numeric suffix if present.
        if isinstance(outp, dict):
            items = []
            try:
                import re
                def key_num(k):
                    m = re.search(r"_arg(\d+)$", k)
                    return int(m.group(1)) if m else 0
                # sort keys by their numeric suffix to get stable ordering
                for k in sorted(outp.keys(), key=key_num):
                    items.append(outp[k])
            except Exception:
                # fallback: just take values in insertion order
                items = list(outp.values())
            out_tuple = tuple(items)
        else:
            out_tuple = tuple(outp)
        return results, out_tuple
    else:
        return (res or []), ()

class ProductBrowseModule:
    """Product Browse and Search"""
    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        self.db = app.db
        self.create_ui()

    def create_ui(self):
        """Create product browse interface"""
        ttk.Label(self.parent, text="Browse Products", style='Title.TLabel').pack(pady=20)

        # Search filters
        filter_frame = ttk.LabelFrame(self.parent, text="Filters", padding=10)
        filter_frame.pack(pady=10, padx=20, fill='x')

        # Category
        ttk.Label(filter_frame, text="Category:").grid(row=0, column=0, padx=5)
        self.category_var = tk.StringVar()
        category_combo = ttk.Combobox(filter_frame, textvariable=self.category_var, width=15, state='readonly')
        category_combo['values'] = ['All', 'Desktop', 'Mini']
        category_combo.set('All')
        category_combo.grid(row=0, column=1, padx=5)

        # Brand
        ttk.Label(filter_frame, text="Brand:").grid(row=0, column=2, padx=5)
        self.brand_var = tk.StringVar()
        brand_entry = ttk.Entry(filter_frame, textvariable=self.brand_var, width=15)
        brand_entry.grid(row=0, column=3, padx=5)

        # Price range
        ttk.Label(filter_frame, text="Min Price:").grid(row=0, column=4, padx=5)
        self.min_price_var = tk.StringVar()
        ttk.Entry(filter_frame, textvariable=self.min_price_var, width=10).grid(row=0, column=5, padx=5)
        ttk.Label(filter_frame, text="Max Price:").grid(row=0, column=6, padx=5)
        self.max_price_var = tk.StringVar()
        ttk.Entry(filter_frame, textvariable=self.max_price_var, width=10).grid(row=0, column=7, padx=5)

        # Search button
        ttk.Button(filter_frame, text="Search", command=self.search_products).grid(row=0, column=8, padx=10)

        # Products display
        self.products_frame = ttk.Frame(self.parent)
        self.products_frame.pack(pady=10, padx=20, fill='both', expand=True)

        # Initial load
        self.search_products()

    def search_products(self):
        """Search products with filters"""
        # Clear existing
        for widget in self.products_frame.winfo_children():
            widget.destroy()

        # Get filters
        category = None if self.category_var.get() == 'All' else self.category_var.get()
        brand = self.brand_var.get() or None
        try:
            min_price = float(self.min_price_var.get()) if self.min_price_var.get() else None
        except Exception:
            messagebox.showwarning("Invalid input", "Min price must be a number")
            return
        try:
            max_price = float(self.max_price_var.get()) if self.max_price_var.get() else None
        except Exception:
            messagebox.showwarning("Invalid input", "Max price must be a number")
            return

        # Call procedure and normalize output
        try:
            raw = self.db.execute_procedure('sp_search_products', [category, brand, min_price, max_price, None])
            results, out = _parse_proc_results(raw)
            products = results[0] if results and results[0] else []
        except Exception as e:
            messagebox.showerror("DB Error", f"Failed to search products: {e}")
            products = []

        if not products:
            ttk.Label(self.products_frame, text="No products found", style='Info.TLabel').pack(pady=50)
            return

        # Display products in grid with scrollbar
        canvas = tk.Canvas(self.products_frame)
        scrollbar = ttk.Scrollbar(self.products_frame, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)
        scrollable_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        # Product cards
        row, col = 0, 0
        for product in products:
            card = self.create_product_card(scrollable_frame, product)
            card.grid(row=row, column=col, padx=10, pady=10, sticky='nsew')
            col += 1
            if col >= 3:  # 3 columns
                col = 0
                row += 1

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    def create_product_card(self, parent, product):
        """Create product display card"""
        card = ttk.LabelFrame(parent, text=product.get('name', 'Unnamed'), padding=10, relief='raised')

        specs = f"""Category: {product.get('category','-')}
Brand: {product.get('brand','-')}
CPU: {product.get('spec_cpu','-')}
GPU: {product.get('spec_gpu','-')}
RAM: {product.get('spec_ram_gb',0)} GB
Storage: {product.get('spec_storage_gb',0)} GB
Stock: {product.get('total_stock', 0)} units"""

        ttk.Label(card, text=specs, justify='left').pack()

        # Price
        try:
            price = f"₹{float(product.get('base_price', 0)):,.2f}"
        except Exception:
            price = "₹0.00"
        ttk.Label(card, text=price, style='Price.TLabel').pack(pady=10)

        # Buttons
        btn_frame = ttk.Frame(card)
        btn_frame.pack()
        ttk.Button(btn_frame, text="View Details", command=lambda p=product: self.view_details(p)).pack(side='left', padx=2)
        ttk.Button(btn_frame, text="Add to Order", command=lambda p=product: self.add_to_order(p)).pack(side='left', padx=2)
        return card

    def view_details(self, product):
        """View product details"""
        ProductDetailsDialog(self.parent, self.app, product['product_id'])

    def add_to_order(self, product):
        """Add product to order"""
        if not getattr(self.app, 'current_customer_id', None):
            messagebox.showwarning("Not Logged In", "Please login to place orders")
            self.app.show_customer_login()
            return
        CreateOrderDialog(self.parent, self.app, product)

class ProductDetailsDialog:
    """Product details dialog"""
    def __init__(self, parent, app, product_id):
        self.app = app
        self.product_id = product_id
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("Product Details")
        self.dialog.geometry("600x500")
        self.dialog.transient(parent)
        self.load_and_display()

    def load_and_display(self):
        """Load and display product details"""
        try:
            product_rows = self.app.db.execute_query("SELECT * FROM product WHERE product_id = %s", (self.product_id,))
        except Exception as e:
            messagebox.showerror("DB Error", f"Failed to load product: {e}")
            self.dialog.destroy()
            return

        if not product_rows:
            messagebox.showerror("Error", "Product not found")
            self.dialog.destroy()
            return

        product = product_rows[0]

        # Get BOM
        bom = []
        try:
            raw_bom = self.app.db.execute_procedure('sp_get_product_bom', [self.product_id])
            bom_results, _ = _parse_proc_results(raw_bom)
            bom = bom_results[0] if bom_results and bom_results[0] else []
        except Exception:
            bom = []

        # Get availability
        availability = []
        try:
            raw_avail = self.app.db.execute_procedure('sp_check_product_availability', [self.product_id])
            avail_results, _ = _parse_proc_results(raw_avail)
            availability = avail_results[0] if avail_results and avail_results[0] else []
        except Exception:
            availability = []

        # Display
        ttk.Label(self.dialog, text=product.get('name',''), style='Title.TLabel').pack(pady=10)

        # Specs frame
        specs_frame = ttk.LabelFrame(self.dialog, text="Specifications", padding=10)
        specs_frame.pack(pady=10, padx=10, fill='x')

        specs_text = f"""Category: {product.get('category','-')}
Brand: {product.get('brand','-')}
CPU: {product.get('spec_cpu','-')}
GPU: {product.get('spec_gpu','-')}
RAM: {product.get('spec_ram_gb',0)} GB
Storage: {product.get('spec_storage_gb',0)} GB
Price: ₹{float(product.get('base_price',0)):,.2f}"""

        ttk.Label(specs_frame, text=specs_text, justify='left').pack()

        # BOM frame
        bom_frame = ttk.LabelFrame(self.dialog, text="Components (BOM)", padding=10)
        bom_frame.pack(pady=10, padx=10, fill='both', expand=True)
        if bom:
            for component in bom:
                comp_text = f"{component.get('component_name','')} ({component.get('type','')}) x {component.get('qty_required',1)}"
                ttk.Label(bom_frame, text=comp_text).pack(anchor='w', pady=2)
        else:
            ttk.Label(bom_frame, text="No BOM defined", style='Info.TLabel').pack(anchor='w')

        # Availability frame
        avail_frame = ttk.LabelFrame(self.dialog, text="Stock Availability", padding=10)
        avail_frame.pack(pady=10, padx=10, fill='x')
        if availability:
            for loc in availability:
                avail_text = f"{loc.get('warehouse_name','Unknown')} ({loc.get('city','')}) : {loc.get('available_now', 0)} units"
                ttk.Label(avail_frame, text=avail_text).pack(anchor='w', pady=2)
        else:
            ttk.Label(avail_frame, text="No availability data", style='Info.TLabel').pack(anchor='w')

class PCBuilderModule:
    """Custom PC Builder - with dynamic component types"""
    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        self.db = app.db
        self.selected_components = {}
        self.create_ui()

    def create_ui(self):
        """Create PC builder interface"""
        try:
            print('[DEBUG] PCBuilder: creating UI')
            ttk.Label(self.parent, text="Custom PC Builder", style='Title.TLabel').pack(pady=20)
            ttk.Label(self.parent, text="Select components to build your custom PC", style='Info.TLabel').pack()
        except Exception as e:
            print('[DEBUG] PCBuilder: UI label error', e)

        # Component selection frame
        self.select_frame = ttk.Frame(self.parent)
        self.select_frame.pack(pady=20, padx=20, fill='both', expand=True)

        # Get component types dynamically from database
        try:
            types_result = self.db.execute_query("SELECT DISTINCT type FROM component WHERE type IS NOT NULL ORDER BY type")
            component_types = [t['type'] for t in types_result]
            print('[DEBUG] PCBuilder: component_types ->', component_types)
        except Exception:
            component_types = []

        # If DB returned no types (or query failed), fall back to a sensible default list
        if not component_types:
            component_types = ['CPU', 'GPU', 'RAM', 'SSD', 'PSU', 'MOTHERBOARD', 'CASE', 'COOLER']
            try:
                ttk.Label(self.parent, text="(Using default component types â€” database query returned no types)", style='Info.TLabel').pack(pady=4)
            except Exception:
                pass

        for idx, comp_type in enumerate(component_types):
            self.create_component_selector(self.select_frame, comp_type, idx)

        # ensure summary reflects initial state
        try:
            self.update_summary()
        except Exception as e:
            print('[DEBUG] PCBuilder: update_summary error', e)

        # Summary frame
        summary_frame = ttk.LabelFrame(self.parent, text="Build Summary", padding=10)
        summary_frame.pack(pady=10, padx=20, fill='x')

        self.summary_label = ttk.Label(summary_frame, text="No components selected", justify='left')
        self.summary_label.pack()

        # Total cost
        self.cost_label = ttk.Label(summary_frame, text="Total Cost: ₹0.00", style='Price.TLabel')
        self.cost_label.pack(pady=10)
        # Order Build button to place order for this custom build
        # Prominent order button - always visible and uses same flow as product ordering
        self.order_btn = ttk.Button(summary_frame, text="Place Order for Build", command=self.order_build, style='Success.TButton')
        self.order_btn.pack(pady=6)
        # start disabled until components selected
        try:
            self.order_btn.state(['disabled'])
        except Exception:
            try:
                self.order_btn.config(state='disabled')
            except Exception:
                pass

    def create_component_selector(self, parent, comp_type, row):
        """Create component selector row"""
        ttk.Label(parent, text=f"{comp_type}:", font=('Arial', 10, 'bold')).grid(row=row, column=0, padx=10, pady=5, sticky='w')

        # Get components of this type
        try:
            components = self.db.execute_query("SELECT * FROM component WHERE type = %s ORDER BY name", (comp_type,))
        except Exception:
            components = []

        comp_var = tk.StringVar()
        combo = ttk.Combobox(parent, textvariable=comp_var, width=40, state='readonly')
        combo['values'] = [f"{c['component_id']}: {c['name']} - ₹{c.get('base_cost',0):,.2f}" for c in components]
        combo.grid(row=row, column=1, padx=10, pady=5)
        combo.bind('<<ComboboxSelected>>', lambda e: self.update_selection(comp_type, comp_var.get(), components))

    def update_selection(self, comp_type, selection, components):
        """Update component selection"""
        if not selection:
            return
        comp_id = int(selection.split(':')[0])
        component = next((c for c in components if c['component_id'] == comp_id), None)
        if component:
            self.selected_components[comp_type] = component
            self.update_summary()

    def update_summary(self):
        """Update build summary"""
        if not self.selected_components:
            self.summary_label.config(text="No components selected")
            self.cost_label.config(text="Total Cost: ₹0.00")
            try:
                if hasattr(self, 'order_btn'):
                    self.order_btn.state(['disabled'])
            except:
                try:
                    if hasattr(self, 'order_btn'):
                        self.order_btn.config(state='disabled')
                except:
                    pass
            return

        summary_text = ""
        total_cost = 0
        for comp_type, component in self.selected_components.items():
            summary_text += f"{comp_type}: {component.get('name')} (₹{component.get('base_cost',0):,.2f})\n"
            total_cost += float(component.get('base_cost', 0))

        self.summary_label.config(text=summary_text)
        self.cost_label.config(text=f"Total Cost: ₹{total_cost:,.2f}")
        try:
            if hasattr(self, 'order_btn'):
                self.order_btn.state(['!disabled'] if self.selected_components else ['disabled'])
        except:
            try:
                if hasattr(self, 'order_btn'):
                    self.order_btn.config(state='normal' if self.selected_components else 'disabled')
            except:
                pass


    def order_build(self):
        """Place order for custom PC build"""
        if not getattr(self.app, 'current_customer_id', None):
            messagebox.showwarning("Not Logged In", "Please login to place orders")
            self.app.show_customer_login()
            return

        if not self.selected_components:
            messagebox.showwarning("No Components", "Please select components for your custom PC")
            return

        CustomBuildOrderDialog(self.parent, self.app, self.selected_components)


class CustomBuildOrderDialog:
    """Dialog to place order for custom PC build"""

    def __init__(self, parent, app, selected_components):
        self.app = app
        self.selected_components = selected_components
        self.customer_id = int(app.current_customer_id)
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("Place Order for Custom PC Build")
        self.dialog.geometry("500x700")
        self.dialog.transient(parent)
        self.dialog.grab_set()
        
        # Calculate base cost
        self.base_cost = sum(float(c.get('base_cost', 0)) for c in selected_components.values())
        
        self.create_ui()

    def create_ui(self):
        """Create order form"""
        ttk.Label(self.dialog, text="Order Details", style='Heading.TLabel').pack(pady=10)

        # Build summary frame
        product_frame = ttk.LabelFrame(self.dialog, text="Your Custom Build", padding=10)
        product_frame.pack(pady=10, padx=10, fill='x')
        
        # Show components
        for comp_type, component in self.selected_components.items():
            ttk.Label(product_frame, text=f"{comp_type}: {component.get('name')}").pack(anchor='w')
        
        # Price display
        self.total_price_var = tk.StringVar(value=f"Price: ₹{self.base_cost:,.2f}")
        ttk.Label(product_frame, textvariable=self.total_price_var).pack(anchor='w', pady=5)

        # Quantity
        qty_frame = ttk.Frame(self.dialog)
        qty_frame.pack(pady=10)
        ttk.Label(qty_frame, text="Quantity:").pack(side='left', padx=5)
        self.qty_var = tk.IntVar(value=1)
        sb = ttk.Spinbox(qty_frame, from_=1, to=100, textvariable=self.qty_var, width=10)
        sb.pack(side='left', padx=5)
        try:
            self.qty_var.trace_add('write', lambda *a: self.update_total_price())
        except:
            self.qty_var.trace('w', lambda *a: self.update_total_price())

        # Warehouse
        warehouse_frame = ttk.LabelFrame(self.dialog, text="Select Warehouse", padding=10)
        warehouse_frame.pack(pady=10, padx=10, fill='x')
        try:
            warehouses = self.app.db.execute_query("SELECT * FROM warehouse WHERE is_active = TRUE")
        except:
            warehouses = []

        self.warehouse_var = tk.StringVar()
        for wh in warehouses:
            ttk.Radiobutton(warehouse_frame, text=f"{wh.get('name','')} - {wh.get('city','')}", 
                          variable=self.warehouse_var, value=str(wh.get('warehouse_id'))).pack(anchor='w', pady=2)
        if warehouses:
            self.warehouse_var.set(str(warehouses[0].get('warehouse_id')))

        # Address
        addr_frame = ttk.LabelFrame(self.dialog, text="Select Address", padding=10)
        addr_frame.pack(pady=10, padx=10, fill='x')
        self.addr_frame = addr_frame

        # Buttons - create BEFORE refresh so button exists
        btn_frame = ttk.Frame(self.dialog)
        btn_frame.pack(pady=20)
        self.place_btn = ttk.Button(btn_frame, text="Place Order for Build", command=self.place_order, style='Success.TButton')
        self.place_btn.pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Cancel", command=self.dialog.destroy).pack(side='left', padx=5)
        
        # Now refresh addresses and enable/disable button accordingly
        self.refresh_addresses()

    def refresh_addresses(self):
        for widget in self.addr_frame.winfo_children():
            widget.destroy()
        try:
            addresses = self.app.db.execute_query("SELECT * FROM address WHERE customer_id = %s", (self.customer_id,))
        except:
            addresses = []
        
        self.addr_var = tk.StringVar()
        self.addresses = addresses
        self.no_addresses = not addresses
        
        if not addresses:
            ttk.Label(self.addr_frame, text="No addresses saved. Please add an address.", 
                     style='Info.TLabel', wraplength=420).pack(anchor='w', pady=4)
            add_btn = ttk.Button(self.addr_frame, text="Add Address", style='Success.TButton', 
                               command=self.open_add_address)
            add_btn.pack(anchor='w', pady=6)
        else:
            for addr in addresses:
                addr_text = f"{addr.get('label', 'Address')} - {addr.get('city','')}"
                ttk.Radiobutton(self.addr_frame, text=addr_text, variable=self.addr_var, 
                              value=str(addr.get('address_id'))).pack(anchor='w', pady=2)
            self.addr_var.set(str(addresses[0].get('address_id')))
        
        if hasattr(self, 'place_btn'):
            try:
                self.place_btn.state(['disabled'] if self.no_addresses else ['!disabled'])
            except:
                self.place_btn.config(state='disabled' if self.no_addresses else 'normal')

    def open_add_address(self):
        from customer_module import AddAddressDialog
        dlg = AddAddressDialog(self.dialog, self.app, self.customer_id)
        self.dialog.wait_window(dlg.dialog)
        self.refresh_addresses()

    def update_total_price(self):
        try:
            qty = int(self.qty_var.get() or 1)
        except:
            qty = 1
        total = self.base_cost * qty
        self.total_price_var.set(f"Price: ₹{total:,.2f}  (Unit: ₹{self.base_cost:,.2f})")

    def place_order(self):
        if not self.warehouse_var.get() or not self.addr_var.get():
            messagebox.showwarning("Missing Information", "Please select warehouse and address")
            return

        try:
            # Create order - same params as Browse Products
            order_args = [
                int(self.customer_id),           # customer_id
                int(self.warehouse_var.get()),   # warehouse_id
                int(self.customer_id),           # billing_customer_id
                int(self.addr_var.get()),        # billing_address_id
                int(self.customer_id),           # shipping_customer_id
                int(self.addr_var.get()),        # shipping_address_id
                None                             # OUT order_id
            ]

            raw = self.app.db.execute_procedure('sp_create_order', order_args)
            results, out = _parse_proc_results(raw)

            # Get order_id
            order_id = None
            if out:
                try:
                    order_id = int(out[-1])
                except:
                    for v in out:
                        if v is not None:
                            try:
                                order_id = int(v)
                                break
                            except:
                                pass

            if not order_id and isinstance(raw, dict):
                op = raw.get('out_params', {})
                if isinstance(op, dict):
                    for k, v in op.items():
                        if '_arg7' in k or '_arg6' in k:
                            try:
                                order_id = int(v)
                                break
                            except:
                                pass

            if not order_id and results and results[0]:
                try:
                    order_id = results[0][0].get('order_id') or results[0][0].get('id')
                except:
                    pass

            if not order_id:
                messagebox.showinfo("Order Created", "Order created but could not get order ID.")
                self.dialog.destroy()
                return

            # Insert order line manually for custom build
            # Use product_id=1 as a placeholder "Custom Build" product
            try:
                qty = int(self.qty_var.get())
                unit_price = self.base_cost
                
                # Insert order line directly
                insert_query = """
                INSERT INTO order_line (order_id, product_id, quantity, unit_price_at_order, line_discount)
                VALUES (%s, 1, %s, %s, 0)
                ON DUPLICATE KEY UPDATE quantity = %s, unit_price_at_order = %s
                """
                self.app.db.execute_query(insert_query, (order_id, qty, unit_price, qty, unit_price))
            except Exception as e:
                print(f"[DEBUG] Could not add order line: {e}")
            
            messagebox.showinfo("Success", f"Order #{order_id} created successfully!\nPlease proceed to payment.")
            self.dialog.destroy()
            PaymentDialog(self.dialog.master, self.app, int(order_id))

        except Exception as e:
            messagebox.showerror("Error", f"Failed to create order: {str(e)}")


class StockCheckerModule:
    """Stock availability checker"""
    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        self.db = app.db
        self.create_ui()

    def create_ui(self):
        """Create stock checker interface"""
        ttk.Label(self.parent, text="Stock Availability Checker", style='Title.TLabel').pack(pady=20)

        # Product selection
        select_frame = ttk.Frame(self.parent)
        select_frame.pack(pady=20)
        ttk.Label(select_frame, text="Select Product:", style='Heading.TLabel').grid(row=0, column=0, padx=10)

        try:
            products = self.app.db.execute_query("SELECT product_id, name FROM product WHERE is_active = TRUE")
        except Exception:
            products = []

        self.product_var = tk.StringVar()
        product_combo = ttk.Combobox(select_frame, textvariable=self.product_var, width=40, state='readonly')
        product_combo['values'] = [f"{p['product_id']}: {p['name']}" for p in products]
        product_combo.grid(row=0, column=1, padx=10)

        ttk.Button(select_frame, text="Check Stock", command=self.check_stock).grid(row=0, column=2, padx=10)

        # Results frame
        self.results_frame = ttk.LabelFrame(self.parent, text="Stock Status", padding=20)
        self.results_frame.pack(pady=20, padx=20, fill='both', expand=True)

    def check_stock(self):
        """Check stock availability"""
        selection = self.product_var.get()
        if not selection:
            messagebox.showwarning("Select Product", "Please select a product")
            return

        product_id = int(selection.split(':')[0])

        # Clear results
        for widget in self.results_frame.winfo_children():
            widget.destroy()

        # Get availability
        try:
            raw = self.app.db.execute_procedure('sp_check_product_availability', [product_id])
            results, _ = _parse_proc_results(raw)
            availability = results[0] if results and results[0] else []
        except Exception as e:
            messagebox.showerror("DB Error", f"Failed to fetch availability: {e}")
            availability = []

        if not availability:
            ttk.Label(self.results_frame, text="No stock information available", style='Info.TLabel').pack()
            return

        # Display results
        for loc in availability:
            available = int(loc.get('available_now', 0) or 0)
            status_color = 'green' if available > 5 else ('orange' if available > 0 else 'red')
            frame = ttk.Frame(self.results_frame)
            frame.pack(fill='x', pady=5)

            ttk.Label(frame, text=f"{loc.get('warehouse_name','Unknown')} ({loc.get('city','')}, {loc.get('state','')}):", font=('Arial', 10, 'bold')).pack(side='left')
            status_label = tk.Label(frame, text=f" {available} units ", bg=status_color, fg='white', font=('Arial', 10, 'bold'))
            status_label.pack(side='left', padx=10)

class CreateOrderDialog:
    """Dialog for creating new order"""
    def __init__(self, parent, app, product):
        self.app = app
        self.product = product
        self.customer_id = app.current_customer_id
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("Create Order")
        self.dialog.geometry("500x600")
        self.dialog.transient(parent)
        self.dialog.grab_set()
        self.create_ui()

    def create_ui(self):
        """Create order form"""
        ttk.Label(self.dialog, text="Create New Order", style='Heading.TLabel').pack(pady=10)

        # Product info
        product_frame = ttk.LabelFrame(self.dialog, text="Product", padding=10)
        product_frame.pack(pady=10, padx=10, fill='x')
        ttk.Label(product_frame, text=f"Product: {self.product.get('name','')}").pack(anchor='w')
        # show unit price and total price (qty * unit_price)
        try:
            self.unit_price = float(self.product.get('base_price', 0))
        except Exception:
            self.unit_price = 0.0
        self.total_price_var = tk.StringVar(value=f"Price: ₹{self.unit_price:,.2f}")
        ttk.Label(product_frame, textvariable=self.total_price_var).pack(anchor='w')

        # Quantity
        qty_frame = ttk.Frame(self.dialog)
        qty_frame.pack(pady=10)
        ttk.Label(qty_frame, text="Quantity:").pack(side='left', padx=5)
        self.qty_var = tk.IntVar(value=1)
        sb = ttk.Spinbox(qty_frame, from_=1, to=100, textvariable=self.qty_var, width=10)
        sb.pack(side='left', padx=5)
        try:
            # update total price when quantity changes
            self.qty_var.trace_add('write', lambda *a: self.update_total_price())
        except Exception:
            try:
                self.qty_var.trace('w', lambda *a: self.update_total_price())
            except Exception:
                pass

        # Warehouse selection
        warehouse_frame = ttk.LabelFrame(self.dialog, text="Select Warehouse", padding=10)
        warehouse_frame.pack(pady=10, padx=10, fill='x')
        try:
            warehouses = self.app.db.execute_query("SELECT * FROM warehouse WHERE is_active = TRUE")
        except Exception:
            warehouses = []

        self.warehouse_var = tk.StringVar()
        for wh in warehouses:
            ttk.Radiobutton(warehouse_frame, text=f"{wh.get('name','')} - {wh.get('city','')}", variable=self.warehouse_var, value=str(wh.get('warehouse_id'))).pack(anchor='w', pady=2)
        if warehouses:
            self.warehouse_var.set(str(warehouses[0].get('warehouse_id')))

        # Address selection
        addr_frame = ttk.LabelFrame(self.dialog, text="Select Address", padding=10)
        addr_frame.pack(pady=10, padx=10, fill='x')
        self.addr_frame = addr_frame
        self.refresh_addresses()

        # Buttons
        btn_frame = ttk.Frame(self.dialog)
        btn_frame.pack(pady=20)
        self.place_btn = ttk.Button(btn_frame, text="Place Order", command=self.place_order, style='Success.TButton')
        self.place_btn.pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Cancel", command=self.dialog.destroy).pack(side='left', padx=5)
        # ensure address list state is reflected after buttons exist
        try:
            self.refresh_addresses()
        except Exception:
            pass
    def refresh_addresses(self):
        # Clear previous address widgets
        for widget in self.addr_frame.winfo_children():
            widget.destroy()
        try:
            addresses = self.app.db.execute_query("SELECT * FROM address WHERE customer_id = %s", (self.customer_id,))
        except Exception:
            addresses = []
        self.addr_var = tk.StringVar()
        self.addresses = addresses
        self.no_addresses = False
        if not addresses:
            ttk.Label(self.addr_frame, text="No addresses saved. Please add an address before placing an order.", style='Info.TLabel', wraplength=420).pack(anchor='w', pady=4)
            self.no_addresses = True
            add_btn = ttk.Button(self.addr_frame, text="Add Address", style='Success.TButton', command=self.open_add_address)
            add_btn.pack(anchor='w', pady=6)
        else:
            for addr in addresses:
                addr_text = f"{addr.get('label', 'Address')} - {addr.get('city','')}"
                ttk.Radiobutton(self.addr_frame, text=addr_text, variable=self.addr_var, value=str(addr.get('address_id'))).pack(anchor='w', pady=2)
            if addresses:
                self.addr_var.set(str(addresses[0].get('address_id')))
        # Enable/disable Place Order button
        if hasattr(self, 'place_btn'):
            try:
                if self.no_addresses:
                    self.place_btn.state(['disabled'])
                else:
                    self.place_btn.state(['!disabled'])
            except Exception:
                self.place_btn.config(state='disabled' if self.no_addresses else 'normal')

    def open_add_address(self):
        # Import and open the address dialog, then refresh addresses after
        from customer_module import AddAddressDialog
        def after_address():
            self.refresh_addresses()
        dlg = AddAddressDialog(self.dialog, self.app, self.customer_id)
        # After dialog closes, refresh address list
        self.dialog.wait_window(dlg.dialog)
        after_address()

    def update_total_price(self):
        try:
            qty = int(self.qty_var.get() or 1)
        except Exception:
            qty = 1
        total = self.unit_price * qty
        try:
            self.total_price_var.set(f"Price: ₹{total:,.2f}  (Unit: ₹{self.unit_price:,.2f})")
        except Exception:
            self.total_price_var.set(f"Price: ₹{total:,.2f}")

    def place_order(self):
        """Place the order"""
        if not self.warehouse_var.get() or not self.addr_var.get():
            messagebox.showwarning("Missing Information", "Please select warehouse and address")
            return

        try:
            # Build arguments for sp_create_order - placeholders for OUT params included as None
            # Adjust argument order to match your stored procedure signature.
            order_args = [
                int(self.customer_id),
                int(self.warehouse_var.get()),
                int(self.customer_id),     # billing_customer_id (example)
                int(self.addr_var.get()),  # billing_address_id
                int(self.customer_id),     # shipping_customer_id (example)
                int(self.addr_var.get()),  # shipping_address_id
                None                       # OUT parameter placeholder for order_id
            ]

            raw = self.app.db.execute_procedure('sp_create_order', order_args)
            # Normalize results and out params
            results, out = _parse_proc_results(raw)

            # Debug output to terminal for troubleshooting
            try:
                print(f"[DEBUG] sp_create_order raw: {raw}")
                print(f"[DEBUG] parsed results: {results}, out: {out}")
            except Exception:
                pass

            # Try to obtain order_id from out params or resultset
            order_id = None

            # If out is a tuple (normalized), last element should be OUT param
            if out:
                try:
                    order_id = int(out[-1])
                except Exception:
                    # try to find any integer-like value in out
                    for v in out:
                        try:
                            if v is None:
                                continue
                            order_id = int(v)
                            break
                        except Exception:
                            continue

            # If still not found, check raw's original out_params (in case it's a dict)
            if not order_id and isinstance(raw, dict):
                op = raw.get('out_params')
                if isinstance(op, dict):
                    # try common key pattern
                    try:
                        if 'sp_create_order_arg7' in op:
                            order_id = int(op.get('sp_create_order_arg7'))
                    except Exception:
                        pass
                    # fallback: find the largest _argN key value assuming OUT is the highest arg
                    if not order_id:
                        try:
                            import re
                            maxk = None
                            maxn = -1
                            for k in op.keys():
                                m = re.search(r"_arg(\d+)$", k)
                                if m:
                                    n = int(m.group(1))
                                    if n > maxn:
                                        maxn = n; maxk = k
                            if maxk:
                                order_id = int(op.get(maxk))
                        except Exception:
                            pass

            # If not found, check any resultset rows for an order id
            if not order_id and results and results[0]:
                try:
                    possible = results[0][0]
                    order_id = possible.get('order_id') or possible.get('id') or order_id
                except Exception:
                    pass

            if not order_id:
                messagebox.showinfo("Order Created", "Order created successfully, but could not fetch order id.")
                self.dialog.destroy()
                return

            # Add order line
            self.app.db.execute_procedure('sp_add_order_line', [
                int(order_id),
                int(self.product.get('product_id')),
                int(self.qty_var.get()),
                0  # discount
            ])

            messagebox.showinfo("Success", f"Order #{order_id} created successfully!\nPlease proceed to payment.")
            self.dialog.destroy()

            # Show payment dialog
            PaymentDialog(self.dialog.master, self.app, int(order_id))

        except Exception as e:
            messagebox.showerror("Error", f"Failed to create order: {str(e)}")

class PaymentDialog:
    """Payment dialog with partial payment support"""
    def __init__(self, parent, app, order_id):
        self.app = app
        self.order_id = order_id
        self.parent = parent
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("Payment")
        self.dialog.geometry("400x400")
        self.dialog.transient(parent)
        self.dialog.grab_set()
        self.create_ui()

    def create_ui(self):
        """Create payment form with partial payment support"""
        ttk.Label(self.dialog, text=f"Payment for Order #{self.order_id}", style='Heading.TLabel').pack(pady=10)

        try:
            total_rows = self.app.db.execute_query("SELECT fn_order_total(%s) as total", (self.order_id,))
            total = float(total_rows[0].get('total', 0)) if total_rows else 0.0
        except Exception:
            total = 0.0

        try:
            bal_rows = self.app.db.execute_query("SELECT fn_order_balance(%s) as bal", (self.order_id,))
            balance = float(bal_rows[0].get('bal', 0)) if bal_rows else total
        except Exception:
            balance = total

        ttk.Label(self.dialog, text=f"Total Amount: ₹{total:,.2f}", style='Info.TLabel').pack(pady=4)
        ttk.Label(self.dialog, text=f"Outstanding Balance: ₹{balance:,.2f}", style='Price.TLabel').pack(pady=4)

        # Amount entry for partial payments
        amt_frame = ttk.Frame(self.dialog)
        amt_frame.pack(pady=10)
        ttk.Label(amt_frame, text="Pay Amount: ₹").pack(side='left', padx=5)
        self.amount_var = tk.DoubleVar(value=float(balance))
        ttk.Entry(amt_frame, textvariable=self.amount_var, width=15).pack(side='left')

        # Payment method
        method_frame = ttk.LabelFrame(self.dialog, text="Payment Method", padding=10)
        method_frame.pack(pady=10, padx=10, fill='x')

        self.method_var = tk.StringVar(value='UPI')
        for method in ['UPI', 'CARD', 'NET_BANKING', 'WALLET', 'CASH']:
            ttk.Radiobutton(method_frame, text=method, variable=self.method_var, value=method).pack(anchor='w', pady=2)

        # Buttons
        btn_frame = ttk.Frame(self.dialog)
        btn_frame.pack(pady=20)
        self.pay_btn = ttk.Button(btn_frame, text="Pay Now", command=self.process_payment, style='Success.TButton')
        self.pay_btn.pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Cancel", command=self.dialog.destroy).pack(side='left', padx=5)

    def process_payment(self):
        """Process payment with validation"""
        try:
            bal_rows = self.app.db.execute_query("SELECT fn_order_balance(%s) as bal", (self.order_id,))
            balance = float(bal_rows[0].get('bal', 0)) if bal_rows else 0.0
        except Exception:
            balance = 0.0

        try:
            amt = float(self.amount_var.get() or 0)
        except Exception:
            messagebox.showwarning("Invalid amount", "Please enter a valid numeric amount")
            return

        # Validate amount
        if amt <= 0 or amt > float(balance):
            messagebox.showwarning("Invalid amount", f"Enter an amount between ₹1 and ₹{balance:,.2f}")
            return

        # Record payment via stored procedure
        txn_ref = f"TXN-{random.randint(100000, 999999)}"
        try:
            # disable pay button to prevent duplicate clicks
            try:
                self.pay_btn.state(['disabled'])
            except Exception:
                try:
                    self.pay_btn.config(state='disabled')
                except Exception:
                    pass

            raw = self.app.db.execute_procedure('sp_record_payment', [
                int(self.order_id),
                self.method_var.get(),
                float(amt),
                txn_ref,
                None  # OUT param placeholder
            ])
            results, out = _parse_proc_results(raw)
            # commit if needed (depends on DatabaseConnection implementation)
            try:
                conn = getattr(self.app.db, '_connection', None)
                if conn:
                    conn.commit()
            except Exception:
                pass

            messagebox.showinfo("Success", f"Payment of ₹{amt:,.2f} successful!\nTransaction Ref: {txn_ref}")
            # Refresh orders view in the main app so status/balance updates
            try:
                self.app.show_customer_orders()
            except Exception:
                pass
            # Close parent order details window if present (to avoid stale view)
            try:
                if getattr(self.parent, 'winfo_exists', None) and self.parent is not self.app.root:
                    self.parent.destroy()
            except Exception:
                pass
            self.dialog.destroy()

        except Exception as e:
            messagebox.showerror("Error", f"Payment failed: {str(e)}")