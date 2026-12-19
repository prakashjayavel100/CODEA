from __future__ import annotations

from email.message import EmailMessage
from email.utils import formataddr
import html
import logging
import smtplib
import socket
import ssl
from typing import Optional

from app.config import get_settings

logger = logging.getLogger(__name__)


def _sanitize_smtp_password(host: str, raw_password: str) -> str:
    pw = (raw_password or "").strip()
    if "gmail.com" in (host or "").lower():
        # Gmail App Passwords are often copied as 4 groups separated by spaces
        return pw.replace(" ", "")
    return pw


def _build_invitation_email(
    *,
    to_email: str,
    student_name: str,
    activation_url: str,
    expire_hours: int,
    from_email: str,
    from_name: str,
) -> EmailMessage:
    safe_name = html.escape(student_name)
    safe_url = html.escape(activation_url, quote=True)

    msg = EmailMessage()
    msg["Subject"] = "You're Invited to Join Green Education Platform!"
    msg["From"] = formataddr((from_name, from_email))
    msg["To"] = to_email
    msg["Reply-To"] = from_email

    expire_label = "1 hour" if int(expire_hours) == 1 else f"{int(expire_hours)} hours"

    plain_body = (
        f"Hello {student_name},\n\n"
        "Welcome to Green Education Platform!\n\n"
        "Your college administrator has invited you to join our Green Education Platform.\n\n"
        "Through this platform, you can:\n"
        "- Participate in real-world environmental activities.\n"
        "- Submit photos of your environmental contributions.\n"
        "- Earn points and achievement badges.\n"
        "- Compete on the student leaderboard.\n"
        "- Learn environmental concepts through daily AI-powered quizzes.\n\n"
        "To activate your account, open the link below:\n"
        f"{activation_url}\n\n"
        f"The activation link expires after {expire_label} and can only be used once.\n\n"
        "If you did not expect this invitation, please contact your college administrator.\n\n"
        "Regards,\n"
        "Green Education Platform Team\n"
        "SKCET\n"
    )
    msg.set_content(plain_body)

    html_body = f"""\
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Green Education Platform Invitation</title>
</head>
<body style="margin:0;padding:0;background-color:#F7F8F2;font-family:Arial,Helvetica,sans-serif;color:#1E3325;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background-color:#F7F8F2;padding:28px 14px;">
    <tr>
      <td align="center">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:600px;background-color:#FFFFFF;border:1px solid #D5E2CF;border-radius:16px;overflow:hidden;">
          <tr>
            <td style="background-color:#246B45;padding:24px 28px;color:#FFFFFF;">
              <div style="font-size:12px;font-weight:700;letter-spacing:1.2px;text-transform:uppercase;color:#CFE6C4;">
                SKCET Campus Sustainability Initiative
              </div>
              <h1 style="margin:8px 0 0 0;font-size:22px;line-height:1.3;font-weight:700;color:#FFFFFF;">
                Green Education Platform
              </h1>
            </td>
          </tr>
          <tr>
            <td style="padding:28px;">
              <p style="margin:0 0 14px 0;font-size:16px;font-weight:700;color:#1E3325;">
                Hello {safe_name},
              </p>
              <p style="margin:0 0 14px 0;font-size:15px;line-height:1.6;color:#26352C;">
                Welcome to Green Education Platform! Your college administrator has invited you to join our Green Education Platform.
              </p>
              <p style="margin:0 0 10px 0;font-size:14px;font-weight:700;color:#246B45;">
                Through this platform, you can:
              </p>
              <ul style="margin:0 0 22px 0;padding-left:20px;font-size:14px;line-height:1.7;color:#26352C;">
                <li>Participate in real-world environmental activities.</li>
                <li>Submit photos of your environmental contributions.</li>
                <li>Earn points and achievement badges.</li>
                <li>Compete on the student leaderboard.</li>
                <li>Learn environmental concepts through daily AI-powered quizzes.</li>
              </ul>

              <table role="presentation" cellspacing="0" cellpadding="0" style="margin:24px 0;">
                <tr>
                  <td align="center" style="border-radius:10px;background-color:#246B45;">
                    <a href="{safe_url}" target="_blank" rel="noopener noreferrer"
                       style="display:inline-block;padding:14px 28px;font-size:14px;font-weight:700;letter-spacing:0.4px;color:#FFFFFF;text-decoration:none;border-radius:10px;">
                      ACTIVATE MY ACCOUNT
                    </a>
                  </td>
                </tr>
              </table>

              <div style="background-color:#E7F0E4;border:1px solid #D5E2CF;border-radius:10px;padding:14px 16px;margin-bottom:20px;">
                <p style="margin:0;font-size:13px;line-height:1.5;color:#1E3325;">
                  The activation link expires after <strong>{expire_label}</strong> and can only be used once.
                </p>
              </div>

              <p style="margin:0 0 8px 0;font-size:12px;color:#5A7260;">
                If the button above does not work, copy and paste this link into your browser:
              </p>
              <p style="margin:0 0 20px 0;font-size:12px;word-break:break-all;color:#246B45;">
                <a href="{safe_url}" style="color:#246B45;">{safe_url}</a>
              </p>

              <p style="margin:0 0 18px 0;font-size:13px;line-height:1.5;color:#5A7260;">
                If you did not expect this invitation, please contact your college administrator.
              </p>
              <p style="margin:0;font-size:14px;line-height:1.6;color:#1E3325;">
                Regards,<br />
                <strong>Green Education Platform Team</strong><br />
                SKCET
              </p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>
"""
    msg.add_alternative(html_body, subtype="html")
    return msg


