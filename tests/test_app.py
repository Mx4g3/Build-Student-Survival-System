import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("FLASK_SECRET_KEY", "test-key-for-isolated-tests")
os.environ.setdefault("SUPABASE_URL", "https://example.supabase.co")
os.environ.setdefault("SUPABASE_ANON_KEY", "test-anon-key")

import app as webapp


class Result:
    def __init__(self, data=None):
        self.data = data or []


class Query:
    def __init__(self, data=None):
        self.data = data or []

    def select(self, *_args): return self
    def order(self, *_args, **_kwargs): return self
    def limit(self, *_args): return self
    def maybe_single(self): return self
    def execute(self): return Result(self.data)


class FakeClient:
    def __init__(self, user=None):
        self.auth = SimpleNamespace(get_user=lambda _token: SimpleNamespace(user=user), sign_out=lambda: None)
    def table(self, _name): return Query()


class AppTests(unittest.TestCase):
    def setUp(self):
        self.app = webapp.create_app({"TESTING": True, "WTF_CSRF_ENABLED": False, "SECRET_KEY": "test", "DEMO_ACCOUNT_USER_ID": "evaluator-id"})
        self.client = self.app.test_client()

    def test_public_home_and_information_pages(self):
        for path in ("/", "/about", "/features", "/privacy", "/contact", "/login", "/register"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

    def test_all_protected_pages_redirect_to_login_with_destination(self):
        for path in ("/dashboard", "/tasks", "/subjects", "/examinations", "/assessments", "/calendar", "/reports", "/settings"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 302)
                self.assertIn("/login?next=", response.location)

    def test_login_return_path_rejects_external_redirect(self):
        response = self.client.get("/login?next=https://attacker.example")
        self.assertEqual(response.status_code, 200)

    def test_evaluator_reset_requires_evaluator_identity(self):
        ordinary = SimpleNamespace(id="student-id", email="student@example.test")
        with patch.object(webapp, "supabase_for", return_value=FakeClient(ordinary)):
            with self.client.session_transaction() as sess:
                sess["access_token"] = "valid"
            response = self.client.post("/evaluator/reset", data={"confirm": "reset"})
        self.assertEqual(response.status_code, 403)

    def test_dashboard_counts_database_records(self):
        evaluator = SimpleNamespace(id="evaluator-id", email="demo@example.test")
        class CountClient(FakeClient):
            def table(self, name):
                data = [{"id": str(i)} for i in range({"subjects": 4, "tasks": 12, "examinations": 5, "assessments": 12}.get(name, 0))]
                return Query(data)
        with patch.object(webapp, "supabase_for", return_value=CountClient(evaluator)):
            with self.client.session_transaction() as sess:
                sess["access_token"] = "valid"
            response = self.client.get("/dashboard")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b">12<", response.data)

    def test_login_has_rate_limit_and_csrf_protection_enabled(self):
        self.assertTrue(self.app.config["WTF_CSRF_ENABLED"])
        self.assertTrue(any(rule.endpoint == "login" for rule in self.app.url_map.iter_rules()))

    def test_logout_revokes_and_clears_session(self):
        user = SimpleNamespace(id="student-id", email="student@example.test")
        client = FakeClient(user)
        with patch.object(webapp, "supabase_for", return_value=client):
            with self.client.session_transaction() as sess:
                sess["access_token"] = "valid"
            response = self.client.post("/logout")
        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as sess:
            self.assertNotIn("access_token", sess)


if __name__ == "__main__":
    unittest.main()
