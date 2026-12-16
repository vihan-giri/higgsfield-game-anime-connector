"""Tool layer: detect and run Forma/Sculta, Godot, Blender (+ optional
Unity/Unreal) for the Higgsfield free connector. Stage 3.

Anti-fake contract: a tool is only reported ``found`` when an executable
file actually exists on disk (or, for Forma, when ``npx`` is present and
the package can be fetched on first run -- that case is labelled as such
and its version is NOT probed, because probing would trigger a download).
Versions come from running the binary, never from assumptions.

No secrets, no network calls in this module. Downloads live in
``scripts/fetch-tools.sh`` / ``.ps1``; binaries never enter the repo.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Mapping, Optional, Sequence

# Runner signature: (argv, timeout_seconds) -> CompletedProcess-like object
# with .returncode, .stdout, .stderr. Injectable for tests.
Runner = Callable[[Sequence[str], float], "subprocess.CompletedProcess[str]"]


class ToolNotFound(RuntimeError):
    """Raised when a run helper is asked to use a tool that is not present."""


@dataclass
class ToolInfo:
    name: str                       # forma | godot | blender | unity | unreal
    found: bool
    path: Optional[str] = None      # executable path (or "npx:sculta-3d")
    version: Optional[str] = None   # first version-looking line, if probed
    size_bytes: Optional[int] = None          # executable file size
    install_size_bytes: Optional[int] = None  # whole install dir, when cheap/safe
    source: Optional[str] = None    # env | bundle | path | npx
    optional: bool = False
    notes: str = ""

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "found": self.found,
            "path": self.path,
            "version": self.version,
            "size_bytes": self.size_bytes,
            "install_size_bytes": self.install_size_bytes,
            "source": self.source,
            "optional": self.optional,
            "notes": self.notes,
        }


@dataclass
class RunResult:
    argv: list
    returncode: Optional[int]
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False

    @property
    def ok(self) -> bool:
        return self.returncode == 0 and not self.timed_out


def _default_runner(argv: Sequence[str], timeout: float) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(
        list(argv), capture_output=True, text=True, timeout=timeout, check=False
    )


def run_command(
    argv: Sequence[str],
    timeout: float = 120.0,
    runner: Optional[Runner] = None,
) -> RunResult:
    """Run a command with a hard timeout; never raise on non-zero exit."""
    runner = runner or _default_runner
    try:
        proc = runner(list(argv), timeout)
    except subprocess.TimeoutExpired as exc:
        return RunResult(
            argv=list(argv),
            returncode=None,
            stdout=(exc.stdout or "") if isinstance(exc.stdout, str) else "",
            stderr=(exc.stderr or "") if isinstance(exc.stderr, str) else "",
            timed_out=True,
        )
    except OSError as exc:  # missing binary, permission, ...
        return RunResult(argv=list(argv), returncode=None, stderr=str(exc))
    return RunResult(
        argv=list(argv),
        returncode=proc.returncode,
        stdout=proc.stdout or "",
        stderr=proc.stderr or "",
    )


# --------------------------------------------------------------------------
# Detection
# --------------------------------------------------------------------------

_ENV_VARS = {
    "forma": ("FORMA_BIN", "SCULTA_BIN"),
    "godot": ("GODOT_BIN",),
    "blender": ("BLENDER_BIN",),
    "unity": ("UNITY_BIN", "UNITY_EDITOR"),
    "unreal": ("UNREAL_BIN", "UE_EDITOR"),
}

_PATH_NAMES = {
    "forma": ("sculta-3d", "forma-3d", "sculta", "forma"),
    "godot": ("godot", "Godot"),
    "blender": ("blender",),
    "unity": ("Unity",),          # editor binary; the `unity` CLI is not the editor
    "unreal": ("UnrealEditor", "UE4Editor"),
}

# Glob patterns (relative to a tools root) for bundle installs, newest first
# after sorting in reverse. Fetch scripts install into these layouts.
_BUNDLE_GLOBS = {
    "forma": (
        "forma/node_modules/.bin/sculta-3d",
        "forma/node_modules/.bin/forma-3d",
        "sculta/node_modules/.bin/sculta-3d",
        "forma/sculta-3d",
        "forma/forma-3d",
        "forma/sculta",
        "forma/forma",
    ),
    "godot": ("godot/Godot_v*-stable_linux.*", "godot/Godot_v*-stable_win*.exe",
              "godot/godot", "godot/Godot*"),
    "blender": ("blender-*/blender", "blender/blender", "blender-*/blender.exe"),
    "unity": ("unity-editors/*/Editor/Unity", "unity-editors/*/Editor/Unity.exe"),
    "unreal": ("unreal*/Engine/Binaries/Linux/UnrealEditor",
               "unreal*/Engine/Binaries/Win64/UnrealEditor.exe"),
}

_VERSION_ARGS = {
    "forma": ("version",),
    "godot": ("--version",),
    "blender": ("--version",),
    "unity": ("-version",),
    "unreal": ("-version",),
}

# Install-dir size is walked only for these (Unity/Unreal installs are
# many GB and walking them on every detect is wasteful; size stays None).
_WALK_INSTALL_SIZE = {"forma", "godot", "blender"}


def default_roots(env: Mapping[str, str]) -> list:
    roots = []
    override = env.get("HIGGSFIELD_TOOLS_DIR")
    if override:
        roots.append(Path(override).expanduser())
    roots.append(Path.home() / "workspace" / "tools")   # this project's layout
    roots.append(Path.cwd() / "bundle" / "tools")       # shipped bundle layout
    roots.append(Path.cwd() / "tools-bundle")
    seen, out = set(), []
    for r in roots:
        if str(r) not in seen:
            seen.add(str(r))
            out.append(r)
    return out


def _is_executable(p: Path) -> bool:
    return p.is_file() and os.access(p, os.X_OK)


def _dir_size(path: Path) -> Optional[int]:
    total = 0
    try:
        for dirpath, _dirnames, filenames in os.walk(path, followlinks=False):
            for name in filenames:
                fp = Path(dirpath) / name
                try:
                    if not fp.is_symlink():
                        total += fp.stat().st_size
                except OSError:
                    continue
    except OSError:
        return None
    return total


def _install_dir(name: str, exe: Path) -> Optional[Path]:
    # forma: .../forma/node_modules/.bin/sculta-3d -> .../forma
    if name == "forma" and exe.parent.name == ".bin":
        return exe.parent.parent.parent
    return exe.parent


_VERSION_RE = re.compile(r"\d+\.\d+(?:\.\d+)?(?:[-.][0-9A-Za-z]+)*")


def _probe_version(name: str, exe: str, runner: Runner, timeout: float) -> Optional[str]:
    result = run_command([exe, *_VERSION_ARGS[name]], timeout=timeout, runner=runner)
    text = (result.stdout or "") + "\n" + (result.stderr or "")
    for line in text.splitlines():
        line = line.strip()
        if line and _VERSION_RE.search(line):
            return line[:120]
    return None


def _find_one(
    name: str,
    roots: Sequence[Path],
    env: Mapping[str, str],
    which: Callable[[str], Optional[str]],
) -> tuple:
    """Return (path, source) or (None, None)."""
    for var in _ENV_VARS[name]:
        value = env.get(var)
        if value and _is_executable(Path(value).expanduser()):
            return str(Path(value).expanduser()), "env"
    for root in roots:
        if not root.is_dir():
            continue
        for pattern in _BUNDLE_GLOBS[name]:
            matches = sorted(
                (p for p in root.glob(pattern) if _is_executable(p)),
                key=lambda p: str(p),
                reverse=True,  # newest versioned dir first, lexicographically
            )
            # Godot zip must not win over the extracted binary.
            matches = [p for p in matches if p.suffix != ".zip"]
            if matches:
                return str(matches[0]), "bundle"
    for candidate in _PATH_NAMES[name]:
        found = which(candidate)
        if found:
            return found, "path"
    return None, None


def detect_tools(
    roots: Optional[Sequence[Path]] = None,
    env: Optional[Mapping[str, str]] = None,
    which: Optional[Callable[[str], Optional[str]]] = None,
    runner: Optional[Runner] = None,
    probe: bool = True,
    probe_timeout: float = 30.0,
) -> dict:
    """Detect forma/godot/blender/unity/unreal.

    Returns {name: ToolInfo}. Unity/Unreal are optional add-ons: absent is
    a normal state, never an error. With probe=True each found binary is
    run once for its version (Forma via npx is never probed: that would
    download the package as a side effect of detection).
    """
    env = os.environ if env is None else env
    which = shutil.which if which is None else which
    runner = runner or _default_runner
    roots = list(roots) if roots is not None else default_roots(env)

    tools: dict = {}
    for name in ("forma", "godot", "blender", "unity", "unreal"):
        optional = name in ("unity", "unreal")
        path, source = _find_one(name, roots, env, which)
        if path is None and name == "forma" and which("npx"):
            tools[name] = ToolInfo(
                name=name, found=True, path="npx:sculta-3d", source="npx",
                notes="Not installed locally; `npx -y sculta-3d` fetches it "
                      "on first run (needs Node.js + network once). "
                      "Version not probed to avoid a download side effect.",
            )
            continue
        if path is None:
            tools[name] = ToolInfo(
                name=name, found=False, optional=optional,
                notes=("Optional add-on; user-installed only, never bundled."
                       if optional else
                       "Not found. Run scripts/fetch-tools.sh (or .ps1)."),
            )
            continue
        exe = Path(path)
        try:
            size = exe.stat().st_size
        except OSError:
            size = None
        install_size = None
        if name in _WALK_INSTALL_SIZE:
            install_dir = _install_dir(name, exe)
            if install_dir is not None:
                install_size = _dir_size(install_dir)
        version = None
        # Never probe Unity/Unreal editors for a version: launching them is
        # heavy and can trigger licence/first-run flows. Presence only.
        if probe and name not in ("unity", "unreal"):
            version = _probe_version(name, path, runner, probe_timeout)
        tools[name] = ToolInfo(
            name=name, found=True, path=path, version=version,
            size_bytes=size, install_size_bytes=install_size,
            source=source, optional=optional,
            notes=("Presence only; editor not launched for version probe."
                   if optional else ""),
        )
    return tools


# --------------------------------------------------------------------------
# Run helpers (each returns RunResult; verify artifacts by file existence)
# --------------------------------------------------------------------------

def _require(tools: Mapping[str, ToolInfo], name: str) -> ToolInfo:
    info = tools.get(name)
    if info is None or not info.found or not info.path:
        raise ToolNotFound(
            f"{name} not found; run scripts/fetch-tools.sh first "
            f"(see docs/BUNDLES.md)"
        )
    return info


def forma_argv(info: ToolInfo) -> list:
    if info.path == "npx:sculta-3d":
        return ["npx", "-y", "sculta-3d"]
    return [info.path]


def forma_eval(
    script: str,
    out_path: str,
    tools: Optional[Mapping[str, ToolInfo]] = None,
    timeout: float = 120.0,
    runner: Optional[Runner] = None,
    strict: bool = True,
) -> RunResult:
    """Evaluate a Forma/Sculta-Pipe script and export a mesh (GLB/STL/...).

    The script is passed on stdin. Caller must verify ``out_path`` exists
    and is non-empty before claiming success (anti-fake rule).
    """
    tools = tools if tools is not None else detect_tools()
    info = _require(tools, "forma")
    argv = forma_argv(info) + ["eval"]
    if strict:
        argv.append("--strict")
    argv += ["--out", out_path, "-"]

    def stdin_runner(a, t):
        return subprocess.run(a, input=script, capture_output=True, text=True,
                              timeout=t, check=False)

    return run_command(argv, timeout=timeout, runner=runner or stdin_runner)


def blender_python(
    script_path: str,
    tools: Optional[Mapping[str, ToolInfo]] = None,
    timeout: float = 600.0,
    runner: Optional[Runner] = None,
    extra_args: Sequence[str] = (),
) -> RunResult:
    """Run Blender headless: blender -b --python <script> [-- <extra>]."""
    tools = tools if tools is not None else detect_tools()
    info = _require(tools, "blender")
    argv = [info.path, "-b", "--python", script_path]
    if extra_args:
        argv += ["--", *extra_args]
    return run_command(argv, timeout=timeout, runner=runner)


def godot_headless_check(
    project_dir: str,
    tools: Optional[Mapping[str, ToolInfo]] = None,
    timeout: float = 300.0,
    runner: Optional[Runner] = None,
) -> RunResult:
    """Import assets and open the project headless, then quit.

    Uses --editor --import --quit: plain `--headless --quit` on a project
    with no main scene exits non-zero ("no main scene defined"), which is
    a project state, not an engine failure.
    """
    tools = tools if tools is not None else detect_tools()
    info = _require(tools, "godot")
    argv = [info.path, "--headless", "--editor", "--path", project_dir,
            "--import", "--quit"]
    return run_command(argv, timeout=timeout, runner=runner)


__all__ = [
    "ToolInfo", "RunResult", "ToolNotFound", "detect_tools", "run_command",
    "forma_argv", "forma_eval", "blender_python", "godot_headless_check",
    "default_roots",
]
