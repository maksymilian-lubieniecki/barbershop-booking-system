from PIL import Image
import customtkinter as ctk
from customtkinter import CTkImage
from CTkMessagebox import CTkMessagebox
from tkinter import ttk
import sqlite3
import bcrypt 
import re
import ssl
import smtplib
import os
import secrets
from email.message import EmailMessage
from datetime import datetime, date
import matplotlib.pyplot as plt    
import calendar

# DESIGN

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("design.json")

# DATABASE

class Database:
    def __init__(self, file="BarberClub.db"):
        self.file = file

    def run(self, sql, parameters=(), getone=False, save=False, return_id=False):
        conn = sqlite3.connect(self.file)
        conn.execute("PRAGMA foreign_keys = ON")
        cur = conn.cursor()

        # close the connection even if the query fails, otherwise the database stays locked
        try:
            cur.execute(sql, parameters)
            inserted_id = cur.lastrowid if return_id else None

            if getone:
                data = cur.fetchone()
            else:
                data = cur.fetchall()

            if save:
                conn.commit()
        finally:
            conn.close()

        if return_id:
            return inserted_id

        return data

# DATABASE CREATION

def create_database():
    
    db = Database()
    db.run("""
        CREATE TABLE IF NOT EXISTS user (
            userID INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password BLOB NOT NULL,
            role TEXT NOT NULL
        )
    """, save=True)
    db.run("""
        CREATE TABLE IF NOT EXISTS client (
            clientID INTEGER PRIMARY KEY AUTOINCREMENT,
            firstname TEXT NOT NULL,
            surname TEXT NOT NULL,
            phonenumber TEXT NOT NULL,
            email TEXT NOT NULL
        )
    """, save=True)
    db.run("""
        CREATE TABLE IF NOT EXISTS appointment (
            appointmentID INTEGER PRIMARY KEY AUTOINCREMENT,
            clientID INTEGER NOT NULL,
            datemade TEXT NOT NULL,
            dateofappointment TEXT NOT NULL,
            timeofappointment TEXT NOT NULL,
            service TEXT NOT NULL,
            cost REAL NOT NULL,
            FOREIGN KEY (clientID) REFERENCES client(clientID)
        )
    """, save=True)
    db.run("""
        CREATE TABLE IF NOT EXISTS employee (
            employeeID INTEGER PRIMARY KEY AUTOINCREMENT,
            userID INTEGER NOT NULL,
            payslipID INTEGER NOT NULL,
            firstname TEXT NOT NULL,
            surname TEXT NOT NULL,
            phonenumber TEXT NOT NULL,
            email TEXT NOT NULL,
            datemade TEXT NOT NULL,
            FOREIGN KEY (userID) REFERENCES user(userID),
            FOREIGN KEY (payslipID) REFERENCES payslip(payslipID)
        )
    """, save=True)
    db.run("""
        CREATE TABLE IF NOT EXISTS payslip (
            payslipID INTEGER PRIMARY KEY AUTOINCREMENT,
            wage TEXT NOT NULL,
            hoursworked TEXT NOT NULL,
            totalpay TEXT NOT NULL
        )
    """, save=True)

# DATA VALIDATION

class Validation:

    details_length = 25
    name_length = 25
    allowed_roles = ("admin", "owner", "receptionist", "barber")
    service_prices = {
        "Hair Cut": "15.00",
        "Beard Trim": "10.00",
        "Shave": "12.00",
        "Hair Cut + Beard Trim": "22.00",
        "Full Service": "28.00",
    }
    allowed_services = tuple(service_prices.keys())

    def valid_email(email):
        return re.match(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$", email) is not None

    def valid_phonenumber(phonenumber):
        return re.match(r"^\d{4}\s\d{6}$", phonenumber) is not None

    def date(date_str):
        try:
            return datetime.strptime(date_str, "%d/%m/%Y").date()
        except ValueError:
            return None

    def time(time_str):
        try:
            return datetime.strptime(time_str, "%H:%M").time()
        except ValueError:
            return None

    def valid_date(date_str):
        return Validation.date(date_str) is not None

    def valid_time(time_str):
        return Validation.time(time_str) is not None

    def valid_appointment_date(date_str):
        parsed_date = Validation.date(date_str)
        if parsed_date is None:
            return False
        today = date.today()
        latest = date(2030, 12, 31)
        return today <= parsed_date <= latest

    def valid_appointment_time(time_str):
        time = Validation.time(time_str)
        if time is None:
            return False
        start = datetime.strptime("09:00", "%H:%M").time()
        end = datetime.strptime("18:00", "%H:%M").time()
        return start <= time < end

    def in_the_past(date_str, time_str):
        return datetime.strptime(f"{date_str} {time_str}", "%d/%m/%Y %H:%M") < datetime.now()

    def valid_pay(pay):
        if not re.match(r"^\d+(\.\d{1,2})?$", pay):
            return False
        return 0 <= float(pay) <= 1000

    def valid_role(role):
        return role in Validation.allowed_roles

    def valid_service(service):
        if not service:
            return False
        service_name = service.split(" - ", 1)[0].strip()
        return service_name in Validation.allowed_services

    def valid_firstname(firstname):
        return firstname.isalpha() and len(firstname) <= Validation.name_length

    def valid_surname(surname):
        return surname.isalpha() and len(surname) <= Validation.name_length

    def valid_hoursworked(hoursworked):
        return hoursworked.isdigit() and 0 <= int(hoursworked) <= 99

    def valid_appointment(db, date, time, ignore_id=0):
        result = db.run("SELECT COUNT(*) FROM appointment WHERE dateofappointment=? AND timeofappointment=? AND appointmentID<>?", (date, time, ignore_id), getone=True)
        count = result[0] if result else 0
        return count < 3

# EMAIL CONFIRMATION

class EmailVerification:

    def __init__(self):
        self.code = None

    def generate_code(self):
        self.code = str(100000 + secrets.randbelow(900000))
        return self.code

    def send_code(self, email_reciever, firstname, surname):
        email_sender = os.environ.get("BARBER_EMAIL")
        email_password = os.environ.get("BARBER_EMAIL_PASSWORD")
        if not email_sender or not email_password:
            # Demo mode: no email account configured, so show the code in the terminal instead
            print(f"[Demo mode] Verification code for {firstname} {surname}: {self.code}")
            return
        em = EmailMessage()
        em["From"] = email_sender
        em["To"] = email_reciever
        em["Subject"] = "Barber Club - Booking Verification"
        em.set_content(f"""Hello {firstname} {surname},
        To confirm your appointment at Barber Club, please enter the following 6-digit code:
        {self.code}
        If you did not request this booking, ignore this email.
        Barber Club""")
        context = ssl.create_default_context()
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context) as smtp:
            smtp.login(email_sender, email_password)
            smtp.send_message(em)

    def verify(self, entered_code):
        return entered_code == self.code

# DEFINE ACCESS PER ROLE

class AuthManager:

    role_access = {
        "admin": ["Users", "Clients", "Appointments", "Employees", "Payslips", "Reports"],
        "owner": ["Users", "Clients", "Appointments", "Employees", "Payslips", "Reports"],
        "receptionist": ["Users", "Clients", "Appointments", "Employees", "Reports"],
        "barber": ["Clients", "Appointments"]
    }
    def __init__(self, db):
        self.db = db

