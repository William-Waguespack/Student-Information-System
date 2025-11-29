# CSE108 Lab08 - MiniProject

A Flask web application for managing student course enrollments with an admin interface.

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

Or using Python 3:

```bash
python3 -m pip install -r requirements.txt
```

### 2. Set Up Environment Variables

Create a `.env` file in the project root directory:

Then edit `.env` and add your secret key:

```
SECRET_KEY=your-secret-key-here
```

### 3. Start the Server

```bash
python3 server.py
```

Or on Windows:

```bash
python server.py
```

The server will start on `http://localhost:5000`

## Dummy User Accounts

### Admin Account

- **Username:** `admin`
- **Password:** `admin`
- **Role:** Admin
- **Access:** Admin panel (redirects automatically after login)

### Student Account

- **Username:** `alice`
- **Password:** `password123`
- **Role:** Student
- **Access:** Student dashboard

### Teacher Accounts

The following teacher accounts are automatically created when courses are loaded from `course_data.json`:

- **Username:** `Ralph Jenkins`
- **Password:** `defaultpassword`
- **Role:** Teacher

- **Username:** `Susan Walker`
- **Password:** `defaultpassword`
- **Role:** Teacher

- **Username:** `Ammon Hepworth`
- **Password:** `defaultpassword`
- **Role:** Teacher

## Accessing the Application

1. **Login Page:** `http://localhost:5000/login`
2. **Signup Page:** `http://localhost:5000/signup`
3. **Admin Panel:** `http://localhost:5000/admin` (admin role only)

## Features

- **Students:** View courses, enroll in classes, see grades
- **Teachers:** View teaching courses, manage student grades
- **Admin:** Full CRUD operations on all database models via Flask-Admin

## Notes

- The database is automatically created when you first run the application
- Courses and enrollments are loaded from `course_data.json` on startup
- Admin users are automatically redirected to the admin panel after login
