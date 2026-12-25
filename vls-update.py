#!/usr/bin/env python3
"""Local VLS supervisor. Public or private GitHub repository, stdlib only."""
import argparse
import base64
import contextlib
import fcntl
import getpass
import hashlib
import io
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

BASE = "3.1.3"
STATE = Path.home() / ".local/state/vls-updater"
CONF = Path.home() / ".config/vls-updater"
MAX_ZIP = 1024 * 1024  # Maximum accepted release ZIP size
MAX_DLL = 4 * 1024 * 1024
MAX_JSON = 2 * MAX_ZIP + 65536
START_TIMEOUT = 180
RETRY_INTERVAL = 300

def log(s):
    print(f"[VLS update] {s}", flush=True)

def revision(version):
    m = re.fullmatch(r"3\.1\.3-r([1-9][0-9]{0,5})", version or "")
    if not m or int(m[1]) < 7:
        raise ValueError("版本不支持自动更新：要求 3.1.3-r7 或更高。")
    return int(m[1])

def sha(data):
    return hashlib.sha256(data).hexdigest()

def file_sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def valid_digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None

def atomic_bytes(path, data, mode=0o600):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name("." + path.name + "." + secrets.token_hex(8))
    try:
        with os.fdopen(os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode), "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
        dfd = os.open(path.parent, os.O_RDONLY)
        try: os.fsync(dfd)
        finally: os.close(dfd)
    finally:
        with contextlib.suppress(FileNotFoundError): temp.unlink()

def write_json(path, value):
    atomic_bytes(path, (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode())

def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def read_token():
    p = CONF / "token"
    if not p.is_file():
        raise ValueError("缺少私有仓库令牌，请先运行 setup。")
    if p.stat().st_mode & 0o077:
        raise ValueError("令牌文件权限过宽，请执行 chmod 600 ~/.config/vls-updater/token。")
    token = p.read_text().strip()
    if not token or any(c.isspace() for c in token):
        raise ValueError("令牌无效。")
    return token

def token_for(c):
    return None if c.get("public") is True else read_token()

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "禁止转发私有仓库访问令牌", headers, fp)

def file_from_github(repo, path, token, branch):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        raise ValueError("仓库格式必须为 owner/name。")
    url = f"https://api.github.com/repos/{repo}/contents/{urllib.parse.quote(path, safe='/')}?ref={urllib.parse.quote(branch, safe='')}"
    headers = {"Accept": "application/vnd.github+json",
               "User-Agent": "VLS-patch-supervisor/3",
               "X-GitHub-Api-Version": "2022-11-28"}
    if token: headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, headers=headers)
    # No cross-host redirect of the read-only token.
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=25) as r:
        body = r.read(MAX_JSON + 1)
    if len(body) > MAX_JSON: raise ValueError("GitHub 响应超过允许大小。")
    obj = json.loads(body)
    if obj.get("type") != "file" or obj.get("encoding") != "base64" or not isinstance(obj.get("content"), str):
        raise ValueError("GitHub 返回内容不是受支持的单个 Base64 文件。")
    data = base64.b64decode("".join(obj["content"].split()), validate=True)
    if len(data) > MAX_ZIP or len(data) != obj.get("size"):
        raise ValueError("下载大小不一致或超过限制。")
    return data

