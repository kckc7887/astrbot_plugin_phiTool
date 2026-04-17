# phiTool - Phigros 游戏数据管理插件

AstrBot 插件，用于管理 Phigros 游戏数据、进行查分等操作。

## 功能特性

- **账号绑定**：通过 TapTap 二维码登录绑定 Phigros 账号
- **账号解绑**：解除已绑定的 Phigros 账号
- **资源管理**：从 TapTap 下载并提取游戏资源（头像、曲绘、铺面等）
- **管理员功能**：提供资源更新、用户管理等管理命令

## 安装与配置

### 依赖安装

```bash
pip install -r requirements.txt
```

### 配置说明

在插件配置页面设置管理员密码（默认：`4dM1n`）。

## 使用说明

### 用户命令

| 命令        | 功能                            |
| --------- | ----------------------------- |
| `/bindqr` | 获取 TapTap 登录二维码，绑定 Phigros 账号 |
| `/unbind` | 解除 Phigros 账号绑定               |
| `/phgr`   | 获取用户的 Best27 数据并输出 JSON 文件    |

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

## 项目结构

```
astrbot_plugin_phiTool/
├── main.py              # 插件主入口
├── metadata.yaml        # 插件元数据
├── requirements.txt     # 依赖配置
├── _conf_schema.json    # 插件配置schema
├── sessions.json        # 用户会话存储（自动生成）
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

### 外部服务

- **TapTap API**：用于获取游戏下载链接和用户登录

## 许可证

AGPL v3.0

## 作者

Chnynnya
