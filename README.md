# Web Bookmarks Plus — Alfred Workflow

在 Alfred 里搜索 **Safari + Chrome** 书签；在**同一个书签结果列表**里，直接按 `Enter` 或修饰键 `⌥` / `⌃` / `⌘` / `⇧` / `fn`，就会用对应按键映射的已安装浏览器打开书签，不需要再进入第二级浏览器选择页面。

## 触发方式

- 在 Alfred 输入 `bm `（默认关键字）→ 搜索书签 → 在结果上按 `Enter` 或修饰键直接打开。
- 按快捷键 `⌥⌘B`（默认）→ 直接进入书签搜索，后续相同。
- 关键字 `bm` 和快捷键 `⌥⌘B` 都可以在 Alfred 的 Workflow 编辑器中自行修改（双击对应的 Script Filter / Hotkey 触发器即可）。

## 功能

- **单级交互（Script Filter `mods`）**：`bm` / `⌥⌘B` → 书签搜索（Script Filter）→ 在结果上按 `Enter` 或修饰键，直接传给打开动作。
  - 按键按「浏览器列表与顺序」中**已安装**浏览器的顺序自动分配（最多 6 个）：

    | 按键 | 映射到 | Alfred mods key |
    |---|---|---|
    | `Enter`（↩） | 第 1 个已安装浏览器（默认浏览器） | 默认 `arg` |
    | `⌥` + `Enter` | 第 2 个已安装浏览器 | `alt` |
    | `⌃` + `Enter` | 第 3 个已安装浏览器 | `ctrl` |
    | `⌘` + `Enter` | 第 4 个已安装浏览器 | `cmd` |
    | `⇧` + `Enter` | 第 5 个已安装浏览器 | `shift` |
    | `fn` + `Enter` | 第 6 个已安装浏览器 | `fn` |

  - 每条书签结果的副标题直接显示按键映射，例如：
    - 第 1 行：`↩ 打开 Google Chrome · ⌥ 打开 Safari · ⌃ 打开 ego lite`
    - 第 2 行：`Chrome（Default）  ·  书签栏 / 全栈  ·  aihot.news`
  - 按住修饰键时，Alfred 会显示该按键对应的副标题，例如 `⌥ + Enter：用 Safari 打开`、`⌃ + Enter：用 ego lite 打开`。
  - `strictmods: true`：没有映射的修饰键 + `Enter` 不会触发打开，避免误用默认浏览器。
  - 只映射已安装浏览器；未安装的浏览器不会出现，也不会占用按键。
  - 最多直接映射 6 个已安装浏览器。超过 6 个时只映射配置顺序中的前 6 个，结果首行追加 `· 另有 N 个未映射`，结果列表末尾追加一条不可执行的提示项列出未映射的浏览器；在配置中把它们调到前 6 位即可。
  - 空查询列出全部书签；最多返回 250 条（`MAX_RESULTS`）。
  - 界面与输出中不出现 JSON / 代码：标题、副标题、mods 副标题都是可读文本；`arg` 只作为隐藏参数传给打开动作。
- **书签来源**：
  - Safari：`~/Library/Safari/Bookmarks.plist`；读取失败时回退到导出的 Netscape HTML 书签文件。
  - Chrome：`~/Library/Application Support/Google/Chrome/*/Bookmarks`（JSON，支持多个 profile）。
  - 每条结果会标注来源（如 `Safari`、`Chrome（Default）`）、文件夹路径与域名。
  - 跨 Safari / Chrome / profile 按规范化 URL 去重合并，保留首次出现的标题与文件夹，合并来源与文件夹；例如 `Safari、Chrome（Default）`、`书签栏 等 2 处`。
  - Chrome 读取失败不影响 Safari；Safari 失败但 Chrome 可读时仍显示 Chrome 结果；只有两边都读不到才显示错误。
- **搜索规则**：
  - 支持空格分词，多词需全部命中（AND）。
  - 匹配标题、文件夹路径、URL、域名；不区分大小写和全半角。
  - 按相关性排序：完全匹配 > 标题前缀 > 标题包含 > 文件夹 > 域名 > URL。
  - 结果支持 Alfred 的 `Copy`（复制 URL）和 `Large Type`。
  - 不缓存书签，每次触发实时读取。
