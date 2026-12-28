# SPDX-License-Identifier: GPL-3.0-only
"""Reproduce agreement for the original workbook, without later confirmations."""
import json
from openpyxl import load_workbook
def generate(workbook,out):
    wb=load_workbook(workbook,read_only=True,data_only=True);rows=list(wb.active.values)[1:];wb.close()
    n=len(rows)
    if not n:raise ValueError("No eligible ratings")
    result=[]
    for i in range(5):
        equal=sum(r[2][i]==r[3][i] for r in rows);a=sum(r[2][i]=='1' for r in rows)/n;b=sum(r[3][i]=='1' for r in rows)/n
        pe=a*b+(1-a)*(1-b)
        result.append({'domain':f'D{i+1}','agreement_n':equal,'N':n,'kappa':round((equal/n-pe)/(1-pe),3)})
    out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    return result
