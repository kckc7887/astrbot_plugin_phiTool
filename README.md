# phiTool - Phigros 游戏数据管理插件

AstrBot 插件，用于管理 Phigros 游戏数据、进行查分等操作。

## 功能特性

- **账号绑定**：通过 TapTap 二维码登录绑定 Phigros 账号
- **账号解绑**：解除已绑定的 Phigros 账号
- **资源管理**：从 TapTap 下载并提取游戏资源（头像、曲绘、谱面等）
- **B27 成绩图**：生成 Phi3 + B27 共 30 首歌曲的成绩图
- **推分建议**：基于目标 RKS 提升，智能推荐 15 首可推分曲目
- **自定义背景**：使用玩家存档中的背景曲绘作为成绩图背景
- **管理员功能**：提供资源更新、用户管理等管理命令

## 安装与配置

### 依赖安装

```bash
pip install -r requirements.txt
```

### Playwright 浏览器内核安装

成绩图渲染依赖 Playwright Chromium，首次使用需安装浏览器和系统依赖：

**1. 下载 Chromium 浏览器**
```bash
# 下载 Chromium 浏览器内核（约 300MB，请耐心等待）
playwright install chromium
```

**2. 安装系统依赖（Linux 必做）**

Chromium 需要一系列系统库，否则会报 `libatk-1.0.so.0: cannot open shared object file` 错误：
```bash
# 自动安装所有依赖（推荐）
playwright install-deps chromium

# 如果上面命令失败，手动安装：
# Debian/Ubuntu 系统
apt-get update && apt-get install -y \
  libatk1.0-0 libatk-bridge2.0-0 libcups2 libdbus-1-3 \
  libdrm2 libgbm1 libnspr4 libnss3 libpango-1.0-0 \
  libx11-6 libxcb1 libxcomposite1 libxdamage1 libxext6 \
  libxfixes3 libxkbcommon0 libxrandr2

# CentOS/RHEL 系统
yum install -y atk at-spi2-atk cups-libs dbus-libs \
  libdrm libX11 libxcb libXcomposite libXdamage libXext \
  libXfixes libXrandr
```

> Windows 和 macOS 用户无需额外安装系统依赖，执行第 1 步即可。

**3. 验证安装**

安装完成后，插件启动时会自动检测并输出日志：
```
[phiTool] Playwright Chromium 浏览器已就绪，可正常渲染成绩图
```
如果未安装，会看到提示和安装命令。

### 配置说明

在插件配置页面设置管理员密码（默认：`4dM1n`）。

## 使用说明

### 用户命令

| 命令        | 功能                            |
| --------- | ----------------------------- |
| `/bindqr` | 获取 TapTap 登录二维码，绑定 Phigros 账号 |
| `/unbind` | 解除 Phigros 账号绑定               |
| `/rks`    | 获取用户的 Best27 数据并输出成绩图         |

### 管理员命令

```bash
/phiadmin <password> help              # 显示帮助信息
/phiadmin <password> status           # 查看插件状态
/phiadmin <password> list_users       # 列出所有绑定的用户
/phiadmin <password> clear_users      # 清空所有绑定用户
/phiadmin <password> reload           # 重载插件配置
/phiadmin <password> update           # 从 TapTap 下载并提取资源
/phiadmin <password> update --skip-download  # 跳过下载，直接提取已存在的 APK
```

### 资源更新

首次使用需要执行资源更新：

```bash
/phiadmin 4dM1n update
```

这会从 TapTap 下载最新版本的 Phigros APK 并提取游戏资源。

## 成绩图功能说明

### 渲染引擎

- **模板引擎**：Jinja2（从 art-template 迁移）
- **渲染引擎**：Playwright Chromium 无头浏览器
- **输出格式**：PNG 图片

### 成绩计算

- **Phi3**：前 3 首满分（1000000 分）歌曲
- **B27**：除去 Phi3 后 RKS 最高的 27 首歌曲
- **总 RKS**：30 首歌曲的平均 RKS 值

### 推分建议系统

基于 `phiTool/recommend.py` 生成前 15 首推分曲目：

| 标志 | 含义 | 颜色 |
| ---- | ---- | ---- |
| ▲ | 排名前 3 | 红色 |
| ● | 排名 4-8 | 紫色 |
| ▼ | 排名 9-15 | 蓝色 |
| ★ 已收歌 | 满分曲目 | 金色 |
| 无法推分 | 不可推分 | 灰色 |

### 头像映射

通过 phiTool 自动生成的 `tmp.tsv` 元数据文件，将云存档中的头像 ID 自动映射为 Unity 资源文件名。

### 背景系统

使用玩家存档 `full_save.json` 中 `user.background` 字段作为自定义背景，自动处理：
- 去除末尾谱面编号（如 `.0`）
- 特殊曲绘名称映射

## 项目结构

```
astrbot_plugin_phiTool/
├── main.py              # 插件主入口
├── metadata.yaml        # 插件元数据
├── requirements.txt     # 依赖配置
├── _conf_schema.json    # 插件配置schema
├── sessions.json        # 用户会话存储（自动生成）
├── b27_data_assembler.py # B27 数据组装
├── b27_renderer.py      # B27 成绩图渲染
├── templates/           # Jinja2 模板
│   ├── b19/             # B27 成绩图模板
│   └── common/          # 公共样式和布局
├── static/              # 静态资源
│   └── img/             # 图标、评分图片等
└── phiTool/             # PhiTool 工具库
    ├── script-py/       # 核心脚本
    │   ├── main.py       # CLI 主程序
    │   ├── PhigrosLibrary.py  # 存档解密、RKS/B27计算
    │   ├── taptap.py     # TapTap 下载
    │   ├── taptap_login.py    # TapTap 登录
    │   ├── recommend.py   # 推分推荐
    │   ├── resource.py    # 资源提取
    │   ├── gameInformation.py # 游戏信息提取
    │   ├── config.ini     # 配置文件
    │   └── typetree.json  # Unity 类型树定义
    ├── difficulty.tsv    # 难度定数表
    └── output/           # 输出目录（自动生成）
```

## 技术说明

### 数据存储

- **用户会话**：存储在 `sessions.json`，按用户 ID 保存 sessionToken
- **游戏资源**：提取后存储在 `phiTool/output/` 目录
- **头像映射**：`phiTool/output/metadata/tmp.tsv` 自动生成

### 外部服务

- **TapTap API**：用于获取游戏下载链接和用户登录

### 数据源

| 文件 | 内容 |
| ---- | ---- |
| `b27.json` | phi 数组（满分曲）和 best 数组（B27） |
| `summary.json` | rankingScore、challengeModeRank 等汇总数据 |
| `player_id.json` | 玩家昵称 |
| `full_save.json` | 完整存档（gameRecord、user.avatar、user.background、gameProgress.money） |

## 致谢

本项目借鉴并参考了以下开源项目：

- **[phiTool](https://github.com/kckc7887/phiTool)** — Phigros 游戏数据管理命令行工具（存档解析、RKS 计算、推分推荐、资源提取等核心算法）
- **[phi-plugin](https://github.com/Catrong/phi-plugin)** — Yunzai-Bot Phigros 查询插件（成绩图 HTML/CSS 模板设计）

## 许可证

AGPL v3.0

## 作者

Chnynnya