def release_zip(repo, manifest, token):
    """Read GitHub Release asset, never send the private token to a CDN."""
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        raise ValueError("仓库格式必须为 owner/name。")
    validate_manifest(manifest)
    tag = "v" + manifest["version"]
    name = Path(manifest["asset"]).name
    root = f"https://api.github.com/repos/{repo}"
    headers = {"Accept": "application/vnd.github+json",
               "User-Agent": "VLS-patch-supervisor/3", "X-GitHub-Api-Version": "2022-11-28"}
    if token: headers["Authorization"] = "Bearer " + token
    opener = urllib.request.build_opener(NoRedirect())
    with opener.open(urllib.request.Request(f"{root}/releases/tags/{tag}", headers=headers), timeout=25) as r:
        body = r.read(MAX_JSON + 1)
    if len(body) > MAX_JSON:
        raise ValueError("Release 元数据过大。")
    obj = json.loads(body)
    if obj.get("tag_name") != tag or obj.get("draft") is not False or obj.get("prerelease") is not False:
        raise ValueError("Release 尚未正式发布。")
    assets = [a for a in obj.get("assets", []) if a.get("name") == name and a.get("state") == "uploaded"]
    if len(assets) != 1:
        raise ValueError("Release 缺少唯一补丁附件。")
    a = assets[0]
    size, asset_id = a.get("size"), a.get("id")
    if type(size) is not int or not 0 < size <= MAX_ZIP or type(asset_id) is not int or asset_id <= 0:
        raise ValueError("Release 附件大小或 ID 不合法。")
    if a.get("digest") and a["digest"] != "sha256:" + manifest["zip_sha256"]:
        raise ValueError("Release 附件校验值与清单不匹配。")
    req = urllib.request.Request(f"{root}/releases/assets/{asset_id}", headers={**headers, "Accept": "application/octet-stream"})
    try:
        with opener.open(req, timeout=25) as r:
            data = r.read(MAX_ZIP + 1)
    except urllib.error.HTTPError as e:
        if e.code != 302:
            raise
        location = e.headers.get("Location", "")
        e.close()
        u = urllib.parse.urlsplit(location)
        if (u.scheme != "https" or u.hostname not in {"release-assets.githubusercontent.com", "objects.githubusercontent.com"}
                or u.username or u.password or u.port not in (None,443)):
            raise ValueError("Release 下载跳转地址不可信。")
        # New request with no Authorization header. Do not expose signed URLs in errors.
        try:
            with opener.open(urllib.request.Request(location, headers={"User-Agent":"VLS-patch-supervisor/2"}), timeout=60) as r:
                data = r.read(MAX_ZIP + 1)
        except (OSError, urllib.error.URLError) as e:
            raise ValueError("Release 附件下载失败。") from None
    if len(data) != size:
        raise ValueError("Release 附件大小不一致。")
    return data

def validate_manifest(m):
    if not isinstance(m, dict): raise ValueError("无效版本清单。")
    n = revision(m.get("version"))
    if m.get("base") != BASE or m.get("revision") != n:
        raise ValueError("版本清单与上游版本不匹配。")
    if m.get("asset") not in (f"VLS-{BASE}-r{n}.zip", f"releases/VLS-{BASE}-r{n}.zip"):
        raise ValueError("拒绝不符合约定的补丁路径。")
    if not valid_digest(m.get("zip_sha256")) or not valid_digest(m.get("dll_sha256")):
        raise ValueError("缺少有效 SHA256 校验。")
    return m

def verified_dll(m, data):
    if len(data) > MAX_ZIP or sha(data) != m["zip_sha256"]:
        raise ValueError("ZIP 校验失败，未安装。")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        infos = z.infolist()
        if len(infos) > 50:
            raise ValueError("ZIP 文件数量过多。")
        dlls = [i for i in infos if i.filename == "ValleyServer.dll"]
        if len(dlls) != 1 or dlls[0].file_size < 4096 or dlls[0].file_size > MAX_DLL:
            raise ValueError("ZIP 中缺少唯一有效 ValleyServer.dll。")
        # Read this one file only. No extraction, scripts, paths, or remote code execution.
        dll = z.read(dlls[0])
    if sha(dll) != m["dll_sha256"] or not dll.startswith(b"MZ"):
        raise ValueError("DLL 校验失败或不是有效 PE 文件。")
    return dll

def config():
    c = read_json(CONF / "config.json")
    if not c.get("save") or c["save"] == "new" or "/" in c["save"] or "\\" in c["save"]:
        raise ValueError("必须指定已有世界文件夹名，不能选择 new。")
    return c

def get_manifest(c):
    return validate_manifest(json.loads(file_from_github(c["repo"], "latest.json", token_for(c), c["branch"])))