# USER REGISTER VALIDATION

    def register(self, username, password, role, firstname, surname, email, phonenumber):

        if not username or not password:
            return False, "Username and password required."

        if len(username) > Validation.details_length:
            return False, "Username must be 25 characters or less."

        if len(password) > Validation.details_length:
            return False, "Password must be 25 characters or less."

        if not Validation.valid_role(role):
            return False, "Invalid role."

        if not Validation.valid_firstname(firstname):
            return False, "Invalid first name."

        if not Validation.valid_surname(surname):
            return False, "Invalid surname."

        if not Validation.valid_email(email):
            return False, "Invalid email."

        if not Validation.valid_phonenumber(phonenumber):
            return False, "Invalid phone number."

        check = self.db.run("SELECT * FROM user WHERE username=?", (username,), getone=True)

        if check:
            return False, "Username already exists."

        if role == "owner":
            existing_owner = self.db.run("SELECT userID FROM user WHERE role=?", ("owner",), getone=True)
            if existing_owner:
                return False, "There is already an owner"

        hashed_password = bcrypt.hashpw(password.encode(), bcrypt.gensalt())
        user_id = self.db.run("INSERT INTO user (username, password, role) VALUES (?, ?, ?)", (username, hashed_password, role), save=True, return_id=True)
        payslip_id = self.db.run("INSERT INTO payslip (wage, hoursworked, totalpay) VALUES (?, ?, ?)", ("0.00", "0", "0.00"), save=True, return_id=True)
        datemade = datetime.now().strftime("%d/%m/%Y")
        self.db.run("INSERT INTO employee (userID, payslipID, firstname, surname, phonenumber, email, datemade) VALUES (?, ?, ?, ?, ?, ?, ?)", (user_id, payslip_id, firstname, surname, phonenumber, email, datemade), save=True)
        return True, "Account and employee record created"

# USER LOGIN VALIDATION

    def login(self, username, password):

        if not username or not password:
            return False, None, "Username and password required."

        if len(username) > Validation.details_length:
            return False, None, "Username too long."

        if len(password) > Validation.details_length:
            return False, None, "Password too long."

        user = self.db.run("SELECT * FROM user WHERE username=?", (username,), getone=True)

        if user is None:
            return False, None, "Invalid login."

        stored = user[2]

        if isinstance(stored, str):
            stored = stored.encode()

        if not bcrypt.checkpw(password.encode(), stored):
            return False, None, "Invalid login."

        return True, user[3], "Login successful."

# MAIN WINDOW

class App(ctk.CTk):

    def __init__(self):
        super().__init__()
        self.title("Barber Club")
        self.geometry("1200x720")
        create_database()
        self.db = Database()
        self.auth = AuthManager(self.db)
        self.frames = {}
        self.frames["login"] = LoginFrame(self, self, self.auth)
        self.frames["register"] = RegisterFrame(self, self, self.auth)
        self.frames["booking"] = BookingFrame(self, self, self.db)
        self.frames["start"] = StartScreen(self, self)
        self.frames["start"].pack(fill="both", expand=True)

# FRAME SWAPPING

    def show_frame(self, name):
        for f in self.frames.values():
            f.pack_forget()
        self.frames[name].pack(fill="both", expand=True)

    def build_dashboard(self, role):
        allowed = AuthManager.role_access.get(role, [])
        dashboard = Dashboard(self, self.db, role, self)
        dashboard.load_pages(allowed)
        self.frames["dashboard"] = dashboard

# START SCREEN

class StartScreen(ctk.CTkFrame):

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app

        img = Image.open("barber_logo.png")
        self.ctk_img = CTkImage(img, size=(400, 200))
        label = ctk.CTkLabel(self, image=self.ctk_img, text=None)
        label.pack(pady=20)

        ctk.CTkLabel(self, text="Welcome to Barber Club").pack(pady=40)
        ctk.CTkButton(self, text="Staff login", command=lambda: app.show_frame("login")).pack(pady=20)
        ctk.CTkButton(self, text="Want to book an appointment?", command=lambda: app.show_frame("booking")).pack(pady=20)

# REGISTER FRAME

class RegisterFrame(ctk.CTkFrame):

    def __init__(self, parent, app, auth):
        super().__init__(parent)
        self.app = app
        self.auth = auth

        img = Image.open("barber_logo.png")
        self.ctk_img = CTkImage(img, size=(400, 200))
        label = ctk.CTkLabel(self, image=self.ctk_img, text=None)
        label.pack(pady=10)

        ctk.CTkLabel(self, text="Register").pack(pady=20)
        self.firstname = ctk.CTkEntry(self, placeholder_text="First Name")
        self.firstname.pack(pady=5)
        self.surname = ctk.CTkEntry(self, placeholder_text="Surname")
        self.surname.pack(pady=5)
        self.email = ctk.CTkEntry(self, placeholder_text="Email")
        self.email.pack(pady=5)
        self.phonenumber = ctk.CTkEntry(self, placeholder_text="Phone Number")
        self.phonenumber.pack(pady=5)
        self.username = ctk.CTkEntry(self, placeholder_text="Username")
        self.username.pack(pady=5)
        self.password = ctk.CTkEntry(self, placeholder_text="Password", show="*")
        self.password.pack(pady=5)
        self.role = ctk.CTkOptionMenu(self, values=["admin", "owner", "receptionist", "barber"])
        self.role.pack(pady=5)
        self.email_verifier = EmailVerification()

        ctk.CTkButton(self, text="Register", command=self.do_register).pack(pady=5)
        ctk.CTkButton(self, text="Go to Login", command=lambda: app.show_frame("login")).pack(pady=5)
        ctk.CTkButton(self, text="Return", command=lambda: app.show_frame("start")).pack(pady=5)

# REGISTER FUNCTION

    def do_register(self):
        firstname = self.firstname.get().strip()
        surname = self.surname.get().strip()
        email = self.email.get().strip()
        username = self.username.get().strip()
        password = self.password.get().strip()
        role = self.role.get()

        if not all([firstname, surname, email, username, password]):
            CTkMessagebox(title="Missing Information", message="Please complete all fields.")
            return

        if not Validation.valid_firstname(firstname):
            CTkMessagebox(title="Invalid First Name", message="First name must contain letters only and be no more than 25 characters.")
            return

        if not Validation.valid_surname(surname):
            CTkMessagebox(title="Invalid Surname", message="Surname must contain letters only and be no more than 25 characters.")
            return

        if not Validation.valid_email(email):
            CTkMessagebox(title="Invalid Email", message="Please enter a valid email address.")
            return

        if not Validation.valid_phonenumber(self.phonenumber.get().strip()):
            CTkMessagebox(title="Invalid Phone Number", message="Phone number must be in the format: 0000 000000.")
            return

        self.pending_register = {
            "firstname": firstname,
            "surname": surname,
            "email": email,
            "phonenumber": self.phonenumber.get().strip(),
            "username": username,
            "password": password,
            "role": role
        }

        self.email_verifier.generate_code()
        self.email_verifier.send_code(email, firstname, surname)
        self.show_verification_popup()

