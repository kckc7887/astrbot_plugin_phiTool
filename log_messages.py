import locale
import os


def _detect_locale():
    """检测系统语言环境，返回 'zh' 或 'en'
    
    检测优先级：
    1. 环境变量 PHITOOL_LANG（用户手动指定）
    2. locale.getdefaultlocale()（系统默认）
    3. LANG/LANGUAGE 环境变量（Linux/macOS）
    4. sys.getdefaultencoding() 辅助判断
    5. 默认 fallback 为中文
    """
    import sys
    
    # 1. 允许用户通过环境变量手动指定
    env_override = os.environ.get("PHITOOL_LANG", "").lower()
    if env_override in ("zh", "cn", "zh_cn", "zh-tw", "zh_hk"):
        return "zh"
    if env_override in ("en", "en_us", "en_gb"):
        return "en"
    
    # 2. 系统 locale（Windows 和大多数 Linux）
    try:
        loc = locale.getdefaultlocale()[0] or ""
        if loc.lower().startswith("zh"):
            return "zh"
    except Exception:
        pass
    
    # 3. LANG/LANGUAGE 环境变量（Docker/Linux 容器常见）
    for env_key in ["LANG", "LANGUAGE", "LC_ALL", "LC_MESSAGES"]:
        try:
            lang_val = os.environ.get(env_key, "").lower()
            if lang_val.startswith("zh"):
                return "zh"
        except Exception:
            pass
    
    # 4. Windows 特殊判断：检查系统代码页
    try:
        if sys.platform == "win32":
            import ctypes
            # 获取系统默认语言 ID
            lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            # 中文的 LANGID 范围：0x0404 (zh-TW), 0x0804 (zh-CN), 0x7c04 (zh-HK), 0x1004 (zh-SG), 0x1404 (zh-MO)
            if lang_id in (0x0404, 0x0804, 0x7c04, 0x1004, 0x1404):
                return "zh"
    except Exception:
        pass
    
    # 5. 如果以上都没检测到，默认使用中文（目标用户群体主要是中文用户）
    return "zh"


LOCALE = _detect_locale()

