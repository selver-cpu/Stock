#!/usr/bin/env python3
import sys
import sqlite3
from datetime import datetime
from PyQt6.QtWidgets import (QApplication, QMainWindow, QVBoxLayout, QHBoxLayout, 
                            QWidget, QLabel, QLineEdit, QPushButton, QListWidget, 
                            QListWidgetItem, QSpinBox, QMessageBox, QDialog, 
                            QFormLayout, QDialogButtonBox, QFrame, QScrollArea,
                            QGridLayout, QProgressBar, QGroupBox)
from PyQt6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, QRect
from PyQt6.QtGui import QFont, QColor, QPalette, QIcon, QPixmap
import os

class ModernStockManager(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Stok Manager - Puntori")
        self.setGeometry(100, 100, 400, 700)
        self.setStyleSheet("""
            QMainWindow {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #f8f9fa, stop:1 #e9ecef);
            }
            QLineEdit {
                background: white;
                border: 2px solid #dee2e6;
                border-radius: 12px;
                padding: 12px;
                font-size: 16px;
                font-weight: 500;
            }
            QLineEdit:focus {
                border: 2px solid #007AFF;
            }
            QPushButton {
                background: #007AFF;
                color: white;
                border: none;
                border-radius: 12px;
                padding: 12px 24px;
                font-size: 16px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: #0056CC;
            }
            QPushButton:pressed {
                background: #004499;
            }
            QPushButton.secondary {
                background: #34C759;
            }
            QPushButton.secondary:hover {
                background: #2DA54A;
            }
            QPushButton.danger {
                background: #FF3B30;
            }
            QPushButton.danger:hover {
                background: #D93225;
            }
            QListWidget {
                background: white;
                border: none;
                border-radius: 12px;
                padding: 8px;
                font-size: 14px;
            }
            QListWidget::item {
                background: white;
                border: 1px solid #e9ecef;
                border-radius: 8px;
                padding: 12px;
                margin: 4px;
            }
            QListWidget::item:selected {
                background: #007AFF;
                color: white;
            }
            QLabel {
                color: #1d1d1f;
                font-weight: 500;
            }
            QLabel.title {
                font-size: 24px;
                font-weight: 700;
                color: #1d1d1f;
            }
            QLabel.subtitle {
                font-size: 18px;
                font-weight: 600;
                color: #424245;
            }
            QLabel.info {
                font-size: 14px;
                color: #6e6e73;
            }
            QGroupBox {
                background: white;
                border: none;
                border-radius: 12px;
                padding-top: 20px;
                font-weight: 600;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 10px 0 10px;
            }
            QProgressBar {
                border: none;
                border-radius: 8px;
                background: #e9ecef;
                height: 8px;
            }
            QProgressBar::chunk {
                background: #34C759;
                border-radius: 8px;
            }
        """)
        
        # Initialize database
        self.init_db()
        
        # Setup UI
        self.setup_ui()
        
        # Load materials
        self.load_materials()
        
        # Current material
        self.current_material_id = None
        
        # Auto-focus on barcode
        self.barcode_input.setFocus()
    
    def init_db(self):
        self.conn = sqlite3.connect('stock.db')
        self.cursor = self.conn.cursor()
        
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
    
    def setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Main layout
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(20)
        main_layout.setContentsMargins(20, 20, 20, 20)
        
        # Header
        header_layout = QVBoxLayout()
        
        title = QLabel("Stok Manager")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header_layout.addWidget(title)
        
        subtitle = QLabel("Puntori")
        subtitle.setObjectName("subtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("color: #6e6e73; margin-bottom: 10px;")
        header_layout.addWidget(subtitle)
        
        main_layout.addLayout(header_layout)
        
        # Scan section
        scan_group = QGroupBox("Skano Barkod")
        scan_layout = QVBoxLayout()
        
        self.barcode_input = QLineEdit()
        self.barcode_input.setPlaceholderText("Vendos barkodin këtu...")
        self.barcode_input.returnPressed.connect(self.scan_barcode)
        scan_layout.addWidget(self.barcode_input)
        
        # Quantity selector
        quantity_layout = QHBoxLayout()
        quantity_label = QLabel("Sasia:")
        quantity_layout.addWidget(quantity_label)
        
        self.quantity_spin = QSpinBox()
        self.quantity_spin.setRange(1, 100)
        self.quantity_spin.setValue(1)
        quantity_layout.addWidget(self.quantity_spin)
        
        quantity_layout.addStretch()
        scan_layout.addLayout(quantity_layout)
        
        scan_group.setLayout(scan_layout)
        main_layout.addWidget(scan_group)
        
        # Current material display
        self.current_material_label = QLabel("")
        self.current_material_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.current_material_label.setStyleSheet("""
            QLabel {
                background: white;
                border: 2px solid #e9ecef;
                border-radius: 12px;
                padding: 16px;
                font-size: 16px;
                font-weight: 600;
                margin: 10px 0;
            }
        """)
        main_layout.addWidget(self.current_material_label)
        
        # Action buttons
        button_layout = QGridLayout()
        
        self.use_btn = QPushButton("Përdor Material")
        self.use_btn.clicked.connect(self.register_usage)
        self.use_btn.setObjectName("primary")
        button_layout.addWidget(self.use_btn, 0, 0)
        
        self.add_btn = QPushButton("Shto Material")
        self.add_btn.clicked.connect(self.add_material)
        self.add_btn.setObjectName("secondary")
        button_layout.addWidget(self.add_btn, 0, 1)
        
        self.stock_btn = QPushButton("Shiko Stokun")
        self.stock_btn.clicked.connect(self.view_stock)
        self.stock_btn.setObjectName("secondary")
        button_layout.addWidget(self.stock_btn, 1, 0)
        
        self.order_btn = QPushButton("Porositë")
        self.order_btn.clicked.connect(self.show_orders_needed)
        self.order_btn.setStyleSheet("background: #FF9500;")
        button_layout.addWidget(self.order_btn, 1, 1)
        
        main_layout.addLayout(button_layout)
        
        # Stock list
        stock_group = QGroupBox("Stoku Aktual")
        stock_layout = QVBoxLayout()
        
        self.stock_list = QListWidget()
        stock_layout.addWidget(self.stock_list)
        
        stock_group.setLayout(stock_layout)
        main_layout.addWidget(stock_group)
    
    def load_materials(self):
        self.stock_list.clear()
        
        self.cursor.execute('SELECT name, quantity, min_quantity, unit FROM materials ORDER BY name')
        materials = self.cursor.fetchall()
        
        for name, quantity, min_quantity, unit in materials:
            # Calculate stock status
            status_color = "#34C759"  # Green
            status_text = "OK"
            
            if quantity <= 0:
                status_color = "#FF3B30"  # Red
                status_text = "Mbaruar"
            elif quantity < min_quantity:
                status_color = "#FF9500"  # Orange
                status_text = "I Ulët"
            
            # Create item
            item_text = f"{name}\n{quantity} {unit} (Min: {min_quantity}) - {status_text}"
            item = QListWidgetItem(item_text)
            
            # Style based on status
            if quantity <= 0:
                item.setStyleSheet("""
                    QListWidget::item {
                        background: #ffebee;
                        border-left: 4px solid #FF3B30;
                    }
                """)
            elif quantity < min_quantity:
                item.setStyleSheet("""
                    QListWidget::item {
                        background: #fff8e1;
                        border-left: 4px solid #FF9500;
                    }
                """)
            else:
                item.setStyleSheet("""
                    QListWidget::item {
                        background: #e8f5e8;
                        border-left: 4px solid #34C759;
                    }
                """)
            
            self.stock_list.addItem(item)
    
    def scan_barcode(self):
        barcode = self.barcode_input.text().strip()
        if not barcode:
            return
        
        self.cursor.execute('SELECT id, name, quantity, min_quantity, unit FROM materials WHERE barcode = ?', (barcode,))
        result = self.cursor.fetchone()
        
        if result:
            material_id, name, quantity, min_quantity, unit = result
            self.current_material_id = material_id
            
            # Update display
            status = "OK" if quantity >= min_quantity else "I ULËT" if quantity > 0 else "MBARUAR"
            color = "#34C759" if quantity >= min_quantity else "#FF9500" if quantity > 0 else "#FF3B30"
            
            self.current_material_label.setText(f"Material: {name}\nStok: {quantity} {unit}\nStatus: {status}")
            self.current_material_label.setStyleSheet(f"""
                QLabel {{
                    background: white;
                    border: 2px solid {color};
                    border-radius: 12px;
                    padding: 16px;
                    font-size: 16px;
                    font-weight: 600;
                    margin: 10px 0;
                }}
            """)
            
            # Auto-register after 2 seconds
            QTimer.singleShot(2000, self.auto_register_usage)
        else:
            self.current_material_label.setText(f"Material me barkod '{barcode}' nuk u gjet!")
            self.current_material_label.setStyleSheet("""
                QLabel {
                    background: #ffebee;
                    border: 2px solid #FF3B30;
                    border-radius: 12px;
                    padding: 16px;
                    font-size: 16px;
                    font-weight: 600;
                    margin: 10px 0;
                }
            """)
        
        self.barcode_input.clear()
        self.barcode_input.setFocus()
    
    def auto_register_usage(self):
        if self.current_material_id:
            self.register_usage()
    
    def register_usage(self):
        if not self.current_material_id:
            QMessageBox.warning(self, "Gabim", "Skanoni një material së pari!")
            return
        
        quantity = self.quantity_spin.value()
        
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
        
        QMessageBox.information(self, "Sukses", f"U regjistrua përdorimi: {quantity} copë")
        
        # Reset
        self.current_material_id = None
        self.current_material_label.setText("")
        self.barcode_input.setFocus()
    
    def add_material(self):
        dialog = AddMaterialDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.load_materials()
    
    def view_stock(self):
        self.load_materials()
    
    def show_orders_needed(self):
        dialog = OrdersDialog(self)
        dialog.exec()
    
    def __del__(self):
        if hasattr(self, 'conn'):
            self.conn.close()

class AddMaterialDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Shto Material")
        self.setFixedSize(400, 450)
        self.setStyleSheet("""
            QDialog {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #f8f9fa, stop:1 #e9ecef);
            }
            QLineEdit, QSpinBox {
                background: white;
                border: 2px solid #dee2e6;
                border-radius: 8px;
                padding: 8px;
                font-size: 14px;
            }
            QLineEdit:focus, QSpinBox:focus {
                border: 2px solid #007AFF;
            }
            QPushButton {
                background: #007AFF;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 8px 16px;
                font-size: 14px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: #0056CC;
            }
            QPushButton:pressed {
                background: #004499;
            }
            QPushButton#cancel {
                background: #6e6e73;
            }
            QPushButton#cancel:hover {
                background: #424245;
            }
        """)
        
        layout = QVBoxLayout(self)
        
        # Form
        form_layout = QFormLayout()
        
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Emri i materialit")
        form_layout.addRow("Emri:", self.name_input)
        
        self.barcode_input = QLineEdit()
        self.barcode_input.setPlaceholderText("Barkodi")
        form_layout.addRow("Barkodi:", self.barcode_input)
        
        self.quantity_input = QSpinBox()
        self.quantity_input.setRange(0, 10000)
        self.quantity_input.setValue(0)
        form_layout.addRow("Sasia Aktuale:", self.quantity_input)
        
        self.min_quantity_input = QSpinBox()
        self.min_quantity_input.setRange(1, 1000)
        self.min_quantity_input.setValue(5)
        form_layout.addRow("Sasia Minimale:", self.min_quantity_input)
        
        self.unit_input = QLineEdit()
        self.unit_input.setText("copë")
        form_layout.addRow("Njësia:", self.unit_input)
        
        layout.addLayout(form_layout)
        
        # Buttons
        button_layout = QHBoxLayout()
        
        save_btn = QPushButton("Ruaj")
        save_btn.clicked.connect(self.save_material)
        button_layout.addWidget(save_btn)
        
        cancel_btn = QPushButton("Anulo")
        cancel_btn.setObjectName("cancel")
        cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(cancel_btn)
        
        layout.addLayout(button_layout)
    
    def save_material(self):
        name = self.name_input.text().strip()
        barcode = self.barcode_input.text().strip()
        quantity = self.quantity_input.value()
        min_quantity = self.min_quantity_input.value()
        unit = self.unit_input.text().strip()
        
        if not name or not barcode:
            QMessageBox.warning(self, "Gabim", "Plotësoni emrin dhe barkodin!")
            return
        
        try:
            parent = self.parent()
            parent.cursor.execute('''
                INSERT INTO materials (name, barcode, quantity, min_quantity, unit)
                VALUES (?, ?, ?, ?, ?)
            ''', (name, barcode, quantity, min_quantity, unit))
            
            parent.conn.commit()
            QMessageBox.information(self, "Sukses", "Materiali u shtua me sukses!")
            self.accept()
            
        except sqlite3.IntegrityError:
            QMessageBox.warning(self, "Gabim", "Barkodi ekziston tashmë!")
        except Exception as e:
            QMessageBox.warning(self, "Gabim", f"Gabim: {str(e)}")

class OrdersDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Porositë e Nevojshme")
        self.setFixedSize(500, 600)
        self.setStyleSheet("""
            QDialog {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #f8f9fa, stop:1 #e9ecef);
            }
            QListWidget {
                background: white;
                border: none;
                border-radius: 12px;
                padding: 8px;
                font-size: 14px;
            }
            QListWidget::item {
                background: white;
                border: 1px solid #e9ecef;
                border-radius: 8px;
                padding: 12px;
                margin: 4px;
            }
            QPushButton {
                background: #007AFF;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 8px 16px;
                font-size: 14px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: #0056CC;
            }
            QPushButton:pressed {
                background: #004499;
            }
        """)
        
        layout = QVBoxLayout(self)
        
        # Title
        title = QLabel("Materialet që duhen porositur")
        title.setStyleSheet("font-size: 18px; font-weight: 700; margin-bottom: 10px;")
        layout.addWidget(title)
        
        # List
        self.orders_list = QListWidget()
        layout.addWidget(self.orders_list)
        
        # Generate button
        generate_btn = QPushButton("Gjenero Listë Porosie")
        generate_btn.clicked.connect(self.generate_order_list)
        layout.addWidget(generate_btn)
        
        # Load orders
        self.load_orders()
    
    def load_orders(self):
        self.orders_list.clear()
        
        parent = self.parent()
        parent.cursor.execute('''
            SELECT name, quantity, min_quantity, unit 
            FROM materials 
            WHERE quantity < min_quantity 
            ORDER BY (min_quantity - quantity) DESC
        ''')
        
        materials = parent.cursor.fetchall()
        
        if not materials:
            self.orders_list.addItem("Nuk ka materiale për porositë!")
        else:
            for name, current, min_q, unit in materials:
                needed = min_q - current
                item_text = f"{name}\n nevojiten: {needed} {unit} (aktuale: {current}, minimale: {min_q})"
                item = QListWidgetItem(item_text)
                item.setStyleSheet("""
                    QListWidget::item {
                        background: #fff8e1;
                        border-left: 4px solid #FF9500;
                    }
                """)
                self.orders_list.addItem(item)
    
    def generate_order_list(self):
        parent = self.parent()
        parent.cursor.execute('''
            SELECT name, quantity, min_quantity, unit 
            FROM materials 
            WHERE quantity < min_quantity 
            ORDER BY (min_quantity - quantity) DESC
        ''')
        
        materials = parent.cursor.fetchall()
        
        if not materials:
            QMessageBox.information(self, "Informacion", "Nuk ka materiale për porositë!")
            return
        
        order_list = "LISTË POROSIE - " + datetime.now().strftime("%d/%m/%Y %H:%M") + "\n"
        order_list += "=" * 50 + "\n\n"
        
        for name, current, min_q, unit in materials:
            needed = min_q - current
            order_list += f"Material: {name}\n"
            order_list += f"  Sasia e nevojshme: {needed} {unit}\n"
            order_list += f"  Stoku aktual: {current} {unit}\n"
            order_list += f"  Sasia minimale: {min_q} {unit}\n"
            order_list += "-" * 30 + "\n"
        
        # Save to file
        filename = f"porosi_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        with open(filename, "w") as f:
            f.write(order_list)
        
        QMessageBox.information(self, "Sukses", f"Lista e porosisë u ruajt në: {filename}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    
    # Set app style
    app.setStyle("Fusion")
    
    # Create and show window
    window = ModernStockManager()
    window.show()
    
    sys.exit(app.exec())