# POPUP FORM TO REGISTER

    def show_verification_popup(self):
        win = ctk.CTkToplevel(self)
        win.title("Email Verification")
        win.geometry("300x200")
        win.grab_set()

        ctk.CTkLabel(win, text="A 6-digit code has been sent\nto your email.", justify="center").pack(pady=15)

        code_entry = ctk.CTkEntry(win, placeholder_text="Enter 6-digit code")
        code_entry.pack(pady=10)
        result_label = ctk.CTkLabel(win, text="")
        result_label.pack(pady=5)

        def verify_code():
            entered = code_entry.get().strip()

            if not entered.isdigit() or len(entered) != 6:
                result_label.configure(text="Invalid code format")
                return

            if not self.email_verifier.verify(entered):
                result_label.configure(text="Incorrect code")
                return

            ok, msg = self.complete_register()
            win.destroy()

            if ok:
                CTkMessagebox(title="Registration Successful", message=msg)
                self.app.show_frame("login")
            else:
                CTkMessagebox(title="Registration Failed", message=msg)

        ctk.CTkButton(win, text="Verify", command=verify_code).pack(pady=15)

    def complete_register(self):
        data = self.pending_register
        ok, msg = self.auth.register(data["username"], data["password"], data["role"], data["firstname"], data["surname"], data["email"], data["phonenumber"])
        self.pending_register = None
        return ok, msg

# LOGIN FRAME

class LoginFrame(ctk.CTkFrame):

    def __init__(self, parent, app, auth):
        super().__init__(parent)
        self.app = app
        self.auth = auth

        img = Image.open("barber_logo.png")
        self.ctk_img = CTkImage(img, size=(400, 200))
        label = ctk.CTkLabel(self, image=self.ctk_img, text=None)
        label.pack(pady=10)

        ctk.CTkLabel(self, text="Login").pack(pady=20)

        self.username = ctk.CTkEntry(self, placeholder_text="Username")
        self.username.pack(pady=5)
        self.password = ctk.CTkEntry(self, placeholder_text="Password", show="*")
        self.password.pack(pady=5)
        self.result = ctk.CTkLabel(self, text="")
        self.result.pack(pady=5)

        ctk.CTkButton(self, text="Login", command=self.do_login).pack(pady=5)
        ctk.CTkButton(self, text="Go to Register", command=lambda: app.show_frame("register")).pack(pady=5)
        ctk.CTkButton(self, text="Return", command=lambda: app.show_frame("start")).pack(pady=5)

# LOGIN FUNCTION

    def do_login(self):
        username = self.username.get().strip()
        password = self.password.get()

        if len(username) > Validation.details_length:
            self.result.configure(text="Username must be 25 characters or less.")
            return

        if len(password) > Validation.details_length:
            self.result.configure(text="Password must be 25 characters or less.")
            return

        ok, role, msg = self.auth.login(username, password)
        self.result.configure(text=msg)

        if ok:
            self.app.build_dashboard(role)
            self.app.show_frame("dashboard")

# CLIENT BOOKING FRAME

class BookingFrame(ctk.CTkFrame):

    def __init__(self, parent, app, db):
        super().__init__(parent)
        self.app = app
        self.db = db
        self.email_verifier = EmailVerification()

        img = Image.open("barber_logo.png")
        self.ctk_img = CTkImage(img, size=(400, 200))
        label = ctk.CTkLabel(self, image=self.ctk_img, text=None)
        label.pack(pady=10)

        ctk.CTkLabel(self, text="Book an Appointment").pack(pady=20)

        details_row = ctk.CTkFrame(self, fg_color="transparent", border_width=0)
        details_row.pack(pady=15, padx=20, fill="x")
        details_row.grid_columnconfigure(0, weight=1)
        details_row.grid_columnconfigure(1, weight=1)

        client_frame = ctk.CTkFrame(details_row, width=560, fg_color="transparent", border_width=0)
        client_frame.grid(row=0, column=0, padx=(0, 10), sticky="n")

        ctk.CTkLabel(client_frame, text="Client Details").grid(row=0, column=1, columnspan=2, pady=(10, 15))
        client_frame.grid_columnconfigure(0, weight=1)
        client_frame.grid_columnconfigure(1, weight=0)
        client_frame.grid_columnconfigure(2, weight=0)
        client_frame.grid_columnconfigure(3, weight=1)

        ctk.CTkLabel(client_frame, text="First Name").grid(row=1, column=1, sticky="w", padx=10, pady=6)
        self.firstname = ctk.CTkEntry(client_frame, placeholder_text="First Name", width=220)
        self.firstname.grid(row=1, column=2, padx=10, pady=6)

        ctk.CTkLabel(client_frame, text="Surname").grid(row=2, column=1, sticky="w", padx=10, pady=6)
        self.surname = ctk.CTkEntry(client_frame, placeholder_text="Surname", width=220)
        self.surname.grid(row=2, column=2, padx=10, pady=6)

        ctk.CTkLabel(client_frame, text="Phone Number").grid(row=3, column=1, sticky="w", padx=10, pady=6)
        self.phonenumber = ctk.CTkEntry(client_frame, placeholder_text="0000 000000", width=220)
        self.phonenumber.grid(row=3, column=2, padx=10, pady=6)

        ctk.CTkLabel(client_frame, text="Email").grid(row=4, column=1, sticky="w", padx=10, pady=6)
        self.email = ctk.CTkEntry(client_frame, placeholder_text="Email", width=220)
        self.email.grid(row=4, column=2, padx=10, pady=6)

        appointment_frame = ctk.CTkFrame(details_row, width=560, fg_color="transparent", border_width=0)
        appointment_frame.grid(row=0, column=1, padx=(10, 0), sticky="n")

        ctk.CTkLabel(appointment_frame, text="Appointment Details").grid(row=0, column=1, columnspan=2, pady=(10, 15))
        appointment_frame.grid_columnconfigure(0, weight=1)
        appointment_frame.grid_columnconfigure(1, weight=0)
        appointment_frame.grid_columnconfigure(2, weight=0)
        appointment_frame.grid_columnconfigure(3, weight=1)

        ctk.CTkLabel(appointment_frame, text="Date").grid(row=1, column=1, sticky="w", padx=10, pady=6)
        self.selected_date = date.today()
        self.calendar_year = self.selected_date.year
        self.calendar_month = self.selected_date.month
        self.date_display = ctk.StringVar(value=self.selected_date.strftime("%d/%m/%Y"))
        date_frame = ctk.CTkFrame(appointment_frame, fg_color="transparent", border_width=0)
        date_frame.grid(row=1, column=2, padx=10, pady=6)
        self.date_label = ctk.CTkLabel(date_frame, textvariable=self.date_display, anchor="w")
        self.date_label.grid(row=0, column=0, sticky="w", padx=(0, 10))
        ctk.CTkButton(date_frame, text="Choose Date", width=120, command=self.calendar_popup).grid(row=0, column=1, padx=(10, 0))

        ctk.CTkLabel(appointment_frame, text="Time").grid(row=2, column=1, sticky="w", padx=10, pady=6)
        self.time_slots = [
            f"{hour:02d}:{minute:02d}"
            for hour in range(9, 18)
            for minute in (0, 30)
        ]
        
        self.selected_time = ctk.StringVar(value=self.time_slots[0])
        self.time_menu = ctk.CTkOptionMenu(appointment_frame, values=self.time_slots, variable=self.selected_time, width=220)
        self.time_menu.grid(row=2, column=2, padx=10, pady=6)

        ctk.CTkLabel(appointment_frame, text="Service").grid(row=3, column=1, sticky="w", padx=10, pady=6)
        self.service_prices = Validation.service_prices
        self.service_options = list(self.service_prices.keys())
        self.selected_service = ctk.StringVar(value=self.service_options[0])
        self.service_menu = ctk.CTkOptionMenu(appointment_frame, values=self.service_options, variable=self.selected_service, width=220)
        self.service_menu.grid(row=3, column=2, padx=10, pady=6)

        buttons = ctk.CTkFrame(self, fg_color="transparent", border_width=0)
        buttons.pack(pady=20)

        ctk.CTkButton(buttons, text="Confirm Booking", command=self.booking).pack(side="left", padx=10)
        ctk.CTkButton(buttons, text="Cancel", command=lambda: app.show_frame("start")).pack(side="left", padx=10)

