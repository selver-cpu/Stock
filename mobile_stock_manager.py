#!/usr/bin/env python3
import sys
import sqlite3
from datetime import datetime
from PyQt6.QtWidgets import (QApplication, QMainWindow, QVBoxLayout, QHBoxLayout, 
                            QWidget, QLabel, QLineEdit, QPushButton, QListWidget, 
                            QListWidgetItem, QSpinBox, QMessageBox, QDialog, 
                            QFormLayout, QDialogButtonBox, QFrame, QScrollArea,
                            QGridLayout, QProgressBar, QGroupBox, QSplitter,
                            QToolBar, QStackedWidget, QToolButton, QMenu)
from PyQt6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, QRect, QSize
from PyQt6.QtGui import QFont, QColor, QPalette, QIcon, QPixmap, QAction
import os

class MobileStockManager(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Stock Manager - Mobile Style")
        self.setGeometry(100, 100, 1200, 800)
        
        # Mobile style
        self.setStyleSheet("""
            QMainWindow {
                background: #f5f5f7;
            }
            QToolBar {
                background: #ffffff;
                border: none;
                border-bottom: 1px solid #e5e5e7;
                padding: 8px;
                spacing: 0;
            }
            QToolButton {
                background: transparent;
                border: none;
                padding: 8px;
                border-radius: 8px;
                font-size: 14px;
                font-weight: 500;
            }
            QToolButton:hover {
                background: #f0f0f2;
            }
            QToolButton:checked {
                background: #007AFF;
                color: white;
            }
            QToolButton#menuButton {
                background: transparent;
                border: none;
                padding: 8px;
                border-radius: 8px;
                font-size: 16px;
                font-weight: 600;
            }
            QToolButton#menuButton:hover {
                background: #f0f0f2;
            }
            QWidget#sidebar {
                background: #ffffff;
                border-right: 1px solid #e5e5e7;
                padding: 0;
            }
            QWidget#content {
                background: #f5f5f7;
                padding: 20px;
            }
            QLabel#headerTitle {
                font-size: 24px;
                font-weight: 700;
                color: #1d1d1f;
            }
            QLabel#userAvatar {
                background: #007AFF;
                color: white;
                border-radius: 25px;
                font-size: 20px;
                font-weight: 600;
                padding: 10px;
                min-width: 50px;
                min-height: 50px;
            }
            QLabel#userName {
                font-size: 16px;
                font-weight: 600;
                color: #1d1d1f;
            }
            QLabel#userRole {
                font-size: 14px;
                color: #6e6e73;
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
            QPushButton.danger {
                background: #FF3B30;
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
            QGroupBox {
                background: white;
                border: none;
                border-radius: 12px;
                padding-top: 20px;
                font-weight: 600;
                margin-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 10px 0 10px;
                color: #6e6e73;
                font-size: 12px;
                font-weight: 600;
            }
        """)
        
        # Initialize database
        self.init_db()
        
        # Setup UI
        self.setup_ui()
        
        # Load initial data
        self.load_materials()
        
        # Current material
        self.current_material_id = None
    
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
        # Central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Main layout
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        
        # Sidebar
        self.sidebar = self.create_sidebar()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(280)
        main_layout.addWidget(self.sidebar)
        
        # Content area
        self.content_area = self.create_content_area()
        self.content_area.setObjectName("content")
        main_layout.addWidget(self.content_area)
        
        # Show dashboard by default
        self.show_dashboard()
    
    def create_sidebar(self):
        sidebar = QWidget()
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # User section
        user_widget = QWidget()
        user_layout = QHBoxLayout(user_widget)
        user_layout.setContentsMargins(20, 20, 20, 20)
        
        # Avatar
        avatar = QLabel("A")
        avatar.setObjectName("userAvatar")
        avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        user_layout.addWidget(avatar)
        
        # User info
        user_info = QVBoxLayout()
        user_name = QLabel("Administrator")
        user_name.setObjectName("userName")
        user_role = QLabel("Admin")
        user_role.setObjectName("userRole")
        user_info.addWidget(user_name)
        user_info.addWidget(user_role)
        user_layout.addLayout(user_info)
        
        layout.addWidget(user_widget)
        
        # Navigation menu
        nav_group = QGroupBox("NAVIGIMI")
        nav_layout = QVBoxLayout()
        
        self.kategorit_btn = QToolButton()
        self.kategorit_btn.setText("  Kategoritë")
        self.kategorit_btn.setIcon(QIcon.fromTheme("folder"))
        self.kategorit_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.kategorit_btn.clicked.connect(self.show_categories)
        nav_layout.addWidget(self.kategorit_btn)
        
        self.porosi_btn = QToolButton()
        self.porosi_btn.setText("  Porosi")
        self.porosi_btn.setIcon(QIcon.fromTheme("document-new"))
        self.porosi_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.porosi_btn.clicked.connect(self.show_orders)
        nav_layout.addWidget(self.porosi_btn)
        
        self.historiku_btn = QToolButton()
        self.historiku_btn.setText("  Historiku")
        self.historiku_btn.setIcon(QIcon.fromTheme("document-open"))
        self.historiku_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.historiku_btn.clicked.connect(self.show_history)
        nav_layout.addWidget(self.historiku_btn)
        
        self.raporte_btn = QToolButton()
        self.raporte_btn.setText("  Raporte")
        self.raporte_btn.setIcon(QIcon.fromTheme("x-office-spreadsheet"))
        self.raporte_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.raporte_btn.clicked.connect(self.show_reports)
        nav_layout.addWidget(self.raporte_btn)
        
        nav_group.setLayout(nav_layout)
        layout.addWidget(nav_group)
        
        # Admin section
        admin_group = QGroupBox("ADMINISTRIM")
        admin_layout = QVBoxLayout()
        
        self.perdoruesit_btn = QToolButton()
        self.perdoruesit_btn.setText("  Përdoruesit")
        self.perdoruesit_btn.setIcon(QIcon.fromTheme("system-users"))
        self.perdoruesit_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.perdoruesit_btn.clicked.connect(self.show_users)
        admin_layout.addWidget(self.perdoruesit_btn)
        
        self.lejet_btn = QToolButton()
        self.lejet_btn.setText("  Lejet")
        self.lejet_btn.setIcon(QIcon.fromTheme("security-high"))
        self.lejet_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.lejet_btn.clicked.connect(self.show_permissions)
        admin_layout.addWidget(self.lejet_btn)
        
        self.cilsimet_btn = QToolButton()
        self.cilsimet_btn.setText("  Cilësimet")
        self.cilsimet_btn.setIcon(QIcon.fromTheme("preferences-system"))
        self.cilsimet_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.cilsimet_btn.clicked.connect(self.show_settings)
        admin_layout.addWidget(self.cilsimet_btn)
        
        admin_group.setLayout(admin_layout)
        layout.addWidget(admin_group)
        
        # Logout button
        self.logout_btn = QPushButton("Dil")
        self.logout_btn.setObjectName("danger")
        self.logout_btn.clicked.connect(self.close)
        layout.addWidget(self.logout_btn)
        
        layout.addStretch()
        return sidebar
    
    def create_content_area(self):
        content = QWidget()
        layout = QVBoxLayout(content)
        
        # Header
        header_layout = QHBoxLayout()
        
        self.menu_btn = QToolButton()
        self.menu_btn.setText("Menu")
        self.menu_btn.setObjectName("menuButton")
        header_layout.addWidget(self.menu_btn)
        
        header_layout.addStretch()
        
        self.header_title = QLabel("Dashboard")
        self.header_title.setObjectName("headerTitle")
        header_layout.addWidget(self.header_title)
        
        header_layout.addStretch()
        
        # Action buttons
        self.reset_btn = QToolButton()
        self.reset_btn.setText("Reset")
        header_layout.addWidget(self.reset_btn)
        
        self.minus_btn = QToolButton()
        self.minus_btn.setText("-")
        header_layout.addWidget(self.minus_btn)
        
        self.plus_btn = QToolButton()
        self.plus_btn.setText("+")
        header_layout.addWidget(self.plus_btn)
        
        self.done_btn = QToolButton()
        self.done_btn.setText("Done")
        header_layout.addWidget(self.done_btn)
        
        self.close_btn = QToolButton()
        self.close_btn.setText("X")
        self.close_btn.clicked.connect(self.close)
        header_layout.addWidget(self.close_btn)
        
        layout.addLayout(header_layout)
        
        # Stacked widget for different pages
        self.stacked_widget = QStackedWidget()
        layout.addWidget(self.stacked_widget)
        
        # Create pages
        self.dashboard_page = self.create_dashboard_page()
        self.categories_page = self.create_categories_page()
        self.orders_page = self.create_orders_page()
        self.history_page = self.create_history_page()
        self.reports_page = self.create_reports_page()
        self.users_page = self.create_users_page()
        self.permissions_page = self.create_permissions_page()
        self.settings_page = self.create_settings_page()
        
        # Add pages to stacked widget
        self.stacked_widget.addWidget(self.dashboard_page)
        self.stacked_widget.addWidget(self.categories_page)
        self.stacked_widget.addWidget(self.orders_page)
        self.stacked_widget.addWidget(self.history_page)
        self.stacked_widget.addWidget(self.reports_page)
        self.stacked_widget.addWidget(self.users_page)
        self.stacked_widget.addWidget(self.permissions_page)
        self.stacked_widget.addWidget(self.settings_page)
        
        return content
    
    def create_dashboard_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        
        # Quick stats
        stats_layout = QGridLayout()
        
        # Total materials
        total_materials = QLabel("0")
        total_materials.setStyleSheet("font-size: 32px; font-weight: 700; color: #007AFF;")
        total_label = QLabel("Materialet totale")
        total_label.setStyleSheet("font-size: 14px; color: #6e6e73;")
        
        stats_layout.addWidget(total_materials, 0, 0)
        stats_layout.addWidget(total_label, 1, 0)
        
        # Low stock
        low_stock = QLabel("0")
        low_stock.setStyleSheet("font-size: 32px; font-weight: 700; color: #FF9500;")
        low_label = QLabel("Stok i ulët")
        low_label.setStyleSheet("font-size: 14px; color: #6e6e73;")
        
        stats_layout.addWidget(low_stock, 0, 1)
        stats_layout.addWidget(low_label, 1, 1)
        
        # Out of stock
        out_stock = QLabel("0")
        out_stock.setStyleSheet("font-size: 32px; font-weight: 700; color: #FF3B30;")
        out_label = QLabel("Mbaruar")
        out_label.setStyleSheet("font-size: 14px; color: #6e6e73;")
        
        stats_layout.addWidget(out_stock, 0, 2)
        stats_layout.addWidget(out_label, 1, 2)
        
        layout.addLayout(stats_layout)
        
        # Quick actions
        actions_group = QGroupBox("Veprimet e Shpejta")
        actions_layout = QVBoxLayout()
        
        scan_btn = QPushButton("Skano Material")
        scan_btn.clicked.connect(self.scan_material)
        actions_layout.addWidget(scan_btn)
        
        add_btn = QPushButton("Shto Material")
        add_btn.clicked.connect(self.add_material)
        actions_layout.addWidget(add_btn)
        
        view_stock_btn = QPushButton("Shiko Stokun")
        view_stock_btn.clicked.connect(self.view_stock)
        actions_layout.addWidget(view_stock_btn)
        
        actions_group.setLayout(actions_layout)
        layout.addWidget(actions_group)
        
        # Recent activity
        recent_group = QGroupBox("Aktiviteti i Fundit")
        recent_layout = QVBoxLayout()
        
        self.recent_list = QListWidget()
        recent_layout.addWidget(self.recent_list)
        
        recent_group.setLayout(recent_layout)
        layout.addWidget(recent_group)
        
        layout.addStretch()
        return page
    
    def create_categories_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        
        title = QLabel("Kategoritë")
        title.setStyleSheet("font-size: 24px; font-weight: 700; margin-bottom: 20px;")
        layout.addWidget(title)
        
        # Add category form
        add_form = QGroupBox("Shto Kategori")
        form_layout = QFormLayout()
        
        self.category_name = QLineEdit()
        self.category_name.setPlaceholderText("Emri i kategorisë")
        form_layout.addRow("Emri:", self.category_name)
        
        add_category_btn = QPushButton("Shto Kategori")
        add_category_btn.clicked.connect(self.add_category)
        form_layout.addRow("", add_category_btn)
        
        add_form.setLayout(form_layout)
        layout.addWidget(add_form)
        
        # Categories list
        self.categories_list = QListWidget()
        layout.addWidget(self.categories_list)
        
        return page
    
    def create_orders_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        
        title = QLabel("Porosi")
        title.setStyleSheet("font-size: 24px; font-weight: 700; margin-bottom: 20px;")
        layout.addWidget(title)
        
        # Orders that need to be made
        needed_group = QGroupBox("Porositë e Nevojshme")
        needed_layout = QVBoxLayout()
        
        self.needed_list = QListWidget()
        needed_layout.addWidget(self.needed_list)
        
        generate_btn = QPushButton("Gjenero Listë Porosie")
        generate_btn.clicked.connect(self.generate_order_list)
        needed_layout.addWidget(generate_btn)
        
        needed_group.setLayout(needed_layout)
        layout.addWidget(needed_group)
        
        return page
    
    def create_history_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        
        title = QLabel("Historiku")
        title.setStyleSheet("font-size: 24px; font-weight: 700; margin-bottom: 20px;")
        layout.addWidget(title)
        
        self.history_list = QListWidget()
        layout.addWidget(self.history_list)
        
        return page
    
    def create_reports_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        
        title = QLabel("Raporte")
        title.setStyleSheet("font-size: 24px; font-weight: 700; margin-bottom: 20px;")
        layout.addWidget(title)
        
        # Report options
        options_layout = QVBoxLayout()
        
        stock_report_btn = QPushButton("Raport Stoku")
        stock_report_btn.clicked.connect(self.generate_stock_report)
        options_layout.addWidget(stock_report_btn)
        
        usage_report_btn = QPushButton("Raport Përdorimi")
        usage_report_btn.clicked.connect(self.generate_usage_report)
        options_layout.addWidget(usage_report_btn)
        
        layout.addLayout(options_layout)
        layout.addStretch()
        
        return page
    
    def create_users_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        
        title = QLabel("Përdoruesit")
        title.setStyleSheet("font-size: 24px; font-weight: 700; margin-bottom: 20px;")
        layout.addWidget(title)
        
        self.users_list = QListWidget()
        layout.addWidget(self.users_list)
        
        return page
    
    def create_permissions_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        
        title = QLabel("Lejet")
        title.setStyleSheet("font-size: 24px; font-weight: 700; margin-bottom: 20px;")
        layout.addWidget(title)
        
        self.permissions_list = QListWidget()
        layout.addWidget(self.permissions_list)
        
        return page
    
    def create_settings_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        
        title = QLabel("Cilësimet")
        title.setStyleSheet("font-size: 24px; font-weight: 700; margin-bottom: 20px;")
        layout.addWidget(title)
        
        # Settings options
        settings_layout = QFormLayout()
        
        # Database settings
        db_group = QGroupBox("Cilësimet e Database")
        db_layout = QVBoxLayout()
        
        backup_btn = QPushButton("Kopjo Backup")
        backup_btn.clicked.connect(self.backup_database)
        db_layout.addWidget(backup_btn)
        
        restore_btn = QPushButton("Rikthe Backup")
        restore_btn.clicked.connect(self.restore_database)
        db_layout.addWidget(restore_btn)
        
        db_group.setLayout(db_layout)
        layout.addWidget(db_group)
        
        layout.addStretch()
        return page
    
    # Navigation methods
    def show_dashboard(self):
        self.stacked_widget.setCurrentIndex(0)
        self.header_title.setText("Dashboard")
        self.update_dashboard_stats()
    
    def show_categories(self):
        self.stacked_widget.setCurrentIndex(1)
        self.header_title.setText("Kategoritë")
        self.load_categories()
    
    def show_orders(self):
        self.stacked_widget.setCurrentIndex(2)
        self.header_title.setText("Porosi")
        self.load_orders_needed()
    
    def show_history(self):
        self.stacked_widget.setCurrentIndex(3)
        self.header_title.setText("Historiku")
        self.load_history()
    
    def show_reports(self):
        self.stacked_widget.setCurrentIndex(4)
        self.header_title.setText("Raporte")
    
    def show_users(self):
        self.stacked_widget.setCurrentIndex(5)
        self.header_title.setText("Përdoruesit")
        self.load_users()
    
    def show_permissions(self):
        self.stacked_widget.setCurrentIndex(6)
        self.header_title.setText("Lejet")
        self.load_permissions()
    
    def show_settings(self):
        self.stacked_widget.setCurrentIndex(7)
        self.header_title.setText("Cilësimet")
    
    # Data loading methods
    def load_materials(self):
        # This will be used by various pages
        pass
    
    def update_dashboard_stats(self):
        # Get statistics
        self.cursor.execute('SELECT COUNT(*) FROM materials')
        total_count = self.cursor.fetchone()[0]
        
        self.cursor.execute('SELECT COUNT(*) FROM materials WHERE quantity < min_quantity AND quantity > 0')
        low_count = self.cursor.fetchone()[0]
        
        self.cursor.execute('SELECT COUNT(*) FROM materials WHERE quantity <= 0')
        out_count = self.cursor.fetchone()[0]
        
        # Update dashboard stats (you'll need to update the labels)
        # This is a placeholder - you'll need to store references to the labels
    
    def load_categories(self):
        # Placeholder for loading categories
        pass
    
    def load_orders_needed(self):
        self.needed_list.clear()
        
        self.cursor.execute('''
            SELECT name, quantity, min_quantity, unit 
            FROM materials 
            WHERE quantity < min_quantity 
            ORDER BY (min_quantity - quantity) DESC
        ''')
        
        materials = self.cursor.fetchall()
        
        if not materials:
            self.needed_list.addItem("Nuk ka materiale për porositë!")
        else:
            for name, current, min_q, unit in materials:
                needed = min_q - current
                item_text = f"{name} - nevojiten: {needed} {unit} (aktuale: {current})"
                self.needed_list.addItem(item_text)
    
    def load_history(self):
        self.history_list.clear()
        
        self.cursor.execute('''
            SELECT m.name, ul.quantity_used, ul.timestamp, ul.notes
            FROM usage_log ul
            JOIN materials m ON ul.material_id = m.id
            ORDER BY ul.timestamp DESC
            LIMIT 50
        ''')
        
        for name, quantity, timestamp, notes in self.cursor.fetchall():
            item_text = f"{name} - {quantity} copë - {timestamp}"
            if notes:
                item_text += f" - {notes}"
            self.history_list.addItem(item_text)
    
    def load_users(self):
        # Placeholder for loading users
        self.users_list.clear()
        self.users_list.addItem("Administrator - Admin")
        self.users_list.addItem("Përdorues - Standard")
    
    def load_permissions(self):
        # Placeholder for loading permissions
        self.permissions_list.clear()
        self.permissions_list.addItem("Lexim Stoku - Aktiv")
        self.permissions_list.addItem("Modifikim Stoku - Aktiv")
        self.permissions_list.addItem("Shtim Material - Aktiv")
    
    # Action methods
    def scan_material(self):
        # This would open a scanning dialog
        QMessageBox.information(self, "Skanim", "Funksioni i skanimit do të implementohet")
    
    def add_material(self):
        dialog = AddMaterialDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.load_materials()
            self.update_dashboard_stats()
    
    def view_stock(self):
        self.show_dashboard()
    
    def add_category(self):
        category_name = self.category_name.text().strip()
        if category_name:
            # Add category logic here
            self.categories_list.addItem(category_name)
            self.category_name.clear()
            QMessageBox.information(self, "Sukses", f"Kategoria '{category_name}' u shtua!")
    
    def generate_order_list(self):
        self.cursor.execute('''
            SELECT name, quantity, min_quantity, unit 
            FROM materials 
            WHERE quantity < min_quantity 
            ORDER BY (min_quantity - quantity) DESC
        ''')
        
        materials = self.cursor.fetchall()
        
        if not materials:
            QMessageBox.information(self, "Informacion", "Nuk ka materiale për porositë!")
            return
        
        order_list = "LISTË POROSIE - " + datetime.now().strftime("%d/%m/%Y %H:%M") + "\n"
        order_list += "=" * 50 + "\n\n"
        
        for name, current, min_q, unit in materials:
            needed = min_q - current
            order_list += f"{name}: {needed} {unit} (Aktuale: {current}, Min: {min_q})\n"
        
        filename = f"porosi_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        with open(filename, "w") as f:
            f.write(order_list)
        
        QMessageBox.information(self, "Sukses", f"Lista e porosisë u ruajt në: {filename}")
    
    def generate_stock_report(self):
        QMessageBox.information(self, "Raport", "Raporti i stokut do të gjenerohet")
    
    def generate_usage_report(self):
        QMessageBox.information(self, "Raport", "Raporti i përdorimit do të gjenerohet")
    
    def backup_database(self):
        QMessageBox.information(self, "Backup", "Backup i database do të krijohet")
    
    def restore_database(self):
        QMessageBox.information(self, "Restore", "Restore i database do të bëhet")
    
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
                background: #f5f5f7;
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

if __name__ == "__main__":
    app = QApplication(sys.argv)
    
    # Set app style
    app.setStyle("Fusion")
    
    # Create and show window
    window = MobileStockManager()
    window.show()
    
    sys.exit(app.exec())
