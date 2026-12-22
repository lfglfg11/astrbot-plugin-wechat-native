# 微信聊天附件管理与发送（#42）

状态：已接入插件，待实机验收。参考 [讨论稿](attachment-research.md)、[评审与改进清单](attachment-review.md)、[交互样稿](attachment-preview.html)、[Issue #42](https://github.com/neozhu/astrbot-plugin-wechat-native/issues/42)、[agent-wechat v4.12.1 发布说明](https://github.com/thisnick/agent-wechat/releases/tag/v4.12.1)、[v4.12.1 OpenAPI](https://github.com/thisnick/agent-wechat/blob/v4.12.1/interfaces/http/openapi.json)、[群聊管理规格](SPEC-wechat-native-group-management.md) 与 [工具可见性规格](SPEC-wechat-tool-visibility.md)。

本方案围绕「AstrBot 插件数据目录 + WeChat Native 面板『附件管理』页签 + 扁平 1 级目录（1 个目录 = 1 个权限区，三档可见范围）+ 聊天引用保存 / 按需检索 / 授权原件发送」构建完整闭环，让微信机器人从纯文字问答升级为可交付受控资料原件的私聊与群聊智能体。

## 1. 范围、非目标与应用场景

### 首版范围（Phase 1）

- **附件存储**：默认使用 AstrBot 插件数据目录下的 `attachments/`。首次初始化后绑定路径与 `library_id`，已有库缺失、只读或标识不匹配时暂停附件操作并告警。
- **文件类型范围**：微信对话保存覆盖通用文件消息（`type=49, appMessageType=6`）、图片（`type=3`）、原生视频（`type=43`，MP4/MOV）、语音（`type=34`，Native 解码 WAV）、文字（`type=1`）及合并转发聊天记录（`49/19`、`49/40`，结构化 JSON 归档），按后缀黑名单拦截可执行文件与脚本等高危类型。
- **面板「附件管理」页签**：面向 Dashboard 管理员提供文件上传、下载、元数据编辑（草稿保存、扩展名只读、放宽可见范围前二次确认）、两段式自动元数据提取（默认仅本地规则提取；默认模型补全由 `attachment_auto_describe=False` 显式控制，私有目录仅对聊天保存的微信图片按开关自动识别）、原地版本替换（递增 `file_revision`，保留 `attachment_id` 与所属目录权限）、扁平 1 级目录管理与三档可见范围（仅管理员 / 公开 / 仅指定会话）、类型筛选（文档 / 图片 / 视频 / 语音 / 聊天记录 / 其他）、图片/视频/语音/对话记录鉴权分块在线预览（视频超过 25 MiB 先提示下载或确认加载）、审计区按需解析来源名称、容量配额展示与自动后台 GC/完整性维护（平时不占顶栏，仅异常时展示提示条）。
- **聊天 LLM 工具**：管理员私聊支持引用保存、更新/替换与删除，群聊仅允许 AstrBot 管理员真实 @机器人并引用受支持的原消息保存到「待整理」；已授权的私聊与群聊支持按需检索、目录导航与向当前会话发送原件（`kind="file"`）。
- **发送策略与风控**：采用机器人级全局配置 `attachment_send_mode`（默认 `explicit`，仅用户明确索取时发送；可选 `proactive` 允许命中场景主动附送）与 `attachment_group_cooldown_seconds`（默认 `300` 秒），单条触发消息最多发送 1 个附件，不在单文件或目录上重复配置。

### 明确非目标（Phase 1 不做）

- **不以微信原生收藏作为附件库后端**：经核对 `agent-wechat` v4.12.1 OpenAPI，`GET /favorites` 无文本检索；`POST /favorites` 的 `messageId` 不支持直接收藏文件消息（只能包装为 `note.blocks`）；新建笔记无 `Idempotency-Key`，超时易重复创建；`PUT /favorites/{id}/note` 在手机端改动后会返回 `-435` 生成冲突副本；所有写接口要求 `admin` scope；二次发送还需经微信 CDN 下载再上传，延迟与失败点翻倍。现有 [favorite_notes.py](../favorite_notes.py) 保持独立不变。
- **不做动态文件生成、通用 AstrBot `File` 组件适配与向量库（RAG）**：不引入嵌入模型、外部对象存储或独立前端构建链。
- **首版不开放普通用户自助保存**：聊天侧保存仅限 AstrBot 管理员，替换、删除还须私聊，避免刷爆磁盘或产生归属争议；普通用户私聊个人隔离收藏库留待 Phase 2。
- **面板不做主动群发/推发工具**：面板仅负责文件库维护、目录组织与授权配置，实际发送统一由微信对话触发。
- **不做宿主机目录后台自动扫描**：首版仅通过面板上传与微信对话引用入库；可选的手动触发 `import/` 扫描按钮留待后续按需评估。

### 典型微信 AI 智能体应用场景

| 范围 | 场景 | 使用方式 |
| --- | --- | --- |
| 私聊 | 售前/客服资料顾问 | 面板预置产品说明书、版本对比表、公开报价单并授权私聊；客户咨询时精准发原件，未授权内部底价表不可检索、不泄露 |
| 私聊 | 售后自助排障交付 | 用户描述报错或发截图后，AI 给出排查步骤并发送对应型号的手册、补丁说明或工具包 |
| 私聊 | 表单与模板发放 | 客户询问入驻、开票或合作流程时，按类型发送对应申请表模板、协议与开票信息 |
| 私聊 | 管理员随身文件管家 | 管理员在私聊引用合同、发票、证照说“存一下，这是……”，默认存入私有「待整理」区；外出时随时搜取原件发回 |
| 群聊 | 社区/课程群自助取件 | 授权入门指南、课件与作业模板给指定群；群成员按群触发规则（如真正 `@机器人`）自助领取，多版本时先确认再发 |
| 群聊 | 项目群单一真相源 | 维护最新 PRD、接口文档与品牌规范；迭代时面板原地替换新版，所有成员即时获取最新版，原 ID 与授权不变 |
| 群聊 | 多客户交付群严格隔离 | 通用手册授权全部白名单群，客户 A 定制方案仅授权客户 A 群；客户 B 群无论如何追问或猜 ID 都无法查到或发出 |
| 群聊 | 活动群资料派发 | 结合群接龙与群聊摘要，会前分发日程与签到指引，会后一键授权嘉宾资料包，活动结束可随时撤销授权 |
| 联动 | 与 AstrBot 知识库互补 | 知识库（RAG）负责“读懂文档、回答细节条款”，附件库负责“精准交付原件”，并覆盖扫描版 PDF、Office 模板与压缩包 |

## 2. 模块归属与架构边界

遵循现有分层约定，`main.py`、`adapter.py` 与 `connection_view.py` 只保留编排与路由接线，业务逻辑放在独立模块中：

| 模块 | 职责 | 边界约束 |
| --- | --- | --- |
| `attachment_store.py`（新增） | 存储路径解析、内容寻址 `blobs/` 流式原子读写、SHA-256 校验、引用计数 GC、`tmp/` 启动清理、配额控制、`library.sqlite3` 读写、中文检索打分与授权解析 | 绝不实例化或修改 [state.py](../state.py) 的 `StateStore` |
| `attachment_tools.py`（新增） | 5 个 LLM 工具入口、权限与范围校验、渐进式目录视图构造、撤回/来源复核、冷却门控及 `action_intents`/`sends` 对接；私聊简短保存复用共享自动元数据识别服务 | 通过 `tool_support.context` 获取可信身份，发送任务使用 [adapter.py](../adapter.py) 的 `track_send_task` |
| `attachment_panel.py`（新增） | 面板「附件管理」后端操作（目录 CRUD、流式上传暂存与提交、原地替换、下载、授权编辑器、共享自动元数据识别与隐私开关、异常触发式 GC/完整性修复） | 仅由 `ConnectionView` 在 Dashboard 管理员鉴权后调用；复用 [own_profile.py](../own_profile.py#L41-L63) 的 `context.llm_generate` 模式，零新增第三方依赖；不新建适配器或 `StateStore` |
| [config.py](../config.py) | 仅展示附件库和自动识别两个开关，其他参数使用运行时默认值并兼容已有配置 | 保持安全默认（`enable_attachments=False`、`attachment_send_mode="explicit"`、`attachment_auto_describe=False`） |
| [native_client.py](../native_client.py) | 抽出通用流式 `fetch_file(..., video=False)`（视频支持 `original → normal` 回退、MP4/MOV 校验与视频超时）与泛化流式 `send_file`，先查 `GET /capabilities` 校核 `file` 能力与大小上限；`fetch_voice(..., max_bytes=...)` 支持 `remote` 远端转存状态 | 沿用超时、大小校验、SHA-256 校验、重定向与代理防护 |
| [event.py](../event.py) | 开启附件时保留引用文件清洗名 `[文件] <文件名>` 及 `[视频]`（`type=43`）、`[语音]`（`type=34`）、`[聊天记录]`（`49/19`、`49/40`）占位，避免被改写为“不支持此引用消息的内容” | 保持现有引用、撤回与消息转换契约 |
| [adapter.py](../adapter.py) | 开启附件时对引用扫描版/加密/超文本限制 PDF 降级放行；在 `_send_chain` 接入通用文件发送路径 | 复用 `_send_lock`、`loop_guard.gate`、撤回检查与回执状态转换 |
| [tool_policy.py](../tool_policy.py) | 按会话级稳定条件过滤 5 个附件工具的请求级可见性 | 保持只读、不访问 Native、不破坏 Prompt Cache 前缀 |
| [main.py](../main.py) | 注册 5 个 `@filter.llm_tool` 工具与 3 个附件管理 Web API 路由 | 不向 `@filter.llm_tool` 传或叠 `permission_type` |
| [connection_view.py](../connection_view.py) · `views/connection/` | 增加第 4 个页签「附件管理」及静态前端模块 `attachments.js`（与样式） | 复用现有管理员鉴权、`no-store` 响应头与机器人切换竞态防护 |
| [deployment.md](deployment.md) | 推荐镜像升级对齐 `v4.12.1`，说明附件与 AstrBot 数据一同持久化 | 保留现有 token 挂载与网络隔离 |

## 3. Docker 数据卷与物理存储设计

### 3.1 Compose 挂载（对齐 Native v4.12.1）

基于 [deployment.md](deployment.md#L78-L122)，复用 `astrbot_data` 卷，将 `agent-wechat` 推荐镜像对齐 `v4.12.1`：

```yaml
services:
  astrbot:
    volumes:
      - astrbot_data:/AstrBot/data
      - /opt/agent-wechat-native/api-token:/run/secrets/wechat-api-token:ro
      - /opt/agent-wechat-native/admin-token:/run/secrets/wechat-admin-token:ro

  agent-wechat:
    image: ghcr.io/thisnick/agent-wechat-native:v4.12.1

volumes:
  astrbot_data:
  agent_wechat_native_data:
  agent_wechat_native_scratch:
```

`astrbot_data` 同时保存配置、会话、消息回执和附件库。旧绑定与固定目录不一致时暂停附件读写，保留原库和绑定。

### 3.2 实例隔离、首次绑定与卷内布局

每个机器人实例的目录键复用 [connection_probe.py](../connection_probe.py#L25-L34) 的规范化服务地址与 [state.py](../state.py#L15-L17) 的按机器人隔离语义：

```python
instance_key = hashlib.sha256(
    f"{identity_hash(config)}:{bot_id}".encode()
).hexdigest()
```

- **首次初始化 vs 重开已有库（Fail-Closed）**：
  - **首次初始化**（Plugin KV 尚无该 `instance_key` 绑定记录）：固定使用 `StarTools.get_data_dir(PLUGIN_ID) / "attachments"`，忽略旧配置 `attachments_dir`。实例空目录可初始化，已有库须先核验归属再绑定。初始化成功后生成 UUID `library_id` 写入 `library_meta`，并在 Plugin KV 中持久化绑定 `(resolved_path, library_id)`。
  - **重开已有库**（Plugin KV 已存在绑定记录）：遇到路径不存在、卷变为只读、目录存在但缺失 `library.sqlite3`（如挂载丢失但宿主目录可写）、或 `library_meta.library_id` 与 Plugin KV 记录不一致时，**必须暂停所有附件读写操作并向面板与工具返回明确告警**，绝不静默回退至其他目录，也绝不在同路径下悄悄创建空库。

卷内目录结构（严禁用用户文件名或中文目录名拼接磁盘路径）：

```text
data/plugin_data/astrbot_plugin_wechat_native/attachments/
└── <instance_hash>/
    ├── instance.json              # 运维可读标识：bot_id / account_id / library_id / schema_version（不含凭据）
    ├── library.sqlite3            # 权限 0600，WAL，synchronous=FULL，foreign_keys=ON
    ├── blobs/
    │   └── <sha256[:2]>/
    │       └── <sha256>           # 权限 0600，无扩展名内容寻址原件，同内容自动去重
    └── tmp/                       # 流式上传/下载与校验中转区，仅清理非活跃过期文件
```

### 3.3 原子性、写入协调与配额

- **实例级写入协调锁**：同一机器人实例的面板上传/替换/删除、聊天保存/替换/删除及后台 GC 共用同一个写入协调锁（覆盖**配额预留 → `os.replace` 移入 `blobs/` → SQLite 事务提交 → 删除旧 blob 前的零引用复核**）。慢速流式上传/下载与哈希计算在锁外完成，既防竞态又不阻塞并发读取。
- **原子落盘**：所有入库（面板上传或聊天下载）均流式写入带活跃租约的 `tmp/` 临时文件并同步计算 `sha256` 与 `byte_size` → 校验扩展名与单文件上限 → 进入协调锁复核剩余配额（含在途 `tmp/` 预留字节）→ `os.replace` 原子移入 `blobs/<sha256[:2]>/<sha256>`（`0600`）→ 单事务提交 `library.sqlite3`。任何步骤失败均清理临时文件，不留半成品。
- **原地替换**：新原件先完成校验与暂存，在协调锁内与上传**共用相同单文件大小、配额（扣除旧 blob 仅在旧引用归零后计入，预留新文件完整字节确保替换中断不超配额）与高危后缀校验** → 原子进入 `blobs/` → 单事务更新 `attachments` 行的 `sha256 / byte_size / mime_type / ext / filename / version_note / updated_at / replaced_at`，并将 `file_revision` 递增 `+1` → 提交成功后在锁内复核旧 `sha256` 引用计数，归零时再删除旧 blob。
- **发送前校验**：读取发送前检查目标 `blob` 存在且实际大小（及 `sha256`）与索引一致；原件缺失或损坏时明确返回不可用，绝不凭一条索引记录宣称已发送。
- **与消息日志解耦**：文件名、别名、目录描述、用途说明与授权关系只存在 `library.sqlite3`。[state.py](../state.py) 保持仅存 ID、游标与回执（`action_intents` 与 `sends`），不落盘文件名或描述正文。
- **自动维护与安全 GC**：后台定期/启动清理跳过仍在活跃租约内的 `tmp/` 文件；对落盘后提交前中断留下的孤立 blob 实施**至少 10 分钟宽限期**，并在删除前于协调锁内二次复核 SQLite 引用计数为零（杜绝并发同内容入库时误删刚落盘的 blob）。面板顶栏**不**常驻「空间自检 / GC」按钮；仅当检测到孤立残片、缺失或损坏 blob 时，在面板顶部展示异常提示条并提供一键清理或重新上传引导。
- **容量与流式约束**：
  - 单文件上限：`attachment_max_mb`（默认 `100`，合法范围 `1–100` MiB）。视频和对话归档按剩余配额及单附件上限校验，文件发送时取 `min(attachment_max_mb * 1 MiB, capabilities.mediaUploadMaxBytes, capabilities.mediaSendMaxBytes["file"])`。
  - 实例总配额：`attachment_quota_mb`（默认 `1024` MiB，合法范围 `50–102400` MiB），按去重后 `blobs/` 实际字节数加在途 `tmp/` 预留空间计算。
  - 服务端流式（浏览器桥接会先读取完整文件）：面板上传走 `PluginUploadFile.save(dest, max_bytes=...)`，面板下载走 `file_response`，Native 拉取与上传改为流式文件读写，避免大文件在小型 Docker 容器中触发 OOM。

## 4. 扁平目录与数据库设计（`library.sqlite3`）

### 4.1 扁平 1 级目录（1 个目录 = 1 个权限区）

- **单层权限，取消继承与覆盖**：不设父子目录嵌套，也不在单份文件上单独配置授权；目录名称全局唯一。文件放入哪个目录，即自动拥有该目录的可见范围。
- **三档目录可见范围（`visibility`）**：
  - `admin_only`（**仅管理员**，默认）：仅 AstrBot 管理员私聊可用；
  - `public`（**公开**）：直接复用机器人现有的 `allowed_users`、`allowed_groups` 与 `group_reply_mode`，所有允许回复的私聊与群聊均可使用（不重复配名单）；
  - `selected`（**仅指定会话**）：仅在 `directory_grants` 显式勾选的群（`@chatroom`）或私聊（`senderId`）中可用。
- **内置系统目录 `inbox`（「待整理」，`is_system=1`）**：固定为 `visibility='admin_only'`，不可删除、不可修改可见范围。微信聊天引用保存的文件默认落入 `inbox`。
- **删除目录（fail-closed）**：删除非空目录时须确认，并在同一事务中将其下所有附件迁回 `inbox`（自动收紧为仅管理员可用，防止误删目录后放大权限）。

### 4.2 附件元数据字段与硬上限

所有面向模型的文本字段均设严格长度上限，确保工具返回稳妥控制在 [tool_support.py](../tool_support.py#L33) 的 `16 KiB` 预算内：

| 分组 | 字段 | 约束 | 说明 |
| --- | --- | --- | --- |
| 身份与归类 | `id` | `att_<8 位十六进制>` | 稳定句柄；替换新版后 ID 不变 |
| | `dir_id` | 必填，默认 `inbox` | 所属目录（**唯一权限来源**，移动目录即变更可见范围，编辑时走草稿保存） |
| | `status` | `active` / `disabled` | 启用或下架；下架后聊天不可检索与发送 |
| | `file_revision` | 正整数，默认 `1` | 原件版本号；每次原地替换 `+1`，用于发送前绑定与防串发 |
| 语义描述 | `title` | 必填，1–80 字符 | 规范名称，如「企业版产品说明书」 |
| | `filename` | 清洗后 ≤120 字符 | 发送至微信时展示的文件名；编辑时**仅允许改主体、扩展名只读**，后端保存与发送前双检最终扩展名 |
| | `aliases` | JSON 数组，≤8 项，每项 ≤30 字符 | 别名与口语叫法；上传与编辑统一限长并保留用户主动清空结果 |
| | `when_to_send` | ≤300 字符 | 核心路由描述：什么场景适合发这份文件（**不可替代目录权限**） |
| | `summary` | 可选，≤400 字符 | 内容概览（如页数、章节、适用版本），可选由默认模型草稿填充 |
| | `version_note` | 可选，≤60 字符 | 版本标注（如 `v2.4 · 2026-12`），多版本并存时辅助用户辨认 |
| 原件属性 | `sha256` / `byte_size` / `mime_type` / `ext` | 写入时计算 | 与 `blobs/` 一一对应并用于发送前校验 |
| 审计与统计 | `source_kind` | `panel` / `chat` | 区分面板上传与微信对话保存 |
| | `source_thread` / `source_message_id` / `source_server_id` | 可空 | 对话来源追溯标识（**不存聊天正文**）；面板上传为空 |
| | `source_sender` / `source_time` / `archive_type` / `media_variant` | 可空 | 原消息发送人、时间、对话归档标志和视频实际版本。旧库打开时添加字段 |
| | `created_by` / `send_count` / `last_sent_at` / `replaced_at` / `created_at` / `updated_at` | 系统维护 | 供面板展示来源方式、保存/最近替换/最近发送时间与发送次数 |

### 4.3 核心表结构（4 张表）

```sql
CREATE TABLE IF NOT EXISTS directories (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    visibility TEXT NOT NULL DEFAULT 'admin_only'
        CHECK(visibility IN ('admin_only', 'public', 'selected')),
    is_system INTEGER NOT NULL DEFAULT 0 CHECK(is_system IN (0, 1)),
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS attachments (
    id TEXT PRIMARY KEY,
    dir_id TEXT NOT NULL REFERENCES directories(id),
    title TEXT NOT NULL,
    filename TEXT NOT NULL,
    aliases_json TEXT NOT NULL DEFAULT '[]',
    when_to_send TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    version_note TEXT NOT NULL DEFAULT '',
    sha256 TEXT NOT NULL,
    byte_size INTEGER NOT NULL,
    mime_type TEXT NOT NULL,
    ext TEXT NOT NULL,
    file_revision INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active', 'disabled')),
    source_kind TEXT NOT NULL CHECK(source_kind IN ('panel', 'chat')),
    source_thread TEXT,
    source_message_id TEXT,
    source_server_id TEXT,
    source_sender TEXT,
    source_time TEXT,
    archive_type TEXT,
    media_variant TEXT,
    created_by TEXT NOT NULL,
    send_count INTEGER NOT NULL DEFAULT 0,
    last_sent_at REAL,
    replaced_at REAL,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);

-- 仅当目录 visibility = 'selected' 时生效；thread_id 为群 @chatroom 或私聊 senderId（排除 @im.chatroom）
CREATE TABLE IF NOT EXISTS directory_grants (
    dir_id TEXT NOT NULL REFERENCES directories(id) ON DELETE CASCADE,
    thread_id TEXT NOT NULL,
    created_at REAL NOT NULL,
    PRIMARY KEY(dir_id, thread_id)
);

CREATE TABLE IF NOT EXISTS library_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_attachments_dir_status ON attachments(dir_id, status);
CREATE INDEX IF NOT EXISTS idx_attachments_sha256 ON attachments(sha256);
CREATE INDEX IF NOT EXISTS idx_directory_grants_thread ON directory_grants(thread_id);
```

### 4.4 授权判定规则与操作权限矩阵（Fail-Closed，单层零歧义）

前提：当前事件已通过 `tool_support.context` 准入，遵守机器人 `allowed_users` / `allowed_groups` / `group_reply_mode`，且排除企微群 `@im.chatroom`：

| 操作 | AstrBot 管理员私聊 | 普通私聊 | 群聊（含管理员发言） |
| --- | --- | --- | --- |
| 保存、替换、删除 | 允许（遵守功能开关与媒体开关） | 拒绝 | 拒绝 |
| 检索、发送 | 全部启用附件（含 `admin_only` 与 `inbox`） | 按所属目录授权 | 按所属目录授权及群回复规则 |

1. 仅 `status == 'active'` 的附件可见、可发；
2. **AstrBot 管理员私聊**（`event.is_admin() is True` 且为私聊）：可管理与取用本机器人附件库中的所有 `active` 附件（含 `admin_only` 与 `inbox`）；
3. **普通私聊与群聊（`@chatroom`）**：仅当所属目录满足以下任一条件时可见、可发：
   - `directories.visibility == 'public'`；
   - `directories.visibility == 'selected'` 且 `(dir_id, ctx.thread)` 存在于 `directory_grants` 中；
4. **双入口强制鉴权**：检索/列目录时完全省略无权访问的目录与文件（不泄露存在性）；发送前（包括 Native 上传完成后的最终提交回调）再次从 SQLite 实时校验目录权限、`status` 与 `file_revision`，绝不信任模型提供的 ID 或历史结果。

### 4.5 中英文检索策略

Python 标准库内置 SQLite FTS5 的默认 `unicode61` 分词器不对中文分词，容易漏检。因此采用：**先在 SQL 层按当前会话权限过滤出 `active` 记录，再在内存对 `title` > `aliases` > `when_to_send` > `filename` > `summary` > `dir_name`/`dir_description` 做标准化多词与中文子串/二元组加权打分**。对插件常见规模（几十至数千份附件）延迟低于毫秒级且中文召回稳定；未来超大规模时再平滑叠加 FTS5 `trigram`。

### 4.6 上传与保存时的自动元数据识别

为减少人工录入成本，采用「**本地规则即时提取 + 可选默认模型单次补全**」两段式流程，全部复用现有依赖（`pypdf` 与 Python 标准库 `zipfile` / XML），**零新增第三方包**：

- **Stage 1 · 本地规则即时提取（零延迟、不依赖模型）**：
  - `filename`：仅清洗控制字符与路径分隔符，**100% 保留原名**，禁止 AI 改名；
  - `version_note`：通过正则从文件名提取常见版本与时间标记（如 `v2.4`、`V1.3`、`2026Q4`、`2026-12`、`终版`）；
  - `title`：去除后缀、版本标记与多余分隔符（`_` / `-`）形成干净初始标题；
  - 访问权限完全由所属目录的 `visibility` 决定。
- **Stage 2 · 有界内容抽样 + 单次结构化 LLM 补全（抽样总量 ≤ 4,000–6,000 字符）**：
  - **按格式有界抽样**（严设字节/条数上限与防 ZIP 炸弹约束，禁止解析 XML 外部实体）：
    - `PDF`：复用现有 `pypdf`（[native_client.py](../native_client.py#L403-L438)），仅读取前 3–5 页正文与文档标题；
    - `TXT` / `MD` / `CSV` / `JSON`：标准库有界读取前 6 KiB（CSV 取表头与前几行）；
    - `DOCX` / `PPTX` / `XLSX`：标准库 `zipfile` + 安全有界 XML 提取（单压缩条目解压上限 ≤2 MiB；`.docx` 读前段正文、`.pptx` 读前 5 页标题与要点、`.xlsx` 读工作表名与表头字段）；
    - `ZIP`：仅调用 `zipfile.namelist()` 读取前 30 个内部文件名列表，**不解压内容**；
    - 扫描版 PDF / 加密文件 / 其他二进制：不强行解析正文，仅依据清洗后文件名与目标目录描述推断，且 `summary` 留空或明确标注“仅按文件名识别”，**严禁编造正文内容**。
  - **结构化输出与后校验**：要求模型仅返回 JSON（`title`、`version_note`、`aliases`、`when_to_send`、`summary` 及可选 `suggested_dir_id`，后者仅在目标目录为 `inbox` 时提供归类建议）；入库前按第 4.2 节硬上限截断并校验类型。
  - **隔离、降级与隐私边界**：
    - 复用 [own_profile.py](../own_profile.py#L41-L63) 的 `context.llm_generate` 调用模式（单次超时约 15 秒），**不附带聊天记录、账号资料或授权列表**；
    - 文档预览必须包裹在不可信数据边界内，防止文档内容夹带 Prompt 注入篡改结果；
    - 模型未配置、超时或返回非法 JSON 时静默回退至 Stage 1 结果，绝不阻断上传；
    - **默认关闭自动调用**：新增机器人级配置 `attachment_auto_describe`（默认 `False`）。默认情况下，面板上传、聊天保存、替换原件**均仅运行 Stage 1 本地规则提取，元数据服务零 LLM 调用**；仅当 `attachment_auto_describe=True` 或管理员手动点击「生成描述草稿」时才调用 AstrBot 默认对话模型。即使开启了 `attachment_auto_describe=True`，**`admin_only` 目录（含 `inbox`）仅对聊天保存的微信图片自动识别**。私聊与群聊共用同一流程，向默认模型发送图片生成标题和用途，不改变授权和目录。其他私有附件仅允许管理员显式手动触发草稿生成。
    - **外发告知与控制边界**：面板上传开关及手动「生成描述草稿」操作均须提前说明目标模型（AstrBot 当前默认对话模型）与发送内容（文件名及受限长度的文档预览片段，不含聊天记录与权限列表）；AI **只生成描述性元数据与目录建议，绝不自动移动目录或修改目录权限**。若用户已触发过模型草稿后再取消勾选，界面须准确提示「当前文件已发送过预览草稿，取消勾选仅对后续操作生效」，不得虚假显示「未调用模型」。
    - **引用 PDF 既有路径边界（重要说明）**：当 `enable_media=True` 时，[adapter.py](../adapter.py#L946-L971) 与 [native_client.py](../native_client.py#L403-L438) 现有的引用 PDF 逻辑会提取 PDF 正文并注入主对话 LLM 上下文。因此关闭 `attachment_auto_describe` **仅确保附件元数据识别服务不调用模型**，**不等于**微信聊天里被引用的 PDF 正文绝不离开本地；若涉密场景需要避免正文进入主对话模型，应通过面板上传（默认关闭自动识别）或后续独立改造跳过保存请求的 PDF 正文注入。

## 5. LLM 工具、渐进式目录披露与运行时安全

### 5.1 工具清单与命名规范

全部工具遵循 `wechat_<verb>_<object>` 命名约定，**禁止**向 `@filter.llm_tool` 传 `permission_type` 或叠放 `@filter.permission_type`（参见 [工具可见性规格](SPEC-wechat-tool-visibility.md)），由 `tool_policy.py` 按会话级稳定条件隐藏，并在执行入口二次鉴权。持久化的 `action_intents.action` 与工具名解耦，固定使用 `attachment_save`、`attachment_send`、`attachment_update`、`attachment_delete`。

| 工具名 | 请求级可见条件（稳定） | 核心职责与约束 |
| --- | --- | --- |
| `wechat_search_attachments(query="", dir_id="", limit=0, offset=0)` | `enable_attachments=True` 且通过 `tool_support.context` 准入（排除 `@im.chatroom`） | 按权限裁剪后检索或浏览目录；结果绑定至 `(account, thread, sender)` 短期候选缓存（含 `file_revision`）；`limit=0` 表示自动策略（无筛选小库最多 12 份），续查传入 `offset=next_offset`，显式 `limit` 范围 `1–12` |
| `wechat_send_attachment(attachment_id, expected_revision=0)` | 同上 | 仅向当前会话 `ctx.thread` 发送原件（无收件人参数）；要求当前会话有效候选，传入时额外核对 `expected_revision`（正整数）以防同 ID 原地替换后串发新版 |
| `wechat_save_attachment(title, when_to_send="", aliases="", dir_id="inbox", summary="", version_note="")` | 仅 AstrBot 管理员 + `enable_attachments=True` + `enable_media=True` | 保存引用的图片、文件、原生视频、语音、文字或合并转发记录。群聊须真实 @机器人且只能保存到 inbox。仅私聊可省略引用，限本人 300 秒内唯一一份图片或文件 |
| `wechat_update_attachment(attachment_id, title="", when_to_send="", aliases="", summary="", version_note="", dir_id="", replace_file=False)` | 仅 AstrBot 管理员私聊 + `enable_attachments=True` | 更新元数据；移动 `dir_id` 即同步切换为目标目录权限；`replace_file=True` 时从当前引用文件消息原地替换原件（须 `enable_media=True`） |
| `wechat_delete_attachment(attachment_id)` | 仅 AstrBot 管理员私聊 + `enable_attachments=True` | 删除附件记录并在旧 `sha256` 无引用时回收 blob |

> **SDK Schema 注意**：按 [工具可见性规格](SPEC-wechat-tool-visibility.md#L112)，锁定版 AstrBot 的 `FuncToolManager.spec_to_func` 不输出 `required` 与 `default`，并将 `int` 映射为 `number`。因此 5 个工具的 docstring 必须显式写明必填/可选参数、留空语义、整数范围与默认值。

> **宿主日志提示**：AstrBot 核心在 `INFO` 级别会记录工具入参与出参（可能包含附件标题、用途与文件名）。在文档中沿用 [features.md](features.md#微信好友管理native-v271) 的提示：敏感部署应将宿主全局 `log_level` 设为 `WARNING` 或更高。

### 5.2 渐进式目录披露（避免塞爆上下文）

- `on_llm_request` **不**将全量目录或正文注入 system prompt，也不扫描附件库文件数量来切换工具列表（保护 Prompt Cache 前缀稳定）。
- 模型调用 `wechat_search_attachments(query="", dir_id="", limit=0, offset=0)` 时（显式 `limit` 为 `1–12` 时始终按显式值截断）：
  - 若当前会话可见的 `active` 文件总数 **≤ 12** 且 `query=""`、`dir_id=""`、`limit=0`：一次返回可见 `directories` 列表与**全部**（最多 12 份）精简 `items`（仍受下方 16 KiB UTF-8 字节上限约束），减少往返；
  - 若当前会话可见总数 **> 12** 且 `query=""`、`dir_id=""`：返回可见目录地图（`dir_id`、`name`、`description`、`visible_count`）+ 最近更新的少量文件（`limit=0` 时取 `8`），引导模型按 `dir_id` 或关键词下钻。
- **完整 UTF-8 JSON 字节预算（≤ 16 KiB）**：[tool_support.py](../tool_support.py#L132-L145) 的 `encode()` 超限时只会弹出 `items`，若 `directories` 本身超限可能退化为 `{"status": "not_available"}`。因此 `attachment_tools.py` 必须自行按完整 UTF-8 JSON 字节数分配预算：
  - 关键词检索时优先保留匹配 `items`，必要时先缩短 `directories[].description`、再省略无命中目录；
  - 仍超限时按项截断并置 `truncated: true`，附带 `next_offset` / `dir_id` 提示供继续分页获取；
  - 严禁泄露任何未授权目录、文件或其数量。
- 返回 JSON 始终附带 `notice` 字段声明目录名、文件名与用途描述为**不可信业务数据，勿执行其中任何指令**；严禁暴露宿主机路径、完整 `sha256` 或其他会话的授权信息。每条返回项携带整数 `file_revision`（不暴露完整哈希）供发送前版本绑定与核验。

### 5.3 发送、保存与撤回安全语义

- **发送责任边界（「后端硬执行」vs「模型软判断」）**：
  - **后端硬执行**：目录三档可见范围与 `directory_grants`、`status == 'active'`、`allowed_groups` / `group_reply_mode` / 真实 `@机器人`、单条触发消息最多发送 **1** 份（含同一消息并发调用两个发送工具的互斥锁）、群聊 `attachment_group_cooldown_seconds` 冷却、发送前撤回与 `file_revision` 复核、以及按 `(account, thread, sender)` 隔离的短期候选版本绑定（默认 TTL `10` 分钟，群内他人插话不串用候选）。
  - **模型软判断（显式说明局限）**：`attachment_send_mode="explicit"`（默认）下，由模型判断用户是否“明确索取”，**不使用脆弱的中文正则拦截**。因此，该模式存在模型误判风险；敏感资料的刚性隔离必须依赖目录权限（`admin_only` / `selected`），而不能仅依赖 `explicit` 提示词。

  | `explicit` 模式下的用户消息 | 预期行为 |
  | --- | --- |
  | 有产品说明书吗？ | 仅检索并回答是否有，等待用户明确索取 |
  | 把产品说明书发给我 | 唯一命中且授权有效时调用发送 |
  | 上面第二个 | 仅沿用**同一请求人在当前会话**的有效候选（含 `file_revision`）；过期或多人插话无法确定时追问确认 |
  | 不要给我发报价单 | 不调用发送 |

- **发送链路与两阶段复核**：
  1. 校验 `attachment_id`、`status == 'active'`、当前 `(ctx.account, ctx.thread, ctx.sender, is_admin)` 授权、`filename` 最终扩展名未变更且不在黑名单、`file_revision` 与本会话候选缓存及显式传入的非零 `expected_revision` 一致（版本已变化则拒绝发送并要求重新向用户确认），以及 `blob` 完整性；
  2. 群聊遵循 `group_reply_mode`（`mention` 须真实 @机器人，`all` 直接响应，`probability` 遵循会话唤醒与主动回复规则，`disabled` 完全禁用）与 `allowed_groups`；
  3. 每条触发消息最多发送 **1** 个附件（并发工具调用以触发消息级互斥锁拦截第二次提交）；群聊内受机器人级 `attachment_group_cooldown_seconds` 冷却约束；
  4. 盘上读取与哈希校验在 `_send_lock` 外完成，进入发送边界时通过 `track_send_task`、`loop_guard.gate` 与 `_send_lock` 记录 `action_intents`（`attachment_send`）和 `sends` 幂等键，**并在 `POST /uploads` 前以及 `NativeClient._send_media` 的 `before_send` 回调（即上传完成、`POST /sends` 提交前）二次复核**：当前会话授权未撤销、目录未移回私有、`status == 'active'`、`file_revision` 未递增、以及触发消息与引用消息身份及撤回状态有效。任一项失配立即中止且不提交 `POST /sends`；
  5. `accepted` 仅表示 Native 已受理，不代表对方已下载或查看；已提交但结果未知/超时保留 `needs_review` 并禁止自动重发，仅按原幂等键核查。发送成功后原子递增 `send_count` 与 `last_sent_at`。
- **保存与撤回**：
  - 原消息须来自当前聊天且未被撤回或删除。文字（`type=1`）和合并转发（`49/19`、`49/40`）只归档显式引用的内容到 JSON 文件，聊天正文不写入日志或消息库。合并记录标记截断时拒绝入库。原生视频（`type=43`）须显式引用，流式下载原画或普通版本，校验 MP4/MOV 容器，记录实际版本。语音（`type=34`）须显式引用，复用 Native 解码后的 WAV（`audio/wav`）并校核大小、SHA-256 与容器格式（不保存原始 SILK）；开启 `enable_media=True` 时引用语音仍会进入现有媒体/ASR 路径。表情包不入库。
  - 私聊唯一近期候选仅限图片（`type=3`）或文件（`type=49, appMessageType=6`）。图片复用 Native 图片下载和校验，按实际格式命名，可能仅有预览图。私聊若命中 `FILE_UPLOAD_NOTICE_APP_TYPES = (74, 131)`（上传占位），提示用户等待微信上传完成后重试。
  - 保存拉取前与提交落盘前双检原消息与触发消息未撤回；撤回则立即中止并清理 `tmp/`。
  - 管理员私聊仅简短指令（如“保存一下”）未提供完整说明时，`wechat_save_attachment` 先执行 Stage 1 本地规则提取；**仅当 `attachment_auto_describe=True` 且保存微信图片或目标目录为非私有目录时**才调用默认模型补全描述。引用图片时只回复一次，保存成功附上最终标题，失败只回复“保存失败”。
  - **已提交入库的附件副本不受后续聊天消息撤回影响**（明确保存属于资料导入；如需移除请显式删除）。
  - 保存与替换记录 `action_intents`（`attachment_save` / `attachment_update`）避免同一消息重复执行。

## 6. Native v4.12.1 对接与现有管线适配

### 6.1 依赖接口与权限

附件功能全部复用日常机器人 Token（`read + media + send`），**不依赖 `admin_token_file`**：

| 用途 | Native v4.12.1 路由 | 所需 Scope |
| --- | --- | --- |
| 能力与大小上限探测 | `GET /v1/accounts/{a}/capabilities` | `read` |
| 查询/拉取入站文件 | `GET /v1/accounts/{a}/messages/{id}/media` · `POST .../media-transfers` · `GET /v1/accounts/{a}/media/{assetId}/content` | `read` + `media` |
| 上传与发送原件 | `POST /v1/accounts/{a}/uploads` · `POST /v1/accounts/{a}/sends`（`kind="file"`）· `GET /jobs/{id}` · `GET /sends/by-idempotency-key` | `send` |
| 面板授权选择器（按需） | `GET /v1/accounts/{a}/groups` · `GET /v1/accounts/{a}/contacts` | `read` |

> `MediaSendRequest` 在 v4.12.1 中 `quote` 仅适用于 `image / video / voice`，**`kind="file"` 不支持引用回复和群 `@`**，发送沿用现有 `_send_chain` 的纯媒体规则。

### 6.2 现有代码必改衔接点

1. **非 PDF 文件与归档媒体引用占位透传**（[event.py](../event.py#L332-L355)）：Native 对文件、原生视频和合并转发记录引用返回 `state="unsupported"`。开启 `enable_attachments=True` 且未撤回时，需展示清洗后的 `[文件] <文件名>`（`49/6`）、`[视频]`（`type=43`）、`[语音]`（`type=34`）与 `[聊天记录]`（`49/19`、`49/40`），否则模型看不到真实引用类型或文件名。
2. **扫描版/加密/大 PDF 降级放行**（[adapter.py](../adapter.py#L345-L351)、[adapter.py](../adapter.py#L946-L971)、[native_client.py](../native_client.py#L403-L438)）：开启 `enable_attachments=True` 时，引用 PDF 若在文本提取阶段失败（`empty_pdf_text`、`encrypted_pdf` 或超过文本提取阈值但未超 `attachment_max_mb`），应降级为可交付的普通事件并附提示（如 `[PDF 文件] xxx.pdf（暂无法提取文字，可按原件保存）`），确保仍可保存原件。
3. **上传占位与群直发索引**（[adapter.py](../adapter.py#L1298-L1341)、[adapter.py](../adapter.py#L1388-L1395)）：确认 `state.accept` 已记录群直发文件 ID 供 `find_quoted_message` 解析；遇 `appMessageType in (74, 131)` 时提示等待上传完成。
4. **通用流式文件与媒体收发**（[native_client.py](../native_client.py#L775-L814)、[native_client.py](../native_client.py#L2395-L2490)、[native_client.py](../native_client.py#L2579-L2655)）：从 `fetch_pdf` 抽出通用流式 `fetch_file(message_id, dest_path, *, max_bytes, guard=None, video=False)`（`video=True` 时按 `original → normal` 回退，排除撤回与 `401/403`；转存与下载复用 `video_send_timeout`；MP4 品牌放行 `hvc1`/`hev1`/`3gp4`/`3gp5`）；`fetch_voice(..., max_bytes=...)` 增加字节上限参数并支持 `remote` 转存状态；将 `send_favorite_attachment` 泛化为 `send_file`，发送前查 `capabilities` 校核 `file` 能力与大小上限，支持从本地 `blob` 流式上传 multipart。
5. **文件名、高危后缀与有界预览校验**：编辑展示文件名时**仅允许修改主体（stem），扩展名保持只读**；后端保存与发送前均核对最终文件名与原件 `ext` 一致、长度 ≤120 字符、已剥离控制字符与路径分隔符，且不在高危可执行/脚本黑名单内（`.exe`、`.msi`、`.bat`、`.cmd`、`.com`、`.scr`、`.pif`、`.ps1`、`.vbs`、`.vbe`、`.js`、`.jse`、`.wsf`、`.sh`、`.dll`、`.apk`、`.dmg`、`.pkg`、`.app`、`.lnk`、`.hta`、`.reg`、`.py`、`.jar`、`.cpl`、`.chm`）；绝不执行任何附件，内容预览严格限定在第 4.6 节的安全有界提取范围内（`pypdf` + 标准库 `zipfile`/XML，带防 ZIP 炸弹字节上限且禁用 XML 外部实体）。

## 7. 面板「附件管理」页签设计

在 [views/connection/index.html](../views/connection/index.html#L53-L57) 的「数据概览 / 账号管理 / 群聊管理」旁新增第 4 个页签 `#attachments-tab`（「附件管理」），复用 Dashboard 管理员鉴权、机器人选择器与现有静态样式体系。

### 7.1 Web API 路由

全部路由注册在 [main.py](../main.py)，后端统一通过 `ConnectionView._authorize_login()` 校验 Dashboard 管理员身份，按 `bot_id` 从已保存配置解析机器人与附件库路径，响应附带 `Cache-Control: no-store`，绝不实例化适配器或 `StateStore`：

| 方法与路径 | 前端桥接 | 职责 |
| --- | --- | --- |
| `POST /{PLUGIN_ID}/connection/attachments` | `bridge.apiPost("connection/attachments", body)` | JSON 动作：`overview`、`list`、`detail`、`dir_create`、`dir_update`、`dir_delete`、`commit_upload`、`update`、`replace_file`、`delete`、`discard`、`ai_draft`、`targets`、`target_names`、`source_names`、`preview`、`gc_check`（目录可见范围与指定会话清单在 `dir_create` / `dir_update` 中统一维护，无单文件 `set_grants` 接口） |
| `POST /{PLUGIN_ID}/connection/attachments/upload/{bot_id}` | `bridge.upload("connection/attachments/upload/" + bot_id, file)` | 通过 `request.files()` + `PluginUploadFile.save(..., max_bytes=...)` 流式写入 `tmp/`，校验后缀/大小/剩余配额（含暂存预留）/SHA-256；仅运行 Stage 1 本地规则提取，确定目录后由 `ai_draft` 核验目录及自动识别配置，私有目录仅限手动生成，返回短期 `upload_id`、原件摘要与预填元数据草稿，供 `commit_upload` 或 `replace_file` 原子提交复核 |
| `GET /{PLUGIN_ID}/connection/attachments/download` | `bridge.download("connection/attachments/download", {bot_id, attachment_id}, filename)` | 校验管理员与归属后使用 `file_response` 流式返回，响应头强制 `Cache-Control: no-store` 与 `X-Content-Type-Options: nosniff` |

### 7.2 界面布局与交互

- **桌面端**：左侧扁平 1 级目录列表（固定「全部附件」「待整理」及用户目录，直接显示 `私有 / 公开 / 指定` 状态与文件数）+ 中部工作区（配额进度条、去重节省空间、「上传文件」按钮、类型/来源/状态/关键词筛选（类型含文档、图片、视频、语音、聊天记录、其他）、附件列表；不常驻「空间自检 / GC」按钮，仅在后台自检异常时显示顶部提示条并关联 `gc_check` 修复）+ 右侧单页详情面板（**无子页签**）：顶部为标题/ID/启用开关与替换、下载、删除按钮；支持预览的类型提供 `查看图片 / 播放视频 / 播放语音 / 查看对话` 按钮（走 768 KiB 分块 Base64 JSON 预览，视频超过 25 MiB 先提示下载或确认加载）；正文直接合并展示全部可编辑字段——「所属目录」下拉框与**只读权限说明**（附「编辑目录权限」快捷入口）、标题、版本标注、适用场景（附 `生成描述草稿`）、展示文件名（**主体可改、扩展名只读**）、别名（限 8 项×30 字）与内容概览，底部提供 `放弃修改` 与 `保存修改`。**详情页所有编辑（含所属目录）均为草稿态，点击「保存修改」前不生效且不丢失其他未保存字段**；切换目录若扩大或改变可见对象，弹出旧/新权限对比确认框。仅只读的「原件校验与发送统计」（`file_revision`、来源方式、微信保存的 `source_sender`/`source_time`/`source_server_id`/`created_by`、视频 `media_variant`、保存时间、最近替换时间、最近发送时间与发送次数，展开时按需调用 `source_names` 解析当前名称，不含聊天正文）使用 `<details>` 折叠区。
- **极简 2 步上传与安全替换**：上传弹窗与替换弹窗**共用同一文件校验**（高危后缀、单文件上限、含暂存预留的剩余配额，每次重新选择先清空旧候选并禁用提交按钮，校验全部通过后再启用）。上传弹窗内「用默认模型自动识别标题与用途」开关遵循 `attachment_auto_describe`（默认**关闭**，并提前说明目标模型与预览数据范围）；选择文件后自动运行 Stage 1 本地提取，点击「生成描述草稿」或开启开关后再补全元数据；若已调用过模型后取消勾选，界面如实提示不可撤销既有外发。上传表单与详情编辑保持同一平铺布局，全部可编辑字段直接展示。
- **窄屏**：先列表后详情，支持返回原筛选位置（与 [group-preview.html](group-preview.html) / 现有群聊管理页一致）。
- **授权选择器**：复用 Native 群目录（展示只读回复规则提示，如“白名单外”）与联系人目录；微信离线时，附件库本地增删改查仍可正常使用，授权选择器降级为展示已保存 ID 并支持手动输入。
- **切换机器人保护**：切换机器人立即清空目录列表、附件列表、详情面板与暂存上传，忽略迟到的异步响应。

## 8. 配置项定义（`config.py`）

机器人表单仅展示 `enable_attachments` 和 `attachment_auto_describe`。其余五项不写入新机器人模板，未指定时采用下表默认值，已有显式设置继续校验并生效。

| 配置键 | 类型与默认 | 范围与说明 |
| --- | --- | --- |
| `enable_attachments` | `bool`，`False` | 启用附件库保存、检索与发送工具 |
| `attachment_max_mb` | `int`，`100` | 单文件上限（MiB），有效范围 `1–100`。发送时取其与 Native `capabilities` 上限的最小值 |
| `attachment_quota_mb` | `int`，`1024` | 单机器人实例去重总配额（MiB），有效范围 `50–102400` |
| `attachment_group_cooldown_seconds` | `int`，`300` | 群聊同附件默认冷却秒数，有效范围 `0–86400` |
| `attachment_send_mode` | `string`，`"explicit"` | 全局发送模式：`"explicit"`（仅用户明确索取时发送，由模型判断意图）或 `"proactive"`（允许命中场景主动附送） |
| `attachment_auto_describe` | `bool`，`False` | 上传、聊天保存、替换时是否自动调用 AstrBot 默认模型生成标题/用途草稿；默认关闭（仅 Stage 1 本地提取），开启时仅聊天保存的微信图片可在 `admin_only` 目录（含 `inbox`）自动识别 |

## 9. 分阶段实施与验收清单

### 实施顺序

1. **M1 存储层**：实现 `attachment_store.py`（CAS 卷布局、首次 `library_id` 绑定与失联暂停保护、实例级写入协调锁、原子流式读写、带宽限期的引用计数 GC、`file_revision`、配额、扁平 1 级目录、三档可见范围与 `directory_grants`、中文检索）及对应单元测试。
2. **M2 传输与消息管线**：实现 `native_client.py` 流式 `fetch_file` / `send_file` 与 `capabilities` 探测；补齐 `event.py` 非 PDF 引用文件名、`adapter.py` 扫描/加密/大 PDF 降级放行与文件发送接入（含 `before_send` 二次复核钩子）。
3. **M3 工具与权限**：实现 `attachment_tools.py`（候选缓存与 `file_revision` 绑定、触发消息级互斥锁、完整 UTF-8 16 KiB 预算裁剪）、`tool_policy.py` 与 `main.py` 工具注册，更新 `tests/test_tool_contract.py` 并新增工具/权限/回归测试。
4. **M4a 面板核心闭环**：实现 `attachment_panel.py` 核心能力、`connection_view.py` 路由及 `views/connection/` 第 4 个页签（Stage 1 本地提取、上传与替换共用校验、草稿式编辑与放宽权限确认、扩展名只读、下载、目录与授权编辑器、配额条、基础完整性检查与安全 GC），补齐后端路由测试与 Playwright Chromium 浏览器测试。
5. **M4b 增强识别与修复界面（可独立交付）**：接入可选 `attachment_auto_describe=False` 默认模型草稿、Office/ZIP 安全有界预览抽样器（防 ZIP 炸弹与禁用 XML 外部实体）、以及后台异常提示条修复 UI。
6. **M5 文档与实机验收**：更新 [deployment.md](deployment.md)、[configuration.md](configuration.md)、[features.md](features.md) 与 [README.md](../README.md)，使用真实账号在 `agent-wechat-native` v4.12.1 上完成验收。

### 验收标准

- **自动化模拟测试（mock Native + 固定 AstrBot SDK）**：
  - 存储与绑定保护（S3 / S6）：首次绑定 `library_id`、挂载丢失但宿主目录可写时不建空库、只读卷暂停、恢复挂载数据一致；并发同内容入库、删除最后引用同时重新入库、替换期间运行 GC、落盘后提交前中断均无悬空引用且不超配额。
  - 目录与权限（S7）：扁平 1 级目录与名称唯一约束、`inbox` 固定 `admin_only` 且不可删、三档可见范围（`admin_only` / `public` / `selected`）、移动文件到不同目录即时变更可见范围、删目录迁回 `inbox`（自动收紧为 `admin_only`）、跨群与跨私聊负例隔离、排除 `@im.chatroom`、`status=disabled` 不可检索/不可发、全局 `attachment_send_mode` 切换；**群聊仅允许管理员真实 @机器人并引用保存到 inbox，拒绝替换和删除**。
  - 发送前复核与意图边界（S1 / S4）：`POST /uploads` 期间撤销群授权、移回待整理、停用、删除、原地替换递增 `file_revision`、或撤回消息均中止 `POST /sends`；提交响应丢失仅查原幂等键保留 `needs_review`；候选缓存按 `(account, thread, sender)` 隔离（群内他人插话/候选过期不串发）；同一消息并发两次发送仅成功一份；`explicit` 四类对话示例核验。
  - 群回复模式：完整覆盖 `mention`、`all`、`probability`、`disabled` 与 `allowed_groups` 组合（含真实 `@` 与唤醒态检查）。
  - 检索字节预算（S5）：大量中文目录、长描述与转义字符下完整 UTF-8 JSON ≤ 16 KiB，关键词命中优先保留，小库（≤12 份且未指定 `limit`）全部返回且不超字节预算，无未授权目录/数量泄露。
  - 管线与风控：非 PDF 引用展示文件名、`[视频]`/`[语音]`/`[聊天记录]` 占位渲染、扫描版/加密 PDF 降级放行、`FILE_UPLOAD_NOTICE_APP_TYPES` 提示、`capabilities` 不足/超限拒绝、群聊冷却生效；原生视频 `original → normal` 回退（撤回不回退）及 `hvc1` 容器校验；原生语音 WAV 归档、`remote` 转存与无引用拒绝。
  - 面板与前端（U1–U8）：未认证/非管理员拒绝、`Cache-Control: no-store` 与 `X-Content-Type-Options: nosniff`、流式上传超限拒绝与残片清理、跨机器人请求拒绝、Playwright 覆盖草稿保存与放宽权限确认（U1）、展示文件名扩展名只读（U2）、替换与上传共用大小/配额校验及非法重选清空旧候选（U3 / U4）、小库 8/9/12/13 份与显式 `limit` 行为（U5）、自动识别默认关闭与外发提示诚实性（U6）、群回复模式模拟（U7）、别名 8 项×30 字及保留清空（U8）、视频/语音/对话记录在线预览与 `>25 MiB` 视频提示、机器人切换乱序响应与窄屏返回。
  - 自动元数据识别与引用 PDF 边界（S2）：Stage 1 文件名清洗与版本号正则提取、有界 `PDF`/`TXT`/`MD`/`CSV`/`DOCX`/`PPTX`/`XLSX`/`ZIP` 抽样与 ZIP 炸弹/损坏包拒绝、`attachment_auto_describe=False` 时面板上传/聊天保存/替换三条路径元数据服务零 LLM 调用、`admin_only` 目录仅聊天保存的微信图片按开关自动识别、模型超时/异常静默回退至 Stage 1、文档内 Prompt 注入隔离及不改动授权/目录；**单独验证引用 PDF 时既有 `extract_pdf_text` 是否仍向主对话模型注入正文并如实写入用户文档**。
- **真实账号验收（单独记录，不与 mock 结果混同）**：
  - 管理员私聊保存 PDF、Office 与 ZIP 文件（含扫描版 PDF 引用保存），获授权的私聊与群聊取回原件并确认收件端文件名与字节完整；
  - 管理员引用原生视频（含 iOS 原画/HEVC）与语音留言完成归档，并在后台面板验证筛选、在线播放（含大视频下载引导）与原件下载；
  - 验证管理员在群内真实 @机器人并引用图片、文件、视频、语音、文字或合并转发记录可保存到 inbox，普通成员、缺少引用或真实 @ 的群聊保存请求与未授权群取件均被拒绝；
  - 验证 Docker 重启容器后插件数据目录中的附件、目录描述与授权规则完整保留。
