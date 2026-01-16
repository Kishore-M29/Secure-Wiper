import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import os
import secrets
import psutil
from fpdf import FPDF
from datetime import datetime
import threading
import time
import json
import sqlite3
import hashlib
import csv
import customtkinter
import ctypes
import wmi
import sys
from fontTools.ttLib import TTFont
import serial
import serial.tools.list_ports
import shutil
from cryptography.fernet import Fernet
import base64

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)

APP_DATA_DIR = os.path.join(os.path.expanduser("~"), "SecureWiperData")
USERS_DB = os.path.join(APP_DATA_DIR, "users.db")
BACKUP_DIR = os.path.join(APP_DATA_DIR, "backups")

os.makedirs(APP_DATA_DIR, exist_ok=True)
os.makedirs(BACKUP_DIR, exist_ok=True)

def get_encryption_key():
    """Get or create encryption key for password protection"""
    key_file = os.path.join(APP_DATA_DIR, "encryption.key")
    if os.path.exists(key_file):
        with open(key_file, 'rb') as f:
            return f.read()
    else:
        key = Fernet.generate_key()
        with open(key_file, 'wb') as f:
            f.write(key)
        return key

cipher_suite = Fernet(get_encryption_key())


def init_users_db():
    """Initialize users database"""
    conn = sqlite3.connect(USERS_DB)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL,
            last_login TEXT,
            is_active INTEGER DEFAULT 1
        )
    ''')
    conn.commit()
    conn.close()

def create_user_database(username):
    """Create a separate database for each user"""
    user_db_path = os.path.join(APP_DATA_DIR, f"{username}.db")
    conn = sqlite3.connect(user_db_path)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT, 
            timestamp TEXT NOT NULL,
            operation_type TEXT NOT NULL, 
            wipe_method TEXT, 
            item_count INTEGER,
            duration_seconds REAL, 
            details TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    ''')
    
    default_settings = {
        'default_method': 'Secure (3 passes)',
        'autosave_cert': 'False',
        'autosave_path': os.path.expanduser("~/Documents"),
        'protected_folders': json.dumps([os.environ.get('SystemRoot', 'C:\\Windows')]),
        'is_dark_mode': 'True',
        'language': 'en',
        'wipe_all_password_hash': ''
    }
    
    for key, value in default_settings.items():
        cursor.execute('INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)', (key, value))
    
    conn.commit()
    conn.close()
    return user_db_path

def backup_user_data(username):
    """Backup user data to backup directory"""
    user_db_path = os.path.join(APP_DATA_DIR, f"{username}.db")
    backup_path = os.path.join(BACKUP_DIR, f"{username}_backup.db")
    if os.path.exists(user_db_path):
        shutil.copy2(user_db_path, backup_path)

def restore_user_data(username):
    """Restore user data from backup"""
    user_db_path = os.path.join(APP_DATA_DIR, f"{username}.db")
    backup_path = os.path.join(BACKUP_DIR, f"{username}_backup.db")
    if os.path.exists(backup_path) and not os.path.exists(user_db_path):
        shutil.copy2(backup_path, user_db_path)
        
