# CareerLaunch 🚀
### Full Stack Web Development Project | Job & Recruitment Management System

CareerLaunch is a full-stack web application developed to simplify the job search and recruitment process. It provides dedicated portals for candidates and recruiters to manage job applications, recruitment activities, and interview schedules.

<p align="center">
  <img src="https://img.shields.io/badge/Project-Full%20Stack%20Web%20Development-blue" />
  <img src="https://img.shields.io/badge/Python-Flask-black?logo=python" />
  <img src="https://img.shields.io/badge/Database-MySQL-blue?logo=mysql" />
  <img src="https://img.shields.io/badge/Status-Completed-success" />
</p>

---

## 📌 Project Overview

The main objective of CareerLaunch is to create a user-friendly job portal where candidates can find suitable job opportunities and recruiters can efficiently manage hiring activities.

The application includes authentication, database integration, job management, application tracking, and interview scheduling.


## ✨ Features

### 👨‍💻 Candidate Module
- User registration and login
- Candidate profile management
- PDF resume upload
- Browse and search job opportunities
- Apply for available jobs
- Save jobs for later
- Track application status
- View scheduled interviews
- Skill-based job matching

### 🏢 Recruiter Module
- Recruiter registration and login
- Recruiter dashboard
- Create, edit, and manage job postings
- Set vacancies and experience requirements
- View candidate applications
- Update application status
- Schedule and reschedule interviews
- Email notifications

## 🛠️ Technology Stack

| Category | Technologies |
|---|---|
| Frontend | HTML5, CSS3, Bootstrap, JavaScript |
| Backend | Python, Flask |
| Database | MySQL |
| Email Integration | Gmail SMTP |
| Tools | Visual Studio Code, Git, GitHub |

## 🏗️ Application Architecture

```text
        User (Candidate / Recruiter)
                    |
                    v
          Frontend Interface
       HTML | CSS | Bootstrap | JS
                    |
                    v
             Flask Backend
          Python | Flask Routes
                    |
          -------------------
          |                 |
          v                 v
      MySQL Database    Gmail SMTP
          |
          v
     Application Data
```

## 📂 Project Structure

```text
CareerLaunch/
│
├── app.py
├── db.py
├── careerlaunch_db.sql
├── requirements.txt
├── .gitignore
│
├── static/
│   └── css/
│       └── style.css
│
└── templates/
    ├── index.html
    ├── login.html
    ├── register.html
    ├── dashboard.html
    ├── jobs.html
    ├── profile.html
    ├── add_job.html
    ├── edit_job.html
    ├── recruiter_dashboard.html
    └── ...
```

## ⚙️ Installation & Setup

### 1. Clone the repository

```bash
git clone https://github.com/Sonampatil18/CareerLaunch.git
cd CareerLaunch
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate on Windows:

```bash
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the root directory:

```env
SECRET_KEY=your_secret_key
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_NAME=careerlaunch_db
GMAIL_APP_PASSWORD=your_gmail_app_password
```

### 5. Configure MySQL Database

Import `careerlaunch_db.sql` into your MySQL server to create the required database tables.

### 6. Run the application

```bash
python app.py
```

Open in your browser:

`http://127.0.0.1:5000`

## 🔐 Security

- Environment variables are used for sensitive configuration.
- `.env` and virtual environment files are excluded from Git.
- Uploaded resumes are excluded from the public repository.

## 🎯 Learning Outcomes

Through this project, I gained practical experience in:

- Full Stack Web Application Development
- Python Flask backend development
- MySQL database connectivity and CRUD operations
- Frontend development and responsive UI design
- User authentication and session management
- REST-style route handling
- Git and GitHub version control

## 📸 Project Screenshots

1. [Home Page](screenshots/home-page.webp.png)
2. [Login Page](screenshots/login-page.png)
3. [Registration Page](screenshots/register-page.png)
4. [Candidate Dashboard](screenshots/candidate-dashboard.png)
5. [Find Jobs Page](screenshots/jobs-page.png)
6. [My Applications](screenshots/my-applications.png)
7. [Recruiter Dashboard](screenshots/recruiter-dashboard.png)
8. [Recruiter Applicants](screenshots/recruiter-applicants.png)
9. [Interviews Page](screenshots/interviews-page.png)


## 👩‍💻 Developer

**Sonam Patil**

- GitHub: [Sonampatil18](https://github.com/Sonampatil18)
- LinkedIn: [Connect on LinkedIn](https://www.linkedin.com/in/sonam-patil-a45512257)

---

<p align="center">
  <b>CareerLaunch – Connecting Talent with Opportunities.</b>
  <br/>
  Built with Python, Flask, MySQL and Web Technologies.
</p>
