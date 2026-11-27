"""
郴州市经营主体 AI 年报服务平台 - 项目启动脚本

用法:
  python start.py              # 启动完整服务（构建前端 + 后端，端口读 config.yaml）
  python start.py --build      # 强制重新构建前端
  python start.py --port PORT  # 手动覆盖后端端口（覆盖 config.yaml）
  python start.py --frontend   # 仅启动前端开发服务器
"""
import sys
import os
import subprocess
import argparse

# 项目根目录
ROOT = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.join(ROOT, 'backend')
FRONTEND_DIR = os.path.join(ROOT, 'frontend')
FRONTEND_DIST = os.path.join(FRONTEND_DIR, 'dist')

# 把 backend 加入 sys.path 以 import config 模块
sys.path.insert(0, BACKEND_DIR)
import config as platform_config


def get_backend_port(cli_port=None):
    """后端端口：CLI 参数 > config.yaml > 默认 8301"""
    if cli_port:
        return cli_port
    return platform_config.backend_port()


def get_backend_host():
    return platform_config.backend_host()


def get_frontend_port():
    return platform_config.frontend_port()


def check_python_deps():
    """检查 Python 依赖"""
    import importlib
    deps = ['fastapi', 'uvicorn', 'multipart']
    missing = []
    for dep in deps:
        try:
            importlib.import_module(dep)
        except ImportError:
            missing.append(dep)
    if missing:
        print(f"[WARNING] 缺少 Python 依赖: {', '.join(missing)}")
        print(f"  运行: pip install -r {os.path.join(BACKEND_DIR, 'requirements.txt')}")
        print("  提示: bcrypt 包选装，缺失时自动降级为 SHA-256 加密")
        return len(missing) == 0
    return True


def _npm_cmd():
    """返回 npm 可执行文件名（Windows 需用 npm.cmd）"""
    return 'npm.cmd' if os.name == 'nt' else 'npm'


def build_frontend(force=False):
    """构建前端静态文件"""
    if os.path.exists(FRONTEND_DIST) and not force:
        print("[OK] 前端静态文件已存在，跳过构建（使用 --build 强制重新构建）")
        return True

    if not os.path.exists(os.path.join(FRONTEND_DIR, 'package.json')):
        print("[ERROR] 找不到 frontend/package.json，无法构建前端")
        return False

    # 检查 node_modules
    node_modules = os.path.join(FRONTEND_DIR, 'node_modules')
    if not os.path.exists(node_modules):
        print("[INFO] 首次运行：安装前端依赖...")
        try:
            subprocess.run(
                [_npm_cmd(), 'install'],
                cwd=FRONTEND_DIR,
                check=True,
                capture_output=False
            )
        except subprocess.CalledProcessError:
            print("[ERROR] npm install 失败，请检查 Node.js 是否安装")
            return False

    print("[INFO] 构建前端...")
    try:
        subprocess.run(
            [_npm_cmd(), 'run', 'build'],
            cwd=FRONTEND_DIR,
            check=True
        )
        print("[OK] 前端构建完成")
        return True
    except subprocess.CalledProcessError as e:
        print(f"[ERROR] 前端构建失败: {e}")
        return False


def start_backend_async(port, host):
    """启动后端服务器（后台线程运行 uvicorn）"""
    import threading
    import uvicorn

    sys.path.insert(0, BACKEND_DIR)
    # 不 chdir(以模块方式 uvicorn.run 需要相对路径可用，改为把 BACKEND_DIR 加入 path)

    from app import app

    config = uvicorn.Config(
        app,
        host=host,
        port=port,
        log_level='info'
    )
    server = uvicorn.Server(config)

    def _server_thread():
        try:
            server.run()
        except Exception as e:
            print(f"[ERROR] 后端服务器异常: {e}")

    t = threading.Thread(target=_server_thread, daemon=True)
    t.start()
    return server


