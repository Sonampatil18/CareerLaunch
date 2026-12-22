from PyPDF2 import PdfReader
import os
from dotenv import load_dotenv

load_dotenv()
from werkzeug.utils import secure_filename

from flask import Flask, render_template, request, redirect, url_for, flash, session, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from db import get_db_connection
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

def extract_resume_skills(resume_path):
    skills_list = [
        "python", "java", "javascript", "html", "css",
        "flask", "django", "react", "mysql", "sql",
        "bootstrap", "tailwind", "node.js", "aws",
        "tensorflow", "pandas", "numpy", "git"
    ]

    extracted_text = ""

    try:
        reader = PdfReader(resume_path)

        for page in reader.pages:
            extracted_text += page.extract_text() or ""

    except Exception as e:
        print("Resume extraction error:", e)
        return []

    extracted_text = extracted_text.lower()

    found_skills = [
        skill for skill in skills_list
        if skill in extracted_text
    ]

    return found_skills


app = Flask(__name__)

app.secret_key = os.getenv("SECRET_KEY")

# Gmail SMTP Configuration
app.config["MAIL_SERVER"] = "smtp.gmail.com"
app.config["MAIL_PORT"] = 587
app.config["MAIL_USE_TLS"] = True
app.config["MAIL_USERNAME"] = "sonu1jan2005sonwane@gmail.com"
app.config["MAIL_PASSWORD"] = os.getenv("GMAIL_APP_PASSWORD")


# Generate Password Reset Token
def generate_reset_token(email):
    serializer = URLSafeTimedSerializer(app.secret_key)
    return serializer.dumps(email, salt="password-reset-salt")


# Send Password Reset Email
def send_reset_email(email, reset_link):
    message = MIMEMultipart()
    message["From"] = app.config["MAIL_USERNAME"]
    message["To"] = email
    message["Subject"] = "CareerLaunch - Password Reset"

    body = f"""
    Hello,

    We received a request to reset your CareerLaunch password.

    Click the link below:
    {reset_link}

    This link expires in 30 minutes.

    If you did not request this, ignore this email.

    Regards,
    CareerLaunch Team
    """

    message.attach(MIMEText(body, "plain"))

    with smtplib.SMTP(
        app.config["MAIL_SERVER"],
        app.config["MAIL_PORT"]
    ) as server:
        server.starttls()
        server.login(
            app.config["MAIL_USERNAME"],
            app.config["MAIL_PASSWORD"]
        )
        server.send_message(message)


def send_application_notification(email, candidate_name, job_title, company_name, status):
    try:
        message = MIMEMultipart()

        message["From"] = app.config["MAIL_USERNAME"]
        message["To"] = email

        if status == "Shortlisted":
            message["Subject"] = f"Congratulations! Shortlisted for {job_title}"
            body = f"""
Dear {candidate_name},

Congratulations!

You have been shortlisted for the position of {job_title}
at {company_name}.

The recruiter has reviewed your application and shortlisted
you for the next stage of the recruitment process.

Further details regarding the next round will be shared
with you shortly.

Regards,
{company_name} Recruitment Team
CareerLaunch
"""

        elif status == "Rejected":
            message["Subject"] = f"Application Update - {job_title}"
            body = f"""
Dear {candidate_name},

Thank you for applying for {job_title} at {company_name}.

After careful consideration, we regret to inform you that
we will not be moving forward with your application.

We wish you all the best in your future career.

Regards,
{company_name} Recruitment Team
CareerLaunch
"""

        elif status == "Selected":
            message["Subject"] = f"Congratulations! Selected for {job_title}"
            body = f"""
Dear {candidate_name},

Congratulations!

You have been selected for {job_title} at {company_name}.

The recruitment team will share further joining details
with you shortly.

Regards,
{company_name} Recruitment Team
CareerLaunch
"""

        else:
            print("No notification configured for status:", status)
            return

        message.attach(MIMEText(body, "plain"))
        print("MAIL USERNAME:", app.config["MAIL_USERNAME"])
        print("MAIL PASSWORD LOADED:", bool(app.config["MAIL_PASSWORD"]))
        print("RECIPIENT:", email)

        with smtplib.SMTP(
            app.config["MAIL_SERVER"],
            app.config["MAIL_PORT"],
            timeout=30
        ) as server:

            server.ehlo()
            server.starttls()
            server.ehlo()

            server.login(
                app.config["MAIL_USERNAME"],
                app.config["MAIL_PASSWORD"].replace(" ", "")
            )

            server.send_message(message)

        print("APPLICATION NOTIFICATION SENT:", email, status)

    except Exception as e:
        print("APPLICATION NOTIFICATION ERROR:", repr(e))
        raise
    



# Resume Upload Configuration
UPLOAD_FOLDER = os.path.join(app.root_path, "uploads")
ALLOWED_EXTENSIONS = {"pdf"}

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Forgot Password Page
@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()

        if not email:
            flash("Please enter your email address.", "error")
            return redirect(url_for("forgot_password"))

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        try:
            cursor.execute(
                "SELECT id FROM users WHERE email = %s",
                (email,)
            )

            user = cursor.fetchone()

            if user:
                token = generate_reset_token(email)

                reset_link = url_for(
                    "reset_password",
                    token=token,
                    _external=True
                )

                send_reset_email(email, reset_link)

        except Exception as e:
            print("Password reset email error:", e)

        finally:
            cursor.close()
            connection.close()

        flash(
            "If an account exists with that email, a reset link will be sent.",
            "info"
        )
        return redirect(url_for("login"))

    return render_template("forgot_password.html")

# Reset Password
@app.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    try:
        serializer = URLSafeTimedSerializer(app.secret_key)
        email = serializer.loads(
            token,
            salt="password-reset-salt",
            max_age=1800
        )
    except (SignatureExpired, BadSignature):
        flash("This password reset link is invalid or expired.", "error")
        return redirect(url_for("forgot_password"))

    if request.method == "POST":
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if len(password) < 8:
            flash("Password must be at least 8 characters.", "error")
            return redirect(url_for("reset_password", token=token))

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return redirect(url_for("reset_password", token=token))

        connection = get_db_connection()
        cursor = connection.cursor()

        try:
            hashed_password = generate_password_hash(password)

            cursor.execute(
                "UPDATE users SET password = %s WHERE email = %s",
                (hashed_password, email)
            )
            connection.commit()

            flash("Password updated successfully. Please log in.", "success")
            return redirect(url_for("login"))

        finally:
            cursor.close()
            connection.close()

    return render_template("reset_password.html")

# Home Page
@app.route("/")
def home():
    return render_template("index.html")


