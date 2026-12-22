"""Robot configuration. No secrets are included in repr or persisted state."""

from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

# AstrBot 插件标识，用于定位插件数据目录和注册面板路由。
PLUGIN_ID: str = "astrbot_plugin_wechat_native"
# AstrBot 平台适配器类型标识，对应机器人配置中的 type。
ADAPTER_ID: str = "wechat_native"

# 单张图片的大小上限（字节）。
MAX_IMAGE_BYTES: int = 10 * 1024 * 1024
# 单个视频的默认大小上限（MiB），可通过 video_max_mb 调整。
DEFAULT_VIDEO_MAX_MB: int = 25
# 远程视频下载以及视频、附件上传的单次超时（秒）。
VIDEO_TRANSFER_TIMEOUT: int = 60
# 等待 Native 视频发送结果的超时（秒）。
VIDEO_SEND_TIMEOUT: int = 360
# Native 制作表情时允许的最长边（像素）。
STICKER_MAX_EDGE: int = 1024

# 单条语音的大小上限（字节），保留 17 字节余量。
MAX_VOICE_BYTES: int = 25 * 1024 * 1024 - 17
# 发送 WAV 语音时允许的最长时长（秒）。
MAX_VOICE_SECONDS: int = 300
# 等待 Native 语音发送结果的超时（秒）。
VOICE_SEND_TIMEOUT: int = 25 * 60

# 可提取正文的 PDF 文件大小上限（字节），独立于附件库的原件上限。
MAX_PDF_BYTES: int = 20 * 1024 * 1024
# 从 PDF 首页开始提取正文时最多读取的页数。
MAX_PDF_PAGES: int = 50
# PDF 正文提取结果的字符数上限。
MAX_PDF_TEXT_CHARS: int = 32000
# 获取 Native 媒体内容的默认超时（秒）。
MEDIA_DOWNLOAD_TIMEOUT: int = 60
# 每个机器人同时处理的媒体任务数上限。
MAX_CONCURRENT_MEDIA_TASKS: int = 3

# 图片消息未附提问时使用的默认提示词。
DEFAULT_IMAGE_PROMPT: str = "请描述这张图片的内容。"
# PDF 消息未附提问时使用的默认提示词。
DEFAULT_PDF_PROMPT: str = "请阅读并总结这份 PDF 文件的主要内容。"

# 群内同一发送者可请求读取最近图片的时间窗口（秒）。
RECENT_GROUP_IMAGE_SECONDS: int = 120
# 每个机器人缓存的最近群图片记录数上限，按群和发送者区分。
MAX_RECENT_GROUP_IMAGES: int = 256
# 群内同一发送者可请求读取最近 PDF 的时间窗口（秒）。
RECENT_GROUP_PDF_SECONDS: int = 120
# 每个机器人缓存的最近群 PDF 记录数上限，按群和发送者区分。
MAX_RECENT_GROUP_PDFS: int = 256
# 群内同一发送者可请求读取最近语音的时间窗口（秒）。
RECENT_GROUP_VOICE_SECONDS: int = 120
# 每个机器人缓存的最近群语音记录数上限，按群和发送者区分。
MAX_RECENT_GROUP_VOICES: int = 256

# 附件库总开关，控制聊天工具和面板操作。
DEFAULT_ENABLE_ATTACHMENTS: bool = False
# 是否自动将非私有附件的文件名和内容片段交给默认模型生成描述。
DEFAULT_ATTACHMENT_AUTO_DESCRIBE: bool = False
# 留空时新库使用插件数据目录，已有库沿用绑定路径。
DEFAULT_ATTACHMENTS_DIR: str = ""
# 单文件上限（MiB，1–100），聊天收发还受 Native 上限约束。
DEFAULT_ATTACHMENT_MAX_MB: int = 100
# 每个机器人总配额（MiB，50–102400），含去重原件和暂存预留。
DEFAULT_ATTACHMENT_QUOTA_MB: int = 1024
# 同群同附件发送冷却时间（秒，0–86400），0 表示不限制。
DEFAULT_ATTACHMENT_GROUP_COOLDOWN_SECONDS: int = 300
# explicit 仅在用户明确索取时发送，proactive 允许主动附送。
DEFAULT_ATTACHMENT_SEND_MODE: str = "explicit"