def start_frontend_dev_async():
    """启动前端开发服务器（后台线程）"""
    import subprocess
    import threading
    import shutil

    port = get_frontend_port()

    def _frontend_thread():
        try:
            p = subprocess.Popen(
                [_npm_cmd(), 'run', 'dev', '--', '--port', str(port), '--host', '0.0.0.0'],
                cwd=FRONTEND_DIR,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
            while p.poll() is None:
                line = p.stdout.readline()
                if line:
                    print(f"[Vite] {line.decode('utf-8', errors='replace').rstrip()}")
                else:
                    import time as _t
                    _t.sleep(0.3)
        except Exception as e:
            print(f"[ERROR] 前端启动失败: {e}")

    t = threading.Thread(target=_frontend_thread, daemon=True)
    t.start()


def wait_for_port(port, timeout=30):
    """等待端口就绪"""
    import socket, time
    start = time.time()
    while time.time() - start < timeout:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(1)
                if s.connect_ex(('127.0.0.1', port)) == 0:
                    return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def start_frontend_dev():
    """启动前端开发服务器（热更新）"""
    port = get_frontend_port()
    print(f"[INFO] 启动前端开发服务器 (热更新模式)...")
    print(f"[INFO] 访问: http://localhost:{port}")
    subprocess.run([_npm_cmd(), 'run', 'dev', '--', '--port', str(port), '--host', '0.0.0.0'],
                   cwd=FRONTEND_DIR)


def main():
    import signal
    import time

    parser = argparse.ArgumentParser(description='郴州市经营主体AI年报服务平台')
    backend_port_default = platform_config.backend_port()
    parser.add_argument('--port', type=int, default=None,
                        help=f'后端服务端口（默认 {backend_port_default}，来自 config.yaml）')
    parser.add_argument('--host', type=str, default=None,
                        help='后端绑定地址（默认 0.0.0.0，来自 config.yaml）')
    parser.add_argument('--build', action='store_true', help='强制重新构建前端（打包 dist，生产用）')
    parser.add_argument('--frontend-only', action='store_true', help='仅启动前端开发服务器')
    args = parser.parse_args()

    backend_port = get_backend_port(args.port)
    backend_host = args.host or get_backend_host()
    frontend_port = get_frontend_port()

    print("=" * 60)
    print("  郴州市经营主体 AI 年报服务平台")
    print("=" * 60)
    print(f"  后端端口: {backend_port}   (API + 热更新代理)")
    print(f"  前端端口: {frontend_port}   (开发服务器)")
    print(f"  数据目录: {platform_config.data_dir()}")
    print(f"  Hermes Home: {platform_config.hermes_home()}")
    print(f"  日志级别: {platform_config.log_level()}")
    print("=" * 60)

    # 检查 Python 依赖
    if not check_python_deps():
        if '--yes' not in sys.argv and input("  是否继续？(依赖将缺失，[y/N] ").strip() not in ('y', 'Y', 'yes'):
            sys.exit(1)

    # 仅前端模式
    if args.frontend_only:
        start_frontend_dev()
        return

    try:
        # 初始化数据库和种子数据（在启动服务前）
        sys.path.insert(0, BACKEND_DIR)
        try:
            from database import init_db
            init_db()
            import seed_data as sd
            sd.seed_data()
            from services.auth import ensure_default_admin
            ensure_default_admin()
            print("[OK] 数据库初始化、种子数据和默认管理员完成")
        except Exception as e:
            print(f"[WARNING] 数据库初始化: {e}")

        # 启动前端 dev server（后台线程）
        print(f"\n[INFO] 启动前端开发服务器: http://localhost:{frontend_port}")
        start_frontend_dev_async()

        # 启动后端（后台线程）
        print(f"[INFO] 启动后端服务: http://localhost:{backend_port}")
        server = start_backend_async(backend_port, backend_host)

        print(f"\n[INFO] 访问地址:")
        print(f"  前端: http://localhost:{frontend_port}")
        print(f"  后端 API: http://localhost:{backend_port}/docs")
        admin_cfg = platform_config.default_admin()
        print(f"  默认管理员: {admin_cfg.get('username', 'admin')} / {admin_cfg.get('password', '123456')}")
        print("[INFO] 按 Ctrl+C 停止所有服务\n")

        # 等待端口就绪
        wait_for_port(backend_port, timeout=30)
        wait_for_port(frontend_port, timeout=60)

        # 主线程保持运行，直到收到中断信号
        while True:
            time.sleep(1)

    except KeyboardInterrupt:
        print("\n[INFO] 正在停止服务...")
        sys.exit(0)


if __name__ == '__main__':
    main()
