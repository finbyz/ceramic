import frappe
from frappe.twofactor import get_default, process_2fa_for_sms, get_verification_method, process_2fa_for_otp_app, get_link_for_qrcode, get_email_body_for_qr_code, get_email_subject_for_qr_code, get_email_subject_for_2fa, get_email_body_for_2fa
import pyotp
from frappe import _
from frappe.utils.background_jobs import enqueue
from ceramic.ceramic.doc_events import twofactor


def get_verification_obj(user, token, otp_secret):
    otp_issuer = frappe.db.get_single_value(
        "System Settings", "otp_issuer_name")
    verification_method = get_verification_method()
    verification_obj = None
    if verification_method == "SMS":
        verification_obj = process_2fa_for_sms(user, token, otp_secret)
    elif verification_method == "OTP App":
        # check if this if the first time that the user is trying to login. If so, send an email
        if not get_default(user + "_otplogin"):
            verification_obj = process_2fa_for_email(
                user, token, otp_secret, otp_issuer, method="OTP App")
        else:
            verification_obj = process_2fa_for_otp_app(
                user, otp_secret, otp_issuer)
    elif verification_method == "Email":
        verification_obj = process_2fa_for_email(
            user, token, otp_secret, otp_issuer)
    return verification_obj


def process_2fa_for_email(user, token, otp_secret, otp_issuer, method="Email"):
    """Process Email method for 2fa."""
    subject = None
    message = None
    status = True
    prompt = ""
    if method == "OTP App" and not get_default(user + "_otplogin"):
        """Sending one-time email for OTP App"""
        totp_uri = pyotp.TOTP(otp_secret).provisioning_uri(
            user, issuer_name=otp_issuer)
        qrcode_link = get_link_for_qrcode(user, totp_uri)
        message = get_email_body_for_qr_code({"qrcode_link": qrcode_link})
        subject = get_email_subject_for_qr_code({"qrcode_link": qrcode_link})
        prompt = _(
            "Please check your registered email address for instructions on how to proceed. Do not close this window as you will have to return to it."
        )
    else:
        """Sending email verification"""
        prompt = _(
            "Verification code has been sent to your registered email address.")
    status = send_token_via_email(
        user, token, otp_secret, otp_issuer, subject=subject, message=message
    )
    verification_obj = {
        "token_delivery": status,
        "prompt": status and prompt,
        "method": "Email",
        "setup": status,
    }
    return verification_obj


def send_token_via_email(user, token, otp_secret, otp_issuer, subject=None, message=None):
    """Send token to user as email."""
    """ In this we overrite the standered functionality of 2FA with the email based.We set personal email data of the user in contact for reciving the email."""
    # finbyz changes start
    user_email = frappe.db.get_value("User", user, "email")
    if not user_email:
        return False
    contact_name = frappe.get_all(
        "Contact", {"user": user_email}, pluck="name")
    user_email_list = []
    if contact_name:
        user_email_list = frappe.get_all(
            "Contact Email", {"parent": contact_name[0], 'is_primary': 1}, pluck="email_id")
    hotp = pyotp.HOTP(otp_secret)
    otp = hotp.at(int(token))
    template_args = {"otp": otp, "otp_issuer": otp_issuer}
    if not subject:
        subject = get_email_subject_for_2fa(template_args)
    if not message:
        message = get_email_body_for_2fa(template_args)

    for user_email in user_email_list:
        email_args = {
            "recipients": user_email,
            "sender": None,
            "subject": subject,
            "message": message,
            "header": [_("Verification Code"), "blue"],
            "delayed": False,
            "retry": 3,
        }

        enqueue(
            method=frappe.sendmail,
            queue="short",
            timeout=300,
            event=None,
            is_async=True,
            job_name=None,
            now=False,
            **email_args,
        )
    return True  # finbyz changes ends