# CLIENT BOOKING VALIDATION

    def booking(self):
        firstname = self.firstname.get().strip()
        surname = self.surname.get().strip()
        phonenumber = self.phonenumber.get().strip()
        email = self.email.get().strip()
        date = self.selected_date.strftime("%d/%m/%Y")
        time = self.selected_time.get().strip()
        service_name = self.selected_service.get().strip()
        pay = self.service_prices.get(service_name, "")

        if not all([firstname, surname, phonenumber, email, date, time, service_name]):
            CTkMessagebox(title="Missing Information", message="Please complete all fields.")
            return

        if not Validation.valid_firstname(firstname):
            CTkMessagebox(title="Invalid First Name", message="First name must contain letters only and be no more than 25 characters.")
            return

        if not Validation.valid_surname(surname):
            CTkMessagebox(title="Invalid Surname", message="Surname must contain letters only and be no more than 25 characters.")
            return

        if not Validation.valid_appointment_date(date):
            CTkMessagebox(title="Invalid Appointment Date", message="Appointment date must be from today up to 31/12/2030 in the format (DD/MM/YYYY).")
            return

        if not Validation.valid_appointment_time(time):
            CTkMessagebox(title="Invalid Appointment Time", message="Appointment time must be from 09:00 up to 17:59 in the format (HH:MM).")
            return

        if Validation.in_the_past(date, time):
            CTkMessagebox(title="Invalid Appointment Time", message="That time has already passed today. Please choose a later time.")
            return

        if not pay or not Validation.valid_pay(pay):
            CTkMessagebox(title="Invalid Service", message="Please choose a valid service option.")
            return

        if not Validation.valid_email(email):
            CTkMessagebox(title="Invalid Email", message="Please enter a valid email address.")
            return

        if not Validation.valid_phonenumber(phonenumber):
            CTkMessagebox(title="Invalid Phone Number", message="Phone number must be in format: 0000 000000.",)
            return

        if not Validation.valid_appointment(self.db, date, time):
            CTkMessagebox(title="Appointment Slot Full", message="This time slot is fully booked (max 3 appointments per slot). Please choose a different time.")
            return

        self.pending_booking = {
            "firstname": firstname,
            "surname": surname,
            "phonenumber": phonenumber,
            "email": email,
            "date": date,
            "time": time,
            "service": service_name,
            "pay": pay
        }

        self.email_verifier.generate_code()
        self.email_verifier.send_code(email, firstname, surname)
        self.show_verification_popup()

# CALENDAR AND TIME

    def calendar_popup(self):
        win = ctk.CTkToplevel(self)
        win.title("Select Appointment Date")
        win.geometry("330x300")
        win.grab_set()

        header = ctk.CTkFrame(win)
        header.pack(fill="x", padx=10, pady=(10, 5))

        ctk.CTkButton(header, text="<", width=36, command=lambda: self.change_month(-1, title_label, days_frame, win)).pack(side="left")
        title_label = ctk.CTkLabel(header, text="")
        title_label.pack(side="left", expand=True)

        ctk.CTkButton(header, text=">", width=36, command=lambda: self.change_month(1, title_label, days_frame, win)).pack(side="right")
        days_frame = ctk.CTkFrame(win)
        days_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.render_calendar(title_label, days_frame, win)

    def change_month(self, delta, title_label, days_frame, popup):
        month = self.calendar_month + delta
        year = self.calendar_year
        if month < 1:
            month = 12
            year -= 1
        elif month > 12:
            month = 1
            year += 1

        self.calendar_month = month
        self.calendar_year = year
        self.render_calendar(title_label, days_frame, popup)

    def render_calendar(self, title_label, days_frame, popup=None):
        for widget in days_frame.winfo_children():
            widget.destroy()

        title_label.configure(text=f"{calendar.month_name[self.calendar_month]} {self.calendar_year}")

        weekdays = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        for col, day_name in enumerate(weekdays):
            ctk.CTkLabel(days_frame, text=day_name).grid(row=0, column=col, padx=2, pady=2)

        first_weekday, num_days = calendar.monthrange(self.calendar_year, self.calendar_month)
        today = date.today()
        latest = date(2030, 12, 31)
        self.render_calendar_days_recursive(
            days_frame=days_frame,
            popup=popup,
            day_num=1,
            num_days=num_days,
            row=1,
            col=first_weekday,
            today=today,
            latest=latest,
        )

    def render_calendar_days_recursive(self, days_frame, popup, day_num, num_days, row, col, today, latest):
        if day_num > num_days:
            return

        candidate = date(self.calendar_year, self.calendar_month, day_num)
        selectable = today <= candidate <= latest
        is_selected = candidate == self.selected_date

        button = ctk.CTkButton(days_frame, text=str(day_num), width=40, command=lambda d=day_num: self.set_selected_date(d, popup), state="normal" if selectable else "disabled")
        button.grid(row=row, column=col, padx=2, pady=2)

        next_col = col + 1
        next_row = row
        if next_col > 6:
            next_col = 0
            next_row += 1

        self.render_calendar_days_recursive(
            days_frame=days_frame,
            popup=popup,
            day_num=day_num + 1,
            num_days=num_days,
            row=next_row,
            col=next_col,
            today=today,
            latest=latest,
        )

    def set_selected_date(self, day_num, popup):
        self.selected_date = date(self.calendar_year, self.calendar_month, day_num)
        self.date_display.set(self.selected_date.strftime("%d/%m/%Y"))
        if popup is not None:
            popup.destroy()

