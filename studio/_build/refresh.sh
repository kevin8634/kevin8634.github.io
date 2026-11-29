#!/bin/bash
# 重建创世计划内容工作台数据并构建 dist(只读本地文件,不联网)
set -e
cd /workspace/work/ncd
python3 gen/build_vault.py
cd repo
node scripts/import-notes.mjs --vault ../vault --account "创世计划 Genesis" --followers 0 --max-works 30 --max-notes 90
python3 - <<'PY'
import re,datetime
p='src/data/my-data.js';s=open(p,encoding='utf8').read()
d=datetime.datetime.utcnow()+datetime.timedelta(hours=8)
s=re.sub(r'"capturedAt": "[^"]*"','"capturedAt": "%s"'%d.strftime('%Y-%m-%d'),s,1)
s=s.replace('"source": "导入自本地笔记"','"source": "门户星历与星桥(main)+ HANDOFF 与交接文档"',1)
open(p,'w',encoding='utf8').write(s)
c='src/config.js';t=open(c).read()
t=re.sub(r"storagePrefix: 'gn:studio:d\d+'","storagePrefix: 'gn:studio:d%s'"%d.strftime('%Y%m%d%H%M'),t)
open(c,'w').write(t)
PY
npm run verify | tail -1
npm run build | tail -1
