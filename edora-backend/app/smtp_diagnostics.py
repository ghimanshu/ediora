"""Show safe SMTP configuration; optionally connect/authenticate without sending mail."""
import argparse
import smtplib
from app.config import settings
from app.emails import smtp_connection,smtp_transport

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--connect",action="store_true",help="Connect, negotiate TLS and authenticate only; never send email")
    args=parser.parse_args()
    try:
        print("SMTP host:",settings.smtp_host)
        print("SMTP port:",settings.smtp_port)
        print("Transport:",smtp_transport())
        print("Username configured:",bool(settings.smtp_username))
        password=settings.smtp_password.get_secret_value() if hasattr(settings.smtp_password,"get_secret_value") else settings.smtp_password
        print("Password configured:",bool(password))
        if args.connect:
            with smtp_connection(timeout=20) as connection:
                code,_=connection.noop()
                if code!=250: raise smtplib.SMTPResponseException(code,b"SMTP NOOP failed")
            print("SMTP connection, TLS and authentication succeeded. No email was sent.")
    except (OSError,smtplib.SMTPException,ValueError) as error:
        print("SMTP check failed:",type(error).__name__,"code:",getattr(error,"smtp_code","unavailable"))
        if isinstance(error,ValueError): print(str(error))
        elif isinstance(error,smtplib.SMTPAuthenticationError): print("Check the mailbox username/password and whether SMTP access is enabled with the provider.")
        elif isinstance(error,smtplib.SMTPNotSupportedError): print("The configured endpoint does not support the selected TLS or authentication mode.")
        raise SystemExit(1)
if __name__=="__main__":main()