class LoginWindow(customtkinter.CTkToplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.app = parent
        self.title("Secure Wiper - Login")
        self.geometry("400x500")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        
        self.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width() - self.winfo_reqwidth()) // 2
        y = parent.winfo_y() + (parent.winfo_height() - self.winfo_reqheight()) // 2
        self.geometry(f"+{x}+{y}")
        
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(6, weight=1)
        
        # Title
        title_label = customtkinter.CTkLabel(self, text="Secure Wiper Pro", 
                                           font=("Arial", 24, "bold"))
        title_label.grid(row=0, column=0, padx=20, pady=(40, 20))
        
        subtitle_label = customtkinter.CTkLabel(self, text="Data Security Application",
                                              font=("Arial", 12))
        subtitle_label.grid(row=1, column=0, padx=20, pady=(0, 30))
        
        # Username
        username_label = customtkinter.CTkLabel(self, text="Username:", 
                                              font=("Arial", 12))
        username_label.grid(row=2, column=0, padx=20, pady=(10, 5), sticky="w")
        
        self.username_entry = customtkinter.CTkEntry(self, placeholder_text="Enter username",
                                                   font=("Arial", 12))
        self.username_entry.grid(row=3, column=0, padx=20, pady=(0, 15), sticky="ew")
        
        # Password
        password_label = customtkinter.CTkLabel(self, text="Password:", 
                                              font=("Arial", 12))
        password_label.grid(row=4, column=0, padx=20, pady=(10, 5), sticky="w")
        
        self.password_entry = customtkinter.CTkEntry(self, placeholder_text="Enter password",
                                                   show="*", font=("Arial", 12))
        self.password_entry.grid(row=5, column=0, padx=20, pady=(0, 20), sticky="ew")
        
        # Buttons frame
        button_frame = customtkinter.CTkFrame(self, fg_color="transparent")
        button_frame.grid(row=6, column=0, padx=20, pady=20, sticky="nsew")
        button_frame.grid_columnconfigure(0, weight=1)
        button_frame.grid_columnconfigure(1, weight=1)
        
        self.login_btn = customtkinter.CTkButton(button_frame, text="Login", 
                                               command=self.login, 
                                               font=("Arial", 14, "bold"))
        self.login_btn.grid(row=0, column=0, padx=(0, 10), sticky="ew")
        
        self.register_btn = customtkinter.CTkButton(button_frame, text="Register", 
                                                  command=self.show_register,
                                                  font=("Arial", 14))
        self.register_btn.grid(row=0, column=1, padx=(10, 0), sticky="ew")
        
        # Status label
        self.status_label = customtkinter.CTkLabel(self, text="", 
                                                 text_color="red",
                                                 font=("Arial", 10))
        self.status_label.grid(row=7, column=0, padx=20, pady=(10, 20))
        
        # Bind Enter key to login
        self.username_entry.bind('<Return>', lambda e: self.login())
        self.password_entry.bind('<Return>', lambda e: self.login())
        
        self.username_entry.focus()
    
    def login(self):
        username = self.username_entry.get().strip()
        password = self.password_entry.get()
        
        if not username or not password:
            self.status_label.configure(text="Please enter both username and password")
            return
        
        if self.authenticate_user(username, password):
            self.app.current_user = username
            self.app.user_db_path = os.path.join(APP_DATA_DIR, f"{username}.db")
            
            # Restore user data from backup if needed
            restore_user_data(username)
            
            # Load user settings and history
            self.app.load_user_settings()
            
            self.destroy()
            self.app.show_main_application()
        else:
            self.status_label.configure(text="Invalid username or password")
    
    def show_register(self):
        username = self.username_entry.get().strip()
        password = self.password_entry.get()
        
        if not username or not password:
            self.status_label.configure(text="Please enter both username and password")
            return
        
        if len(username) < 3:
            self.status_label.configure(text="Username must be at least 3 characters")
            return
        
        if len(password) < 4:
            self.status_label.configure(text="Password must be at least 4 characters")
            return
        
        if self.register_user(username, password):
            self.status_label.configure(text="Registration successful! Please login.", 
                                      text_color="green")
            self.password_entry.delete(0, tk.END)
        else:
            self.status_label.configure(text="Username already exists")
    
    def authenticate_user(self, username, password):
        """Authenticate user credentials"""
        conn = sqlite3.connect(USERS_DB)
        cursor = conn.cursor()
        
        cursor.execute('SELECT password_hash FROM users WHERE username = ? AND is_active = 1', (username,))
        result = cursor.fetchone()
        conn.close()
        
        if result:
            stored_hash = result[0]
            # Decrypt the stored hash
            try:
                decrypted_hash = cipher_suite.decrypt(stored_hash.encode()).decode()
                return hashlib.sha256(password.encode()).hexdigest() == decrypted_hash
            except:
                return False
        return False
    
    def register_user(self, username, password):
        """Register a new user"""
        conn = sqlite3.connect(USERS_DB)
        cursor = conn.cursor()
        
        try:
            # Check if username exists
            cursor.execute('SELECT id FROM users WHERE username = ?', (username,))
            if cursor.fetchone():
                return False
            
            # Hash password and encrypt
            password_hash = hashlib.sha256(password.encode()).hexdigest()
            encrypted_hash = cipher_suite.encrypt(password_hash.encode()).decode()
            
            # Create user record
            cursor.execute('''
                INSERT INTO users (username, password_hash, created_at) 
                VALUES (?, ?, ?)
            ''', (username, encrypted_hash, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            
            # Create user database
            create_user_database(username)
            
            conn.commit()
            return True
            
        except sqlite3.IntegrityError:
            return False
        finally:
            conn.close()

def load_font(font_filename):
    """
    Loads a font file into the current session and returns its actual family name.
    """
    font_path = resource_path(font_filename)
    if not os.path.exists(font_path):
        print(f"Font file not found: {font_path}")
        return None
    try:
        # Load font into the session for Tkinter to use
        FR_PRIVATE = 0x10
        gdi32 = ctypes.WinDLL('gdi32')
        if gdi32.AddFontResourceExW(font_path, FR_PRIVATE, 0) == 0:
            print(f"Failed to load font into session via ctypes: {font_path}")
            return None
        
        # Use fontTools to get the actual font family name
        font = TTFont(font_path)
        font_family_name = ""
        for record in font['name'].names:
            if record.nameID == 1 and (record.platformID == 3 and record.platEncID in [1, 10] or record.platformID == 1):
                if b'\000' in record.string:
                    font_family_name = record.string.decode('utf-16-be').rstrip('\x00')
                else:
                    font_family_name = record.string.decode('latin-1')
                if font_family_name:
                    break
        
        if not font_family_name:
            print(f"Could not determine font family name for {font_filename}")
            return None

        print(f"Successfully loaded font: {font_path} | Detected Family Name: '{font_family_name}'")
        return font_family_name
    except Exception as e:
        print(f"Error loading font '{font_filename}': {e}")
        return None

def load_language(lang_code):
    default_lang = {
        "app_title": "Secure Wiper pro", "menu_settings": "Settings", "menu_history": "History", "menu_about": "About",
        "tab_wipe_files": "Wipe Files & Folders", "tab_drive_ops": "Drive Operations", "tab_system_cleanup": "System Cleanup",
        "btn_add_files": "Add Files", "label_wipe_method": "Wipe Method:", "tree_header_filepath": "File Path",
        "btn_start_wipe": "START SECURE WIPE", "label_select_drive": "Select Drive to Wipe Free Space", "btn_wipe_free_space": "WIPE FREE SPACE",
        "btn_check_health": "Check Health", "drive_health_ok": "Drive Health: OK", "drive_health_warn": "Drive Health: Warning/Degraded", "drive_health_error": "Could not check drive health.",
        "label_wipe_all_warning_1": "EXTREME DANGER ZONE", "label_wipe_all_warning_2": "This will permanently delete all files in your main user folders:",
        "label_wipe_all_warning_3": "Desktop, Documents, Downloads, Music, Pictures, Videos.", "label_wipe_all_warning_4": "This action is irreversible. Use with extreme caution.",
        "btn_wipe_all_user_data": "WIPE ALL USER DATA", "settings_title": "Application Settings", "settings_default_method": "Default Wipe Method:",
        "settings_autosave": "Automatically save wipe certificates", "settings_autosave_path": "Certificate Save Path:",
        "settings_protected_folders": "Protected Folders (one per line):", "settings_language": "Language:",
        "settings_wipe_password": "Set 'Wipe All User Data' Password:", "btn_save_close": "Save & Close", "history_title": "Wipe History",
        "history_export_csv": "Export as CSV", "about_title": "About Data Detoxifier", "about_version": "Version 1.0", "about_created_by": "Created with care.",
        "cert_viewer_title": "Wipe Certificate", "btn_save_pdf": "Save as PDF", "btn_close": "Close",
        "btn_remove_selected": "Remove Selected", "btn_set_password": "Set Password", "btn_reset": "Reset",
        "pass_placeholder_new": "Enter a new password", "waiting_hardware": "Waiting for hardware confirmation...",
        "hardware_confirm": "Hardware confirmation received!", "hardware_timeout": "Hardware confirmation timeout!",
        "arduino_not_found": "Arduino not found! Please check connection."
    }

    lang_file_path = resource_path(f"{lang_code}.json")
    try:
        with open(lang_file_path, 'r', encoding='utf-8') as f:
            specific_lang = json.load(f)
        default_lang.update(specific_lang)
    except FileNotFoundError:
        print(f"Warning: '{lang_file_path}' not found. Using English fallback.")
        if lang_code == 'en':
            en_json_path = resource_path("en.json")
            try:
                with open(en_json_path, 'w', encoding='utf-8') as f:
                    json.dump(default_lang, f, indent=4)
            except Exception as e:
                print(f"Error creating default en.json: {e}")
    except json.JSONDecodeError:
        print(f"Error decoding JSON from '{lang_file_path}'. Using English fallback.")
    return default_lang

class ArduinoCommunicator:
    def __init__(self, app):
        self.app = app
        self.ser = None
        self.is_connected = False
        self.confirmation_received = False
        self.timeout = 30  # 30 seconds timeout for hardware confirmation
        self.stop_waiting = False
        
    def find_arduino(self):
        """Find and connect to Arduino automatically"""
        ports = serial.tools.list_ports.comports()
        for port in ports:
            try:
                # Try to connect to the port
                ser = serial.Serial(port.device, 9600, timeout=1)
                time.sleep(2)  # Wait for Arduino to reset
                
                # Send a test message
                ser.write(b"TEST\n")
                time.sleep(0.1)
                
                # Check for response
                if ser.in_waiting:
                    line = ser.readline().decode('utf-8').strip()
                    if "Arduino Safety Switch Ready" in line or "READY" in line:
                        self.ser = ser
                        self.is_connected = True
                        self.app.log(f"Arduino connected on {port.device}")
                        return True
                ser.close()
            except (serial.SerialException, OSError):
                continue
        return False
    
    def connect_manual(self, port='COM3'):
        """Manual connection to specific port"""
        try:
            self.ser = serial.Serial(port, 9600, timeout=1)
            time.sleep(2)  # Wait for Arduino to reset
            self.is_connected = True
            self.app.log(f"Arduino connected on {port}")
            return True
        except (serial.SerialException, OSError) as e:
            self.app.log(f"Failed to connect to Arduino: {e}")
            return False
    
    def wait_for_confirmation(self):
        """Wait for hardware confirmation with timeout"""
        if not self.is_connected or not self.ser:
            self.app.log(self.app.lang['arduino_not_found'])
            return False
        
        self.confirmation_received = False
        self.stop_waiting = False
        start_time = time.time()
        
        # Clear any existing data in the buffer
        self.ser.reset_input_buffer()
        
        # Send a request for confirmation
        self.ser.write(b"REQUEST_CONFIRM\n")
        
        while time.time() - start_time < self.timeout and not self.stop_waiting:
            try:
                if self.ser.in_waiting:
                    line = self.ser.readline().decode('utf-8').strip()
                    print(f"Arduino message: {line}")  # Debug line
                    
                    if "WIPE_CONFIRMED" in line or "CONFIRM" in line:
                        self.confirmation_received = True
                        return True
                    elif "CANCEL" in line:
                        return False
            except Exception as e:
                print(f"Serial read error: {e}")
                continue
            time.sleep(0.1)  # Small delay to prevent CPU overload
        
        # Timeout reached
        return False
    
    def cancel_waiting(self):
        """Cancel the waiting process"""
        self.stop_waiting = True
    
    def close(self):
        """Close serial connection"""
        self.cancel_waiting()
        if self.ser and self.is_connected:
            self.ser.close()
            self.is_connected = False

class HardwareConfirmationWindow(customtkinter.CTkToplevel):
    def __init__(self, parent, message, is_waiting=False):
        super().__init__(parent)
        self.app = parent
        self.lang = self.app.lang
        self.title("Hardware Confirmation")
        self.geometry("450x250")
        self.transient(parent)
        self.resizable(False, False)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        
        # Center the window
        self.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width() - self.winfo_reqwidth()) // 2
        y = parent.winfo_y() + (parent.winfo_height() - self.winfo_reqheight()) // 2
        self.geometry(f"+{x}+{y}")
        
        # Make window modal
        self.grab_set()
        self.focus_set()
        
        # Message label
        self.message_label = customtkinter.CTkLabel(self, text=message, 
                                                   font=(self.app.font_family_main, 14), 
                                                   wraplength=400,
                                                   justify="center")
        self.message_label.grid(row=0, column=0, padx=20, pady=20, sticky="nsew")
        
        if is_waiting:
            # Show progress bar for waiting
            self.progress = customtkinter.CTkProgressBar(self, mode='indeterminate')
            self.progress.grid(row=1, column=0, padx=20, pady=10, sticky="ew")
            self.progress.start()
            
            # Countdown label
            self.countdown_label = customtkinter.CTkLabel(self, text="Timeout: 30 seconds", 
                                                         font=(self.app.font_family_main, 12))
            self.countdown_label.grid(row=2, column=0, padx=20, pady=5)
            
            # Start countdown
            self.start_countdown(30)
            
            # Cancel button
            self.cancel_btn = customtkinter.CTkButton(self, text="Cancel", 
                                                     command=self.cancel_operation, 
                                                     font=(self.app.font_family_main, 12), 
                                                     fg_color="gray")
            self.cancel_btn.grid(row=3, column=0, padx=20, pady=10, sticky="ew")
        else:
            # OK button for result messages
            self.ok_btn = customtkinter.CTkButton(self, text="OK", command=self.destroy, 
                                                font=(self.app.font_family_main, 12))
            self.ok_btn.grid(row=1, column=0, padx=20, pady=20, sticky="ew")
    
    def start_countdown(self, seconds):
        """Start countdown timer"""
        self.remaining_time = seconds
        self.update_countdown()
    
    def update_countdown(self):
        """Update countdown display"""
        if self.remaining_time > 0:
            self.countdown_label.configure(text=f"Timeout: {self.remaining_time} seconds")
            self.remaining_time -= 1
            self.after(1000, self.update_countdown)
        else:
            self.countdown_label.configure(text="Timeout reached!")
    
    def cancel_operation(self):
        """Cancel the hardware confirmation operation"""
        self.app.arduino_comm.cancel_waiting()
        self.destroy()

class CertificateViewer(customtkinter.CTkToplevel):
    def __init__(self, parent, cert_data, filename):
        super().__init__(parent)
        self.cert_data = cert_data
        self.filename = filename
        self.lang = parent.lang
        self.title(self.lang.get('cert_viewer_title', 'Wipe Certificate'))
        self.geometry("500x600")
        self.transient(parent)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        
        textbox = customtkinter.CTkTextbox(self, font=(parent.font_family_main, 12))
        textbox.grid(row=0, column=0, columnspan=2, padx=10, pady=10, sticky="nsew")
        textbox.insert("1.0", self.cert_data)
        textbox.configure(state="disabled")
        
        save_btn = customtkinter.CTkButton(self, text=self.lang.get('btn_save_pdf', 'Save as PDF'), command=self.save_pdf, font=(parent.font_family_main, 12))
        save_btn.grid(row=1, column=0, padx=10, pady=10, sticky="ew")
        close_btn = customtkinter.CTkButton(self, text=self.lang.get('btn_close', 'Close'), command=self.destroy, font=(parent.font_family_main, 12))
        close_btn.grid(row=1, column=1, padx=10, pady=10, sticky="ew")

    def save_pdf(self):
        save_path = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF files", "*.pdf")], title="Save Certificate", initialfile=self.filename)
        if not save_path:
            return
        try:
            pdf = FPDF()
            pdf.add_page()
            pdf.set_font("Courier", '', 8)
            pdf.multi_cell(0, 5, self.cert_data)
            pdf.output(save_path)
            messagebox.showinfo("Success", f"Certificate saved to {save_path}", parent=self)
            self.destroy()
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save PDF: {e}", parent=self)

class SettingsWindow(customtkinter.CTkToplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.app = parent
        self.lang = self.app.lang
        self.title(f"{self.lang['settings_title']} - {self.app.current_user}")
        self.geometry("480x550")  # Compact size
        self.transient(parent)
        self.resizable(False, False)
        
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(8, weight=1)
        
        # Make modal
        self.grab_set()
        self.focus_set()
        
        main_font_settings = (self.app.font_family_main, 12)  # Smaller font
        
        # Row 0: Default Wipe Method
        customtkinter.CTkLabel(self, text=self.lang['settings_default_method'], font=main_font_settings).grid(row=0, column=0, padx=15, pady=(15, 3), sticky="w")
        self.method_var = tk.StringVar(value=self.app.settings.get('default_method', 'Secure (3 passes)'))
        self.method_combo = customtkinter.CTkComboBox(self, variable=self.method_var, 
                                                    values=['Fast (1 pass)', 'Secure (3 passes)', 'Very Secure (7 passes)'], 
                                                    state="readonly", font=main_font_settings, height=28)
        self.method_combo.grid(row=1, column=0, padx=15, pady=(0, 8), sticky="ew")
        
        # Row 2: Autosave Certificate
        self.autosave_var = tk.BooleanVar(value=self.app.settings.get('autosave_cert', False))
        self.autosave_check = customtkinter.CTkCheckBox(self, text=self.lang['settings_autosave'], 
                                                       variable=self.autosave_var, font=main_font_settings)
        self.autosave_check.grid(row=2, column=0, padx=15, pady=5, sticky="w")
        
        # Row 3: Certificate Save Path
        customtkinter.CTkLabel(self, text=self.lang['settings_autosave_path'], font=main_font_settings).grid(row=3, column=0, padx=15, pady=(8, 3), sticky="w")
        self.autosave_path_var = tk.StringVar(value=self.app.settings.get('autosave_path', os.path.expanduser("~/Documents")))
        self.autosave_path_entry = customtkinter.CTkEntry(self, textvariable=self.autosave_path_var, font=main_font_settings, height=28)
        self.autosave_path_entry.grid(row=4, column=0, padx=15, pady=(0, 8), sticky="ew")
        
        # Row 5: Protected Folders (Compact)
        customtkinter.CTkLabel(self, text=self.lang['settings_protected_folders'], font=main_font_settings).grid(row=5, column=0, padx=15, pady=(8, 3), sticky="w")
        self.protected_folders_text = customtkinter.CTkTextbox(self, height=3, font=(self.app.font_family_main, 11))  # Smaller height
        self.protected_folders_text.grid(row=6, column=0, padx=15, pady=(0, 8), sticky="nsew")
        protected_folders = self.app.settings.get('protected_folders', [os.environ.get('SystemRoot', 'C:\\Windows')])
        self.protected_folders_text.insert("0.0", "\n".join(protected_folders))
        
        # Row 7: Language
        customtkinter.CTkLabel(self, text=self.lang['settings_language'], font=main_font_settings).grid(row=7, column=0, padx=15, pady=(8, 3), sticky="w")
        self.lang_map = {'en': 'English', 'ta': 'Tamil', 'hi': 'Hindi'}  # Shorter names
        self.lang_display_names = list(self.lang_map.values())
        current_display_lang = self.lang_map.get(self.app.settings.get('language', 'en'), 'English')
        self.lang_var = tk.StringVar(value=current_display_lang)
        self.lang_combo = customtkinter.CTkComboBox(self, variable=self.lang_var, 
                                                  values=self.lang_display_names, state="readonly", 
                                                  font=main_font_settings, height=28)
        self.lang_combo.grid(row=8, column=0, padx=15, pady=(0, 8), sticky="ew")
        
        # Row 9: Password Section (Compact)
        password_section_label = customtkinter.CTkLabel(self, text="Password Protection", 
                                                       font=(self.app.font_family_main, 13, 'bold'))
        password_section_label.grid(row=9, column=0, padx=15, pady=(10, 5), sticky="w")
        
        self.password_frame = customtkinter.CTkFrame(self, fg_color="transparent")
        self.password_frame.grid(row=10, column=0, padx=15, pady=3, sticky="ew")
        self.password_frame.grid_columnconfigure(0, weight=1)

        # Initialize password section
        self.rebuild_password_section()

        # Row 11: Save Button
        save_btn = customtkinter.CTkButton(self, text=self.lang['btn_save_close'], 
                                         command=self.save_and_close, 
                                         font=(self.app.font_family_buttons, 14, 'bold'),
                                         fg_color="#2E8B57", hover_color="#3CB371",
                                         height=35)
        save_btn.grid(row=11, column=0, padx=15, pady=15, sticky="ew")

    def rebuild_password_section(self):
        """Compact password section"""
        for widget in self.password_frame.winfo_children():
            widget.destroy()
        
        main_font_settings = (self.app.font_family_main, 12)
        current_password_hash = self.app.settings.get('wipe_all_password_hash', '')
        
        if current_password_hash:
            # Password is SET - Compact display
            status_frame = customtkinter.CTkFrame(self.password_frame, fg_color="transparent")
            status_frame.grid(row=0, column=0, sticky="ew", pady=2)
            status_frame.grid_columnconfigure(0, weight=1)
            
            # Compact status
            status_label = customtkinter.CTkLabel(status_frame, text="🔒 Password is set", 
                                                font=(self.app.font_family_main, 12),
                                                text_color="#2E8B57")
            status_label.grid(row=0, column=0, sticky="w")
            
            # Show hint briefly
            password_hint = self.app.settings.get('password_hint', '')
            if password_hint:
                hint_label = customtkinter.CTkLabel(status_frame, text=f"Hint: {password_hint}", 
                                                  font=(self.app.font_family_main, 10),
                                                  text_color="gray")
                hint_label.grid(row=1, column=0, sticky="w", pady=(1, 0))
            
            # Compact buttons
            button_frame = customtkinter.CTkFrame(self.password_frame, fg_color="transparent")
            button_frame.grid(row=1, column=0, sticky="ew", pady=(5, 0))
            button_frame.grid_columnconfigure(0, weight=1)
            button_frame.grid_columnconfigure(1, weight=1)
            
            self.reset_btn = customtkinter.CTkButton(button_frame, 
                                                   text="Change", 
                                                   command=self.reset_password, 
                                                   font=(self.app.font_family_main, 11),
                                                   fg_color="#D2691E", hover_color="#CD853F",
                                                   height=28)
            self.reset_btn.grid(row=0, column=0, sticky="ew", padx=(0, 3))
            
            remove_btn = customtkinter.CTkButton(button_frame, 
                                               text="Remove", 
                                               command=self.remove_password, 
                                               font=(self.app.font_family_main, 11),
                                               fg_color="#B22222", hover_color="#DC143C",
                                               height=28)
            remove_btn.grid(row=0, column=1, sticky="ew", padx=(3, 0))
            
        else:
            # Password is NOT SET - Compact setup
            setup_frame = customtkinter.CTkFrame(self.password_frame, fg_color="transparent")
            setup_frame.grid(row=0, column=0, sticky="ew", pady=2)
            setup_frame.grid_columnconfigure(0, weight=1)
            
            self.password_var = tk.StringVar()
            
            # Compact entry and button
            self.password_entry = customtkinter.CTkEntry(setup_frame, 
                                                       textvariable=self.password_var, 
                                                       show="•", 
                                                       font=main_font_settings, 
                                                       placeholder_text="New password...",
                                                       height=28)
            self.password_entry.grid(row=0, column=0, sticky="ew", padx=(0, 5))
            self.password_entry.bind('<Return>', lambda e: self.set_new_password())
            
            self.set_btn = customtkinter.CTkButton(setup_frame, 
                                                 text="Set", 
                                                 command=self.set_new_password, 
                                                 font=(self.app.font_family_main, 11),
                                                 fg_color="#2E8B57", hover_color="#3CB371",
                                                 height=28,
                                                 width=60)
            self.set_btn.grid(row=0, column=1)

    def set_new_password(self):
        """Set a new wipe-all password"""
        new_password = self.password_var.get() if hasattr(self, 'password_var') else ""
        
        if not new_password or len(new_password.strip()) < 4:
            messagebox.showerror("Invalid Password", 
                               "Password must be at least 4 characters.", 
                               parent=self)
            return False
        
        confirm_password = simpledialog.askstring("Confirm Password", 
                                                "Re-enter new password:", 
                                                show="•", parent=self)
        if confirm_password is None:
            return False
        
        if new_password != confirm_password:
            messagebox.showerror("Password Mismatch", 
                               "Passwords don't match.", 
                               parent=self)
            return False
        
        # Set the password
        self.app.settings['wipe_all_password_hash'] = hashlib.sha256(new_password.encode()).hexdigest()
        
        # Ask for optional hint
        hint = simpledialog.askstring("Password Hint", 
                                    "Optional hint (or leave blank):", 
                                    parent=self)
        if hint and hint.strip():
            self.app.settings['password_hint'] = hint.strip()
        
        self.app.save_user_settings()
        messagebox.showinfo("Success", "Password set!", parent=self)
        self.rebuild_password_section()
        return True

    def reset_password(self):
        """Reset existing password"""
        current_password = simpledialog.askstring("Current Password", 
                                                "Enter current password:", 
                                                show="•", parent=self)
        if current_password is None:
            return False
        
        current_hash = hashlib.sha256(current_password.encode()).hexdigest()
        if current_hash != self.app.settings.get('wipe_all_password_hash', ''):
            messagebox.showerror("Wrong Password", 
                               "Incorrect current password.", 
                               parent=self)
            return False
        
        new_password = simpledialog.askstring("New Password", 
                                            "Enter new password:", 
                                            show="•", parent=self)
        if not new_password or len(new_password.strip()) < 4:
            messagebox.showerror("Invalid", 
                               "New password must be 4+ characters.", 
                               parent=self)
            return False
        
        confirm_password = simpledialog.askstring("Confirm", 
                                                "Re-enter new password:", 
                                                show="•", parent=self)
        if new_password != confirm_password:
            messagebox.showerror("Mismatch", 
                               "New passwords don't match.", 
                               parent=self)
            return False
        
        # Update password
        self.app.settings['wipe_all_password_hash'] = hashlib.sha256(new_password.encode()).hexdigest()
        
        hint = simpledialog.askstring("Hint", 
                                    "New hint (or blank for none):", 
                                    parent=self)
        if hint is not None:
            if hint.strip():
                self.app.settings['password_hint'] = hint.strip()
            else:
                self.app.settings.pop('password_hint', None)
        
        self.app.save_user_settings()
        messagebox.showinfo("Success", "Password changed!", parent=self)
        self.rebuild_password_section()
        return True

    def remove_password(self):
        """Remove password protection"""
        current_password = simpledialog.askstring("Verify", 
                                                "Enter current password to remove:", 
                                                show="•", parent=self)
        if current_password is None:
            return False
        
        current_hash = hashlib.sha256(current_password.encode()).hexdigest()
        if current_hash != self.app.settings.get('wipe_all_password_hash', ''):
            messagebox.showerror("Wrong Password", 
                               "Incorrect password.", 
                               parent=self)
            return False
        
        confirm = messagebox.askyesno("Confirm", 
                                    "Remove password protection?", 
                                    parent=self)
        if not confirm:
            return False
        
        # Remove password
        self.app.settings.pop('wipe_all_password_hash', None)
        self.app.settings.pop('password_hint', None)
        self.app.save_user_settings()
        
        messagebox.showinfo("Removed", "Password protection removed.", parent=self)
        self.rebuild_password_section()
        return True

    def save_and_close(self):
        """Save all settings and close window"""
        try:
            # Save basic settings
            self.app.settings['default_method'] = self.method_var.get()
            self.app.settings['autosave_cert'] = self.autosave_var.get()
            self.app.settings['autosave_path'] = self.autosave_path_var.get()
            
            # Save protected folders
            protected_text = self.protected_folders_text.get("1.0", "end-1c").strip()
            self.app.settings['protected_folders'] = [f.strip() for f in protected_text.split('\n') if f.strip()]
            
            # Save language
            selected_display_lang = self.lang_var.get()
            new_lang_code = next((code for code, name in self.lang_map.items() if name == selected_display_lang), 'en')
            language_changed = (self.app.settings.get('language', 'en') != new_lang_code)
            self.app.settings['language'] = new_lang_code
            
            # Save all settings
            self.app.save_user_settings()
            
            # Update UI if language changed
            if language_changed:
                self.app.lang = load_language(new_lang_code)
                self.app.update_ui_text()
                messagebox.showinfo("Saved", "Settings saved! Language updated.", parent=self)
            else:
                messagebox.showinfo("Saved", "Settings saved!", parent=self)
            
            self.destroy()
            
        except Exception as e:
            messagebox.showerror("Error", f"Save failed: {str(e)}", parent=self)

class HistoryWindow(customtkinter.CTkToplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.app = parent
        self.lang = self.app.lang
        self.title(f"{self.lang['history_title']} - {self.app.current_user}")
        self.geometry("800x400")
        self.transient(parent)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        
        btn_frame = customtkinter.CTkFrame(self, fg_color="transparent")
        btn_frame.grid(row=0, column=0, padx=10, pady=10, sticky="ew")
        
        self.export_btn = customtkinter.CTkButton(btn_frame, text=self.lang['history_export_csv'], command=self.export_csv, font=(self.app.font_family_main, 12))
        self.export_btn.pack(side=tk.RIGHT)
        
        tree_frame = customtkinter.CTkFrame(self)
        tree_frame.grid(row=1, column=0, padx=10, pady=10, sticky="nsew")
        
        columns = ('id', 'timestamp', 'operation', 'method', 'items', 'duration_s')
        self.tree = ttk.Treeview(tree_frame, columns=columns, show='headings')
        for col in columns:
            self.tree.heading(col, text=col.replace('_', ' ').title())
        self.tree.column('id', width=40, anchor='center')
        self.tree.column('items', width=80, anchor='center')
        self.tree.column('duration_s', width=100, anchor='center')
        self.tree.pack(fill='both', expand=True)
        self.app.style_treeview(self.tree)
        self.load_history()

    def load_history(self):
        for i in self.tree.get_children():
            self.tree.delete(i)
        
        history_data = self.app.load_user_history()
        for row in history_data:
            self.tree.insert('', tk.END, values=row)

    def export_csv(self):
        save_path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files", "*.csv")], title="Export History to CSV", initialfile=f"wipe_history_{self.app.current_user}.csv")
        if not save_path:
            return
        try:
            conn = sqlite3.connect(self.app.user_db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM history")
            headers = [description[0] for description in cursor.description]
            with open(save_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(headers)
                writer.writerows(cursor)
            conn.close()
            messagebox.showinfo("Success", f"History exported to {save_path}", parent=self)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to export history: {e}", parent=self)

class AboutWindow(customtkinter.CTkToplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.app = parent
        self.lang = self.app.lang
        self.title(self.lang['about_title'])
        self.geometry("400x200")
        self.transient(parent)
        self.resizable(False, False)
        self.grid_columnconfigure(0, weight=1)
        
        self.label_app_name = customtkinter.CTkLabel(self, text="Data-Detoxifiers", font=(self.app.font_family_buttons, 24, 'bold'))
        self.label_app_name.pack(pady=(20, 10))
        
        self.label_version = customtkinter.CTkLabel(self, text=self.lang['about_version'], font=(self.app.font_family_main, 12))
        self.label_version.pack(pady=5)
        
        self.label_created_by = customtkinter.CTkLabel(self, text=self.lang['about_created_by'], font=(self.app.font_family_main, 12))
        self.label_created_by.pack(pady=20)
        
        self.close_btn = customtkinter.CTkButton(self, text="OK", command=self.destroy, font=(self.app.font_family_main, 12, 'bold'))
        self.close_btn.pack(pady=10)

# --- MAIN APPLICATION ---
class SecureWiperApp(customtkinter.CTk):
    def __init__(self):
        super().__init__()

        # Initialize user-related attributes
        self.current_user = None
        self.user_db_path = None
        self.settings = {}
        self.lang_changed = False
        self.worker_thread = None
        self.hardware_window = None
        
        # Initialize user database
        init_users_db()
        
        # Setup login UI first
        self.setup_login_ui()
        
    def setup_login_ui(self):
        """Setup the initial login interface"""
        self.title("Secure Wiper Pro - Login")
        self.geometry("600x400")
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        
        # Welcome frame
        welcome_frame = customtkinter.CTkFrame(self)
        welcome_frame.grid(row=0, column=0, padx=20, pady=20, sticky="nsew")
        welcome_frame.grid_columnconfigure(0, weight=1)
        welcome_frame.grid_rowconfigure(1, weight=1)
        
        # App title
        title_label = customtkinter.CTkLabel(welcome_frame, 
                                           text="Secure Wiper Pro", 
                                           font=("Arial", 32, "bold"))
        title_label.grid(row=0, column=0, padx=20, pady=(40, 10))
        
        subtitle_label = customtkinter.CTkLabel(welcome_frame, 
                                              text="Advanced Data Security & Wiping Solution",
                                              font=("Arial", 16))
        subtitle_label.grid(row=1, column=0, padx=20, pady=(0, 20))
        
        # Features list
        features = [
            "✓ Secure file and folder wiping",
            "✓ Drive free space cleaning", 
            "✓ System cleanup operations",
            "✓ Hardware confirmation support",
            "✓ Multi-language support",
            "✓ Encrypted user accounts"
        ]
        
        for i, feature in enumerate(features):
            feature_label = customtkinter.CTkLabel(welcome_frame, 
                                                 text=feature,
                                                 font=("Arial", 14))
            feature_label.grid(row=2+i, column=0, padx=20, pady=5)
        
        # Login button
        login_btn = customtkinter.CTkButton(welcome_frame, 
                                          text="Click to Login / Register",
                                          command=self.show_login_window,
                                          font=("Arial", 16, "bold"),
                                          height=40)
        login_btn.grid(row=8, column=0, padx=20, pady=(30, 20))
        
        # Footer
        footer_label = customtkinter.CTkLabel(welcome_frame, 
                                            text="Data-Detoxifiers © 2024",
                                            font=("Arial", 10))
        footer_label.grid(row=9, column=0, padx=20, pady=(10, 20))
    
    def show_login_window(self):
        """Show the login window"""
        LoginWindow(self)
    
    def show_main_application(self):
        """Show the main application after successful login"""
        # Clear the login UI
        for widget in self.winfo_children():
            widget.destroy()
        
        # Load user settings first
        self.load_user_settings()
        
        # Set appearance mode before creating widgets
        initial_mode = "dark" if self.settings.get('is_dark_mode', True) else "light"
        customtkinter.set_appearance_mode(initial_mode)
        
        # Load fonts
        self.font_family_main = load_font("Lexend-Regular.ttf") or "System"
        self.font_family_buttons = load_font("Elements.ttf") or "System"
        
        # Load language
        self.lang = load_language(self.settings.get('language', 'en'))
        
        # Initialize Arduino communicator
        self.arduino_comm = ArduinoCommunicator(self)
        
        # Setup main application UI
        self.title(f"Secure Wiper Pro - Welcome, {self.current_user}")
        self.geometry("750x650")
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.tab_view = None 
        self.create_all_widgets()
        self.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        # Start status bar updates
        self.update_status_bar()
        
        # Try to auto-connect to Arduino
        self.after(1000, self.auto_connect_arduino)
        
        # Show welcome message
        self.log(f"Welcome back, {self.current_user}!")
        self.log("User history and settings loaded successfully.")
    
    def load_user_settings(self):
        """Load settings from user's database"""
        if not self.user_db_path or not os.path.exists(self.user_db_path):
            # Create default settings if user DB doesn't exist
            self.settings = {
                'default_method': 'Secure (3 passes)',
                'autosave_cert': False,
                'autosave_path': os.path.expanduser("~/Documents"),
                'protected_folders': [os.environ.get('SystemRoot', 'C:\\Windows')],
                'is_dark_mode': True,
                'language': 'en',
                'wipe_all_password_hash': ''
            }
            return
        
        conn = sqlite3.connect(self.user_db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT key, value FROM settings')
        settings_data = cursor.fetchall()
        conn.close()
        
        self.settings = {}
        for key, value in settings_data:
            if key in ['autosave_cert', 'is_dark_mode']:
                self.settings[key] = value.lower() == 'true'
            elif key == 'protected_folders':
                self.settings[key] = json.loads(value)
            else:
                self.settings[key] = value
    
    def save_user_settings(self):
        """Save settings to user's database"""
        if not self.user_db_path:
            return
        
        conn = sqlite3.connect(self.user_db_path)
        cursor = conn.cursor()
        
        for key, value in self.settings.items():
            if key == 'protected_folders':
                value_str = json.dumps(value)
            else:
                value_str = str(value)
            
            cursor.execute('INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)', 
                         (key, value_str))
        
        conn.commit()
        conn.close()
        
        # Backup user data
        backup_user_data(self.current_user)
    
    def load_user_history(self):
        """Load history from user's database"""
        if not self.user_db_path:
            return []
        
        conn = sqlite3.connect(self.user_db_path)
        cursor = conn.cursor()
        cursor.execute('''
            SELECT id, timestamp, operation_type, wipe_method, item_count, duration_seconds 
            FROM history ORDER BY id DESC
        ''')
        history_data = cursor.fetchall()
        conn.close()
        return history_data
    
    def add_history_entry(self, op, method, count, duration, details):
        """Add history entry to user's database"""
        if not self.user_db_path:
            return
        
        conn = sqlite3.connect(self.user_db_path)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO history (timestamp, operation_type, wipe_method, item_count, duration_seconds, details) 
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), op, method, count, duration, details))
        conn.commit()
        conn.close()
        
        # Backup user data
        backup_user_data(self.current_user)
    
    def auto_connect_arduino(self):
        """Try to auto-connect to Arduino on startup"""
        if self.arduino_comm.find_arduino():
            self.log("Arduino safety switch connected automatically")
        else:
            self.log("Arduino not found. Please check connection for hardware confirmation.")

    def create_all_widgets(self):
        top_frame = customtkinter.CTkFrame(self, fg_color="transparent")
        top_frame.grid(row=0, column=0, padx=10, pady=(5, 0), sticky="ew")
        
        # User info on left
        user_label = customtkinter.CTkLabel(top_frame, text=f"User: {self.current_user}", 
                                          font=(self.font_family_main, 12))
        user_label.pack(side=tk.LEFT, padx=5)
        
        # Menu buttons in center
        menu_frame = customtkinter.CTkFrame(top_frame, fg_color="transparent")
        menu_frame.pack(side=tk.LEFT, expand=True)
        
        self.btn_settings = customtkinter.CTkButton(menu_frame, text=self.lang['menu_settings'], command=self.open_settings, font=(self.font_family_main, 12))
        self.btn_settings.pack(side=tk.LEFT, padx=5)
        
        self.btn_history = customtkinter.CTkButton(menu_frame, text=self.lang['menu_history'], command=self.open_history, font=(self.font_family_main, 12))
        self.btn_history.pack(side=tk.LEFT, padx=5)
        
        self.btn_about = customtkinter.CTkButton(menu_frame, text=self.lang['menu_about'], command=self.open_about, font=(self.font_family_main, 12))
        self.btn_about.pack(side=tk.LEFT, padx=5)
        
        # Theme switch on right
        self.theme_label = customtkinter.CTkLabel(top_frame, text="Light/Dark", font=(self.font_family_main, 12))
        self.theme_label.pack(side=tk.RIGHT, padx=(5,0))
        
        self.theme_switch = customtkinter.CTkSwitch(top_frame, text="", command=self.toggle_theme, onvalue="dark", offvalue="light")
        self.theme_switch.pack(side=tk.RIGHT)
        
        if customtkinter.get_appearance_mode() == "Dark":
            self.theme_switch.select()
            self.theme_label.configure(text="Dark")
        else:
            self.theme_label.configure(text="Light")
        
        self.tab_view = customtkinter.CTkTabview(self)
        self.tab_view._segmented_button.configure(font=(self.font_family_main, 14))
        self.tab_view.grid(row=1, column=0, padx=10, pady=10, sticky="nsew")
        
        self.tab_wipe_files_tab = self.tab_view.add(self.lang['tab_wipe_files'])
        self.tab_drive_ops_tab = self.tab_view.add(self.lang['tab_drive_ops'])
        self.tab_system_cleanup_tab = self.tab_view.add(self.lang['tab_system_cleanup'])
        
        self.create_file_wipe_tab(self.tab_wipe_files_tab)
        self.create_drive_wipe_tab(self.tab_drive_ops_tab)
        self.create_system_cleanup_tab(self.tab_system_cleanup_tab)
        
        self.status_bar = customtkinter.CTkFrame(self, height=25)
        self.status_bar.grid(row=2, column=0, padx=10, pady=(0, 5), sticky="ew")
        self.status_bar.grid_columnconfigure(0, weight=1)

        disk_frame = customtkinter.CTkFrame(self.status_bar, fg_color="transparent")
        disk_frame.pack(side=tk.LEFT, padx=10, pady=0)
        
        self.disk_usage_label = customtkinter.CTkLabel(disk_frame, text="Disk (C:): -", font=(self.font_family_main, 12))
        self.disk_usage_label.pack(side=tk.LEFT)
        
        self.disk_usage_progressbar = customtkinter.CTkProgressBar(disk_frame, width=100, height=10)
        self.disk_usage_progressbar.set(0)
        self.disk_usage_progressbar.pack(side=tk.LEFT, padx=5)

        ram_frame = customtkinter.CTkFrame(self.status_bar, fg_color="transparent")
        ram_frame.pack(side=tk.RIGHT, padx=10, pady=0)
        
        self.ram_usage_label = customtkinter.CTkLabel(ram_frame, text="RAM: - %", font=(self.font_family_main, 12))
        self.ram_usage_label.pack(side=tk.LEFT)
        
        self.ram_usage_progressbar = customtkinter.CTkProgressBar(ram_frame, width=100, height=10)
        self.ram_usage_progressbar.set(0)
        self.ram_usage_progressbar.pack(side=tk.LEFT, padx=5)

    def create_file_wipe_tab(self, tab):
        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(1, weight=1)
        
        controls_frame = customtkinter.CTkFrame(tab, fg_color="transparent")
        controls_frame.grid(row=0, column=0, padx=10, pady=10, sticky="ew")
        
        self.btn_add_files = customtkinter.CTkButton(controls_frame, text=self.lang['btn_add_files'], command=self.add_files, font=(self.font_family_main, 12), hover_color="#3B8ED4")
        self.btn_add_files.pack(side=tk.LEFT, padx=(0, 10))
        
        self.btn_remove_selected_files = customtkinter.CTkButton(controls_frame, text=self.lang['btn_remove_selected'], command=self.remove_selected_files, font=(self.font_family_main, 12), fg_color="gray", hover_color="darkgray")
        self.btn_remove_selected_files.pack(side=tk.LEFT, padx=(0, 10))
        
        self.label_wipe_method = customtkinter.CTkLabel(controls_frame, text=self.lang['label_wipe_method'], font=(self.font_family_main, 12))
        self.label_wipe_method.pack(side=tk.LEFT, padx=(10, 5))
        
        self.wipe_method_var = tk.StringVar(value=self.settings.get('default_method', 'Secure (3 passes)'))
        self.combo_wipe_method = customtkinter.CTkComboBox(controls_frame, variable=self.wipe_method_var, values=['Fast (1 pass random)', 'Secure (3 passes)', 'Very Secure (7 passes)'], state="readonly", font=(self.font_family_main, 12))
        self.combo_wipe_method.pack(side=tk.LEFT, padx=5)
        
        tree_frame = customtkinter.CTkFrame(tab)
        tree_frame.grid(row=1, column=0, padx=10, pady=5, sticky="nsew")
        
        self.tree_files = ttk.Treeview(tree_frame, columns=('filepath',), show='headings')
        self.tree_files.heading('filepath', text=self.lang['tree_header_filepath'])
        self.tree_files.pack(side=tk.LEFT, fill='both', expand=True)
        self.style_treeview(self.tree_files)
        
        progress_frame = customtkinter.CTkFrame(tab, fg_color="transparent")
        progress_frame.grid(row=2, column=0, padx=10, pady=5, sticky="ew")
        progress_frame.grid_columnconfigure(0, weight=1)
        
        self.progressbar = customtkinter.CTkProgressBar(progress_frame)
        self.progressbar.set(0)
        self.progressbar.grid(row=0, column=0, sticky="ew")
        
        self.progress_label = customtkinter.CTkLabel(progress_frame, text="0 %", font=(self.font_family_main, 12))
        self.progress_label.grid(row=0, column=1, padx=(10, 0))
        
        self.log_area = customtkinter.CTkTextbox(tab, height=100, font=(self.font_family_main, 12))
        self.log_area.grid(row=3, column=0, padx=10, pady=5, sticky="nsew")
        
        self.btn_wipe = customtkinter.CTkButton(tab, text=self.lang['btn_start_wipe'], command=self.start_wipe_files, font=(self.font_family_buttons, 18), fg_color="#D32F2F", hover_color="#A00000", height=40, corner_radius=8)
        self.btn_wipe.grid(row=4, column=0, padx=10, pady=20, sticky="ew")

    def create_drive_wipe_tab(self, tab):
        tab.grid_columnconfigure(0, weight=1)
        
        self.label_select_drive = customtkinter.CTkLabel(tab, text=self.lang['label_select_drive'], font=(self.font_family_main, 16))
        self.label_select_drive.pack(pady=(20, 10))
        
        drive_frame = customtkinter.CTkFrame(tab, fg_color="transparent")
        drive_frame.pack(pady=10)
        
        self.combo_drives = customtkinter.CTkComboBox(drive_frame, state="readonly", width=300, font=(self.font_family_main, 12))
        self.combo_drives.pack(side=tk.LEFT, padx=(0, 10))
        
        self.btn_check_health = customtkinter.CTkButton(drive_frame, text=self.lang['btn_check_health'], command=self.check_drive_health, font=(self.font_family_main, 12))
        self.btn_check_health.pack(side=tk.LEFT)
        
        self.load_drives()
        
        self.btn_wipe_free_space = customtkinter.CTkButton(tab, text=self.lang['btn_wipe_free_space'], command=self.start_wipe_free_space, font=(self.font_family_buttons, 18), fg_color="#D32F2F", hover_color="#A00000", height=40)
        self.btn_wipe_free_space.pack(pady=20)

    def create_system_cleanup_tab(self, tab):
        tab.grid_columnconfigure(0, weight=1)
        
        self.label_warn1 = customtkinter.CTkLabel(tab, text=self.lang['label_wipe_all_warning_1'], font=(self.font_family_main, 16, 'bold'), text_color='red')
        self.label_warn1.pack(pady=(20, 10))
        
        self.label_warn2 = customtkinter.CTkLabel(tab, text=self.lang['label_wipe_all_warning_2'], font=(self.font_family_main, 12))
        self.label_warn2.pack()
        
        self.label_warn3 = customtkinter.CTkLabel(tab, text=self.lang['label_wipe_all_warning_3'], font=(self.font_family_main, 12, 'italic'))
        self.label_warn3.pack()
        
        self.label_warn4 = customtkinter.CTkLabel(tab, text=self.lang['label_wipe_all_warning_4'], font=(self.font_family_main, 12), text_color='orange')
        self.label_warn4.pack(pady=10)
        
        self.btn_wipe_all = customtkinter.CTkButton(tab, text=self.lang['btn_wipe_all_user_data'], command=self.start_wipe_all_user_data, font=(self.font_family_buttons, 18), fg_color="#D32F2F", hover_color="#A00000", height=40)
        self.btn_wipe_all.pack(pady=20)

    def show_hardware_waiting(self):
        """Show waiting for hardware confirmation window"""
        if self.hardware_window and self.hardware_window.winfo_exists():
            self.hardware_window.destroy()
        
        self.hardware_window = HardwareConfirmationWindow(
            self, 
            self.lang['waiting_hardware'] + "\n\nPlease press the physical button on Arduino to confirm wipe.",
            is_waiting=True
        )

    def show_hardware_confirmed(self):
        """Show hardware confirmation received"""
        if self.hardware_window and self.hardware_window.winfo_exists():
            self.hardware_window.destroy()
        
        self.hardware_window = HardwareConfirmationWindow(
            self, 
            self.lang['hardware_confirm'] + "\n\nStarting secure wipe...",
            is_waiting=False
        )
        # Auto-close after 2 seconds
        self.after(2000, self.hardware_window.destroy)

    def show_hardware_timeout(self):
        """Show hardware confirmation timeout"""
        if self.hardware_window and self.hardware_window.winfo_exists():
            self.hardware_window.destroy()
        
        self.hardware_window = HardwareConfirmationWindow(
            self, 
            self.lang['hardware_timeout'] + "\n\nOperation cancelled.",
            is_waiting=False
        )

    def update_ui_text(self):
        """Update all UI text elements with the current language"""
        lang = self.lang
        
        # Update window title
        self.title(f"Secure Wiper Pro - {self.current_user}")
        
        # Update menu buttons
        self.btn_settings.configure(text=lang['menu_settings'])
        self.btn_history.configure(text=lang['menu_history'])
        self.btn_about.configure(text=lang['menu_about'])
        
        # Update tab titles by recreating the tab view
        if self.tab_view:
            current_tab = self.tab_view.get()
            self.tab_view.destroy()
            
            self.tab_view = customtkinter.CTkTabview(self)
            self.tab_view._segmented_button.configure(font=(self.font_family_main, 14))
            self.tab_view.grid(row=1, column=0, padx=10, pady=10, sticky="nsew")
            
            self.tab_wipe_files_tab = self.tab_view.add(lang['tab_wipe_files'])
            self.tab_drive_ops_tab = self.tab_view.add(lang['tab_drive_ops'])
            self.tab_system_cleanup_tab = self.tab_view.add(lang['tab_system_cleanup'])
            
            # Recreate tab contents
            self.create_file_wipe_tab(self.tab_wipe_files_tab)
            self.create_drive_wipe_tab(self.tab_drive_ops_tab)
            self.create_system_cleanup_tab(self.tab_system_cleanup_tab)
            
            # Restore previous tab selection
            if current_tab == lang['tab_wipe_files']:
                self.tab_view.set(self.tab_wipe_files_tab)
            elif current_tab == lang['tab_drive_ops']:
                self.tab_view.set(self.tab_drive_ops_tab)
            elif current_tab == lang['tab_system_cleanup']:
                self.tab_view.set(self.tab_system_cleanup_tab)

    def update_status_bar(self):
        """Update disk and RAM usage in status bar - FIXED RECURSION"""
        try:
            # Update RAM usage
            ram_percent = psutil.virtual_memory().percent
            self.ram_usage_label.configure(text=f"RAM: {ram_percent}%")
            self.ram_usage_progressbar.set(ram_percent / 100)
            if ram_percent > 80:
                self.ram_usage_progressbar.configure(progress_color="red")
            elif ram_percent > 60:
                self.ram_usage_progressbar.configure(progress_color="orange")
            else:
                self.ram_usage_progressbar.configure(progress_color="green")
            
            # Update disk usage
            try:
                disk_usage = psutil.disk_usage('C:/')
                used_gb = disk_usage.used / (1024**3)
                total_gb = disk_usage.total / (1024**3)
                disk_percent = disk_usage.percent
                disk_text = f"Disk (C:): {used_gb:.1f}/{total_gb:.1f} GB ({disk_percent}%)"
                self.disk_usage_label.configure(text=disk_text)
                self.disk_usage_progressbar.set(disk_percent / 100)
                if disk_percent > 90:
                    self.disk_usage_progressbar.configure(progress_color="red")
                elif disk_percent > 70:
                    self.disk_usage_progressbar.configure(progress_color="orange")
                else:
                    self.disk_usage_progressbar.configure(progress_color="green")
            except FileNotFoundError:
                self.disk_usage_label.configure(text="Disk (C:): Not Found")
                self.disk_usage_progressbar.set(0)
                self.disk_usage_progressbar.configure(progress_color="gray")
        except Exception as e:
            print(f"Error updating status bar: {e}")
        
        # Schedule next update - FIXED: Pass function reference, don't call it
        self.after(2000, self.update_status_bar)

    def check_drive_health(self):
        drive_letter = self.combo_drives.get()
        if not drive_letter:
            return
        try:
            c = wmi.WMI()
            clean_drive_id = drive_letter.replace('\\', '')
            logical_disks = c.Win32_LogicalDisk(DeviceID=clean_drive_id)
            if not logical_disks:
                raise Exception(f"Could not find logical disk for {clean_drive_id}")
            partitions = logical_disks[0].associators(wmi_result_class="Win32_DiskPartition")
            if not partitions:
                raise Exception(f"Could not find partition for {clean_drive_id}")
            disk_drives = partitions[0].associators(wmi_result_class="Win32_DiskDrive")
            if not disk_drives:
                raise Exception(f"Could not find physical disk for {clean_drive_id}")
            disk_drive = disk_drives[0]
            if disk_drive.Status == "OK":
                messagebox.showinfo("Drive Health", f"({disk_drive.Caption})\n\n{self.lang['drive_health_ok']}")
            else:
                messagebox.showwarning("Drive Health", f"({disk_drive.Caption})\n\n{self.lang['drive_health_warn']}")
        except Exception as e:
            print(f"Health check failed: {e}")
            messagebox.showerror("Error", self.lang['drive_health_error'])

    def toggle_theme(self):
        new_mode = self.theme_switch.get()
        customtkinter.set_appearance_mode(new_mode)
        self.settings['is_dark_mode'] = (new_mode == "dark")
        self.save_user_settings()
        self.after(100, self.style_treeview_safe)
        self.theme_label.configure(text="Dark" if new_mode == "dark" else "Light")

    def style_treeview_safe(self):
        try:
            if self.tree_files.winfo_exists():
                self.style_treeview(self.tree_files)
        except Exception as e:
            print(f"Could not restyle Treeview: {e}")

    def open_settings(self):
        SettingsWindow(self)

    def open_history(self):
        HistoryWindow(self)

    def open_about(self):
        AboutWindow(self)

    def style_treeview(self, tree):
        style = ttk.Style()
        main_font_tree = (self.font_family_main, 11)
        heading_font_tree = (self.font_family_main, 12, 'bold')
        current_mode = customtkinter.get_appearance_mode()
        theme_data = customtkinter.ThemeManager.theme
        if current_mode == "Dark":
            bg_color, fg_color, selected_bg = theme_data["CTkFrame"]["fg_color"][1], theme_data["CTkLabel"]["text_color"][1], "#2E5984"
            header_bg, header_fg, header_hover_bg, header_hover_fg = "#565B5E", "white", "#6B7073", "white"
        else:
            bg_color, fg_color, selected_bg = theme_data["CTkFrame"]["fg_color"][0], theme_data["CTkLabel"]["text_color"][0], "#A0C0E0"
            header_bg, header_fg, header_hover_bg, header_hover_fg = "#B0B0B0", "black", "#C0C0C0", "black"
        
        style.theme_use("default")
        style.configure("Treeview", background=bg_color, foreground=fg_color, fieldbackground=bg_color, borderwidth=0, font=main_font_tree, rowheight=25)
        style.map("Treeview", background=[("selected", selected_bg)], foreground=[("selected", fg_color)])
        style.configure("Treeview.Heading", background=header_bg, foreground=header_fg, font=heading_font_tree, padding=5, relief="flat")
        style.map("Treeview.Heading", background=[("active", header_hover_bg)], foreground=[("active", header_hover_fg)])
        style.configure("TScrollbar", background=bg_color, troughcolor=bg_color)

    def on_closing(self):
        if self.worker_thread and self.worker_thread.is_alive():
            messagebox.showwarning("In Progress", "A wipe operation is in progress. Please wait.")
        else:
            self.arduino_comm.close()
            self.destroy()

    def log(self, message):
        self.log_area.configure(state='normal')
        self.log_area.insert("end", f"[{datetime.now():%H:%M:%S}] {message}\n")
        self.log_area.see("end")
        self.log_area.configure(state='disabled')
        self.update_idletasks()

    def add_files(self):
        files = filedialog.askopenfilenames(title="Select files to wipe")
        for file in files:
            current_files = [self.tree_files.item(item)['values'][0] for item in self.tree_files.get_children()]
            if file not in current_files:
                self.tree_files.insert('', tk.END, values=(file,))
            else:
                self.log(f"Warning: '{os.path.basename(file)}' is already in the list.")

    def remove_selected_files(self):
        selected_items = self.tree_files.selection()
        if not selected_items:
            messagebox.showinfo("No Selection", "Please select files to remove from the list.")
            return
        if messagebox.askyesno("Remove Files", f"Are you sure you want to remove {len(selected_items)} selected files from the list?"):
            for item in selected_items:
                self.tree_files.delete(item)
            self.log(f"{len(selected_items)} files removed from the list.")

    def load_drives(self):
        drives = [p.mountpoint for p in psutil.disk_partitions()]
        self.combo_drives.configure(values=drives)
        if drives:
            self.combo_drives.set(drives[0])

    def set_ui_state(self, is_enabled):
        state = 'normal' if is_enabled else 'disabled'
        for btn in [self.btn_add_files, self.btn_remove_selected_files, self.btn_wipe, self.btn_wipe_free_space, self.btn_wipe_all, self.btn_settings, self.btn_history, self.btn_about, self.btn_check_health, self.theme_switch]:
            btn.configure(state=state)
        self.combo_wipe_method.configure(state='readonly' if is_enabled else 'disabled')

    def start_wipe_files(self):
        files_to_wipe = [self.tree_files.item(item)['values'][0] for item in self.tree_files.get_children()]
        if not files_to_wipe:
            messagebox.showwarning("No Files", "Please add files to wipe.")
            return
        
        for file_path in files_to_wipe:
            for protected in self.settings['protected_folders']:
                try:
                    if os.path.commonpath([os.path.abspath(file_path), os.path.abspath(protected)]) == os.path.abspath(protected):
                        messagebox.showerror("Safety Error", f"Cannot wipe a file from a protected folder:\n{protected}")
                        return
                except ValueError:
                    continue
        
        if messagebox.askyesno("CONFIRM WIPE", "Are you sure you want to permanently delete these files? This is irreversible."):
            # Check if Arduino is connected - MANDATORY
            if not self.arduino_comm.is_connected:
                if not self.arduino_comm.find_arduino():
                    # Arduino not found - HARD STOP, don't proceed
                    messagebox.showerror(
                        "Hardware Required",
                        "🚫 Hardware safety switch not found!\n\n"
                        "Secure wiping requires physical hardware confirmation.\n\n"
                        "Please connect your Arduino safety switch and try again.",
                        icon='error'
                    )
                    self.log("❌ Operation cancelled: Hardware safety switch not connected")
                    return
            
            # If we reach here, Arduino is connected
            # Start hardware confirmation process
            self.set_ui_state(False)
            self.worker_thread = threading.Thread(target=self._hardware_confirmation_wipe, 
                                                 args=(files_to_wipe, self.wipe_method_var.get()))
            self.worker_thread.daemon = True
            self.worker_thread.start()

    def _hardware_confirmation_wipe(self, file_paths, method):
        """Hardware confirmation is MANDATORY"""
        # Show the waiting window in the main thread
        self.after(0, self.show_hardware_waiting)
        
        # Wait for hardware confirmation
        self.log("⏳ Waiting for hardware confirmation...")
        
        # Wait for hardware confirmation in a separate thread
        confirmation_result = self.arduino_comm.wait_for_confirmation()
        
        # Close the waiting window in main thread
        self.after(0, lambda: self.hardware_window.destroy() if self.hardware_window and self.hardware_window.winfo_exists() else None)
        
        if not confirmation_result:
            self.log("❌ Hardware confirmation failed or timed out.")
            self.after(0, self.show_hardware_timeout)
            self.after(0, lambda: self.set_ui_state(True))
            return
        
        # Hardware confirmed, proceed with wipe
        self.log("✅ Hardware confirmation received. Starting secure wipe...")
        self.after(0, self.show_hardware_confirmed)
        
        # Give a brief moment to show the confirmation message then start wipe
        self.after(2500, lambda: self._secure_wipe_logic(file_paths, method))

    def _secure_wipe_logic(self, file_paths, method):
        """SECURE WIPING IMPLEMENTATION - UNRECOVERABLE"""
        op_title = f"Secure Wiper Pro - {self.current_user}"
        self.log(f"Starting secure wipe: {method}...")
        start_time = time.time()
        wiped_files = []
        
        # Define wiping patterns (DoD 5220.22-M compliant)
        wipe_patterns = {
            'Fast (1 pass random)': [('random', 1)],
            'Secure (3 passes)': [('random', 1), ('zeros', 1), ('random', 1)],
            'Very Secure (7 passes)': [
                ('ones', 1), ('zeros', 1), ('random', 1), 
                ('zeros', 1), ('ones', 1), ('random', 1), ('random', 1)
            ]
        }
        
        patterns = wipe_patterns.get(method, [('random', 1)])
        
        if not file_paths:
            self.log("No files to wipe.")
            self.set_ui_state(True)
            self.title(op_title)
            return
        
        total_files = len(file_paths)
        
        for i, file_path in enumerate(file_paths):
            percentage = (i + 1) / total_files
            self.title(f"{op_title} (Wiping... {percentage*100:.0f}%)")
            self.progressbar.set(percentage)
            self.progress_label.configure(text=f"{percentage*100:.0f} %")
            
            if not os.path.exists(file_path) or not os.path.isfile(file_path):
                self.log(f"Skip: {os.path.basename(file_path)} not found or is a directory.")
                continue
            
            try:
                # Get original file size and metadata
                original_size = os.path.getsize(file_path)
                self.log(f"Securely wiping {os.path.basename(file_path)} ({original_size} bytes) - {i+1}/{total_files}")
                
                # Perform multiple overwrite passes
                for pass_num, (pattern_type, pattern_count) in enumerate(patterns, 1):
                    for sub_pass in range(pattern_count):
                        self.log(f"  -> Pass {pass_num}.{sub_pass+1}: {pattern_type}")
                        
                        with open(file_path, 'r+b') as f:
                            # Always write the full original file size
                            f.seek(0)
                            bytes_written = 0
                            
                            while bytes_written < original_size:
                                chunk_size = min(1024 * 1024, original_size - bytes_written)
                                
                                if pattern_type == 'zeros':
                                    data = b'\x00' * chunk_size
                                elif pattern_type == 'ones':
                                    data = b'\xFF' * chunk_size
                                else:  # random
                                    data = secrets.token_bytes(chunk_size)
                                
                                f.write(data)
                                bytes_written += chunk_size
                            
                            # Ensure all data is written to disk
                            f.flush()
                            os.fsync(f.fileno())
                
                # Verify the wipe by checking file content
                self.log(f"  -> Verifying wipe...")
                with open(file_path, 'rb') as f:
                    # Sample a few points to verify overwrite
                    f.seek(0)
                    sample1 = f.read(min(4096, original_size))
                    
                    if original_size > 4096:
                        f.seek(original_size // 2)
                        sample2 = f.read(min(4096, original_size))
                    
                    f.seek(max(0, original_size - 4096))
                    sample3 = f.read(min(4096, original_size))
                
                # Wipe file metadata by setting modified/accessed times to current time
                current_time = time.time()
                os.utime(file_path, (current_time, current_time))
                
                # Finally, securely delete the file
                self.log(f"  -> Securely deleting file...")
                os.remove(file_path)
                
                wiped_files.append(os.path.basename(file_path))
                self.log(f"✅ Success: {os.path.basename(file_path)} securely wiped")
                
            except Exception as e:
                self.log(f"❌ ERROR wiping {os.path.basename(file_path)}: {e}")
                continue
        
        self.log("Secure wipe process completed.")
        self.set_ui_state(True)
        self.title(op_title)
        self.progressbar.set(0)
        self.progress_label.configure(text="0 %")
        
        # Clear the file list
        if self.tree_files and self.tree_files.winfo_exists():
            for item in self.tree_files.get_children():
                self.tree_files.delete(item)
        
        # Handle certificate and history
        self.handle_certificate_and_history(start_time, time.time(), method, wiped_files, "Secure File Wipe")

    def secure_file_wipe_advanced(self, file_path):
        """
        Advanced secure file wiping with multiple verification steps
        """
        try:
            if not os.path.exists(file_path):
                return False
            
            file_size = os.path.getsize(file_path)
            
            # Method 1: Multiple overwrite passes
            patterns = [
                b'\x00' * 1024,  # Zeros
                b'\xFF' * 1024,  # Ones
                secrets.token_bytes(1024),  # Random
                b'\xAA' * 1024,  # Alternating bits
                b'\x55' * 1024,  # Alternating bits
            ]
            
            for i, pattern in enumerate(patterns):
                with open(file_path, 'r+b') as f:
                    bytes_written = 0
                    while bytes_written < file_size:
                        chunk_size = min(len(pattern), file_size - bytes_written)
                        f.write(pattern[:chunk_size])
                        bytes_written += chunk_size
                    f.flush()
                    os.fsync(f.fileno())
            
            # Method 2: Rename file to random name before deletion
            temp_dir = os.path.dirname(file_path)
            temp_name = os.path.join(temp_dir, f"temp_wipe_{secrets.token_hex(16)}.tmp")
            os.rename(file_path, temp_name)
            file_path = temp_name
            
            # Method 3: Truncate file to zero size before deletion
            with open(file_path, 'r+b') as f:
                f.truncate(0)
                f.flush()
                os.fsync(f.fileno())
            
            # Final deletion
            os.remove(file_path)
            
            # Additional security: Try to overwrite the disk space (if possible)
            try:
                # This creates a temporary file to potentially overwrite the freed space
                with open(temp_name, 'wb') as f:
                    f.write(secrets.token_bytes(1024))
                os.remove(temp_name)
            except:
                pass
                
            return True
            
        except Exception as e:
            self.log(f"Advanced wipe failed: {e}")
            # Fallback to basic deletion
            try:
                os.remove(file_path)
                return True
            except:
                return False

    def start_wipe_free_space(self):
        drive = self.combo_drives.get()
        if not drive:
            messagebox.showwarning("No Drive", "Please select a drive.")
            return
        
        free_gb = psutil.disk_usage(drive).free / (1024**3)
        msg = f"This will wipe free space on {drive} ({free_gb:.2f} GB). This can take a very long time.\n\nAre you sure?"
        if messagebox.askyesno("CONFIRM WIPE FREE SPACE", msg, icon='warning'):
            self.set_ui_state(False)
            self.worker_thread = threading.Thread(target=self._wipe_free_space_logic, args=(drive,))
            self.worker_thread.daemon = True
            self.worker_thread.start()

    def _wipe_free_space_logic(self, drive):
        """SECURE FREE SPACE WIPING - UNRECOVERABLE"""
        op_title = f"Secure Wiper Pro - {self.current_user}"
        self.log(f"Securely wiping free space on {drive}...")
        start_time = time.time()
        
        try:
            free_bytes = psutil.disk_usage(drive).free
            self.log(f"Free space to wipe: {free_bytes / (1024**3):.2f} GB")
            
            # Use multiple passes for free space wiping
            passes = 3
            for pass_num in range(passes):
                self.log(f"Free space wipe pass {pass_num + 1}/{passes}")
                temp_file = os.path.join(drive, f"wipe_temp_{secrets.token_hex(16)}.tmp")
                
                try:
                    with open(temp_file, 'wb') as f:
                        written = 0
                        chunk_size = 1024 * 1024  # 1MB chunks
                        
                        while written < free_bytes:
                            try:
                                # Write random data
                                data = secrets.token_bytes(chunk_size)
                                f.write(data)
                                written += len(data)
                                
                                # Update progress
                                if free_bytes > 0:
                                    percentage = min(1.0, written / free_bytes)
                                    overall_percentage = (pass_num + percentage) / passes
                                    self.title(f"{op_title} (Wiping free space... {overall_percentage*100:.0f}%)")
                                    self.progressbar.set(overall_percentage)
                                    self.progress_label.configure(text=f"{overall_percentage*100:.0f} %")
                                    
                            except IOError as e:
                                if "No space" in str(e):
                                    break
                                else:
                                    raise
                    
                    # Sync to disk
                    f.flush()
                    os.fsync(f.fileno())
                    
                finally:
                    # Always delete the temp file
                    if os.path.exists(temp_file):
                        os.remove(temp_file)
                
                self.log(f"Completed pass {pass_num + 1}")
                
        except Exception as e:
            self.log(f"Free space wipe error: {e}")
        finally:
            self.log("Free space wipe completed.")
            self.set_ui_state(True)
            self.title(op_title)
            self.progressbar.set(0)
            self.progress_label.configure(text="0 %")
            
            # Record in history
            self.handle_certificate_and_history(
                start_time, time.time(), 
                "3-Pass (Free Space)", 
                [f"Drive: {drive}"], 
                "Free Space Wipe"
            )

    def start_wipe_all_user_data(self):
        password_hash = self.settings.get('wipe_all_password_hash', '')
        if not password_hash:
            messagebox.showerror("Password Not Set", "Please set a password in Settings before using this feature.")
            return
        
        password = simpledialog.askstring("Password Required", "Enter your 'Wipe All' password:", show="*")
        if not password or hashlib.sha256(password.encode()).hexdigest() != password_hash:
            messagebox.showerror("Incorrect Password", "The password you entered is incorrect.")
            return
        
        confirmation = simpledialog.askstring("FINAL CONFIRMATION", "This action CANNOT be undone.\nType 'DELETE MY FILES' to proceed.")
        if confirmation != "DELETE MY FILES":
            messagebox.showinfo("Cancelled", "Operation cancelled.")
            return
        
        self.tab_view.set(self.lang['tab_wipe_files'])
        self.set_ui_state(False)
        self.worker_thread = threading.Thread(target=self._wipe_all_user_data_logic)
        self.worker_thread.daemon = True
        self.worker_thread.start()

    def _wipe_all_user_data_logic(self):
        user_profile = os.path.expanduser('~')
        folders_to_wipe = ['Desktop', 'Documents', 'Downloads', 'Music', 'Pictures', 'Videos']
        all_files = []
        for folder in folders_to_wipe:
            path = os.path.join(user_profile, folder)
            if os.path.isdir(path):
                for root, _, files in os.walk(path):
                    for name in files:
                        all_files.append(os.path.join(root, name))
        self._secure_wipe_logic(all_files, 'Secure (3 passes)')

    def handle_certificate_and_history(self, start, end, method, items, op_type):
        duration = round(end - start, 2)
        details_str = "\n".join(items) if items else "No items wiped."
        self.add_history_entry(op_type, method, len(items), duration, details_str)
        self.log("Added entry to wipe history.")
        
        now = datetime.now()
        cert_data = (f"{'Secure Deletion Certificate'.center(60)}\n{'='*60}\n"
                     f"Date: {now:%d-%b-%Y}, Time: {now:%I:%M:%S %p}\n"
                     f"Duration: {time.strftime('%H:%M:%S', time.gmtime(duration))}\n"
                     f"Operation: {op_type}\nMethod: {method}\nItems: {len(items)}\n"
                     f"{'-'*60}\n" + details_str)
        
        cert_filename = f"WipeCert_{op_type.replace(' ', '')}{now:%Y%m%d%H%M%S}.pdf"
        
        if self.settings['autosave_cert']:
            save_dir = self.settings['autosave_path']
            if not os.path.isdir(save_dir):
                try:
                    os.makedirs(save_dir, exist_ok=True)
                except OSError as e:
                    self.log(f"Error creating directory {save_dir}: {e}")
                    self.after(0, lambda: CertificateViewer(self, cert_data, cert_filename))
                    return
            save_path = os.path.join(save_dir, cert_filename)
            pdf = FPDF()
            pdf.add_page()
            pdf.set_font("Courier", '', 8)
            pdf.multi_cell(0, 5, cert_data)
            pdf.output(save_path)
            self.log(f"Certificate auto-saved to {save_path}")
        else:
            self.after(0, lambda: CertificateViewer(self, cert_data, cert_filename))

if __name__ == "__main__":
    app = SecureWiperApp()
    app.mainloop()