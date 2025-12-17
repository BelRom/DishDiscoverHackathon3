def make_combined_text(subject: str, body: str, from_domain: str | None, attachments_text: str):
    max_body_len = 4000
    body_trunc = body[:max_body_len]

    meta_parts = []
    if from_domain:
        meta_parts.append(f"FROM_DOMAIN: {from_domain}")

    header = " | ".join(meta_parts) if meta_parts else ""
    return f"SUBJECT: {subject}\n{header}\n\nBODY:\n{body_trunc}\n\nATTACHMENTS:\n{attachments_text}"
