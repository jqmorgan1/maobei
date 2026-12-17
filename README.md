# 毛贝 · MaoBei 🐾

> **你随手一拍，守护整座城的毛孩子。**  
> **好玩具，由毛孩子定标准。**

一个**极简、零依赖、欢迎任何人复制与共建**的开源宠物社区微信小程序与数据公信引擎（MIT 协议）。

无论你在上海、北京、深圳，还是纽约、洛杉矶，都可以直接拿走这份代码，5 分钟搭起你所在城市的**高信任宠物社区**，一起沉淀真实、防造假、有公共价值的宠物安全与好物实证数据。

---

## 核心理念（纯平台 · 重数据 · 不自营）

1. **极简纯平台体验**：不做交易重担，页面只留 `晒毛贝 / 活动局 / 好物` 与底部悬浮 `📸 拍宠` 快门；「好物」只做真实实测口碑与外链引流（直达 Amazon 等官方页），保持绝对中立。
2. **三方防造假公信机制**：
   - 宠主 × 线下场馆 × 品牌互相制衡，好物排名花钱买不到；
   - 强制实拍存证 + SHA-256 画面指纹全网防盗图；
   - 发布质押 5 信誉，社区净票 ≥ 3 生效，虚假/造假重罚扣 20–30 信誉，所有变动记入公开信誉流水。
3. **开放数据标准（MaoBei Open Schema v3）**：
   - 拍宠行为标注、同品种共鸣、城市安全预警、7 天物理耐咬回访、外链引流转化，全部自动带公信权重（`trust_weight: 0.0 ~ 1.0`）沉淀为标准 `JSONL` 训练集，数据才是最值钱的资产。

---

## 1 分钟本地运行（零第三方依赖）

只需 Python 3.10+，无需 `pip install` 任何包：

```powershell
python server.py        # 启动本地公信与数据飞轮服务 (http://127.0.0.1:8766/preview.html)
python test_server.py   # 运行 8 项防造假、三方共治与权重训练集自动化测试
```

- **手机直接体验**：开启 GitHub Pages 后，手机浏览器/微信访问 `https://jqmorgan1.github.io/maobei/` 自动全屏原生适配；
- **微信小程序真机预览**：直接用「微信开发者工具」导入本目录即可编译预览。

---

## 80% 通用公信内核 + 20% 行业皮肤（一键换赛道）

本项目已将底层引擎彻底解耦为 **`trust_core.py`**（零依赖不可篡改公信内核）+ **`domains/*.json`**（行业皮肤配置）：

```powershell
# 默认启动：毛贝（宠物社区）
python server.py

# 一行环境变量切换到钓鱼脑或骑迹（共用同一套 SHA-256 链式防篡改 + DAO 规则自治内核）
$env:MAOBEI_DOMAIN="fishing"; python server.py
$env:MAOBEI_DOMAIN="cycling"; python server.py
```

## 项目结构（极简干净）

```text
maobei-miniprogram/
├── trust_core.py           # 通用内核：SHA-256 不可篡改链 + 5层防造假 + DAO规则投票 + 权重JSONL
├── domains/                # 行业皮肤：pet.json (毛贝) / fishing.json (钓鱼脑) / cycling.json (骑迹)
├── server.py               # 零依赖轻量 HTTP 接口层
├── test_server.py          # 11 项自动化测试（含黑客改库篡改检测 + 3大行业启动测试）
├── preview.html / index.html # 1:1 手机交互预览（支持 GitHub Pages 真机全屏）
├── app.json / app.js       # 微信小程序全局配置与状态
├── custom-tab-bar/         # 底部悬浮胶囊 + 中间凸起「拍宠」快门
├── pages/home/ & pages/me/ # 极简首页与守护者荣誉护照
└── LICENSE                 # MIT 开源协议（欢迎复制、魔改、共建任意垂直社区）
```

> **安全提醒**：分享或上传代码前，请记得把 `app.js` 和 `preview.html` 中的个人 API Key 清空或改为环境变量。
