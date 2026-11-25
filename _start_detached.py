"""一次性启动器：以完全脱离会话的方式拉起前后端。

用法: D:\\anaconda\\python.exe _start_detached.py

通过 DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP 标记，
生成的子进程不归属于调用它的控制台进程树，工具 shell 退出也不会被回收。
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(ROOT, 'backend')
FRONTEND = os.path.join(ROOT, 'frontend')
PY = sys.executable  # D:\anaconda\python.exe

DETACHED = 0x00000008  # DETACHED_PROCESS
NEW_GROUP = 0x00000200  # CREATE_NEW_PROCESS_GROUP
FLAGS = DETACHED | NEW_GROUP

# 日志落在项目目录，方便排查
be_log = open(os.path.join(ROOT, '_be.out.log'), 'ab')
fe_log = open(os.path.join(ROOT, '_fe.out.log'), 'ab')

# 后端
subprocess.Popen(
    [PY, os.path.join(ROOT, 'run_backend.py')],
    cwd=ROOT,
    stdout=be_log, stderr=subprocess.STDOUT,
    stdin=subprocess.DEVNULL,
    creationflags=FLAGS,
)
# 前端 (npm.cmd)
npm = 'npm.cmd' if os.name == 'nt' else 'npm'
subprocess.Popen(
    [npm, 'run', 'dev', '--', '--port', '8300', '--host', '0.0.0.0'],
    cwd=FRONTEND,
    stdout=fe_log, stderr=subprocess.STDOUT,
    stdin=subprocess.DEVNULL,
    creationflags=FLAGS,
    shell=False,
)

print('launched backend (run_backend.py) + frontend (vite 8300), detached')