def check_installed(game):
    installed = read_json(STATE / "installed.json")
    revision(installed.get("version"))
    if not valid_digest(installed.get("dll_sha256")) or file_sha(game / "ValleyServer.dll") != installed["dll_sha256"]:
        raise ValueError("实际 DLL 与安装记录不一致；拒绝启动自动更新。请重新核对补丁并执行 setup。")
    return installed

def ensure_not_running(game):
    # Also protect against a manually-launched old VLS or an orphaned child.
    expected = str((game / "ValleyServer").resolve())
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit(): continue
        try:
            if os.readlink(entry / "exe").removesuffix(" (deleted)") == expected:
                raise ValueError("VLS 已在运行，请先在原控制台 stop。")
        except (PermissionError, FileNotFoundError, ProcessLookupError, OSError):
            continue

def recover_transaction(game):
    journal = STATE / "transaction.json"
    if not journal.exists(): return
    tx = read_json(journal)
    path = STATE / "dll-backups" / tx["backup"]
    if path.parent != STATE / "dll-backups" or file_sha(path) != tx["old"]["dll_sha256"]:
        raise ValueError("上次更新中断且旧 DLL 校验失败；请人工检查。")
    current = file_sha(game / "ValleyServer.dll")
    if current not in (tx["old"]["dll_sha256"], tx["new"]["dll_sha256"]):
        raise ValueError("更新中断后 DLL 被外部修改，拒绝自动覆盖。")
    atomic_bytes(game / "ValleyServer.dll", path.read_bytes(), 0o644)
    write_json(STATE / "installed.json", tx["old"])
    journal.unlink()
    log("检测到未完成更新，已恢复上一版 DLL。")

def begin_install(game, installed, manifest, dll):
    backups = STATE / "dll-backups"
    backups.mkdir(exist_ok=True)
    backup = f'{installed["version"]}-{time.time_ns()}.dll'
    atomic_bytes(backups / backup, (game / "ValleyServer.dll").read_bytes())
    if file_sha(backups / backup) != installed["dll_sha256"]:
        raise ValueError("旧 DLL 备份校验失败。")
    new = {"version": manifest["version"], "dll_sha256": manifest["dll_sha256"]}
    write_json(STATE / "transaction.json", {"old": installed, "new": new, "backup": backup})
    atomic_bytes(game / "ValleyServer.dll", dll, 0o644)
    if file_sha(game / "ValleyServer.dll") != new["dll_sha256"]:
        raise ValueError("替换后校验失败。")
    return new

def start_child(c, game, version, lockfd):
    session = STATE / "sessions" / secrets.token_hex(16)
    session.mkdir(mode=0o700, parents=True)
    env = os.environ.copy()
    env.update(VLS_UPDATE_SESSION=str(session), VLS_UPDATE_EXPECT_WORLD=c["save"], VLS_UPDATE_EXPECT_VERSION=version)
    # Token is stored locally and never placed in the child process arguments or environment.
    p = subprocess.Popen([str(game / "ValleyServer"), "--save", c["save"]],
        cwd=game, env=env, pass_fds=(lockfd,))
    deadline = time.monotonic() + START_TIMEOUT
    while time.monotonic() < deadline and p.poll() is None:
        ready = session / "ready.json"
        if ready.exists():
            try: r = read_json(ready)
            except (OSError, ValueError): r = {}
            if r.get("Version") == version and r.get("World") == c["save"] and r.get("Pid") == p.pid:
                return p, session
            if r: break
        time.sleep(.25)
    if p.poll() is None:
        # A bridge-aware child cannot process clients before activate, so safe to terminate.
        p.terminate()
        try: p.wait(timeout=10)
        except subprocess.TimeoutExpired: p.kill(); p.wait()
    return None, session

def activate(session):
    atomic_bytes(session / "activate", b"ready\n")

def clean_session(session):
    shutil.rmtree(session, ignore_errors=True)

