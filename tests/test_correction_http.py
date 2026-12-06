"""Exercise the correction loop through the real local HTTP boundary."""

import unittest

import test_workflow_http as http_support


class CorrectionHTTPTest(unittest.TestCase):
    # Reuse the isolated server lifecycle without duplicating its workflow tests.
    setUp = http_support.WorkflowHTTPTest.setUp
    start_server = http_support.WorkflowHTTPTest.start_server
    stop_server = http_support.WorkflowHTTPTest.stop_server
    server_error = http_support.WorkflowHTTPTest.server_error
    request = http_support.WorkflowHTTPTest.request

    def test_return_and_record_resubmission_survive_restart(self):
        path = "/api/cases/3/transition"
        request = {
            "version": 0,
            "action": "return_for_correction",
            "reason": "विलेख का स्पष्ट अंश आवश्यक है।",
        }
        self.assertEqual(self.request(path, request)[0], 401)
        self.assertEqual(
            self.request(
                "/api/login", {"username": "tester", "password": "test-only-password"}
            )[0],
            200,
        )
        status, returned = self.request(path, request)
        self.assertEqual(status, 200)
        self.assertEqual(returned["case"]["status"], "returned_correction")
        self.assertEqual(returned["case"]["version"], 1)
        self.assertEqual(returned["events"][-1]["action"], "return_for_correction")
        self.assertIn(request["reason"], returned["events"][-1]["detail"])

        # A stale request and a missing explanation must not modify the case.
        self.assertEqual(self.request(path, request)[0], 409)
        self.assertEqual(
            self.request(
                path, {"version": 1, "action": "record_resubmission", "reason": " "}
            )[0],
            400,
        )
        self.assertEqual(self.request("/api/cases/3")[1], returned)

        self.stop_server()
        self.start_server()
        self.assertEqual(self.request("/api/cases/3")[0], 401)
        self.assertEqual(
            self.request(
                "/api/login", {"username": "tester", "password": "test-only-password"}
            )[0],
            200,
        )
        self.assertEqual(self.request("/api/cases/3")[1], returned)
        status, resumed = self.request(
            path,
            {
                "version": 1,
                "action": "record_resubmission",
                "reason": "संशोधित अंश प्राप्त होने की जानकारी दर्ज।",
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(resumed["case"]["status"], "inquiry")
        self.assertEqual(resumed["case"]["version"], 2)
        self.assertEqual(resumed["events"][-1]["action"], "record_resubmission")
        self.assertEqual(len(resumed["events"]), len(returned["events"]) + 1)

        self.stop_server()
        self.start_server()
        self.request(
            "/api/login", {"username": "tester", "password": "test-only-password"}
        )
        self.assertEqual(self.request("/api/cases/3")[1], resumed)


if __name__ == "__main__":
    unittest.main()
