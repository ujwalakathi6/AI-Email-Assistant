
import os
import re
import smtplib
import sqlite3
import hashlib
import secrets
import hmac

from datetime import date, datetime, timedelta
from email.mime.text import MIMEText

import streamlit as st
from openai import OpenAI

from database import (
    create_table,
    save_email,
    get_emails,
    create_user,
    get_user_by_username,
    get_user_by_email,
    update_password,
    set_reset_code,
    get_reset_code,
    delete_reset_code,
)


# ==========================================================
# CONFIGURATION
# ==========================================================

st.set_page_config(
    page_title="AI Email Assistant",
    page_icon="📧",
    layout="wide"
)

create_table()

MODEL = "openai/gpt-oss-20b"
GROQ_BASE_URL = "https://api.groq.com/openai/v1"


# ==========================================================
# SESSION STATE
# ==========================================================

defaults = {
    "logged_in": False,
    "logged_in_user": "",
    "generated_email": "",
    "quality_review": "",
    "improved_email": "",
    "reset_email": "",
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# ==========================================================
# PASSWORD AND VALIDATION FUNCTIONS
# ==========================================================

def hash_password(password, salt=None):
    if salt is None:
        salt = secrets.token_hex(16)

    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        200000
    ).hex()

    return f"{salt}${digest}"


def verify_password(password, stored_hash):
    try:
        salt, _ = stored_hash.split("$", 1)
        entered_hash = hash_password(password, salt)
        return hmac.compare_digest(entered_hash, stored_hash)
    except (ValueError, TypeError):
        return False


def valid_email(email):
    return bool(
        re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)
    )


# ==========================================================
# PASSWORD RESET EMAIL
# ==========================================================

def send_reset_code(email_address, code):
    sender_email = os.getenv("SENDER_EMAIL")
    app_password = os.getenv("GMAIL_APP_PASSWORD")

    if not sender_email or not app_password:
        raise ValueError(
            "SENDER_EMAIL or GMAIL_APP_PASSWORD is missing."
        )

    message = MIMEText(
        f"""
Hello,

Your password reset code is:

{code}

This code expires in 10 minutes.

If you did not request a password reset, ignore this email.

Regards,
AI Email Assistant
        """,
        "plain",
        "utf-8"
    )

    message["Subject"] = "AI Email Assistant - Password Reset"
    message["From"] = sender_email
    message["To"] = email_address

    with smtplib.SMTP_SSL(
        "smtp.gmail.com", 465, timeout=30
    ) as server:
        server.login(sender_email, app_password)
        server.sendmail(
            sender_email,
            [email_address],
            message.as_string()
        )


# ==========================================================
# LOGIN AND REGISTRATION PAGE
# ==========================================================

