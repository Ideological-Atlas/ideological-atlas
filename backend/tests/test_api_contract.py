import re
import unittest
import warnings
from pathlib import Path

import tests.support  # noqa: F401

SERVICES_DIR = (
    Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "client" / "services"
)
CALL_PATTERN = re.compile(r"method:\s*'(\w+)',\s*\n\s*url:\s*'([^']+)'")
HTTP_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}


def normalize_path(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "{}", path.rstrip("/"))


class ApiContractTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            from app.main import app

            cls.spec = app.openapi()
        cls.duplicate_operation_ids = [
            str(warning.message)
            for warning in caught
            if "Duplicate Operation ID" in str(warning.message)
        ]

    def test_every_operation_has_unique_id(self) -> None:
        operation_ids: list[str] = []
        for operations in self.spec["paths"].values():
            for operation in operations.values():
                if isinstance(operation, dict) and "operationId" in operation:
                    operation_ids.append(operation["operationId"])

        self.assertEqual(self.duplicate_operation_ids, [])
        self.assertEqual(len(operation_ids), len(set(operation_ids)))

    def test_all_frontend_calls_exist(self) -> None:
        if not SERVICES_DIR.is_dir():
            self.skipTest("The generated frontend client is not available")

        backend = {
            (method.upper(), normalize_path(path))
            for path, operations in self.spec["paths"].items()
            for method in operations
            if method.upper() in HTTP_METHODS
        }

        calls: set[tuple[str, str]] = set()
        for service in [
            *SERVICES_DIR.glob("*.ts"),
            *(SERVICES_DIR.parent.parent / "performance-client" / "services").glob("*.ts"),
        ]:
            for method, url in CALL_PATTERN.findall(service.read_text(encoding="utf-8")):
                calls.add((method.upper(), normalize_path(url)))

        self.assertGreater(len(calls), 30)
        missing = sorted(call for call in calls if call not in backend)
        self.assertEqual(missing, [], f"The frontend calls routes that do not exist: {missing}")

    def test_legacy_endpoints_are_present(self) -> None:
        expected = {
            ("POST", "/api/token/login"),
            ("POST", "/api/token/refresh"),
            ("POST", "/api/token/verify"),
            ("POST", "/api/register"),
            ("POST", "/api/login/google"),
            ("PUT", "/api/users/verify/{}"),
            ("PATCH", "/api/users/verify/{}"),
            ("GET", "/api/me"),
            ("PUT", "/api/me"),
            ("PATCH", "/api/me"),
            ("PUT", "/api/me/password"),
            ("POST", "/api/password/reset/request"),
            ("GET", "/api/password/reset/verify/{}"),
            ("POST", "/api/password/reset/confirm/{}"),
            ("GET", "/api/geography/countries"),
            ("GET", "/api/geography/regions"),
            ("GET", "/api/structure/complexities"),
            ("GET", "/api/structure/sections/{}"),
            ("GET", "/api/structure/sections/{}/axes"),
            ("GET", "/api/structure/conditioners/{}/aggregated"),
            ("GET", "/api/ideologies"),
            ("GET", "/api/ideologies/tags"),
            ("GET", "/api/ideologies/religions"),
            ("GET", "/api/ideologies/{}"),
            ("GET", "/api/ideologies/{}/affinity"),
            ("GET", "/api/ideologies/{}/definitions/axis"),
            ("POST", "/api/ideologies/{}/definitions/axis/{}"),
            ("DELETE", "/api/ideologies/{}/definitions/axis/{}/delete"),
            ("GET", "/api/ideologies/{}/definitions/conditioner"),
            ("POST", "/api/ideologies/{}/definitions/conditioner/{}"),
            ("DELETE", "/api/ideologies/{}/definitions/conditioner/{}/delete"),
            ("POST", "/api/answers/axis/{}"),
            ("DELETE", "/api/answers/axis/{}/delete"),
            ("GET", "/api/answers/axis/{}/list"),
            ("POST", "/api/answers/conditioner/{}"),
            ("DELETE", "/api/answers/conditioner/{}/delete"),
            ("GET", "/api/answers/conditioner/{}/list"),
            ("GET", "/api/answers/completed/latest"),
            ("POST", "/api/answers/completed/generate"),
            ("GET", "/api/answers/completed/{}"),
            ("GET", "/api/answers/completed/{}/affinity"),
            ("POST", "/api/answers/completed/{}/copy"),
            ("GET", "/api/admin/stats"),
            ("GET", "/api/admin/audit"),
            ("POST", "/api/admin/tags"),
            ("DELETE", "/api/admin/tags/{}"),
            ("POST", "/api/admin/conditioners/{}/rules"),
        }

        backend = {
            (method.upper(), normalize_path(path))
            for path, operations in self.spec["paths"].items()
            for method in operations
            if method.upper() in HTTP_METHODS
        }

        missing = sorted(endpoint for endpoint in expected if endpoint not in backend)
        self.assertEqual(missing, [], f"Endpoints from the previous system are missing: {missing}")


if __name__ == "__main__":
    unittest.main()
