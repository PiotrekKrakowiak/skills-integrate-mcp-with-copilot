import copy
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from src import auth
from src.app import activities, app
from src import create_teacher


class AdminModeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.password = "test-only-teacher-password"
        cls.record = auth.hash_password(cls.password)

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.teachers_file = Path(self.directory.name) / "teachers.json"
        self.teachers_file.write_text(json.dumps({
            "teacher": self.record.model_dump()
        }), encoding="utf-8")
        self.file_patch = patch.object(auth, "TEACHERS_FILE", self.teachers_file)
        self.file_patch.start()
        self.addCleanup(self.file_patch.stop)
        self.original_activities = copy.deepcopy(activities)
        self.addCleanup(self.restore_state)
        auth.sessions.clear()
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.signup = "/activities/Chess%20Club/signup?email=new@example.test"
        self.unregister = (
            "/activities/Chess%20Club/unregister?email=michael@mergington.edu"
        )

    def restore_state(self):
        activities.clear()
        activities.update(self.original_activities)
        auth.sessions.clear()

    def login(self):
        response = self.client.post("/auth/login", json={
            "username": "teacher", "password": self.password
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        return response.json()["token"]

    def test_anonymous_browsing_remains_public(self):
        response = self.client.get("/activities")
        self.assertEqual(response.status_code, 200)
        self.assertIn("michael@mergington.edu",
                      response.json()["Chess Club"]["participants"])
        self.assertEqual(self.client.get("/static/index.html").status_code, 200)

    def test_anonymous_and_forged_sessions_cannot_change_registrations(self):
        for headers in ({}, {"Authorization": "Bearer forged"}):
            with self.subTest(headers=headers):
                self.assertEqual(
                    self.client.post(self.signup, headers=headers).status_code, 401
                )
                self.assertEqual(
                    self.client.delete(self.unregister, headers=headers).status_code, 401
                )
        self.assertEqual(activities, self.original_activities)

    def test_invalid_credentials_do_not_create_sessions(self):
        for username, password in (
            ("teacher", "wrong-password"), ("unknown", self.password)
        ):
            with self.subTest(username=username):
                response = self.client.post("/auth/login", json={
                    "username": username, "password": password
                })
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.json()["detail"], "Invalid username or password.")
        self.assertFalse(auth.sessions)

    def test_teacher_can_manage_participants_and_logout_revokes_access(self):
        token = self.login()
        headers = {"Authorization": f"Bearer {token}"}
        self.assertEqual(
            self.client.get("/auth/me", headers=headers).json(), {"username": "teacher"}
        )
        self.assertEqual(self.client.post(self.signup, headers=headers).status_code, 200)
        self.assertEqual(self.client.post(self.signup, headers=headers).status_code, 400)
        self.assertEqual(self.client.delete(self.unregister, headers=headers).status_code, 200)
        self.assertEqual(
            self.client.post("/activities/Unknown/signup?email=x@example.test",
                             headers=headers).status_code, 404
        )
        self.assertEqual(self.client.post("/auth/logout", headers=headers).status_code, 200)
        self.assertEqual(self.client.post(self.signup, headers=headers).status_code, 401)
        self.assertEqual(self.client.delete(self.unregister, headers=headers).status_code, 401)

    def test_expired_session_is_rejected(self):
        token = self.login()
        auth.sessions[token] = ("teacher", time.time() - 1)
        headers = {"Authorization": f"Bearer {token}"}
        self.assertEqual(self.client.post(self.signup, headers=headers).status_code, 401)
        self.assertEqual(self.client.delete(self.unregister, headers=headers).status_code, 401)
        self.assertNotIn(token, auth.sessions)

    def test_unconfigured_or_invalid_credential_files_fail_closed(self):
        for content in (None, "{broken", '{"teacher": {"salt": "bad"}}'):
            with self.subTest(content=content):
                if content is None:
                    self.teachers_file.unlink()
                else:
                    self.teachers_file.write_text(content, encoding="utf-8")
                with self.assertLogs("src.auth", level="WARNING"):
                    response = self.client.post("/auth/login", json={
                        "username": "teacher", "password": self.password
                    })
                self.assertEqual(response.status_code, 503)
                self.assertFalse(auth.sessions)

    def test_password_assignment_preserves_teachers_and_creates_working_hash(self):
        with (
            patch.object(create_teacher, "TEACHERS_FILE", self.teachers_file),
            patch("sys.argv", ["create_teacher", "new-teacher"]),
            patch("getpass.getpass", side_effect=[self.password, self.password]),
            patch("builtins.print"),
        ):
            create_teacher.main()
        stored = json.loads(self.teachers_file.read_text(encoding="utf-8"))
        self.assertIn("teacher", stored)
        self.assertNotIn(self.password, self.teachers_file.read_text(encoding="utf-8"))
        self.assertEqual(self.teachers_file.stat().st_mode & 0o777, 0o600)
        response = self.client.post("/auth/login", json={
            "username": "new-teacher", "password": self.password
        })
        self.assertEqual(response.status_code, 200)


if __name__ == "__main__":
    unittest.main()
