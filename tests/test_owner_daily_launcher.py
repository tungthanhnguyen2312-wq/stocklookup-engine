"""M1_LIVE_ACCEPTANCE_CORRECTIVE_V1 -- Desktop Owner Daily launcher (tools/run_owner_daily.ps1 -> owner_daily_host.py).

Under Windows PowerShell 5.1 the launcher combined ``$ErrorActionPreference = 'Stop'`` with
``& $python ... 2>&1 | Tee-Object``: the first native stderr line became a terminating
NativeCommandError that killed run_owner_daily.py before it could write its result file or
journal FAILED (the 2026-09-24 acquisition failure). These tests run the REAL launcher under
powershell.exe against a harmless fixture entry script -- no Daily, no provider, no network.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

LAUNCHER = Path(__file__).resolve().parents[1] / "tools" / "run_owner_daily.ps1"
POWERSHELL = shutil.which("powershell.exe") if os.name == "nt" else None
windows_powershell = pytest.mark.skipif(POWERSHELL is None, reason="needs Windows PowerShell 5.1 (the real launcher host)")

HANDOFF_FIXTURE = r'''
import ctypes, json, os, sys
from pathlib import Path
sys.path.insert(0, REPO_ROOT)
from tools import run_owner_daily as owner
args = sys.argv[1:]
result = Path(args[args.index('--result-path') + 1])
state = result.with_suffix('.old.json')
mode = MODE
if mode == 'missing': sys.exit(75)
if mode == 'invalid':
    Path(os.environ[owner.RELAUNCH_PATH_ENV]).write_text(json.dumps({'head':'a'*40,'environment':{'PATH':'injected'}}))
    sys.exit(75)
def workflow(**kwargs):
    if not os.environ.get(owner.CODE_HEAD_ENV):
        state.write_text(json.dumps({'pid':os.getpid(),'run_id':kwargs['telemetry'].run_id}))
        if mode == 'launch_failure': Path(os.environ['STOCK_LOOKUP_PYTHON']).unlink()
        print('OLD_STDOUT', flush=True)
        print('OLD_STDERR', file=sys.stderr, flush=True)
        raise owner.ProducerCodeAdvanced('a'*40)
    old = json.loads(state.read_text())
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.restype = ctypes.c_void_p
    kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel.OpenProcess(0x100000, False, old['pid'])
    if handle:
        try: assert kernel.WaitForSingleObject(handle, 0) == 0, 'old owner still alive at admission'
        finally: kernel.CloseHandle(handle)
    assert old['run_id'] == kwargs['telemetry'].run_id
    assert os.environ[owner.CODE_HEAD_ENV] == 'a'*40
    print('SINGLE_OWNER_AT_ADMISSION', flush=True)
    print('NEW_STDOUT', flush=True)
    print('NEW_STDERR', file=sys.stderr, flush=True)
    if mode == 'repeat': raise owner.ProducerCodeAdvanced('b'*40)
    return {'status':'PASS' if mode == 'pass' else 'PARTIAL', 'session':'2026-10-27'}
owner.run_workflow = workflow
owner._auto_resumable_session = lambda *a, **k: None
sys.exit(owner.main(args))
'''


@windows_powershell
@pytest.mark.parametrize('mode,exit_code', [('pass',0), ('partial',3), ('missing',1), ('invalid',1), ('repeat',1), ('launch_failure',1)])
def test_sequential_handoff_waits_for_old_owner_and_preserves_streams(tmp_path, mode, exit_code):
    entry = tmp_path / 'handoff.py'
    entry.write_text(HANDOFF_FIXTURE.replace('REPO_ROOT', repr(str(LAUNCHER.parent.parent))).replace('MODE', repr(mode)), encoding='utf-8')
    logs = tmp_path / 'logs'
    environment = dict(os.environ)
    if mode == 'launch_failure':
        python_wrapper = tmp_path / 'python-fixture.ps1'
        python_wrapper.write_text("& '" + sys.executable.replace("'", "''") + "' @args\nexit $LASTEXITCODE\n")
        environment['STOCK_LOOKUP_PYTHON'] = str(python_wrapper)
    completed = subprocess.run([POWERSHELL, '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
        '-File', str(LAUNCHER), '-EntryScript', str(entry), '-LogDirectory', str(logs), '-NoPause', '-Diagnostic'],
        capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60, env=environment)
    assert completed.returncode == exit_code, completed.stdout + completed.stderr
    assert list(logs.glob('*.result.json')), completed.stdout + completed.stderr
    result = json.loads(next(logs.glob('*.result.json')).read_text(encoding='utf-8'))
    log = _log_text(logs)
    if mode in {'pass', 'partial', 'repeat'}:
        assert 'SINGLE_OWNER_AT_ADMISSION' in log
        assert all(log.count(s) == 1 for s in ('OLD_STDOUT', 'OLD_STDERR', 'NEW_STDOUT', 'NEW_STDERR'))
        assert log.count('OWNER_DAILY_PRESENTATION=') == 1
        assert log.count('STATUS: PRODUCER_CODE_ADVANCED_RELAUNCH') == 1
    if mode in {'missing', 'invalid', 'repeat', 'launch_failure'}:
        assert result['status'] == 'FAILED'
        assert 'RELAUNCH_FAILED' in result['reason']

FIXTURE = r'''
import json, sys, time
args = sys.argv[1:]
result_path = args[args.index("--result-path") + 1]
mode = MODE
if mode.startswith("host_"):
    with open(result_path, "w", encoding="utf-8") as fh:
        json.dump({"status": "FAILED", "failed_step": "Host preflight",
                   "reason": "OWNER_DAILY_HOST_PREFLIGHT_" + mode[5:].upper(),
                   "hint": "Close browsers / IDEs / unrelated Python workloads. Re-run host preflight; launch Daily alone only when READY."}, fh)
    sys.exit(1)
if mode in {"presentation", "phase2", "detached"}:
    print("RAW_HELPER_COMMAND --artifact-hash hidden", flush=True)
    print("OWNER_DAILY_PRESENTATION=" + json.dumps({"session": "2026-10-02", "phase_estimates": {"2": 600}}), flush=True)
    names = ["Repository preflight", "Canonical Daily", "Daily completion verification", "Producer state publication",
             "Dashboard publication", "AI handoff build", "Remote verification", "Personal Action Center", "Open owner view"]
    labels = ["Kiểm tra kho mã & môi trường", "Chạy Daily chuẩn", "Xác minh hoàn tất Daily", "Công bố trạng thái Producer",
              "Công bố Dashboard", "Tạo gói bàn giao AI", "Xác minh từ xa", "Trung tâm Hành động Cá nhân", "Mở màn hình dành cho chủ sở hữu"]
    for index, label in enumerate(labels, 1):
        for status, state in (("BEGIN", "ĐANG CHẠY"), ("END", "XONG")):
            print("OWNER_DAILY_PROGRESS=" + json.dumps({"phase_index": index, "owner_phase": True,
                "status": status, "phase_state": state, "phase_label": label, "phase_elapsed_seconds": 1,
                "owner_line": "POSITION_COUPLED_STRING_MUST_NOT_BE_USED"}, ensure_ascii=False), flush=True)
    if mode in {"phase2", "detached"}:
        sys.path.insert(0, REPO_ROOT)
        from stocklookup_core.acquisition.owner_daily_progress import OwnerDailyProgress, CanonicalCheckpointProgress
        emitter = OwnerDailyProgress(None)
        checkpoints = CanonicalCheckpointProgress(emitter.callback())
        checkpoints.begin()
        for _ in range(2): checkpoints.finish()
        emitter.emit(phase_index=2, component="DNSE", status="REUSED")
        for _ in range(11): checkpoints.finish()
        print("OWNER_DAILY_PROGRESS=malformed", flush=True)
        for bad in ({"phase_index": "invalid"}, {"phase_index": 99}, None):
            print("OWNER_DAILY_PROGRESS=" + json.dumps(bad), flush=True)
    if mode == "detached":
        from tools import run_owner_daily as owner
        # Exercise the REAL detached helper creation path with a noisy nested process.
        # No real GUI/default association is opened by this harmless fixture.
        owner.OWNER_VIEW_HELPER = "import subprocess,sys; print('node-compile-cache'); print('DEP0169 url.parse()',file=sys.stderr); subprocess.run([sys.executable,'-c',\"print('Unknown channel: agentHostClient')\"]); "
        assert owner.open_action_center_view("unused.md")["status"] == "READY"
    with open(result_path, "w", encoding="utf-8") as fh:
        json.dump({"status": "PASS", "session": "2026-10-02", "telemetry": {"elapsed_seconds": 91}}, fh)
    sys.exit(0)
if mode == "stderr_flood":
    for i in range(3000):
        print(f"FLOOD_STDERR_{i:04d}", file=sys.stderr, flush=True)
    print("FLOOD_DONE", flush=True)
    sys.exit(0)
print("FIXTURE_STDOUT_1 before stderr", flush=True)
time.sleep(0.3)
print("FIXTURE_STDERR_1 expected native error text", file=sys.stderr, flush=True)
time.sleep(0.3)
print("FIXTURE_STDOUT_2 after stderr", flush=True)
if mode == "fail_with_result":
    with open(result_path, "w", encoding="utf-8") as fh:
        json.dump({"status": "FAILED", "failed_step": "Fixture step", "reason": "FIXTURE_EXPECTED_FAILURE"}, fh)
    sys.exit(3)
if mode == "pass":
    with open(result_path, "w", encoding="utf-8") as fh:
        json.dump({"status": "PASS", "session": "2026-09-24", "daily_status": "COMPLETED"}, fh)
    sys.exit(0)
if mode == "partial":
    with open(result_path, "w", encoding="utf-8") as fh:
        json.dump({"status": "PARTIAL", "session": "2026-10-02", "resume_completed_session": True,
                   "action_center": {"status": "PARTIAL", "reason": "OWNER_PROFILE_UNAVAILABLE"}}, fh)
    sys.exit(3)
sys.exit(7)  # crash_without_result
'''


def _run_launcher(tmp_path: Path, mode: str) -> tuple[subprocess.CompletedProcess, Path]:
    entry = tmp_path / f"fixture_{mode}.py"
    entry.write_text(FIXTURE.replace("MODE", repr(mode)).replace("REPO_ROOT", repr(str(LAUNCHER.parent.parent))), encoding="utf-8")
    logs = tmp_path / "logs"
    completed = subprocess.run(
        [POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(LAUNCHER),
         "-EntryScript", str(entry), "-LogDirectory", str(logs), "-NoPause",
         *([] if mode in {"presentation", "phase2", "detached"} or mode.startswith("host_") else ["-Diagnostic"])],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
    )
    return completed, logs


def _log_text(logs: Path) -> str:
    [log] = list(logs.glob("stock_lookup_daily_*.log"))
    raw = log.read_bytes()
    return raw.decode("utf-16") if raw[:2] == b"\xff\xfe" else raw.decode("utf-8")


@windows_powershell
def test_native_stderr_no_longer_kills_the_orchestrator_and_the_exit_code_is_preserved(tmp_path):
    completed, logs = _run_launcher(tmp_path, "fail_with_result")
    out = completed.stdout
    assert completed.returncode == 3, out + completed.stderr
    lines = ["FIXTURE_STDOUT_1 before stderr", "FIXTURE_STDERR_1 expected native error text", "FIXTURE_STDOUT_2 after stderr"]
    # Parent survived the stderr line: the later stdout line and the child's own result file exist.
    assert [line for line in out.splitlines() if line.startswith("FIXTURE_")] == lines
    assert "NativeCommandError" not in out + completed.stderr
    assert json.loads(next(logs.glob("*.result.json")).read_text(encoding="utf-8"))["status"] == "FAILED"
    # The wrapper reached its own final handling path from that result file.
    assert "DAILY CHƯA HOÀN TẤT" in out and "Mã lỗi: FIXTURE_EXPECTED_FAILURE" in out
    assert [line for line in _log_text(logs).splitlines() if line.startswith("FIXTURE_")] == lines


@windows_powershell
def test_a_run_that_writes_no_result_is_interrupted_with_its_native_exit_code(tmp_path):
    completed, logs = _run_launcher(tmp_path, "crash_without_result")
    assert completed.returncode == 7
    assert "FIXTURE_STDOUT_2 after stderr" in completed.stdout
    assert "Trạng thái: INTERRUPTED" in completed.stdout and "NO_RESULT_FILE_WRITTEN" in completed.stdout
    assert not list(logs.glob("*.result.json"))


@windows_powershell
def test_success_after_stderr_output_stays_success(tmp_path):
    completed, logs = _run_launcher(tmp_path, "pass")
    assert completed.returncode == 0
    assert "HOÀN TẤT DAILY" in completed.stdout and "Trạng thái: PASS" in completed.stdout
    raw = next(logs.glob("*.log")).read_bytes()
    assert not raw.startswith((b"\xff\xfe", b"\xfe\xff"))
    assert "HOÀN TẤT DAILY" in raw.decode("utf-8")
    assert "\x1b" not in completed.stdout


@windows_powershell
def test_redirected_owner_presentation_has_nine_vietnamese_rows_and_no_internal_noise(tmp_path):
    completed, logs = _run_launcher(tmp_path, "presentation")
    assert completed.returncode == 0, completed.stdout + completed.stderr
    rows = [line for line in completed.stdout.splitlines() if " | CHỜ | " in line]
    assert len(rows) == 9
    assert [line.split("]")[0] for line in rows] == [f"[{i}/9" for i in range(1, 10)]
    assert "~00:10:00" in rows[1] and "chưa đủ dữ liệu" in rows[0]
    assert "Tổng thời gian: 00:01:31" in completed.stdout
    assert "RAW_HELPER_COMMAND" not in completed.stdout
    assert "OWNER_DAILY_PROGRESS=" not in completed.stdout and "\x1b" not in completed.stdout
    assert "RAW_HELPER_COMMAND" in _log_text(logs)


@windows_powershell
def test_a_high_volume_stderr_stream_neither_hangs_nor_loses_lines(tmp_path):
    completed, logs = _run_launcher(tmp_path, "stderr_flood")
    assert "FLOOD_DONE" in completed.stdout
    logged = _log_text(logs)
    assert sum(1 for line in logged.splitlines() if line.startswith("FLOOD_STDERR_")) == 3000
    # No result file -> never reported as success, even though the fixture exited 0.
    assert completed.returncode == 1 and "Trạng thái: INTERRUPTED" in completed.stdout


@windows_powershell
def test_partial_completion_reports_component_reason_and_completed_session_resume(tmp_path):
    completed, _ = _run_launcher(tmp_path, "partial")
    assert completed.returncode == 3
    assert "DAILY CHƯA HOÀN TẤT" in completed.stdout
    assert "Mã lỗi: OWNER_PROFILE_UNAVAILABLE" in completed.stdout
    assert "phiên đã hoàn tất: CÓ" in completed.stdout


@windows_powershell
@pytest.mark.parametrize("classification", ["amber", "blocked"])
def test_host_refusal_shows_operator_action_in_normal_owner_window(tmp_path, classification):
    completed, _ = _run_launcher(tmp_path, "host_" + classification)
    assert completed.returncode == 1
    assert "OWNER_DAILY_HOST_PREFLIGHT_" + classification.upper() in completed.stdout
    assert "Close browsers / IDEs / unrelated Python workloads." in completed.stdout
    assert "launch Daily alone only when READY" in completed.stdout


def test_powershell_front_door_only_forwards_to_the_python_host_and_keeps_the_canonical_route():
    source = LAUNCHER.read_text(encoding="utf-8")
    # The active-writer refusal still precedes everything; then one forwarding native call.
    assert source.index("Checkout is not the active production writer") < source.index("& $python @hostArguments")
    assert source.count("& $python") == 1 and source.rstrip().endswith("exit $LASTEXITCODE")
    assert "(Join-Path $PSScriptRoot 'owner_daily_host.py')" in source
    for removed in ("ConvertFrom-Json -ErrorAction Stop", "Read-Host", "SetCursorPosition", "OWNER_DAILY_PROGRESS="):
        assert removed not in source  # no presentation or relaunch logic left resident in PowerShell
    command = (LAUNCHER.parent / "run_owner_daily.cmd").read_text(encoding="utf-8")
    assert not [line for line in command.lower().splitlines() if "powershell" in line and not line.startswith("rem ")]
    assert '-I -X utf8 -B "%~dp0owner_daily_host.py" %*' in command and "exit /b %errorlevel%" in command
    host = (LAUNCHER.parent / "owner_daily_host.py").read_text(encoding="utf-8")
    # Canonical owner route unchanged when the Desktop entry passes no seams.
    assert 'os.path.join(TOOLS, "run_owner_daily.py")' in host
    assert 'logs = os.path.join(workspace, "run-logs")' in host
    assert host.index("workspace_profile()") < host.index("os.makedirs(logs")
    assert 'f"stock_lookup_daily_{stamp}.progress.jsonl"' in host
    assert '"--progress-path", progress' in host
    assert 'input("Nhấn Enter để đóng: ")' in host


def test_host_holds_no_repository_or_heavy_modules_resident():
    probe = ("import sys; sys.path.insert(0, sys.argv[1]); import owner_daily_host; "
             "print(' '.join(sorted(sys.modules)))")
    modules = set(subprocess.run([sys.executable, "-I", "-c", probe, str(LAUNCHER.parent)],
                                 capture_output=True, text=True, check=True).stdout.split())
    forbidden = {"pandas", "numpy", "runtime_paths", "tools", "hashlib", "_hashlib", "ctypes",
                 "decimal", "tempfile", "run_owner_daily"}
    assert not modules & forbidden, modules & forbidden


def _host():
    sys.path.insert(0, str(LAUNCHER.parent))
    try:
        import owner_daily_host
    finally:
        sys.path.remove(str(LAUNCHER.parent))
    return owner_daily_host


class _Exited:
    def __init__(self, code, lines=()):
        self.code, self.stdout = code, [line.encode("utf-8") + b"\n" for line in lines]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def wait(self):
        return self.code


@pytest.mark.parametrize("second", ["missing_interpreter", "second_request"])
def test_host_relaunch_failures_after_a_valid_first_handoff_fail_closed(tmp_path, second):
    host = _host()
    request = tmp_path / "request.json"
    seen = []
    def popen(argv, **options):
        seen.append(dict(options["env"]))
        if len(seen) == 1:
            request.write_text(json.dumps({"head": "a" * 40, "environment": {key: "x" for key in host.REQUEST_KEYS[:3]}}))
            return _Exited(75, ["STATUS: PRODUCER_CODE_ADVANCED_RELAUNCH"])
        if second == "missing_interpreter":
            raise FileNotFoundError(argv[0])
        request.write_text(json.dumps({"head": "b" * 40, "environment": {key: "x" for key in host.REQUEST_KEYS[:3]}}))
        return _Exited(75)
    view = host.OwnerView(host.Console(False), lambda text: None, False)
    assert host.run_owner("python", ["-u", "entry.py"], {}, view, str(request), popen=popen) == (1, True)
    assert len(seen) == 2 and seen[1][host.CODE_HEAD_ENV] == "a" * 40
    assert host.CODE_HEAD_ENV not in seen[0]


@pytest.mark.parametrize("request_body", [
    {"head": "a" * 40, "environment": {"PATH": "injected"}},
    {"head": "A" * 40, "environment": {}},
    {"head": "a" * 40, "environment": {}, "argv": ["evil"]},
    ["not", "an", "object"],
])
def test_host_rejects_relaunch_requests_that_carry_more_than_run_metadata(request_body):
    with pytest.raises(ValueError, match="INVALID_RELAUNCH_REQUEST"):
        _host().validate_request(request_body)


@windows_powershell
def test_phase2_real_structured_events_render_after_reused_acquisition(tmp_path):
    completed, logs = _run_launcher(tmp_path, "phase2")
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "Tiến độ 0/13 (0%)" in completed.stdout
    assert "Tiến độ 13/13 (100%)" in completed.stdout
    assert "DNSE: dùng lại dữ liệu phiên đã hoàn tất" in completed.stdout
    assert "ETA: chưa đủ dữ liệu" in completed.stdout
    assert "POSITION_COUPLED_STRING" not in completed.stdout
    assert "canonical_checkpoints" not in completed.stdout
    assert "malformed" in _log_text(logs)


@windows_powershell
def test_gui_noise_cannot_escape_real_detached_launch_into_owner_fixture(tmp_path):
    completed, logs = _run_launcher(tmp_path, "detached")
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "Trạng thái: PASS" in completed.stdout
    for noise in ("node-compile-cache", "DEP0169", "agentHostClient"):
        assert noise not in completed.stdout + completed.stderr + _log_text(logs)


@pytest.mark.parametrize("width", [20, 40, 79, 160])
def test_interactive_render_plan_retains_progress_and_vietnamese_at_narrow_width(width):
    # The same pure render plan that the actual cursor-writing path consumes.
    host = _host()
    event = {"phase_index": 2, "phase_label": "Chạy Daily chuẩn", "phase_state": "ĐANG CHẠY",
             "task_label": "Tạo gói quyết định", "elapsed_seconds": 1884, "owner_line": "bad internal_function"}
    checkpoint = {"checkpoint_completed": 7, "checkpoint_total": 13, "checkpoint_percent": 53.85}
    rendered = host.format_presentation(event, checkpoint, 0, width)
    assert len(rendered["Row"]) <= width
    assert "7/13 (54%)" in rendered["Row"]
    assert "00:31:24" in " ".join(rendered["Details"])
    assert "chưa đủ dữ liệu" in " ".join(rendered["Details"])
    assert "internal_function" not in json.dumps(rendered, ensure_ascii=False)
    if width >= 160:
        assert "Chạy Daily chuẩn" in rendered["Row"] and "Tạo gói quyết định" in rendered["Row"]


def test_owner_view_uses_detached_default_association_helper(monkeypatch):
    from tools import run_owner_daily as owner
    calls = []
    monkeypatch.setattr(owner.subprocess, "run", lambda argv, **options: calls.append((argv, options)))
    # Constants are Windows-only; inspect the contract on every CI host.
    monkeypatch.setattr(owner.subprocess, "DETACHED_PROCESS", 8, raising=False)
    monkeypatch.setattr(owner.subprocess, "CREATE_NEW_PROCESS_GROUP", 512, raising=False)
    path = "view with spaces & quotes.md"
    assert owner.open_action_center_view(path) == {"status": "READY"}
    argv, options = calls[0]
    assert argv == [sys.executable, "-c", owner.OWNER_VIEW_HELPER, path]
    assert options["creationflags"] == 520 and options["close_fds"]
    assert options["stdin"] == options["stdout"] == options["stderr"] == subprocess.DEVNULL
    seen = []
    monkeypatch.setattr(owner.os, "startfile", lambda value: seen.append(value), raising=False)
    monkeypatch.setattr(sys, "argv", ["helper", path])
    exec(owner.OWNER_VIEW_HELPER, {})
    assert seen == [path]


@pytest.mark.parametrize("error", [OSError("association unavailable"), subprocess.CalledProcessError(1, "helper"), subprocess.TimeoutExpired("helper", 15)])
def test_owner_view_launch_failure_is_fail_soft(monkeypatch, error):
    from tools import run_owner_daily as owner
    monkeypatch.setattr(owner.subprocess, "DETACHED_PROCESS", 8, raising=False)
    monkeypatch.setattr(owner.subprocess, "CREATE_NEW_PROCESS_GROUP", 512, raising=False)
    def fail(*args, **kwargs): raise error
    monkeypatch.setattr(owner.subprocess, "run", fail)
    assert owner.open_action_center_view("view.md")["status"] == "READY_VIEW_OPEN_FAILED"


# Production writer/private-output regressions stay in the existing mandatory CI selection.
import stocklookup_core.evidence.runtime_paths as runtime
from test_storage_portability import profile_fixture, volumes

@pytest.mark.parametrize("fault", [None, "old_checkout", "stale_environment", "changed_profile", "bad_schema",
                                   "wrong_interpreter", "stale_python_environment"])
def test_active_writer_binding_refuses_stale_process(volumes, monkeypatch, fault):
    import hashlib
    from tools.run_owner_daily import bind_active_workspace
    profile, selected = profile_fixture(volumes, monkeypatch)
    # No production binding is installed by these isolated tests.
    binding = volumes[0] / "active_workspace.json"
    row = dict(schema="stocklookup_active_workspace/v1", profile_path=str(selected),
               profile_sha256=hashlib.sha256(selected.read_bytes()).hexdigest(), python_path=sys.executable)
    if fault == "bad_schema":
        row["schema"] = "unknown"
    if fault == "wrong_interpreter":
        other_python = volumes[0] / "other-python.exe"
        other_python.write_bytes(b"not executed")
        row["python_path"] = str(other_python)
    binding.write_text(json.dumps(row), encoding="utf-8")
    monkeypatch.delenv(runtime.WORKSPACE_PROFILE_ENV, raising=False)
    # Register restoration even when the variable was initially absent: the
    # successful binding itself sets it, outside monkeypatch's interception.
    monkeypatch.setenv("STOCK_LOOKUP_PYTHON", "")
    monkeypatch.delenv("STOCK_LOOKUP_PYTHON")
    if fault == "stale_environment":
        monkeypatch.setenv(runtime.WORKSPACE_PROFILE_ENV, str(volumes[0] / "old-profile.json"))
    if fault == "stale_python_environment":
        monkeypatch.setenv("STOCK_LOOKUP_PYTHON", str(volumes[0] / "old-python.exe"))
    if fault == "changed_profile":
        selected.write_text(selected.read_text() + " ", encoding="utf-8")
    root = Path(profile["roles"]["producer"]) if fault != "old_checkout" else volumes[0]
    if fault:
        before = {name: os.environ.get(name) for name in (runtime.WORKSPACE_PROFILE_ENV, "STOCK_LOOKUP_PYTHON")}
        with pytest.raises(ValueError, match="ACTIVE_WORKSPACE_REFUSED"):
            bind_active_workspace(root, binding)
        assert {name: os.environ.get(name) for name in before} == before
    else:
        bind_active_workspace(root, binding)
        assert runtime.workspace_profile()["paths"]["producer"] == root


@pytest.mark.skipif(sys.platform != "win32", reason="native Windows Owner front doors")
@pytest.mark.parametrize("frontdoor", ["stocklookup.ps1", "tools/run_owner_daily.ps1"])
def test_inactive_checkout_refused_before_logs(tmp_path, frontdoor):
    import hashlib
    import os
    root = Path(__file__).resolve().parents[1]
    old = tmp_path / "old-C" / "stock-core-private"
    script = old / frontdoor
    script.parent.mkdir(parents=True)
    shutil.copyfile(root / frontdoor, script)
    home = tmp_path / "owner"
    (home / ".stocklookup").mkdir(parents=True)
    profile = tmp_path / "active-profile.json"
    profile.write_text(json.dumps(dict(schema="stocklookup_workspace/v1",
        roles=dict(producer=str(tmp_path / "new-T" / "stock-core-private")))), encoding="utf-8")
    (home / ".stocklookup/active_workspace.json").write_text(json.dumps(dict(
        schema="stocklookup_active_workspace/v1", profile_path=str(profile),
        profile_sha256=hashlib.sha256(profile.read_bytes()).hexdigest(), python_path=sys.executable)), encoding="utf-8")
    env = {**os.environ, "USERPROFILE":str(home)}
    env.pop(runtime.WORKSPACE_PROFILE_ENV, None)
    args = ["daily"] if frontdoor == "stocklookup.ps1" else ["-NoPause"]
    result = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
        "-File", str(script), *args], capture_output=True, text=True, env=env, timeout=30)
    assert result.returncode != 0
    assert "not the active production writer" in result.stderr
    assert not (old.parent / "run-logs").exists()
    assert not (old / "operations-review").exists()


def test_workspace_action_center_stays_private_and_off_system_volume(volumes, monkeypatch):
    import stocklookup_core.decision.personal_investment_decision_action_center as action_center
    profile, _ = profile_fixture(volumes, monkeypatch)
    private = action_center.default_action_center_root()
    assert private == volumes[1] / "private-action-center"
    assert all(not private.is_relative_to(Path(profile["roles"][role]))
               for role in ("producer", "consumer", "dashboard", "handoff", "runtime"))
    artifact = {"session":"2026-10-16", "opportunity_cost_research":{}}
    path = action_center.write_private_artifact(artifact)
    assert path.is_relative_to(private) and path.is_file()
    with pytest.raises(action_center.ActionCenterError, match="PRIVATE_ACTION_CENTER_ROOT"):
        action_center.write_private_artifact(artifact, root=Path(profile["roles"]["handoff"]))


ANCESTRY_FIXTURE = r'''
import ctypes, ctypes.wintypes as wt, json, os, sys
class Entry(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                ("th32DefaultHeapID", ctypes.c_void_p), ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wt.DWORD),
                ("szExeFile", ctypes.c_wchar * 260)]
kernel = ctypes.WinDLL("kernel32", use_last_error=True)
kernel.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
kernel.Process32FirstW.argtypes = kernel.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.POINTER(Entry)]
snapshot = kernel.CreateToolhelp32Snapshot(2, 0)
entry, table = Entry(), {}
entry.dwSize = ctypes.sizeof(Entry)
ok = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
while ok:
    table[entry.th32ProcessID] = (entry.th32ParentProcessID, entry.szExeFile.lower())
    ok = kernel.Process32NextW(snapshot, ctypes.byref(entry))
chain, pid = [], os.getpid()
while pid in table and len(chain) < 8:
    chain.append(table[pid][1]); pid = table[pid][0]
print("OWNER_ANCESTRY=" + json.dumps(chain), flush=True)
args = sys.argv[1:]
with open(args[args.index("--result-path") + 1], "w", encoding="utf-8") as fh:
    json.dump({"status": "PASS", "session": "2026-10-27", "telemetry": {"elapsed_seconds": 1}}, fh)
'''


@pytest.mark.skipif(sys.platform != "win32", reason="native Windows one-click route")
def test_one_click_cmd_route_admits_with_no_resident_powershell(tmp_path):
    entry = tmp_path / "ancestry.py"
    entry.write_text(ANCESTRY_FIXTURE, encoding="utf-8")
    logs = tmp_path / "logs"
    environment = {**os.environ, "STOCK_LOOKUP_PYTHON": sys.executable}
    completed = subprocess.run(["cmd.exe", "/d", "/c", str(LAUNCHER.with_suffix(".cmd")), "--entry-script", str(entry),
                                "--log-directory", str(logs), "--no-pause", "--diagnostic"],
                               capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=60, env=environment)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "HOÀN TẤT DAILY" in completed.stdout and "Trạng thái: PASS" in completed.stdout
    [line] = [line for line in completed.stdout.splitlines() if line.startswith("OWNER_ANCESTRY=")]
    chain = json.loads(line.split("=", 1)[1])
    # Owner -> (venv redirector) -> Python host -> cmd: no PowerShell anywhere above the Owner.
    assert chain.index("cmd.exe") <= 4, chain
    assert not any("powershell" in name or "pwsh" in name for name in chain[:chain.index("cmd.exe")]), chain
    assert next(logs.glob("*.result.json"))


# --- OWNER_DAILY_CORE_AI_FAST_PATH: the host labels only the phases the Owner requested.
class _Lines:
    interactive = ready = False

    def __init__(self):
        self.lines: list[str] = []

    def line(self, text: str) -> None:
        self.lines.append(text)


def test_host_forwards_full_publish_only_when_the_owner_asks():
    host = _host()
    assert host.parse_args([])["full_publish"] is False
    assert host.parse_args(["--no-pause", "--full-publish"])["full_publish"] is True
    with pytest.raises(host.HostRefusal):
        host.parse_args(["--publish-dashboard"])
    front_door = LAUNCHER.read_text(encoding="utf-8-sig")
    assert "[switch]$FullPublish" in front_door
    assert "if ($FullPublish) { $hostArguments += '--full-publish' }" in front_door


def test_host_core_ai_view_shows_five_requested_phases_and_no_unrequested_row():
    host = _host()
    console = _Lines()
    view = host.OwnerView(console, lambda _text: None, False)
    view.handle("OWNER_DAILY_PRESENTATION=" + json.dumps(
        {"session": None, "phase_estimates": {}, "workflow_mode": "CORE_AI", "phases": [1, 2, 3, 4, 6]}))
    assert [line.split("]")[0] for line in console.lines] == [f"[{i}/5" for i in range(1, 6)]
    assert console.lines[4].startswith("[5/5] Tạo gói bàn giao AI")
    assert not any("Dashboard" in line or "Trung tâm" in line or "Mở màn hình" in line for line in console.lines)
    view.handle("OWNER_DAILY_PROGRESS=" + json.dumps(
        {"phase_index": 6, "status": "END", "owner_phase": True, "phase_state": "XONG", "elapsed_seconds": 9.0}))
    assert console.lines[-1].startswith("[5/5] Tạo gói bàn giao AI | XONG")


@pytest.mark.parametrize("phases", [None, [], [1, 1, 2], [0, 1], [1, "2"], "1,2,3"])
def test_host_keeps_all_nine_phases_for_a_legacy_or_malformed_presentation(phases):
    host = _host()
    console = _Lines()
    view = host.OwnerView(console, lambda _text: None, False)
    presentation = {"session": None, "phase_estimates": {}}
    if phases is not None:
        presentation["phases"] = phases
    view.handle("OWNER_DAILY_PRESENTATION=" + json.dumps(presentation))
    assert [line.split("]")[0] for line in console.lines] == [f"[{i}/9" for i in range(1, 10)]
    assert host.format_presentation({"phase_index": 7, "phase_label": "Xác minh từ xa", "status": "END",
                                     "owner_phase": True}, None, None)["Row"].startswith("[7/9] ")
