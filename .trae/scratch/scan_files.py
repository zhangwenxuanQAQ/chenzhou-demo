# -*- coding: utf-8 -*-
import os, io, zipfile
import xml.etree.ElementTree as ET

base = r'E:\project_git\chenzhou-demo\企业数据填报一件事'
out = []
for root, dirs, files in os.walk(base):
    for f in files:
        if f.startswith('~$'):
            continue
        p = os.path.join(root, f)
        rel = os.path.relpath(p, base)
        size = os.path.getsize(p)
        out.append(f'{rel} | {size} bytes')

print('\n'.join(sorted(out)))
print('\n\n=== 省海关 xlsx ===')
import openpyxl
hg = os.path.join(base, '省海关', '智能表单信息项（长沙海关）.xlsx')
if os.path.exists(hg):
    wb = openpyxl.load_workbook(hg)
    for name in wb.sheetnames:
        sh = wb[name]
        print(f'SHEET {name}: {sh.max_row} x {sh.max_column}')
        for i, row in enumerate(sh.iter_rows(min_row=1, max_row=min(8, sh.max_row), values_only=True)):
            print(' ', [str(c)[:40] if c is not None else '' for c in row])

print('\n\n=== 市监 xls ===')
import xlrd
sj = os.path.join(base, '省市场监督局', '企业数据填报-市监信息项（0905）(1).xls')
if os.path.exists(sj):
    wb = xlrd.open_workbook(sj)
    for sh in wb.sheets():
        print(f'SHEET {sh.name}: {sh.nrows} x {sh.ncols}')
        for i in range(min(8, sh.nrows)):
            print(' ', [str(sh.cell_value(i, j))[:40] for j in range(sh.ncols)])

print('\n\n=== 税务局 35张表 ===')
sy = os.path.join(base, '省税务局', '35张表（定）')
if os.path.isdir(sy):
    for f in sorted(os.listdir(sy)):
        if f.startswith('~$'): continue
        print(' ', f, os.path.getsize(os.path.join(sy, f)))
