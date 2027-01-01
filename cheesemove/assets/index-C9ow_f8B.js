(function(){const t=document.createElement("link").relList;if(t&&t.supports&&t.supports("modulepreload"))return;for(const a of document.querySelectorAll('link[rel="modulepreload"]'))i(a);new MutationObserver(a=>{for(const n of a)if(n.type==="childList")for(const l of n.addedNodes)l.tagName==="LINK"&&l.rel==="modulepreload"&&i(l)}).observe(document,{childList:!0,subtree:!0});function s(a){const n={};return a.integrity&&(n.integrity=a.integrity),a.referrerPolicy&&(n.referrerPolicy=a.referrerPolicy),a.crossOrigin==="use-credentials"?n.credentials="include":a.crossOrigin==="anonymous"?n.credentials="omit":n.credentials="same-origin",n}function i(a){if(a.ep)return;a.ep=!0;const n=s(a);fetch(a.href,n)}})();const de=[{path:"/",label:"首页"},{path:"/product",label:"产品"},{path:"/games",label:"游戏库"},{path:"/download",label:"下载"},{path:"/tutorial",label:"教学"},{path:"/solutions",label:"场景合作"},{path:"/news",label:"新闻"},{path:"/about",label:"关于我们"},{path:"/contact",label:"联系我们"}],pe=[{id:"business",name:"商务",full:"商务版",desc:"暗夜工作室 · 3D 主机"},{id:"kitchen",name:"午夜厨房",full:"午夜厨房",desc:"月夜厨房 · 奶酪争夺战"},{id:"stage",name:"派对舞台",full:"奶酪派对舞台",desc:"聚光灯 · 跳舞对决"}],we=[{icon:"hand",title:"无手柄 · 纯体感",text:"示例文案：插上电视，站到摄像头前就能玩，不用握任何手柄或穿戴设备。"},{icon:"ai",title:"AI 骨骼识别",text:"示例文案：摄像头实时识别全身关键点，动作越标准，得分越高。"},{icon:"family",title:"全家一起玩",text:"示例文案：支持多人同屏，老人孩子都能上手，客厅秒变运动场。"}],he=[{id:"all",label:"全部"},{id:"sport",label:"运动"},{id:"family",label:"亲子"},{id:"fitness",label:"健身"},{id:"party",label:"派对"},{id:"edu",label:"教育"}],ve=[{id:"dance",name:"街舞 DANCE",cat:"party",players:"1–2 人",tag:"人气",desc:"跟着节拍做动作，AI 实时给每个动作打分。"},{id:"tennis",name:"示例 · 体感网球",cat:"sport",players:"1–2 人",desc:"挥动手臂击球，练反应也练协调。"},{id:"jump",name:"示例 · 奶酪跳跳",cat:"family",players:"1–4 人",desc:"亲子一起跳起来，接住掉落的奶酪。"},{id:"fit",name:"示例 · 燃脂 15 分钟",cat:"fitness",players:"1 人",desc:"跟练课程，自动计数与动作纠正。"},{id:"pk",name:"示例 · 鼠鼠大乱斗",cat:"party",players:"2–4 人",desc:"派对对战，谁动得快谁赢。"},{id:"abc",name:"示例 · 字母捕手",cat:"edu",players:"1–2 人",desc:"用身体去“抓”字母，边玩边学。"},{id:"run",name:"示例 · 原地快跑",cat:"sport",players:"1–2 人",desc:"原地抬腿冲刺，挑战个人最快纪录。"},{id:"yoga",name:"示例 · 亲子瑜伽",cat:"family",players:"1–2 人",desc:"跟着两只鼠做拉伸，放松又亲密。"},{id:"box",name:"示例 · 节奏拳击",cat:"fitness",players:"1 人",desc:"跟节奏出拳，打出连击。"},{id:"math",name:"示例 · 算数跳格子",cat:"edu",players:"1–2 人",desc:"跳到正确答案的格子里。"}],Ee=[{id:"home",title:"家庭客厅",text:"示例：周末全家一起动，替代刷手机的亲子时光。"},{id:"mall",title:"商场门店",text:"示例：引流互动装置，排行榜带动停留与复购。"},{id:"school",title:"学校体育",text:"示例：课间与体育课辅助，动作数据可视化。"},{id:"care",title:"康养中心",text:"示例：低强度体感训练，适合长者的趣味活动。"},{id:"gym",title:"健身房",text:"示例：团课互动与会员激励玩法。"}],le=[{date:"2026-12-xx",tag:"新品",title:"示例新闻：CHEESE MOVE 首款摄像头体感游戏机即将发布",text:"这里是新闻摘要占位，正式内容待提供。"},{date:"2026-11-xx",tag:"展会",title:"示例新闻：起士妙动亮相某某展会",text:"这里是新闻摘要占位，正式内容待提供。"},{date:"2026-10-xx",tag:"活动",title:"示例新闻：亲子体感挑战赛报名开启",text:"这里是新闻摘要占位，正式内容待提供。"},{date:"2026-09-xx",tag:"公司",title:"示例新闻：起士妙动完成品牌升级",text:"这里是新闻摘要占位，正式内容待提供。"}],$e=[{kind:"客户端 / App",items:[{name:"CHEESE MOVE App（Android）",ver:"v0.0.0 示例",size:"— MB"},{name:"CHEESE MOVE App（iOS）",ver:"v0.0.0 示例",size:"App Store"}]},{kind:"主机固件",items:[{name:"主机固件",ver:"v0.0.0 示例",size:"— MB"}]},{kind:"说明书",items:[{name:"产品使用说明书（PDF）",ver:"第 0 版 示例",size:"— MB"},{name:"快速上手指南（PDF）",ver:"第 0 版 示例",size:"— MB"}]}],Me=[{ver:"v0.0.0 示例",date:"20XX-XX-XX",notes:["示例：首个版本占位","示例：更新内容待提供"]}],ke=[{n:"01",title:"开箱",text:"示例：取出主机、电源线、HDMI 线，检查配件是否齐全。"},{n:"02",title:"连接电视",text:"示例：用 HDMI 线连接电视，接通电源，按下顶部圆形电源键。"},{n:"03",title:"体感校准",text:"示例：站在离电视 2–3 米处，按屏幕提示张开双臂完成校准。"}],Se=[{q:"需要手柄或穿戴设备吗？",a:"示例回答：不需要，摄像头直接识别身体动作。"},{q:"客厅多大空间够玩？",a:"示例回答：建议预留约 2×2 米活动空间（以正式说明书为准）。"},{q:"支持几个人同时玩？",a:"示例回答：视游戏而定，详见游戏库中各游戏的人数说明。"},{q:"会收集我的影像吗？",a:"示例回答：隐私策略待法务确认后填写。"}],xe=[{q:"电视没有画面",a:"示例：检查 HDMI 是否插紧、电视信号源是否切换到对应 HDMI 口。"},{q:"识别不灵敏 / 动作延迟",a:"示例：保证光线充足、避免逆光，重新进行体感校准。"},{q:"无法连接网络",a:"示例：重启路由器与主机，确认 Wi-Fi 密码正确。"}],Le=[{y:"20XX",t:"示例：公司成立"},{y:"20XX",t:"示例：两只鼠 IP 诞生"},{y:"20XX",t:"示例：首款体感游戏机研发"},{y:"2027",t:"示例：产品正式发布（待定）"}],Ae=[{name:"示例成员 A",role:"联合创始人"},{name:"示例成员 B",role:"联合创始人"},{name:"示例成员 C",role:"研发负责人"},{name:"示例成员 D",role:"设计负责人"}],He="2027-03-01T10:00:00+08:00",X={phone:"400-000-0000（示例）",email:"hello@example.com（示例）",address:"广东省深圳市 · 详细地址待提供（示例）",icp:"粤ICP备XXXXXXXX号（示例）"},B=e=>`./img/${e}`,Ce={hand:'<path d="M9 11V5.5a1.5 1.5 0 013 0V11m0-1V4.5a1.5 1.5 0 013 0V11m0-.5V6.5a1.5 1.5 0 013 0V14a7 7 0 01-7 7h-.6a6 6 0 01-4.7-2.3L3.4 15.3a1.6 1.6 0 012.4-2.1L9 15.5V8.5a1.5 1.5 0 013 0"/>',ai:'<circle cx="12" cy="4.5" r="2"/><path d="M12 6.5v6M12 12.5l-4 7M12 12.5l4 7M5 9.5l7-1 7 1"/><circle cx="5" cy="9.5" r="1.3"/><circle cx="19" cy="9.5" r="1.3"/><circle cx="8" cy="19.5" r="1.3"/><circle cx="16" cy="19.5" r="1.3"/>',family:'<circle cx="7" cy="6" r="2.4"/><circle cx="17" cy="6" r="2.4"/><circle cx="12" cy="11" r="1.8"/><path d="M3 20v-4a4 4 0 018 0v4M13 20v-4a4 4 0 018 0v4M10 20v-2.5a2 2 0 014 0V20"/>',sport:'<circle cx="12" cy="12" r="8.5"/><path d="M5 6.5c4 2 4 9 0 11M19 6.5c-4 2-4 9 0 11"/>',fitness:'<path d="M3 9v6M6 7v10M18 7v10M21 9v6M6 12h12"/>',party:'<path d="M4 20l5-14 9 9-14 5zM13 4l1 2M18 6l-2 1M20 10l-2 .5M15 3.5l.5-1"/>',edu:'<path d="M2 8l10-4 10 4-10 4-10-4zM6 10v5c0 1.5 3 3 6 3s6-1.5 6-3v-5"/>',home:'<path d="M3 11l9-7 9 7v9H3z M9 20v-6h6v6"/>',mall:'<path d="M4 8h16l-1 12H5L4 8zM8 8a4 4 0 018 0"/>',school:'<path d="M3 21V10l9-6 9 6v11M8 21v-6h8v6M12 4v4"/>',care:'<path d="M12 20s-8-5-8-11a4.5 4.5 0 018-2.8A4.5 4.5 0 0120 9c0 6-8 11-8 11z"/>',gym:'<path d="M3 9v6M6 7v10M18 7v10M21 9v6M6 12h12"/>',download:'<path d="M12 4v11M7 10l5 5 5-5M4 20h16"/>',play:'<path d="M8 5l11 7-11 7z"/>',arrow:'<path d="M5 12h14M13 6l6 6-6 6"/>',mail:'<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>',phone:'<path d="M5 4h4l2 5-2.5 1.5a11 11 0 005 5L15 13l5 2v4a2 2 0 01-2 2A16 16 0 013 6a2 2 0 012-2z"/>',pin:'<path d="M12 21s-7-6.5-7-12a7 7 0 0114 0c0 5.5-7 12-7 12z"/><circle cx="12" cy="9" r="2.5"/>'},S=(e,t="ico")=>`<svg class="${t}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${Ce[e]||""}</svg>`,Ie=e=>(he.find(t=>t.id===e)||{}).label||"",Z='<span class="sample-tag">示例</span>';function I(e,t,s=""){return`<header class="page-head reveal">
    <p class="kicker">${e}</p>
    <h1>${t}</h1>
    ${s?`<p class="lead">${s}</p>`:""}
  </header>`}function me(e){const t=e.id==="dance"?`<div class="cover cover-dance"><img src="${B("d-blue.webp")}" alt="" loading="lazy"><img src="${B("d-pink.webp")}" alt="" loading="lazy"></div>`:`<div class="cover cover-${e.cat}">${S(e.cat,"cover-ico")}<span class="cover-note">示例封面</span></div>`;return`<article class="game-card card" data-cat="${e.cat}">
    ${t}
    <div class="game-body">
      <div class="game-meta"><span class="chip">${Ie(e.cat)}</span><span class="players">${e.players}</span>${e.tag?`<span class="chip chip-hot">${e.tag}</span>`:""}</div>
      <h3>${e.name}</h3>
      <p>${e.desc}</p>
    </div>
  </article>`}function qe(){return we.map((e,t)=>`<article class="feature card reveal" style="--i:${t}">
    <div class="feature-ico">${S(e.icon)}</div>
    <h3>${e.title}</h3>
    <p>${e.text}</p>
  </article>`).join("")}function ue(e=!1){return Ee.map((t,s)=>`<article class="scene card reveal" style="--i:${s}">
    <div class="scene-ico">${S(t.id)}</div>
    <h3>${t.title}</h3>
    <p>${t.text}</p>
    ${e?'<a class="text-link" href="#/contact">咨询方案 '+S("arrow","ico-sm")+"</a>":""}
  </article>`).join("")}function Oe(e=le.length){return le.slice(0,e).map(t=>`<article class="news-item card reveal">
    <div class="news-meta"><span class="chip">${t.tag}</span><time>${t.date}</time></div>
    <h3>${t.title}</h3>
    <p>${t.text}</p>
  </article>`).join("")}function Y(e,t="提交",s=""){return`<form class="demo-form card" data-demo-form novalidate>
    ${s}
    ${e.map(i=>i.type==="textarea"?`<label class="field field-wide"><span>${i.label}</span><textarea rows="4" placeholder="${i.ph||""}"></textarea></label>`:i.type==="select"?`<label class="field"><span>${i.label}</span><select>${i.options.map(a=>`<option>${a}</option>`).join("")}</select></label>`:`<label class="field"><span>${i.label}</span><input type="${i.type||"text"}" placeholder="${i.ph||""}" /></label>`).join("")}
    <div class="form-foot">
      <button class="btn btn-primary" type="submit">${t}</button>
      <small class="muted">原型阶段：表单仅作展示，不会提交任何信息。</small>
    </div>
  </form>`}function be(){return`<div class="countdown" data-countdown>
    ${["天","时","分","秒"].map(e=>`<div class="cd-cell"><b data-cd="${e}">--</b><span>${e}</span></div>`).join("")}
  </div>
  <p class="muted small">发布日期为占位（示例）：2027-03-01 10:00（北京时间）</p>`}const Fe=()=>`
<section class="hero" id="hero" aria-label="主视觉"></section>

<section class="section" id="features">
  <div class="wrap">
    <div class="sec-head reveal"><p class="kicker">为什么是 CHEESE MOVE</p><h2>站起来，就开始玩</h2></div>
    <div class="grid grid-3">${qe()}</div>
  </div>
</section>

<section class="section section-alt" id="games-pick">
  <div class="wrap">
    <div class="sec-head reveal row-between">
      <div><p class="kicker">游戏库精选</p><h2>一台主机，玩遍全家喜好</h2></div>
      <a class="btn btn-ghost" href="#/games">全部游戏 ${S("arrow","ico-sm")}</a>
    </div>
    <div class="grid grid-4 games-grid">${ve.slice(0,4).map(me).join("")}</div>
  </div>
</section>

<section class="section" id="scenes">
  <div class="wrap">
    <div class="sec-head reveal"><p class="kicker">使用场景</p><h2>客厅之外，也能动起来</h2></div>
    <div class="grid grid-5">${ue()}</div>
  </div>
</section>

<section class="section section-alt" id="teaser">
  <div class="wrap teaser reveal">
    <div class="teaser-copy">
      <p class="kicker">新品预告</p>
      <h2>CHEESE MOVE 首款主机<br>即将上线</h2>
      <p class="lead">示例文案：奶酪块造型、顶置 AI 摄像头，插上电视就能玩。</p>
      ${be()}
      <a class="btn btn-primary" href="#/product">预约上市提醒 ${S("arrow","ico-sm")}</a>
    </div>
    <div class="teaser-art"><img src="${B("console.webp?v=20270101b")}" alt="CHEESE MOVE 主机示意图（插画）" loading="lazy"></div>
  </div>
</section>

<section class="section" id="dl-entry">
  <div class="wrap grid grid-2">
    <article class="cta-card card reveal">
      ${S("download","ico-lg")}
      <h3>下载中心</h3>
      <p>App、固件与说明书（示例占位）。</p>
      <a class="btn btn-ghost" href="#/download">前往下载 ${S("arrow","ico-sm")}</a>
    </article>
    <article class="cta-card card reveal">
      ${S("mail","ico-lg")}
      <h3>购买与合作咨询</h3>
      <p>门店、学校、康养、健身房渠道合作，欢迎联系。</p>
      <a class="btn btn-primary" href="#/contact">联系我们 ${S("arrow","ico-sm")}</a>
    </article>
  </div>
</section>`,Te=()=>`
<div class="wrap page">
  ${I("产品 · 即将上线","CHEESE MOVE 体感游戏机","首款产品正在准备中。留下联系方式，上市第一时间通知你。")}
  <section class="product-teaser grid grid-2">
    <div class="teaser-art card reveal"><img src="${B("console.webp?v=20270101b")}" alt="CHEESE MOVE 主机示意图（插画）"></div>
    <div class="reveal">
      <h2>距离发布还有</h2>
      ${be()}
      <ul class="spec-list">
        <li><b>造型</b><span>奶酪块主机 · 顶置摄像头 ${Z}</span></li>
        <li><b>连接</b><span>HDMI 接电视 ${Z}</span></li>
        <li><b>玩法</b><span>无手柄 AI 骨骼识别 ${Z}</span></li>
        <li><b>价格</b><span>待公布</span></li>
      </ul>
    </div>
  </section>
  <section class="section-tight">
    <h2 class="reveal">预约上市提醒</h2>
    ${Y([{label:"称呼",ph:"例如：王先生"},{label:"手机号",type:"tel",ph:"仅用于上市通知"},{label:"所在城市",ph:"例如：深圳"},{label:"感兴趣的用途",type:"select",options:["家庭","商场门店","学校","康养","健身房","其他"]}],"预约提醒")}
  </section>
</div>`,Pe=()=>`
<div class="wrap page">
  ${I("游戏库","动起来的每一种方式","分类与游戏均为示例，正式游戏名单与封面待提供。")}
  <div class="filters reveal" role="tablist" aria-label="游戏分类">
    ${he.map((e,t)=>`<button class="filter${t===0?" active":""}" role="tab" aria-selected="${t===0}" data-filter="${e.id}">${e.label}</button>`).join("")}
  </div>
  <div class="grid grid-4 games-grid" id="gameGrid">${ve.map(me).join("")}</div>
</div>`,je=()=>`
<div class="wrap page">
  ${I("下载中心","软件、固件与说明书","所有文件与版本号均为示例占位，正式文件待提供。")}
  <div class="grid grid-3">
    ${$e.map(e=>`<section class="dl-group card reveal">
      <h3>${e.kind}</h3>
      <ul>${e.items.map(t=>`<li><div><b>${t.name}</b><small>${t.ver} · ${t.size}</small></div><button class="btn btn-sm btn-ghost" data-demo-btn>${S("download","ico-sm")} 下载</button></li>`).join("")}</ul>
    </section>`).join("")}
  </div>
  <section class="section-tight">
    <h2 class="reveal">更新日志</h2>
    ${Me.map(e=>`<article class="card changelog reveal"><div class="row-between"><b>${e.ver}</b><time class="muted">${e.date}</time></div><ul>${e.notes.map(t=>`<li>${t}</li>`).join("")}</ul></article>`).join("")}
  </section>
</div>`,Be=()=>`
<div class="wrap page">
  ${I("教学","三步开始你的第一局","图文与视频均为示例占位。")}
  <section class="grid grid-3">
    ${ke.map(e=>`<article class="step card reveal"><span class="step-n">${e.n}</span><h3>${e.title}</h3><p>${e.text}</p></article>`).join("")}
  </section>
  <section class="section-tight">
    <h2 class="reveal">视频教程</h2>
    <div class="grid grid-3">
      ${["开箱与连接","体感校准","多人模式"].map(e=>`<article class="video card reveal"><div class="video-thumb">${S("play","ico-lg")}<span class="cover-note">示例视频</span></div><h3>${e}</h3></article>`).join("")}
    </div>
  </section>
  <section class="section-tight grid grid-2">
    <div><h2 class="reveal">常见问题</h2>${Se.map(e=>`<details class="qa card"><summary>${e.q}</summary><p>${e.a}</p></details>`).join("")}</div>
    <div><h2 class="reveal">故障排查</h2>${xe.map(e=>`<details class="qa card"><summary>${e.q}</summary><p>${e.a}</p></details>`).join("")}</div>
  </section>
</div>`,Ve=()=>`
<div class="wrap page">
  ${I("应用场景与合作","把体感带到更多地方","场景介绍为示例文案。")}
  <div class="grid grid-5">${ue(!0)}</div>
  <section class="section-tight">
    <h2 class="reveal">渠道合作申请</h2>
    ${Y([{label:"公司 / 机构名称"},{label:"联系人"},{label:"联系电话",type:"tel"},{label:"合作类型",type:"select",options:["渠道代理","门店加盟","学校采购","康养机构","健身房","其他"]},{label:"合作意向说明",type:"textarea",ph:"所在城市、规模、期望合作方式等"}],"提交申请")}
  </section>
</div>`,_e=()=>`
<div class="wrap page">
  ${I("新闻动态","起士妙动的最新消息","以下新闻均为示例。")}
  <div class="grid grid-2">${Oe()}</div>
</div>`,De=()=>`
<div class="wrap page">
  ${I("公司简介","关于起士妙动","深圳市起士妙动科技有限公司")}
  <section class="grid grid-2 about-intro">
    <div class="reveal">
      <h2>关于我们</h2>
      <p>示例文案：起士妙动专注于摄像头体感游戏机与 AI 动作识别，希望让每个家庭都能放下手机、一起动起来。公司简介正文待提供。</p>
    </div>
    <div class="about-art card reveal"><img src="${B("mascots.webp")}" alt="两只鼠吉祥物"></div>
  </section>
  <section class="section-tight">
    <h2 class="reveal">发展历程</h2>
    <ol class="timeline">${Le.map(e=>`<li class="reveal"><b>${e.y}</b><span>${e.t}</span></li>`).join("")}</ol>
  </section>
  <section class="section-tight">
    <h2 class="reveal">团队</h2>
    <div class="grid grid-4">${Ae.map(e=>`<article class="member card reveal"><div class="avatar" aria-hidden="true"></div><h3>${e.name}</h3><p>${e.role}</p></article>`).join("")}</div>
  </section>
  <section class="section-tight">
    <h2 class="reveal">资质荣誉</h2>
    <div class="grid grid-4">${[1,2,3,4].map(e=>`<article class="cert card reveal"><div class="cert-ph">资质证书 ${e}<br><small>示例占位</small></div></article>`).join("")}</div>
  </section>
</div>`,Re=()=>`
<div class="wrap page">
  ${I("联系我们","我们很乐意听到你的声音","以下联系方式均为示例占位。")}
  <section class="grid grid-2">
    <div class="contact-info card reveal">
      <p>${S("phone")} <span><b>电话</b>${X.phone}</span></p>
      <p>${S("mail")} <span><b>邮箱</b>${X.email}</span></p>
      <p>${S("pin")} <span><b>地址</b>${X.address}</span></p>
      <div class="qr-row">
        <div class="qr-ph" aria-label="微信二维码占位">微信二维码<br><small>示例</small></div>
        <div class="qr-ph" aria-label="公众号二维码占位">公众号<br><small>示例</small></div>
      </div>
    </div>
    ${Y([{label:"留言类型",type:"select",options:["购买咨询","售后服务","商务合作"]},{label:"称呼"},{label:"联系电话 / 邮箱"},{label:"留言内容",type:"textarea"}],"发送留言")}
  </section>
</div>`,ze=()=>`
<div class="wrap page narrow">
  ${I("企业服务 · FDE","企业 AI 落地服务","前线部署工程（Forward Deployed Engineering）：工程师驻场，把 AI 接进你的真实业务。")}
  <section class="grid grid-3">
    ${[["诊断","示例：梳理业务流程，找到最值得用 AI 改造的环节。"],["落地","示例：工程师驻场开发，对接现有系统与数据。"],["陪跑","示例：上线后持续迭代，培训团队自己用起来。"]].map(([e,t])=>`<article class="card step reveal"><h3>${e}</h3><p>${t}</p></article>`).join("")}
  </section>
  <section class="section-tight">
    <h2 class="reveal">联系 FDE 团队</h2>
    ${Y([{label:"公司名称"},{label:"联系人"},{label:"联系电话 / 邮箱"},{label:"想解决的问题",type:"textarea"}],"提交需求")}
  </section>
</div>`,Ne=()=>`
<div class="wrap page narrow prose">
  ${I("隐私政策","隐私政策（示例）","正式文本待法务提供。")}
  <p>本页为占位内容。正式隐私政策将说明：我们收集哪些信息、摄像头影像如何处理、信息如何存储与保护、你的权利与联系方式等。</p>
  <p>原型阶段本网站不收集、不提交任何表单信息；仅在你的浏览器本地保存所选皮肤（localStorage）。</p>
</div>`,Xe=()=>`
<div class="wrap page narrow">
  ${I("404","这块奶酪被吃掉了","页面不存在。")}
  <a class="btn btn-primary" href="#/">回到首页</a>
</div>`,We={"/":{title:"首页",render:Fe},"/product":{title:"产品",render:Te},"/games":{title:"游戏库",render:Pe},"/download":{title:"下载",render:je},"/tutorial":{title:"教学",render:Be},"/solutions":{title:"应用场景与合作",render:Ve},"/news":{title:"新闻动态",render:_e},"/about":{title:"公司简介",render:De},"/contact":{title:"联系我们",render:Re},"/fde":{title:"企业服务 FDE",render:ze},"/privacy":{title:"隐私政策",render:Ne}},Ue={title:"页面不存在",render:Xe};function Ge(e){return`<div class="header-inner">
    <a class="brand" href="#/" aria-label="CHEESE MOVE 起士妙动 首页">
      <img src="${B("mascots.webp")}" alt="" class="brand-mascots">
      <span class="brand-text"><b>CHEESE MOVE</b><small>起士妙动</small></span>
    </a>
    <nav class="main-nav" id="mainNav" aria-label="主导航">
      ${de.map(t=>`<a href="#${t.path}" data-path="${t.path}">${t.label}</a>`).join("")}
    </nav>
    <div class="header-tools">
      ${e}
      <button class="menu-btn" id="menuBtn" aria-label="打开菜单" aria-expanded="false" aria-controls="mainNav"><span></span><span></span><span></span></button>
    </div>
  </div>`}function Ye(){return`<div class="wrap footer-inner">
    <div class="footer-brand">
      <div class="footer-mark"><img src="${B("mascots.webp")}" alt="" class="footer-logo"><span class="brand-text"><b>CHEESE MOVE</b><small>起士妙动</small></span></div>
      <p class="muted">深圳市起士妙动科技有限公司<br>摄像头 AI 体感游戏机</p>
    </div>
    <div class="footer-cols">
      <div><h4>产品</h4><a href="#/product">即将上线</a><a href="#/games">游戏库</a><a href="#/download">下载</a></div>
      <div><h4>服务</h4><a href="#/tutorial">教学</a><a href="#/solutions">场景合作</a><a href="#/contact">联系我们</a></div>
      <div><h4>公司</h4><a href="#/about">关于我们</a><a href="#/news">新闻动态</a><a href="#/fde" class="fde-link">企业服务 FDE</a></div>
    </div>
  </div>
  <div class="wrap footer-bottom">
    <span>© ${new Date().getFullYear()} 深圳市起士妙动科技有限公司</span>
    <span>${X.icp}</span>
    <a href="#/privacy">隐私政策</a>
    <span class="muted">官网原型 v0.1 · 内容均为示例</span>
  </div>`}const Ke="modulepreload",Qe=function(e,t){return new URL(e,t).href},re={},Ze=function(t,s,i){let a=Promise.resolve();if(s&&s.length>0){const l=document.getElementsByTagName("link"),c=document.querySelector("meta[property=csp-nonce]"),p=(c==null?void 0:c.nonce)||(c==null?void 0:c.getAttribute("nonce"));a=Promise.allSettled(s.map(u=>{if(u=Qe(u,i),u in re)return;re[u]=!0;const m=u.endsWith(".css"),f=m?'[rel="stylesheet"]':"";if(!!i)for(let b=l.length-1;b>=0;b--){const w=l[b];if(w.href===u&&(!m||w.rel==="stylesheet"))return}else if(document.querySelector(`link[href="${u}"]${f}`))return;const r=document.createElement("link");if(r.rel=m?"stylesheet":Ke,m||(r.as="script"),r.crossOrigin="",r.href=u,p&&r.setAttribute("nonce",p),document.head.appendChild(r),m)return new Promise((b,w)=>{r.addEventListener("load",b),r.addEventListener("error",()=>w(new Error(`Unable to preload CSS for ${u}`)))})}))}function n(l){const c=new Event("vite:preloadError",{cancelable:!0});if(c.payload=l,window.dispatchEvent(c),!c.defaultPrevented)throw l}return a.then(l=>{for(const c of l||[])c.status==="rejected"&&n(c.reason);return t().catch(n)})},ce=[["head","neck"],["neck","ls"],["neck","rs"],["ls","le"],["le","lw"],["rs","re"],["re","rw"],["neck","hip"],["hip","lh"],["hip","rh"],["lh","lk"],["lk","la"],["rh","rk"],["rk","ra"]],W=["head","neck","ls","rs","le","re","lw","rw","hip","lh","rh","lk","rk","la","ra"],F=(e,t,s)=>({x:e.x+Math.cos(s)*t,y:e.y+Math.sin(s)*t});function ee(e,t=1){const s=Math.sin(e*6)*.025*t,i=Math.sin(e*3)*.05*t,a={x:i,y:s},n={x:a.x+i*.6,y:a.y-.42},l={x:n.x+i*.3,y:n.y-.13},c={x:n.x-.12,y:n.y+.02},p={x:n.x+.12,y:n.y+.02},u=Math.sin(e*3),m=F(c,.17,Math.PI+.9*t*(.6+.4*u)-.2),f=F(m,.16,Math.PI+1.4*t*(.5+.5*u)),v=F(p,.17,-.2+.6*t*Math.sin(e*3+1.2)),r=F(v,.16,-.9+1.2*t*Math.sin(e*3+1.8)),b={x:a.x-.08,y:a.y},w={x:a.x+.08,y:a.y},g=Math.sin(e*6)*.15*t,E=F(b,.23,Math.PI/2+.25+g),M=F(E,.23,Math.PI/2+.05),x=F(w,.23,Math.PI/2-.25-g*.6),A=F(x,.23,Math.PI/2-.05);return{head:l,neck:n,ls:c,rs:p,le:m,re:v,lw:f,rw:r,hip:a,lh:b,rh:w,lk:E,rk:x,la:M,ra:A}}function te(e,t,s,i,a,n={}){const{color:l="#FFC81A",lineWidth:c=3,dot:p=5,alpha:u=1,glow:m=14,bones:f=1}=n,v=r=>({x:s+t[r].x*a,y:i+t[r].y*a});e.save(),e.globalAlpha=u,e.strokeStyle=l,e.fillStyle=l,e.lineCap="round",e.shadowColor=l,e.shadowBlur=m,e.lineWidth=c,ce.forEach(([r,b],w)=>{const g=Math.max(0,Math.min(1,f*ce.length-w));if(g<=0)return;const E=v(r),M=v(b);e.beginPath(),e.moveTo(E.x,E.y),e.lineTo(E.x+(M.x-E.x)*g,E.y+(M.y-E.y)*g),e.stroke()}),W.forEach(r=>{const b=v(r);e.beginPath(),e.arc(b.x,b.y,r==="head"?p*1.8:p,0,Math.PI*2),e.fill()}),e.restore()}const se=(e,t=0,s=1)=>Math.max(t,Math.min(s,e)),H=e=>e<.5?4*e*e*e:1-Math.pow(-2*e+2,3)/2,k=(e,t,s)=>se((e-t)/(s-t));function Je(e,{reducedMotion:t}){e.innerHTML=`
  <div class="bh-track">
    <div class="bh-sticky">
      <div class="bh-layer bh-back" data-depth="0.15"><img src="./img/b-bg.webp" alt=""></div>
      <div class="bh-layer bh-mid" data-depth="0.4" aria-hidden="true"><span>MOVE</span></div>
      <div class="bh-copy">
        <p class="kicker">CHEESE MOVE · 摄像头 AI 体感游戏机</p>
        <h1>站到镜头前，<br><em>身体</em>就是手柄。</h1>
        <p class="lead">示例文案：无需手柄与穿戴设备，AI 实时识别全身动作，全家一起动起来。</p>
        <div class="btn-row">
          <a class="btn btn-primary" href="#/product">预约上市提醒</a>
          <a class="btn btn-ghost" href="#/games">浏览游戏库</a>
        </div>
      </div>
      <div class="bh-stage">
        <canvas class="bh-canvas" aria-label="可拖动旋转的 CHEESE MOVE 主机 3D 模型"></canvas>
        <div class="bh-hotspots" aria-hidden="true"></div>
        <p class="bh-drag-tip">拖动旋转主机</p>
      </div>
      <div class="bh-layer bh-front" data-depth="1.1" aria-hidden="true">${Array.from({length:14},(y,d)=>`<i style="--x:${d*73%100}%;--y:${d*37%100}%;--s:${2+d%3}px"></i>`).join("")}</div>
      <div class="bh-play" aria-label="游戏画面示意">
        <div class="bh-screen">
          <canvas class="bh-skel"></canvas>
          <div class="bh-hud"><span>街舞 DANCE</span><span class="bh-score">SCORE <b>000000</b></span></div>
          <div class="bh-screen-msg"><b>PERFECT</b><small>AI 实时骨骼识别 · 示意画面</small></div>
        </div>
      </div>
      <div class="bh-scrollhint"><span>向下滚动 · 开始游戏</span><i></i></div>
    </div>
  </div>`;const s=e.querySelector(".bh-track"),i=e.querySelector(".bh-canvas"),a=e.querySelector(".bh-hotspots"),n=e.querySelector(".bh-copy"),l=[...e.querySelectorAll(".bh-layer")],c=e.querySelector(".bh-play"),p=e.querySelector(".bh-stage"),u=e.querySelector(".bh-scrollhint"),m=e.querySelector(".bh-skel"),f=e.querySelector(".bh-score b"),v=m.getContext("2d");let r=null,b=!1,w=0,g=0;a.innerHTML=["cam","ip","port"].map(y=>`<div class="hs" data-hs="${y}"><i></i><span></span></div>`).join("");const E=Object.fromEntries([...a.children].map(y=>[y.dataset.hs,y]));Ze(async()=>{const{createConsole:y}=await import("./console3d-DRzuuhrb.js");return{createConsole:y}},[],import.meta.url).then(({createConsole:y})=>{if(!b){try{r=y(i,{reducedMotion:t})}catch(d){console.warn("WebGL 不可用，使用插画替代",d),p.classList.add("no-webgl"),p.insertAdjacentHTML("beforeend",'<img class="bh-fallback" src="./img/console.webp?v=20270101b" alt="CHEESE MOVE 主机插画">');return}r.setOnFrame(d=>{d.forEach(o=>{const h=E[o.id];if(!h)return;h.style.transform=`translate(${o.x}px, ${o.y}px)`,h.classList.toggle("show",o.visible&&M<.28);const $=h.querySelector("span");$.textContent||($.innerHTML=`<b>${o.label}</b><small>${o.sub}</small>`)})}),x()}});let M=0;function x(){const y=s.getBoundingClientRect(),d=y.height-window.innerHeight;M=d>0?se(-y.top/d):0;const o=M,h=window.innerWidth<820,$=window.innerHeight;l.forEach(L=>{const P=parseFloat(L.dataset.depth),fe=-o*$*.5*P+g*14*P,ye=w*18*P;L.style.transform=`translate3d(${ye}px, ${fe}px, 0)`});const _=H(k(o,0,.35));n.style.transform=`translate3d(${w*-6}px, ${-_*$*.35}px, 0)`,n.style.opacity=String(1-k(o,.05,.3)),u.style.opacity=String(1-k(o,0,.12));const N=H(k(o,.3,.72));if(p.style.opacity=String(1-k(o,.62,.78)),r){const L=r.state;L.scrollRot=H(k(o,0,.45))*Math.PI*1.15,L.zoom=N,L.offsetX=h?0:(1-H(k(o,.05,.4)))*1.15,L.lift=h?-.75+.75*N:0,L.scale=h?.46:.84,r.pause(o>=.99||y.bottom<0)}const D=H(k(o,.58,.85));c.style.opacity=String(D),c.style.transform=`scale(${.7+.3*D})`,c.classList.toggle("live",D>.5)}let A=0;const q=performance.now();function O(y){if(A=requestAnimationFrame(O),!c.classList.contains("live"))return;const d=m.clientWidth,o=m.clientHeight,h=Math.min(2,window.devicePixelRatio||1);m.width!==Math.round(d*h)&&(m.width=Math.round(d*h),m.height=Math.round(o*h)),v.setTransform(h,0,0,h,0,0),v.clearRect(0,0,d,o);const $=t?.6:(y-q)/1e3,_=ee($);te(v,ee($+.18),d*.5,o*.58,o*.62,{color:"rgba(255,255,255,0.35)",lineWidth:2,dot:3,glow:0}),te(v,_,d*.5,o*.58,o*.62,{lineWidth:Math.max(2,o*.012),dot:Math.max(3,o*.012)}),f.textContent=String(Math.floor($*1370)%1e6).padStart(6,"0")}A=requestAnimationFrame(O);const V=y=>{w=y.clientX/window.innerWidth-.5,g=y.clientY/window.innerHeight-.5,t||x()};return window.addEventListener("scroll",x,{passive:!0}),window.addEventListener("resize",x),window.addEventListener("mousemove",V,{passive:!0}),x(),()=>{b=!0,cancelAnimationFrame(A),window.removeEventListener("scroll",x),window.removeEventListener("resize",x),window.removeEventListener("mousemove",V),r&&r.dispose()}}function et(e,{onDone:t}){e.innerHTML='<canvas class="bi-canvas"></canvas><div class="bi-word"><b>CHEESE MOVE</b><small>起士妙动</small></div>';const s=e.querySelector("canvas"),i=e.querySelector(".bi-word"),a=s.getContext("2d"),n=3e3;let l=0,c=0,p=!1;const u=W.map((v,r)=>{const b=r*2.399,w=.12+r*37%100/100*.3;return{x:Math.cos(b)*w,y:Math.sin(b)*w*.8,r:.035+r*53%10/10*.03}});function m(){const v=Math.min(2,window.devicePixelRatio||1);s.width=innerWidth*v,s.height=innerHeight*v,a.setTransform(v,0,0,v,0,0)}m(),window.addEventListener("resize",m);function f(v){if(p)return;c||(c=v);const r=v-c,b=innerWidth,w=innerHeight,g=Math.min(b,w)*.5,E=b/2,M=w/2;a.clearRect(0,0,b,w);const x=ee(Math.max(0,r-1500)/1e3,se((r-1500)/300)),A=g*1.05,q=H(k(r,900,1600)),O=H(k(r,2300,2750)),V=1-k(r,800,1300);if(V>0){const d=H(k(r,0,350));a.save(),a.globalAlpha=V*d,a.translate(E,M),a.scale(.9+.1*d,.9+.1*d);const o=g,h=g*.78,$=g*.12;a.fillStyle="#FFC81A",a.beginPath(),a.roundRect(-o/2,-h/2,o,h,$),a.fill(),a.fillStyle="rgba(0,0,0,0.12)",a.beginPath(),a.roundRect(-o/2,h/2-h*.18,o,h*.18,[0,0,$,$]),a.fill(),a.restore()}const y=W.map((d,o)=>{const h=u[o],$=E+h.x*g,_=M+h.y*g,N=E+x[d].x*A,D=M+.05*g+x[d].y*A;let L=$+(N-$)*q,P=_+(D-_)*q;return L+=(E-L)*O,P+=(M-P)*O,{x:L,y:P,r:h.r*g,lit:H(k(r,80+o*50,230+o*50))}});if(q>.4){const d=k(r,1150,1650),o=Object.fromEntries(W.map((h,$)=>[h,{x:(y[$].x-E)/A,y:(y[$].y-M-.05*g)/A}]));te(a,o,E,M+.05*g,A,{bones:d,lineWidth:Math.max(2,g*.012),dot:0,alpha:1-O,glow:18})}if(y.forEach((d,o)=>{const h=d.r*(1-q)+Math.max(3,g*.014)*q;a.save(),V>.05&&q<.05&&(a.fillStyle=`rgba(150,95,0,${.55*(1-d.lit)})`,a.beginPath(),a.arc(d.x,d.y,h,0,Math.PI*2),a.fill()),a.globalAlpha=d.lit*(1-O*.9),a.shadowColor="#FFE07a",a.shadowBlur=22,a.fillStyle=o===0&&q>.5?"#FFC81A":"#FFF4C2",a.beginPath(),a.arc(d.x,d.y,o===0&&q>.5?h*1.8:h,0,Math.PI*2),a.fill(),a.restore()}),O>0){const d=a.createRadialGradient(E,M,0,E,M,g*.8*O);d.addColorStop(0,`rgba(255,200,26,${.5*(1-k(r,2650,3e3))})`),d.addColorStop(1,"rgba(255,200,26,0)"),a.fillStyle=d,a.fillRect(0,0,b,w)}if(i.style.opacity=String(H(k(r,2450,2750))),i.style.transform=`translate(-50%,-50%) scale(${.85+.15*H(k(r,2450,2800))})`,r>=n){t();return}l=requestAnimationFrame(f)}return l=requestAnimationFrame(f),{stop(){p=!0,cancelAnimationFrame(l),window.removeEventListener("resize",m)}}}const tt=Object.freeze(Object.defineProperty({__proto__:null,mountHero:Je,playIntro:et},Symbol.toStringTag,{value:"Module"})),ae=`<svg viewBox="0 0 120 100" class="cheese-svg" aria-hidden="true">
  <path d="M6 70 L70 14 Q86 4 104 18 L114 30 L114 82 Q114 92 104 92 L16 92 Q6 92 6 82 Z" fill="#FFC81A" stroke="#7a4a00" stroke-width="4" stroke-linejoin="round"/>
  <path d="M6 70 L114 30" stroke="#7a4a00" stroke-width="3" fill="none"/>
  <path d="M6 70 L114 30 L114 40 L6 80 Z" fill="#E9A400" opacity=".55"/>
  <ellipse cx="40" cy="78" rx="9" ry="7" fill="#E39A00"/><ellipse cx="78" cy="68" rx="12" ry="9" fill="#E39A00"/>
  <ellipse cx="98" cy="82" rx="6" ry="5" fill="#E39A00"/><ellipse cx="62" cy="40" rx="6" ry="4" fill="#E39A00"/>
  <ellipse cx="88" cy="30" rx="5" ry="3.5" fill="#E39A00"/>
</svg>`;function at(e,{reducedMotion:t}){e.innerHTML=`
  <div class="kh">
    <div class="kh-layer kh-bg" data-depth="0.25"><img src="./img/a-bg.webp" alt=""></div>
    <div class="kh-speed" aria-hidden="true"></div>
    <div class="kh-copy">
      <h1 class="kh-title"><span>CHEESE</span><span>MOVE</span></h1>
      <p class="kh-cn">起士妙动</p>
      <p class="kh-sub">示例文案：谁偷了奶酪？站起来，用身体把它抢回来！</p>
      <div class="btn-row"><a class="btn btn-primary" href="#/product">抢先预约</a><a class="btn btn-ghost" href="#/games">看看游戏</a></div>
    </div>
    <div class="kh-layer kh-chars" data-depth="0.6">
      <img class="kh-blue" src="./img/a-blue.webp" alt="蓝鼠抱着奶酪">
      <img class="kh-pink" src="./img/a-pink.webp" alt="粉鼠生气地指着蓝鼠">
      <span class="kh-mark" aria-hidden="true">!?</span>
    </div>
    <div class="kh-layer kh-front" data-depth="1">
      <div class="kh-table"></div>
      <div class="kh-glow"></div>
      <img class="kh-console" src="./img/console.webp?v=20270101b" alt="CHEESE MOVE 主机">
    </div>
  </div>`;const s=[...e.querySelectorAll(".kh-layer")];let i=0,a=0,n=0,l=0;const c=()=>{l=0,s.forEach(f=>{const v=parseFloat(f.dataset.depth);f.style.transform=`translate3d(${i*-22*v}px, ${a*-12*v-n*.25*v}px, 0)`})},p=()=>{l||(l=requestAnimationFrame(c))},u=f=>{i=f.clientX/innerWidth-.5,a=f.clientY/innerHeight-.5,p()},m=()=>{n=Math.min(scrollY,innerHeight),p()};return t||(window.addEventListener("mousemove",u,{passive:!0}),window.addEventListener("scroll",m,{passive:!0})),()=>{window.removeEventListener("mousemove",u),window.removeEventListener("scroll",m),cancelAnimationFrame(l)}}function st(e,{onDone:t}){const s=de.slice(0,6);e.innerHTML=`
    <img class="ki-bg" src="./img/a-bg.webp" alt="">
    <div class="ki-speed">${Array.from({length:16},(a,n)=>`<i style="--y:${6+n*37%88}%;--w:${18+n*29%30}vw;--d:${(n*.13%.5).toFixed(2)}s"></i>`).join("")}</div>
    <div class="ki-roll">${ae}</div>
    <img class="ki-blue" src="./img/a-blue.webp" alt="">
    <img class="ki-pink" src="./img/a-pink.webp" alt="">
    <div class="ki-big">
      <div class="ki-big-cheese">${ae}</div>
      <nav class="ki-holes" aria-label="快速导航">
        ${s.map((a,n)=>`<a href="#${a.path}" style="--i:${n}">${a.label}</a>`).join("")}
      </nav>
    </div>`;const i=setTimeout(t,3200);return{stop(){clearTimeout(i)}}}const it=Object.freeze(Object.defineProperty({__proto__:null,CHEESE_SVG:ae,mountHero:at,playIntro:st},Symbol.toStringTag,{value:"Module"}));function U(e){return Array.from({length:e},(t,s)=>`<i style="--d:${s*.137%1}s;--h:${30+s*47%70}%"></i>`).join("")}function nt(e){const t=["#FF4FA3","#36D1FF","#FFC81A","#7CFF6B","#B46CFF"];return Array.from({length:e},(s,i)=>`<i style="--x:${i*61%100}%;--c:${t[i%5]};--d:${i*.37%6}s;--r:${i*47%360}deg;--t:${5+i%5}s"></i>`).join("")}function lt(e,{reducedMotion:t}){e.innerHTML=`
  <div class="sh">
    <div class="sh-layer sh-bg" data-depth="0.2"><img src="./img/d-bg.webp" alt=""></div>
    <div class="sh-screen" data-depth="0.3">
      <div class="sh-score"><span>SCORE</span><b data-score>250,000</b></div>
      <div class="sh-move">MOVE</div>
    </div>
    <div class="sh-eq sh-eq-l" aria-hidden="true">${U(10)}</div>
    <div class="sh-eq sh-eq-r" aria-hidden="true">${U(10)}</div>
    <div class="sh-confetti" aria-hidden="true">${nt(36)}</div>
    <div class="sh-layer sh-chars" data-depth="0.7">
      <img class="sh-blue" src="./img/d-blue.webp" alt="蓝鼠跳舞">
      <img class="sh-pink" src="./img/d-pink.webp" alt="粉鼠跳舞">
      <div class="sh-podium"><img src="./img/console.webp?v=20270101b" alt="CHEESE MOVE 主机"></div>
    </div>
    <div class="sh-copy">
      <h1>准备好，一起 MOVE！</h1>
      <p>示例文案：街舞对决、派对游戏，全家同屏比拼。</p>
      <div class="btn-row"><a class="btn btn-primary" href="#/product">预约新品</a><a class="btn btn-ghost" href="#/games">游戏库</a></div>
    </div>
  </div>`;const s=[...e.querySelectorAll("[data-depth]")],i=e.querySelector("[data-score]");let a=0,n=0,l=0,c=25e4,p=0;const u=()=>{l=0,s.forEach(f=>{const v=parseFloat(f.dataset.depth);f.style.transform=`translate3d(${a*-20*v}px, ${n*-10*v}px, 0)`})},m=f=>{a=f.clientX/innerWidth-.5,n=f.clientY/innerHeight-.5,l||(l=requestAnimationFrame(u))};return t||(window.addEventListener("mousemove",m,{passive:!0}),p=setInterval(()=>{c+=1250+Math.floor(Math.random()*900),i.textContent=c.toLocaleString("en-US")},900)),()=>{window.removeEventListener("mousemove",m),cancelAnimationFrame(l),clearInterval(p)}}function rt(e,{onDone:t}){e.innerHTML=`
    <img class="si-bg" src="./img/d-bg.webp" alt="">
    <div class="si-lights">${Array.from({length:6},(c,p)=>`<i style="--i:${p}"></i>`).join("")}</div>
    <div class="si-screen"><div class="si-score">SCORE <b>0</b></div><div class="si-move">MOVE</div></div>
    <div class="si-eq si-eq-l">${U(8)}</div>
    <div class="si-eq si-eq-r">${U(8)}</div>
    <img class="si-blue" src="./img/d-blue.webp" alt="">
    <img class="si-pink" src="./img/d-pink.webp" alt="">`;const s=e.querySelector(".si-score b");let i=0,a=0;const n=c=>{a||(a=c);const p=c-a,u=Math.max(0,Math.min(1,(p-1e3)/1100));s.textContent=Math.floor((1-Math.pow(1-u,3))*25e4).toLocaleString("en-US"),p<2200&&(i=requestAnimationFrame(n))};i=requestAnimationFrame(n);const l=setTimeout(t,3200);return{stop(){clearTimeout(l),cancelAnimationFrame(i)}}}const ct=Object.freeze(Object.defineProperty({__proto__:null,mountHero:lt,playIntro:rt},Symbol.toStringTag,{value:"Module"})),z={business:tt,kitchen:it,stage:ct},ie="cm-skin",C=document.documentElement,K=()=>window.matchMedia("(prefers-reduced-motion: reduce)").matches,R=new URLSearchParams(location.search);let T=null,j=null,G=[];function ot(){try{return localStorage.getItem(ie)}catch{return null}}function dt(e){try{localStorage.setItem(ie,e)}catch{}}function pt(){return`<div class="skin-switch" role="radiogroup" aria-label="切换皮肤">
    ${pe.map(e=>`<button role="radio" data-skin-btn="${e.id}" aria-checked="false" title="${e.full}"><i class="dot dot-${e.id}"></i><span>${e.name}</span></button>`).join("")}
  </div>`}function ht(){document.querySelectorAll("[data-skin-btn]").forEach(e=>{const t=e.dataset.skinBtn===T;e.classList.toggle("on",t),e.setAttribute("aria-checked",String(t))})}function Q(e,{transition:t=!1}={}){z[e]||(e="business");const s=()=>{T=e,C.dataset.skin=e,dt(e),ht(),ge()};t&&!K()?(C.classList.add("skin-fading"),setTimeout(()=>{s(),requestAnimationFrame(()=>C.classList.remove("skin-fading"))},220)):s()}function ge(){if(j){try{j()}catch(t){console.warn(t)}j=null}const e=document.getElementById("hero");!e||!T||(e.innerHTML="",e.className=`hero hero-${T}`,j=z[T].mountHero(e,{reducedMotion:K()})||null)}function ne(e){return new Promise(t=>{if(K()||R.get("intro")==="0"){t();return}const s=document.getElementById("intro");s.hidden=!1,s.className=`intro intro-${e}`,s.innerHTML='<div class="intro-scene"></div><button class="intro-skip" type="button">跳过 ›</button>';const i=s.querySelector(".intro-scene");let a=!1;const n=z[e].playIntro(i,{onDone:()=>l()})||{};function l(){a||(a=!0,n.stop&&n.stop(),s.classList.add("intro-out"),setTimeout(()=>{s.hidden=!0,s.innerHTML="",s.className=""},450),t())}s.querySelector(".intro-skip").addEventListener("click",c=>{c.stopPropagation(),l()}),s.addEventListener("click",l,{once:!0}),window.addEventListener("keydown",function c(p){(p.key==="Escape"||p.key==="Enter"||p.key===" ")&&(l(),window.removeEventListener("keydown",c))}),setTimeout(l,4e3)})}function vt(){const e=document.getElementById("gate");e.hidden=!1,C.classList.add("gate-open"),e.innerHTML=`<div class="gate-inner">
    <div class="gate-head">
      <img src="./img/mascots.webp" alt="" class="gate-logo"><div class="gate-word"><b>CHEESE MOVE</b><small>起士妙动</small></div>
      <p>选择你喜欢的风格进入官网 · 之后可在右上角随时切换</p>
    </div>
    <div class="gate-options">
      ${pe.map(t=>`<button class="gate-opt gate-${t.id}" data-pick="${t.id}" aria-label="进入${t.full}">
        <div class="gate-preview" aria-hidden="true">${mt(t.id)}</div>
        <div class="gate-label"><b>${t.full}</b><small>${t.desc}</small><span class="gate-go">进入 →</span></div>
      </button>`).join("")}
    </div>
  </div>`,e.querySelectorAll("[data-pick]").forEach(t=>t.addEventListener("click",async()=>{const s=t.dataset.pick;Q(s),e.classList.add("gate-out"),C.classList.remove("gate-open"),setTimeout(()=>{e.hidden=!0,e.innerHTML="",e.classList.remove("gate-out")},400),await ne(s)}))}function mt(e){return e==="business"?'<img class="gp-bg" src="./img/b-bg.webp" alt=""><div class="gp-glow"></div><img class="gp-console" src="./img/console.webp?v=20270101b" alt=""><div class="gp-word">CHEESE<br>MOVE</div>':e==="kitchen"?'<img class="gp-bg" src="./img/a-bg.webp" alt=""><div class="gp-lines"></div><img class="gp-a-blue" src="./img/a-blue.webp" alt=""><img class="gp-a-pink" src="./img/a-pink.webp" alt=""><img class="gp-a-console" src="./img/console.webp?v=20270101b" alt="">':'<img class="gp-bg" src="./img/d-bg.webp" alt=""><div class="gp-move">MOVE</div><img class="gp-d-blue" src="./img/d-blue.webp" alt=""><img class="gp-d-pink" src="./img/d-pink.webp" alt="">'}function ut(){return(location.hash.replace(/^#/,"")||"/").split("?")[0]}function J(){G.forEach(i=>i()),G=[];const e=ut(),t=We[e]||Ue,s=document.getElementById("view");s.innerHTML=t.render(),s.dataset.route=e,C.classList.toggle("on-home",e==="/"),document.title=`${t.title} · CHEESE MOVE 起士妙动`,document.querySelectorAll(".main-nav a").forEach(i=>i.classList.toggle("active",i.dataset.path===e)),wt(),window.scrollTo(0,0),e==="/"?ge():j&&(j(),j=null),bt(s),gt(s),ft(s),yt(s)}function bt(e){const t=e.querySelectorAll(".reveal");if(K()||!("IntersectionObserver"in window)){t.forEach(i=>i.classList.add("in"));return}const s=new IntersectionObserver(i=>i.forEach(a=>{a.isIntersecting&&(a.target.classList.add("in"),s.unobserve(a.target))}),{rootMargin:"0px 0px -8% 0px",threshold:.05});t.forEach(i=>s.observe(i)),G.push(()=>s.disconnect())}function gt(e){const t=e.querySelectorAll("[data-countdown]");if(!t.length)return;const s=new Date(He).getTime(),i=()=>{let n=Math.max(0,Math.floor((s-Date.now())/1e3));const l={天:Math.floor(n/86400),时:Math.floor(n/3600)%24,分:Math.floor(n/60)%60,秒:n%60};t.forEach(c=>c.querySelectorAll("[data-cd]").forEach(p=>{p.textContent=String(l[p.dataset.cd]).padStart(2,"0")}))};i();const a=setInterval(i,1e3);G.push(()=>clearInterval(a))}function ft(e){const t=e.querySelectorAll("[data-filter]");t.forEach(s=>s.addEventListener("click",()=>{t.forEach(a=>{a.classList.toggle("active",a===s),a.setAttribute("aria-selected",String(a===s))});const i=s.dataset.filter;e.querySelectorAll("#gameGrid .game-card").forEach(a=>{a.hidden=!(i==="all"||a.dataset.cat===i)})}))}function oe(e){let t=document.getElementById("toast");t||(t=document.createElement("div"),t.id="toast",t.setAttribute("role","status"),document.body.appendChild(t)),t.textContent=e,t.classList.add("show"),clearTimeout(t._h),t._h=setTimeout(()=>t.classList.remove("show"),2600)}function yt(e){e.querySelectorAll("[data-demo-form]").forEach(t=>t.addEventListener("submit",s=>{s.preventDefault(),oe("原型演示：表单未提交任何信息（示例）")})),e.querySelectorAll("[data-demo-btn]").forEach(t=>t.addEventListener("click",()=>oe("示例占位：正式文件待提供")))}function wt(){C.classList.remove("menu-open");const e=document.getElementById("menuBtn");e&&e.setAttribute("aria-expanded","false")}function Et(){document.getElementById("siteHeader").innerHTML=Ge(pt()),document.getElementById("siteFooter").innerHTML=Ye(),document.querySelectorAll("[data-skin-btn]").forEach(t=>t.addEventListener("click",()=>{t.dataset.skinBtn!==T&&Q(t.dataset.skinBtn,{transition:!0})})),document.getElementById("menuBtn").addEventListener("click",()=>{const t=!C.classList.contains("menu-open");C.classList.toggle("menu-open",t),document.getElementById("menuBtn").setAttribute("aria-expanded",String(t))});const e=()=>C.classList.toggle("scrolled",window.scrollY>10);window.addEventListener("scroll",e,{passive:!0}),e()}function $t(){Et(),window.addEventListener("hashchange",J);const e=R.get("skin"),t=ot();if(R.get("gate")==="1")try{localStorage.removeItem(ie)}catch{}const s=e&&z[e]?e:R.get("gate")==="1"?null:t;s&&z[s]?(Q(s),J(),e&&R.get("intro")==="1"&&ne(s)):(C.dataset.skin="business",T=null,J(),vt())}$t();window.cm={intro:e=>ne(e||T),skin:e=>Q(e,{transition:!0})};