- **浏览器自动检测**：
  - 扫描 `/Applications`、`~/Applications`、`/System/Applications`、`/System/Applications/Utilities` 以及 Safari 所在的 Cryptex 应用目录。
  - 识别的内置浏览器：Google Chrome、Safari、Arc、Microsoft Edge、Firefox、Brave Browser、Chromium、Opera、Vivaldi；只显示扫描到确实已安装的项。
  - 自定义应用：在配置里填写存在的 `.app` 完整路径（或多个，换行/逗号分隔），或在扫描到的应用里按应用名 / Bundle ID 匹配。
- **打开方式**：
  - 内置浏览器：`open -b <bundle-id> <url>`。
  - 自定义应用：`open -a <.app 路径> <url>`。
  - 若所选浏览器启动失败，会自动回退到系统默认浏览器打开并发出 macOS 通知。
  - 若参数缺少 `browser`，`open_url.py` 直接报错「未选择浏览器」，不会回退默认浏览器。
  - 没有可用的已安装浏览器时，Script Filter 显示不可执行的提示项「未检测到已安装的浏览器」。

## 文件结构

```
workflow/                         # 解包可运行的 Alfred workflow 目录（可直接复制覆盖到已安装的 workflow 目录）
  info.plist                      # Workflow 定义：Hotkey + bm Script Filter + 打开动作 + 用户配置
  icon.png                        # 256×256 Workflow 图标
  scripts/
    bookmarks_core.py             # 书签读取（Safari plist / HTML、Chrome JSON）、去重合并、检索排序、浏览器检测/解析、打开与回退
    alfred_search.py              # 单级 Script Filter：搜索 Safari + Chrome 书签，输出默认 arg 与 mods（每个按键对应浏览器）
    open_url.py                   # 打开动作：接收 {"url","browser"}，按所选浏览器打开（支持 --dry-run 调试）
scripts/
  build_workflow.py               # 校验 workflow 结构与打包 dist/Web-Bookmarks-Plus.alfredworkflow
  install.sh                      # 构建（可选）后调用系统 open 把 .alfredworkflow 交给 Alfred 导入
tests/
  test_bookmarks.py               # 65 个单元/集成测试
dist/
  Web-Bookmarks-Plus.alfredworkflow # 已构建好的安装包（v1.2.0）
README.md                         # 本文件
```

## 安装

### 方式一：直接导入已构建的包

```bash
open dist/Web-Bookmarks-Plus.alfredworkflow
# 或
bash scripts/install.sh --no-build
```

Alfred 会导入 `Web Bookmarks Plus` workflow（如弹出确认窗口点 Install）。随后在 Alfred 里输入 `bm `（注意空格）或按 `⌥⌘B`，在书签结果上按 `Enter` / `⌥` / `⌃` / `⌘` / `⇧` / `fn` 即可用对应浏览器直接打开。

> 本次交付没有把 workflow 写入你的 Alfred 偏好设置（需要你在 Alfred 的 Import 窗口点击 Install，或自己把 `workflow/` 复制覆盖到已安装的 workflow 目录）。
> **升级覆盖说明**：显示名称已改为 `Web Bookmarks Plus`，但 Bundle ID 仍保持 `com.lizekun.safari-bookmarks`，因此可覆盖升级已安装实例；直接复制 `workflow/` 覆盖或导入新包时，已有用户配置（如 `bookmark_include_reading_list`、`bookmark_browser_custom`）会保留。旧版残留的 `bookmark_select.py` / `browser_search.py` 已不再被 `info.plist` 引用，可以删除。

### 方式二：重新构建再导入

```bash
/usr/bin/python3 scripts/build_workflow.py   # 生成 dist/Web-Bookmarks-Plus.alfredworkflow
bash scripts/install.sh                      # 构建并交给 Alfred 导入
# 或只构建后双击/ open 包
```

需要系统自带的 `/usr/bin/python3`（macOS 上为 Python 3.9+），无第三方依赖。

## 配置

在 Alfred 的 **Workflows → Web Bookmarks Plus → Configure Workflow** 中可配置（对应 `info.plist` 的 `userconfigurationconfig`）：

