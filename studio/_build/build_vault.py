import json,re,os,shutil
D=json.load(open('/workspace/work/ncd/site-data.json'))
H=open('/workspace/work/in1130/【先读我】交接规则_HANDOFF.md',encoding='utf8').read()
V='/workspace/work/ncd/vault'
shutil.rmtree(V,ignore_errors=True)
BAD=re.compile(r'token|密码|password|@|everest|wanglei|live\.com|ghp_|secret|密钥',re.I)
def clean(t):
    return '\n'.join(l for l in t.split('\n') if not BAD.search(l))
def safe(n): return re.sub(r'[\\/:*?"<>|]','·',n).strip()[:60]
def w(path,fm,body):
    p=os.path.join(V,path); os.makedirs(os.path.dirname(p),exist_ok=True)
    y='---\n'+''.join(f'{k}: {json.dumps(v,ensure_ascii=False) if isinstance(v,list) else v}\n' for k,v in fm.items())+'---\n'
    open(p,'w',encoding='utf8').write(y+clean(body).strip()+'\n')
WN={x['id']:x['name'] for x in D['WORLDS']}; WN['gn']='门户'
# 七世界
LEFT={'02':['1280×720 左栏需滚动;星尺变高;桌面 3D 刻度标签 <44px;手机画质面板被软渲染提示盖住','3-7 未修:手机大爆炸后 tooltip 残留;软渲染键盘提示叠两条;high 玻璃竖条光斑;离线重载待真机','3-8:沙箱 2 核默认 2D,swiftshader 3D 首屏约 10s,待真机','物理复核四项:α→Z_max、Q/Λ 阈值、a_i=0.1、宜居带简化','3-6 美术评审三档截图待王磊看'],
'07':['1000×760 / 1440×900 展开播报时天宫/ISS 标签压面板(放宽 sh-cast.js 尺寸条件可修)','默认宇宙恒星 6286K 待物理复核','无语言切换']}
def brs(wid): return [b for b in D['BRIDGES'] if b['a']['w']==wid or b['b']['w']==wid]
def bname(b): return f"{b['a']['id']} ⇄ {b['b']['id']}"
for x in D['WORLDS']:
    lines=[f"# {x['name']} {x['en']}",f"学科:{x['field']} · 天{x['star'][-1] if False else ''}{x['star']}星 · /{x['href']}",x['desc'],'','## 现状']+['- '+m for m in x['meta']]
    if x['id'] in LEFT: lines+=['','## 遗留(11-25 交接)']+['- '+i for i in LEFT[x['id']]]
    lines+=['','## 星桥']+[f"- [[{bname(b)}]]" for b in brs(x['id'])]
    w(f"05-方法库/01-七世界/{x['id']} {x['name']}.md",{'title':x['name'],'tags':[x['name'],x['field']]},'\n'.join(lines))
# 门户、深空
w("05-方法库/01-七世界/00 门户.md",{'title':'门户','tags':['门户']},"# 创世计划门户\n根 index.html,总指挥维护;线上基线 main e6da237,根 sw.js 不改。\n\n## 遗留(11-25 交接)\n- 背景三层与世界球待真机观感\n- 801–900 宽树冠两侧排版待王磊认可\n- 深空 2.0 星球偏暗\n- p3menu.js 确认后可删\n- 高档真 GPU 帧率未测\n\n见 [[深空]] · [[星历回报]]")
NETR=[("铁从哪里来",["02","03","07","04"]),("潮汐锁定",["02","07","04"]),("一场疫情的数学",["01","04","06","05"]),("一次提问的能量",["01","05","02","03"]),("卫星钟为什么要调慢",["01","07","02"]),("你身上的碘从哪来",["02","03","07","04"]),("那块骨头有多老",["03","04","06","01"])]
w("05-方法库/01-七世界/08 深空.md",{'title':'深空','tags':['深空','门户']},"# 深空 /deep/\n四层纵深:星辰(高中推导)、星系(大学建模)、星河(生活决策)、星穹(前沿沙盒);模型炼炉、前沿卡。\n\n## 星网航线\n"+'\n'.join(f"- [[航线·{t}]]" for t,_ in NETR))
for t,p in NETR:
    w(f"05-方法库/03-星网航线/航线·{t}.md",{'title':'航线·'+t,'tags':['星网']+[WN[i] for i in p]},f"# 航线 · {t}\n跨 {len(p)} 个世界:"+' → '.join(f'[[{WN[p_]}]]' for p_ in p))
# 星桥
for b in D['BRIDGES']:
    st='已通' if b['a']['href'] and b['b']['href'] else '单端开放(预留)'
    A,B=b['a'],b['b']
    w(f"05-方法库/02-星桥/{safe(bname(b))}.md",{'title':bname(b),'tags':['星桥',WN[A['w']],WN[B['w']]]},
      f"# {bname(b)}\n状态:{st}\n\n- {A['id']}「{A['title']}」 · [[{WN[A['w']]}]]\n- {B['id']}「{B['title']}」 · [[{WN[B['w']]}]]")
