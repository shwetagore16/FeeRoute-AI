"""Gmail sender for the native Windows launcher, stored under the desktop user."""

import hashlib
import smtplib
import ssl
from contextlib import contextmanager
from pathlib import Path


def credential_name():
    project = str(Path(__file__).resolve().parents[1]).casefold()
    suffix = hashlib.sha256(project.encode()).hexdigest()[:16]
    return "FeeRoute/Gmail/" + suffix


def load_sender():
    from win32ctypes.pywin32 import pywintypes, win32cred

    try:
        item = win32cred.CredRead(credential_name(), win32cred.CRED_TYPE_GENERIC)
    except pywintypes.error as exc:
        if exc.winerror == 1168:  # ERROR_NOT_FOUND
            return None
        raise OSError(
            "Windows Credential Manager could not read the FeeRoute sender."
        ) from None
    return item["UserName"], item["CredentialBlob"].decode("utf-16-le")


def save_sender(address, password):
    from win32ctypes.pywin32 import win32cred

    win32cred.CredWrite(
        {
            "TargetName": credential_name(),
            "Type": win32cred.CRED_TYPE_GENERIC,
            "UserName": address,
            "CredentialBlob": password,
            "Persist": win32cred.CRED_PERSIST_LOCAL_MACHINE,
        }
    )


@contextmanager
def connection(address, password):
    with smtplib.SMTP(
        "smtp.gmail.com", 587, local_hostname="localhost", timeout=12
    ) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        smtp.login(address, password)
        yield smtp