def run(c, game, lockfd):
    ensure_not_running(game)
    recover_transaction(game)
    installed = check_installed(game)
    next_poll = 0.0
    child, session = start_child(c, game, installed["version"], lockfd)
    if child is None:
        clean_session(session)
        raise ValueError("当前版本未成功加载指定世界，未启动游戏，请检查日志。")
    activate(session)
    log(f'已启动 {installed["version"]}，存档 {c["save"]}。')
    staged = None
    bad_versions = set()
    interval = max(60, int(c.get("interval", RETRY_INTERVAL)))
    while True:
        if child.poll() is not None:
            intent = session / "intent.json"
            result = session / "result.json"
            if not intent.exists():
                clean_session(session)
                log("VLS 已停止。手动 stop 不会自动重启。")
                return child.returncode
            info = read_json(result) if result.exists() else {}
            if not staged or info.get("Success") is not True or info.get("Version") != staged[0]["version"] or info.get("Sha256") != staged[0]["dll_sha256"] or info.get("World") != c["save"]:
                clean_session(session)
                # A failed save can indicate corruption or no disk space. Stop safely rather than blindly replacing/restarting.
                if info.get("SaveOk") is not True:
                    log("更新前存档未确认成功：未替换 DLL，服务器保持停止，请检查日志。")
                    return 1
                log("更新前备份失败或握手不匹配，保持旧版并重启。")
                if staged: bad_versions.add(staged[0]["version"])
                child, session = start_child(c, game, installed["version"], lockfd)
                if child is None: clean_session(session); return 1
                activate(session)
                staged = None; next_poll = time.monotonic() + interval
                continue
            m, dll = staged
            clean_session(session)
            log(f"空服停机且备份已确认，安装 {m['version']}。")
            old = installed
            tx = None
            try:
                new = begin_install(game, old, m, dll)
                tx = read_json(STATE / "transaction.json")
                child, session = start_child(c, game, new["version"], lockfd)
                if child is None:
                    clean_session(session)
                    raise ValueError("候选版本未加载指定存档或未进入就绪状态。")
                # Persist accepted version before authorizing the child to begin processing players.
                write_json(STATE / "installed.json", new)
                (STATE / "transaction.json").unlink()
                activate(session)
                installed = new
                log(f"更新完成：{installed['version']}；已启动同一存档。")
            except Exception as e:
                if child is not None and child.poll() is None:
                    # Activation has not yet been sent in ordinary failure paths.
                    child.terminate()
                    try: child.wait(timeout=10)
                    except subprocess.TimeoutExpired: child.kill(); child.wait()
                log(f"更新失败：{e}。恢复上一版。")
                if not (STATE / "transaction.json").exists() and tx is not None:
                    write_json(STATE / "transaction.json", tx)
                if (STATE / "transaction.json").exists(): recover_transaction(game)
                installed = old
                bad_versions.add(m["version"])
                child, session = start_child(c, game, old["version"], lockfd)
                if child is None:
                    clean_session(session)
                    log("上一版也无法启动，保持停服，不再自动重试。")
                    return 1
                activate(session)
            staged = None; next_poll = time.monotonic() + interval
            continue
        if staged is None and time.monotonic() >= next_poll:
            next_poll = time.monotonic() + interval
            try:
                m = get_manifest(c)
                if revision(m["version"]) > revision(installed["version"]) and m["version"] not in bad_versions:
                    dll = verified_dll(m, release_zip(c["repo"], m, token_for(c)))
                    if child.poll() is None:
                        write_json(session / "request.json", {"Version": m["version"], "Sha256": m["dll_sha256"], "World": c["save"]})
                        staged = (m, dll)
                        log(f"发现并校验通过 {m['version']}，等待所有玩家下线。")
            except urllib.error.HTTPError as e:
                log(f"GitHub 检查失败：HTTP {e.code}；保持现有服务器运行。")
            except Exception as e:
                log(f"检查更新失败：{e}；保持现有服务器运行。")
        time.sleep(1)

