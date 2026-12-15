
from getpass import getpass

from app import create_app
from app.extensions import db, bcrypt
from app.models import User

app = create_app()

with app.app_context():

    user = User.query.filter_by(
        email="admin@movie.com"
    ).first()

    if not user:
        print("Admin account not found.")
        raise SystemExit(1)

    if user.role != "ADMIN":
        print("This account does not have ADMIN role.")
        raise SystemExit(1)

    password = getpass("Enter new admin password: ")
    confirm = getpass("Confirm new admin password: ")

    if password != confirm:
        print("Passwords do not match.")
        raise SystemExit(1)

    if len(password) < 12:
        print("Password must contain at least 12 characters.")
        raise SystemExit(1)

    user.password_hash = bcrypt.generate_password_hash(
        password
    ).decode("utf-8")

    try:
        db.session.commit()
        print("Admin password updated successfully.")
    except Exception:
        db.session.rollback()
        print("Password update failed.")
        raise
