import mailbox
import os
import argparse
import re
import uuid
from email.header import decode_header

def decode_header_field(field):
    if not field:
        return ''
    parts = decode_header(field)
    decoded = ''
    for bytes_, encoding in parts:
        if isinstance(bytes_, bytes):
            try:
                decoded += bytes_.decode(encoding or 'utf-8', errors='replace')
            except Exception:
                decoded += bytes_.decode('utf-8', errors='replace')
        else:
            decoded += bytes_
    return decoded


def get_text_from_message(msg):
    # walk all parts and collect text/plain payloads
    if msg.is_multipart():
        pieces = []
        for part in msg.walk():
            if part.get_content_maintype() == 'multipart':
                continue
            if part.get_content_type() == 'text/plain':
                payload = part.get_payload(decode=True)
                if payload is None:
                    continue
                charset = part.get_content_charset() or 'utf-8'
                try:
                    pieces.append(payload.decode(charset, errors='replace'))
                except Exception:
                    pieces.append(payload.decode('utf-8', errors='replace'))
        return '\n'.join(pieces).strip()
    else:
        payload = msg.get_payload(decode=True)
        if payload is None:
            return ''
        charset = msg.get_content_charset() or 'utf-8'
        try:
            return payload.decode(charset, errors='replace')
        except Exception:
            return payload.decode('utf-8', errors='replace')


def sanitize_filename(s):
    if not s:
        return 'no_subject'
    # remove characters not safe for filenames
    s = re.sub(r'[\\/:\*\?"<>\|]+', '_', s)
    s = ''.join(ch for ch in s if ch.isalnum() or ch in ' _-')
    s = s.strip()
    return s[:200] or 'no_subject'


def main(mbox_file, output_dir):
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    mbox = mailbox.mbox(mbox_file)

    for i, msg in enumerate(mbox):
        subject = decode_header_field(msg.get('Subject'))
        subject_clean = sanitize_filename(subject)
        unique_suffix = uuid.uuid4().hex[:8]
        filename = f"{i}_{subject_clean}_{unique_suffix}.txt"
        filepath = os.path.join(output_dir, filename)

        body = get_text_from_message(msg)

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(f"From: {decode_header_field(msg.get('From'))}\n")
            f.write(f"To: {decode_header_field(msg.get('To'))}\n")
            f.write(f"Date: {msg.get('Date') or ''}\n")
            f.write(f"Subject: {subject}\n\n")
            f.write(body)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Export mbox messages to individual text files')
    parser.add_argument('--mbox', default='All mail Including Spam and Trash.mbox', help='path to the mbox file')
    parser.add_argument('--out', default='emails_corpus', help='output directory')
    args = parser.parse_args()

    # fallback if the default file isn't present
    if not os.path.exists(args.mbox):
        fallback_paths = [
            'email.mbox',
            r'C:\Work\script_mbox\emails_script\Takeout\Mail\email.mbox'
        ]
        for fallback in fallback_paths:
            if os.path.exists(fallback):
                args.mbox = fallback
                break
        else:
            print(f"Mbox file not found: {args.mbox}")
            exit(1)

    main(args.mbox, args.out)
