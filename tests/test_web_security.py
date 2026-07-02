from __future__ import annotations

import unittest

from fastapi.testclient import TestClient

from company_risk_workbench.app import create_app


class WebSecurityTests(unittest.TestCase):
    def test_external_access_without_token_is_unauthorized(self) -> None:
        client = TestClient(
            create_app(external_token="secret", external_bind_warning=True)
        )

        response = client.get("/")

        self.assertEqual(response.status_code, 401)

    def test_external_access_with_token_is_allowed(self) -> None:
        client = TestClient(
            create_app(external_token="secret", external_bind_warning=True)
        )

        response = client.get("/", headers={"X-CRW-Token": "secret"})

        self.assertEqual(response.status_code, 200)
        self.assertIn("External network binding is enabled", response.text)

    def test_healthz_does_not_require_external_token(self) -> None:
        client = TestClient(
            create_app(external_token="secret", external_bind_warning=True)
        )

        response = client.get("/healthz")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_loopback_mode_does_not_require_token(self) -> None:
        client = TestClient(create_app())

        response = client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("External network binding is enabled", response.text)


if __name__ == "__main__":
    unittest.main()
