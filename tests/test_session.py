"""Offline checks for the launcher protocol and its permission gates."""
import runpy
import unittest
from pathlib import Path
from unittest.mock import Mock

Session = runpy.run_path(str(Path(__file__).resolve().parents[1] / "TemporaryCodex.pyw"))["Session"]


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.session = Session.__new__(Session)
        self.session.folder = "project"
        self.session.edit = False
        self.session.send = Mock()
        self.reply = dict(thread=dict(id="one", ephemeral=True), model="test",
                          sandbox=dict(type="readOnly"), approvalPolicy="never")
        self.account = {}
        self.session.rpc = Mock(side_effect=lambda method, **kw: {
            "thread/start": self.reply, "account/read": self.account
        }.get(method))

    def test_default_permissions(self):
        self.assertEqual(self.session.start(), "test")
        self.session.rpc.assert_called_with("thread/start", cwd="project",
            ephemeral=True, approvalPolicy="never", sandbox="read-only")

    def test_rejects_persistent_thread(self):
        for change in [dict(ephemeral=False), dict(ephemeral=None), dict(path="saved")]:
            with self.subTest(change=change):
                self.reply["thread"] = dict({"id": "one", "ephemeral": True}, **change)
                with self.assertRaisesRegex(RuntimeError, "Temporary mode"):
                    self.session.start()

    def test_rejects_excess_permissions(self):
        self.reply["sandbox"]["type"] = "workspaceWrite"
        with self.assertRaises(RuntimeError):
            self.session.start()

    def test_rejects_unexpected_approval_policy(self):
        self.reply["approvalPolicy"] = "on-request"
        with self.assertRaises(RuntimeError):
            self.session.start()

    def test_edit_requires_matching_grant(self):
        self.session.edit = True
        with self.assertRaises(RuntimeError):
            self.session.start()
        self.reply["sandbox"]["type"] = "workspaceWrite"
        self.session.start()
        self.assertEqual(self.session.rpc.call_args.kwargs["sandbox"], "workspace-write")

    def test_signed_out_blocks_prompt(self):
        self.session.start()
        self.account["requiresOpenaiAuth"] = True
        with self.assertRaisesRegex(RuntimeError, "Sign into"):
            list(self.session.turn("private"))
        self.assertEqual(self.session.rpc.call_args.args[0], "account/read")

    def test_followups_use_one_thread_and_ignore_other_threads(self):
        self.session.start()
        for prompt in ["first", "second"]:
            self.session.next = Mock(side_effect=[
                dict(method="item/completed", params=dict(threadId=tid,
                    item=dict(type="agentMessage", text=tid))) for tid in ["other", "one"]
            ] + [dict(method="turn/completed", params=dict(threadId="one",
                      turn=dict(status="completed")))])
            self.assertEqual(list(self.session.turn(prompt)), ["one"])
            args = self.session.rpc.call_args.kwargs
            self.assertEqual(args["threadId"], "one")
            self.assertEqual(args["input"][0]["text"], prompt)

class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        from contextlib import ExitStack
        from unittest.mock import patch

        stack = ExitStack()
        self.addCleanup(stack.close)
        self.binary = Session.__init__.__globals__["binary"]
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.shell = Mock()
        stack.enter_context(patch.dict(self.binary.__globals__, shell=self.shell))
        stack.enter_context(patch.dict("os.environ", CODEX_ELECTRON_RESOURCES_PATH=str(self.root)))

    def test_registered_app_takes_priority(self):
        self.shell.return_value = str(self.root)
        exe = self.root / "app/resources/codex.exe"
        exe.parent.mkdir(parents=True)
        exe.touch()
        (self.root / "codex.exe").touch()
        self.assertEqual(self.binary(), exe)

    def test_resources_fallback(self):
        import subprocess
        self.shell.side_effect = subprocess.CalledProcessError(1, "powershell")
        exe = self.root / "codex.exe"
        exe.touch()
        self.assertEqual(self.binary(), exe)

    def test_missing_installation(self):
        self.shell.return_value = ""
        with self.assertRaisesRegex(RuntimeError, "Cannot locate"):
            self.binary()