# POPUP FORM FOR BOOKING

    def show_verification_popup(self):
        win = ctk.CTkToplevel(self)
        win.title("Email Verification")
        win.geometry("300x200")
        win.grab_set()

        ctk.CTkLabel(win, text="A 6-digit code has been sent\nto your email.", justify="center").pack(pady=15)

        code_entry = ctk.CTkEntry(win, placeholder_text="Enter 6-digit code")
        code_entry.pack(pady=10)
        result_label = ctk.CTkLabel(win, text="")
        result_label.pack(pady=5)

        def verify_code():
            entered = code_entry.get().strip()

            if not entered.isdigit() or len(entered) != 6:
                result_label.configure(text="Invalid code format")
                return

            if not self.email_verifier.verify(entered):
                result_label.configure(text="Incorrect code")
                return

            self.save_verified_booking()
            win.destroy()

            CTkMessagebox(title="Booking Confirmed", message="Your appointment has been confirmed")

            self.app.show_frame("start")

        ctk.CTkButton(win, text="Verify", command=verify_code).pack(pady=15)

    def save_verified_booking(self):
        data = self.pending_booking
        existing_client = self.db.run("SELECT clientID FROM client WHERE email = ?",
        (data["email"],), getone=True)

        if existing_client:
            client_id = existing_client[0]
        else:
            client_id = self.db.run("INSERT INTO client (firstname, surname, phonenumber, email) VALUES (?, ?, ?, ?)",
            (data["firstname"], data["surname"], data["phonenumber"], data["email"]), save=True, return_id=True)

        self.db.run("INSERT INTO appointment (clientID, datemade, dateofappointment, timeofappointment, service, cost) VALUES (?, strftime('%d/%m/%Y','now'), ?, ?, ?, ?)",
        (client_id, data["date"], data["time"], data["service"], data["pay"]), save=True)
        self.pending_booking = None

# DASHBOARD

class Dashboard(ctk.CTkFrame):

    def __init__(self, parent, db, role, app):
        super().__init__(parent)
        self.db = db
        self.role = role
        self.app = app
        self.sidebar = ctk.CTkFrame(self, width=220)
        self.sidebar.pack(side="left", fill="y")
        self.content = ctk.CTkFrame(self)
        self.content.pack(side="right", fill="both", expand=True)
        self.pages = {}

    def load_pages(self, allowed):
        table_pages = {
            "Users": ("user", ("userID", "username", "role")),
            "Clients": ("client", ("clientID", "firstname", "surname", "phonenumber", "email")),
            "Appointments": ("appointment", ("appointmentID", "clientID", "datemade", "dateofappointment", "timeofappointment", "service", "cost")),
            "Employees": ("employee", ("employeeID", "userID", "payslipID", "firstname", "surname", "phonenumber", "email", "datemade")),
            "Payslips": ("payslip", ("payslipID", "wage", "hoursworked", "totalpay")),
        }

        img = Image.open("profile.png")
        self.ctk_img = CTkImage(img, size=(130, 280))
       
        for name in allowed:
            if self.role == "barber" and name == "Reports":
                continue

            button = ctk.CTkButton(self.sidebar, text=name, command=lambda n=name: self.show_page(n))
            button.pack(pady=10)

            if name == "Reports":
                page = ReportsPage(self.content, self.db)
            else:
                table, cols = table_pages[name]
                page = Page(self.content, self.db, name, cols, table, self.role)

            self.pages[name] = page
   
        self.profile_label = ctk.CTkLabel(self.sidebar, image=self.ctk_img, text="")
        self.profile_label.pack(pady=(20, 10))

        ctk.CTkButton(self.sidebar, text="Log Out", command=self.confirm_logout).pack(pady=20)

    def confirm_logout(self):
        prompt = CTkMessagebox(title="Confirm Log Out", message="Are you sure you want to log out?", option_1="No", option_2="Yes")

        if prompt.get() == "Yes":
            self.app.show_frame("start")

    def show_page(self, name):
        for p in self.pages.values():
            p.pack_forget()
        self.pages[name].pack(fill="both", expand=True)

# TREEVIEW PAGES

class Page(ctk.CTkFrame):

    def __init__(self, parent, db, name, columns, table, role):
        super().__init__(parent)
        self.db = db
        self.name = name
        self.columns = columns
        self.table = table
        self.role = role
        self.sort_descending = {}

        ctk.CTkLabel(self, text=name).pack(pady=10)

        user_design = {"fg_color": "transparent", "border_width": 0} if self.table == "user" else {}

        box = ctk.CTkFrame(self, **user_design)
        box.pack(fill="both", expand=True, padx=20, pady=20)

        self.tree = ttk.Treeview(box, columns=columns, show="headings")

        for col in columns:
            self.tree.heading(col, text=col, command=lambda c=col: self.sort_by_column(c))
            self.tree.column(col, width=120)
        self.tree.pack(fill="both", expand=True)

# SEARCH BAR

        search_frame = ctk.CTkFrame(self, **user_design)
        search_frame.pack(fill="x", padx=20, pady=5)
        self.search_entry = ctk.CTkEntry(search_frame,placeholder_text="Search")
        self.search_entry.pack(side="left", fill="x", expand=True, padx=5)

        ctk.CTkButton(search_frame, text="Search", command=self.search_record).pack(side="left", padx=5)
        ctk.CTkButton(search_frame, text="Reset", command=self.load_information).pack(side="left", padx=5)

# BUTTONS

        buttons = ctk.CTkFrame(self, **user_design)
        buttons.pack(pady=10)

        if self.table != "user":
            ctk.CTkButton(buttons, text="Add " + name, command=self.add_record).pack(side="left", padx=5)

        delete = self.role in ("admin", "owner")
        if self.table != "user" or delete:
            ctk.CTkButton(buttons, text="Edit " + name, command=self.edit_record).pack(side="left", padx=5)

        delete = self.role in ("admin", "owner")
        if self.table != "user" or delete:
            ctk.CTkButton(buttons, text="Delete " + name, command=self.delete_record).pack(side="left", padx=5)

        self.load_information()

# PASSWORD RESET

        if self.table == "user" and self.role != "receptionist":
            ctk.CTkButton(buttons, text="Reset Password", command=self.reset_password).pack(side="left", padx=5)

    def reset_password(self):
        item = self.tree.focus()
        if not item:
            CTkMessagebox(title="No Selection", message="Please select a user to reset the password.")
            return

        row = self.tree.item(item)["values"]
        user_id = row[0]
        username = row[1]

        win = ctk.CTkToplevel()
        win.title("Reset Password")
        win.geometry("300x250")

        ctk.CTkLabel(win,text=f"Reset password for\n{username}",).pack(pady=15)

        new_password = ctk.CTkEntry(win, placeholder_text="New Password", show="*")
        new_password.pack(pady=10)
        confirm_password = ctk.CTkEntry(win, placeholder_text="Confirm Password", show="*")
        confirm_password.pack(pady=10)

        def save():
            password1 = new_password.get()
            password2 = confirm_password.get()

            if not password1 or not password2:
                CTkMessagebox(title="Error", message="All fields required.")
                return

            if password1 != password2:
                CTkMessagebox(title="Error", message="Passwords do not match.")
                return

            if len(password1) > Validation.details_length:
                CTkMessagebox(title="Error", message="Password must be 25 characters or less.")
                return

            if len(password2) > Validation.details_length:
                CTkMessagebox(title="Error", message="Password must be 25 characters or less.")
                return

            hashed = bcrypt.hashpw(password1.encode(), bcrypt.gensalt())

            self.db.run("UPDATE user SET password=? WHERE userID=?", (hashed, user_id), save=True)

            win.destroy()

            CTkMessagebox(title="Success", message="Password successfully reset.")

        ctk.CTkButton(win, text="Reset Password", command=save).pack(pady=15)

