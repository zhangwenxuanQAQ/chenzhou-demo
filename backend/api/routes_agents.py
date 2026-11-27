"""
API routes - AI Agents (基于 hermes CLI / 文件系统)
"""
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File, Form
from fastapi.responses import FileResponse
from typing import Optional

from services import agent_service
from services.agent_service import HermesAgentService, HermesAgentError, AgentNotFoundError
from services.auth import make_apikey_dependency

DEFAULT_AGENT_NAME = 'default'

router = APIRouter(prefix="/api/agents", tags=["Agents"])

_require_apikey = make_apikey_dependency(roles=('admin', 'agent_admin'))


def _service() -> 'agent_service.HermesAgentService':
    return agent_service.get_service()


def _guard(e: Exception) -> None:
    if isinstance(e, AgentNotFoundError):
        raise HTTPException(404, str(e))
    raise HTTPException(400, str(e))


def _convert(e: Exception):
    """统一异常处理：HermesAgentError -> 400 / AgentNotFoundError -> 404"""
    if isinstance(e, AgentNotFoundError):
        raise HTTPException(404, str(e))
    if isinstance(e, HermesAgentError):
        raise HTTPException(400, str(e))
    raise e


# ── 列表 / 详情 ─────────────────────────────────────────────


@router.get("/")
async def list_agents(user: dict = Depends(_require_apikey)):
    return {"code": 0, "data": _service().list_agents()}


@router.get("/{name}")
async def get_agent(name: str, user: dict = Depends(_require_apikey)):
    try:
        return {"code": 0, "data": _service().get_agent(name)}
    except Exception as e:
        _guard(e)


# ── 创建 / 删除 / 重命名 / 更新 ─────────────────────────────


@router.post("/")
async def create_agent(request: Request, user: dict = Depends(_require_apikey)):
    body = await request.json()
    name = (body.get('name') or '').strip()
    if not name:
        raise HTTPException(400, "智能体名称不能为空")
    try:
        a = _service().create_agent(name, description=body.get('description', '') or '',
                                    clone_from=body.get('clone_from'))
        return {"code": 0, "data": a, "message": "智能体创建成功"}
    except Exception as e:
        _guard(e)


@router.delete("/{name}")
async def delete_agent(name: str, user: dict = Depends(_require_apikey)):
    try:
        r = _service().delete_agent(name)
        return {"code": 0, "data": r, "message": "智能体已删除"}
    except Exception as e:
        _guard(e)


@router.post("/{name}/rename")
async def rename_agent(name: str, request: Request, user: dict = Depends(_require_apikey)):
    body = await request.json()
    new_name = (body.get('new_name') or '').strip()
    if not new_name:
        raise HTTPException(400, "新名称不能为空")
    if name != new_name and name == DEFAULT_AGENT_NAME:
        raise HTTPException(400, f"默认智能体 {name} 禁止修改名称")
    try:
        a = _service().rename_agent(name, new_name)
        return {"code": 0, "data": a, "message": "重命名成功"}
    except Exception as e:
        _guard(e)


@router.put("/{name}")
async def update_agent(name: str, request: Request, user: dict = Depends(_require_apikey)):
    body = await request.json()
    try:
        a = _service().update_agent(
            name,
            new_name=body.get('new_name'),
            description=body.get('description'),
        )
        return {"code": 0, "data": a, "message": "智能体更新成功"}
    except Exception as e:
        _guard(e)


# ── 文件（灵魂 SOUL / 记忆 MEMORY / 用户 USER）────────────────


@router.get("/{name}/file/{file_type}")
async def get_agent_file(name: str, file_type: str, user: dict = Depends(_require_apikey)):
    try:
        return {"code": 0, "data": {"file_type": file_type, "content": _service().read_file(name, file_type)}}
    except Exception as e:
        _guard(e)


@router.put("/{name}/file/{file_type}")
async def put_agent_file(name: str, file_type: str, request: Request,
                         user: dict = Depends(_require_apikey)):
    body = await request.json()
    content = body.get('content', '') or ''
    try:
        r = _service().write_file(name, file_type, content)
        return {"code": 0, "data": r, "message": "保存成功"}
    except Exception as e:
        _guard(e)


# ── 模型配置 ───────────────────────────────────────────────


@router.get("/{name}/model")
async def get_model(name: str, user: dict = Depends(_require_apikey)):
    try:
        return {"code": 0, "data": _service().get_model_config(name)}
    except Exception as e:
        _guard(e)


