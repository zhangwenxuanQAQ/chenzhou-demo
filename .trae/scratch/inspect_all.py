import os
import openpyxl
import zipfile
import xml.etree.ElementTree as ET

base = r'E:\project_git\chenzhou-demo\企业数据填报一件事'

# 1. 省海关 xlsx
hg_xlsx = os.path.join(base, '省海关', '智能表单信息项（长沙海关）.xlsx')
if os.path.exists(hg_xlsx):
    print('=== 省海关 智能表单信息项（长沙海关）.xlsx ===')
    wb = openpyxl.load_workbook(hg_xlsx)
    for name in wb.sheetnames:
        sheet = wb[name]
        print(f'  Sheet: {name} ({sheet.max_row} rows, {sheet.max_column} cols)')
        for i, row in enumerate(sheet.iter_rows(min_row=1, max_row=sheet.max_row, values_only=True)):
            cells = [str(c) if c is not None else '' for c in row]
            line = ' | '.join(cells).strip(' |')
            if line:
                print(f'  [{i+1}] {line}')

# 2. 市监信息项.xls (old format - try with xlrd or openpyxl)
sj_xls = os.path.join(base, '省市场监督局', '企业数据填报-市监信息项（0905）(1).xls')
if os.path.exists(sj_xls):
    try:
        import xlrd
        print(f'\n=== 省市场监督局 市监信息项.xls ===')
        wb = xlrd.open_workbook(sj_xls)
        for sheet in wb.sheets():
            print(f'  Sheet: {sheet.name} ({sheet.nrows} rows, {sheet.ncols} cols)')
            for i in range(min(sheet.nrows, 30)):
                cells = [str(sheet.cell_value(i, j)) if sheet.cell_value(i, j) else '' for j in range(sheet.ncols)]
                line = ' | '.join(cells).strip(' |')
                if line:
                    print(f'  [{i+1}] {line}')
    except ImportError:
        print(f'\n=== 省市场监督局 市监信息项.xls (xlrd not installed) ===')
    except Exception as e:
        print(f'\n=== 省市场监督局 市监信息项.xls Error: {e} ===')

# 3. Extract text from docx files
def extract_docx_text(path):
    with zipfile.ZipFile(path) as z:
        xml_content = z.read('word/document.xml')
    root = ET.fromstring(xml_content)
    texts = []
    for para in root.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p'):
        para_texts = []
        for t in para.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t'):
            if t.text:
                para_texts.append(t.text)
        line = ''.join(para_texts).strip()
        if line:
            texts.append(line)
    return texts

docx_files = [
    (base, '省人社厅', '成果4：每个事项的《表单信息项梳理表》（模板）--省人社厅(1).docx'),
    (base, '省医保局', '成果4：每个事项的《表单信息项梳理表》（模板）--省医保局.docx'),
    (base, '省商务厅', '表单信息梳理表(1).docx'),
]

for b, sub, fname in docx_files:
    full = os.path.join(b, sub, fname)
    if os.path.exists(full):
        print(f'\n=== {sub}/{fname} ===')
        lines = extract_docx_text(full)
        for line in lines[:50]:
            print(f'  {line}')

# 4. 省税务局 35张表
sy_dir = os.path.join(base, '省税务局', '35张表（定）')
if os.path.isdir(sy_dir):
    print(f'\n=== 省税务局 35张表（定） ===')
    files = sorted(os.listdir(sy_dir))
    for f in files:
        if f.startswith('~$'):
            continue
        print(f'  {f}')