# LOAD INFORMATION

    def load_information(self):
        cols = ",".join(self.columns)
        rows = self.db.run(f"SELECT {cols} FROM {self.table}")

        for i in self.tree.get_children():
            self.tree.delete(i)

        for row in rows:
            self.tree.insert("", "end", values=row)

    def sort_key(self, column_name, raw_value):
        value = "" if raw_value is None else str(raw_value).strip()
        col = column_name.lower()

        if "date" in col:
            parsed_date = Validation.date(value)
            if parsed_date is not None:
                return (0, parsed_date.toordinal())

        if "time" in col:
            parsed_time = Validation.time(value)
            if parsed_time is not None:
                return (1, parsed_time.hour * 60 + parsed_time.minute)

        try:
            return (2, float(value))
        except ValueError:
            return (3, value.lower())

    def sort_by_column(self, column_name):
        descending = self.sort_descending.get(column_name, False)
        rows = [
            (self.sort_key(column_name, self.tree.set(item, column_name)), item)
            for item in self.tree.get_children("")
        ]
        rows.sort(key=lambda pair: pair[0], reverse=descending)

        for index, (_, item) in enumerate(rows):
            self.tree.move(item, "", index)

        self.sort_descending[column_name] = not descending

# POPUP WINDOW FOR BUTTONS

    def popup_form(self, title, old=None):
        win = ctk.CTkToplevel()
        win.title(title)
        win.geometry("300x600")

        entries = {}
        roles = ["admin", "owner", "receptionist", "barber"]
        primary_key = self.columns[0]

        for i, col in enumerate(self.columns):
            ctk.CTkLabel(win, text=col).pack(pady=(10, 0))

            if col == primary_key:
                entry = ctk.CTkEntry(win)

                if old:
                    entry.insert(0, str(old[i]))
                else:
                    entry.insert(0, "Auto")

                entry.configure(state="disabled")
                entry.pack()
                entries[col] = entry
                continue

            if self.table == "user" and col.lower() == "role":
                entry = ctk.CTkOptionMenu(win, values=roles)
                entry.set(old[i] if old else roles[0])
            elif self.table == "appointment" and col.lower() == "service":
                services = list(Validation.allowed_services)
                entry = ctk.CTkOptionMenu(win, values=services)

                current_value = old[i] if old else ""
                current_service = str(current_value).split(" - ", 1)[0].strip() if current_value else ""
                if current_service in services:
                    entry.set(current_service)
                else:
                    entry.set(services[0])
            elif self.table == "appointment" and col.lower() == "cost":
                entry = ctk.CTkEntry(win)
                if old:
                    entry.insert(0, old[i])
                entry.configure(state="disabled")
            else:
                entry = ctk.CTkEntry(win)
                if old:
                    entry.insert(0, old[i])

            if self.table == "payslip" and col.lower() == "totalpay":
                entry.delete(0, "end")
                entry.insert(0, "Auto")
                entry.configure(state="disabled")

            if self.table == "employee" and col.lower() == "datemade":
                if not old:
                    entry.delete(0, "end")
                    entry.insert(0, "Auto")
                    entry.configure(state="disabled")
                else:
                    existing = old[i]
                    if not existing or str(existing).strip() == "":
                        entry.delete(0, "end")
                        entry.insert(0, datetime.now().strftime("%d/%m/%Y"))
                    else:
                        entry.delete(0, "end")
                        entry.insert(0, existing)

            entry.pack()
            entries[col] = entry

        if self.table == "appointment" and "service" in entries and "cost" in entries:
            def sync_cost(selected_service=None):
                service_name = (selected_service if selected_service is not None else entries["service"].get()).strip()
                cost_value = Validation.service_prices.get(service_name, "")
                cost_entry = entries["cost"]
                cost_entry.configure(state="normal")
                cost_entry.delete(0, "end")
                cost_entry.insert(0, cost_value)
                cost_entry.configure(state="disabled")

            entries["service"].configure(command=lambda choice: sync_cost(choice))
            sync_cost()

        return win, entries

# ADD FUNCTION

    def add_record(self):
        win, ent = self.popup_form("Add " + self.name)

        def save():
            primary_key = self.columns[0]
            cols = [c for c in self.columns if c != primary_key]
            vals = []

            for c in cols:
                value = ent[c].get().strip()

                if self.table == "employee" and c.lower() == "datemade":
                    value = datetime.now().strftime("%d/%m/%Y")

                if self.table == "user" and c.lower() == "password":
                    if not value:
                        CTkMessagebox(title="Missing Password", message="Password is required.")
                        return
                    if len(value) > Validation.details_length:
                        CTkMessagebox(title="Invalid Length", message="Password must be 25 characters or less.")
                        return
                    value = bcrypt.hashpw(value.encode(), bcrypt.gensalt())

                if self.table == "user" and c.lower() == "username":
                    if not value:
                        CTkMessagebox(title="Missing Username", message="Username is required.")
                        return
                    if len(value) > Validation.details_length:
                        CTkMessagebox(title="Invalid Length", message="Username must be 25 characters or less.")
                        return

                if self.table == "user" and c.lower() == "role":
                    if not Validation.valid_role(value.lower()):
                        CTkMessagebox(title="Invalid Role", message="Role must be admin, owner, receptionist, or barber.")
                        return

                if c.lower() == "firstname":
                    if not Validation.valid_firstname(value):
                        CTkMessagebox(title="Invalid First Name", message="First name must contain letters only and be no more than 25 characters.")
                        return

                if c.lower() == "surname":
                    if not Validation.valid_surname(value):
                        CTkMessagebox(title="Invalid Surname", message="Surname must contain letters only and be no more than 25 characters.")
                        return

                if c.lower() == "datemade":
                    if not Validation.valid_date(value):
                        CTkMessagebox(title="Invalid Date Format", message="Date must be in the format DD/MM/YYYY (e.g. 10/06/2026).")
                        return

                if self.table == "appointment" and c.lower() == "dateofappointment":
                    if not Validation.valid_appointment_date(value):
                        CTkMessagebox(title="Invalid Appointment Date", message="Appointment date must be from today up to 31/12/2030 in the format (DD/MM/YYYY).")
                        return

                if self.table == "appointment" and c.lower() == "timeofappointment":
                    if not Validation.valid_appointment_time(value):
                        CTkMessagebox(title="Invalid Appointment Time", message="Appointment time must be from 09:00 up to 17:59 in the format (HH:MM).")
                        return
                    
                    check = ent["dateofappointment"].get().strip()
                    if check and not Validation.valid_appointment(self.db, check, value):
                        CTkMessagebox(title="Appointment Slot Full", message="This time slot is fully booked (max 3 appointments per slot). Please choose a different time.")
                        return

                if self.table == "appointment" and c.lower() == "service":
                    if not Validation.valid_service(value):
                        CTkMessagebox(title="Invalid Service", message="Select a valid service.")
                        return

                if self.table == "appointment" and c.lower() == "cost":
                    service_name = ent["service"].get().strip()
                    value = Validation.service_prices.get(service_name, "")
                    if not Validation.valid_pay(value):
                        CTkMessagebox(title="Invalid Cost", message="Cost must match a valid service.")
                        return

                if c.lower() == "wage":
                    if not Validation.valid_pay(value):
                        CTkMessagebox( title="Invalid Amount", message="Wage must be a number between 0.00 and 1000.00 with only 2 decimal numbers.")
                        return

                if self.table == "payslip" and c.lower() == "totalpay":
                    try:
                        wage = float(ent["wage"].get())
                        hours = float(ent["hoursworked"].get())
                        value = round(wage * hours, 2)
                    except ValueError:
                        CTkMessagebox(title="Calculation Error", message="Wage and hours Worked must be valid numbers.")
                        return

                if c.lower() == "hoursworked":
                    if not Validation.valid_hoursworked(value):
                        CTkMessagebox(title="Invalid Hours Worked", message="Hours worked must be a numeric value (e.g. 8 or 40).")
                        return

                if c.lower() == "email":
                    if not Validation.valid_email(value):
                        CTkMessagebox(title="Invalid Email", message="Please enter a valid email address.")
                        return

                if c.lower() == "phonenumber":
                    if not Validation.valid_phonenumber(value):
                        CTkMessagebox(title="Invalid Phone Number", message="Phone number must be in format: 0000 000000.",)
                        return

                vals.append(value)
            marks = ",".join("?" * len(cols))
            self.db.run(f"INSERT INTO {self.table} ({','.join(cols)}) VALUES ({marks})", vals, save=True)

            self.load_information()
            win.destroy()

        ctk.CTkButton(win, text="Save", command=save).pack(pady=10)

