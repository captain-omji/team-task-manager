import sys

from server import get_db, hash_password, init_db, now_text


def main():
    if len(sys.argv) != 4:
        print("Usage: python create_user.py \"User Name\" user@example.com password123")
        return

    name = sys.argv[1].strip()
    email = sys.argv[2].strip().lower()
    password = sys.argv[3]

    if not name or not email or len(password) < 6:
        print("Name, email and 6 character password are required.")
        return

    init_db()
    try:
        with get_db() as db:
            db.execute(
                "INSERT INTO users (name, email, password_hash, created_at) VALUES (%s, %s, %s, %s)",
                (name, email, hash_password(password), now_text()),
            )
        print(f"User created: {email}")
    except Exception as exc:
        print(f"Could not create user: {exc}")


if __name__ == "__main__":
    main()
