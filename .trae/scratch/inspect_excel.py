import os
import openpyxl

fill_dir = os.path.join(r'E:\project_git\chenzhou-demo', '企业数据填报一件事')

# Read the main xlsx file completely
for f in os.listdir(fill_dir):
    full = os.path.join(fill_dir, f)
    if f.endswith('.xlsx'):
        print(f'=== {f} ===')
        wb = openpyxl.load_workbook(full)
        for name in wb.sheetnames:
            sheet = wb[name]
            print(f'  Sheet: {name} ({sheet.max_row} rows, {sheet.max_column} cols)')
            for i, row in enumerate(sheet.iter_rows(min_row=1, max_row=sheet.max_row, values_only=True)):
                cells = [str(c) if c is not None else '' for c in row]
                line = ' | '.join(cells).strip(' |')
                if line:
                    print(f'  [{i+1}] {line}')

# Also check 省人社厅
sub_rsgt = os.path.join(fill_dir, '省人社厅')
if os.path.isdir(sub_rsgt):
    print(f'\nFiles in 省人社厅:')
    for f in os.listdir(sub_rsgt):
        print(f'  {f}')
        full = os.path.join(sub_rsgt, f)
        if f.endswith('.docx'):
            print(f'  (docx - needs different extraction)')

# Check 省医保局
sub_ybj = os.path.join(fill_dir, '省医保局')
if os.path.isdir(sub_ybj):
    print(f'\nFiles in 省医保局:')
    for f in os.listdir(sub_ybj):
        print(f'  {f}')

# Check 省商务厅
sub_sw = os.path.join(fill_dir, '省商务厅')
if os.path.isdir(sub_sw):
    print(f'\nFiles in 省商务厅:')
    for f in os.listdir(sub_sw):
        print(f'  {f}')

# Check 省海关
sub_hg = os.path.join(fill_dir, '省海关')
if os.path.isdir(sub_hg):
    print(f'\nFiles in 省海关:')
    for f in os.listdir(sub_hg):
        print(f'  {f}')

# Check 省税务局 - 35 tables
sub_sy = os.path.join(fill_dir, '省税务局')
if os.path.isdir(sub_sy):
    print(f'\nFiles in 省税务局:')
    for f in os.listdir(sub_sy):
        print(f'  {f}')
