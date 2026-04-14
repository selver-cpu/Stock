#!/usr/bin/env python3
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import sqlite3
from datetime import datetime
import barcode
from barcode.writer import ImageWriter
from PIL import Image, ImageTk
import os

class StockManager:
    def __init__(self, root):
        self.root = root
        self.root.title("Menaxhimi Stokut - Puntori")
        self.root.geometry("800x600")
        
        # Initialize database
        self.init_db()
        
        # Create GUI
        self.create_widgets()
        
        # Load materials
        self.load_materials()
    
    def init_db(self):
        self.conn = sqlite3.connect('stock.db')
        self.cursor = self.conn.cursor()
        
        # Create tables
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS materials (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                barcode TEXT UNIQUE,
                quantity INTEGER DEFAULT 0,
                min_quantity INTEGER DEFAULT 5,
                unit TEXT DEFAULT 'copë',
                last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS usage_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                material_id INTEGER,
                quantity_used INTEGER,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                notes TEXT,
                FOREIGN KEY (material_id) REFERENCES materials (id)
            )
        ''')
        
        self.conn.commit()
    
    def create_widgets(self):
        # Main frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Title
        title_label = ttk.Label(main_frame, text="MENAXHIMI STOKUT", font=('Arial', 16, 'bold'))
        title_label.grid(row=0, column=0, columnspan=3, pady=10)
        
        # Barcode input
        ttk.Label(main_frame, text="Skano Barkodin:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.barcode_entry = ttk.Entry(main_frame, font=('Arial', 12))
        self.barcode_entry.grid(row=1, column=1, pady=5, sticky=(tk.W, tk.E))
        self.barcode_entry.bind('<Return>', self.scan_barcode)
        
        # Manual quantity
        ttk.Label(main_frame, text="Sasia e Përdorur:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.quantity_var = tk.IntVar(value=1)
        quantity_spinbox = ttk.Spinbox(main_frame, from_=1, to=1000, textvariable=self.quantity_var, width=10)
        quantity_spinbox.grid(row=2, column=1, sticky=tk.W, pady=5)
        
        # Buttons
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=3, column=0, columnspan=3, pady=10)
        
        ttk.Button(button_frame, text="Regjistro Përdorimin", command=self.register_usage).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Shto Material", command=self.add_material).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Shiko Stokun", command=self.view_stock).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Porositë e nevojshme", command=self.show_orders_needed).pack(side=tk.LEFT, padx=5)
        
        # Current material display
        self.current_material_label = ttk.Label(main_frame, text="", font=('Arial', 12, 'bold'))
        self.current_material_label.grid(row=4, column=0, columnspan=3, pady=10)
        
        # Stock list
        self.tree = ttk.Treeview(main_frame, columns=('name', 'quantity', 'min_quantity', 'unit'), show='headings')
        self.tree.heading('name', text='Material')
        self.tree.heading('quantity', text='Sasia')
        self.tree.heading('min_quantity', text='Min. Sasia')
        self.tree.heading('unit', text='Njësia')
        
        self.tree.column('name', width=200)
        self.tree.column('quantity', width=100)
        self.tree.column('min_quantity', width=100)
        self.tree.column('unit', width=80)
        
        self.tree.grid(row=5, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S), pady=10)
        
        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(5, weight=1)
    
    def load_materials(self):
        # Clear tree
        for item in self.tree.get_children():
            self.tree.delete(item)
        
        # Load materials
        self.cursor.execute('SELECT name, quantity, min_quantity, unit FROM materials ORDER BY name')
        for row in self.cursor.fetchall():
            self.tree.insert('', tk.END, values=row)
    
    def scan_barcode(self, event=None):
        barcode = self.barcode_entry.get().strip()
        if not barcode:
            return
        
        # Find material by barcode
        self.cursor.execute('SELECT id, name, quantity, min_quantity, unit FROM materials WHERE barcode = ?', (barcode,))
        result = self.cursor.fetchone()
        
        if result:
            material_id, name, quantity, min_quantity, unit = result
            self.current_material_id = material_id
            self.current_material_label.config(text=f"Material: {name} | Stok: {quantity} {unit} | Min: {min_quantity} {unit}")
            
            # Auto-register usage after 2 seconds
            self.root.after(2000, self.auto_register_usage)
        else:
            messagebox.showwarning("Nuk u Gjet", f"Material me barkod '{barcode}' nuk u gjet!")
            self.current_material_label.config(text="")
        
        self.barcode_entry.delete(0, tk.END)
    
    def auto_register_usage(self):
        if hasattr(self, 'current_material_id'):
            self.register_usage()
    
    def register_usage(self):
        if not hasattr(self, 'current_material_id'):
            messagebox.showwarning("Gabim", "Skanoni një material së pari!")
            return
        
        quantity = self.quantity_var.get()
        
        # Update quantity
        self.cursor.execute('UPDATE materials SET quantity = quantity - ?, last_updated = CURRENT_TIMESTAMP WHERE id = ?', 
                          (quantity, self.current_material_id))
        
        # Log usage
        self.cursor.execute('INSERT INTO usage_log (material_id, quantity_used) VALUES (?, ?)', 
                          (self.current_material_id, quantity))
        
        self.conn.commit()
        
        # Refresh
        self.load_materials()
        self.scan_barcode()  # Refresh current material display
        
        messagebox.showinfo("Sukses", f"U regjistrua përdorimi: {quantity} copë")
    
    def add_material(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Shto Material")
        dialog.geometry("400x300")
        
        # Input fields
        ttk.Label(dialog, text="Emri i Materialit:").grid(row=0, column=0, sticky=tk.W, padx=10, pady=5)
        name_entry = ttk.Entry(dialog, width=30)
        name_entry.grid(row=0, column=1, padx=10, pady=5)
        
        ttk.Label(dialog, text="Barkodi:").grid(row=1, column=0, sticky=tk.W, padx=10, pady=5)
        barcode_entry = ttk.Entry(dialog, width=30)
        barcode_entry.grid(row=1, column=1, padx=10, pady=5)
        
        ttk.Label(dialog, text="Sasia Aktuale:").grid(row=2, column=0, sticky=tk.W, padx=10, pady=5)
        quantity_entry = ttk.Entry(dialog, width=30)
        quantity_entry.insert(0, "0")
        quantity_entry.grid(row=2, column=1, padx=10, pady=5)
        
        ttk.Label(dialog, text="Sasia Minimale:").grid(row=3, column=0, sticky=tk.W, padx=10, pady=5)
        min_quantity_entry = ttk.Entry(dialog, width=30)
        min_quantity_entry.insert(0, "5")
        min_quantity_entry.grid(row=3, column=1, padx=10, pady=5)
        
        ttk.Label(dialog, text="Njësia:").grid(row=4, column=0, sticky=tk.W, padx=10, pady=5)
        unit_entry = ttk.Entry(dialog, width=30)
        unit_entry.insert(0, "copë")
        unit_entry.grid(row=4, column=1, padx=10, pady=5)
        
        def save_material():
            try:
                name = name_entry.get().strip()
                barcode = barcode_entry.get().strip()
                quantity = int(quantity_entry.get())
                min_quantity = int(min_quantity_entry.get())
                unit = unit_entry.get().strip()
                
                if not name or not barcode:
                    messagebox.showwarning("Gabim", "Plotësoni emrin dhe barkodin!")
                    return
                
                self.cursor.execute('''
                    INSERT INTO materials (name, barcode, quantity, min_quantity, unit)
                    VALUES (?, ?, ?, ?, ?)
                ''', (name, barcode, quantity, min_quantity, unit))
                
                self.conn.commit()
                self.load_materials()
                dialog.destroy()
                messagebox.showinfo("Sukses", "Materiali u shtua me sukses!")
                
            except ValueError:
                messagebox.showwarning("Gabim", "Sasia dhe sasia minimale duhet të jenë numra!")
        
        ttk.Button(dialog, text="Ruaj", command=save_material).grid(row=5, column=0, columnspan=2, pady=20)
    
    def view_stock(self):
        self.load_materials()
    
    def show_orders_needed(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Porositë e Nevojshme")
        dialog.geometry("600x400")
        
        tree = ttk.Treeview(dialog, columns=('name', 'current', 'min', 'needed', 'unit'), show='headings')
        tree.heading('name', text='Material')
        tree.heading('current', text='Sasia Aktuale')
        tree.heading('min', text='Sasia Minimale')
        tree.heading('needed', text='Sasia e Nevojshme')
        tree.heading('unit', text='Njësia')
        
        tree.column('name', width=200)
        tree.column('current', width=100)
        tree.column('min', width=100)
        tree.column('needed', width=120)
        tree.column('unit', width=80)
        
        # Get materials that need ordering
        self.cursor.execute('''
            SELECT name, quantity, min_quantity, unit 
            FROM materials 
            WHERE quantity < min_quantity 
            ORDER BY (min_quantity - quantity) DESC
        ''')
        
        for row in self.cursor.fetchall():
            name, current, min_q, unit = row
            needed = min_q - current
            tree.insert('', tk.END, values=(name, current, min_q, needed, unit))
        
        tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        ttk.Button(dialog, text="Gjenero Listë Porosie", command=lambda: self.generate_order_list(dialog)).pack(pady=10)
    
    def generate_order_list(self, parent):
        self.cursor.execute('''
            SELECT name, quantity, min_quantity, unit 
            FROM materials 
            WHERE quantity < min_quantity 
            ORDER BY (min_quantity - quantity) DESC
        ''')
        
        order_list = "LISTË POROSIE - " + datetime.now().strftime("%d/%m/%Y") + "\n"
        order_list += "=" * 50 + "\n\n"
        
        for row in self.cursor.fetchall():
            name, current, min_q, unit = row
            needed = min_q - current
            order_list += f"{name}: {needed} {unit} (Aktuale: {current}, Min: {min_q})\n"
        
        # Save to file
        with open(f"porosi_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt", "w") as f:
            f.write(order_list)
        
        messagebox.showinfo("Sukses", f"Lista e porosisë u ruajt në file: porosi_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")
    
    def __del__(self):
        if hasattr(self, 'conn'):
            self.conn.close()

if __name__ == "__main__":
    root = tk.Tk()
    app = StockManager(root)
    root.mainloop()
