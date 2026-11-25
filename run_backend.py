import sys, os
sys.path.insert(0, r'e:\project_git\chenzhou-demo\backend')
import uvicorn
from app import app
uvicorn.run(app, host='0.0.0.0', port=8301, log_level='info')