def show_login_page():

    st.title("📧 AI Email Assistant")
    st.caption("Your smart assistant for professional emails")
    st.divider()

    _, center, _ = st.columns([1, 1.2, 1])

    with center:

        login_tab, signup_tab, forgot_tab = st.tabs(
            ["Login", "Create Account", "Forgot Password"]
        )

        # --------------------------------------------------
        # LOGIN
        # --------------------------------------------------

        with login_tab:

            st.subheader("Welcome Back")
            st.write("Login using your username or registered email.")

            with st.form("login_form"):

                login_identifier = st.text_input(
                    "Username or Email",
                    placeholder="Enter your username or email"
                )

                password = st.text_input(
                    "Password",
                    type="password"
                )

                login_clicked = st.form_submit_button(
                    "Login",
                    type="primary",
                    use_container_width=True
                )

            if login_clicked:

                login_value = login_identifier.strip()

                if not login_value or not password:
                    st.warning("Please enter your username/email and password.")

                else:

                    account = get_user_by_username(login_value)

                    if account is None:
                        account = get_user_by_email(login_value.lower())

                    if account and verify_password(password, account[2]):

                        st.session_state.logged_in = True
                        st.session_state.logged_in_user = account[0]

                        st.success("Login successful!")
                        st.rerun()

                    else:
                        st.error("Invalid username/email or password.")

        # --------------------------------------------------
        # CREATE ACCOUNT
        # --------------------------------------------------

        with signup_tab:

            st.subheader("Create a New Account")
            st.write("Register to use the AI Email Assistant.")

            with st.form("signup_form"):

                new_username = st.text_input(
                    "Username",
                    placeholder="Choose a username"
                )

                new_email = st.text_input(
                    "Email Address",
                    placeholder="Enter your email"
                )

                new_password = st.text_input(
                    "Password",
                    type="password"
                )

                confirm_password = st.text_input(
                    "Confirm Password",
                    type="password"
                )

                signup_clicked = st.form_submit_button(
                    "Create Account",
                    type="primary",
                    use_container_width=True
                )

            if signup_clicked:

                username = new_username.strip()
                email = new_email.strip().lower()

                if not username or not email:
                    st.warning("Please enter your username and email.")

                elif not valid_email(email):
                    st.warning("Please enter a valid email address.")

                elif len(new_password) < 8:
                    st.warning("Password must contain at least 8 characters.")

                elif new_password != confirm_password:
                    st.warning("Passwords do not match.")

                else:
                    try:
                        create_user(
                            username,
                            email,
                            hash_password(new_password)
                        )

                        st.success(
                            "Account created successfully! Please login."
                        )

                    except sqlite3.IntegrityError:
                        st.error("Username or email already exists.")

                    except Exception as error:
                        st.error(f"Account creation failed: {error}")

        # --------------------------------------------------
        # FORGOT PASSWORD
        # --------------------------------------------------

        with forgot_tab:

            st.subheader("Forgot Password")

            st.write(
                "Enter your registered email to receive a password reset code."
            )

            with st.form("send_reset_code_form"):

                reset_email = st.text_input(
                    "Registered Email Address",
                    placeholder="Enter your registered email"
                )

                send_code_clicked = st.form_submit_button(
                    "Send Reset Code",
                    use_container_width=True
                )

            if send_code_clicked:

                email = reset_email.strip().lower()

                if not email:
                    st.warning("Please enter your email address.")

                elif not valid_email(email):
                    st.warning("Please enter a valid email address.")

                else:

                    account = get_user_by_email(email)

                    if not account:
                        st.error("No account found with this email.")

                    else:

                        code = f"{secrets.randbelow(1000000):06d}"

                        expiry = (
                            datetime.utcnow() + timedelta(minutes=10)
                        ).isoformat()

                        try:

                            send_reset_code(email, code)

                            set_reset_code(
                                email,
                                hash_password(code),
                                expiry
                            )

                            st.session_state.reset_email = email

                            st.success(
                                "Reset code sent successfully. Please check your email."
                            )

                        except Exception as error:
                            st.error(f"Could not send reset code: {error}")

            st.divider()
            st.subheader("Reset Your Password")

            with st.form("reset_password_form"):

                registered_email = st.text_input(
                    "Registered Email",
                    value=st.session_state.reset_email
                )

                verification_code = st.text_input(
                    "6-Digit Verification Code",
                    max_chars=6
                )

                new_password = st.text_input(
                    "New Password",
                    type="password"
                )

                confirm_new_password = st.text_input(
                    "Confirm New Password",
                    type="password"
                )

                reset_clicked = st.form_submit_button(
                    "Reset Password",
                    type="primary",
                    use_container_width=True
                )

            if reset_clicked:

                email = registered_email.strip().lower()

                reset_record = get_reset_code(email)

                if not reset_record:
                    st.error("Please request a reset code first.")

                else:

                    code_hash, expiry = reset_record
                    expiry_time = datetime.fromisoformat(expiry)

                    if datetime.utcnow() > expiry_time:

                        delete_reset_code(email)

                        st.error(
                            "Verification code expired. Please request a new code."
                        )

                    elif not re.fullmatch(r"\d{6}", verification_code):
                        st.error("Enter a valid 6-digit verification code.")

                    elif not verify_password(verification_code, code_hash):
                        st.error("Incorrect verification code.")

                    elif len(new_password) < 8:
                        st.warning("Password must contain at least 8 characters.")

                    elif new_password != confirm_new_password:
                        st.warning("Passwords do not match.")

                    else:

                        update_password(
                            email,
                            hash_password(new_password)
                        )

                        delete_reset_code(email)

                        st.success(
                            "Password changed successfully! You can now login."
                        )