@router.get("/{name}/config")
async def get_agent_config(name: str, user: dict = Depends(_require_apikey)):
    try:
        data = _service().read_config_yaml(name)
        return {"code": 0, "data": data}
    except Exception as e:
        _guard(e)


@router.put("/{name}/config")
async def save_agent_config(name: str, request: Request, user: dict = Depends(_require_apikey)):
    body = await request.json()
    content = (body.get('content') or '')
    label = (body.get('label') or '')
    note = (body.get('note') or '')
    try:
        data = _service().save_config_yaml(name, content, label=label, note=note)
        return {"code": 0, "data": data, "message": "config.yaml 保存成功"}
    except Exception as e:
        _guard(e)


@router.get("/{name}/config/history")
async def get_agent_config_history(name: str, user: dict = Depends(_require_apikey)):
    try:
        history = _service().get_config_history(name)
        return {"code": 0, "data": history}
    except Exception as e:
        _guard(e)


@router.get("/{name}/config/history/{version_id}")
async def get_agent_config_version(name: str, version_id: int, user: dict = Depends(_require_apikey)):
    try:
        content = _service().get_config_version_content(name, version_id)
        return {"code": 0, "data": {"version_id": version_id, "content": content}}
    except Exception as e:
        _guard(e)


@router.post("/{name}/config/history/{version_id}/rollback")
async def rollback_agent_config(name: str, version_id: int, user: dict = Depends(_require_apikey)):
    try:
        data = _service().rollback_config(name, version_id)
        return {"code": 0, "data": data, "message": "回退成功"}
    except Exception as e:
        _guard(e)


@router.put("/{name}/model")
async def put_model(name: str, request: Request, user: dict = Depends(_require_apikey)):
    body = await request.json()
    try:
        r = _service().update_model_config(
            name,
            model=body.get('model'),
            api_key=body.get('api_key'),
            url=body.get('url'),
            provider=body.get('provider'),
        )
        return {"code": 0, "data": r, "message": "模型配置已更新"}
    except Exception as e:
        _guard(e)


# ── 头像 ───────────────────────────────────────────────────


@router.get("/{name}/avatar")
async def get_avatar(name: str, user: dict = Depends(_require_apikey)):
    try:
        path, media = _service().get_avatar_path(name)
    except Exception as e:
        _guard(e)
    if not path:
        raise HTTPException(404, "头像不存在")
    return FileResponse(path, media_type=media)


@router.post("/{name}/avatar")
async def upload_avatar(name: str, file: UploadFile = File(...),
                        user: dict = Depends(_require_apikey)):
    content = await file.read()
    try:
        r = _service().save_avatar(name, file.filename or 'avatar.png', content)
        return {"code": 0, "data": r, "message": "头像上传成功"}
    except Exception as e:
        _guard(e)


@router.delete("/{name}/avatar")
async def delete_avatar(name: str, user: dict = Depends(_require_apikey)):
    try:
        r = _service().delete_avatar(name)
        return {"code": 0, "data": r, "message": "头像已删除"}
    except Exception as e:
        _guard(e)


# ── 技能 ───────────────────────────────────────────────────


@router.get("/{name}/skills")
async def list_skills(name: str, user: dict = Depends(_require_apikey)):
    try:
        return {"code": 0, "data": _service().list_skills(name)}
    except Exception as e:
        _guard(e)


@router.post("/{name}/skills")
async def create_skill(name: str, request: Request, user: dict = Depends(_require_apikey)):
    body = await request.json()
    try:
        r = _service().create_skill(
            name,
            skill_dir=body.get('skill_dir') or body.get('name') or '',
            category=body.get('category', ''),
            description=body.get('description', ''),
            content=body.get('content', ''),
        )
        return {"code": 0, "data": r, "message": "技能已创建"}
    except Exception as e:
        _guard(e)


@router.delete("/{name}/skills/{category}/{skill_dir}")
async def delete_skill(name: str, category: str, skill_dir: str,
                       user: dict = Depends(_require_apikey)):
    try:
        r = _service().delete_skill(name, category, skill_dir)
        return {"code": 0, "data": r, "message": "技能已删除"}
    except Exception as e:
        _guard(e)


@router.post("/{name}/skills/{category}/{skill_dir}/toggle")
async def toggle_skill(name: str, category: str, skill_dir: str, request: Request,
                       user: dict = Depends(_require_apikey)):
    body = await request.json()
    enabled = bool(body.get('enabled', True))
    try:
        r = _service().toggle_skill(name, category, skill_dir, enabled)
        return {"code": 0, "data": r}
    except Exception as e:
        _guard(e)


