# -*- coding: utf-8 -*-
import zipfile, os
import xml.etree.ElementTree as ET

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'

def cell_text(cell):
    parts = []
    for t in cell.iter(W+'t'):
        if t.text:
            parts.append(t.text)
    return ''.join(parts).strip()

def extract(path):
    with zipfile.ZipFile(path) as z:
        xml_content = z.read('word/document.xml')
    root = ET.fromstring(xml_content)
    out = []
    body = root.find(W+'body')
    # walk paragraphs and tables in order
    for el in body:
        tag = el.tag.replace(W, '')
        if tag == 'p':
            parts = [t.text for t in el.iter(W+'t') if t.text]
            line = ''.join(parts).strip()
            if line:
                out.append('P: ' + line)
        elif tag == 'tbl':
            out.append('--- TABLE ---')
            for tr in el.findall(W+'tr'):
                cells = [cell_text(tc) for tc in tr.findall(W+'tc')]
                line = ' | '.join(cells).rstrip(' |')
                if line.strip():
                    out.append('T: ' + line)
            out.append('--- END TABLE ---')
    return out

base = r'E:\project_git\chenzhou-demo\企业数据填报一件事'
files = [
    ('省人社厅', '成果4：每个事项的《表单信息项梳理表》（模板）--省人社厅(1).docx'),
    ('省医保局', '成果4：每个事项的《表单信息项梳理表》（模板）--省医保局.docx'),
    ('省商务厅', '表单信息梳理表(1).docx'),
]
for sub, fn in files:
    p = os.path.join(base, sub, fn)
    print('\n\n' + '='*80)
    print('FILE:', sub + '/' + fn)
    print('='*80)
    for line in extract(p):
        print(line)