DEFAULT_LOOP_GUARD_WINDOW_SECONDS: int = 60
DEFAULT_LOOP_GUARD_HARD_LIMIT: int = 8
DEFAULT_LOOP_GUARD_COOLDOWN_SECONDS: int = 600

# 新建机器人时 AstrBot 使用的配置模板，仅列出需要在表单展示的参数。
DEFAULT_CONFIG: dict[str, object] = {
    "id": "wechat_native",
    "type": ADAPTER_ID,
    "enable": False,
    "server_url": "",
    "account_id": "",
    "token": "",
    "token_file": "/run/secrets/wechat-api-token",
    "enable_private_reply": True,
    "enable_attachments": DEFAULT_ENABLE_ATTACHMENTS,
    "attachment_auto_describe": DEFAULT_ATTACHMENT_AUTO_DESCRIBE,
    "enable_media": True,
    "receive_albums": True,
    "send_albums": True,
    "image_quality_original": False,
    "video_max_mb": DEFAULT_VIDEO_MAX_MB,
    "send_gif_as_sticker": True,
    "gif_sticker_compression": "auto",
    "enable_stickers": False,
    "allowed_users": [],
    "profile_management_mode": "disabled",
    "loop_guard_window_seconds": DEFAULT_LOOP_GUARD_WINDOW_SECONDS,
    "loop_guard_hard_limit": DEFAULT_LOOP_GUARD_HARD_LIMIT,
    "loop_guard_cooldown_seconds": DEFAULT_LOOP_GUARD_COOLDOWN_SECONDS,
    "group_reply_mode": "mention",
    "group_reply_style": "mention",
    "enable_group_red_packet_reply": False,
    "allowed_groups": [],
    "unique_session": True,
    "enable_group_summary": False,
    "enable_history_tools": False,
    "enable_wechat_actions": False,
    "moments_cron_job_ids": [],
    "enable_friend_requests": False,
    "enable_contact_cards": True,
    "enable_music_cards": False,
    "contact_card_context_ttl_seconds": 300,
    "wechat_action_admins": [],
    "admin_token_file": "/run/secrets/wechat-admin-token",
    "summary_max_messages": 200,
    "summary_window_minutes": 60,
}

