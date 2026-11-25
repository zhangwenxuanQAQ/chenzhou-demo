import sys, os, time, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + r'\backend')
import uvicorn
from app import app

# 采用 uvicorn.Server 在线程内 + 主循环保活，避免裸 uvicorn.run 在后台任务下被回收
config = uvicorn.Config(app, host='0.0.0.0', port=8301, log_level='info')
server = uvicorn.Server(config)
threading.Thread(target=server.run, daemon=True).start()
while True:
    time.sleep(5)
