import os
import unittest
from unittest.mock import Mock, patch

from app.services.local_ats_worker import BACKEND_ROOT, LocalATSWorkerSupervisor


class LocalATSWorkerSupervisorTests(unittest.TestCase):
    @patch.dict(os.environ, {"APP_ENV": "development", "LOCAL_ATS_WORKER_ENABLED": "false"}, clear=True)
    @patch("app.services.local_ats_worker.subprocess.Popen")
    def test_disabled_worker_does_not_spawn(self, popen):
        supervisor = LocalATSWorkerSupervisor()

        self.assertFalse(supervisor.start())
        popen.assert_not_called()

    @patch.dict(os.environ, {"APP_ENV": "production", "LOCAL_ATS_WORKER_ENABLED": "true"}, clear=True)
    @patch("app.services.local_ats_worker.subprocess.Popen")
    def test_production_never_starts_local_worker(self, popen):
        supervisor = LocalATSWorkerSupervisor()

        self.assertFalse(supervisor.start())
        popen.assert_not_called()

    @patch.dict(
        os.environ,
        {
            "APP_ENV": "development",
            "LOCAL_ATS_WORKER_ENABLED": "true",
            "LOCAL_ATS_WORKER_INTERVAL_SECONDS": "3",
            "LOCAL_ATS_WORKER_BATCH_SIZE": "7",
            "DATABASE_URL": "postgresql+psycopg://test:test@localhost:5432/test",
        },
        clear=True,
    )
    @patch("app.services.local_ats_worker.subprocess.Popen")
    def test_enabled_development_starts_worker_with_configured_options(self, popen):
        process = Mock()
        process.pid = 1234
        process.poll.return_value = None
        popen.return_value = process
        supervisor = LocalATSWorkerSupervisor()

        self.assertTrue(supervisor.start())
        command = popen.call_args.args[0]
        self.assertIn("--interval", command)
        self.assertEqual(command[command.index("--interval") + 1], "3.0")
        self.assertEqual(command[command.index("--batch-size") + 1], "7")
        self.assertEqual(popen.call_args.kwargs["env"]["APP_ENV"], "development")
        self.assertEqual(popen.call_args.kwargs["cwd"], str(BACKEND_ROOT))

    @patch.dict(
        os.environ,
        {
            "APP_ENV": "development",
            "LOCAL_ATS_WORKER_ENABLED": "true",
            "DATABASE_URL": "postgresql+psycopg://test:test@localhost:5432/test",
        },
        clear=True,
    )
    @patch("app.services.local_ats_worker.subprocess.Popen")
    def test_stop_terminates_running_worker(self, popen):
        process = Mock()
        process.pid = 1234
        process.poll.return_value = None
        popen.return_value = process
        supervisor = LocalATSWorkerSupervisor()
        supervisor.start()

        supervisor.stop()

        process.terminate.assert_called_once()
        process.wait.assert_called_once_with(timeout=10)
        self.assertIsNone(supervisor.process)

    @patch.dict(
        os.environ,
        {
            "APP_ENV": "development",
            "LOCAL_ATS_WORKER_ENABLED": "true",
            "LOCAL_ATS_WORKER_INTERVAL_SECONDS": "0",
        },
        clear=True,
    )
    @patch("app.services.local_ats_worker.subprocess.Popen")
    def test_invalid_interval_fails_before_spawning(self, popen):
        supervisor = LocalATSWorkerSupervisor()

        with self.assertRaisesRegex(RuntimeError, "at least 1"):
            supervisor.start()
        popen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