# 机器人配置表单的字段类型、说明、选项和提示。
CONFIG_METADATA: dict[str, dict[str, object]] = {
    "enable_music_cards": {
        "type": "bool",
        "description": "启用微信音乐卡片发送",
        "hint": (
            "可直接分享歌曲页链接。按歌名点歌需要配合支持 Music 组件的第三方音乐插件。"
            "推荐 Native v4.7.1，最低 v4.2.0。"
        ),
    },
    "enable_contact_cards": {
        "type": "bool",
        "description": "启用微信名片工具",
        "hint": "Native v3.9.0 起可用。接收名片不会触发回复。",
    },
    "contact_card_context_ttl_seconds": {
        "type": "int",
        "description": "近期名片定位时限（秒）",
        "hint": "1–300 秒，只定位同一会话中由当前请求者发送的唯一近期名片。",
    },
    "enable_friend_requests": {
        "type": "bool",
        "description": "启用微信好友管理、联系人标签与好友申请通知",
        "hint": "好友管理需要 Native v2.7.1，标签需要 v4.1.0。写操作需要管理 Token。",
    },
    "enable_stickers": {
        "type": "bool",
        "description": "启用原生表情读取、查找与发送",
        "hint": (
            "先在微信添加表情包，管理员私聊 /表情包同步，自动同步并下载所有已添加包；"
            "视觉识别使用媒体开关。"
        ),
    },
    "enable_wechat_actions": {
        "type": "bool",
        "description": "启用群管理、消息撤回与收藏笔记",
        "hint": (
            "群管理需要管理 Token。修改群名、群备注、通讯录状态、群公告和撤回需要管理员白名单；"
            "Native v4.1.0 起还可用 /群邀请二维码 获取当前群二维码。"
            "Native v4.5.0 起，AstrBot 管理员可在私聊保存和取回收藏笔记。"
        ),
    },
    "moments_cron_job_ids": {
        "type": "list",
        "description": "允许公开发布朋友圈的定时任务 ID",
        "hint": "填写 AstrBot 未来任务 ID，投递地须为此机器人的管理员私聊。空列表关闭定时发布。",
    },
    "wechat_action_admins": {
        "type": "list",
        "description": "群管理与撤回管理员 senderId 白名单",
        "hint": (
            "填写管理员真实 senderId，例如 wxid_admin，不是昵称或 Native Account ID；"
            "空列表不授权受限群管理或撤回。机器人自己的群昵称可由允许交互的群成员修改。"
        ),
    },
    "admin_token_file": {
        "type": "string",
        "description": "扫码登录、群管理、好友管理与收藏笔记 admin Token 文件路径",
        "hint": (
            "默认 /run/secrets/wechat-admin-token；"
            "将宿主机 admin-token 文件只读挂载到此容器内路径，"
            "文件内容须为 Native 签发、具有目标账号 admin 权限的独立 Token。"
            "此处填写文件路径而非 Token 文本。"
        ),
    },
    "enable_history_tools": {
        "type": "bool",
        "description": "启用当前聊天历史与群资料工具",
        "hint": (
            "允许 AI 搜索和读取当前私聊或群聊中 Native 已保存的本地消息，并查询当前群资料与成员；"
            "不跨聊天查询，本地历史可能不完整。群资料和成员查询仅限群聊。"
        ),
    },
    "logo_token": {"type": "string", "invisible": True},
    "server_url": {
        "type": "string",
        "description": "Native 服务地址",
        "hint": "例如 http://native-host:6174，可带 /v1；必须从 AstrBot 容器可达",
    },
    "account_id": {
        "type": "string",
        "description": "Native Account ID",
        "hint": "GET /v1/accounts 返回的 id，不是微信号",
    },
    "token": {
        "type": "string",
        "description": "Native Token",
        "secret": True,
        "hint": "建议留空并使用 token_file；此处填写会存入 AstrBot 配置",
    },
    "token_file": {
        "type": "string",
        "description": "Token 只读文件路径（优先）",
        "hint": (
            "默认 /run/secrets/wechat-api-token，优先于 token；须为 AstrBot 容器内可读文件路径。"
            "不用文件时先清空此项，再填写 token；不要填写未挂载的宿主机路径。"
        ),
    },
    "enable_private_reply": {
        "type": "bool",
        "description": "启用私聊回复",
        "hint": "默认开启。设置白名单后仅回复名单内用户。关闭后忽略私聊消息，不影响群聊回复。",
    },
    "receive_albums": {
        "type": "bool",
        "description": "合并接收图片",
        "hint": "将微信相册或私聊中连续收到的图片合并为一条消息处理。",
    },
    "send_albums": {
        "type": "bool",
        "description": "批量发送图片和视频",
        "hint": (
            "Native 4.8+ 支持批量发送同一条消息中连续的图片和视频。版本过旧或无法识别时逐项发送。"
        ),
    },
    "enable_attachments": {
        "type": "bool",
        "description": "启用微信附件库",
        "hint": "在面板管理文件和授权。默认仅在用户索取时发送。",
    },
    "attachment_auto_describe": {
        "type": "bool",
        "description": "自动生成附件标题和用途",
        "hint": (
            "开启后，私聊和群聊保存的图片（含待整理）会发送给 AstrBot 默认对话模型识别。"
            "其他附件仅在非私有目录发送文件名和部分内容。"
        ),
    },
    "enable_media": {
        "type": "bool",
        "description": "启用图片、PDF 与语音识别",
        "hint": (
            "支持私聊图片、PDF 与语音，语音使用 AstrBot 配置的 ASR；"
            "群聊可引用媒体并 @机器人提问；或发送后在2分钟内 @机器人，"
            "使用读取附件、读取图片、读取语音、读取文档（PDF）指令。"
            "开启后也会尝试读取链接卡片的封面。"
        ),
    },
    # 非 JPEG 源会按全分辨率重新编码成 JPEG，所以动图只剩一帧；JPEG 源原样发送，
    # 其中的拍摄参数等元数据也随之保留。两点都写在这里，不写进表单说明：
    # 对开关本身的描述只会误导，副作用不是用户的选择项。
    "image_quality_original": {
        "type": "bool",
        "description": "图片以原图画质发送",
        "hint": (
            "关闭时按标准画质发送，微信端会压缩图片。开启后 JPEG 原样发送，"
            "PNG、GIF、WebP 转为全分辨率 JPEG。"
        ),
    },
    "video_max_mb": {
        "type": "int",
        "description": "视频发送大小上限（MB）",
        "hint": (
            "单个视频源文件的上限，默认 25。1 MB = 1024 × 1024 字节。"
            "实际还受 Native 上传和发送上限限制。"
        ),
    },
    "send_gif_as_sticker": {
        "type": "bool",
        "description": "GIF 以微信表情发送",
        "hint": (
            "微信按普通图片收下的 GIF 会变成静态图。开启后 GIF 改为表情发送，"
            "保留动画；超出表情通道限制时按下面的压缩方式处理，"
            "压缩后仍不满足则回退为普通图片。关闭后 GIF 仍按图片发送。"
        ),
    },
    "gif_sticker_compression": {
        "type": "string",
        "description": "GIF 表情压缩方式",
        "options": ["none", "auto", "conservative"],
        "labels": ["不压缩", "自动", "保守"],
        "hint": (
            "表情通道只接受 1 MiB、200 帧、10 秒、最长边 1024 以内的 GIF。"
            "自动：按源图的尺寸、帧数和时长直接选定一档，缩小画面、抽帧、减少颜色，"
            "超过 10 秒的会略微加快；"
            "保守：不抽帧、不改节奏，只缩小画面和减少颜色，更完整但可能仍然超限；"
            "不压缩：原样提交，只有本来就满足限制的 GIF 能变成表情。"
            "压缩过的 GIF 透明背景会合成白底。"
        ),
    },
    "allowed_users": {
        "type": "list",
        "description": "私聊用户白名单",
        "hint": "使用 senderId；空列表允许所有私聊用户",
    },
    "profile_management_mode": {
        "type": "string",
        "description": "管理员私聊管理微信资料",
        "options": ["disabled", "read", "edit"],
        "labels": ["关闭", "仅查看", "查看和修改"],
        "hint": "仅适用于管理员私聊。修改需配置 Admin Token，不影响 Dashboard 管理。",
    },
    "loop_guard_window_seconds": {
        "type": "int",
        "description": "循环熔断统计窗口（秒）",
        "hint": "10～3600，默认 60。按触发轮次去重，从首段发送起算，后续分段不续期。",
    },
    "loop_guard_hard_limit": {
        "type": "int",
        "description": "窗口内熔断阈值（轮）",
        "hint": (
            "2～100，默认 8。同一入站消息的分段回复只计一轮，无来源的发送逐条计数。"
            "达到阈值后静默，连续 3 轮重复对话也会触发熔断。"
        ),
    },
    "loop_guard_cooldown_seconds": {
        "type": "int",
        "description": "循环熔断冷却时间（秒）",
        "hint": "30～86400，默认 600。触发熔断后，仅当前账号的该聊天暂停回复。",
    },
    "group_reply_mode": {
        "type": "string",
        "description": "群聊触发模式",
        "options": ["mention", "all", "probability", "disabled"],
        "labels": ["仅 @", "全部回复", "由 AstrBot 判断是否回复", "关闭"],
        "hint": (
            "「仅 @」要求真正 @ 机器人，或未 @ 他人时直接引用机器人消息。"
            "「全部回复」会交付支持的群消息并唤醒。"
            "「由 AstrBot 判断是否回复」会交付支持的文本与媒体，"
            "真实 @ 或未 @ 他人时直接引用机器人消息可唤醒，"
            "其余消息按该群会话生效的 AstrBot 唤醒词和主动回复设置处理。"
            "「关闭」停用群聊。"
        ),
    },
    "group_reply_style": {
        "type": "string",
        "description": "群聊回复方式",
        "options": ["mention", "quote", "plain"],
        "labels": ["@触发者", "引用触发消息", "直接发送"],
        "hint": (
            "首段回复自动 @或引用，也可直接发送；纯图片/语音直接发送。"
            "插件显式添加的 @和引用仍保留。"
        ),
    },
    "enable_group_red_packet_reply": {
        "type": "bool",
        "description": "群红包自动暖场",
        "hint": "在允许回复的群中，收到真实微信红包时主动回一句，同群 30 秒最多一次。",
    },
    "allowed_groups": {
        "type": "list",
        "description": "群白名单",
        "hint": "使用 threadId（通常以 @chatroom 结尾）；空列表允许所有群",
    },
    "unique_session": {
        "type": "bool",
        "description": "群内成员独立会话",
        "hint": "关闭后同一个群共享会话；不同账号/聊天始终隔离",
    },
    "enable_group_summary": {
        "type": "bool",
        "description": "启用群聊摘要",
        "hint": "内存缓存允许群的实时文本；群内真正 @机器人发送“总结群聊”，重启清空",
    },
    "summary_max_messages": {
        "type": "int",
        "description": "每群摘要缓存条数",
        "hint": "1–500，默认 200；所有群合计最多 2000 条",
    },
    "summary_window_minutes": {
        "type": "int",
        "description": "摘要消息时间范围（分钟）",
        "hint": "1–1440，默认 60；只包含开启功能后收到的实时文本",
    },
}


