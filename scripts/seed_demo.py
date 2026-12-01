"""Seed realistic sample records using the evaluator's own Supabase session.

Set SUPABASE_URL, SUPABASE_ANON_KEY, DEMO_ACCOUNT_USER_ID,
DEMO_ACCOUNT_EMAIL, and DEMO_ACCOUNT_PASSWORD in the environment. Never commit
the credentials. The password is read from the environment and never printed.
"""
import os
import sys

from supabase import create_client


def main() -> int:
    required = ["SUPABASE_URL", "SUPABASE_ANON_KEY", "DEMO_ACCOUNT_USER_ID", "DEMO_ACCOUNT_EMAIL", "DEMO_ACCOUNT_PASSWORD"]
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        print("Missing required environment variables: " + ", ".join(missing))
        return 2
    client = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_ANON_KEY"])
    try:
        auth = client.auth.sign_in_with_password({"email": os.environ["DEMO_ACCOUNT_EMAIL"], "password": os.environ["DEMO_ACCOUNT_PASSWORD"]})
        user = client.auth.get_user(auth.session.access_token).user
        expected = os.environ["DEMO_ACCOUNT_USER_ID"]
        if str(user.id) != expected:
            print(f"Refusing to seed: authenticated UUID {user.id} does not match DEMO_ACCOUNT_USER_ID.")
            return 3
        client.postgrest.auth(auth.session.access_token)
        # The SQL routine is the single source for demo records, and is repeatable.
        # The database-side UUID allowlist and request assertion are both checked.
        result = client.rpc("reset_demo_data").execute()
        print("Evaluator demonstration dataset seeded successfully.")
        print(result.data)
        return 0
    except Exception as exc:
        print(f"Demo seed failed: {type(exc).__name__}: {exc}")
        return 1
    finally:
        try:
            client.auth.sign_out()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
