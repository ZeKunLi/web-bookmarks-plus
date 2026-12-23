# Safari 书签整理方案（英文短名）

## Context

你是全栈程序员，工作里会查各种文档，Safari 书签栏已经积累得比较乱。目标是得到一套**好找、好维护**的分类：书签栏只放少数顶层分类，每个书签有唯一的归宿，重复项清掉。

### 现状体检（2026-12-22 读取 ~/Library/Safari/Bookmarks.plist）

| 位置 | 数量 |
|---|---|
| 书签栏 BookmarksBar（16 个文件夹） | 212 条，去重后 188 条 |
| 阅读列表 ReadingList | 125 条（本次不动） |
| Learning（顶层，在书签栏外） | 2 条 + 3 个空子目录（亲密关系 / 编程 / 自我管理） |
| Meaning / BookmarksMenu | 空文件夹 |

**主要问题**

1. **重复 24 条**：`Tool` 文件夹 21 条与 `misc` 的 21 条完全一样（misc 只多一条 Etymonline）；两个同名 `Freelancer` 文件夹里 Upwork、招标雷达各出现两次；`skillsmp` 在 `Agent` 和 `AI` 各有一条。
2. **分类串味**：`Developer Tool` 里混着 3 个 AI 工具（通义效率、秘塔、AI工具箱网）；`Docs` 里既有 React/RN 文档，也有 Shadowrocket 手册、Anki、V2EX；`Resources` 39 条混着影视站（18 条）、网盘资源、IPA 商店、知网/真题库、代理配置。
3. **书签栏 16 个文件夹太满**。
4. **命名不统一**：中英混杂、大小写随意（misc、InterView），标题超长。
5. `Learning` 下 3 个空子目录，`Meaning` 空。

### 采用方案

- 方案 A：**Safari 内就地重排**为 7 个英文短名顶层分类（用户已选「自己动手」，本文件即完整映射与步骤）。
- 不采用外部工具（Raindrop.io 等），只作为长期可选项在文末提一句。

---

## 新目录结构总览

```
书签栏 BookmarksBar
├── Dev
│   ├── Flutter      18
│   ├── iOS          20
│   ├── Frontend      7   ← React / React Native / JS 前端
│   └── General       9   ← 通用教程 / 博客 / 社区 / 测试
├── AI
│   ├── Learn        12   ← Agent 课程 / 学习仓库 / 教程
│   └── Tools        18   ← 模型平台 / AI 工具
├── Tools
│   ├── Online       12   ← 在线工具（编码、格式化、正则、JSON、导图）
│   ├── Network       6   ← 站长工具 + 代理/Shadowrocket
│   └── Nav           3   ← 导航 / 杂项
├── Design            9
├── Career
│   ├── Interview     5
│   ├── Freelance     4
│   └── News          7
├── Learn
│   ├── Programming   3
│   ├── Self          1
│   ├── Relationship  0   ← 保留原「亲密关系」空位，可放可不放
│   ├── Books         6
│   ├── Exams         2
│   └── English       1
└── Life
    ├── Movies       18
    ├── Recipes      11
    ├── Resources    17
    └── Finance       1
```

**合计 190 条**（书签栏去重后 188 条 + Learning 里挪来的 2 条）。去掉的 24 条重复见「删除清单」。

> 顶层用英文短名，Safari 里手动拖拽即可调整顺序；建议顺序：Dev → AI → Tools → Design → Career → Learn → Life。

---

## 完整映射表（每条书签的归属）

格式：`新目录`（数量）：条目（← 来源文件夹，如与目录名不同）

### Dev → Dev/Flutter（18）
原 Flutter 除 3 条外全部：
Flutter | 老孟、Dart 文档、Flutter中文网、Flutter 中文开发者网站、bloc、Jimi、pubdev.top、Flutter Ducafecat、`《Flutter完整开发实战详解》`、Flutter源码中的25种设计模式、Flutter Dart 语言参考 dartpad、Flutter闲鱼语雀文档、Shorebird-热更新、Flutter 资源大全中文版、Flutter 英文官网、FlutterCandies、Bruno、jahnli/awesome-flutter-plugins

### Dev → Dev/iOS（20）
原 iOS 除 2 条外：Apple Developer、泊学、NSHipster、NSHipster 中文版、Cocoa Controls、Hacking with Swift、Open Source、Clang's documentation、GNUstep(Apple源码)、Apple App Downloads、fir.im、ObjC 中国、Cocoa Controls（page=3，同站第二条，建议二选一）、Code4App、KittenYang、Tim9Liu9/TimLiu-iOS、唐巧的博客、王巍、程序媛念茜
＋ 巧用Xcode的代码块提高编码效率（← misc）