# Registration Page
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        role = request.form.get("role", "candidate").strip().lower()

        if not name or not email or not password or not confirm_password:
            flash("Please fill in all fields.", "error")
            return redirect(url_for("register"))

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return redirect(url_for("register"))

        if role not in ("candidate", "recruiter"):
            flash("Please select a valid account type.", "error")
            return redirect(url_for("register"))

        connection = get_db_connection()
        cursor = connection.cursor()

        try:
            cursor.execute(
                "SELECT id FROM users WHERE email = %s",
                (email,)
            )

            if cursor.fetchone():
                flash("This email is already registered.", "error")
                return redirect(url_for("register"))

            hashed_password = generate_password_hash(password)

            cursor.execute(
                """
                INSERT INTO users (name, email, password, role)
                VALUES (%s, %s, %s, %s)
                """,
                (name, email, hashed_password, role)
            )

            connection.commit()
            flash("Registration successful! Please log in.", "success")
            return redirect(url_for("login"))

        except Exception as error:
            connection.rollback()
            print("Registration error:", error)
            flash("Something went wrong. Please try again.", "error")
            return redirect(url_for("register"))

        finally:
            cursor.close()
            connection.close()

    return render_template("register.html")


# Login Page
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Please enter your email and password.", "error")
            return redirect(url_for("login"))

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        try:
            cursor.execute(
                "SELECT * FROM users WHERE email = %s",
                (email,)
            )

            user = cursor.fetchone()

            if user and check_password_hash(user["password"], password):
                session.clear()
                session["user_id"] = user["id"]
                session["user_name"] = user["name"]
                session["user_role"] = user["role"]

                flash("Login successful!", "success")
                return redirect(url_for("dashboard"))

            flash("Invalid email or password.", "error")
            return redirect(url_for("login"))

        finally:
            cursor.close()
            connection.close()

    return render_template("login.html")



# Job Search Page
@app.route("/jobs")
def jobs():

    if "user_id" not in session:
        flash("Please log in first.", "error")
        return redirect(url_for("login"))

    keyword = request.args.get("keyword", "").strip()
    location = request.args.get("location", "").strip()

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        query = "SELECT * FROM jobs WHERE 1=1"
        values = []

        if keyword:
            query += " AND (job_title LIKE %s OR company_name LIKE %s)"
            values.extend([f"%{keyword}%", f"%{keyword}%"])

        if location:
            query += " AND location LIKE %s"
            values.append(f"%{location}%")

        query += " ORDER BY created_at DESC"

        cursor.execute(query, values)
        job_list = cursor.fetchall()

        return render_template(
            "jobs.html",
            jobs=job_list,
            keyword=keyword,
            location=location
        )

    finally:
        cursor.close()
        connection.close()

        


# My Applications
@app.route("/my-applications")
def my_applications():

    if "user_id" not in session:
        flash("Please log in first.", "error")
        return redirect(url_for("login"))

    user_id = session["user_id"]

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                applications.id,
                applications.status,
                applications.applied_at,
                jobs.job_title,
                jobs.company_name,
                jobs.location,
                jobs.salary
            FROM applications
            JOIN jobs
                ON applications.job_id = jobs.id
            WHERE applications.user_id = %s
            ORDER BY applications.applied_at DESC
            """,
            (user_id,)
        )

        application_list = cursor.fetchall()

        return render_template(
            "my_applications.html",
            applications=application_list
        )

    finally:
        cursor.close()
        connection.close()



# Withdraw Job Application
@app.route("/withdraw-application/<int:application_id>", methods=["POST"])
def withdraw_application(application_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "candidate":
        flash("Only candidates can withdraw applications.", "error")
        return redirect(url_for("recruiter_dashboard"))

    user_id = session["user_id"]

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            UPDATE applications
            SET status = 'Withdrawn'
            WHERE id = %s
              AND user_id = %s
              AND status IN ('Applied', 'Under Review')
            """,
            (application_id, user_id)
        )

        connection.commit()

        if cursor.rowcount > 0:
            flash("Application withdrawn successfully!", "success")
        else:
            flash(
                "Application cannot be withdrawn. It may already be processed.",
                "error"
            )

    except Exception as error:
        connection.rollback()
        print("Withdraw application error:", error)
        flash("Unable to withdraw application.", "error")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("my_applications"))



# My Interviews
@app.route("/my-interviews")
def my_interviews():

    if "user_id" not in session:
        flash("Please log in first.", "error")
        return redirect(url_for("login"))

    user_id = session["user_id"]

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                interviews.id,
                interviews.interview_date,
                interviews.interview_type,
                interviews.interview_link,
                interviews.notes,
                interviews.status,
                jobs.job_title,
                jobs.company_name
            FROM interviews
            JOIN applications
                ON interviews.application_id = applications.id
            JOIN jobs
                ON applications.job_id = jobs.id
            WHERE applications.user_id = %s
            ORDER BY interviews.interview_date ASC
            """,
            (user_id,)
        )

        interview_list = cursor.fetchall()

        return render_template(
            "my_interviews.html",
            interviews=interview_list
        )

    finally:
        cursor.close()
        connection.close()


# Skill Gap Analyzer
@app.route("/skill-analyzer", methods=["GET", "POST"])
def skill_analyzer():

    if "user_id" not in session:
        flash("Please log in first.", "error")
        return redirect(url_for("login"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT id, job_title, company_name, required_skills
            FROM jobs
            ORDER BY job_title
            """
        )

        job_list = cursor.fetchall()
        analysis = None

        if request.method == "POST":

            job_id = request.form.get("job_id")
            candidate_skills = request.form.get("skills", "")

            selected_job = next(
                (job for job in job_list if str(job["id"]) == job_id),
                None
            )

            if selected_job and candidate_skills.strip():

                required = [
                    skill.strip().lower()
                    for skill in (selected_job["required_skills"] or "").split(",")
                    if skill.strip()
                ]

                candidate = {
                    skill.strip().lower()
                    for skill in candidate_skills.split(",")
                    if skill.strip()
                }

                matched = [
                    skill for skill in required if skill in candidate
                ]

                missing = [
                    skill for skill in required if skill not in candidate
                ]

                percentage = round(
                    (len(matched) / len(required)) * 100
                ) if required else 0

                analysis = {
                    "job_title": selected_job["job_title"],
                    "matched": matched,
                    "missing": missing,
                    "percentage": percentage
                }

        return render_template(
            "skill_analyzer.html",
            jobs=job_list,
            analysis=analysis
        )

    finally:
        cursor.close()
        connection.close()



