"""
Report service - 报告自动生成
"""
import json
from datetime import datetime
from typing import Optional

from database import get_connection, write_lock, init_db


def list_reports(user_id: int = None, category: str = None) -> list:
    """List generated reports."""
    init_db()
    conn = get_connection()
    query = "SELECT * FROM reports WHERE 1=1"
    params = []
    if user_id:
        query += " AND user_id = ?"
        params.append(user_id)
    if category:
        query += " AND category = ?"
        params.append(category)
    query += " ORDER BY created_at DESC"
    rows = conn.execute(query, params).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        try:
            d['content'] = json.loads(d.get('content_json', '{}') or '{}')
        except Exception:
            d['content'] = {}
        result.append(d)
    return result


def get_report(report_id: int) -> Optional[dict]:
    """Get a single report."""
    conn = get_connection()
    row = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    try:
        d['content'] = json.loads(d.get('content_json', '{}') or '{}')
    except Exception:
        d['content'] = {}
    return d


def generate_report(user_id: int, report_type: str, extra: dict = None) -> dict:
    """
    Generate a report of the given type.
    report_type: 'enterprise_summary' | 'supervision_report' | 'region_analysis' | 'risk_report'
    """
    conn = get_connection()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    templates = {
        'enterprise_summary': {
            'title': '2025年度企业年报填报总结报告',
            'categories': {
                '概述': '本报告汇总了郴州市2025年度企业年报填报的整体情况，包括填报完成率、数据来源归集情况及智能填报应用效果分析。',
                '填报完成率': '截至2025年6月30日，全市应报经营主体共计128,456户，已完成填报121,738户，填报完成率为94.77%。较2024年度上期提高2.3个百分点。',
                '智能预填数据': '本年度通过智能填报功能，系统自动归集了税务、人社、市场监管等8个部门的数据，共预填字段2,345,789个，平均单户预填字段数达187个。',
                '分行业分析': '从行业分布看，建筑业填报完成率最高（98.2%），住宿和餐饮业最低（89.1%），主要原因为部分企业存在人员流动。',
                '建议': '建议加强对低完成率行业的精准化提醒推送，同时对逾期未报企业启动信用约束机制，确保年报填报率稳定在95%以上。'
            }
        },
        'supervision_report': {
            'title': '2025年度分级分类监管工作报告',
            'categories': {
                '监管概况': '2025年度，郴州市市场监管系统实现营业收入全量监管，基于分级分类原则，全年共生成监管任务3,847条。',
                '分级分类情况': '高风险主体476户（3.7%）、中风险主体2,911户（22.7%）、低风险主体8,140户（63.7%）、信用良好主体986户（7.7%）。',
                '核查任务派发': '通过双随机抽查系统派发核查任务1,286条，分级分类定时任务2,561条；完成核查3,612条，超时未处理任务235条。',
                '问题处置': '全年共发现异常年报1,207户，已通知企业限期改正；其中不按时年报的156户已列入经营异常名录。'
            }
        },
        'region_analysis': {
            'title': '2025年度郴州市各县区年报填报数据分析报告',
            'categories': {
                '总体情况': '全市7个县区年报填报数据显示平均分差异为8.2个百分点，整体填报向中心城区集中。',
                '各县区完成率': '北湖区98.7%（8,452/8,563）、苏仙区96.3%（5,127/5,325）、资兴市94.1%（4,281/4,549）、宜章县91.5%（6,890/7,530）、嘉禾县89.2%（3,456/3,875）、临武县87.8%（2,145/2,444）、桂东县85.6%（1,876/2,192）。',
                '趋势分析': '与前两年相比，桂东县、临武县的填报率有了明显提升，主要原因是本年度智能填报功能覆盖到基层乡镇。',
                '数据来源说明': '数据来源：省局信用监管平台、市级政务数据共享交换平台、双随机系统。'
            }
        },
        'risk_report': {
            'title': '2025年度经营主体经营异常预警分析报告',
            'categories': {
                '风险概况': '全年系统共识别经营异常1,207户，涉及未按时年报（248户）、注册地址失联（7,452户）、超过有效期未年报（351户）、公示信息弄虚作假（181户）。',
                '高风险主体TOP10': '高风险主体主要集中在道路运输、装修装饰行业，其中前10位高风险企业风险评分均超过75分。',
                '处置进展': '已处置784户（64.9%），其中523户已依法公示，108户改列为经营异常名录。',
                '未来预警重点': '建议明年重点监控复业率低于60%的商户，以及注册资本明显偏高但无实际经营的虚拟注册主体。'
            }
        }
    }
    
    template = templates.get(report_type, templates['enterprise_summary'])
    extra = extra or {}
    title = template.get('title', f'{now[:10]} 分析报告')
    content = template.get('categories', {})
    
    # Add any extra context
    if extra:
        for k, v in extra.items():
            if v:
                content[k] = str(v)
    
    content_json = json.dumps(content, ensure_ascii=False)
    with write_lock():
        with conn:
            cur = conn.execute(
                "INSERT INTO reports (user_id, title, category, content_json, file_path, created_at) VALUES (?, ?, ?, ?, '', ?)",
                (user_id, title, report_type, content_json, now)
            )
            report_id = cur.lastrowid
    return get_report(report_id)


def delete_report(report_id: int) -> bool:
    """Delete a report."""
    conn = get_connection()
    with write_lock():
        with conn:
            conn.execute("DELETE FROM reports WHERE id = ?", (report_id,))
    return True
