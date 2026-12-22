# Changelog

## 0.4.25 — 2026-12-23

- Fix LoopGuard false circuit-breaking when a single incoming message triggers segmented replies via `Context.send_message()` or multi-part chains. Replies attributed to the same active, non-recalled incoming message now count as one round within the window while keeping independent send intents and receipts; proactive sends without a valid incoming trigger continue to count individually. (#46)
- Count multi-chunk voice sends once on the first accepted chunk so repeated chunk polling or replays after event completion, recall, or window expiry do not recount. (#46)
- Persist LoopGuard window triggers in SQLite (`loop_triggers` table and `loop_expiry` index), commit hard-limit tripping and cooldown writes atomically in a single transaction, and preserve 3-round repeated-conversation detection across segmented replies. (#46)
- Add configurable LoopGuard settings to the robot form: `loop_guard_window_seconds` (10–3600, default 60), `loop_guard_hard_limit` (2–100, default 8), and `loop_guard_cooldown_seconds` (30–86400, default 600), along with hashed cooldown logs. (#46)

## 0.4.24 — 2026-12-22

- Treat a direct quote of the bot's own message in a group chat as addressing the bot whenever `group_reply_mode` is not `disabled` and the group is allowed, provided mention metadata is known and no other member or `@all` is mentioned. Apply the same rule across group admission, AstrBot wake checks, quoted media handling, group summaries, and WeChat tool visibility.
- Prevent `probability` mode from auto-waking via AstrBot's `Reply.sender_id` check when a group member quotes the bot while mentioning other members or `@all`, or when mention metadata is unknown.
- Ignore `CVE-2026-137940` (`PIL.ImageMath`, unused by this plugin) in the CI `pip-audit` workflow until Pillow 13.1.0 is published on PyPI.

## 0.4.23 — 2026-12-22

- Add continuous scrolling to PDF previews in the [WeChat Attachment Library](docs/features.md#微信附件库). The Dashboard loads the complete file in chunks and renders nearby pages locally with PDF.js. Previewing a PDF does not call a model.
- Save standard images from chat and fall back to thumbnails without requesting the original. Quoted image saves in private and group chats now send one result with the saved title on success.
- Handle missing attachment titles and repeated save requests. When a video save lacks a quote, prompt the user to quote the original message.
- **Privacy change:** When `attachment_auto_describe` is enabled, images saved from chat are sent to AstrBot’s default model for title and usage suggestions, including images saved to the private inbox. The setting remains off by default.
- Show progress and results when generating Dashboard drafts for titles, usage notes, aliases and summaries. Strip filename extensions from generated titles. Long PDF drafts use up to 5,000 characters sampled from the first, middle and last pages.
- Unify Dashboard typography with a 12 px default, improve navigation on small screens and clarify how the private reply switch interacts with the allowlist.

## 0.4.22 — 2026-12-21

- Send supported images, videos and audio from the [WeChat Attachment Library](docs/features.md#微信附件库) as native WeChat image, video and voice messages. Other attachments still arrive as files. If media validation fails or a size limit is exceeded, `wechat_send_attachment` reports the failure without resending as a file.
- Request the original image when saving or replacing an attachment from chat. If Native only provides a standard image, thumbnail or WXGF preview, the tool asks the user to send the image as a file. In groups, suppress tool status messages and duplicate replies when saving a quoted image.
- Fix inline previews when AstrBot unwraps the preview response. Add mouse-wheel zoom up to 8×, drag to pan, double-click to reset and a theme-aware transparency grid. Make attachment titles, filenames and usage notes easier to distinguish.
- Show Dashboard notifications for manual refreshes, partial refresh failures and download requests. Automatic refreshes stay silent. Notifications follow the light or dark theme and respect reduced-motion preferences.

## 0.4.21 — 2026-12-21

- Fix reception of native WeChat stickers in private chats when media and stickers are enabled. (#44)
- Prevent HTML injection when the [attachment preview](docs/attachment-preview.html) redraws user-entered values. (#45)

## 0.4.20 — 2026-12-20

- Add the [WeChat Attachment Library](docs/features.md#微信附件库) (`enable_attachments`, disabled by default; `attachment_auto_describe`, disabled by default) with content-addressed deduplicated storage under the plugin data directory, fail-closed library binding, a 100 MiB default per-attachment limit (10 MiB for WeChat images, 25 MiB for voice), and a 1 GiB per-robot quota. (#42)
- Add an Attachments tab to the Dashboard with flat single-level directory permissions (`admin_only`, `public`, or `selected` chats with target lookup), draft metadata editing, read-only filename extensions, in-place replacement with revision tracking, category filtering, chunked inline preview for images, videos (with a confirmation prompt above 25 MiB), voice audio and chat archives, lazy source-name lookup in audit details, and anomaly-triggered cleanup notices.
- Add five session-scoped attachment tools (`wechat_search_attachments`, `wechat_send_attachment`, `wechat_save_attachment`, `wechat_update_attachment`, `wechat_delete_attachment`). AstrBot administrators can quote and archive files, images, native videos (falling back from original to normal quality when unavailable or oversized), decoded WAV voice messages, text messages and merged chat history in private chats or in groups with a real `@` mention (saved to `inbox` only). Authorized private and group chats can search and receive files under directory grants, group reply rules, cooldowns, and two-stage pre-send checks.
- Fix #40. Render group preview dialog text safely without interpreting DOM text as HTML.

## 0.4.19 — 2026-12-19

- Add [Group Management](docs/features.md#面板群聊管理) to the Dashboard. Administrators can search saved groups, sync group details and members, and see how the bot’s reply mode and allowlist apply to each group.
- With a separate Admin Token, edit the bot’s group nickname and private group remark, save groups to Contacts, pin chats and view invitation QR codes. Group owners and administrators can also rename groups, publish or clear announcements, add friends and remove regular members.
- Use icon buttons for editing, clearing announcements and viewing group QR codes. Remove the refresh reminder from all Dashboard tabs while keeping automatic refresh enabled.

## 0.4.18 — 2026-12-18

- Filter all 38 WeChat tools by chat type, enabled features and sender permissions before each model request. Shorter tool descriptions also reduce context usage. Existing tool names and parameters stay the same.
- Keep tools from other plugins available when they share a name with a hidden WeChat tool. Outside WeChat, only authorized scheduled jobs can access the Moments publishing tool.
- Reject friend and account administration requests from `@im.chatroom` groups. Handle revoked Moments permissions correctly after a plugin reload.
- Add [tool recommendations for private and group chats](docs/features.md#私聊和群聊工具推荐) with AstrBot persona settings and the corresponding WeChat Native switches for 11 common scenarios.

## 0.4.17 — 2026-12-17

- Move QR code login to the Account Management tab. When WeChat requires login, the Dashboard opens this tab automatically. Usage statistics remain available in the overview.
- On Native v4.10.0 or later, Dashboard administrators can edit the account’s nickname, gender, signature and Tickle suffix, change the avatar and Moments cover, and view, download or reset the personal QR code. Changes made on other devices refresh automatically. [Account management](docs/features.md#微信账号管理native-v4100)
- Click the refresh icon beside the signature to generate a new one with AstrBot’s default chat model and save it directly to WeChat. The editor still supports manual changes.
- Enable `wechat_get_own_profile` and `wechat_update_own_profile` in administrator private chats with `profile_management_mode`. The default is `disabled`. Choose `read` for viewing or `edit` for viewing and editing. Profile changes and personal QR codes require a separate Admin Token.
- Clarify the settings for receiving and sending photo albums.

## 0.4.16 — 2026-12-16

- Combine up to nine photos into one AstrBot event. In private chats, consecutive photos wait two seconds after the last arrival, including when only one photo is sent. In groups, only photos from the same sender and Native album are combined. Set `receive_albums` to `false` to process photos individually.
- On Native v4.8.0 or later, send consecutive images and videos in one message chain in batches of up to 99. Batches of three or more request WeChat’s grouped display. Set `send_albums` to `false` to send items individually. [Album usage](docs/features.md#微信相册收发)
- Accept Native v4.8.0 history pages that extend past the requested limit to finish an album.
- On Native v4.9.0, `wechat_read_article` supports media-only Official Account articles, lists media types in document order and reports safe failure reasons without exposing media URLs.

## 0.4.15 — 2026-12-15

- Merge #37. Other AstrBot plugins can now send Music components as native WeChat music cards. Invalid cards are rejected before submission.

## 0.4.14 — 2026-12-14

- Fix #39. Quoting a reply now shows its embedded text when Native marks the nested quote (49/57) as unsupported. Missing or blank text still shows the original placeholder.

## 0.4.13 — 2026-12-12

- Fix #38. AstrBot plugins calling `get_sender_name()` now receive the sender's WeChat nickname in private chats or their group display name in group chats. The WeChat ID remains the fallback when no name is available.

## 0.4.12 — 2026-12-11

- Let authorized administrators save a note with text and one quoted image or file to the logged-in WeChat account's Favorites, then retrieve it by number in the same private chat. This requires Native v4.5.0 and uses the existing WeChat actions switch. [Favorites note usage](docs/features.md#微信收藏笔记native-v450)

## 0.4.11 — 2026-12-10

- Replace the `/发朋友圈` and `/删朋友圈` commands with natural-language requests in administrator private chats. The agent composes the post when asked and replies based on the Native receipt.
- Use `wechat_publish_moment` for both private chats and authorized scheduled jobs. Update task prompts and persona tool selections that use the previous name. Enable `wechat_delete_moment` for deletion in a private chat.
- Share verified quoted web links and Official Account articles as clickable Moments cards on Native v4.4.0 or later, with an optional caption.
- Report when the running Native client needs an AstrBot restart before it can publish or delete Moments.

Text publishing and deletion require Native v4.3.0 or later. Clickable cards require Native v4.4.0 or later. Verification used mock Native HTTP/SSE and the v4.4.0 OpenAPI schema. Live WeChat verification is pending. [Moments usage](docs/features.md#发布和删除朋友圈native-v430) · [Native v4.4.0 compatibility](docs/agent-wechat-v4.4.0-compatibility.md)

## 0.4.10 — 2026-12-10

- Publish public text Moments from an administrator private chat with `/发朋友圈`. Publish original text or quote a link card, a prepared article summary, or a briefing. Use `/删朋友圈 <ID>` to delete a Moment published by the current WeChat account.
- Add the `publish_moment` tool for scheduled AstrBot jobs authorized through the robot's `moments_cron_job_ids` setting. Authorized jobs can publish automatically and return a Moment ID or a Native job ID.
- Record publication intents before submission, reuse the original job for duplicate calls, and retain uncertain outcomes for review.

Moments publishing and deletion require Native v4.3.0 or newer. Verification used a mock Native server. Live WeChat account verification is pending. [Moments usage and scheduled publishing](docs/features.md#发布和删除朋友圈native-v430)

## 0.4.9 — 2026-12-09

- Recover uncertain contact label updates on Native v4.2.0 by checking the operation receipt or reading back the contact's saved labels. Native v4.1.x continues to use the original idempotency key.
- Read Official Account articles from quoted cards or messages in the current chat's history. Return a limited amount of text for summaries and questions.
- Extend administrator friend tools to WeCom contacts. Use eligible shared cards or a verified group member as the source for a friend request, and support accepting incoming WeCom requests.
- Let administrators read a contact's saved relationship, remark, labels, and profile details, or explicitly refresh that contact.
- Read song and music-video card details. Send a song card when the user provides a title and song page link in the same message.

The new article, WeCom, and music-send features require Native v4.2.0. Verification with a live WeChat account is pending. [Native v4.2.0 adaptation](docs/SPEC-native-v4.2.0-adaptation.md)

## 0.4.8 — 2026-12-08

- Add contact label management for Native v4.1.0. In administrator private chats, list and refresh labels, create, rename or delete a label, and replace a contact's labels using its current version.
- Search saved contacts and groups by full pinyin or initials. Contact search also matches label names and shows synced labels. Group search in administrator private chats respects the configured group allowlist.
- Let authorized users set or clear the current group's private remark, save the group to Contacts or remove it, and publish or clear a text announcement. Administrators can use `/群邀请二维码` in the current group to receive its invitation QR code as an image.
- Check the original operation receipt when Native returns an operation ID. On v4.1.0, group changes that lose the initial response and have no operation ID stay in `needs_review` without resubmission.
- Add a per-robot `video_max_mb` setting for video source files. It defaults to 25 MB and respects Native's upload and video limits. [#35](https://github.com/neozhu/astrbot-plugin-wechat-native/issues/35)

## 0.4.6 — 2026-12-07

- Adapt dashboard sign-in to the Native v4 API and increase the response limits for messages and chat history. The final v4.0.0 routes and OpenAPI match beta.1. Testing with the final daemon and a WeChat account is pending. [Native v4.0.0 adaptation and deployment checks](docs/native-v4.0.0-adaptation.md)
- Process incoming PDFs when Native reports that the upload is complete. Keep upload notices silent and deliver each completed message once.
- Wake the bot when someone pats it in an enabled chat. Let users ask the bot to pat someone in the current chat.
- Create native Group Notes and count entries from the latest copy when someone quotes an earlier copy.
- Read a selected image or PDF from a quoted forwarded chat history when someone mentions the bot in a group.
- Refresh sticker preview metadata when Native regenerates a preview. Read the original sticker if its preview is unavailable.
- When users ask for the bot's contact card, send the card by itself if the chat's wake rules allow a reply.
- Show each conversation's daily token use for the current month in the dashboard.

## 0.4.5 — 2026-12-03

- Add native WeChat contact cards for Native v3.9.0 and newer. Receive cards silently and let users read and share cards in the current chat.
- Let administrators submit an explicit greeting from personal cards in private chat. Inspect uncertain results using the original operation and keep temporary references out of tool results.

## 0.4.4 — 2026-12-03

- Show Today or This Month in the usage overview. The panel defaults to the current calendar month in the AstrBot server's local time and puts the full token count first for easier comparison with monthly plan limits.
- Simplify offline notices with a status icon and an even border. When sign-in is required, show the QR code, status and sign-in steps in one card.

## 0.4.2 — 2026-12-02

- Allow pypdf 7 so the plugin can update when AstrBot Core protects an installed pypdf 7 release.

## 0.4.1 — 2026-12-02

- Rename the group trigger option for `probability` to clarify that AstrBot applies the group's effective wake prefixes and proactive reply settings. Document the setup and verify prefix matching against AstrBot's wake stage. (#32)

## 0.4.0 — 2026-12-02

- Adapt to AstrBot v4.30.0. Declare the connection panel as a standalone plugin view, set the marketplace category to Platform Adapters, and add project links and contributors.
- Pin development and CI tests to AstrBot v4.30.0. AstrBot v4.29.3 remains supported through automatic panel discovery.

## 0.3.30 — 2026-12-01

- Wait for pending direct group sticker downloads and reuse an existing Native job when available before passing the preview to AstrBot. (#30)
- Accept trailing bytes after complete GIF, PNG, and WebP containers. Reject missing image data and invalid container boundaries. (#31)

## 0.3.29 — 2026-11-30

- Pass direct group images and unmentioned image, PDF, voice, and sticker quotes to AstrBot in `all` and `probability` modes. Direct native stickers are included when sticker reading is enabled and a preview can be read. (#28)
- Handle passive group media read failures quietly. If a quote is still valid, pass its comment to AstrBot even when the media cannot be read.

## 0.3.28 — 2026-11-30

- Read a quoted chat record when someone mentions the bot in a group. The plugin reads the referenced forward from the same group, keeps speaker names and message order, and checks for recalls before replying.
- Show structured contact card details in private-chat quotes and history results. The history tools include saved personal, Official Account, and WeCom cards when enabled.
- Recommend agent-wechat-native v3.4.1 and update the README Compose image.

## 0.3.27 — 2026-11-29

- Use AstrBot's plugin logger and remove the global log filter for friend tools. AstrBot 4.29.3 logs tool arguments and results at `INFO`. Set the host's `log_level` to `WARNING` or higher to suppress those entries.

## 0.3.26 — 2026-11-29

- Send AstrBot `Video` components as native WeChat videos in private chats, groups, and proactive messages. The plugin supports MP4 and MOV sources up to 25 MiB. (#26)
- Verify video send receipts and check for recalls again after uploading. Uncertain submissions retain the original idempotency key for inspection.
- Recommend agent-wechat-native v3.3.0 and update the README Compose image.

## 0.3.25 — 2026-11-22

- Choose the GIF sticker gear from the source's own shape instead of trial-encoding every ladder step: a measured bytes-per-pixel budget per palette size predicts the output and the first gear that fits is encoded once, with a single cheapest fallback. Auto now uses five gears, conservative seven.
- Drop frames in auto mode when even the smallest gear is predicted to exceed 1 MiB, and give the two smallest palettes their own budget: without them conservative mode refused every GIF that needed them.
- Fix a timeline bug that let compressed GIFs stay above the 10 s sticker limit when delays were uneven. Kept frames now absorb the delays of the frames they replace, and the whole timeline is scaled into 10 s, so a long animation plays slightly faster instead of losing its ending.
- Bound peak memory while compressing: frames are scaled before they are held, and the total pixel budget is capped, so a large GIF can no longer exhaust the container.
- Retry transient preparation reads instead of discarding a preparation that was already submitted.
- Send the staged bytes when a compressed GIF falls back to an ordinary image, so the payload and the source identity describe the same media.
- Mention in the form hint that compression composites transparency onto white.

## 0.3.24 — 2026-11-22你

- Fit oversized GIFs into the sticker limits before preparing them, so chat GIFs above 1 MiB still become animated stickers instead of falling back to a static image. A GIF that already fits is uploaded unchanged and Native keeps its exact bytes.
- Add the `gif_sticker_compression` setting: `auto` shrinks, samples frames and reduces colours; `conservative` only shrinks and reduces colours; `none` leaves the bytes alone. Compression runs off the event loop with a 30 s budget and never fails the send.
- Drop the still-picture and metadata side effects from the `image_quality_original` form hint; they are documented as code comments instead.

## 0.3.23 — 2026-11-22

- Send GIF images through the Native sticker channel so WeChat renders them as animated stickers instead of compressing them into a static picture. Preparation requests `maxEdge: 1024` and sends `source: {kind: "prepared"}`.
- Upload each GIF once and reuse that source for the fallback, so a refused preparation still sends an ordinary image without a second upload.
- Fall back to an ordinary image send whenever preparation is refused, unsupported, times out or the setting is off. Add the `send_gif_as_sticker` setting, on by default.

## 0.3.22 — 2026-11-22

- Add the opt-in `image_quality_original` setting for the robot form. When enabled, image sends carry `imageQuality: "original"` so Native keeps JPEG sources unchanged instead of sending the compressed standard copy.
- Leave the field out when the setting is off, so existing standard-quality submissions keep their request hash and idempotency behavior.

## 0.3.21 — 2026-11-21

- Update the recommended Native version to v2.9.0. New bindings start after the latest event, and existing bindings resume from their saved cursors.
- Read article, music and video link cards in live messages and chat history. Attach available thumbnails to live messages when media is enabled.
- Show validated WeChat service names and error codes for failed logins in the administrator dashboard.

## 0.3.20 — 2026-11-18

- Add opt-in friend management for Native v2.7.1. AstrBot administrators can search by WeChat ID, send requests, list pending incoming requests and accept a selected request in WeChat Native private chat.
- Reuse the read credential for search and listing. Send and accept with the account's Admin Token and durable idempotency keys. Report friendship only after Native confirms it.
- Add `/订阅好友`, `/好友订阅状态` and `/取消订阅好友` with English aliases. Route new requests to the bound administrator private chat through the existing SSE stream. Skip existing requests at subscription time and deduplicate notification attempts across restarts.
- Filter friend tool schemas from ineligible main-agent requests. AstrBot 4.29.3 subagents configured to load all tools may still receive those schemas. The plugin checks administrator and private-chat permissions at execution.

## 0.3.19 — 2026-11-15

- Centralize nested send/tool task ownership so shutdown cancels mention-tool post-send hooks and sticker sync polling without manual task re-registration.
- Share the sticker follow-up suppression rule between result decoration and event sending, preserving failure notices while preventing extra text/TTS after successful or unconfirmed sticker sends.
- Remove unused helpers, obsolete test simulation branches and redundant diagnostic logs. Merge overlapping login and QR safety tests while preserving essential warnings/errors, secret-redaction checks and read-only legacy receipt recovery.

## 0.3.18 — 2026-11-15

- Adapt group-member queries to Native v2.4.2 search: forward `search` on every page instead of filtering only the fetched page, preserving matches across nickname, WeChat ID, remark and group nickname fields.
- Include `nickname` and `alias` in member tool results, keeping missing fields null for older responses. Preserve cursor binding to the account, group, search and page size.
- Update member-search and mention-tool guidance; verify search pagination, Chinese and special characters, changed-query cursor rejection and older response compatibility with targeted tests.

## 0.3.17 — 2026-11-14

- Replace the sticker help/list/download/status commands and `/stickers` alias with one administrator private-chat command: `/表情包同步`.
- Automatically wait for account metadata sync, download every unready added official pack, skip ready packs and summarize successes, failures and unfinished tasks. One failed pack does not stop the rest.
- Keep one sync workflow per adapter, poll each Native job for up to five minutes and preserve original jobs on timeout, uncertain admission or shutdown. Subsequent commands check in-flight receipts without reposting; legacy download intents remain protected.
- Keep Native download errors visible, including upstream media-service HTTP 400 failures. Update SPEC v1.6, usage and configuration guidance together; existing find/send behavior is unchanged.

## 0.3.16 — 2026-11-14

- Add opt-in Native v2.4.0/v2.4.1 quoted sticker previews through AstrBot's existing visual pipeline.
- Prepare the sticker library in WeChat administrator private chat with `/表情包`: help, sync, paginated added-pack list, whole-pack download and retained-job status, using the Native HTTP API directly.
- Persist library-operation keys and jobs in the existing journal with an additive in-flight unique index; concurrent commands and restart recovery reuse retained operations without resubmission. Pack membership is still added on the phone.
- Remove `wechat_save_quoted_sticker` and silent group auto-save; quoted sticker previews remain available without importing them into Saved.
- Store local sticker descriptions and `image/gif` readiness cache in SQLite `sticker_labels`, retaining bounded VLM preview labeling for unlabeled cached Saved items when `enable_media` is enabled.
- Restrict `wechat_find_stickers` and `wechat_send_sticker` to locally ready `image/gif` Saved (`GET /custom-stickers/{id}`) and added-pack entries without calling `POST /sticker-downloads`.
- Retain fixed idempotency keys, Job IDs and existing SQLite state, including read-only recovery of legacy save jobs; unknown outcomes block resubmission.
- Keep stickers disabled by default. Back up persistent state before upgrade; see `docs/SPEC-WeChat Native Sticker Receive Save  Send.md` and `docs/verification-stickers-v2.4.0.md` for details.

## 0.3.15 — 2026-11-14

- Add opt-in Native v2.4.0/v2.4.1 quoted sticker previews through AstrBot's existing visual pipeline.
- Add quoted sticker Saved import (`wechat_save_quoted_sticker` and silent group `auto_save`) with verified original-byte MD5 deduplication, SQLite concurrent claims and strict server/writeback receipts.
- Store local sticker descriptions and `image/gif` readiness cache in SQLite `sticker_labels` (via `wechat_save_quoted_sticker(caption=...)` and VLM preview labeling when `enable_media` is enabled), without altering Native/WeChat payloads.
- Restrict `wechat_find_stickers` and `wechat_send_sticker` to locally ready `image/gif` Saved (`GET /custom-stickers/{id}`) and added-pack entries without calling `POST /sticker-downloads`.
- Retain fixed idempotency keys and Job IDs; restart recovery only reads original receipts, and unknown outcomes block resubmission.
- Keep stickers disabled by default. Back up persistent state before upgrade; see `docs/SPEC-WeChat Native Sticker Receive Save  Send.md` and `docs/verification-stickers-v2.4.0.md` for details.

## 0.3.14 — 2026-11-13

- Preserve connection status and offline reasons during automatic refresh and post-login checks to prevent panel flicker and layout jumps.
- Combine offline reasons, QR login guidance and retry controls in one card that hides when the account comes online.
- Register alert commands with Chinese primary names (`绑定通知`, `解绑通知`, `通知状态`, `测试通知`), retaining the existing English names as aliases.

## 0.3.13 — 2026-11-12

- Make explicit QR retries bypass saved-session recovery; persist the request strategy with its idempotency key across timeouts and restarts.
- Remove temporary QR login diagnostic logs after validating the login flow.
- Center the QR login card content on desktop and mobile layouts.
- Add Native v2.3.0 QR login to the existing connection panel, using the existing Admin Token, durable idempotency and validated in-memory PNG transfer.
- Add administrator private-chat alert commands with Chinese aliases and platform-neutral routing through AstrBot.
- Add independent read-only connection monitoring, durable 3-failure / 2-recovery incidents, and at-most-once notification attempts across restarts.
- Preserve the existing message pipeline, statistics and 30-second panel refresh; add mock HTTP, incident, permission and Chromium coverage.