# Recruiter Dashboard
@app.route("/recruiter-dashboard")
def recruiter_dashboard():

    if "user_id" not in session:
        flash("Please log in first.", "error")
        return redirect(url_for("login"))

    if session.get("user_role") != "recruiter":
        flash("Access denied. Recruiter account required.", "error")
        return redirect(url_for("dashboard"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    recruiter_id = session["user_id"]

    try:

        # Fetch recruiter's job postings
        cursor.execute(
            """
            SELECT *
            FROM jobs
            WHERE recruiter_id = %s
            ORDER BY created_at DESC
            """,
            (recruiter_id,)
        )

        recruiter_jobs = cursor.fetchall()

        # 1. Total Jobs Posted
        cursor.execute(
            """
            SELECT COUNT(*) AS total_jobs
            FROM jobs
            WHERE recruiter_id = %s
            """,
            (recruiter_id,)
        )

        total_jobs = cursor.fetchone()["total_jobs"]

        # 2. Total Applicants
        cursor.execute(
            """
            SELECT COUNT(*) AS total_applicants
            FROM applications
            JOIN jobs ON applications.job_id = jobs.id
            WHERE jobs.recruiter_id = %s
            """,
            (recruiter_id,)
        )

        total_applicants = cursor.fetchone()["total_applicants"]

        # 3. Shortlisted Candidates
        cursor.execute(
            """
            SELECT COUNT(*) AS shortlisted_candidates
            FROM applications
            JOIN jobs ON applications.job_id = jobs.id
            WHERE jobs.recruiter_id = %s
            AND applications.status = 'Shortlisted'
            """,
            (recruiter_id,)
        )

        shortlisted_candidates = cursor.fetchone()["shortlisted_candidates"]

        # 4. Scheduled Interviews
        cursor.execute(
            """
            SELECT COUNT(*) AS scheduled_interviews
            FROM interviews
            JOIN applications
                ON interviews.application_id = applications.id
            JOIN jobs
                ON applications.job_id = jobs.id
            WHERE jobs.recruiter_id = %s
            AND interviews.status = 'Scheduled'
            """,
            (recruiter_id,)
        )

        scheduled_interviews = cursor.fetchone()["scheduled_interviews"]

        # Dashboard Statistics
        stats = {
            "total_jobs": total_jobs,
            "total_applicants": total_applicants,
            "shortlisted_candidates": shortlisted_candidates,
            "scheduled_interviews": scheduled_interviews
        }

        return render_template(
            "recruiter_dashboard.html",
            jobs=recruiter_jobs,
            stats=stats
        )

    finally:
        cursor.close()
        connection.close()


# Update Job Status (Active / Closed)
@app.route("/update-job-status/<int:job_id>/<status>", methods=["POST"])
def update_job_status(job_id, status):

    if "user_id" not in session:
        flash("Please log in first.", "error")
        return redirect(url_for("login"))

    if session.get("user_role") != "recruiter":
        flash("Access denied. Recruiter account required.", "error")
        return redirect(url_for("dashboard"))

    if status not in ["Active", "Closed"]:
        flash("Invalid job status.", "error")
        return redirect(url_for("recruiter_dashboard"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        recruiter_id = session["user_id"]

        # Check that this job belongs to the logged-in recruiter
        cursor.execute(
            """
            SELECT id FROM jobs
            WHERE id = %s AND recruiter_id = %s
            """,
            (job_id, recruiter_id)
        )

        job = cursor.fetchone()

        if not job:
            flash("Job not found or access denied.", "error")
            return redirect(url_for("recruiter_dashboard"))

        # Update job status
        cursor.execute(
            """
            UPDATE jobs
            SET status = %s
            WHERE id = %s AND recruiter_id = %s
            """,
            (status, job_id, recruiter_id)
        )

        connection.commit()

        flash(f"Job status updated to {status}.", "success")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("recruiter_dashboard"))



# View Applicants
@app.route("/recruiter-applicants")
def recruiter_applicants():

    if "user_id" not in session:
        flash("Please log in first.", "error")
        return redirect(url_for("login"))

    if session.get("user_role") != "recruiter":
        flash("Access denied. Recruiter account required.", "error")
        return redirect(url_for("dashboard"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        job_id = request.args.get("job_id", type=int)

        if job_id:
            cursor.execute(
                """
                SELECT
                    applications.id AS application_id,
                    applications.status,
                    applications.applied_at,
                    users.name AS candidate_name,
                    users.email AS candidate_email,
                    users.resume_path AS resume_path,
                    users.education AS candidate_education,
                    users.skills AS candidate_skills,
                    jobs.job_title,
                    jobs.company_name
                FROM applications
                JOIN users
                    ON applications.user_id = users.id
                JOIN jobs
                    ON applications.job_id = jobs.id
                WHERE jobs.recruiter_id = %s
                AND jobs.id = %s
                ORDER BY applications.applied_at DESC
                """,
                (session["user_id"], job_id)
            )

        else:
            cursor.execute(
                """
                SELECT
                    applications.id AS application_id,
                    applications.status,
                    applications.applied_at,
                    users.name AS candidate_name,
                    users.email AS candidate_email,
                    users.resume_path AS resume_path,
                    users.education AS candidate_education,
                    users.skills AS candidate_skills,
                    jobs.job_title,
                    jobs.company_name
                FROM applications
                JOIN users
                    ON applications.user_id = users.id
                JOIN jobs
                    ON applications.job_id = jobs.id
                WHERE jobs.recruiter_id = %s
                ORDER BY applications.applied_at DESC
                """,
                (session["user_id"],)
            )

        applicant_list = cursor.fetchall()

        return render_template(
            "recruiter_applicants.html",
            applicants=applicant_list
        )

    finally:
        cursor.close()
        connection.close()


# Recruiter Download Candidate Resume
@app.route("/recruiter-download-resume/<int:application_id>")
def recruiter_download_resume(application_id):

    if "user_id" not in session:
        flash("Please log in first.", "error")
        return redirect(url_for("login"))

    if session.get("user_role") != "recruiter":
        flash("Access denied. Recruiter account required.", "error")
        return redirect(url_for("dashboard"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT users.resume_path
            FROM applications
            JOIN users
                ON applications.user_id = users.id
            JOIN jobs
                ON applications.job_id = jobs.id
            WHERE applications.id = %s
              AND jobs.recruiter_id = %s
            """,
            (application_id, session["user_id"])
        )

        result = cursor.fetchone()

        if not result or not result["resume_path"]:
            flash("Candidate resume not found.", "error")
            return redirect(url_for("recruiter_applicants"))

        return send_from_directory(
            app.config["UPLOAD_FOLDER"],
            result["resume_path"],
            as_attachment=True
        )

    finally:
        cursor.close()
        connection.close()



# Schedule Interview
@app.route("/schedule-interview/<int:application_id>", methods=["GET", "POST"])
def schedule_interview(application_id):

    if "user_id" not in session:
        flash("Please log in first.", "error")
        return redirect(url_for("login"))

    if session.get("user_role") != "recruiter":
        flash("Access denied. Recruiter account required.", "error")
        return redirect(url_for("dashboard"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        # Check that the application belongs to this recruiter
        cursor.execute(
            """
            SELECT
                applications.id AS application_id,
                users.name AS candidate_name,
                users.email AS candidate_email,
                jobs.job_title,
                jobs.company_name
            FROM applications
            JOIN users ON applications.user_id = users.id
            JOIN jobs ON applications.job_id = jobs.id
            WHERE applications.id = %s
            AND jobs.recruiter_id = %s
            """,
            (application_id, session["user_id"])
        )

        application = cursor.fetchone()

        if not application:
            flash("Application not found.", "error")
            return redirect(url_for("recruiter_applicants"))

        if request.method == "POST":

            interview_date = request.form.get("interview_date", "").strip()
            interview_type = request.form.get("interview_type", "").strip()
            interview_link = request.form.get("interview_link", "").strip()
            notes = request.form.get("notes", "").strip()

            if not interview_date or interview_type not in ["Online", "Offline"]:
                flash("Please enter a valid date and interview type.", "error")
                return redirect(
                    url_for("schedule_interview", application_id=application_id)
                )

            cursor.execute(
                """
                INSERT INTO interviews (
                    application_id,
                    interview_date,
                    interview_type,
                    interview_link,
                    notes,
                    status
                )
                VALUES (%s, %s, %s, %s, %s, 'Scheduled')
                """,
                (
                    application_id,
                    interview_date,
                    interview_type,
                    interview_link,
                    notes
                )
            )

            connection.commit()

            # Send interview scheduling email
            try:
                message = MIMEMultipart()
                message["From"] = app.config["MAIL_USERNAME"]
                message["To"] = application["candidate_email"]
                message["Subject"] = f"Interview Scheduled - {application['job_title']}"

                body = f"""
            Dear {application['candidate_name']},

            Your interview has been scheduled successfully!

            Job Position: {application['job_title']}
            Company: {application['company_name']}
            Interview Date: {interview_date}
            Interview Type: {interview_type}

            Interview Link: {interview_link if interview_link else 'Not provided'}

            Additional Notes: {notes if notes else 'None'}

            Please be prepared for your interview.

            Regards,
            {application['company_name']} Recruitment Team
            CareerLaunch
            """

                message.attach(MIMEText(body, "plain"))

                with smtplib.SMTP(
                    app.config["MAIL_SERVER"],
                    app.config["MAIL_PORT"],
                    timeout=30
                ) as server:
                    server.ehlo()
                    server.starttls()
                    server.ehlo()
                    server.login(
                        app.config["MAIL_USERNAME"],
                        app.config["MAIL_PASSWORD"].replace(" ", "")
                    )
                    server.send_message(message)

                print("INTERVIEW SCHEDULE EMAIL SENT:", application["candidate_email"])

            except Exception as e:
                print("INTERVIEW EMAIL ERROR:", repr(e))
                flash("Interview scheduled, but notification email could not be sent.", "warning")

            flash("Interview scheduled successfully!", "success")
            return redirect(url_for("recruiter_applicants"))

        return render_template(
            "schedule_interview.html",
            application=application
        )

    except Exception as error:
        connection.rollback()
        print("Interview scheduling error:", error)
        flash("Unable to schedule interview. Please try again.", "error")
        return redirect(url_for("recruiter_applicants"))

    finally:
        cursor.close()
        connection.close()


# Update Application Status
@app.route("/update-application-status/<int:application_id>", methods=["POST"])
def update_application_status(application_id):

    if "user_id" not in session:
        flash("Please log in first.", "error")
        return redirect(url_for("login"))

    if session.get("user_role") != "recruiter":
        flash("Access denied. Recruiter account required.", "error")
        return redirect(url_for("dashboard"))

    new_status = request.form.get("status", "").strip()
    print("STATUS UPDATE FUNCTION CALLED:", new_status)

    allowed_statuses = [
        "Under Review",
        "Shortlisted",
        "Rejected",
        "Selected"
    ]

    if new_status not in allowed_statuses:
        flash("Invalid application status.", "error")
        return redirect(url_for("recruiter_applicants"))

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        # Check that this application belongs to a job posted by this recruiter
        cursor.execute(
            """
            SELECT
                applications.id,
                users.name,
                users.email,
                jobs.job_title,
                jobs.company_name
            FROM applications
            JOIN users ON applications.user_id = users.id
            JOIN jobs ON applications.job_id = jobs.id
            WHERE applications.id = %s
            AND jobs.recruiter_id = %s
            """,
            (application_id, session["user_id"])
        )

        application = cursor.fetchone()

        if not application:
            flash("Application not found.", "error")
            return redirect(url_for("recruiter_applicants"))

        # Update the application status
        cursor.execute(
            """
            UPDATE applications
            SET status = %s
            WHERE id = %s
            """,
            (new_status, application_id)
        )

        connection.commit()
        if new_status in ["Shortlisted", "Rejected", "Selected"]:
            try:
                send_application_notification(
                    application[2],
                    application[1],
                    application[3],
                    application[4],
                    new_status
                )
            except Exception as e:
                print("EMAIL ERROR:", repr(e))
                flash("Status updated, but notification email could not be sent.", "warning")

        flash("Application status updated successfully!", "success")

    except Exception as error:
        connection.rollback()
        print("Status update error:", error)
        flash("Unable to update application status.", "error")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("recruiter_applicants"))



# Edit Existing Job
@app.route("/edit-job/<int:job_id>", methods=["GET", "POST"])
def edit_job(job_id):
    if session.get("user_role") != "recruiter":
        return redirect(url_for("login"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM jobs WHERE id = %s AND recruiter_id = %s",
        (job_id, session["user_id"])
    )
    job = cursor.fetchone()

    if not job:
        cursor.close()
        connection.close()
        flash("Job not found.", "error")
        return redirect(url_for("recruiter_dashboard"))

    if request.method == "POST":
        job_title = request.form.get("job_title", "").strip()
        company_name = request.form.get("company_name", "").strip()
        location = request.form.get("location", "").strip()
        job_type = request.form.get("job_type", "").strip()
        salary = request.form.get("salary", "").strip()
        required_skills = request.form.get("required_skills", "").strip()
        job_description = request.form.get("job_description", "").strip()
        min_experience = request.form.get("min_experience", 0)
        max_experience = request.form.get("max_experience", 0)
        vacancies = request.form.get("vacancies", 1)
        education_requirement = request.form.get("education_requirement", "").strip()

        cursor.execute("""
            UPDATE jobs
            SET job_title=%s, company_name=%s, location=%s,
                job_type=%s, salary=%s, required_skills=%s,
                job_description=%s, min_experience=%s,
                max_experience=%s, vacancies=%s,
                education_requirement=%s
            WHERE id=%s AND recruiter_id=%s
        """, (
            job_title, company_name, location, job_type, salary,
            required_skills, job_description, min_experience,
            max_experience, vacancies, education_requirement,
            job_id, session["user_id"]
        ))

        connection.commit()
        cursor.close()
        connection.close()

        flash("Job updated successfully!", "success")
        return redirect(url_for("recruiter_dashboard"))

    cursor.close()
    connection.close()
    return render_template("edit_job.html", job=job)



# Delete Job
@app.route("/delete-job/<int:job_id>", methods=["POST"])
def delete_job(job_id):
    if "user_id" not in session:
        flash("Please log in first.", "error")
        return redirect(url_for("login"))

    if session.get("user_role") != "recruiter":
        flash("Access denied. Recruiter account required.", "error")
        return redirect(url_for("login"))

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        # Check whether candidates have applied
        cursor.execute(
            "SELECT COUNT(*) FROM applications WHERE job_id = %s",
            (job_id,)
        )
        application_count = cursor.fetchone()[0]

        if application_count > 0:
            flash(
                "This job has candidate applications and cannot be deleted. Please close the job instead.",
                "error"
            )
        else:
            cursor.execute(
                "DELETE FROM jobs WHERE id = %s AND recruiter_id = %s",
                (job_id, session["user_id"])
            )

            connection.commit()

            if cursor.rowcount > 0:
                flash("Job deleted successfully!", "success")
            else:
                flash("Job not found.", "error")

    except Exception as e:
        connection.rollback()
        flash("Unable to delete job. Please try again.", "error")
        print("Delete Job Error:", e)

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("recruiter_dashboard"))



# Add New Job
@app.route("/add-job", methods=["GET", "POST"])
def add_job():
    if session.get("user_role") != "recruiter":
        return redirect(url_for("login"))

    if request.method == "POST":
        job_title = request.form.get("job_title", "").strip()
        company_name = request.form.get("company_name", "").strip()
        location = request.form.get("location", "").strip()
        job_type = request.form.get("job_type", "").strip()
        salary = request.form.get("salary", "").strip()
        required_skills = request.form.get("required_skills", "").strip()
        job_description = request.form.get("job_description", "").strip()
        min_experience = request.form.get("min_experience", 0)
        max_experience = request.form.get("max_experience", 0)
        vacancies = request.form.get("vacancies", 1)
        education_requirement = request.form.get("education_requirement", "").strip()

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO jobs (
                recruiter_id, job_title, company_name, location,
                job_type, salary, required_skills, job_description,
                min_experience, max_experience, vacancies,
                education_requirement, status
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Active')
        """, (
            session["user_id"], job_title, company_name, location,
            job_type, salary, required_skills, job_description,
            min_experience, max_experience, vacancies,
            education_requirement
        ))

        connection.commit()
        cursor.close()
        connection.close()

        flash("Job posted successfully!", "success")
        return redirect(url_for("recruiter_dashboard"))

    return render_template("add_job.html")



# Candidate Dashboard
@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        flash("Please log in first.", "error")
        return redirect(url_for("login"))

    if session.get("user_role") == "recruiter":
        return redirect(url_for("recruiter_dashboard"))

    user_id = session["user_id"]

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        # Application Statistics
        cursor.execute("""
            SELECT
                COUNT(*) AS total_applications,
                COALESCE(SUM(status = 'Shortlisted'), 0) AS shortlisted,
                COALESCE(SUM(status = 'Rejected'), 0) AS rejected
            FROM applications
            WHERE user_id = %s
        """, (user_id,))

        application_stats = cursor.fetchone()

        # Interview Statistics
        cursor.execute("""
            SELECT
                COALESCE(SUM(interviews.status = 'Scheduled'), 0)
                    AS scheduled_interviews,
                COALESCE(SUM(interviews.status = 'Completed'), 0)
                    AS completed_interviews,
                COALESCE(SUM(interviews.status = 'Cancelled'), 0)
                    AS cancelled_interviews,
                COUNT(interviews.id) AS total_interviews
            FROM interviews
            JOIN applications
                ON interviews.application_id = applications.id
            WHERE applications.user_id = %s
        """, (user_id,))

        interview_stats = cursor.fetchone()

        # Recent Applications
        cursor.execute("""
            SELECT
                applications.id AS application_id,
                jobs.job_title,
                jobs.company_name,
                jobs.location,
                jobs.salary,
                applications.status,
                applications.applied_at
            FROM applications
            JOIN jobs ON applications.job_id = jobs.id
            WHERE applications.user_id = %s
            ORDER BY applications.applied_at DESC
            LIMIT 3
        """, (user_id,))

        recent_applications = cursor.fetchall()

        # Fetch Candidate Profile Information
        cursor.execute(
            """
            SELECT education, skills, resume_path, location, experience_years
            FROM users
            WHERE id = %s
            """,
            (user_id,)
        )

        candidate_profile = cursor.fetchone()

        candidate_skills = set()

        # Skills from candidate profile
        if candidate_profile and candidate_profile.get("skills"):
            candidate_skills.update(
                skill.strip().lower()
                for skill in candidate_profile["skills"].split(",")
                if skill.strip()
            )

        # Skills from uploaded resume
        if candidate_profile and candidate_profile.get("resume_path"):
            resume_path = os.path.join(
                app.config["UPLOAD_FOLDER"],
                candidate_profile["resume_path"]
            )

            if os.path.exists(resume_path):
                resume_skills = extract_resume_skills(resume_path)
                candidate_skills.update(resume_skills)

        # Get Active Jobs Not Already Applied For
        # Get Active Jobs Not Already Applied For
        cursor.execute("""
            SELECT *
            FROM jobs
            WHERE COALESCE(status, 'Active') = 'Active'
            AND required_skills IS NOT NULL
            AND TRIM(required_skills) <> ''
            AND NOT EXISTS (
                SELECT 1
                FROM applications
                WHERE applications.job_id = jobs.id
                AND applications.user_id = %s
            )
            ORDER BY created_at DESC
        """, (user_id,))

        available_jobs = cursor.fetchall()

        # Job Recommendations Based on Skills
        recommended_jobs = []

        learning_resources = {
            "javascript": "Learn JavaScript fundamentals",
            "react": "Learn React.js",
            "python": "Learn Python programming",
            "html": "Learn HTML basics",
            "css": "Learn CSS and responsive design",
            "sql": "Learn SQL and database basics",
            "flask": "Learn Flask web development",
            "django": "Learn Django framework",
            "bootstrap": "Learn Bootstrap",
            "node.js": "Learn Node.js"
        }

        
        for job in available_jobs:

            required_skills = {
                skill.strip().lower()
                for skill in (job.get("required_skills") or "").split(",")
                if skill.strip()
            }

            matching_skills = candidate_skills.intersection(
                required_skills
            )

            missing_skills = required_skills - candidate_skills

            # Experience Matching
            candidate_experience = float(
                candidate_profile.get("experience_years") or 0
            )

            min_experience = float(job.get("min_experience") or 0)
            max_experience = float(job.get("max_experience") or 0)

            job["experience_match"] = (
                candidate_experience >= min_experience
                and (
                    max_experience == 0
                    or candidate_experience <= max_experience
                )
            )

            # Location Matching
            candidate_location = (
                candidate_profile.get("location") or ""
            ).strip().lower()

            job_location = (
                job.get("location") or ""
            ).strip().lower()

            job["location_match"] = (
                not candidate_location
                or not job_location
                or "remote" in job_location
                or candidate_location in job_location
                or job_location in candidate_location
            )

            # Education Matching
            candidate_education = (
                candidate_profile.get("education") or ""
            ).strip().lower()

            job_education = (
                job.get("education_requirement") or ""
            ).strip().lower()

            if not job_education or job_education == "any education":
                job["education_match"] = True

            elif job_education in candidate_education:
                job["education_match"] = True

            elif "graduate" in job_education and any(
                degree in candidate_education
                for degree in ["b.tech", "b.e.", "bca", "bachelor", "graduate"]
            ):
                job["education_match"] = True

            else:
                job["education_match"] = False

            # Skill Match Details
            job["matching_skills"] = sorted(matching_skills)
            job["missing_skills"] = sorted(missing_skills)
            job["match_count"] = len(matching_skills)

            if required_skills:
                job["match_percentage"] = round(
                    len(matching_skills) / len(required_skills) * 100
                )
            else:
                job["match_percentage"] = 0

            # Learning Recommendations
            job["learning_recommendations"] = [
                learning_resources.get(
                    skill,
                    f"Learn {skill.title()} fundamentals"
                )
                for skill in sorted(missing_skills)
            ]

            # Final Recommendation Filter
            if (
                job["match_percentage"] > 0
                and job["education_match"]
                and job["experience_match"]
                and job["location_match"]
            ):
                recommended_jobs.append(job)

         # Sort jobs by highest skill match
        recommended_jobs.sort(
            key=lambda job: job["match_percentage"],
            reverse=True
        )

        # Display Top 3 Recommendations
        recommended_jobs = recommended_jobs[:3]

           

        # Display Top 3 Recommendations
        recommended_jobs = recommended_jobs[:3]


        # Sort jobs by highest skill match
        recommended_jobs.sort(
            key=lambda job: job["match_percentage"],
            reverse=True
        )

        # Display Top 3 Recommendations
        recommended_jobs = recommended_jobs[:3]

        return render_template(
            "dashboard.html",
            application_stats=application_stats,
            interview_stats=interview_stats,
            recent_applications=recent_applications,
            recommended_jobs=recommended_jobs
        )

    finally:
        cursor.close()
        connection.close()

# Logout
@app.route("/logout")
def logout():

    session.clear()
    flash("You have logged out successfully.", "success")
    return redirect(url_for("login"))


# Database Test
@app.route("/test-db")
def test_db():

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute("SHOW TABLES")
        tables = cursor.fetchall()

        return {
            "message": "Database connected successfully!",
            "tables": [table[0] for table in tables]
        }

    finally:
        cursor.close()
        connection.close()





# Apply for a Job
@app.route("/apply/<int:job_id>", methods=["POST"])
def apply_job(job_id):

    # Check login
    if "user_id" not in session:
        flash("Please log in before applying.", "error")
        return redirect(url_for("login"))

    # Only candidates can apply
    if session.get("user_role") != "candidate":
        flash("Only candidates can apply for jobs.", "error")
        return redirect(url_for("dashboard"))

    user_id = session["user_id"]

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        # Check whether the job exists and get its status
        cursor.execute(
            """
            SELECT id, status
            FROM jobs
            WHERE id = %s
            """,
            (job_id,)
        )

        job = cursor.fetchone()

        if not job:
            flash("Job not found.", "error")
            return redirect(url_for("jobs"))

        # Prevent applications to closed jobs
        job_status = (job["status"] or "Active").strip().lower()

        if job_status != "active":
            flash(
                "This job is closed. You cannot apply for it.",
                "error"
            )
            return redirect(url_for("jobs"))

        # Check whether the candidate already applied
        cursor.execute(
            """
            SELECT id
            FROM applications
            WHERE user_id = %s AND job_id = %s
            """,
            (user_id, job_id)
        )

        existing_application = cursor.fetchone()

        if existing_application:
            flash(
                "You have already applied for this job.",
                "error"
            )
            return redirect(url_for("jobs"))

        # Save the application
        cursor.execute(
            """
            INSERT INTO applications (user_id, job_id)
            VALUES (%s, %s)
            """,
            (user_id, job_id)
        )

        connection.commit()

        flash(
            "Your job application was submitted successfully!",
            "success"
        )

    except Exception as error:
        connection.rollback()
        print("Application error:", error)

        flash(
            "Unable to submit your application. Please try again.",
            "error"
        )

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("jobs"))


# Save Job
@app.route("/save-job/<int:job_id>")
def save_job(job_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") == "recruiter":
        flash("Recruiters cannot save jobs.", "error")
        return redirect(url_for("recruiter_dashboard"))

    user_id = session["user_id"]

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            INSERT IGNORE INTO saved_jobs (user_id, job_id)
            VALUES (%s, %s)
            """,
            (user_id, job_id)
        )

        connection.commit()
        flash("Job saved successfully!", "success")

    except Exception as error:
        connection.rollback()
        print("Save job error:", error)
        flash("Unable to save job.", "error")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("jobs"))


# My Saved Jobs
@app.route("/saved-jobs")
def saved_jobs():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "candidate":
        flash("Only candidates can access saved jobs.", "error")
        return redirect(url_for("recruiter_dashboard"))

    user_id = session["user_id"]

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                jobs.*,
                saved_jobs.saved_at
            FROM saved_jobs
            JOIN jobs ON saved_jobs.job_id = jobs.id
            WHERE saved_jobs.user_id = %s
            ORDER BY saved_jobs.saved_at DESC
            """,
            (user_id,)
        )

        saved_job_list = cursor.fetchall()

        return render_template(
            "saved_jobs.html",
            saved_jobs=saved_job_list
        )

    finally:
        cursor.close()
        connection.close()

        # Remove Saved Job
@app.route("/remove-saved-job/<int:job_id>", methods=["POST"])
def remove_saved_job(job_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("user_role") != "candidate":
        return redirect(url_for("recruiter_dashboard"))

    user_id = session["user_id"]

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            DELETE FROM saved_jobs
            WHERE user_id = %s AND job_id = %s
            """,
            (user_id, job_id)
        )

        connection.commit()
        flash("Saved job removed successfully!", "success")

    except Exception as error:
        connection.rollback()
        print("Remove saved job error:", error)
        flash("Unable to remove saved job.", "error")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("saved_jobs"))


# Recruiter Interview Management
@app.route("/recruiter-interviews")
def recruiter_interviews():

    if "user_id" not in session:
        flash("Please log in first.", "error")
        return redirect(url_for("login"))

    if session.get("user_role") != "recruiter":
        flash("Access denied. Recruiter account required.", "error")
        return redirect(url_for("dashboard"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                interviews.id AS interview_id,
                interviews.interview_date,
                interviews.interview_type,
                interviews.interview_link,
                interviews.notes,
                interviews.status,
                applications.id AS application_id,
                users.name AS candidate_name,
                users.email AS candidate_email,
                jobs.job_title,
                jobs.company_name
            FROM interviews
            JOIN applications
                ON interviews.application_id = applications.id
            JOIN users
                ON applications.user_id = users.id
            JOIN jobs
                ON applications.job_id = jobs.id
            WHERE jobs.recruiter_id = %s
            ORDER BY interviews.interview_date ASC
            """,
            (session["user_id"],)
        )

        interview_list = cursor.fetchall()

        return render_template(
            "recruiter_interviews.html",
            interviews=interview_list
        )

    finally:
        cursor.close()
        connection.close()


# Reschedule Interview
@app.route("/reschedule-interview/<int:interview_id>", methods=["GET", "POST"])
def reschedule_interview(interview_id):

    if "user_id" not in session:
        flash("Please log in first.", "error")
        return redirect(url_for("login"))

    if session.get("user_role") != "recruiter":
        flash("Access denied. Recruiter account required.", "error")
        return redirect(url_for("dashboard"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        # Verify that this interview belongs to the recruiter
        cursor.execute(
            """
            SELECT
                interviews.*,
                jobs.job_title,
                jobs.company_name,
                users.name AS candidate_name,
                users.email AS candidate_email
            FROM interviews
            JOIN applications
                ON interviews.application_id = applications.id
            JOIN jobs
                ON applications.job_id = jobs.id
            JOIN users
                ON applications.user_id = users.id
            WHERE interviews.id = %s
            AND jobs.recruiter_id = %s
            """,
            (interview_id, session["user_id"])
        )

        interview = cursor.fetchone()

        if not interview:
            flash("Interview not found.", "error")
            return redirect(url_for("recruiter_interviews"))

        if request.method == "POST":

            interview_date = request.form.get("interview_date", "").strip()
            interview_type = request.form.get("interview_type", "").strip()
            interview_link = request.form.get("interview_link", "").strip()
            notes = request.form.get("notes", "").strip()

            if not interview_date or interview_type not in ["Online", "Offline"]:
                flash("Please enter a valid date and interview type.", "error")
                return redirect(
                    url_for("reschedule_interview", interview_id=interview_id)
                )

            cursor.execute(
                """
                UPDATE interviews
                SET interview_date = %s,
                    interview_type = %s,
                    interview_link = %s,
                    notes = %s
                WHERE id = %s
                """,
                (
                    interview_date,
                    interview_type,
                    interview_link,
                    notes,
                    interview_id
                )
            )

            
            connection.commit()

            # Send interview rescheduling email
            try:
                message = MIMEMultipart()
                message["From"] = app.config["MAIL_USERNAME"]
                message["To"] = interview["candidate_email"]
                message["Subject"] = f"Interview Rescheduled - {interview['job_title']}"

                body = f"""
            Dear {interview['candidate_name']},

            Your interview has been rescheduled.

            Job Position: {interview['job_title']}
            Company: {interview['company_name']}
            New Interview Date: {interview_date}
            Interview Type: {interview_type}
            Interview Link: {interview_link if interview_link else 'Not provided'}
            Additional Notes: {notes if notes else 'None'}

            Please note the updated schedule.

            Regards,
            {interview['company_name']} Recruitment Team
            CareerLaunch
            """

                message.attach(MIMEText(body, "plain"))

                with smtplib.SMTP(
                    app.config["MAIL_SERVER"],
                    app.config["MAIL_PORT"],
                    timeout=30
                ) as server:
                    server.ehlo()
                    server.starttls()
                    server.ehlo()
                    server.login(
                        app.config["MAIL_USERNAME"],
                        app.config["MAIL_PASSWORD"].replace(" ", "")
                    )
                    server.send_message(message)

                print("INTERVIEW RESCHEDULE EMAIL SENT:", interview["candidate_email"])

            except Exception as e:
                print("RESCHEDULE EMAIL ERROR:", repr(e))
                flash("Interview rescheduled, but notification email could not be sent.", "warning")

            flash("Interview rescheduled successfully!", "success")
            return redirect(url_for("recruiter_interviews"))


        return render_template(
            "reschedule_interview.html",
            interview=interview
        )

    except Exception as error:
        connection.rollback()
        print("Reschedule interview error:", error)
        flash("Unable to reschedule interview.", "error")
        return redirect(url_for("recruiter_interviews"))

    finally:
        cursor.close()
        connection.close()


# Cancel Interview
@app.route("/cancel-interview/<int:interview_id>", methods=["POST"])
def cancel_interview(interview_id):

    if "user_id" not in session:
        flash("Please log in first.", "error")
        return redirect(url_for("login"))

    if session.get("user_role") != "recruiter":
        flash("Access denied. Recruiter account required.", "error")
        return redirect(url_for("dashboard"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT interviews.id
            FROM interviews
            JOIN applications
                ON interviews.application_id = applications.id
            JOIN jobs
                ON applications.job_id = jobs.id
            WHERE interviews.id = %s
            AND jobs.recruiter_id = %s
            AND interviews.status = 'Scheduled'
            """,
            (interview_id, session["user_id"])
        )

        interview = cursor.fetchone()

        if not interview:
            flash("Scheduled interview not found.", "error")
            return redirect(url_for("recruiter_interviews"))

        cursor.execute(
            """
            UPDATE interviews
            SET status = 'Cancelled'
            WHERE id = %s
            """,
            (interview_id,)
        )

        connection.commit()

        flash("Interview cancelled successfully!", "success")

    except Exception as error:
        connection.rollback()
        print("Cancel interview error:", error)
        flash("Unable to cancel interview.", "error")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("recruiter_interviews"))


# Mark Interview as Completed
@app.route("/complete-interview/<int:interview_id>", methods=["POST"])
def complete_interview(interview_id):

    if "user_id" not in session:
        flash("Please log in first.", "error")
        return redirect(url_for("login"))

    if session.get("user_role") != "recruiter":
        flash("Access denied. Recruiter account required.", "error")
        return redirect(url_for("dashboard"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        # Verify that this interview belongs to the recruiter
        cursor.execute(
            """
            SELECT interviews.id
            FROM interviews
            JOIN applications
                ON interviews.application_id = applications.id
            JOIN jobs
                ON applications.job_id = jobs.id
            WHERE interviews.id = %s
            AND jobs.recruiter_id = %s
            AND interviews.status = 'Scheduled'
            """,
            (interview_id, session["user_id"])
        )

        interview = cursor.fetchone()

        if not interview:
            flash("Scheduled interview not found.", "error")
            return redirect(url_for("recruiter_interviews"))

        cursor.execute(
            """
            UPDATE interviews
            SET status = 'Completed'
            WHERE id = %s
            """,
            (interview_id,)
        )

        connection.commit()

        flash("Interview marked as completed successfully!", "success")

    except Exception as error:
        connection.rollback()
        print("Complete interview error:", error)
        flash("Unable to update interview status.", "error")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("recruiter_interviews"))



# Candidate Profile Management
@app.route("/profile", methods=["GET", "POST"])
def profile():

    if "user_id" not in session:
        flash("Please log in first.", "error")
        return redirect(url_for("login"))

    if session.get("user_role") != "candidate":
        flash("Only candidates can access this page.", "error")
        return redirect(url_for("dashboard"))

    user_id = session["user_id"]

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:

        if request.method == "POST":

            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip()
            phone = request.form.get("phone", "").strip()
            education = request.form.get("education", "").strip()
            skills = request.form.get("skills", "").strip()
            location = request.form.get("location", "").strip()

            try:
                experience_years = float(
                    request.form.get("experience_years", 0)
                )
            except ValueError:
                flash("Please enter valid experience years.", "error")
                return redirect(url_for("profile"))

            resume = request.files.get("resume")

            if not name or not email:
                flash("Name and email are required.", "error")
                return redirect(url_for("profile"))

            # Check whether email is already used by another user
            cursor.execute(
                "SELECT id FROM users WHERE email = %s AND id != %s",
                (email, user_id)
            )

            if cursor.fetchone():
                flash("This email is already registered.", "error")
                return redirect(url_for("profile"))

            # Get existing profile information
            cursor.execute(
                """
                SELECT name, email, phone, education, skills,
       location, experience_years, resume_path
                FROM users
                WHERE id = %s
                """,
                (user_id,)
            )

            current_user = cursor.fetchone()

            if not current_user:
                flash("User profile not found.", "error")
                return redirect(url_for("profile"))

            # Check whether profile details have changed
            profile_changed = (
    name != (current_user["name"] or "") or
    email != (current_user["email"] or "") or
    phone != (current_user["phone"] or "") or
    education != (current_user["education"] or "") or
    skills != (current_user["skills"] or "") or
    location != (current_user["location"] or "") or
    experience_years != float(current_user["experience_years"] or 0)
)

            # Check whether a new resume is uploaded
            resume_uploaded = resume and resume.filename

            # If nothing has changed
            if not profile_changed and not resume_uploaded:
                flash("No changes detected.", "info")
                return redirect(url_for("profile"))

            # Resume Upload
            if resume_uploaded:

                safe_filename = secure_filename(resume.filename)

                if not safe_filename.lower().endswith(".pdf"):
                    flash("Only PDF resumes are allowed.", "error")
                    return redirect(url_for("profile"))

                file_signature = resume.stream.read(5)
                resume.stream.seek(0)

                if file_signature != b"%PDF-":
                    flash("Invalid PDF file. Please upload a valid PDF.", "error")
                    return redirect(url_for("profile"))

                resume_filename = f"candidate_{user_id}.pdf"

                resume.save(
                    os.path.join(
                        app.config["UPLOAD_FOLDER"],
                        resume_filename
                    )
                )

                cursor.execute(
                    """
                    UPDATE users
                    SET name = %s,
                        email = %s,
                        phone = %s,
                        education = %s,
                        skills = %s,
                        location = %s,
                        experience_years = %s,
                        resume_path = %s
                    WHERE id = %s
                    """,
                    (
                        name,
                        email,
                        phone,
                        education,
                        skills,
                        location,
                        experience_years,
                        resume_filename,
                        user_id
                    )
                )

            else:

                # Update profile without changing existing resume
                cursor.execute(
                    """
                    UPDATE users
                    SET name = %s,
                        email = %s,
                        phone = %s,
                        education = %s,
                        skills = %s,
                        location = %s,
                        experience_years = %s,
                        resume_path = %s
                    WHERE id = %s
                    """,
                    (
                        name,
                        email,
                        phone,
                        education,
                        skills,
                        location,
                        experience_years,
                        current_user["resume_path"],
                        user_id
                    )
                )

            connection.commit()

            session["user_name"] = name

            if resume_uploaded:
                flash(
                    "Profile updated successfully!",
                    "success"
                )
            else:
                flash("Profile updated successfully!", "success")

            return redirect(url_for("profile"))

        # Display candidate profile
        cursor.execute(
            """
            SELECT id, name, email, phone, education, skills,
       location, experience_years, resume_path
            FROM users
            WHERE id = %s
            """,
            (user_id,)
        )

        user = cursor.fetchone()

        return render_template("profile.html", user=user)

    finally:
        cursor.close()
        connection.close()


# Download Candidate Resume
@app.route("/download-resume/<filename>")
def download_resume(filename):

    if "user_id" not in session:
        flash("Please log in first.", "error")
        return redirect(url_for("login"))

    if session.get("user_role") != "candidate":
        flash("Only candidates can access this page.", "error")
        return redirect(url_for("dashboard"))

    user_id = session["user_id"]

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT resume_path FROM users WHERE id = %s",
            (user_id,)
        )

        user = cursor.fetchone()

        if not user or user["resume_path"] != filename:
            flash("Resume not found.", "error")
            return redirect(url_for("profile"))

        return send_from_directory(
            app.config["UPLOAD_FOLDER"],
            filename
        )

    finally:
        cursor.close()
        connection.close()


# Run Flask Application
print("REGISTERED ROUTES:", app.url_map)
if __name__ == "__main__":
    app.run(debug=True)
