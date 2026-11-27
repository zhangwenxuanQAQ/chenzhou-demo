# -*- coding: utf-8 -*-
import openpyxl, os

base = r'E:\project_git\chenzhou-demo\企业数据填报一件事'
path = os.path.join(base, '企业数据填报“一件事”用户须知及智能导办（0905）(1).xlsx')
wb = openpyxl.load_workbook(path)
print('SHEETS:', wb.sheetnames)
for name in wb.sheetnames:
    sh = wb[name]
    print(f'\n===== Sheet: {name} ({sh.max_row} x {sh.max_column}) =====')
    for i, row in enumerate(sh.iter_rows(values_only=True)):
        cells = [str(c).replace('\n', '\\n').strip() if c is not None else '' for c in row]
        line = ' | '.join(cells).rstrip(' |')
        if line.strip():
            print(f'[{i+1}] {line}')