### Dev → Dev/Frontend（7）
React Navigation、React Native、React 中文文档、Yarn 中文文档、JS.coach、贾鹏辉的技术博客、React Native Directory

### Dev → Dev/General（9）
菜鸟教程、美团技术团队、廖雪峰的官方网站、Go| LeetCode、阮一峰的网络日志、测试之家、FSA全栈行动
＋ 调试应用 | Android Studio（← Flutter）
＋ OSS洞察力（← misc）

### AI → AI/Learn（12）
Hello-Agents、GenAI_Agents、agents-course、microsoft/ai-agents-for-beginners、ed-donner/agents、AGI (通用人工智能) | 菜鸟教程、2026年Agent学习路线图、大厂集体开源 Agent Skills、AI Agent技术社区、Cursor AI Skills 实战（ducafecat 博客）、500-AI-Agents-Projects、Learning Prompt

### AI → AI/Tools（18）
Hugging Face、Agent Skills 市场（SkillsMP，两条重复只留一条）、OpenRouter、IKunCode 使用文档、SiliconCloud、Smithery、ZzMAX、Poe、WildAI、Superdesign、Taotoken、AI创星-AI号购买、NotebookLM、通义效率（← Developer Tool）、秘塔AI搜索（← Developer Tool）、AI工具箱网（← Developer Tool）、https://chat.openai.com（← misc）
＋ 通义tongyi.ai（← Learning）

### Tools → Tools/Online（12）
JSON在线解析（JSON.cn）、在线工具（tool.oschina.net）、正则表达式测试工具（tool.lu）、UrlEncode 编码/解码、UTF-8 转换工具、在线代码格式化（oschina）、Unicode编码转换、quicktype、ProcessOn、字节转换器、metadata badges（shields.io）、Xmind思维导图

### Tools → Tools/Network（6）
LOWERTOP/Shadowrocket 使用手册（← Docs）、Shadowrocket 规则配置教程（← Docs）、多个地点Ping服务器（ping.chinaz.com）、Yfamily – iOS 代理工具配置与教程（← Resources）、SMS-Activate、Whois查询（chinaz）

### Tools → Tools/Nav（3）
Tbox导航（← Developer Tool）、GW树洞、奇迹秀效率工具

### Design（9）
Dribbble、Iconfont、Icon Ninja、Icons8、花瓣、Seeseed、macOS App icons、站酷ZCOOL
＋ TDesign（← Flutter）

### Career → Career/Interview（5）
大前端 - 前端高级进阶、木及简历、面试鸭、面试狗
＋ 代码随想录｜Agent面试题、RAG面试题、Transformer面试题合集（← Agent）

### Career → Career/Freelance（4）
Upwork、招标雷达（这两个只留一份）、电鸭社区、程序员客栈

### Career → Career/News（7）
知识星球、极客公园、InfoQ、哈佛商业评论、企业项目库-36氪（← AI）、V2EX（← Docs）、Medium（← iOS）

### Learn → Learn/Programming（3）
小林coding（← Agent）、极客时间文档（← Docs）、认识与入门 Markdown - 少数派（← misc）

### Learn → Learn/Self（1）
AnkiMobile手册（← Docs）

### Learn → Learn/Relationship（0）
空（原 Learning/亲密关系，可保留作占位）

### Learn → Learn/Books（6）
Z-Library 网址导航、中国知网、SoBooks、Jiumo Search 鸠摩搜索（都 ← Resources）、免费EDU学术引擎（← misc）
＋ 一本册子（← Learning）

### Learn → Learn/Exams（2）
公开真题库、百职帮（← Resources）

### Learn → Learn/English（1）
Etymonline（← misc）—— 只有一条，嫌多可并入 Books

### Life → Life/Movies（18）
TMDB、黑米影院、影视森林、片库4k、BTNULL、音范丝防失联发布页、玩偶哥哥、4K世界、布谷TV、4KHDR世界、MINI4K迷客电影、音范丝、茶杯狐 Cupfox、字幕库(zimuku)、SubHD、JustWatch、YTS、IMDb（都 ← Resources）

### Life → Life/Recipes（11）
原 Recipes 全部：西红柿炒鸡蛋、清炒筒篙菜、咖喱牛肉、蚝油手撕包菜、清炒土豆片、鸡胸肉炒西兰花、红烧鱼、清蒸鲈鱼、菜花木耳炒番茄、青椒炒鸡腿、青椒炒香菇

### Life → Life/Resources（17）
6Z（iOS 越狱，← iOS）、Zitann/HarmonyOS-Haps（← Flutter）、云号网、Dmz社区、全能it、Decrypted iOS IPA App Store、Decrypt IPA Store、iPA商店、找资源 - 阿里云盘资源搜索引擎、BT联盟、阿里小站、小纸条、熊猫无损音乐官网、小云搜索、MacKed、123云盘资源社区、合同示范文本库（← misc）

