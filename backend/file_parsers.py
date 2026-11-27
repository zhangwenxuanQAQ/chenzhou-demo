"""
File parsers - 提取 pdf/docx/doc 等文档中的文本，
用于 AI 识别接口在服务器侧解析上传文件。
"""
import os
import io
import re
import logging

logger = logging.getLogger(__name__)

TEXT_EXTS = {'.txt', '.csv', '.md', '.json', '.html', '.htm', '.xml',
             '.yaml', '.yml', '.js', '.py', '.log', '.toml', '.ini', '.cfg', '.sql'}

MAX_CHARS = 30000  # 单个文件提取上限，防止 prompt 过大


def read_file_text(file_bytes: bytes, filename: str = '') -> str:
    """根据扩展名选择解析器，返回纯文本。无法解析则抛异常。"""
    if not file_bytes:
        return ''
    ext = os.path.splitext(filename or '')[1].lower()

    if ext == '.pdf':
        return _parse_pdf(file_bytes)
    if ext == '.docx':
        return _parse_docx(file_bytes)
    if ext in ('.xlsx', '.xlsm', '.xls'):
        return _parse_excel(file_bytes)
    if ext in TEXT_EXTS:
        for enc in ('utf-8', 'gbk', 'latin-1'):
            try:
                return file_bytes.decode(enc)[:MAX_CHARS]
            except UnicodeDecodeError:
                continue
        return file_bytes.decode('utf-8', errors='ignore')[:MAX_CHARS]

    raise ValueError(f"不支持的文件类型: {ext or 'unknown'}")


def _parse_pdf(file_bytes: bytes) -> str:
    try:
        import pdfplumber
    except ImportError:
        raise ValueError("服务器缺少 pdfplumber，无法解析 PDF")
    parts = []
    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        for page in pdf.pages:
            if len(''.join(parts)) > MAX_CHARS:
                break
            text = page.extract_text() or ''
            parts.append(text)
    return '\n'.join(parts)[:MAX_CHARS]


def _parse_docx(file_bytes: bytes) -> str:
    """python-docx 未安装时兜底：直接读 zip 里的 word/document.xml 抽取 <w:t> 文本"""
    try:
        import docx  # 优先用 python-docx
        doc = docx.Document(io.BytesIO(file_bytes))
        return '\n'.join(p.text for p in doc.paragraphs if p.text)[:MAX_CHARS]
    except ImportError:
        pass

    import zipfile
    with zipfile.ZipFile(io.BytesIO(file_bytes)) as z:
        if 'word/document.xml' not in z.namelist():
            raise ValueError("不是合法的 .docx 文件")
        xml = z.read('word/document.xml').decode('utf-8', errors='ignore')
    # 匹配 <w:t>...</w:t> 文本节点
    texts = re.findall(r'<w:t[^>]*>([^<]*)</w:t>', xml)
    return ''.join(texts).strip()[:MAX_CHARS]


def _parse_excel(file_bytes: bytes) -> str:
    """解析 xlsx 为结构化文本：保留章节标题行与表头，逐行输出单元格。"""
    try:
        import openpyxl
    except ImportError:
        raise ValueError("服务器缺少 openpyxl，无法解析 Excel")
    wb = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True, read_only=True)
    out = []
    total = 0
    for ws in wb.worksheets:
        out.append(f"=== 工作表：{ws.title} ===")
        for row in ws.iter_rows(values_only=True):
            vals = []
            for c in row:
                v = '' if c is None else str(c).replace('\n', ' ').replace('\r', ' ').strip()
                vals.append(v)
            # 去掉尾部空列
            while vals and not vals[-1]:
                vals.pop()
            if not vals:
                continue
            line = ' | '.join(vals)
            out.append(line)
            total += len(line)
            if total > MAX_CHARS:
                out.append('...（内容过长，已截断）')
                return '\n'.join(out)[:MAX_CHARS]
    return '\n'.join(out)[:MAX_CHARS]
