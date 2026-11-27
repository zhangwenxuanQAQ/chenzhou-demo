import sys, os, time, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + r'\backend')
import uvicorn
from config import backend_port
from app import app

# 端口按 config.yaml 读取（后端端口），避免跨环境硬编码
port = backend_port()
config = uvicorn.Config(app, host='0.0.0.0', port=port, log_level='info')
server = uvicorn.Server(config)
threading.Thread(target=server.run, daemon=True).start()
while True:
    time.sleep(5)