@router.get("/{name}/skills/{category}/{skill_dir}/tree")
async def get_skill_tree(name: str, category: str, skill_dir: str,
                         user: dict = Depends(_require_apikey)):
    """获取技能目录树"""
    try:
        return {"code": 0, "data": _service().get_skill_tree(name, category, skill_dir)}
    except Exception as e:
        _guard(e)


@router.get("/{name}/skills/{category}/{skill_dir}/file")
async def read_skill_file(name: str, category: str, skill_dir: str,
                          path: str, user: dict = Depends(_require_apikey)):
    """读取技能内单个文件"""
    try:
        return {"code": 0, "data": _service().read_skill_file(name, category, skill_dir, path)}
    except Exception as e:
        _guard(e)


@router.put("/{name}/skills/{category}/{skill_dir}/file")
async def write_skill_file(name: str, category: str, skill_dir: str,
                           request: Request, user: dict = Depends(_require_apikey)):
    """保存技能内单个文件"""
    body = await request.json()
    path = (body.get('path') or '').strip()
    if not path:
        raise HTTPException(400, "path 不能为空")
    content = body.get('content', '') or ''
    try:
        return {"code": 0, "data": _service().write_skill_file(name, category, skill_dir, path, content)}
    except Exception as e:
        _guard(e)


@router.delete("/{name}/skills/{category}/{skill_dir}/file")
async def delete_skill_file(name: str, category: str, skill_dir: str, request: Request,
                            user: dict = Depends(_require_apikey)):
    """删除技能内单个文件"""
    body = await request.json()
    path = (body.get('path') or '').strip()
    if not path:
        raise HTTPException(400, "path 不能为空")
    try:
        r = _service().delete_skill_file(name, category, skill_dir, path)
        return {"code": 0, "data": r, "message": "文件已删除"}
    except Exception as e:
        _guard(e)


# ── 工具 ───────────────────────────────────────────────────


@router.get("/{name}/tools")
async def list_tools(name: str, user: dict = Depends(_require_apikey)):
    try:
        return {"code": 0, "data": _service().list_tools(name)}
    except Exception as e:
        _guard(e)


@router.post("/{name}/tools/{tool_name}/toggle")
async def toggle_tool(name: str, tool_name: str, request: Request,
                      user: dict = Depends(_require_apikey)):
    body = await request.json()
    enabled = bool(body.get('enabled', True))
    try:
        r = _service().toggle_tool(name, tool_name, enabled)
        return {"code": 0, "data": r}
    except Exception as e:
        _guard(e)


# ── 会话 / 对话 ─────────────────────────────────────────────


@router.post("/{name}/conversations")
async def create_conversation(name: str, request: Request,
                              user: dict = Depends(_require_apikey)):
    body = await request.json()
    try:
        conv = _service().create_conversation(
            name,
            title=(body.get('title') or '新对话'),
            user_id=str(user['id']),
            role=user.get('role', ''),
            user_name=(user.get('display_name') or user.get('username') or ''),
            hermes_source='app',
        )
        return {"code": 0, "data": conv, "message": "会话已创建"}
    except Exception as e:
        _guard(e)


@router.get("/{name}/conversations")
async def list_conversations(name: str, limit: int = 50, offset: int = 0,
                             search: str = '',
                             user: dict = Depends(_require_apikey)):
    try:
        return {"code": 0, "data": _service().list_conversations(name, limit, offset, search)}
    except Exception as e:
        _guard(e)


@router.get("/{name}/conversations/{session_id}/messages")
async def conversation_messages(name: str, session_id: str,
                                user: dict = Depends(_require_apikey)):
    try:
        return {"code": 0, "data": _service().get_conversation_messages(name, session_id)}
    except Exception as e:
        _guard(e)


@router.post("/{name}/conversations/{session_id}/messages")
async def chat_message(name: str, session_id: str, request: Request,
                       user: dict = Depends(_require_apikey)):
    """单轮（整轮）对话 — 非流式，参考 ai-center chat_single_turn"""
    body = await request.json()
    message = (body.get('message') or '').strip()
    file_id = (body.get('file_id') or '').strip()
    try:
        text, metadata = _service().chat_single_turn(
            name, session_id, message,
            file_id=file_id,
            user_id=str(user['id']),
            user_role=user.get('role', ''),
            user_name=(user.get('display_name') or user.get('username') or ''),
        )
        return {
            "code": 0,
            "data": {"reply": text, **metadata},
            "message": "ok",
        }
    except Exception as e:
        _guard(e)


