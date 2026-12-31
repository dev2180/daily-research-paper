import os
import datetime
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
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
            "(this is what stopped the digest on 30 Dec 2026). Make a new one at "
            "https://myaccount.google.com/apppasswords and update the GMAIL_APP_PASSWORD secret.")
    print(f"::error title=Digest email not sent::{hint}")
    raise MailLoginError(hint) from problem


def send_digest(digest_data: dict, web_url: str = "") -> None:
    gmail_user = os.environ["GMAIL_USER"]
    gmail_password = os.environ["GMAIL_APP_PASSWORD"]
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

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = gmail_user
    msg["To"] = recipient
    msg.attach(MIMEText(plain, "plain"))
    msg.attach(MIMEText(html_body, "html"))

    _deliver(gmail_user, gmail_password, recipient, msg.as_string())
    print("[mailer] Email sent")