MESSAGES = {
    "zh": {
        # === 初始化 ===
        "init_config_loaded": "已加载插件配置，包含 {keys} 个配置项",
        "init_default_password": "管理员密码未设置，已使用默认密码",
        "init_sessions_created": "已创建新的 sessions.json 文件",
        "init_sessions_loaded": "已加载 sessions.json，当前绑定用户数: {count}",
        "init_complete": "插件初始化完成",
        "init_playwright_ok": "Playwright Chromium 浏览器已就绪，可正常渲染成绩图",
        "init_playwright_missing_pkg": "未安装 playwright Python 包，请在终端执行: pip install playwright",
        "init_playwright_missing_browser": "Playwright Chromium 浏览器未安装，成绩图功能将无法使用",
        "init_playwright_install_hint": "请执行以下命令下载浏览器内核: {cmd}",
        "init_playwright_check_failed": "检查 Playwright 浏览器状态失败: {error}",

        # === 绑定账号 ===
        "bind_request": "收到绑定请求 - 用户: {user_id}, 平台: {platform}",
        "bind_fetching_qr": "正在向 TapTap 请求登录二维码...",
        "bind_qr_failed": "获取 TapTap 登录二维码失败",
        "bind_qr_success": "成功获取登录二维码，URL 前缀: {prefix}",
        "bind_generating_qr": "正在生成二维码图片...",
        "bind_qr_generated": "二维码图片已生成，临时路径: {path}",
        "bind_qr_send": "二维码图片已发送给用户",
        "bind_waiting_scan": "等待用户扫码登录，超时时间: {timeout} 秒",
        "bind_login_success": "用户扫码登录成功，正在保存 sessionToken",
        "bind_token_saved": "sessionToken 已保存到 sessions.json",
        "bind_complete": "账号绑定流程完成",
        "bind_timeout": "登录超时或用户取消了扫码",
        "bind_failed": "绑定过程发生异常",
        "bind_cleanup_qr": "已清理临时二维码图片: {path}",
        "bind_cleanup_qr_failed": "删除临时二维码图片失败: {error}",

        # === 解绑账号 ===
        "unbind_request": "收到解绑请求 - 用户: {user_id}, 平台: {platform}",
        "unbind_not_bound": "用户未绑定任何账号，无法解绑",
        "unbind_success": "用户解绑成功，已从 sessions.json 中移除",
        "unbind_failed": "解绑过程发生异常",

        # === 查分 (/rks) ===
        "rks_request": "收到查分请求 - 用户: {user_id}, 平台: {platform}",
        "rks_not_bound": "用户未绑定账号，提示用户先绑定",
        "rks_fetching_data": "正在通过 TapTap API 获取用户游戏存档数据...",
        "rks_prompt_sent": "已发送'正在生成成绩图'提示消息",
        "rks_data_fetched": "游戏数据获取成功，包含 b27、summary、player_id、full_save",
        "rks_data_failed": "获取游戏数据失败",
        "rks_assembling": "正在组装模板数据（合并 Phi3 + B27 共 30 首歌曲）...",
        "rks_rendering": "正在使用 Playwright 渲染成绩图（Jinja2 模板 + Chromium 无头浏览器）...",
        "rks_render_complete": "成绩图渲染完成，PNG 路径: {path}",
        "rks_image_sent": "成绩图图片已发送给用户",
        "rks_failed": "查分过程发生异常",
        "rks_cleanup_temp": "已清理临时文件: {path}",
        "rks_cleanup_failed": "删除临时文件失败: {error}",

        # === 管理员命令 ===
        "admin_request": "收到管理员命令请求 - 用户: {user_id}, 平台: {platform}",
        "admin_no_password": "用户未提供管理员密码",
        "admin_wrong_password": "管理员密码验证失败 - 用户: {user_id}",
        "admin_auth_success": "管理员密码验证通过 - 用户: {user_id}",
        "admin_unknown_cmd": "未知管理员命令: {cmd}",

        # === 资源更新 ===
        "update_started": "开始后台资源更新任务 - 跳过下载: {skip}, 操作用户: {user_id}",
        "update_python_path": "Python 解释器路径: {path}",
        "update_script_dir": "phiTool 脚本目录: {dir}",
        "update_unityPy_loaded": "UnityPy 加载成功，版本: {ver}",
        "update_unityPy_install": "UnityPy 未找到，正在自动安装...",
        "update_unityPy_installed": "UnityPy 安装成功，版本: {ver}",
        "update_unityPy_install_failed": "UnityPy 自动安装失败",
        "update_clearing_dirs": "正在清理旧的资源输出目录...",
        "update_dir_deleted": "已删除目录: {dir}",
        "update_skip_download": "跳过下载环节，使用本地 APK",
        "update_apk_found": "找到本地 APK: {path}",
        "update_apk_not_found": "未找到本地 APK，无法跳过下载",
        "update_downloading": "开始从 TapTap 下载 Phigros APK...",
        "update_download_progress": "下载进度: {percent:.1f}% ({done_mb:.2f} / {total_mb:.2f} MB)",
        "update_download_complete": "APK 下载完成，大小: {size_mb:.2f} MB",
        "update_extract_metadata": "开始提取 APK 元数据（头像映射、曲绘名称等）...",
        "update_metadata_done": "元数据提取完成，已生成 tmp.tsv 等映射文件",
        "update_extract_resources": "开始提取游戏资源（曲绘、头像、谱面图片、音乐等）...",
        "update_resources_done": "游戏资源提取完成",
        "update_complete": "Phigros 资源更新任务全部完成",
        "update_failed": "资源更新任务失败",
        "update_config_read": "读取到资源提取配置: {config}",
        "update_config_missing": "配置文件不存在或缺少 TYPES section，将使用默认配置提取全部资源",
        "update_unityParse_error": "UnityPy 解析失败，typetree.json 可能与当前 APK 版本不兼容",

        # === 数据获取 ===
        "data_fetch_summary": "正在获取存档摘要信息（rankingScore、challengeModeRank）...",
        "data_fetch_b27": "正在计算 B27 数据（Phi3 + Best27）...",
        "data_fetch_player_id": "正在获取玩家昵称...",
        "data_fetch_full_save": "正在解密并下载完整云存档...",
        "data_all_fetched": "全部游戏数据获取完成",
        "data_fetch_failed": "数据获取过程发生异常",

        # === 通用 ===
        "terminate": "插件已停用",
    },
    "en": {
        "init_config_loaded": "Plugin config loaded with {keys} keys",
        "init_default_password": "Admin password not set, using default",
        "init_sessions_created": "Created new sessions.json",
        "init_sessions_loaded": "Loaded sessions.json, {count} bound users",
        "init_complete": "Plugin initialized",
        "init_playwright_ok": "Playwright Chromium ready for image rendering",
        "init_playwright_missing_pkg": "playwright package not installed. Run: pip install playwright",
        "init_playwright_missing_browser": "Playwright Chromium not installed. Score image rendering will fail.",
        "init_playwright_install_hint": "Run this command to install browsers: {cmd}",
        "init_playwright_check_failed": "Failed to check Playwright browser: {error}",

        "bind_request": "Bind request received - user: {user_id}, platform: {platform}",
        "bind_fetching_qr": "Requesting TapTap login QR code...",
        "bind_qr_failed": "Failed to get TapTap login QR code",
        "bind_qr_success": "Got login QR code, URL prefix: {prefix}",
        "bind_generating_qr": "Generating QR code image...",
        "bind_qr_generated": "QR code image generated: {path}",
        "bind_qr_send": "QR code image sent to user",
        "bind_waiting_scan": "Waiting for user to scan QR code, timeout: {timeout}s",
        "bind_login_success": "User scanned QR code, saving sessionToken",
        "bind_token_saved": "sessionToken saved to sessions.json",
        "bind_complete": "Account binding completed",
        "bind_timeout": "Login timeout or user cancelled",
        "bind_failed": "Binding process error",
        "bind_cleanup_qr": "Cleaned up temp QR image: {path}",
        "bind_cleanup_qr_failed": "Failed to delete temp QR image: {error}",

        "unbind_request": "Unbind request received - user: {user_id}, platform: {platform}",
        "unbind_not_bound": "User not bound to any account",
        "unbind_success": "User unbound successfully",
        "unbind_failed": "Unbind process error",

        "rks_request": "Score query request - user: {user_id}, platform: {platform}",
        "rks_not_bound": "User not bound, prompting to bind first",
        "rks_fetching_data": "Fetching game data via TapTap API...",
        "rks_prompt_sent": "Sent 'generating score image' prompt",
        "rks_data_fetched": "Game data fetched (b27, summary, player_id, full_save)",
        "rks_data_failed": "Failed to fetch game data",
        "rks_assembling": "Assembling template data (Phi3 + B27 = 30 songs)...",
        "rks_rendering": "Rendering score image via Playwright (Jinja2 + Chromium headless)...",
        "rks_render_complete": "Score image rendered: {path}",
        "rks_image_sent": "Score image sent to user",
        "rks_failed": "Score query process error",
        "rks_cleanup_temp": "Cleaned up temp file: {path}",
        "rks_cleanup_failed": "Failed to delete temp file: {error}",

        "admin_request": "Admin command request - user: {user_id}, platform: {platform}",
        "admin_no_password": "User did not provide admin password",
        "admin_wrong_password": "Admin password verification failed - user: {user_id}",
        "admin_auth_success": "Admin password verified - user: {user_id}",
        "admin_unknown_cmd": "Unknown admin command: {cmd}",

        "update_started": "Background resource update started - skip download: {skip}, user: {user_id}",
        "update_python_path": "Python interpreter: {path}",
        "update_script_dir": "phiTool script dir: {dir}",
        "update_unityPy_loaded": "UnityPy loaded, version: {ver}",
        "update_unityPy_install": "UnityPy not found, installing automatically...",
        "update_unityPy_installed": "UnityPy installed, version: {ver}",
        "update_unityPy_install_failed": "UnityPy auto-install failed",
        "update_clearing_dirs": "Clearing old resource output directories...",
        "update_dir_deleted": "Deleted directory: {dir}",
        "update_skip_download": "Skipping download, using local APK",
        "update_apk_found": "Found local APK: {path}",
        "update_apk_not_found": "Local APK not found",
        "update_downloading": "Downloading Phigros APK from TapTap...",
        "update_download_progress": "Download: {percent:.1f}% ({done_mb:.2f} / {total_mb:.2f} MB)",
        "update_download_complete": "APK download complete, size: {size_mb:.2f} MB",
        "update_extract_metadata": "Extracting APK metadata (avatar mapping, illustration names)...",
        "update_metadata_done": "Metadata extraction done, tmp.tsv generated",
        "update_extract_resources": "Extracting game resources (illustrations, avatars, charts, music)...",
        "update_resources_done": "Game resource extraction done",
        "update_complete": "Phigros resource update completed",
        "update_failed": "Resource update failed",
        "update_config_read": "Resource extraction config: {config}",
        "update_config_missing": "Config file missing or no TYPES section, using defaults",
        "update_unityParse_error": "UnityPy parse error: typetree.json may be incompatible with current APK",

        "data_fetch_summary": "Fetching summary (rankingScore, challengeModeRank)...",
        "data_fetch_b27": "Computing B27 data (Phi3 + Best27)...",
        "data_fetch_player_id": "Fetching player nickname...",
        "data_fetch_full_save": "Decrypting and downloading full cloud save...",
        "data_all_fetched": "All game data fetched",
        "data_fetch_failed": "Data fetch error",

        "terminate": "Plugin terminated",
    },
}


def get_msg(key, **kwargs):
    """获取本地化日志消息"""
    template = MESSAGES.get(LOCALE, MESSAGES["en"]).get(key, key)
    try:
        return template.format(**kwargs) if kwargs else template
    except KeyError as e:
        return template  # 格式化失败时返回原始模板


def get_locale():
    """获取当前语言"""
    return LOCALE
