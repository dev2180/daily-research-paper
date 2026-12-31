import os
import datetime
import smtplib
import time
import uuid
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import requests
from jinja2 import Environment, FileSystemLoader, select_autoescape


def _plain_radar(digest_data: dict) -> str:
    lines = []
    for group in digest_data.get("radar") or []:
        if group["items"]:
            lines += ["", group["topic"].upper()]
            lines += [f"- {x['title']} ({x['note']})\n  {x['why']}\n  {x['url']}" for x in group["items"]]
    return "\n".join(["", "YOUR RADAR"] + lines + [""]) if lines else ""


def _render_email(digest_data: dict, web_url: str, stamp: str = "") -> str:
    env = Environment(
        loader=FileSystemLoader("templates"),
        autoescape=select_autoescape(["html"]),
    )
    template = env.get_template("email_teaser.html")
    return template.render(data=digest_data, web_url=web_url, stamp=stamp)


RESEND_URL = "https://api.resend.com/emails"
RESEND_FROM = "digest@devayana.dev"  # verified domain in Resend


class ResendRejected(RuntimeError):
    """Resend definitely did not take the message, so another route is safe."""


def send_resend(api_key, recipients, subject, html_body, text_body, sender_name):
    """Send through Resend. Its key survives a Google password change."""
    body = {"from": f"{sender_name} <{os.getenv('RESEND_FROM') or RESEND_FROM}>", "to": recipients,
            "subject": subject, "html": html_body, "text": text_body}
    # Same key on every retry, so a lost reply cannot turn into two emails.
    headers = {"Authorization": f"Bearer {api_key.strip()}", "Idempotency-Key": f"digest-{uuid.uuid4()}"}
    problem = None
    for attempt in range(3):
        if attempt:
            time.sleep(5 * attempt)
        try:
            r = requests.post(RESEND_URL, headers=headers, json=body, timeout=30)
        except requests.RequestException as e:
            problem = type(e).__name__
            continue
        if r.ok:
            return
        problem = f"HTTP {r.status_code}: {r.text[:200]}"
        if r.status_code < 500 and r.status_code != 429:
            raise ResendRejected(problem)
    raise RuntimeError(f"Resend did not confirm the email: {problem}")


class MailLoginError(RuntimeError):
    pass


def _deliver(user: str, password: str, recipient: str, message: str) -> None:
    """Send through Gmail, trying port 465 and then 587."""
    password = password.replace(" ", "")  # Google shows app passwords in groups of four
    problem: Exception | None = None
    for port in (465, 587):
        try:
            if port == 465:
                server = smtplib.SMTP_SSL("smtp.gmail.com", port, timeout=30)
            else:
                server = smtplib.SMTP("smtp.gmail.com", port, timeout=30)
        except OSError as e:
            print(f"[mailer] port {port}: cannot connect: {e}")
            problem = e
            continue
        with server:
            try:
                if port == 587:
                    server.starttls()
                server.login(user, password)
            except (smtplib.SMTPException, OSError) as e:
                print(f"[mailer] port {port}: login failed: {type(e).__name__}")
                problem = e
                continue
            # Past login, never retry: the message may already be on its way.
            server.sendmail(user, recipient, message)
            return
    hint = ("Gmail would not accept the login. Changing the Google password revokes every app password "
            "(this is what stopped the digest on 30 Dec 2026). Add a RESEND_API_KEY secret from "
            "https://resend.com/api-keys, or make a new app password at "
            "https://myaccount.google.com/apppasswords and update GMAIL_APP_PASSWORD.")
    print(f"::error title=Digest email not sent::{hint}")
    raise MailLoginError(hint) from problem


def send_digest(digest_data: dict, web_url: str = "") -> None:
    resend_key = os.getenv("RESEND_API_KEY", "")
    gmail_user = os.getenv("GMAIL_USER", "")
    gmail_password = os.getenv("GMAIL_APP_PASSWORD", "")
    recipient = os.environ["RECIPIENT_EMAIL"]

    style = digest_data.get("post_style", "roundup")
    edition = digest_data.get("edition_date", "")
    try:
        stamp = datetime.date.fromisoformat(edition).strftime("%d %b %Y")
    except (ValueError, TypeError):
        stamp = edition or "today"

    potw = digest_data.get("paper_of_week") or {}
    headline = potw.get("headline", "Your AI/ML research board is ready")
    # Dated, not "Week #N" -- this arrives every morning now.
    subject = f"{headline} — Daily Research Paper, {stamp}"

    html_body = _render_email(digest_data, web_url, stamp)

    # Plain text fallback
    paper = potw.get("paper") or {}
    plain = f"""Daily Research Paper — {stamp} ({style})

TODAY'S LEAD PAPER
{potw.get('headline', '')}
{paper.get('title', '')}
{potw.get('key_takeaway', '')}
{_plain_radar(digest_data)}
Read the full digest: {web_url}

--
Daily Research Paper · Automated daily digest
"""

    if resend_key:
        try:
            send_resend(resend_key, [a.strip() for a in recipient.split(",")], subject,
                        html_body, plain, "Daily Research Paper")
            print("[mailer] Email sent through Resend")
            return
        except ResendRejected as e:
            print(f"::warning title=Resend refused the email::{e}")
            if not (gmail_user and gmail_password):
                raise
            print("[mailer] Falling back to Gmail")

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = gmail_user
    msg["To"] = recipient
    msg.attach(MIMEText(plain, "plain"))
    msg.attach(MIMEText(html_body, "html"))

    _deliver(gmail_user, gmail_password, recipient, msg.as_string())
    print("[mailer] Email sent")
