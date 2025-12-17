from urllib.parse import urlparse

def get_domain(addr):

    if isinstance(addr, tuple):
        email = addr[1]
    else:
        email = addr
    if "@" in email:
        return email.split("@")[-1].lower()
    return None

def extract_basic_fields(mail, msg_id: str):
    subject = (mail.subject or "").strip()

    # Prefer plain text; fallback to HTML
    if mail.text_plain:
        body_raw = "\n".join(mail.text_plain)
        body_is_html = False
    elif mail.text_html:
        body_raw = "\n".join(mail.text_html)
        body_is_html = True
    else:
        body_raw = ""
        body_is_html = False

    from_addr = mail.from_[0][1] if mail.from_ else ""
    from_domain = get_domain(from_addr)

    to_domains = [get_domain(t[1]) for t in mail.to] if mail.to else []
    to_domains = [d for d in to_domains if d]

    has_attachments = len(mail.attachments) > 0

    return {
        "id": msg_id,
        "subject": subject,
        "body_raw": body_raw,
        "body_is_html": body_is_html,
        "from_domain": from_domain,
        "to_domains": to_domains,
        "has_attachments": has_attachments,
    }