@router.delete("/{name}/conversations/{session_id}")
async def delete_conversation(name: str, session_id: str,
                              user: dict = Depends(_require_apikey)):
    try:
        r = _service().delete_conversation(name, session_id)
        return {"code": 0, "data": r, "message": "会话已删除"}
    except Exception as e:
        _guard(e)


# ── 自由对话（自由接入，兼容前端 chatWithAgent HMI）──


@router.post("/{name}/chat")
async def free_chat(name: str, request: Request,
                    user: dict = Depends(_require_apikey)):
    """自由对话（单端点）

    请求体:
    - session_id: 可选；为空时后端自动新建
    - hero:      内容(不再使用 chat_history)
    返回体(OpenAI / Vercel 风格帧 + 业务字段合并到末尾):
    - done 帧: { done: true, content, reasoning_content, usage, ... }
    """
    import json as _json
    from fastapi.responses import StreamingResponse

    body = await request.json()
    message = (body.get('hero') or body.get('message') or '').strip()
    file_id = (body.get('file_id') or '').strip()
    provided_session_id = (body.get('session_id') or '').strip()
    if not message:
        raise HTTPException(400, "消息内容不能为空 (字段: hero)")

    state: dict = {"session_id": provided_session_id, "error": None}

    def _frame(**kw) -> bytes:
        # 流式帧：业务字段直接合并到顶层 OpenAI 风格对象，便于前端单条解析
        return (f"data: {_json.dumps(kw, ensure_ascii=False)}\n\n").encode('utf-8')

    def _ev(type_: str, **data) -> bytes:
        frame = {'type': type_, **data}
        return _frame(**frame)

    def gen():
        try:
            text = ''
            from services import agent_service as _asvc
            svc = _asvc.get_service()
            try:
                text, metadata = svc.chat_single_turn(
                    name, state['session_id'], message,
                    file_id=file_id,
                    user_id=str(user['id']),
                    user_role=user.get('role', ''),
                    user_name=(user.get('display_name') or user.get('username') or ''),
                )
                state['session_id'] = metadata.get('session_id') or state['session_id']
                usage = metadata.get('usage') or {}
                yield _ev('done',
                          done=True, content=text,
                          reasoning_content='',
                          usage=usage,
                          session_id=state['session_id'],
                          model=metadata.get('model'))
            except Exception as exc:
                state['error'] = str(exc) or type(exc).__name__
                yield _ev('error', message=state['error'],
                          session_id=state['session_id'],
                          done=True)
            yield b"data: [DONE]\n\n"
        except Exception as outer:
            try:
                yield _ev('error', message=str(outer) or 'stream interrupted', done=True)
                yield b"data: [DONE]\n\n"
            except Exception:
                pass

    headers = {
        'Cache-Control': 'no-cache',
        'Connection': 'keep-alive',
        'X-Accel-Buffering': 'no',  # 关 nginx/反代缓冲，SSE 实时透传
    }
    return StreamingResponse(
        gen(), media_type='text/event-stream', headers=headers
    )


# ── 机器人绑定（外部 用户 -> 机器人 -> 智能体 选择入口）──


@router.get("/{name}/bots")
async def list_bots_for_agent(name: str, user: dict = Depends(_require_apikey)):
    """列出绑定到当前hermes profile 的所有聊天机器人"""
    from database import get_connection
    import json as _json
    conn = get_connection()
    rows = conn.execute(
        "SELECT b.*, a.name as agent_name FROM bots b LEFT JOIN agents a ON b.agent_id = a.id "
        "WHERE b.agent_id IN (SELECT id FROM agents WHERE name = ? OR agent_name = ?) ORDER BY b.id",
        (name, name),
    ).fetchall()
    bots = []
    for r in rows:
        d = dict(r)
        try:
            d['agent_config'] = _json.loads(d.pop('agent_config_json', '{}') or '{}')
        except Exception:
            d['agent_config'] = {}
            d.pop('agent_config_json', None)
        try:
            d['keywords'] = _json.loads(d.pop('keywords_json', '[]') or '[]')
        except Exception:
            d['keywords'] = []
            d.pop('keywords_json', None)
        bots.append(d)
    return {"code": 0, "data": bots}
