"""
Email notification helpers for BP Network.
Both functions silently skip if MAIL_SERVER is not configured.
"""
from flask import current_app
from flask_mail import Message


def send_ticket_confirmation(ticket):
    """Send a confirmation email to the ticket submitter."""
    mail = current_app.extensions.get("mail")
    if not mail or not current_app.config.get("MAIL_SERVER"):
        return
    try:
        msg = Message(
            subject=f"[BP Network] Ticket Received – {ticket.ref}",
            recipients=[ticket.email],
        )
        msg.body = (
            f"Dear {ticket.name},\n\n"
            f"Thank you for contacting BP Network ICT Corporation.\n\n"
            f"Your support request has been received and assigned the following reference number:\n\n"
            f"  Reference: {ticket.ref}\n"
            f"  Subject:   {ticket.subject}\n"
            f"  Category:  {ticket.category.title()}\n\n"
            f"You can track the status of your request at any time by visiting:\n"
            f"  https://bpnetwork.com/track\n\n"
            f"Our team will respond as soon as possible.\n\n"
            f"BP Network ICT Corporation\n"
            f"support@bpnetwork.com | +63 919 670 5951\n"
            f"Mon–Sat 8am – 6pm\n"
        )
        mail.send(msg)
    except Exception:
        pass


def send_ticket_reply_notification(ticket, reply):
    """Notify the ticket submitter that a staff member has replied."""
    mail = current_app.extensions.get("mail")
    if not mail or not current_app.config.get("MAIL_SERVER"):
        return
    try:
        msg = Message(
            subject=f"[BP Network] Update on your request – {ticket.ref}",
            recipients=[ticket.email],
        )
        msg.body = (
            f"Dear {ticket.name},\n\n"
            f"BP Network staff has replied to your support request.\n\n"
            f"  Reference: {ticket.ref}\n"
            f"  Subject:   {ticket.subject}\n\n"
            f"Reply from {reply.author_name}:\n"
            f"────────────────────────────────\n"
            f"{reply.body}\n"
            f"────────────────────────────────\n\n"
            f"To view the full conversation, visit:\n"
            f"  https://bpnetwork.com/track?ref={ticket.ref}&email={ticket.email}\n\n"
            f"BP Network ICT Corporation\n"
            f"support@bpnetwork.com | +63 919 670 5951\n"
            f"Mon–Sat 8am – 6pm\n"
        )
        mail.send(msg)
    except Exception:
        pass