| 变量 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `bookmark_browsers` | 文本框 | `chrome, safari, arc, edge, firefox, brave, chromium, opera, vivaldi, custom` | 浏览器**显示子集、顺序与按键映射**（逗号或空格分隔）。可用 key：`chrome`、`safari`、`arc`、`edge`、`firefox`、`brave`、`chromium`、`opera`、`vivaldi`、`custom`（自定义应用占位）。只有本机真正安装的浏览器才会出现；已安装的按顺序映射到 `Enter`（第 1 个即默认浏览器）、`⌥`、`⌃`、`⌘`、`⇧`、`fn`，最多 6 个。删除某项即可隐藏，调整顺序即可改变按键映射；留空使用默认顺序。 |
| `bookmark_browser_custom` | 文本框 | 空 | 自定义浏览器应用：可填多个 `.app` 完整路径（换行/逗号分隔，如 `/Applications/Arc.app`），或已扫描到的应用名 / Bundle ID（如 `Arc`、`company.thebrowser.Browser`）。只有路径真实存在或能在已扫描应用里匹配到时，才会通过 `bookmark_browsers` 中的 `custom` 位置加入列表并参与按键映射。 |
| `bookmark_include_reading_list` | 复选框 | 关 | 勾选后把 Safari 阅读列表也列出来（归到「阅读列表」文件夹下）。 |
| `bookmark_html_file` | 文件选择 | 空 | 可选：Safari「文件 > 导出 > 书签…」得到的 HTML，在 `Bookmarks.plist` 不可读时作为 Safari 回退来源。 |

说明：

- 不再有单独的默认浏览器配置项（如旧的 `bookmark_browser`）；`Enter` 使用 `bookmark_browsers` 中**第 1 个已安装浏览器**。想改默认浏览器或按键映射，调整 `bookmark_browsers` 顺序即可。例如本机只装了 Chrome、Safari 并配置了自定义应用 `ego lite` 时：
  - 默认顺序 `chrome, safari, ..., custom` → `Enter` Chrome、`⌥` Safari、`⌃` ego lite；
  - 改成 `safari, chrome, ...` → `Enter` Safari、`⌥` Chrome。
- 同一浏览器在列表中重复出现会被去重；不存在的浏览器 key 会被忽略；未安装的浏览器不会占位。
- 超过 6 个已安装浏览器时，仅前 6 个获得按键映射；未映射的浏览器会在结果里明确提示，调整顺序即可把需要的浏览器放进前 6。
- 未映射的修饰键 + `Enter` 因 `strictmods: true` 不会触发任何打开动作。
- 书签列表只显示标题、按键映射提示与来源/文件夹/域名；`arg` 中隐藏的 JSON（`{"url":"...","browser":"..."}`）只传给 `open_url.py`，不会显示在 Alfred 界面里，也不再写入 `pending_bookmark.json`。
- 仅 `http://` / `https://` 书签会被列出与打开。

## 数据源与回退

1. **Safari plist（主数据源）**：`~/Library/Safari/Bookmarks.plist`（测试/调试可用环境变量 `SAFARI_BOOKMARKS_PLIST` 覆盖）。
   - 跳过 `WebBookmarkTypeProxy`；`BookmarksBar` / `BookmarksMenu` 外壳不展示在路径中，其下书签路径显示为「书签栏」或 `Dev / Frontend` 等；`Learning` 等顶层目录保留。
   - 列表型书签从 `URIDictionary.title` 取标题，取不到时回退域名 / URL。
   - 默认排除阅读列表，可勾选配置包含。
2. **Safari HTML 回退**（当 plist 无法读取时，按顺序尝试）：
   - Workflow Configuration 的 `bookmark_html_file`；
   - 环境变量 `SAFARI_BOOKMARKS_HTML`；
   - `~/Library/Safari/Bookmarks.html`。
   - 支持 Netscape 书签 HTML（Safari 导出格式，也支持本仓库 `safari-bookmarks-organized.html`）。
3. **Chrome 书签**：扫描 `~/Library/Application Support/Google/Chrome` 下所有含 `Bookmarks` 文件的 profile 目录（`Default` 优先，其次 `Profile N` 按数字排序，其余按名称）；可用环境变量 `CHROME_BOOKMARKS_DIR` 覆盖 Chrome 根目录。
   - 支持 `bookmark_bar`、`other`、`synced` 等根节点；保留文件夹路径（如 `书签栏 / 全栈`）。
   - 单个 profile 读取失败只跳过该 profile 并追加 warning，不影响 Safari 与其他 profile。
4. **去重合并**：按规范化 URL 去重（scheme/host 小写、去掉尾部 `/`；query 与 fragment 保留），保留首次出现的标题、URL 和文件夹，合并来源名称与所有出现过的文件夹标签。
5. **权限**：若 Mac 的 TCC 限制导致 Alfred 读不到 Safari 书签（或 Chrome 书签位于受保护目录），请给 Alfred 授予「完全磁盘访问权限」，或在配置里指定导出的书签 HTML 文件。

