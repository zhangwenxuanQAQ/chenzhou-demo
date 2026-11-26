import pandas as pd
import xlrd

# 读取 .xls 文件
xls_file = r'e:\project_git\chenzhou-demo\企业数据填报一件事\省市场监督局\企业数据填报-市监信息项（0905）(1).xls'
rb = xlrd.open_workbook(xls_file)
print(f"=== 市监信息项.xls ===")
print(f"Sheets: {rb.sheet_names()}\n")
for s in rb.sheet_names():
    sheet = rb.sheet_by_name(s)
    print(f"--- Sheet: {s} (rows={sheet.nrows}, cols={sheet.ncols}) ---")
    for row in range(min(sheet.nrows, 80)):
        vals = [str(sheet.cell(row, col).value).strip() for col in range(sheet.ncols)]
        if any(vals):
            print(f"Row {row}: {' | '.join(v[:40] for v in vals)}")
    print()

# 读取 .xlsx 文件
xlsx_file = r'e:\project_git\chenzhou-demo\企业数据填报一件事\省市场监督局\企业数据填报"一件事"用户须知及智能导办（0905）.xlsx'
all_sheets = pd.read_excel(xlsx_file, sheet_name=None, header=None)
print(f"\n=== 用户须知及智能导办.xlsx ===")
print(f"Sheets: {list(all_sheets.keys())}")
for name, df in all_sheets.items():
    print(f"\n--- Sheet: {name} (shape={df.shape}) ---")
    # Show first 50 rows
    for idx, row in df.head(50).iterrows():
        vals = [str(v).strip() if pd.notna(v) else '' for v in row]
        if any(vals):
            print(f"  {': '.join(v[:50] for v in vals if v)}")