# ==========================================================
# AUTHENTICATION GATE
# ==========================================================

if not st.session_state.logged_in:
    show_login_page()
    st.stop()


# ==========================================================
# GROQ AI CLIENT
# ==========================================================

def get_groq_client():

    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise ValueError(
            "GROQ_API_KEY is missing from your environment variables."
        )

    return OpenAI(
        api_key=api_key,
        base_url=GROQ_BASE_URL
    )


def ask_ai(prompt):

    client = get_groq_client()

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a professional email-writing assistant. "
                    "Follow instructions carefully. Never invent "
                    "personal details, dates, or facts."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.4
    )

    return response.choices[0].message.content.strip()


# ==========================================================
# HELPER FUNCTIONS
# ==========================================================

def is_leave_request(purpose):
    return bool(
        re.search(
            r"\b(leave|time off|absence|vacation)\b",
            purpose,
            re.IGNORECASE
        )
    )


def extract_subject_and_body(email_content):

    lines = email_content.strip().splitlines()
    subject = "No Subject"
    body_lines = lines

    for index, line in enumerate(lines):

        if line.strip().lower().startswith("subject:"):
            subject = line.split(":", 1)[1].strip()
            body_lines = lines[index + 1:]
            break

    body = "\n".join(body_lines).strip()
    body = body.replace("**", "")

    return subject, body


def find_placeholders(email_content):

    matches = re.findall(
        r"\[[^\]]+\]",
        email_content
    )

    return list(dict.fromkeys(matches))


# ==========================================================
# GENERATE EMAIL
# ==========================================================

def generate_email(
    purpose,
    tone,
    recipient_name,
    sender_name,
    start_date=None,
    end_date=None
):

    if is_leave_request(purpose):

        if not start_date or not end_date:
            raise ValueError(
                "Please select both leave start and end dates."
            )

        formatted_start_date = start_date.strftime("%d %B %Y")
        formatted_end_date = end_date.strftime("%d %B %Y")

        placeholder_rule = f"""
This is a leave request.

Start date: {formatted_start_date}
End date: {formatted_end_date}

Include both dates clearly.
Do not change the dates.
Do not leave [Start Date] or [End Date] placeholders in the final email.
"""

    else:

        placeholder_rule = """
This is not a leave request.
Do not use [Start Date] or [End Date].
Avoid unnecessary placeholders.
"""

    prompt = f"""
Write a professional email using these details.

Purpose: {purpose}
Tone: {tone}
Recipient name: {recipient_name.strip() or "Not provided"}
Sender name: {sender_name.strip()}

Rules:

1. Generate an appropriate subject.
2. Match the email body to the purpose.
3. Do not invent facts or dates.
4. Do not add unnecessary placeholders.
5. Use a suitable greeting.
6. End the email exactly with:

Sincerely,

{sender_name.strip()}

7. Do not add a placeholder after Sincerely.
8. Return only the email.

{placeholder_rule}

Format:

Subject: Appropriate subject

Dear Recipient,

Email body

Sincerely,

{sender_name.strip()}
"""

    return ask_ai(prompt)


# ==========================================================
# QUALITY CHECK
# ==========================================================

def check_email_quality(email_content):

    prompt = f"""
Review this email for:

- Grammar and spelling
- Clarity and professionalism
- Tone
- Missing essential information
- Subject and body consistency
- Unsupported claims
- Unnecessary placeholders

[Start Date] and [End Date] are permitted for leave requests
when the dates have not been provided.

Do not recommend unnecessary name, position, or contact-information placeholders.

Email:

{email_content}

Return a concise report with:

1. Overall assessment
2. Issues found
3. Suggested improvements
"""

    return ask_ai(prompt)


