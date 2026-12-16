"""Tests for the Stage 3 tool layer (tools/).

Run:
    cd ~/workspace/projects/higgsfield-connector
    ~/workspace/projects/google-adk-python/.venv/bin/python -m unittest tests.test_tool_layer -v

Most tests mock subprocess/which and use temp dirs: no network, no real
tool launches. One real detect test runs against this machine and is
tolerant of missing tools (absent is a valid state, not a failure).
"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from tools import (  # noqa: E402
    ToolInfo,
    ToolNotFound,
    blender_python,
    detect_tools,
    forma_eval,
    godot_headless_check,
    run_command,
)


def fake_proc(stdout="", stderr="", returncode=0):
    return subprocess.CompletedProcess(args=[], returncode=returncode,
                                       stdout=stdout, stderr=stderr)


def make_exe(path: Path, content=b"#!/bin/sh\necho hi\n") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    path.chmod(0o755)
    return path


class DetectMockedTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        make_exe(self.root / "forma/node_modules/.bin/sculta-3d")
        make_exe(self.root / "godot/Godot_v4.8-stable_linux.x86_64")
        (self.root / "godot/Godot_v4.8-stable_linux.x86_64.zip").write_bytes(b"zip")
        make_exe(self.root / "blender-5.3.1-linux-x64/blender")

    def tearDown(self):
        self.tmp.cleanup()

    def _runner(self, argv, timeout):
        versions = {
            "sculta-3d": "sculta 0.4.7\n",
            "Godot_v4.8-stable_linux.x86_64": "4.8.stable.official.6b1d9928d\n",
            "blender": "Blender 5.3.1\n\tbuild date: 2026-12-08\n",
        }
        return fake_proc(stdout=versions.get(Path(argv[0]).name, "tool 1.2.3\n"))

    def test_detect_bundle_layout(self):
        tools = detect_tools(roots=[self.root], env={}, which=lambda _: None,
                             runner=self._runner)
        self.assertTrue(tools["forma"].found)
        self.assertEqual(tools["forma"].version, "sculta 0.4.7")
        self.assertEqual(tools["forma"].source, "bundle")
        self.assertTrue(tools["godot"].found)
        self.assertFalse(tools["godot"].path.endswith(".zip"))
        self.assertEqual(tools["godot"].version, "4.8.stable.official.6b1d9928d")
        self.assertTrue(tools["blender"].found)
        self.assertEqual(tools["blender"].version, "Blender 5.3.1")
        for name in ("forma", "godot", "blender"):
            self.assertIsNotNone(tools[name].size_bytes)
            self.assertIsNotNone(tools[name].install_size_bytes)
        # Optional engines absent = normal, not an error.
        self.assertFalse(tools["unity"].found)
        self.assertTrue(tools["unity"].optional)
        self.assertFalse(tools["unreal"].found)
        self.assertTrue(tools["unreal"].optional)

    def test_env_override_wins(self):
        custom = make_exe(self.root / "custom/my-blender")
        tools = detect_tools(roots=[self.root], env={"BLENDER_BIN": str(custom)},
                             which=lambda _: None, runner=self._runner)
        self.assertEqual(tools["blender"].path, str(custom))
        self.assertEqual(tools["blender"].source, "env")

    def test_missing_everything_and_npx_fallback(self):
        empty = Path(self.tmp.name) / "empty"
        empty.mkdir()
        tools = detect_tools(roots=[empty], env={},
                             which=lambda n: "/usr/bin/npx" if n == "npx" else None,
                             runner=self._runner)
        self.assertTrue(tools["forma"].found)
        self.assertEqual(tools["forma"].path, "npx:sculta-3d")
        self.assertIsNone(tools["forma"].version)  # never probed via npx
        for name in ("godot", "blender", "unity", "unreal"):
            self.assertFalse(tools[name].found)

    def test_no_probe_skips_runner(self):
        runner = mock.Mock(side_effect=AssertionError("must not run"))
        tools = detect_tools(roots=[self.root], env={}, which=lambda _: None,
                             runner=runner, probe=False)
        self.assertTrue(tools["blender"].found)
        self.assertIsNone(tools["blender"].version)

    def test_unity_presence_only_never_launched(self):
        make_exe(self.root / "unity-editors/6000.3.30f1/Editor/Unity")
        seen = []

        def runner(argv, timeout):
            seen.append(argv[0])
            return self._runner(argv, timeout)

        tools = detect_tools(roots=[self.root], env={}, which=lambda _: None,
                             runner=runner)
        self.assertTrue(tools["unity"].found)
        self.assertIsNone(tools["unity"].version)
        self.assertFalse(any("Unity" in p for p in seen))


class RunHelpersTest(unittest.TestCase):
    def _tools(self, **paths):
        return {name: ToolInfo(name=name, found=bool(p), path=p)
                for name, p in paths.items()}

    def test_run_command_timeout(self):
        def runner(argv, timeout):
            raise subprocess.TimeoutExpired(cmd=argv, timeout=timeout)
        result = run_command(["sleep", "99"], timeout=0.1, runner=runner)
        self.assertTrue(result.timed_out)
        self.assertFalse(result.ok)
        self.assertIsNone(result.returncode)

    def test_run_command_missing_binary(self):
        result = run_command(["/nonexistent/definitely-not-here"], timeout=5)
        self.assertFalse(result.ok)
        self.assertIsNone(result.returncode)
        self.assertTrue(result.stderr)

    def test_forma_eval_argv(self):
        seen = {}

        def runner(argv, timeout):
            seen["argv"] = argv
            return fake_proc(stdout="OK")
        tools = self._tools(forma="/x/sculta-3d")
        result = forma_eval("part = box(1,1,1)", "/tmp/out.glb",
                            tools=tools, runner=runner)
        self.assertTrue(result.ok)
        self.assertEqual(seen["argv"],
                         ["/x/sculta-3d", "eval", "--strict",
                          "--out", "/tmp/out.glb", "-"])

    def test_forma_eval_npx_argv(self):
        seen = {}

        def runner(argv, timeout):
            seen["argv"] = argv
            return fake_proc(stdout="OK")
        tools = self._tools(forma="npx:sculta-3d")
        forma_eval("part = box(1,1,1)", "/tmp/out.stl", tools=tools,
                   runner=runner, strict=False)
        self.assertEqual(seen["argv"][:3], ["npx", "-y", "sculta-3d"])
        self.assertNotIn("--strict", seen["argv"])

    def test_blender_and_godot_argv(self):
        calls = []

        def runner(argv, timeout):
            calls.append(argv)
            return fake_proc()
        tools = self._tools(blender="/x/blender", godot="/x/godot")
        blender_python("/tmp/s.py", tools=tools, runner=runner,
                       extra_args=("/tmp/out.glb",))
        godot_headless_check("/tmp/proj", tools=tools, runner=runner)
        self.assertEqual(calls[0], ["/x/blender", "-b", "--python", "/tmp/s.py",
                                    "--", "/tmp/out.glb"])
        self.assertEqual(calls[1], ["/x/godot", "--headless", "--editor",
                                    "--path", "/tmp/proj", "--import", "--quit"])

    def test_missing_tool_raises(self):
        tools = self._tools(blender=None)
        with self.assertRaises(ToolNotFound):
            blender_python("/tmp/s.py", tools=tools, runner=lambda a, t: fake_proc())


class RealDetectTest(unittest.TestCase):
    """Real machine detect; tolerant of any tool being absent."""

    def test_real_detect_shape(self):
        tools = detect_tools()
        self.assertEqual(set(tools),
                         {"forma", "godot", "blender", "unity", "unreal"})
        for name, info in tools.items():
            self.assertIsInstance(info, ToolInfo)
            d = info.to_dict()
            self.assertEqual(d["name"], name)
            if info.found and info.path and not info.path.startswith("npx:"):
                self.assertTrue(os.path.isfile(info.path),
                                f"{name} path does not exist: {info.path}")
                self.assertGreater(info.size_bytes, 0)


if __name__ == "__main__":
    unittest.main()