def check_smtp_configuration() -> tuple[bool, Optional[str]]:
    """Validate required Gmail SMTP settings without exposing secrets."""
    settings = get_settings()
    if not settings.SMTP_HOST:
        return False, "SMTP_HOST is not configured in backend environment."
    if not settings.SMTP_PORT:
        return False, "SMTP_PORT is not configured in backend environment."
    if not settings.SMTP_USERNAME:
        return False, "SMTP_USERNAME is not configured in backend environment."
    if not settings.SMTP_PASSWORD:
        return False, "SMTP_PASSWORD is not configured in backend environment."
    if not (settings.SMTP_FROM_EMAIL or settings.SMTP_USERNAME):
        return False, "SMTP_FROM_EMAIL is not configured in backend environment."
    return True, None


def verify_smtp_connection() -> tuple[bool, Optional[str]]:
    """Test SMTP TCP/STARTTLS connection and authentication without logging credentials."""
    ok, err = check_smtp_configuration()
    if not ok:
        return False, err

    settings = get_settings()
    password = _sanitize_smtp_password(settings.SMTP_HOST, settings.SMTP_PASSWORD)
    try:
        with smtplib.SMTP(
            settings.SMTP_HOST,
            int(settings.SMTP_PORT),
            timeout=int(settings.SMTP_TIMEOUT_SECONDS),
        ) as server:
            server.ehlo()
            server.starttls(context=ssl.create_default_context())
            server.ehlo()
            server.login(settings.SMTP_USERNAME, password)
        return True, None
    except smtplib.SMTPAuthenticationError:
        return False, "SMTP authentication failed (check SMTP_USERNAME / Gmail App Password)."
    except (smtplib.SMTPConnectError, TimeoutError, socket.timeout, OSError) as exc:
        return False, f"SMTP connection failed to {settings.SMTP_HOST}:{settings.SMTP_PORT} ({type(exc).__name__})."
    except smtplib.SMTPException as exc:
        return False, f"SMTP protocol error: {type(exc).__name__}."


def send_student_invitation_email(
    *,
    to_email: str,
    student_name: str,
    activation_url: str,
) -> tuple[bool, Optional[str]]:
    """Send invitation email via Gmail SMTP STARTTLS and return (smtp_accepted, safe_error)."""
    ok, err = check_smtp_configuration()
    if not ok:
        return False, err

    settings = get_settings()
    from_email = (settings.SMTP_FROM_EMAIL or settings.SMTP_USERNAME).strip()
    from_name = (settings.SMTP_FROM_NAME or "Green Education Platform").strip()
    password = _sanitize_smtp_password(settings.SMTP_HOST, settings.SMTP_PASSWORD)

    msg = _build_invitation_email(
        to_email=to_email,
        student_name=student_name,
        activation_url=activation_url,
        expire_hours=int(settings.INVITATION_TOKEN_EXPIRE_HOURS),
        from_email=from_email,
        from_name=from_name,
    )

    try:
        with smtplib.SMTP(
            settings.SMTP_HOST,
            int(settings.SMTP_PORT),
            timeout=int(settings.SMTP_TIMEOUT_SECONDS),
        ) as server:
            server.ehlo()
            server.starttls(context=ssl.create_default_context())
            server.ehlo()
            server.login(settings.SMTP_USERNAME, password)
            refused = server.send_message(msg)
        if refused:
            return False, "SMTP server refused the recipient address."
        logger.info("Invitation email accepted by SMTP server for %s", to_email)
        return True, None
    except smtplib.SMTPAuthenticationError:
        return False, "Gmail SMTP authentication rejected. Verify SMTP_USERNAME and Gmail App Password."
    except smtplib.SMTPRecipientsRefused:
        return False, "Recipient email address was rejected by the SMTP server."
    except (smtplib.SMTPConnectError, TimeoutError, socket.timeout, OSError) as exc:
        return (
            False,
            f"Unable to reach {settings.SMTP_HOST}:{settings.SMTP_PORT} ({type(exc).__name__}). "
            "If hosted on Render free tier, check outbound SMTP port 587 firewall/egress restrictions.",
        )
    except smtplib.SMTPException as exc:
        return False, f"SMTP delivery failed ({type(exc).__name__})."
