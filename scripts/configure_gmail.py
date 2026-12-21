"""Desktop-only Gmail sender setup. The app password stays on the local PC."""

import argparse
import os
import queue
import smtplib
import threading
import webbrowser

import httpx
from server.accounts import clean_email
from server import gmail


def normalize_app_password(value):
    # Browsers can include invisible layout marks when copying grouped text.
    layout_marks = (
        "\u200b\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\ufeff"
    )
    return "".join(c for c in value if not c.isspace() and c not in layout_marks)


def app_password_error(password):
    if len(password) != 16:
        return (
            f"FeeRoute counted {len(password)} characters. Google generates 16. "
            "Replace this entry with the password from Google's App passwords page."
        )
    if not password.isascii() or not password.isprintable():
        return "This entry contains an unexpected character. Copy the password directly from Google."
    return ""


def connect_sender(address, password, recipient):
    try:
        with gmail.connection(address, password):
            pass
    except smtplib.SMTPAuthenticationError:
        return (
            False,
            "Google declined the login. Check the sender address and generate an app password for that same Google account.",
        )
    except (OSError, smtplib.SMTPException):
        return (
            False,
            "Could not reach Gmail over TLS. Check your internet connection and try again.",
        )
    try:
        gmail.save_sender(address, password)
    except Exception:
        return (
            False,
            "Gmail accepted the login, but Windows Credential Manager could not save it. Run setup under the same Windows user as FeeRoute.",
        )
    if recipient:
        try:
            response = httpx.post(
                "http://127.0.0.1:8047/api/v1/auth/resend",
                json={"email": recipient},
                headers={"X-FeeRoute": "workspace"},
                timeout=35,
                trust_env=False,
            )
            response.raise_for_status()
            if response.json().get("delivery") != "gmail":
                return (
                    True,
                    "Windows saved the sender, but the running FeeRoute service is using another mail configuration. Start FeeRoute under this Windows user and resend the verification email.",
                )
        except httpx.HTTPError:
            return (
                True,
                "Gmail is connected. The verification request did not finish. Open FeeRoute and choose Resend verification email.",
            )
        return (
            True,
            "Gmail is connected. Verification requested for "
            + recipient
            + ". Open the newest FeeRoute message in your inbox or spam folder.",
        )
    return (
        True,
        "Gmail is connected. FeeRoute will use this sender for verification and password recovery.",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resend-for", type=clean_email, metavar="EMAIL")
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("Use the SMTP environment settings on this platform.")

    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title("FeeRoute | Connect Gmail")
    frame = ttk.Frame(root, padding=24)
    frame.grid(sticky="nsew")
    ttk.Label(frame, text="Connect a Gmail sender", font=("Segoe UI", 16, "bold")).grid(
        row=0, column=0, sticky="w"
    )
    ttk.Label(
        frame,
        text="Open Google App passwords for the sender account. Enter FeeRoute as the app name, choose Create, then paste the password Google gives you below. Spaces between groups are fine.",
        wraplength=440,
    ).grid(row=1, column=0, sticky="w", pady=(6, 10))
    ttk.Button(
        frame,
        text="Create a Google app password",
        command=lambda: webbrowser.open("https://myaccount.google.com/apppasswords"),
    ).grid(row=2, column=0, sticky="w")
    ttk.Label(frame, text="Sender email address").grid(
        row=3, column=0, sticky="w", pady=(12, 2)
    )
    email = ttk.Entry(frame, width=54)
    email.grid(row=4, column=0, sticky="ew")
    password_label = tk.StringVar(value="Google app password (0/16 characters)")
    password_input = tk.StringVar()
    info = tk.StringVar(
        value=f"After connecting, FeeRoute will request a verification email for {args.resend_for}."
        if args.resend_for
        else ""
    )

    def update_count(*_):
        count = len(normalize_app_password(password_input.get()))
        password_label.set(f"Google app password ({count}/16 characters)")
        info.set("")

    password_input.trace_add("write", update_count)
    ttk.Label(frame, textvariable=password_label).grid(
        row=5, column=0, sticky="w", pady=(10, 2)
    )
    secret = ttk.Entry(frame, textvariable=password_input, show="*", width=54)
    secret.grid(row=6, column=0, sticky="ew")
    ttk.Label(frame, textvariable=info, wraplength=440).grid(
        row=7, column=0, sticky="w", pady=(10, 6)
    )
    result = queue.Queue()

    def finished():
        try:
            ok, message = result.get_nowait()
        except queue.Empty:
            root.after(150, finished)
            return
        info.set(message)
        button.state(["!disabled"])
        if ok:
            root.unbind("<Return>")
            button.configure(text="Done", command=root.destroy)
        else:
            email.state(["!disabled"])
            secret.state(["!disabled"])
            secret.focus_set()

    def submit():
        if button.instate(["disabled"]):
            return
        try:
            address = clean_email(email.get())
        except ValueError:
            info.set(
                "Enter the email address of the Google account that generated the app password."
            )
            return
        password = normalize_app_password(password_input.get())
        error = app_password_error(password)
        if error:
            info.set(error)
            secret.focus_set()
            secret.selection_range(0, tk.END)
            return
        secret.delete(0, "end")
        email.state(["disabled"])
        secret.state(["disabled"])
        button.state(["disabled"])
        info.set("Connecting securely to Gmail…")

        def work():
            try:
                result.put(connect_sender(address, password, args.resend_for))
            except Exception:
                result.put(
                    (
                        False,
                        "Setup could not finish. Check your connection and try again.",
                    )
                )

        threading.Thread(target=work, daemon=True).start()
        root.after(150, finished)

    button = ttk.Button(
        frame,
        text="Connect and send verification" if args.resend_for else "Connect Gmail",
        command=submit,
    )
    button.grid(row=8, column=0, sticky="e", pady=(8, 0))
    root.bind("<Return>", lambda _: submit())
    email.focus_set()
    root.mainloop()


if __name__ == "__main__":
    main()