## 使用示例

- 输入 `bm` → 列出全部书签；继续输入 `react` → 匹配标题 / 路径 / URL。
- 输入 `bm flutter 文档` → 多词过滤。
- 在书签结果上：
  - `Enter` → 用第 1 个已安装浏览器（默认顺序下为 Google Chrome）打开；
  - `⌥ + Enter` → 用第 2 个已安装浏览器（默认顺序下为 Safari）打开；
  - `⌃ + Enter` → 用第 3 个已安装浏览器（如自定义的 ego lite）打开；
  - 按住修饰键时看副标题确认将用哪个浏览器打开。
- 按 `⌥⌘B` → 跳过关键字直接进入书签搜索。
- 若安装/配置了其他浏览器：在 Configure Workflow 中调整 `bookmark_browsers` 的列表与顺序；把未内置识别的应用路径填到 `bookmark_browser_custom`，并确保 `bookmark_browsers` 中包含 `custom`。

## 验证记录

### 自动测试

```bash
/usr/bin/python3 -m unittest discover -s tests -v
```

结果：**65 个测试全部通过**，覆盖：

- Safari plist 解析（标题字段、文件夹路径、跳过阅读列表 / Proxy / 非 http(s)、可选包含阅读列表）；
- Netscape HTML 解析（含转义、嵌套文件夹、跳过非法链接、本仓库整理 HTML 解析出 190 条）；
- Chrome JSON 解析（多 profile、`Default` 优先、文件夹路径、无效 JSON/缺失目录容错、Chrome 失败不影响 Safari、仅 Chrome 可用）；
- 跨来源 URL 去重合并（来源列表、文件夹标签、`等 N 处` 展示）；
- 关键词搜索、多词 AND、标题/文件夹/域名匹配、全半角/大小写、无匹配与 limit；
- 浏览器自动检测（内置浏览器、仅显示已安装、配置子集与顺序、自定义 `.app` 路径、应用名匹配、自定义路径不存在不显示、无浏览器、系统默认仅内部使用）；
- `resolve_browser` 必须显式传 key，缺少浏览器时 `open_with_browser` 报错；
- 打开命令构造：`open -b <bundle>` / `open -a <path>` / 打开失败回退系统默认、回退也失败时报错、系统默认失败不重试，`--dry-run` 输出；
- **单级 mods 集成**：真实子进程运行 `alfred_search.py`，断言 `strictmods: true`；每条书签 `arg` 为 `{"url","browser":<第1个已安装>}`；`mods` 仅包含已安装浏览器，且 `alt/ctrl/cmd/shift/fn` 的 `arg`、`subtitle` 与副标题按键提示正确；界面文本不含 JSON/代码；
- **按键映射**：默认顺序 `Enter` Chrome / `⌥` Safari，反序 `safari, chrome` 时 `Enter` Safari / `⌥` Chrome；配置子集、顺序与自定义 `.app`（`safari, custom, chrome` → `Enter/⌥/⌃`，自定义应用 `open -a`）；6 个槽位全部映射，第 7 个未映射时首行提示与末尾提示项正确；无已安装浏览器时返回明确提示项；
- **真实 argv**：通过伪造的 `open` 可执行文件记录实际调用参数，验证默认 `arg` → `open -b com.google.Chrome <url>`、`⌥` 的 `arg` → `open -b com.apple.Safari <url>`；
- `info.plist` 结构：显示名称为 `Web Bookmarks Plus`、Bundle ID 保持 `com.lizekun.safari-bookmarks`；Hotkey 存在并连接到书签 Script Filter；`bm` 关键字可编辑；**只有一个 Script Filter**，书签 Script Filter 直接连接到打开动作；不再引用 `bookmark_select.py` / `browser_search.py`；
- 打包校验与解压后单级流程运行（`alfred_search.py` → `open_url.py --dry-run` 默认与 `⌥` 参数）。

### 针对本机真实数据的验证

