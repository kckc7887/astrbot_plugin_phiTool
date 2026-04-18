from astrbot.api.event import filter, AstrMessageEvent
from astrbot.api.star import Context, Star, register
from astrbot.api import logger
from astrbot.api.message_components import Image

import asyncio
import json
import os
import qrcode
import tempfile
import time
import sys
import aiohttp
from pathlib import Path

PLUGIN_DIR = os.path.dirname(os.path.abspath(__file__))
SESSIONS_FILE = os.path.join(PLUGIN_DIR, "sessions.json")


DEFAULT_ADMIN_PASSWORD = "4dM1n"

@register("phiTool", "Chnynnya", "用于管理Phigros游戏数据、进行查分等操作的插件", "1.3.0")
class PhiToolPlugin(Star):
    def __init__(self, context: Context, config: dict = None):
        super().__init__(context)
        self.config = config or {}
        self._apply_default_config()
        self._setup_phi_tool_logging()
        logger.info(f"[phiTool] 插件配置已加载: {list(self.config.keys())}")

    def _apply_default_config(self):
        """应用默认配置"""
        if "admin_password" not in self.config or not self.config["admin_password"]:
            self.config["admin_password"] = DEFAULT_ADMIN_PASSWORD
            logger.info(f"[phiTool] 使用默认管理员密码")

    def _setup_phi_tool_logging(self):
        """配置 phiTool 日志输出到控制台"""
        sys.path.insert(0, os.path.join(PLUGIN_DIR, "phiTool", "script-py"))
        from log import init_console_logger
        init_console_logger("phiTool", level=logging.INFO)

    async def initialize(self):
        """插件初始化方法"""
        os.makedirs(PLUGIN_DIR, exist_ok=True)
        if not os.path.exists(SESSIONS_FILE):
            with open(SESSIONS_FILE, 'w', encoding='utf-8') as f:
                json.dump({}, f)
        logger.info("[phiTool] 插件初始化完成，已加载 sessions.json")

    @filter.command("bindqr")
    async def bindqr(self, event: AstrMessageEvent):
        """获取 TapTap 登录二维码，绑定账号"""
        user_id = event.get_sender_id()
        platform = event.get_platform_id()
        logger.info(f"[phiTool] 用户 {user_id} ({platform}) 发起绑定请求")
        
        qr_path = None
        qr_result = None

        try:
            logger.info("[phiTool] 正在获取 TapTap 登录二维码...")
            qr_result = await self._get_taptap_qr_login()
            
            if not qr_result or 'qrcode_url' not in qr_result:
                logger.error("[phiTool] 获取登录二维码失败")
                yield event.plain_result("获取登录二维码失败，请稍后重试")
                return

            logger.info(f"[phiTool] 获取二维码成功: {qr_result['qrcode_url'][:50]}...")

            logger.info("[phiTool] 正在生成二维码图片...")
            qr_path = await self._generate_qr_code(qr_result['qrcode_url'])
            if not qr_path:
                logger.error("[phiTool] 生成二维码图片失败")
                yield event.plain_result("生成二维码失败")
                return

            logger.info(f"[phiTool] 二维码图片已生成: {qr_path}")

            yield event.plain_result("请使用 TapTap App 扫描下方二维码登录 Phigros 账号")
            yield event.image_result(qr_path)
            logger.info("[phiTool] 二维码图片已发送")

            await asyncio.sleep(1)

            logger.info(f"[phiTool] 等待用户扫码登录，超时时间: {qr_result['expires_in']} 秒")
            session_token = await self._wait_for_login(
                qr_result['device_code'],
                qr_result['device_id'],
                qr_result['expires_in']
            )

            if session_token:
                logger.info(f"[phiTool] 用户 {user_id} 登录成功")
                await self._save_session_token(user_id, session_token)
                yield event.plain_result("登录成功！您的 Phigros 账号已绑定")
                logger.info(f"[phiTool] 用户 {user_id} sessionToken 已保存")
            else:
                logger.warning(f"[phiTool] 用户 {user_id} 登录超时或被取消")
                yield event.plain_result("登录超时或被取消，请重新尝试")

        except Exception as e:
            logger.error(f"[phiTool] bindqr 执行失败: {str(e)}", exc_info=True)
            yield event.plain_result(f"绑定过程中发生错误: {str(e)}")
        finally:
            if qr_path and os.path.exists(qr_path):
                try:
                    os.remove(qr_path)
                    logger.debug(f"[phiTool] 临时二维码图片已删除: {qr_path}")
                except Exception as e:
                    logger.warning(f"[phiTool] 删除临时二维码失败: {e}")

    @filter.command("unbind")
    async def unbind(self, event: AstrMessageEvent):
        """解除 Phigros 账号绑定"""
        user_id = event.get_sender_id()
        platform = event.get_platform_id()
        logger.info(f"[phiTool] 用户 {user_id} ({platform}) 发起解绑请求")

        try:
            if not os.path.exists(SESSIONS_FILE):
                logger.warning(f"[phiTool] 用户 {user_id} 未绑定任何账号")
                yield event.plain_result("您还未绑定任何 Phigros 账号")
                return

            with open(SESSIONS_FILE, 'r', encoding='utf-8') as f:
                sessions = json.load(f)

            if user_id not in sessions:
                logger.warning(f"[phiTool] 用户 {user_id} 未绑定任何账号")
                yield event.plain_result("您还未绑定任何 Phigros 账号")
                return

            del sessions[user_id]

            with open(SESSIONS_FILE, 'w', encoding='utf-8') as f:
                json.dump(sessions, f, ensure_ascii=False, indent=2)

            logger.info(f"[phiTool] 用户 {user_id} 解绑成功")
            yield event.plain_result("解绑成功！您的 Phigros 账号已解除绑定")

        except Exception as e:
            logger.error(f"[phiTool] unbind 执行失败: {str(e)}", exc_info=True)
            yield event.plain_result(f"解绑过程中发生错误: {str(e)}")

    @filter.command("rks")
    async def phgr(self, event: AstrMessageEvent):
        """获取用户的 B27 成绩图"""
        user_id = event.get_sender_id()
        platform = event.get_platform_id()
        logger.info(f"[phiTool] 用户 {user_id} ({platform}) 发起查分请求")

        png_path = None
        json_path = None
        try:
            session_token = await self._get_session_token(user_id)
            if not session_token:
                logger.warning(f"[phiTool] 用户 {user_id} 未绑定账号")
                yield event.plain_result("您还未绑定 Phigros 账号，请先使用 /bindqr 绑定")
                return

            logger.info(f"[phiTool] 正在获取用户 {user_id} 的游戏数据...")

            yield event.plain_result("正在为您生成 B27 成绩图，请稍候...")

            data = await self._fetch_all_data(session_token)
            if not data:
                logger.error(f"[phiTool] 获取用户 {user_id} 的游戏数据失败")
                yield event.plain_result("获取游戏数据失败，请稍后重试")
                return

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

            temp_dir = Path(PLUGIN_DIR) / "temp"
            temp_dir.mkdir(parents=True, exist_ok=True)
            png_path = str(temp_dir / f"b27_{user_id}.png")
            json_path = str(temp_dir / f"b27_{user_id}.json")

            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(data["b27_data"], f, ensure_ascii=False, indent=2)

            logger.info(f"[phiTool] 正在渲染成绩图...")
            await render_b27_image(template_data, templates_dir, static_dir, avatar_dir, song_dir, png_path)
            logger.info(f"[phiTool] 成绩图已生成: {png_path}")

            yield event.plain_result("您的 B27 成绩图已生成")
            yield event.image_result(png_path)

        except Exception as e:
            logger.error(f"[phiTool] phgr 执行失败: {str(e)}", exc_info=True)
            yield event.plain_result(f"查分过程中发生错误: {str(e)}")
        finally:
            for path in [png_path, json_path]:
                if path and os.path.exists(path):
                    await asyncio.sleep(5)
                    try:
                        os.remove(path)
                        logger.debug(f"[phiTool] 临时文件已删除: {path}")
                    except Exception as e:
                        logger.warning(f"[phiTool] 删除临时文件失败: {e}")

    @filter.command("phiadmin")
    async def phiadmin(self, event: AstrMessageEvent):
        """管理员命令（需要密码验证）"""
        user_id = event.get_sender_id()
        platform = event.get_platform_id()
        logger.info(f"[phiTool] 用户 {user_id} ({platform}) 尝试使用管理员命令")

        try:
            message = event.message_str.strip()
            parts = message.split()
            
            if len(parts) < 2:
                yield event.plain_result("管理员命令，请使用 /phiadmin <password> help 查看帮助，password 请通过插件配置获取或更改")
                return

            password = parts[1]
            
            if not self._check_admin_password(password):
                logger.warning(f"[phiTool] 用户 {user_id} 管理员密码验证失败")
                yield event.plain_result("密码错误！")
                return

            logger.info(f"[phiTool] 用户 {user_id} 管理员密码验证成功")

            if len(parts) < 3:
                command = "help"
            else:
                command = parts[2].lower()

            async for result in self._handle_admin_command(event, command, parts[3:]):
                yield result

        except Exception as e:
            logger.error(f"[phiTool] phiadmin 执行失败: {str(e)}", exc_info=True)
            yield event.plain_result(f"管理员命令执行失败: {str(e)}")

    def _check_admin_password(self, password: str) -> bool:
        """验证管理员密码"""
        admin_pwd = self.config.get("admin_password", DEFAULT_ADMIN_PASSWORD)
        return password == admin_pwd

    async def _handle_admin_command(self, event: AstrMessageEvent, command: str, args: list):
        """处理管理员命令"""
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
            
            import asyncio
            asyncio.create_task(self._update_phigros_resources_async(event, skip_download, user_id))

        else:
            yield event.plain_result(f"未知命令: {command}")
            yield event.plain_result("使用 /phiadmin <password> help 查看可用命令")

    async def _update_phigros_resources_async(self, event, skip_download=False, user_id=None):
        """异步执行资源更新（后台任务）"""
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
            logger.error(f"[phiTool] 资源更新失败: {str(e)}", exc_info=True)
            await send_progress(f"资源更新失败: {str(e)}")

    def _update_phigros_resources_sync(self, skip_download=False):
        """同步版本：下载并提取 Phigros 游戏资源"""
        messages = []
        
        phi_tool_dir = os.path.join(PLUGIN_DIR, "phiTool")
        script_dir = os.path.join(phi_tool_dir, "script-py")
        
        logger.info(f"[phiTool] Python 路径: {sys.executable}")
        logger.info(f"[phiTool] 脚本目录: {script_dir}")
        
        sys.path.insert(0, script_dir)
        
        try:
            import UnityPy
            logger.info(f"[phiTool] UnityPy 版本: {UnityPy.__version__}")
        except ImportError as e:
            logger.error(f"[phiTool] UnityPy 导入失败: {e}")
            logger.info("[phiTool] 尝试自动安装依赖...")
            import subprocess
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", "unitypy"])
                import UnityPy
                logger.info(f"[phiTool] UnityPy 安装成功，版本: {UnityPy.__version__}")
            except Exception as install_e:
                logger.error(f"[phiTool] 自动安装失败: {install_e}")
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
                logger.info(f"[phiTool] 删除已存在的目录: {dir_path}")
                shutil.rmtree(dir_path)
        
        apk_path = None
        phigros_dir = os.path.join(phi_tool_dir, "phigros")
        
        if skip_download:
            logger.info("[phiTool] 跳过下载环节")
            if os.path.exists(phigros_dir):
                apk_files = [f for f in os.listdir(phigros_dir) if f.endswith('.apk')]
                if apk_files:
                    apk_path = os.path.join(phigros_dir, apk_files[0])
                    logger.info(f"[phiTool] 找到已存在的 APK: {apk_path}")
                else:
                    raise Exception("未找到已下载的 APK 文件，请先运行完整更新")
            else:
                raise Exception("phigros 目录不存在，请先运行完整更新")
        else:
            logger.info("[phiTool] 开始下载 APK...")
            
            last_progress_time = time.time()
            last_progress_percent = 0
            
            def progress_callback(percent, downloaded_mb, total_mb):
                nonlocal last_progress_time, last_progress_percent
                current_time = time.time()
                if current_time - last_progress_time >= 10 or percent - last_progress_percent >= 10:
                    last_progress_time = current_time
                    last_progress_percent = percent
                    progress_msg = f"下载进度: {percent:.1f}% ({downloaded_mb:.2f} / {total_mb:.2f} MB)"
                    logger.info(f"[phiTool] {progress_msg}")
            
            apk_path = self._download_apk_with_progress_sync(internal_logger, progress_callback)
            
            if not apk_path:
                raise Exception("APK 下载失败")
            
            logger.info("[phiTool] APK 下载完成")
            messages.append("APK 下载完成，开始提取资源...")
        
        logger.info("[phiTool] 开始提取元数据...")
        config_path = os.path.join(script_dir, "config.ini")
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
                logger.info(f"[phiTool] 读取配置成功: {config}")
            else:
                logger.warning("[phiTool] 配置文件中未找到 TYPES section，使用默认配置")
                config = None
        else:
            logger.warning("[phiTool] 配置文件不存在，使用默认配置")
            config = None
        
        try:
            extract_metadata(apk_path, internal_logger, config)
            logger.info("[phiTool] 元数据提取完成")
        except ValueError as e:
            if "Expected to read" in str(e):
                logger.error(f"[phiTool] UnityPy 解析错误: {e}")
                logger.error("[phiTool] 可能原因: typetree.json 与 APK 版本不兼容")
                raise Exception(f"资源解析失败: typetree.json 与当前 APK 版本不兼容，请更新 typetree.json 或使用兼容的 UnityPy 版本")
            raise
        
        logger.info("[phiTool] 开始提取资源...")
        extract_resources(apk_path, internal_logger, config)
        logger.info("[phiTool] 资源提取完成")
        
        messages.append("Phigros 资源更新完成！")
        return messages

    def _download_apk_with_progress_sync(self, internal_logger, progress_callback):
        """同步版本：带进度回调的 APK 下载"""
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
        """调用 TapTap 登录接口获取二维码"""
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
        """生成二维码图片并返回临时路径"""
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
        """轮询等待用户登录"""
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
        """保存 sessionToken 到 sessions.json"""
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
        """获取用户的 sessionToken"""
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
        """获取所有游戏数据（b27、summary、player_id、full_save）"""
        sys.path.insert(0, os.path.join(PLUGIN_DIR, "phiTool", "script-py"))
        from PhigrosLibrary import B19Class

        difficulty_path = os.path.join(PLUGIN_DIR, "phiTool", "difficulty.tsv")

        async with aiohttp.ClientSession() as session:
            b19 = B19Class(session)
            b19.read_difficulty(difficulty_path)

            summary = await b19.get_summary(session_token)
            url = summary["url"]

            b27_data = await b19.get_b27(url)
            player_id = await b19.get_playerId(session_token)
            full_save = await b19.get_full_save(url)

            return {
                "b27_data": b27_data,
                "summary": summary,
                "player_id": player_id,
                "full_save": full_save,
            }

    def _get_illustration_blur_dir(self):
        """获取曲绘模糊图目录路径"""
        sys.path.insert(0, os.path.join(PLUGIN_DIR, "phiTool", "script-py"))
        from main import ILLUSTRATION_BLUR_DIR
        return Path(ILLUSTRATION_BLUR_DIR)

    def _get_avatar_dir(self):
        """获取头像目录路径"""
        sys.path.insert(0, os.path.join(PLUGIN_DIR, "phiTool", "script-py"))
        from main import AVATAR_DIR
        return Path(AVATAR_DIR)

    def _get_metadata_dir(self):
        """获取元数据目录路径（包含 tmp.tsv）"""
        sys.path.insert(0, os.path.join(PLUGIN_DIR, "phiTool", "script-py"))
        from main import OUTPUT_DIR
        return Path(OUTPUT_DIR) / "metadata"

    async def terminate(self):
        """插件销毁方法"""
        logger.info("[phiTool] 插件已停用")


import logging