# 铁律 §5.x
secs=re.split(r'\n(?=### 5\.)',H.split('\n## 5. ')[1].split('\n## 6. ')[0])
for s in secs[1:]:
    head=s.split('\n')[0].replace('### ','').strip(); body='\n'.join(s.split('\n')[1:])
    short=re.sub(r'\(v[\d.]+ 起[^)]*\)','',head).strip()
    name=re.sub(r'^5\.\d+(\.\d+)?\s*','',short).strip()
    body=body.strip()[:900]
    w(f"05-方法库/04-铁律/{safe(short)}.md",{'title':name,'tags':['铁律']},f"# {short}\n{body}")
# 作品:星历最新 30
for i,c in enumerate(D['CHANGELOG'][:30]):
    wn=WN.get(c['w'],c['w']); t=f"{wn} {c['v']}"
    link=f"[[{wn}]]"
    w(f"02-作品库/{c['d']} {safe(t)}.md",{'title':t,'date':c['d']+' 20:00','media':'images','views':0,'tags':[wn,'星历']},f"{c['t']}\n\n所属:{link}")
# 选题
IDEAS=[("天枢播报面板压字","高","待写","1000×760 / 1440×900 展开播报时天宫/ISS 标签压面板,放宽 sh-cast.js 尺寸条件。[[天枢]]"),
("宙律 1280×720 左栏与 3-7 3-8 遗留","高","待写","左栏需滚动、tooltip 残留、软渲染提示叠两条等。[[宙律]]"),
("HANDOFF v4.24","高","已转草稿","同步 .docx、整理 §9 开场提示词(旧 bundle 合并步骤已过时)。[[上线同步]]"),
("创世计划内容工作台","高","已转草稿","把 HANDOFF、星历、星桥做成神经网络看板,放 /studio/。"),
("门户真机观感与 801–900 排版","中","待扩展","背景三层、世界球、树冠两侧排版待王磊认可。[[门户]]"),
("深空 2.0 星球偏暗","中","待扩展","[[深空]]"),
("物理复核四项","中","待扩展","α→Z_max、Q/Λ 阈值、a_i=0.1、宜居带简化;另天枢默认恒星 6286K。[[宙律]]"),
("3-6 美术评审三档截图","中","待扩展","待王磊看。[[宙律]]"),
("p3menu.js 清理","低","待写","确认后可删。[[门户]]"),
("天枢语言切换","低","待写","[[天枢]]"),
("AI 伙伴「萤」是否全系列标配","低","待扩展","HANDOFF §7-2,待决。"),
("Genesis Core 共享库","低","待扩展","共享进度、图谱渲染器、向导、声音引擎、主题。HANDOFF §7-3。"),
("商业化口径","低","待扩展","学生免费,向素养课机构收费,王磊未定。HANDOFF §7-9。"),
("宣传物料角标统一 /07","低","待写","HANDOFF §7-11。"),
("sh.eclipse 星桥对端","低","待扩展","日月食实验室对端待定。[[sh.eclipse ⇄ ma.scale]]")]
for t,p,s,n in IDEAS:
    w(f"04-选题池/{safe(t)}.md",{'状态':s,'优先级':p,'平台':'创世计划','备注':n.replace('\n',' ').replace(':','：')},n)
# 草稿
w("03-创作台/HANDOFF v4.24.md",{'来源选题':'HANDOFF v4.24'},"【草稿】v4.24 待改:\n1. 云盘 .docx 从 v4.21 同步到最新。\n2. §9 开场提示词去掉旧 bundle 合并步骤,指向最新交接。\n3. §5.15 额度正文更新为:日 88–94% 停手;月池 94% 写交接、96% 停手。\n4. 登记内容工作台 /studio/。\n参照 [[上线同步]] · [[「总指挥接手」一句话接续]]")
w("03-创作台/创世计划内容工作台.md",{'来源选题':'创世计划内容工作台'},"【草稿】五只水母:作品库=星历最新 30 条;概念网络=七世界与星桥标签;方法库=七世界状态、星桥、星网航线、铁律;选题池=待放行开发单与待决事项;创作台=交接与方案草稿。\n数据由 gen/build_vault.py 从门户 CHANGELOG、BRIDGES 与 HANDOFF 生成,重跑即更新。参照 [[门户]]")
w("03-创作台/总指挥交接 2026-11-25.md",{},"【草稿】线上 main e6da237;当日上线:宙律 3.0 α7–α8.1、天枢 M4y、门户 3.0 收尾与世界球。下一单候选:天枢播报压字、宙律 1280 左栏、HANDOFF v4.24。参照 [[宙律]] [[天枢]] [[门户]]")
print('ok', sum(len(f) for _,_,f in os.walk(V)))