# ==========================================================
# IMPROVE EMAIL
# ==========================================================

def improve_email_from_review(email_content, review, sender_name):

    prompt = f"""
Improve this email using the review report.

Original email:

{email_content}

Review report:

{review}

Rules:

- Improve grammar, clarity, and professionalism.
- Do not invent facts or dates.
- Keep date placeholders only when needed.
- Do not add unnecessary placeholders.
- Preserve the subject.
- End exactly with:

Sincerely,

{sender_name.strip()}

Return only the improved email, including its subject.
"""

    return ask_ai(prompt)


# ==========================================================
# SEND EMAIL
# ==========================================================

def send_email(recipient_email, email_content):

    sender_email = os.getenv("SENDER_EMAIL")
    app_password = os.getenv("GMAIL_APP_PASSWORD")

    if not sender_email or not app_password:
        raise ValueError(
            "SENDER_EMAIL or GMAIL_APP_PASSWORD is missing."
        )

    subject, body = extract_subject_and_body(email_content)

    if not body:
        raise ValueError("The email body is empty.")

    message = MIMEText(body, "plain", "utf-8")
    message["Subject"] = subject
    message["From"] = sender_email
    message["To"] = recipient_email

    with smtplib.SMTP_SSL(
        "smtp.gmail.com", 465, timeout=30
    ) as server:

        server.login(sender_email, app_password)

        server.sendmail(
            sender_email,
            [recipient_email],
            message.as_string()
        )

    return subject, body


# ==========================================================
# SIDEBAR
# ==========================================================

with st.sidebar:

    st.title("📧 AI Email Assistant")

    st.write(
        f"Logged in as: **{st.session_state.logged_in_user}**"
    )

    st.divider()

    page = st.radio(
        "Navigation",
        [
            "Dashboard",
            "Compose Email",
            "Email History"
        ]
    )

    st.divider()

    if st.button("Logout", use_container_width=True):

        st.session_state.logged_in = False
        st.session_state.logged_in_user = ""

        st.session_state.generated_email = ""
        st.session_state.quality_review = ""
        st.session_state.improved_email = ""

        st.rerun()


# ==========================================================
# DASHBOARD
# ==========================================================

if page == "Dashboard":

    st.title("Dashboard")

    st.write("Welcome to your AI Email Assistant.")

    try:

        emails = get_emails(
            st.session_state.logged_in_user
        )

    except sqlite3.Error as error:

        st.error(f"Could not load email statistics: {error}")
        emails = []

    total_emails = len(emails)

    sent_emails = sum(
        1 for email in emails if email[4] == "Sent"
    )

    failed_emails = sum(
        1 for email in emails if email[4] == "Failed"
    )

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Emails", total_emails)
    col2.metric("Emails Sent", sent_emails)
    col3.metric("Failed Emails", failed_emails)

    st.divider()
    st.subheader("Recent Emails")

    if emails:

        for email in emails[:5]:

            (
                email_id,
                recipient,
                subject,
                body,
                status,
                created_at
            ) = email

            with st.expander(
                f"{subject or 'No Subject'} - {status}"
            ):

                st.write(f"**Recipient:** {recipient}")
                st.write(f"**Date:** {created_at}")
                st.write(body)

    else:

        st.info("No email history available yet.")


# ==========================================================
# COMPOSE EMAIL
# ==========================================================

