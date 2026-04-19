from astrbot.api.event import filter, AstrMessageEvent
from astrbot.api.star import Context, Star, register
from astrbot.api import logger
from astrbot.api.message_components import Image

import asyncio
import json
import os
import sys
import logging
import qrcode
import tempfile
import time
import aiohttp
from pathlib import Path

# 将插件目录加入 sys.path，确保能导入同目录下的 log_messages 等模块
PLUGIN_DIR = os.path.dirname(os.path.abspath(__file__))
if PLUGIN_DIR not in sys.path:
    sys.path.insert(0, PLUGIN_DIR)

from log_messages import get_msg, get_locale

SESSIONS_FILE = os.path.join(PLUGIN_DIR, "sessions.json")


DEFAULT_ADMIN_PASSWORD = "4dM1n"

@register("phiTool", "Chnynnya", "用于管理Phigros游戏数据、进行查分等操作的插件", "1.3.0")
class PhiToolPlugin(Star):
    def __init__(self, context: Context, config: dict = None):
        super().__init__(context)
        self.config = config or {}
        self._apply_default_config()
        self._setup_phi_tool_logging()

    def _apply_default_config(self):
        if "admin_password" not in self.config or not self.config["admin_password"]:
            self.config["admin_password"] = DEFAULT_ADMIN_PASSWORD
            logger.info(f"[phiTool] {get_msg('init_default_password')}")

    def _setup_phi_tool_logging(self):
        sys.path.insert(0, os.path.join(PLUGIN_DIR, "phiTool", "script-py"))
        from log import init_console_logger
        init_console_logger("phiTool", level=logging.INFO)

    async def initialize(self):
        os.makedirs(PLUGIN_DIR, exist_ok=True)
        if not os.path.exists(SESSIONS_FILE):
            with open(SESSIONS_FILE, 'w', encoding='utf-8') as f:
                json.dump({}, f)
            logger.info(f"[phiTool] {get_msg('init_sessions_created')}")
        else:
            with open(SESSIONS_FILE, 'r', encoding='utf-8') as f:
                sessions = json.load(f)
            logger.info(f"[phiTool] {get_msg('init_sessions_loaded', count=len(sessions))}")

        self._check_playwright_browsers()
        logger.info(f"[phiTool] {get_msg('init_complete')} (语言: {get_locale()})")

    def _check_playwright_browsers(self):
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            logger.warning(f"[phiTool] {get_msg('init_playwright_missing_pkg')}")
            return

        try:
            async def _check():
                async with async_playwright() as p:
                    await p.chromium.launch(headless=True)
                    return True
            result = asyncio.get_event_loop().run_until_complete(_check())
            if result:
                logger.info(f"[phiTool] {get_msg('init_playwright_ok')}")
        except Exception as e:
            error_msg = str(e)
            if "Executable doesn't exist" in error_msg or "does not exist" in error_msg:
                import shutil
                pw_cmd = shutil.which("playwright")
                install_cmd = f"{pw_cmd} install chromium" if pw_cmd else "playwright install chromium"
                logger.warning(f"[phiTool] {get_msg('init_playwright_missing_browser')}")
                logger.warning(f"[phiTool] {get_msg('init_playwright_install_hint', cmd=install_cmd)}")
            else:
                logger.warning(f"[phiTool] {get_msg('init_playwright_check_failed', error=error_msg)}")

    @filter.command("h")
    async def help_cmd(self, event: AstrMessageEvent):
        help_text = """
phiTool 插件使用帮助：

/bindqr    - 获取 TapTap 登录二维码，绑定 Phigros 账号
/unbind    - 解除 Phigros 账号绑定
/rks       - 查询 B27 成绩图（Phi3 + Best27）
/h         - 显示此帮助信息

管理员命令请使用：/phiadmin <密码> help
        """.strip()
        yield event.plain_result(help_text)

    @filter.command("bindqr")
    async def bindqr(self, event: AstrMessageEvent):
        user_id = event.get_sender_id()
        platform = event.get_platform_id()
        logger.info(f"[phiTool] {get_msg('bind_request', user_id=user_id, platform=platform)}")

        qr_path = None
        qr_result = None

        try:
            logger.info(f"[phiTool] {get_msg('bind_fetching_qr')}")
            qr_result = await self._get_taptap_qr_login()

            if not qr_result or 'qrcode_url' not in qr_result:
                logger.error(f"[phiTool] {get_msg('bind_qr_failed')}")
                yield event.plain_result("获取登录二维码失败，请稍后重试")
                return

            url_prefix = qr_result['qrcode_url'][:50] if qr_result['qrcode_url'] else "unknown"
            logger.info(f"[phiTool] {get_msg('bind_qr_success', prefix=url_prefix)}")

            logger.info(f"[phiTool] {get_msg('bind_generating_qr')}")
            qr_path = await self._generate_qr_code(qr_result['qrcode_url'])
            if not qr_path:
                logger.error(f"[phiTool] {get_msg('bind_qr_generated', path='None')}")
                yield event.plain_result("生成二维码失败")
                return

            logger.info(f"[phiTool] {get_msg('bind_qr_generated', path=qr_path)}")

            yield event.plain_result("请使用 TapTap App 扫描下方二维码登录 Phigros 账号")
            yield event.image_result(qr_path)
            logger.info(f"[phiTool] {get_msg('bind_qr_send')}")

            await asyncio.sleep(1)

            logger.info(f"[phiTool] {get_msg('bind_waiting_scan', timeout=qr_result['expires_in'])}")
            session_token = await self._wait_for_login(
                qr_result['device_code'],
                qr_result['device_id'],
                qr_result['expires_in']
            )

            if session_token:
                logger.info(f"[phiTool] {get_msg('bind_login_success')} (用户: {user_id})")
                await self._save_session_token(user_id, session_token)
                logger.info(f"[phiTool] {get_msg('bind_token_saved')}")
                yield event.plain_result("登录成功！您的 Phigros 账号已绑定")
                logger.info(f"[phiTool] {get_msg('bind_complete')} (用户: {user_id})")
            else:
                logger.warning(f"[phiTool] {get_msg('bind_timeout')} (用户: {user_id})")
                yield event.plain_result("登录超时或被取消，请重新尝试")

        except Exception as e:
            logger.error(f"[phiTool] {get_msg('bind_failed')}: {str(e)}", exc_info=True)
            yield event.plain_result(f"绑定过程中发生错误: {str(e)}")
        finally:
            if qr_path and os.path.exists(qr_path):
                try:
                    os.remove(qr_path)
                    logger.debug(f"[phiTool] {get_msg('bind_cleanup_qr', path=qr_path)}")
                except Exception as e:
                    logger.warning(f"[phiTool] {get_msg('bind_cleanup_qr_failed', error=str(e))}")

    @filter.command("unbind")
    async def unbind(self, event: AstrMessageEvent):
        user_id = event.get_sender_id()
        platform = event.get_platform_id()
        logger.info(f"[phiTool] {get_msg('unbind_request', user_id=user_id, platform=platform)}")

        try:
            if not os.path.exists(SESSIONS_FILE):
                logger.warning(f"[phiTool] {get_msg('unbind_not_bound')} (用户: {user_id})")
                yield event.plain_result("您还未绑定任何 Phigros 账号")
                return

            with open(SESSIONS_FILE, 'r', encoding='utf-8') as f:
                sessions = json.load(f)

            if user_id not in sessions:
                logger.warning(f"[phiTool] {get_msg('unbind_not_bound')} (用户: {user_id})")
                yield event.plain_result("您还未绑定任何 Phigros 账号")
                return

            del sessions[user_id]

            with open(SESSIONS_FILE, 'w', encoding='utf-8') as f:
                json.dump(sessions, f, ensure_ascii=False, indent=2)

            logger.info(f"[phiTool] {get_msg('unbind_success')} (用户: {user_id})")
            yield event.plain_result("解绑成功！您的 Phigros 账号已解除绑定")

        except Exception as e:
            logger.error(f"[phiTool] {get_msg('unbind_failed')}: {str(e)}", exc_info=True)
            yield event.plain_result(f"解绑过程中发生错误: {str(e)}")

    @filter.command("rks")
    async def phgr(self, event: AstrMessageEvent):
        user_id = event.get_sender_id()
        platform = event.get_platform_id()
        logger.info(f"[phiTool] {get_msg('rks_request', user_id=user_id, platform=platform)}")

        png_path = None
        json_path = None
        try:
            session_token = await self._get_session_token(user_id)
            if not session_token:
                logger.warning(f"[phiTool] {get_msg('rks_not_bound')} (用户: {user_id})")
                yield event.plain_result("您还未绑定 Phigros 账号，请先使用 /bindqr 绑定")
                return

            logger.info(f"[phiTool] {get_msg('rks_fetching_data')}")
            yield event.plain_result("正在为您生成 B27 成绩图，请稍候...")
            logger.info(f"[phiTool] {get_msg('rks_prompt_sent')} (用户: {user_id})")

            data = await self._fetch_all_data(session_token)
            if not data:
                logger.error(f"[phiTool] {get_msg('rks_data_failed')} (用户: {user_id})")
                yield event.plain_result("获取游戏数据失败，请稍后重试")
                return

            logger.info(f"[phiTool] {get_msg('rks_data_fetched')} (用户: {user_id})")
            logger.info(f"[phiTool] {get_msg('rks_assembling')}")

            sys.path.insert(0, PLUGIN_DIR)
            from b27_data_assembler import assemble_b27_template_data_from_objects
            from b27_renderer import render_b27_image

            templates_dir = Path(PLUGIN_DIR) / "templates"
            static_dir = Path(PLUGIN_DIR) / "static"

            song_dir = self._get_illustration_blur_dir()
            avatar_dir = self._get_avatar_dir()
            img_dir = static_dir / "img"
            difficulty_path = Path(PLUGIN_DIR) / "phiTool" / "difficulty.tsv"
            metadata_dir = self._get_metadata_dir()

            template_data = assemble_b27_template_data_from_objects(
                data["b27_data"],
                data["summary"],
                data["player_id"],
                data["full_save"],
                song_dir,
                avatar_dir,
                img_dir,
                difficulty_path,
                metadata_dir,
            )

            logger.info(f"[phiTool] 模板数据组装完成，共 {len(template_data.get('phi_songs', [])) + len(template_data.get('b27_songs', []))} 首歌曲")

            temp_dir = Path(PLUGIN_DIR) / "temp"
            temp_dir.mkdir(parents=True, exist_ok=True)
            png_path = str(temp_dir / f"b27_{user_id}.png")
            json_path = str(temp_dir / f"b27_{user_id}.json")

            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(data["b27_data"], f, ensure_ascii=False, indent=2)

            logger.info(f"[phiTool] {get_msg('rks_rendering')}")
            await render_b27_image(template_data, templates_dir, static_dir, avatar_dir, song_dir, png_path)
            logger.info(f"[phiTool] {get_msg('rks_render_complete', path=png_path)}")

            yield event.plain_result("您的 B27 成绩图已生成")
            yield event.image_result(png_path)
            logger.info(f"[phiTool] {get_msg('rks_image_sent')} (用户: {user_id})")

        except Exception as e:
            logger.error(f"[phiTool] {get_msg('rks_failed')}: {str(e)}", exc_info=True)
            yield event.plain_result(f"查分过程中发生错误: {str(e)}")
        finally:
            for path in [png_path, json_path]:
                if path and os.path.exists(path):
                    await asyncio.sleep(5)
                    try:
                        os.remove(path)
                        logger.debug(f"[phiTool] {get_msg('rks_cleanup_temp', path=path)}")
                    except Exception as e:
                        logger.warning(f"[phiTool] {get_msg('rks_cleanup_failed', error=str(e))}")

    @filter.command("phiadmin")
    async def phiadmin(self, event: AstrMessageEvent):
        user_id = event.get_sender_id()
        platform = event.get_platform_id()
        logger.info(f"[phiTool] {get_msg('admin_request', user_id=user_id, platform=platform)}")

        try:
            message = event.message_str.strip()
            parts = message.split()

            if len(parts) < 2:
                logger.warning(f"[phiTool] {get_msg('admin_no_password')} (用户: {user_id})")
                yield event.plain_result("管理员命令，请使用 /phiadmin <password> help 查看帮助，password 请通过插件配置获取或更改")
                return

            password = parts[1]

            if not self._check_admin_password(password):
                logger.warning(f"[phiTool] {get_msg('admin_wrong_password', user_id=user_id)}")
                yield event.plain_result("密码错误！")
                return

            logger.info(f"[phiTool] {get_msg('admin_auth_success', user_id=user_id)}")

            if len(parts) < 3:
                command = "help"
            else:
                command = parts[2].lower()

            async for result in self._handle_admin_command(event, command, parts[3:]):
                yield result

        except Exception as e:
            logger.error(f"[phiTool] 管理员命令执行失败: {str(e)}", exc_info=True)
            yield event.plain_result(f"管理员命令执行失败: {str(e)}")

    def _check_admin_password(self, password: str) -> bool:
        admin_pwd = self.config.get("admin_password", DEFAULT_ADMIN_PASSWORD)
        return password == admin_pwd

    async def _handle_admin_command(self, event: AstrMessageEvent, command: str, args: list):
        user_id = event.get_sender_id()

        if command == "help":
            help_text = """
PhiTool 管理员命令帮助：

/phiadmin <password> help              - 显示此帮助信息
/phiadmin <password> status           - 查看插件状态
/phiadmin <password> list_users       - 列出所有绑定的用户
/phiadmin <password> clear_users      - 清空所有绑定用户
/phiadmin <password> reload           - 重载插件配置
/phiadmin <password> update           - 从TapTap下载并提取Phigros资源
            """.strip()
            yield event.plain_result(help_text)

        elif command == "status":
            yield event.plain_result("PhiTool 插件运行正常")
            yield event.plain_result(f"管理员密码: {self.config.get('admin_password', '未设置')}")

            if os.path.exists(SESSIONS_FILE):
                with open(SESSIONS_FILE, 'r', encoding='utf-8') as f:
                    sessions = json.load(f)
                yield event.plain_result(f"已绑定用户数: {len(sessions)}")
            else:
                yield event.plain_result("已绑定用户数: 0")

        elif command == "list_users":
            if os.path.exists(SESSIONS_FILE):
                with open(SESSIONS_FILE, 'r', encoding='utf-8') as f:
                    sessions = json.load(f)

            if not sessions:
                yield event.plain_result("暂无绑定用户")
                return

            user_list = "\n".join([f"  • {uid}" for uid in sessions.keys()])
            yield event.plain_result(f"已绑定用户列表 ({len(sessions)}):\n{user_list}")

        elif command == "clear_users":
            if os.path.exists(SESSIONS_FILE):
                os.remove(SESSIONS_FILE)
                logger.info(f"[phiTool] 管理员 {user_id} 清空了所有绑定用户")
                yield event.plain_result("已清空所有绑定用户")
            else:
                yield event.plain_result("没有绑定用户可清空")

        elif command == "reload":
            self._apply_default_config()
            logger.info(f"[phiTool] 管理员 {user_id} 重新加载了配置")
            yield event.plain_result("配置已重新加载")

        elif command == "update":
            skip_download = len(args) > 0 and args[0] == "--skip-download"

            yield event.plain_result("开始更新 Phigros 资源...")
            if skip_download:
                yield event.plain_result("跳过下载环节，直接提取资源...")
            else:
                yield event.plain_result("这可能需要一些时间，请耐心等待...")
            yield event.plain_result("操作已在后台执行，不会影响机器人正常使用")

            logger.info(f"[phiTool] {get_msg('update_started', skip=skip_download, user_id=user_id)}")
            import asyncio
            asyncio.create_task(self._update_phigros_resources_async(event, skip_download, user_id))

        else:
            logger.warning(f"[phiTool] {get_msg('admin_unknown_cmd', cmd=command)}")
            yield event.plain_result(f"未知命令: {command}")
            yield event.plain_result("使用 /phiadmin <password> help 查看可用命令")

    async def _update_phigros_resources_async(self, event, skip_download=False, user_id=None):
        peer_id = None
        if hasattr(event, 'sender_id'):
            peer_id = str(event.sender_id)
        elif hasattr(event, 'user_id'):
            peer_id = str(event.user_id)
        elif hasattr(event, 'sender') and hasattr(event.sender, 'id'):
            peer_id = str(event.sender.id)
        elif hasattr(event, 'get_sender_id'):
            peer_id = str(event.get_sender_id())
        else:
            peer_id = str(user_id) if user_id else "unknown"

        async def send_progress(msg):
            try:
                from astrbot.api.event import MessageChain

                if hasattr(event, 'unified_msg_origin'):
                    umo = event.unified_msg_origin
                    message_chain = MessageChain().message(msg)
                    await self.context.send_message(umo, message_chain)
                elif hasattr(event, 'send'):
                    await event.send([Plain(msg)])
                else:
                    logger.warning(f"[phiTool] 无法确定会话，跳过发送消息: {msg}")
            except Exception as send_e:
                logger.error(f"[phiTool] 发送消息失败: {send_e}")

        try:
            import asyncio

            def sync_update():
                return self._update_phigros_resources_sync(skip_download)

            messages = await asyncio.to_thread(sync_update)

            for msg in messages:
                await send_progress(msg)
            logger.info(f"[phiTool] 管理员 {user_id} 完成资源更新")
        except Exception as e:
            logger.error(f"[phiTool] {get_msg('update_failed')}: {str(e)}", exc_info=True)
            await send_progress(f"资源更新失败: {str(e)}")

    def _update_phigros_resources_sync(self, skip_download=False):
        messages = []

        phi_tool_dir = os.path.join(PLUGIN_DIR, "phiTool")
        script_dir = os.path.join(phi_tool_dir, "script-py")

        logger.info(f"[phiTool] {get_msg('update_python_path', path=sys.executable)}")
        logger.info(f"[phiTool] {get_msg('update_script_dir', dir=script_dir)}")

        sys.path.insert(0, script_dir)

        try:
            import UnityPy
            logger.info(f"[phiTool] {get_msg('update_unityPy_loaded', ver=UnityPy.__version__)}")
        except ImportError as e:
            logger.error(f"[phiTool] UnityPy 导入失败: {e}")
            logger.info(f"[phiTool] {get_msg('update_unityPy_install')}")
            import subprocess
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", "unitypy"])
                import UnityPy
                logger.info(f"[phiTool] {get_msg('update_unityPy_installed', ver=UnityPy.__version__)}")
            except Exception as install_e:
                logger.error(f"[phiTool] {get_msg('update_unityPy_install_failed')}: {install_e}")
                raise

        modules_to_reload = ["main", "log", "gameInformation", "resource", "taptap", "taptap_login"]
        for mod in modules_to_reload:
            if mod in sys.modules:
                del sys.modules[mod]

        from main import (
            download_apk,
            extract_metadata,
            extract_resources,
            OUTPUT_DIR,
            METADATA_DIR,
            AVATAR_DIR,
            CHART_DIR,
            ILLUSTRATION_DIR,
            ILLUSTRATION_BLUR_DIR,
            ILLUSTRATION_LOWRES_DIR,
            MUSIC_DIR
        )
        from log import init_console_logger

        internal_logger = init_console_logger()

        logger.info(f"[phiTool] {get_msg('update_clearing_dirs')}")
        output_dirs = [
            OUTPUT_DIR,
            METADATA_DIR,
            AVATAR_DIR,
            CHART_DIR,
            ILLUSTRATION_DIR,
            ILLUSTRATION_BLUR_DIR,
            ILLUSTRATION_LOWRES_DIR,
            MUSIC_DIR
        ]

        for dir_path in output_dirs:
            if os.path.exists(dir_path):
                import shutil
                logger.info(f"[phiTool] {get_msg('update_dir_deleted', dir=dir_path)}")
                shutil.rmtree(dir_path)

        apk_path = None
        phigros_dir = os.path.join(phi_tool_dir, "phigros")

        if skip_download:
            logger.info(f"[phiTool] {get_msg('update_skip_download')}")
            if os.path.exists(phigros_dir):
                apk_files = [f for f in os.listdir(phigros_dir) if f.endswith('.apk')]
                if apk_files:
                    apk_path = os.path.join(phigros_dir, apk_files[0])
                    logger.info(f"[phiTool] {get_msg('update_apk_found', path=apk_path)}")
                else:
                    raise Exception(get_msg('update_apk_not_found'))
            else:
                raise Exception(get_msg('update_apk_not_found'))
        else:
            logger.info(f"[phiTool] {get_msg('update_downloading')}")

            last_progress_time = time.time()
            last_progress_percent = 0

            def progress_callback(percent, downloaded_mb, total_mb):
                nonlocal last_progress_time, last_progress_percent
                current_time = time.time()
                if current_time - last_progress_time >= 10 or percent - last_progress_percent >= 10:
                    last_progress_time = current_time
                    last_progress_percent = percent
                    logger.info(f"[phiTool] {get_msg('update_download_progress', percent=percent, done_mb=downloaded_mb, total_mb=total_mb)}")

            apk_path = self._download_apk_with_progress_sync(internal_logger, progress_callback)

            if not apk_path:
                raise Exception("APK 下载失败")

            logger.info(f"[phiTool] {get_msg('update_download_complete', size_mb=os.path.getsize(apk_path) / (1024*1024))}")
            messages.append("APK 下载完成，开始提取资源...")

        logger.info(f"[phiTool] {get_msg('update_extract_metadata')}")
        config_path = os.path.join(script_dir, "config.ini")
        config = None
        if os.path.exists(config_path):
            from configparser import ConfigParser
            config_parser = ConfigParser()
            config_parser.read(config_path, "utf8")
            if "TYPES" in config_parser.sections():
                types = config_parser["TYPES"]
                update_section = config_parser["UPDATE"] if "UPDATE" in config_parser.sections() else None
                config = {
                    "avatar": types.getboolean("avatar"),
                    "chart": types.getboolean("Chart"),
                    "illustrationBlur": types.getboolean("IllustrationBlur"),
                    "illustrationLowRes": types.getboolean("IllustrationLowRes"),
                    "illustration": types.getboolean("Illustration"),
                    "music": types.getboolean("music"),
                    "UPDATE": {
                        "main_story": update_section.getint("main_story") if update_section else 0,
                        "side_story": update_section.getint("side_story") if update_section else 0,
                        "other_song": update_section.getint("other_song") if update_section else 0
                    }
                }
                logger.info(f"[phiTool] {get_msg('update_config_read', config=config)}")
            else:
                logger.warning(f"[phiTool] {get_msg('update_config_missing')}")
        else:
            logger.warning(f"[phiTool] {get_msg('update_config_missing')}")

        try:
            extract_metadata(apk_path, internal_logger, config)
            logger.info(f"[phiTool] {get_msg('update_metadata_done')}")
        except ValueError as e:
            if "Expected to read" in str(e):
                logger.error(f"[phiTool] {get_msg('update_unityParse_error')}")
                logger.error(f"[phiTool] 详细错误: {e}")
                raise Exception(f"资源解析失败: typetree.json 与当前 APK 版本不兼容，请更新 typetree.json 或使用兼容的 UnityPy 版本")
            raise

        logger.info(f"[phiTool] {get_msg('update_extract_resources')}")
        extract_resources(apk_path, internal_logger, config)
        logger.info(f"[phiTool] {get_msg('update_resources_done')}")

        messages.append("Phigros 资源更新完成！")
        logger.info(f"[phiTool] {get_msg('update_complete')}")
        return messages

    def _download_apk_with_progress_sync(self, internal_logger, progress_callback):
        import requests

        from taptap import get_download_url

        internal_logger.info("获取下载链接...")
        info = get_download_url()

        internal_logger.info(f"版本: {info['version']}")
        internal_logger.info(f"文件: {info['apk_name']}")
        internal_logger.info(f"大小: {info['size'] / (1024 * 1024):.2f} MB")

        phigros_dir = os.path.join(PLUGIN_DIR, "phiTool", "phigros")
        save_path = os.path.join(phigros_dir, info["apk_name"])
        os.makedirs(phigros_dir, exist_ok=True)

        internal_logger.info("开始下载...")
        try:
            response = requests.get(info["url"], stream=True, timeout=300)
            response.raise_for_status()

            total_size = int(response.headers.get('content-length', info['size']))
            downloaded_size = 0
            chunk_size = 1024 * 1024 * 10

            with open(save_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=chunk_size):
                    if chunk:
                        f.write(chunk)
                        downloaded_size += len(chunk)
                        percent = min(downloaded_size / total_size * 100, 100)
                        downloaded_mb = downloaded_size / (1024 * 1024)
                        total_mb = total_size / (1024 * 1024)

                        progress_callback(percent, downloaded_mb, total_mb)

            if os.path.exists(save_path):
                file_size = os.path.getsize(save_path)
                internal_logger.info(f"下载完成，文件大小: {file_size / (1024 * 1024):.2f} MB")
                return save_path
            else:
                internal_logger.error("下载完成但文件不存在")
                return None
        except Exception as e:
            internal_logger.error(f"下载失败: {e}")
            logger.error(f"[phiTool] 下载异常详情: {str(e)}", exc_info=True)
            if os.path.exists(save_path):
                os.remove(save_path)
            return None

    async def _get_taptap_qr_login(self):
        sys.path.insert(0, os.path.join(PLUGIN_DIR, "phiTool", "script-py"))
        from taptap_login import request_device_code

        async with aiohttp.ClientSession() as session:
            result, device_id = await request_device_code(session)
            if result.get('success'):
                data = result.get('data', {})
                return {
                    'qrcode_url': data.get('qrcode_url'),
                    'device_code': data.get('device_code'),
                    'device_id': device_id,
                    'expires_in': data.get('expires_in', 300)
                }
        return None

    async def _generate_qr_code(self, url):
        try:
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=4,
            )
            qr.add_data(url)
            qr.make(fit=True)

            img = qr.make_image(fill_color='black', back_color='white')

            with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as f:
                temp_path = f.name

            img.save(temp_path)
            return temp_path
        except Exception as e:
            logger.error(f"[phiTool] 生成二维码失败: {e}")
            return None

    async def _wait_for_login(self, device_code, device_id, expires_in):
        sys.path.insert(0, os.path.join(PLUGIN_DIR, "phiTool", "script-py"))
        from taptap_login import check_token_status, get_profile, exchange_session_token

        async with aiohttp.ClientSession() as session:
            start_time = time.time()
            poll_count = 0

            while time.time() - start_time < expires_in:
                await asyncio.sleep(2)
                poll_count += 1

                if poll_count % 5 == 0:
                    elapsed = int(time.time() - start_time)
                    remaining = max(0, expires_in - elapsed)
                    logger.debug(f"[phiTool] 轮询登录状态中，已等待 {elapsed} 秒，剩余 {remaining} 秒")

                result = await check_token_status(session, device_code, device_id)

                if result.get('success'):
                    logger.info("[phiTool] 用户已扫码登录，正在获取 sessionToken...")
                    token_data = result["data"]
                    profile = await get_profile(session, token_data)
                    session_token = await exchange_session_token(session, profile, token_data)
                    return session_token

                data = result.get("data", {})
                error = data.get("error")
                if error and error not in ["authorization_pending", "authorization_waiting"]:
                    logger.warning(f"[phiTool] 登录失败: {error}")
                    return None

            logger.info(f"[phiTool] 登录超时，二维码已过期")
            return None

    async def _save_session_token(self, user_id, session_token):
        try:
            if os.path.exists(SESSIONS_FILE):
                with open(SESSIONS_FILE, 'r', encoding='utf-8') as f:
                    sessions = json.load(f)
            else:
                sessions = {}

            sessions[user_id] = session_token

            with open(SESSIONS_FILE, 'w', encoding='utf-8') as f:
                json.dump(sessions, f, ensure_ascii=False, indent=2)

            logger.debug(f"[phiTool] sessionToken 已保存到 {SESSIONS_FILE}")
        except Exception as e:
            logger.error(f"[phiTool] 保存 sessionToken 失败: {e}")
            raise

    async def _get_session_token(self, user_id):
        try:
            if os.path.exists(SESSIONS_FILE):
                with open(SESSIONS_FILE, 'r', encoding='utf-8') as f:
                    sessions = json.load(f)
                    return sessions.get(user_id)
            return None
        except Exception as e:
            logger.error(f"[phiTool] 获取 sessionToken 失败: {e}")
            return None

    async def _fetch_all_data(self, session_token):
        sys.path.insert(0, os.path.join(PLUGIN_DIR, "phiTool", "script-py"))
        from PhigrosLibrary import B19Class

        difficulty_path = os.path.join(PLUGIN_DIR, "phiTool", "difficulty.tsv")

        timeout = aiohttp.ClientTimeout(total=120, connect=60, sock_read=60)
        connector = aiohttp.TCPConnector(
            limit=5,
            force_close=True,
            enable_cleanup_closed=True,
        )
        max_retries = 3

        for attempt in range(1, max_retries + 1):
            try:
                async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
                    logger.debug(f"[phiTool] {get_msg('data_fetch_summary')} (尝试 {attempt}/{max_retries})")
                    b19 = B19Class(session)
                    b19.read_difficulty(difficulty_path)

                    summary = await b19.get_summary(session_token)
                    url = summary["url"]

                    logger.debug(f"[phiTool] {get_msg('data_fetch_b27')}")
                    b27_data = await b19.get_b27(url)

                    logger.debug(f"[phiTool] {get_msg('data_fetch_player_id')}")
                    player_id = await b19.get_playerId(session_token)

                    logger.debug(f"[phiTool] {get_msg('data_fetch_full_save')}")
                    full_save = await b19.get_full_save(url)

                    logger.info(f"[phiTool] {get_msg('data_all_fetched')}")
                    return {
                        "b27_data": b27_data,
                        "summary": summary,
                        "player_id": player_id,
                        "full_save": full_save,
                    }
            except (aiohttp.ClientConnectionError, aiohttp.ClientOSError, asyncio.TimeoutError) as e:
                if attempt < max_retries:
                    wait_time = attempt * 3
                    logger.warning(f"[phiTool] 网络请求失败，将在 {wait_time} 秒后重试 ({attempt}/{max_retries}): {e}")
                    await asyncio.sleep(wait_time)
                else:
                    logger.error(f"[phiTool] 网络请求失败，已重试 {max_retries} 次: {e}")
                    raise

        return None

    def _get_illustration_blur_dir(self):
        sys.path.insert(0, os.path.join(PLUGIN_DIR, "phiTool", "script-py"))
        from main import ILLUSTRATION_BLUR_DIR
        return Path(ILLUSTRATION_BLUR_DIR)

    def _get_avatar_dir(self):
        sys.path.insert(0, os.path.join(PLUGIN_DIR, "phiTool", "script-py"))
        from main import AVATAR_DIR
        return Path(AVATAR_DIR)

    def _get_metadata_dir(self):
        sys.path.insert(0, os.path.join(PLUGIN_DIR, "phiTool", "script-py"))
        from main import OUTPUT_DIR
        return Path(OUTPUT_DIR) / "metadata"

    async def terminate(self):
        logger.info(f"[phiTool] {get_msg('terminate')}")