# EDIT FUNCTION

    def edit_record(self):
        item = self.tree.focus()
        if not item:
            CTkMessagebox(title="No Selection", message="Please select a record to edit.")
            return

        old = self.tree.item(item)["values"]
        win, ent = self.popup_form("Edit " + self.name, old)

        def update():
            primary_key = self.columns[0]
            cols = [
                c for c in self.columns
                if c != primary_key
                and not (self.table == "user" and c.lower() == "password")
            ]
            vals = []

            if self.table == "user":
                role_field = next((c for c in cols if c.lower() == "role"), None)
                if role_field:
                    new_role = ent[role_field].get().strip().lower()
                    if not Validation.valid_role(new_role):
                        CTkMessagebox(title="Invalid Role", message="Role must be admin, owner, receptionist, or barber.")
                        return
                    if new_role == "owner":
                        existing_owner = self.db.run("SELECT userID FROM user WHERE role=? AND userID<>?", ("owner", old[0]), getone=True)
                        if existing_owner:
                            CTkMessagebox(title="Owner Exists", message="There is already an owner")
                            return

            for c in cols:
                value = ent[c].get().strip()
                field_name = c.lower()

                no_length_check = ("id" in field_name or field_name in ("datemade", "dateofappointment", "timeofappointment", "wage", "hoursworked", "totalpay", "service", "cost"))
                if not no_length_check and len(value) > Validation.details_length:
                    CTkMessagebox(title="Invalid Length", message=f"{c} must be 25 characters or less.")
                    return

                if self.table == "employee" and c.lower() == "datemade":
                    if value.lower() == "auto" or value == "":
                        prev = old[self.columns.index("datemade")]
                        if prev and str(prev).strip() != "":
                            value = prev
                        else:
                            value = datetime.now().strftime("%d/%m/%Y")

                if c.lower() == "firstname":
                    if not Validation.valid_firstname(value):
                        CTkMessagebox(title="Invalid First Name", message="First name must contain letters only and be no more than 25 characters.")
                        return

                if c.lower() == "surname":
                    if not Validation.valid_surname(value):
                        CTkMessagebox(title="Invalid Surname", message="Surname must contain letters only and be no more than 25 characters.")
                        return

                if c.lower() == "datemade":
                    if not Validation.valid_date(value):
                        CTkMessagebox(title="Invalid Date Format", message="Date must be in the format DD/MM/YYYY (e.g. 10/06/2026).")
                        return

                if self.table == "user" and c.lower() == "username":
                    if not value:
                        CTkMessagebox(title="Missing Username", message="Username is required.")
                        return

                if self.table == "appointment" and c.lower() == "dateofappointment":
                    if not Validation.valid_appointment_date(value):
                        CTkMessagebox(title="Invalid Appointment Date", message="Appointment date must be from today up to 31/12/2030 in the format (DD/MM/YYYY).")
                        return

                if self.table == "appointment" and c.lower() == "timeofappointment":
                    if not Validation.valid_appointment_time(value):
                        CTkMessagebox(title="Invalid Appointment Time", message="Appointment time must be from 09:00 up to 17:59 in the format (HH:MM).")
                        return
                    
                    check = ent["dateofappointment"].get().strip()
                    if check and not Validation.valid_appointment(self.db, check, value, old[0]):
                        CTkMessagebox(title="Appointment Slot Full", message="This time slot is fully booked (max 3 appointments per slot). Please choose a different time.")
                        return

                if self.table == "appointment" and c.lower() == "service":
                    if not Validation.valid_service(value):
                        CTkMessagebox(title="Invalid Service", message="Select a valid service.")
                        return

                if self.table == "appointment" and c.lower() == "cost":
                    service_name = ent["service"].get().strip()
                    value = Validation.service_prices.get(service_name, "")
                    if not Validation.valid_pay(value):
                        CTkMessagebox(title="Invalid Cost", message="Cost must match a valid service.")
                        return

                if c.lower() == "wage":
                    if not Validation.valid_pay(value):
                        CTkMessagebox( title="Invalid Amount", message="Wage must be a number between 0.00 and 1000.00 with only 2 decimal numbers")
                        return

                if self.table == "payslip" and c.lower() == "totalpay":
                    try:
                        wage = float(ent["wage"].get())
                        hours = float(ent["hoursworked"].get())
                        value = round(wage * hours, 2)
                    except ValueError:
                        CTkMessagebox(title="Calculation Error", message="Wage and hours Worked must be valid numbers.")
                        return

                if c.lower() == "hoursworked":
                    if not Validation.valid_hoursworked(value):
                        CTkMessagebox(title="Invalid Hours Worked", message="Hours worked must be a numeric value (e.g. 8 or 40).")
                        return

                if c.lower() == "email":
                    if not Validation.valid_email(value):
                        CTkMessagebox(title="Invalid Email", message="Please enter a valid email address.")
                        return

                if c.lower() == "phonenumber":
                    if not Validation.valid_phonenumber(value):
                        CTkMessagebox(title="Invalid Phone Number", message="Phone number must be in format: 0000 000000.",)
                        return

                vals.append(value)
            vals.append(old[0])
            set_part = ",".join([c + "=?" for c in cols])
            self.db.run(f"UPDATE {self.table} SET {set_part} WHERE {self.columns[0]}=?", vals, save=True)

            self.load_information()
            win.destroy()

        ctk.CTkButton(win, text="Update", command=update).pack(pady=10)

