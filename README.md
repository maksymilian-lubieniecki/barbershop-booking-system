# Barbershop Booking & Records System

A desktop app for a barbershop. Customers book appointments, and staff manage clients, employees, appointments and payslips. I built it in Python as my A-Level Computer Science coursework.

## Features

- **Role-based logins** for owner, administrator, receptionist and barber, each with its own view and permissions
- **Secure passwords** hashed with bcrypt
- **Email verification codes** to confirm bookings and new accounts (shown in the terminal in demo mode)
- **SQLite database** for users, clients, appointments, employees and payslips, with input validation plus add, edit, delete, search and sort
- **Business reports** drawn as charts with Matplotlib, such as appointments and money made per month
- **Consistent design** set by a JSON theme file for CustomTkinter

## Tech stack

Python · CustomTkinter · SQLite · bcrypt · Matplotlib · JSON

## Running it

You need Python 3.11 or newer.

```bash
pip install -r requirements.txt
python Main.py
```

The included `BarberClub.db` holds made-up demo data. You can sign in with these demo accounts or register your own:

| Username | Password | View |
|----------|----------|------|
| Owner | owner | Owner |
| a | a | Administrator |
| r | r | Receptionist |
| b | b | Barber |

### Sending real verification emails (optional)

By default the app runs in demo mode and prints booking verification codes to the terminal. To send them by email instead, set these environment variables to a Gmail address and an [app password](https://support.google.com/accounts/answer/185833):

```bash
BARBER_EMAIL=you@gmail.com
BARBER_EMAIL_PASSWORD=your-app-password
```

## Java version

I later rebuilt this in Java, split into separate classes with tests: [barbershop-booking-java](https://github.com/maksymilian-lubieniecki/barbershop-booking-java)