### Life → Life/Finance（1）
雪球（原 Finances）

---

## 删除清单（24 条重复 + 空目录）

| 删除对象 | 条数 | 说明 |
|---|---|---|
| `Tool` 文件夹整包 | 21 | 与 `misc` 的 21 条 URL 完全相同，只保留 misc 的（并已按上表分到 Tools/*） |
| 第二个 `Freelancer` 里的 Upwork、招标雷达 | 2 | 与第一个 Freelancer 重复，只留一份 |
| `AI` 里的 Agent Skills 市场（skillsmp） | 1 | 与 `Agent` 里的重复（保留 `Agent` 里那条 → 放 AI/Tools） |
| 空文件夹 `Meaning`、`BookmarksMenu` | 0 | 删除 |
| `Learning/亲密关系`、`Learning/编程`、`Learning/自我管理` | 0 | 内容已按新结构重建为 Relationship / Programming / Self，旧空壳删除 |
| `Learning` 外壳（挪走 2 条后） | 0 | 删除 |

**可选再瘦身**：`Dev/iOS` 里 Cocoa Controls 有两条（主页 + page=3 列表页），建议只留主页；long 标题可在拖拽时顺手改短（如「6Z：由Intz智领 - 苹果iOS越狱教程…」→「6Z 越狱」）。

---

## 执行步骤（Safari 内手动操作）

1. **备份**：Safari 菜单「文件 > 导出 > 书签…」，存到桌面（如 `书签备份-2026-12-22.html`）。
2. **新建结构**：打开「书签 > 编辑书签」，在书签栏下新建 7 个顶层文件夹 `Dev` `AI` `Tools` `Design` `Career` `Learn` `Life`，再按总览建好各自的子文件夹。
3. **按映射表迁移**：对照上面每节，把原文件夹里的书签拖进新目录（Safari 书签编辑里可 ⌘/⇧ 多选后一起拖）。
   - 建议顺序：先做 AI、Tools、Design、Career（改动最少），再做 Dev（iOS / Flutter / Frontend / General），最后 Learn、Life。
4. **删重复**：按「删除清单」删 `Tool` 整包、第二个 `Freelancer` 的两条重复、`AI` 里重复的 skillsmp。
5. **处理 Learning**：把「通义tongyi.ai」拖到 AI/Tools、「一本册子」拖到 Learn/Books；删掉 Learning 里的 3 个空子目录和 Learning 外壳；删 `Meaning`、`BookmarksMenu` 空文件夹。
6. **核对数量**：书签栏应只剩 7 个顶层文件夹；各目录数量对照总览（Dev 54 / AI 30 / Tools 21 / Design 9 / Career 16 / Learn 13 / Life 47，共 190）。

> 如果嫌手动拖 190 条太慢：告诉我一声，我可以生成一份整理好的书签 HTML 文件，Safari「文件 > 导入自 > 书签 HTML 文件…」导入后会得到一个现成的文件夹树，拖到书签栏再删旧文件夹即可（效果相同，操作更少）。

---

## 命名与长期习惯（可选但建议）

- **书签栏只放 7 个顶层文件夹**，别再往书签栏平铺零散书签或新文件夹；新加内容先想清楚子目录再放，不进「misc」。
- **不想让书签栏太宽**：把 7 个文件夹留在书签栏即可，其余内容（阅读列表等）不占栏位。
- **临时查文档用 Safari 标签页组**：按项目开一个标签页组（如 "项目A-文档"），项目结束后整组关掉/删掉，不污染书签。
- **阅读列表只当「稍后读」**：现在 125 条没清，建议每周/每月清一次——值得留的转进对应书签目录或笔记，其余删掉。
- **季度清理**：每季度花 10 分钟过一遍，断链、过期、重复的直接删。
- 可选进阶：Safari 有「个人资料」(Profiles) 可把工作/个人书签完全分开；如果以后要标签化 + 全文搜索 + 查重，再考虑 Raindrop.io（免费，支持从 Safari 书签 HTML 导入，有 Safari 扩展）。

---

## 验证

整理完成后我可以再读一次 `~/Library/Safari/Bookmarks.plist` 做程序化核对，期望：

| 检查项 | 期望值 |
|---|---|
| 书签栏顶层文件夹 | 7 个：Dev / AI / Tools / Design / Career / Learn / Life |
| 书签栏书签总数（含新目录） | 190 |
| 书签栏重复 URL | 0 |
| `Tool`、第二个 `Freelancer`、`Meaning`、`Learning` 空壳 | 均已不存在 |
| ReadingList | 未受影响（125 条） |

自查方法：Safari「书签 > 编辑书签」里展开各目录数一数，或告诉我「整理好了」，我来跑核对。