def _guard_int(value: object, default: int, low: int, high: int) -> int:
    if isinstance(value, str):
        try:
            value = int(value)
        except ValueError:
            return default
    return min(high, max(low, value)) if type(value) is int else default


@dataclass(frozen=True)
class NativeConfig:
    api_url: str
    account_id: str
    token: str = field(repr=False)
    token_file: str = field(repr=False)
    enable_private_reply: bool = True
    enable_attachments: bool = DEFAULT_ENABLE_ATTACHMENTS
    attachments_dir: str = DEFAULT_ATTACHMENTS_DIR
    attachment_max_mb: int = DEFAULT_ATTACHMENT_MAX_MB
    attachment_quota_mb: int = DEFAULT_ATTACHMENT_QUOTA_MB
    attachment_group_cooldown_seconds: int = DEFAULT_ATTACHMENT_GROUP_COOLDOWN_SECONDS
    attachment_send_mode: str = DEFAULT_ATTACHMENT_SEND_MODE
    attachment_auto_describe: bool = DEFAULT_ATTACHMENT_AUTO_DESCRIBE
    enable_media: bool = True
    receive_albums: bool = True
    send_albums: bool = True
    image_quality_original: bool = False
    send_gif_as_sticker: bool = True
    gif_sticker_compression: str = "auto"
    enable_stickers: bool = False
    allowed_users: frozenset[str] = frozenset()
    profile_management_mode: str = "disabled"
    group_reply_mode: str = "mention"
    group_reply_style: str = "mention"
    enable_group_red_packet_reply: bool = False
    allowed_groups: frozenset[str] = frozenset()
    unique_session: bool = True
    enable_group_summary: bool = False
    enable_history_tools: bool = False
    enable_wechat_actions: bool = False
    moments_cron_job_ids: frozenset[str] = frozenset()
    enable_friend_requests: bool = False
    enable_contact_cards: bool = True
    enable_music_cards: bool = False
    contact_card_context_ttl_seconds: int = 300
    wechat_action_admins: frozenset[str] = frozenset()
    admin_token_file: str = field(default="", repr=False)
    summary_max_messages: int = 200
    summary_window_minutes: int = 60
    video_max_mb: int = DEFAULT_VIDEO_MAX_MB
    loop_guard_window_seconds: int = DEFAULT_LOOP_GUARD_WINDOW_SECONDS
    loop_guard_hard_limit: int = DEFAULT_LOOP_GUARD_HARD_LIMIT
    loop_guard_cooldown_seconds: int = DEFAULT_LOOP_GUARD_COOLDOWN_SECONDS

    @classmethod
    def from_dict(cls, data: dict) -> "NativeConfig":
        url = str(data.get("server_url", "")).strip().rstrip("/")
        parsed = urlsplit(url)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("server_url 必须是无认证信息、查询参数或片段的 HTTP(S) 地址")
        try:
            parsed.port
        except ValueError:
            raise ValueError("server_url 端口无效") from None
        account = data.get("account_id", "")
        if not isinstance(account, str) or not account.strip():
            raise ValueError("account_id 必填")
        profile_mode = data.get("profile_management_mode", "disabled")
        if profile_mode not in ("disabled", "read", "edit"):
            raise ValueError("profile_management_mode 必须为 disabled/read/edit")
        mode = data.get("group_reply_mode", "mention")
        if mode not in {"mention", "all", "probability", "disabled"}:
            raise ValueError("group_reply_mode 必须为 mention/all/probability/disabled")
        style = data.get("group_reply_style", "mention")
        if not isinstance(style, str) or style not in {"mention", "quote", "plain"}:
            raise ValueError("group_reply_style 必须为 mention/quote/plain")
        compression = data.get("gif_sticker_compression", "auto")
        if not isinstance(compression, str) or compression not in {"none", "auto", "conservative"}:
            raise ValueError("gif_sticker_compression 必须为 none/auto/conservative")
        video_max_mb = data.get("video_max_mb", DEFAULT_VIDEO_MAX_MB)
        if type(video_max_mb) is not int or video_max_mb < 1:
            raise ValueError("video_max_mb 必须是正整数")
        for key in (
            "enable_private_reply",
            "enable_attachments",
            "attachment_auto_describe",
            "enable_media",
            "receive_albums",
            "send_albums",
            "image_quality_original",
            "send_gif_as_sticker",
            "enable_stickers",
            "enable_group_red_packet_reply",
            "unique_session",
            "enable_group_summary",
            "enable_history_tools",
            "enable_wechat_actions",
            "enable_friend_requests",
            "enable_contact_cards",
            "enable_music_cards",
        ):
            if key in data and not isinstance(data[key], bool):
                raise ValueError(f"{key} 必须是布尔值")
        for key, maximum, default in (
            ("summary_max_messages", 500, 200),
            ("summary_window_minutes", 1440, 60),
            ("contact_card_context_ttl_seconds", 300, 300),
        ):
            value = data.get(key, default)
            if type(value) is not int or not 1 <= value <= maximum:
                raise ValueError(f"{key} 必须是 1–{maximum} 的整数")
        if data.get("attachment_send_mode", cls.attachment_send_mode) not in (
            "explicit",
            "proactive",
        ):
            raise ValueError("attachment_send_mode 无效")
        path = data.get("attachments_dir", cls.attachments_dir)
        if not isinstance(path, str) or (path and not Path(path).is_absolute()):
            raise ValueError("attachments_dir 必须为绝对路径")
        for key, low, high in (
            ("attachment_max_mb", 1, 100),
            ("attachment_quota_mb", 50, 102400),
            ("attachment_group_cooldown_seconds", 0, 86400),
        ):
            v = data.get(key, getattr(cls, key))
            if type(v) is not int or not low <= v <= high:
                raise ValueError(f"{key} 超出允许范围")
        lists = {}
        for key in (
            "allowed_users",
            "allowed_groups",
            "wechat_action_admins",
            "moments_cron_job_ids",
        ):
            value = data.get(key, [])
            if not isinstance(value, list) or any(not isinstance(x, str) or not x for x in value):
                raise ValueError(f"{key} 必须是非空字符串的列表")
            lists[key] = frozenset(value)
        if not isinstance(data.get("admin_token_file", ""), str):
            raise ValueError("admin_token_file 必须是文件路径字符串")
        return cls(
            api_url=url if parsed.path.endswith("/v1") else url + "/v1",
            account_id=account.strip(),
            token=data.get("token", ""),
            token_file=data.get("token_file", ""),
            enable_private_reply=data.get("enable_private_reply", True),
            receive_albums=data.get("receive_albums", True),
            send_albums=data.get("send_albums", True),
            enable_attachments=data.get("enable_attachments", cls.enable_attachments),
            attachments_dir=data.get("attachments_dir", cls.attachments_dir),
            attachment_max_mb=data.get("attachment_max_mb", cls.attachment_max_mb),
            attachment_quota_mb=data.get("attachment_quota_mb", cls.attachment_quota_mb),
            attachment_group_cooldown_seconds=data.get(
                "attachment_group_cooldown_seconds", cls.attachment_group_cooldown_seconds
            ),
            attachment_send_mode=data.get("attachment_send_mode", cls.attachment_send_mode),
            attachment_auto_describe=data.get(
                "attachment_auto_describe", cls.attachment_auto_describe
            ),
            enable_media=data.get("enable_media", True),
            image_quality_original=data.get("image_quality_original", False),
            video_max_mb=video_max_mb,
            send_gif_as_sticker=data.get("send_gif_as_sticker", True),
            gif_sticker_compression=compression,
            enable_stickers=data.get("enable_stickers", False),
            profile_management_mode=profile_mode,
            loop_guard_window_seconds=_guard_int(
                data.get("loop_guard_window_seconds"), cls.loop_guard_window_seconds, 10, 3600
            ),
            loop_guard_hard_limit=_guard_int(
                data.get("loop_guard_hard_limit"), cls.loop_guard_hard_limit, 2, 100
            ),
            loop_guard_cooldown_seconds=_guard_int(
                data.get("loop_guard_cooldown_seconds"), cls.loop_guard_cooldown_seconds, 30, 86400
            ),
            group_reply_mode=mode,
            group_reply_style=style,
            enable_group_red_packet_reply=data.get("enable_group_red_packet_reply", False),
            unique_session=data.get("unique_session", True),
            enable_group_summary=data.get("enable_group_summary", False),
            enable_history_tools=data.get("enable_history_tools", False),
            enable_wechat_actions=data.get("enable_wechat_actions", False),
            enable_friend_requests=data.get("enable_friend_requests", False),
            enable_contact_cards=data.get("enable_contact_cards", True),
            enable_music_cards=data.get("enable_music_cards", False),
            contact_card_context_ttl_seconds=data.get("contact_card_context_ttl_seconds", 300),
            admin_token_file=data.get("admin_token_file", ""),
            summary_max_messages=data.get("summary_max_messages", 200),
            summary_window_minutes=data.get("summary_window_minutes", 60),
            **lists,
        )

    def load_token(self) -> str:
        token = self.token
        if self.token_file:
            try:
                with Path(self.token_file).open() as f:
                    token = f.read(8193).rstrip("\r\n")
            except (OSError, TypeError, ValueError):
                raise ValueError("token_file 不可读，请检查容器挂载与权限") from None
        if (
            not isinstance(token, str)
            or not token
            or len(token) > 8192
            or any(ord(c) < 33 or ord(c) > 126 for c in token)
        ):
            raise ValueError("必须配置有效的 token 或 token_file（不含空格或控制字符）")
        return token