# DELETE FUNCTION

    def delete_record(self):
        item = self.tree.focus()
        if not item:
            CTkMessagebox(title="No Selection", message="Please select a record to delete.")
            return

        row = self.tree.item(item)["values"]
        row_id = row[0]

        win = ctk.CTkToplevel()
        win.title("Confirm Delete")
        win.geometry("300x150")

        ctk.CTkLabel(win, text=f"Delete record {row_id}?",).pack(pady=20)

        buttons = ctk.CTkFrame(win)
        buttons.pack(pady=10)

        def yes():
            try:
                self.db.run(f"DELETE FROM {self.table} WHERE {self.columns[0]}=?", (row_id,), save=True)
            except sqlite3.IntegrityError:
                win.destroy()
                CTkMessagebox(title="Cannot Delete", message="Other records still use this one, so it can't be deleted.")
                return

            self.load_information()
            win.destroy()

        def no():
            win.destroy()

        ctk.CTkButton(buttons, text="Yes", command=yes).pack(side="left", padx=10)
        ctk.CTkButton(buttons, text="No", command=no).pack(side="right", padx=10)

# SEARCH FUNCTION

    def search_record(self):
        keyword = self.search_entry.get().strip()

        if not keyword:
            self.load_information()
            return

        cols = ",".join(self.columns)
        conditions = " OR ".join([f"CAST({col} AS TEXT) LIKE ?" for col in self.columns])
        values = [f"%{keyword}%"] * len(self.columns)
        query = f"SELECT {cols} FROM {self.table} WHERE {conditions}"
        rows = self.db.run(query, values)

        for i in self.tree.get_children():
            self.tree.delete(i)

        for row in rows:
            self.tree.insert("", "end", values=row)

# REPORTS

class ReportsPage(ctk.CTkFrame):

    def __init__(self, parent, db):
        super().__init__(parent)
        self.db = db

        ctk.CTkLabel(self, text="Reports").pack(pady=(15, 10))
        ctk.CTkButton(self, text="Generate Monthly Report", command=self.generate_report).pack(pady=10)

        self.output = ctk.CTkTextbox(self, width=700, height=380)
        self.output.pack(fill="both", expand=True, padx=20, pady=(5, 20))

    def generate_report(self):
        rows = self.db.run("""
            WITH appointment_monthly AS (
                SELECT 
                    substr(datemade, 4, 2) AS month,
                    substr(datemade, 7, 4) AS year,
                    COUNT(*) AS appointments,
                    COUNT(DISTINCT CASE
                        WHEN appointmentID = (
                            SELECT MIN(appointmentID)
                            FROM appointment a2
                            WHERE a2.clientID = appointment.clientID
                        )
                        THEN clientID
                    END) AS new_clients,
                    COALESCE(SUM(
                        CASE
                            WHEN cost IS NOT NULL AND TRIM(cost) <> '' THEN CAST(cost AS REAL)
                            WHEN TRIM(service) = 'Hair Cut' THEN 15.00
                            WHEN TRIM(service) = 'Beard Trim' THEN 10.00
                            WHEN TRIM(service) = 'Shave' THEN 12.00
                            WHEN TRIM(service) = 'Hair Cut + Beard Trim' THEN 22.00
                            WHEN TRIM(service) = 'Full Service' THEN 28.00
                            ELSE 0
                        END
                    ), 0) AS revenue
                FROM appointment
                WHERE datemade IS NOT NULL
                AND LENGTH(datemade) = 10
                GROUP BY year, month
            ),
            employee_monthly AS (
                SELECT
                    substr(datemade, 4, 2) AS month,
                    substr(datemade, 7, 4) AS year,
                    COUNT(DISTINCT employeeID) AS new_employees
                FROM employee
                WHERE datemade IS NOT NULL
                AND LENGTH(datemade) = 10
                GROUP BY year, month
            )
            SELECT
                am.month,
                am.year,
                am.appointments,
                am.new_clients,
                COALESCE(em.new_employees, 0) AS new_employees,
                am.revenue
            FROM appointment_monthly am
            LEFT JOIN employee_monthly em
                ON am.month = em.month
            AND am.year = em.year
            ORDER BY am.year, am.month
        """)
        service_rows = self.db.run("""
            SELECT service, COUNT(*)
            FROM appointment
            WHERE service IS NOT NULL
            AND TRIM(service) <> ''
            GROUP BY service
            ORDER BY COUNT(*) DESC
        """)

        self.output.delete("1.0", "end")
        self.output.insert("end", "Monthly Report\n")
        self.output.insert("end", "-" * 50 + "\n")

        if not rows:
            self.output.insert("end", "No appointment records found.\n")
            return

        total_appointments = 0
        total_clients = 0
        total_employees = 0
        total_revenue = 0.0
        months = []
        appointments_count = []
        clients_count = []
        employees_count = []
        revenue_count = []
        
        for month, year, appointments, clients, employees, revenue in rows:
            revenue_value = float(revenue or 0)
            self.output.insert("end", f"{month}/{year} : {appointments} appointment(s) {clients} new client(s) {employees} new employees(s) Revenue: £{revenue_value:.2f}\n")
            total_appointments += appointments
            total_clients += clients
            total_employees += employees
            total_revenue += revenue_value
            months.append(f"{month}/{year}")
            appointments_count.append(appointments)
            clients_count.append(clients)
            employees_count.append(employees)
            revenue_count.append(revenue_value)
            
        self.output.insert("end", "-" * 50 + "\n")
        self.output.insert("end", f"Total new appointments : {total_appointments}\n")
        self.output.insert("end", f"Total new clients : {total_clients}\n")
        self.output.insert("end", f"Total new employees : {total_employees}\n")
        self.output.insert("end", f"Total revenue : £{total_revenue:.2f}\n")

# REPORT GRAPHS / CHARTS

        service_alias = {
            "15.00": "Hair Cut",
            "10.00": "Beard Trim",
            "12.00": "Shave",
            "22.00": "Hair Cut + Beard Trim",
            "28.00": "Full Service",
        }
        service_totals = {}
        for raw_service, count in service_rows:
            label = str(raw_service).strip()
            if " - " in label:
                label = label.split(" - ", 1)[0].strip()
            label = service_alias.get(label, label)
            service_totals[label] = service_totals.get(label, 0) + count

        fig, (graph1, graph2, graph3) = plt.subplots(1, 3, figsize=(18, 6))
        x = range(len(months))
        width = 0.25
        graph1.bar([i - width for i in x], appointments_count, width, label="New Appointments")
        graph1.bar([i for i in x], clients_count, width, label="New Clients")
        graph1.bar([i + width for i in x], employees_count, width, label="New Employees")
        graph1.set_xlabel("Month/Year")
        graph1.set_ylabel("Count")
        graph1.set_title("Monthly Report")
        graph1.set_xticks(list(x))
        graph1.set_xticklabels(months)
        graph1.legend()

        if service_totals:
            graph2.pie(list(service_totals.values()), labels=list(service_totals.keys()), autopct="%1.1f%%")
            graph2.set_title("Service Distribution")
        else:
            graph2.axis("off")
            graph2.text(0.5, 0.5, "No service data", ha="center")

        graph3.bar(months, revenue_count, width=0.6, label="Money Made")
        graph3.set_xlabel("Month/Year")
        graph3.set_ylabel("Money Made (£)")
        graph3.set_title("Money Made by Month and Year")
        graph3.legend()

        fig.tight_layout()
        plt.show()

# START LOOP

if __name__ == "__main__":
    app = App()
    app.mainloop()