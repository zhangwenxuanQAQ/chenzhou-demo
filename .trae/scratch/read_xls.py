# -*- coding: utf-8 -*-
import xlrd, os, json

base = r'E:\project_git\chenzhou-demo\企业数据填报一件事\省市场监督局'
files = os.listdir(base)
print("FILES:", files)
for f in files:
    if f.startswith('~$'):
        continue
    if f.endswith('.xls'):
        path = os.path.join(base, f)
        print("\n=======", f, "=======")
        wb = xlrd.open_workbook(path)
        for sh in wb.sheets():
            print(f"\n--- Sheet: {sh.name} ({sh.nrows} rows x {sh.ncols} cols) ---")
            for i in range(sh.nrows):
                cells = []
                for j in range(sh.ncols):
                    v = sh.cell_value(i, j)
                    if isinstance(v, float) and v == int(v):
                        v = int(v)
                    cells.append(str(v).strip() if v != '' else '')
                line = ' | '.join(cells).rstrip(' |')
                if line.strip():
                    print(f"[{i+1}] {line}")