elif page == "Compose Email":

    st.title("Compose Email")

    st.write(
        "Generate, review, improve, and send professional emails."
    )

    purpose = st.text_area(
        "Purpose of the email",
        placeholder="Explain the purpose of your email...",
        key="purpose_input"
    )

    col1, col2 = st.columns(2)

    with col1:

        tone = st.selectbox(
            "Select Email Tone",
            ["Professional", "Formal", "Friendly"]
        )

        recipient_name = st.text_input(
            "Recipient Name",
            placeholder="Enter recipient name"
        )

    with col2:

        recipient_email = st.text_input(
            "Recipient Email Address",
            placeholder="example@gmail.com"
        )

        sender_name = st.text_input(
            "Your Name",
            placeholder="Enter your name"
        )

    # ------------------------------------------------------
    # LEAVE DATE SELECTION
    # ------------------------------------------------------

    selected_start_date = None
    selected_end_date = None

    if is_leave_request(purpose):

        st.subheader("Select Leave Dates")

        today = date.today()

        date_col1, date_col2 = st.columns(2)

        with date_col1:

            selected_start_date = st.date_input(
                "Start Date",
                value=today,
                key="leave_start_date"
            )

        with date_col2:

            selected_end_date = st.date_input(
                "End Date",
                value=max(today, selected_start_date),
                min_value=selected_start_date,
                key="leave_end_date"
            )

    # ------------------------------------------------------
    # GENERATE EMAIL
    # ------------------------------------------------------

    if st.button(
        "Generate Email",
        type="primary",
        use_container_width=True
    ):

        if not purpose.strip():

            st.warning("Please enter the purpose of your email.")

        elif not sender_name.strip():

            st.warning("Please enter your name.")

        elif is_leave_request(purpose) and (
            selected_end_date < selected_start_date
        ):

            st.warning(
                "The end date cannot be earlier than the start date."
            )

        else:

            with st.spinner("Generating your email..."):

                try:

                    generated = generate_email(
                        purpose,
                        tone,
                        recipient_name,
                        sender_name,
                        selected_start_date,
                        selected_end_date
                    )

                    st.session_state.generated_email = generated
                    st.session_state.quality_review = ""
                    st.session_state.improved_email = ""

                    st.success("Email generated successfully!")

                except Exception as error:

                    st.error(f"Email generation failed: {error}")

    # ------------------------------------------------------
    # DISPLAY GENERATED EMAIL
    # ------------------------------------------------------

    if st.session_state.generated_email:

        st.divider()
        st.subheader("Generated Email")

        generated_email = st.text_area(
            "Edit your email",
            value=st.session_state.generated_email,
            height=300,
            key="generated_email_editor"
        )

        st.session_state.generated_email = generated_email

        col1, col2 = st.columns(2)

        # --------------------------------------------------
        # QUALITY CHECK
        # --------------------------------------------------

        with col1:

            if st.button(
                "Check Email Quality",
                use_container_width=True
            ):

                with st.spinner("Checking email quality..."):

                    try:

                        st.session_state.quality_review = (
                            check_email_quality(generated_email)
                        )

                        st.success("Quality check completed.")

                    except Exception as error:

                        st.error(f"Quality check failed: {error}")

        # --------------------------------------------------
        # IMPROVE EMAIL
        # --------------------------------------------------

        with col2:

            if st.button(
                "Improve Email",
                use_container_width=True
            ):

                review = (
                    st.session_state.quality_review
                    or
                    "Improve grammar, clarity, professionalism, "
                    "and subject-body consistency."
                )

                with st.spinner("Improving your email..."):

                    try:

                        st.session_state.improved_email = (
                            improve_email_from_review(
                                generated_email,
                                review,
                                sender_name
                            )
                        )

                        st.success("Email improved successfully.")

                    except Exception as error:

                        st.error(f"Email improvement failed: {error}")

        # --------------------------------------------------
        # QUALITY REVIEW RESULT
        # --------------------------------------------------

        if st.session_state.quality_review:

            st.subheader("Quality Check Report")

            st.markdown(
                st.session_state.quality_review
            )

        # --------------------------------------------------
        # IMPROVED EMAIL RESULT
        # --------------------------------------------------

        if st.session_state.improved_email:

            st.subheader("Improved Email")

            final_email = st.text_area(
                "Edit the final email",
                value=st.session_state.improved_email,
                height=300,
                key="improved_email_editor"
            )

            st.session_state.improved_email = final_email

        else:

            final_email = generated_email

        # --------------------------------------------------
        # SEND EMAIL
        # --------------------------------------------------

        st.divider()
        st.subheader("Send Email")

        if st.button(
            "Send Email",
            type="primary",
            use_container_width=True
        ):

            if not recipient_email.strip():

                st.warning("Enter the recipient's email address.")

            elif not valid_email(recipient_email.strip()):

                st.warning("Enter a valid recipient email address.")

            elif not final_email.strip():

                st.warning("Email content cannot be empty.")

            else:

                # Replace leave date placeholders.

                if (
                    is_leave_request(purpose)
                    and selected_start_date
                    and selected_end_date
                ):

                    final_email = re.sub(
                        r"\[Start Date\]",
                        selected_start_date.strftime("%d %B %Y"),
                        final_email,
                        flags=re.IGNORECASE
                    )

                    final_email = re.sub(
                        r"\[End Date\]",
                        selected_end_date.strftime("%d %B %Y"),
                        final_email,
                        flags=re.IGNORECASE
                    )

                placeholders = find_placeholders(final_email)

                allowed_dates = {
                    "[start date]",
                    "[end date]"
                }

                other_placeholders = [
                    item for item in placeholders
                    if item.strip().lower() not in allowed_dates
                ]

                remaining_dates = [
                    item for item in placeholders
                    if item.strip().lower() in allowed_dates
                ]

                if other_placeholders:

                    st.warning(
                        "Remove these unfinished placeholders before sending:"
                    )

                    for item in other_placeholders:
                        st.write(f"- {item}")

                elif remaining_dates:

                    st.warning(
                        "Replace [Start Date] and [End Date] with actual dates before sending."
                    )

                elif not re.search(
                    r"Sincerely,\s*" + re.escape(sender_name.strip()) + r"\s*$",
                    final_email,
                    re.IGNORECASE
                ):

                    st.warning(
                        "The email must end with 'Sincerely,' followed by your name."
                    )

                else:

                    try:

                        with st.spinner("Sending email..."):

                            subject, body = send_email(
                                recipient_email.strip(),
                                final_email
                            )

                        try:

                            save_email(
                                recipient_email.strip(),
                                subject,
                                body,
                                "Sent",
                                st.session_state.logged_in_user
                            )

                            st.success(
                                "Email sent and saved to history!"
                            )

                        except sqlite3.Error:

                            st.warning(
                                "The email was sent, but the history could not be saved. "
                                "Check your Sent folder before retrying."
                            )

                    except Exception as error:

                        st.error(f"Email sending failed: {error}")


# ==========================================================
# EMAIL HISTORY
# ==========================================================

elif page == "Email History":

    st.title("Email History")

    st.write(
        "Search and view your previously sent emails."
    )

    search_term = st.text_input(
        "Search by recipient or subject",
        placeholder="Enter recipient email or subject"
    )

    try:

        emails = get_emails(
            st.session_state.logged_in_user
        )

        if search_term.strip():

            term = search_term.strip().lower()

            emails = [
                email for email in emails
                if term in str(email[1]).lower()
                or term in str(email[2]).lower()
            ]

        if not emails:

            st.info("No matching emails found.")

        else:

            st.caption(f"{len(emails)} email(s) found.")

            for email in emails:

                (
                    email_id,
                    recipient,
                    subject,
                    body,
                    status,
                    created_at
                ) = email

                with st.expander(
                    f"{subject or 'No Subject'} - {recipient}"
                ):

                    st.write(f"**Email ID:** {email_id}")
                    st.write(f"**Recipient:** {recipient}")
                    st.write(f"**Status:** {status}")
                    st.write(f"**Date:** {created_at}")

                    st.write("**Email body:**")
                    st.text(body or "")

    except sqlite3.Error as error:

        st.error(f"Could not load email history: {error}")