def setup(args):
    game = Path(args.game).expanduser().resolve()
    ensure_not_running(game)
    if not (game / "ValleyServer").is_file(): raise ValueError("找不到 VLS 程序。")
    if not (game / "saves" / args.save / args.save).is_file():
        raise ValueError("找不到指定的已有存档，不能自动创建新档。")
    # The minimal Release ZIP no longer contains bootstrap.json. A valid legacy
    # bootstrap is accepted, otherwise infer the installed version from the verified feed.
    installed_sha = file_sha(game / "ValleyServer.dll")
    bootstrap = None
    if (game / "bootstrap.json").is_file():
        try:
            old = read_json(game / "bootstrap.json")
            revision(old.get("version"))
            if old.get("dll_sha256") == installed_sha:
                bootstrap = {"version": old["version"], "dll_sha256": installed_sha}
        except (ValueError, OSError, AttributeError):
            pass
    if (STATE / "transaction.json").exists():
        raise ValueError("存在未完成更新记录，先恢复后再 setup。")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", args.repo):
        raise ValueError("GitHub 仓库格式应为 owner/name。")
    CONF.mkdir(mode=0o700, parents=True, exist_ok=True)
    public = args.public
    token = None
    if not public:
        token = getpass.getpass("GitHub 只读 fine-grained token（不会回显）：").strip()
        if not token or any(c.isspace() for c in token): raise ValueError("令牌不能为空或含空格。")
    else:
        # Refuse to save public mode until the anonymous endpoint and real asset work.
        public_manifest = validate_manifest(json.loads(file_from_github(args.repo, "latest.json", None, args.branch)))
        verified_dll(public_manifest, release_zip(args.repo, public_manifest, None))
    if bootstrap is None:
        m = validate_manifest(json.loads(file_from_github(args.repo, "latest.json", token, args.branch)))
        if m["dll_sha256"] != installed_sha:
            raise ValueError("当前 DLL 与最新正式版本不匹配，请先安装对应补丁。")
        verified_dll(m, release_zip(args.repo, m, token))
        bootstrap = {"version": m["version"], "dll_sha256": installed_sha}
    if token: atomic_bytes(CONF / "token", token.encode())
    c = {"repo": args.repo, "branch": args.branch, "game": str(game), "save": args.save, "interval": args.interval, "public": public}
    write_json(CONF / "config.json", c)
    write_json(STATE / "installed.json", bootstrap)
    try:
        m = get_manifest(c)
        log(f"仓库连接成功，最新版本 {m['version']}。")
    except Exception as e:
        log(f"仓库暂未读取成功：{e}。本地配置已保存；仓库就绪后可执行 check。")
    log("配置完成。以后用 python3 vls-update.py run 启动（在 tmux 中）。")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    s = sub.add_parser("setup")
    s.add_argument("--repo", required=True); s.add_argument("--save", required=True)
    s.add_argument("--branch", default="main"); s.add_argument("--game", default=str(Path.home()/"valleyserver"))
    s.add_argument("--interval", type=int, default=RETRY_INTERVAL)
    s.add_argument("--public", action="store_true", help="公开仓库匿名下载，无需 token")
    sub.add_parser("run"); sub.add_parser("check")
    args = p.parse_args()
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        if args.action == "check":
            c = config()
            m=get_manifest(c); verified_dll(m, release_zip(c["repo"], m, token_for(c)))
            log(f"仓库版本 {m['version']}，ZIP 与 DLL 校验通过。此命令不会安装。"); return 0
        with open(STATE / "lock", "a+") as lock:
            try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError: raise ValueError("已有更新管理器正在运行。")
            if args.action == "setup": setup(args); return 0
            c = config()
            return run(c, Path(c["game"]), lock.fileno())
    except KeyboardInterrupt:
        # Child receives Ctrl+C in the same terminal group, and inherited lock remains held until it exits.
        log("收到中断，更新器退出。不要重复启动直到 VLS 停止。")
        return 130
    except Exception as e:
        log(str(e)); return 1

if __name__ == "__main__":
    sys.exit(main())
