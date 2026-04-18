"""
B27 成绩图渲染模块
使用 Jinja2 + Playwright 将模板数据渲染为 PNG 图片
"""

import asyncio
import os
import re
import tempfile
from pathlib import Path

from jinja2 import Environment, FileSystemLoader


def read_css(path):
    """读取 CSS 文件内容"""
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def replace_font_paths(css_content, font_dir):
    """将 CSS 中的字体相对路径替换为 file:// 绝对路径"""
    font_dir = Path(font_dir)
    for f in os.listdir(font_dir):
        if f.endswith((".ttf", ".TTF", ".otf")):
            abs_path = (font_dir / f).resolve().as_posix()
            css_content = re.sub(
                rf'["\']\.\/font\/{re.escape(f)}["\']',
                f'"file:///{abs_path}"',
                css_content,
                flags=re.IGNORECASE,
            )
    return css_content


def load_and_process_css(templates_dir, font_dir):
    """加载并处理所有 CSS，返回合并后的 CSS 内容"""
    common_css = read_css(templates_dir / "common" / "common.css")
    common_css = replace_font_paths(common_css, font_dir)

    b19_css = read_css(templates_dir / "b19" / "b19.css")
    b19_css = b19_css.replace('@import "../common/common.css";', common_css)
    return b19_css


def file_url(path):
    """将本地路径转换为 file:// URL"""
    return f"file:///{Path(path).resolve().as_posix()}"


async def render_b27_image(template_data, templates_dir, static_dir, avatar_dir, song_dir, output_path):
    """渲染 B27 成绩图
    
    Args:
        template_data: 模板数据字典（来自 b27_data_assembler）
        templates_dir: 模板目录 Path
        static_dir: 静态资源目录 Path
        avatar_dir: 头像资源目录 Path（output/avatar/）
        song_dir: 曲绘资源目录 Path（output/illustrationBlur/）
        output_path: 输出 PNG 文件路径
    
    Returns:
        output_path str
    """
    font_dir = static_dir / "font"
    img_dir = static_dir / "img"

    b19_css_content = load_and_process_css(templates_dir, font_dir)

    data_icon_path = img_dir / "data.png"
    
    background_name = template_data.get("background", "")
    if background_name:
        bg_path = song_dir / f"{background_name}.png"
        if not bg_path.exists():
            bg_path = img_dir / "phigros.png"
    else:
        bg_path = img_dir / "phigros.png"

    avatar_file = f"{template_data['avatar_id']}.png"
    avatar_actual_path = avatar_dir / avatar_file
    if not avatar_actual_path.exists():
        avatar_actual_path = img_dir / "Introduction.png"

    env = Environment(
        loader=FileSystemLoader(templates_dir.resolve().as_posix()),
        autoescape=False,
    )

    template = env.get_template("b19/b19.html")
    html = template.render(
        body_class="",
        scale="1.0",
        bg_path=file_url(bg_path),
        b19_css=b19_css_content,
        avatar_path=file_url(avatar_actual_path),
        avatar_id=template_data["avatar_id"],
        player_id=template_data["player_id"],
        rks=template_data["rks"],
        challenge_icon_path=file_url(img_dir / f"{template_data['challenge_icon_idx']}.png"),
        challenge_mode_rank=template_data["challenge_mode_rank"],
        date=template_data["date"],
        data_icon_path=file_url(data_icon_path),
        data_info=template_data["data_info"],
        stats=template_data["stats"],
        phi_songs=template_data["phi_songs"],
        b19_songs=template_data["b19_songs"],
        divider_index=template_data["divider_index"],
        version="1.0.0",
    )

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".html", delete=False, encoding="utf-8"
    ) as f:
        f.write(html)
        html_path = f.name

    try:
        from playwright.async_api import async_playwright

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page(viewport={"width": 1200, "height": 1})
            await page.goto(
                f"file:///{Path(html_path).resolve().as_posix()}",
                wait_until="networkidle",
                timeout=30000,
            )
            await page.screenshot(path=str(output_path), full_page=True)
            await browser.close()
    finally:
        try:
            os.unlink(html_path)
        except OSError:
            pass

    return str(output_path)