- 实时读取 `~/Library/Safari/Bookmarks.plist`：原始 **214** 条 http/https 书签，去重后 **190** 个唯一 URL（24 条重复已合并，展示为如 `Agent 等 2 处` 这样的合并项）。
- 实时读取 `~/Library/Application Support/Google/Chrome/Default/Bookmarks`：原始 **6** 条（`书签栏` 5 条、`其他书签` 1 条，仅 `Default` 一个 profile）。
- 合并去重后共展示 **196** 条（Safari 190 + Chrome 6，两者无重复 URL）；新 Script Filter 空查询仍返回 196 项，`bm react` 仍返回 4 项。
- 默认配置下本机已安装浏览器检测为 `Google Chrome`、`Safari`；加上本机配置的自定义应用 `ego lite` 后为 `Google Chrome`、`Safari`、`ego lite`。
- 用真实书签 `bm aihot` 跑新 Script Filter（临时环境，不写 Alfred 偏好设置），实际输出片段：
  ```json
  {
    "skipknowledge": false,
    "strictmods": true,
    "items": [
      {
        "title": "Token 羊毛 · AIHOT",
        "subtitle": "↩ 打开 Google Chrome · ⌥ 打开 Safari\nChrome（Default）  ·  书签栏 / 全栈  ·  aihot.news",
        "arg": "{\"url\":\"https://aihot.news/free-tokens\",\"browser\":\"chrome\"}",
        "mods": {
          "alt": {
            "valid": true,
            "arg": "{\"url\":\"https://aihot.news/free-tokens\",\"browser\":\"safari\"}",
            "subtitle": "⌥ + Enter：用 Safari 打开"
          }
        }
      }
    ]
  }
  ```
- 加上本机旧配置（`bookmark_include_reading_list=true`、`bookmark_browser_custom="ego lite"`）后，同一条书签实际输出：
  - 副标题首行：`↩ 打开 Google Chrome · ⌥ 打开 Safari · ⌃ 打开 ego lite`
  - `mods`：`alt`（`browser: "safari"`，`⌥ + Enter：用 Safari 打开`）与 `ctrl`（`browser: "/Applications/ego lite.app"`，`⌃ + Enter：用 ego lite 打开`）。
- `open_url.py --dry-run` 对实际 `arg` / `mods` 参数输出：
  - `Enter`（Chrome）：`["open", "-b", "com.google.Chrome", "https://aihot.news/free-tokens"]`
  - `⌥`（Safari）：`["open", "-b", "com.apple.Safari", "https://aihot.news/free-tokens"]`
  - `⌃`（ego lite）：`["open", "-a", "/Applications/ego lite.app", "https://aihot.news/free-tokens"]`
- 打包：`dist/Web-Bookmarks-Plus.alfredworkflow`（**22,318 bytes**，5 个文件：`icon.png`、`info.plist` 与 3 个脚本 `alfred_search.py`、`bookmarks_core.py`、`open_url.py`），`plutil -lint workflow/info.plist` 通过，`build_workflow.py --validate-only` 通过，版本 `1.2.0`，bundleid `com.lizekun.safari-bookmarks`。
- 本机未安装 Arc / Edge / Firefox / Brave / Chromium / Opera / Vivaldi，因此这些浏览器只通过测试夹具验证检测过滤、按键映射、溢出提示与命令构造，未实际拉起。

## 已知限制 / 后续可做

- 未写入 Alfred 偏好设置，也未在 Alfred 主搜索框中自动按键触发；需要你导入（或复制 `workflow/`）后在 Alfred 中确认 `bm` / `⌥⌘B` 与修饰键+回车打开。`mods` 与 `strictmods` 需要支持这些字段的较新 Alfred 版本。
- `fn` 键在部分外接键盘上可能不存在或需要配合 `fn` 锁定设置；若习惯使用外接键盘，可把常用浏览器排在配置的前 5 位。
- 最多直接映射 6 个已安装浏览器；超过时只映射前 6 个并在结果里提示，未映射的浏览器需调整 `bookmark_browsers` 顺序到前 6。
- 已安装检测基于标准 Applications 目录扫描；装在非标准位置且未在 `bookmark_browser_custom` 中填写的应用不会出现在列表里（可以在自定义应用路径中补充）。
- 仅列出并打开 `http://` / `https://` 链接；`javascript:`、`file:`、`data:` 等会被跳过。
- 阅读列表仅支持 Safari，HTML 回退与 Chrome 来源不包含阅读列表。
- 所选浏览器启动失败时（例如应用被手动删除）会回退系统默认浏览器并通知；若不希望回退，可在所选浏览器失败时由 macOS 默认浏览器接管处理。
- 去重按规范化 URL 合并，`http` 与 `https`、带与不带 `www` 等仍视为不同 URL；合并后保留第一个书签的标题与主文件夹，其余显示在来源/文件夹标签中。
