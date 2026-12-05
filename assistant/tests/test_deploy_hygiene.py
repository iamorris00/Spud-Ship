"""The deployment files may not carry a secret, and must keep the safe defaults."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCKERFILE = (ROOT / "Dockerfile").read_text(encoding="utf-8")
DOCKERIGNORE = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
SECRETISH = re.compile(r"token|secret|passw|api[_-]?key|credential|private", re.I)
TOKEN_SHAPES = re.compile(r"hf_[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}"
                          r"|AKIA[0-9A-Z]{16}")


def _instructions():
    """Dockerfile instructions with line continuations joined, comments dropped."""
    text = re.sub(r"\\\r?\n", " ", DOCKERFILE)
    return [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]


def test_no_secret_in_env_or_arg():
    for ins in _instructions():
        if ins.split()[0].upper() in ("ENV", "ARG", "LABEL"):
            assert not SECRETISH.search(ins), f"secret-like name in: {ins}"


def test_no_token_shaped_string_anywhere():
    for path in (ROOT / "Dockerfile", ROOT / ".dockerignore", ROOT / "pyproject.toml"):
        assert not TOKEN_SHAPES.search(path.read_text(encoding="utf-8")), path.name


def test_dockerfile_never_copies_an_env_file_or_the_whole_context():
    for ins in _instructions():
        if ins.split()[0].upper() in ("COPY", "ADD"):
            assert ".env" not in ins and "*.key" not in ins, ins
            assert not re.search(r"\s\.\s+\S+$", ins), f"copies the whole context: {ins}"


def test_dockerignore_blocks_env_files():
    for pattern in (".env", ".env.*", "**/.env", "**/.env.*"):
        assert pattern in DOCKERIGNORE


def test_runs_as_non_root_with_a_healthcheck_and_locked_deps():
    ins = _instructions()
    users = [i.split(None, 1)[1] for i in ins if i.upper().startswith("USER ")]
    assert users and users[-1] not in ("root", "0")
    assert any(i.upper().startswith("HEALTHCHECK ") for i in ins)
    assert "uv sync --frozen --no-dev" in DOCKERFILE


STARTER = ROOT.parent / "labs" / "5.3-ship-it" / "starter"


def _audit_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location("audit_image", STARTER / "audit_image.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_stage_scan_catches_a_planted_env_file(tmp_path):
    audit = _audit_module()
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("print('ok')\n")
    assert audit.scan_dir(tmp_path) == []
    fake = "hf_" + "Ab3" * 12                     # token-shaped, built at run time, not real
    (tmp_path / "src" / ".env").write_text(f"HF_TOKEN={fake}\n")
    problems = audit.scan_dir(tmp_path)
    assert any("src/.env looks like a secret file" in p for p in problems)
    assert any("token-shaped string in src/.env" in p for p in problems)
    import sys
    argv, sys.argv = sys.argv, ["audit_image.py", "--dir", str(tmp_path)]
    try:
        assert audit.main() == 1                  # the deploy script aborts on this exit code
    finally:
        sys.argv = argv


def test_stage_scan_passes_the_real_stage_contents():
    audit = _audit_module()
    assert audit.scan_dir(ROOT / "src") == []
    assert audit.scan_dir(ROOT / "tests" / "fixtures") == []


def test_deploy_script_guards():
    script = (STARTER / "deploy_space.sh").read_text(encoding="utf-8")
    assert "is not empty" in script and "exit 2" in script        # refuses a used stage folder
    assert "ls-files" in script and "cp -r" not in script         # git-tracked files only
    scan = script.index('audit_image.py" --dir "$STAGE"')
    assert scan < script.index("$DOCKER build")                    # scanned before the build
    assert script.rindex('--dir "$STAGE"') < script.index("$HF upload")  # and right before upload
    assert "HF_TOKEN" not in script.split("$HF upload")[1].split("\n")[0]


def test_no_secret_read_at_import_time_or_defaulted_in_code():
    src = (ROOT / "src" / "spudship_assistant" / "api.py").read_text(encoding="utf-8")
    assert not TOKEN_SHAPES.search(src)
    # The API key has no default: it only ever comes from the environment.
    assert 'os.environ.get("SPUDSHIP_API_KEY")' in src
    assert not re.search(r"SPUDSHIP_API_KEY[\"']?\s*[,=]\s*[\"'][^\"']+[\"']", src)
