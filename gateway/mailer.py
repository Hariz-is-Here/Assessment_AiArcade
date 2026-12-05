import smtplib
import ssl
import threading
from email.message import EmailMessage

import logs
from arcade import setting

OUTBOX = []
KNOWN_PROVIDERS = {
    "gmail.com": ("smtp.gmail.com", 465, "ssl"), "googlemail.com": ("smtp.gmail.com", 465, "ssl"),
    "outlook.com": ("smtp-mail.outlook.com", 587, "starttls"), "hotmail.com": ("smtp-mail.outlook.com", 587, "starttls"),
    "live.com": ("smtp-mail.outlook.com", 587, "starttls"), "yahoo.com": ("smtp.mail.yahoo.com", 465, "ssl"),
}


def backend():
    chosen = setting("MAIL_BACKEND", "").lower()
    if chosen:
        return chosen
    return "smtp" if setting("MAIL_HOST", "") or setting("MAIL_USER", "") else "off"


def reset_enabled():
    return backend() in ("smtp", "memory")


def smtp_settings():
    user = setting("MAIL_USER", "")
    host = setting("MAIL_HOST", "")
    port = setting("MAIL_PORT", "")
    security = setting("MAIL_SECURITY", "")
    if not host and "@" in user:
        host, default_port, default_security = KNOWN_PROVIDERS.get(user.split("@")[1].lower(), ("", 587, "starttls"))
        port = port or str(default_port)
        security = security or default_security
    return {"host": host, "port": int(port or 1025), "security": security or "none", "user": user,
            "password": setting("MAIL_PASSWORD", ""), "sender": setting("MAIL_FROM", user or "arcade@localhost")}


def build(to, username, link):
    message = EmailMessage()
    message["Subject"] = "Reset your AI Arcade password"
    message["To"] = to
    message.set_content(
        f"Hi {username},\n\nSomeone asked to reset the password for your AI Arcade account.\n"
        f"Open this link within 30 minutes to choose a new password. It works once:\n\n{link}\n\n"
        "If this was not you, ignore this email. Your password stays the same.\n")
    return message


def deliver(message):
    options = smtp_settings()
    message["From"] = options["sender"]
    try:
        if options["security"] == "ssl":
            server = smtplib.SMTP_SSL(options["host"], options["port"], context=ssl.create_default_context(), timeout=20)
        else:
            server = smtplib.SMTP(options["host"], options["port"], timeout=20)
            if options["security"] == "starttls":
                server.starttls(context=ssl.create_default_context())
        with server:
            if options["user"] and options["password"]:
                server.login(options["user"], options["password"])
            server.send_message(message)
        logs.log_event("INFO", "mail_sent", kind="reset")
    except (OSError, smtplib.SMTPException) as error:
        logs.log_event("ERROR", "mail_failed", kind="reset", error=type(error).__name__)


def send_reset(to, username, link):
    message = build(to, username, link)
    mode = backend()
    if mode == "memory":
        OUTBOX.append({"to": to, "body": message.get_content()})
    elif mode == "smtp":
        threading.Thread(target=deliver, args=(message,), daemon=True).start()


def test_connection():
    options = smtp_settings()
    server = (smtplib.SMTP_SSL(options["host"], options["port"], timeout=15) if options["security"] == "ssl"
              else smtplib.SMTP(options["host"], options["port"], timeout=15))
    with server:
        if options["security"] == "starttls":
            server.starttls(context=ssl.create_default_context())
        if options["user"] and options["password"]:
            server.login(options["user"], options["password"])
