"""
B27 成绩图数据组装模块
将 phiTool 原始数据（内存对象或 JSON 文件）转换为 HTML 模板所需的字段格式
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path


DIFFICULTY_NAMES = {0: "EZ", 1: "HD", 2: "IN", 3: "AT"}
UNIT_SUFFIXES = ["KB", "MB", "GB", "TB", "PB"]

INDICATOR_SHAPES = {
    "up_triangle": '<svg width="10" height="10" viewBox="0 0 10 10"><polygon points="5,1 1,9 9,9" fill="none" stroke="#fff" stroke-width="1.5"/></svg>',
    "circle": '<svg width="10" height="10" viewBox="0 0 10 10"><circle cx="5" cy="5" r="4" fill="none" stroke="#fff" stroke-width="1.5"/></svg>',
    "down_triangle": '<svg width="10" height="10" viewBox="0 0 10 10"><polygon points="1,1 9,1 5,9" fill="none" stroke="#fff" stroke-width="1.5"/></svg>',
    "double_slash": '<svg width="12" height="10" viewBox="0 0 12 10"><line x1="3" y1="1" x2="1" y2="9" stroke="#fff" stroke-width="1.5"/><line x1="11" y1="1" x2="9" y2="9" stroke="#fff" stroke-width="1.5"/></svg>',
    "star": '<svg width="10" height="10" viewBox="0 0 10 10"><polygon points="5,0.5 6.2,3.8 9.7,3.8 6.9,5.9 7.9,9.3 5,7.2 2.1,9.3 3.1,5.9 0.3,3.8 3.8,3.8" fill="none" stroke="#fff" stroke-width="1.2"/></svg>',
}


def _get_push_recommendations(full_save, difficulty_path):
    """调用 phiTool recommend 生成前15首推分建议"""
    plugin_dir = Path(__file__).parent
    phi_script_dir = plugin_dir / "phiTool" / "script-py"
    if str(phi_script_dir) not in sys.path:
        sys.path.insert(0, str(phi_script_dir))
    
    from recommend import find_recommendations
    
    result = find_recommendations("", str(difficulty_path), full_save, target_increase=0.01, top_n=15)
    recs = result.get("recommendations", [])
    
    rank_map = {}
    for i, rec in enumerate(recs):
        key = f"{rec['songId']}_{rec['level']}"
        rank_map[key] = i + 1
    return rank_map


def format_score(score):
    """分数格式化：直接转为字符串"""
    return str(score)


def format_date(iso_string):
    """日期格式化：ISO 8601 -> yyyy/MM/dd HH:mm:ss"""
    if not iso_string:
        return "N/A"
    try:
        iso_string = iso_string.replace("Z", "+00:00")
        dt = datetime.fromisoformat(iso_string)
        return dt.strftime("%Y/%m/%d %H:%M:%S")
    except (ValueError, AttributeError):
        return "N/A"


def calculate_rating(score, is_fc):
    """评级计算"""
    if score == 1000000:
        return "phi"
    if is_fc:
        return "FC"
    if score >= 960000:
        return "V"
    if score >= 920000:
        return "S"
    if score >= 880000:
        return "A"
    if score >= 820000:
        return "B"
    if score >= 700000:
        return "C"
    if score > 0:
        return "F"
    return "NEW"


def calculate_rks(acc, difficulty):
    """RKS 计算公式"""
    if acc < 55:
        return 0.0
    if acc == 100:
        return float(difficulty)
    return difficulty * ((acc - 55) / 45) ** 2


def pad_number(num, width):
    """前导零填充"""
    return str(num).zfill(width)


def _load_avatar_mapping(metadata_dir):
    """从 tmp.tsv 加载游戏头像ID → Unity资源文件名的映射"""
    mapping = {}
    tmp_path = Path(metadata_dir) / "tmp.tsv"
    if not tmp_path.exists():
        return mapping
    with open(tmp_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.split("\t")
            if len(parts) >= 2:
                mapping[parts[0]] = parts[1]
    return mapping


def format_money_value(money_list):
    """格式化 money 数组为可读单位（money_list = [KB, MB, GB, TB, PB]）"""
    if not money_list or all(v == 0 for v in money_list):
        return "0 KB"

    # 从后往前找第一个非零值对应的最大单位
    max_idx = 0
    for i in range(len(money_list) - 1, -1, -1):
        if money_list[i] > 0:
            max_idx = i
            break

    # 将更小单位累加为当前单位的低位小数
    total = float(money_list[max_idx])
    for i in range(max_idx - 1, -1, -1):
        total += money_list[i] / (1024 ** (max_idx - i))

    return f"{total:.2f} {UNIT_SUFFIXES[max_idx]}"


def _resolve_background_name(save_background):
    """处理背景曲绘的名称映射（去掉末尾谱面编号，处理特殊情况）"""
    if not save_background:
        return ""
    
    special_mappings = {
        "Another Me ": "Another Me (KALPA)",
        "Another Me": "Another Me (Rising Sun Traxx)",
        "Re_Nascence (Psystyle Ver.) ": "Re_Nascence (Psystyle Ver.)",
        "Energy Synergy Matrix": "ENERGY SYNERGY MATRIX",
        "Le temps perdu-": "Le temps perdu",
    }
    
    resolved = special_mappings.get(save_background, save_background)
    
    if resolved == save_background and resolved:
        resolved = resolved.rsplit(".", 1)[0]
    
    return resolved


def assemble_header_data(summary, player_id, full_save, avatar_mapping):
    """组装顶部信息栏数据"""
    challenge_mode_rank = summary.get("challengeModeRank", 0)
    challenge_icon_idx = challenge_mode_rank // 100
    challenge_mode_display = challenge_mode_rank % 100

    money_data = full_save.get("gameProgress", {}).get("money", [0])
    data_info = format_money_value(money_data) if money_data else "0 KB"

    game_avatar_id = full_save.get("user", {}).get("avatar", "Introduction")
    avatar_file_name = avatar_mapping.get(game_avatar_id, game_avatar_id)

    game_background_id = full_save.get("user", {}).get("background", "")
    background_name = _resolve_background_name(game_background_id) if game_background_id else ""

    return {
        "date": format_date(summary.get("updateAt", "")),
        "player_id": player_id or "Unknown",
        "rks": f"{summary.get('rankingScore', 0):.4f}",
        "challenge_icon_idx": challenge_icon_idx,
        "challenge_mode_rank": str(challenge_mode_display),
        "data_info": data_info,
        "avatar_id": avatar_file_name,
        "background": background_name,
    }


def assemble_stats_data(game_record):
    """遍历 gameRecord 计算各难度统计数据"""
    stats = {
        "EZ": {"title": "EZ", "cleared": 0, "fc": 0, "phi": 0},
        "HD": {"title": "HD", "cleared": 0, "fc": 0, "phi": 0},
        "IN": {"title": "IN", "cleared": 0, "fc": 0, "phi": 0},
        "AT": {"title": "AT", "cleared": 0, "fc": 0, "phi": 0},
    }

    for song_id, difficulties in game_record.items():
        if not difficulties:
            continue
        for diff_idx, diff_data in enumerate(difficulties):
            if diff_data is None:
                continue
            diff_name = DIFFICULTY_NAMES.get(diff_idx, f"UNK_{diff_idx}")
            if diff_name not in stats:
                continue

            score = diff_data[0] if len(diff_data) > 0 else 0
            is_fc = diff_data[2] if len(diff_data) > 2 else False

            if score > 0:
                stats[diff_name]["cleared"] += 1
            if is_fc:
                stats[diff_name]["fc"] += 1
            if score == 1000000:
                stats[diff_name]["phi"] += 1

    return [stats["EZ"], stats["HD"], stats["IN"], stats["AT"]]


def _get_indicator(rank, is_phi):
    """根据推分排名获取指示器形状 SVG"""
    if rank is None:
        if is_phi:
            return INDICATOR_SHAPES["star"]
        return INDICATOR_SHAPES["double_slash"]
    if rank <= 3:
        return INDICATOR_SHAPES["up_triangle"]
    if rank <= 8:
        return INDICATOR_SHAPES["circle"]
    if rank <= 15:
        return INDICATOR_SHAPES["down_triangle"]
    return INDICATOR_SHAPES["double_slash"]


def _get_suggest_type(rank, is_phi):
    """根据推分排名获取样式类型"""
    if rank is None:
        if is_phi:
            return "4"
        return "0"
    if rank <= 3:
        return "2"
    if rank <= 8:
        return "3"
    if rank <= 15:
        return "5"
    return "0"


def _make_song_card(song_entry, idx, total_phi, song_dir, img_dir, push_rank_map, difficulty_path, full_save):
    """将单个曲目条目转换为模板所需的歌曲卡片数据"""
    song_id = song_entry.get("songId", "")
    song_name = song_id.rsplit(".", 1)[0] if song_id else "Unknown"
    score = song_entry.get("score", 0)
    acc = song_entry.get("acc", 0.0)
    is_fc = song_entry.get("fc", False)
    difficulty = song_entry.get("difficulty", 0)
    rks = song_entry.get("rks", 0.0)
    level = song_entry.get("level", 2)

    rating = calculate_rating(score, is_fc)
    rank_name = DIFFICULTY_NAMES.get(level, "IN")

    illustration_name = song_id + ".png"
    illustration_path = (song_dir / illustration_name).as_posix()
    illustration_url = f"file:///{illustration_path}"

    rating_path = (img_dir / f"{rating}.png").as_posix()
    rating_url = f"file:///{rating_path}"

    num_str = pad_number(idx + 1, 2)
    is_phi_song = idx < total_phi
    is_phi_score = score == 1000000
    song_class = "phi_song" if (is_phi_song or is_phi_score) else "b_song"

    song_key = f"{song_id}_{level}"
    push_rank = push_rank_map.get(song_key)
    target_acc = song_entry.get("target_acc_for_001")

    if push_rank is not None:
        if push_rank <= 3:
            suggest_type = "2"
        elif push_rank <= 8:
            suggest_type = "3"
        else:
            suggest_type = "5"
        if target_acc is not None:
            suggest = f"{target_acc:.2f}%"
        else:
            suggest = ""
    elif target_acc is not None:
        suggest = f"{target_acc:.2f}%"
        suggest_type = "6"
    elif is_phi_score:
        shape = INDICATOR_SHAPES.get("star", "")
        suggest = f"{shape} 已收歌"
        suggest_type = "4"
    else:
        suggest = "无法推分"
        suggest_type = "0"

    return {
        "song": song_name,
        "rank": rank_name,
        "difficulty": f"{difficulty:.1f}",
        "score": format_score(score),
        "acc": f"{acc:.2f}",
        "rks": f"{rks:.2f}",
        "Rating": rating,
        "illustration": illustration_url,
        "suggest": suggest,
        "suggest_type": suggest_type,
        "rating_path": rating_url,
        "song_class": song_class,
        "num": num_str,
    }


def assemble_song_cards(b27_data, song_dir, img_dir, push_rank_map, difficulty_path, full_save):
    """组装 Phi3 + B27 曲目卡片数据"""
    phi_entries = b27_data.get("phi", []) or []
    best_entries = b27_data.get("best", []) or []

    phi_count = len(phi_entries)

    phi_songs = []
    for i, entry in enumerate(phi_entries):
        card = _make_song_card(entry, i, phi_count, song_dir, img_dir, push_rank_map, difficulty_path, full_save)
        phi_songs.append(card)

    b19_songs = []
    for i, entry in enumerate(best_entries):
        card = _make_song_card(entry, i + phi_count, phi_count, song_dir, img_dir, push_rank_map, difficulty_path, full_save)
        b19_songs.append(card)

    divider_index = 27 - phi_count

    return {
        "phi_songs": phi_songs,
        "b19_songs": b19_songs,
        "divider_index": divider_index,
        "phi_count": phi_count,
    }


def assemble_b27_template_data_from_objects(b27_data, summary, player_id, full_save,
                                             song_dir, avatar_dir, img_dir, difficulty_path, metadata_dir):
    """主入口：使用内存中的对象数据组装为模板数据（来自 PhigrosLibrary）"""
    avatar_mapping = _load_avatar_mapping(metadata_dir)
    header = assemble_header_data(summary, player_id, full_save, avatar_mapping)
    stats = assemble_stats_data(full_save.get("gameRecord", {}))
    
    push_rank_map = _get_push_recommendations(full_save, difficulty_path)
    songs = assemble_song_cards(b27_data, song_dir, img_dir, push_rank_map, difficulty_path, full_save)

    return {
        **header,
        "stats": stats,
        **songs,
    }


def assemble_b27_template_data(b27_json_path, summary_json_path, player_id_path, full_save_path,
                               song_dir, avatar_dir, img_dir, metadata_dir=None):
    """主入口：读取所有 JSON 文件并组装为模板数据（从文件加载，用于本地测试）"""
    with open(b27_json_path, "r", encoding="utf-8") as f:
        b27_data = json.load(f)

    with open(summary_json_path, "r", encoding="utf-8") as f:
        summary = json.load(f)

    with open(player_id_path, "r", encoding="utf-8") as f:
        player_id = f.read().strip()

    with open(full_save_path, "r", encoding="utf-8") as f:
        full_save = json.load(f)

    plugin_dir = Path(__file__).parent
    difficulty_path = plugin_dir / "phiTool" / "difficulty.tsv"

    push_rank_map = _get_push_recommendations(full_save, str(difficulty_path))
    songs = assemble_song_cards(b27_data, song_dir, img_dir, push_rank_map, str(difficulty_path), full_save)

    if metadata_dir is None:
        metadata_dir = plugin_dir.parent / "output" / "metadata"
    avatar_mapping = _load_avatar_mapping(metadata_dir)
    header = assemble_header_data(summary, player_id, full_save, avatar_mapping)
    stats = assemble_stats_data(full_save.get("gameRecord", {}))

    return {
        **header,
        "stats": stats,
        **songs,
    }


if __name__ == "__main__":
    BASE_DIR = Path(__file__).parent
    DATA_DIR = BASE_DIR / "phiTool可以获取的数据"
    STATIC_DIR = BASE_DIR / "static"
    OUTPUT_DIR = BASE_DIR.parent.parent.parent.parent.parent.parent / "output"

    song_dir = OUTPUT_DIR / "illustrationBlur"
    avatar_dir = OUTPUT_DIR / "avatar"
    img_dir = STATIC_DIR / "img"

    result = assemble_b27_template_data(
        DATA_DIR / "b27.json",
        DATA_DIR / "summary.json",
        DATA_DIR / "player_id.json",
        DATA_DIR / "full_save.json",
        song_dir,
        avatar_dir,
        img_dir,
    )

    print(json.dumps(result, ensure_ascii=False, indent=2))
    print(f"\nphi_songs count: {len(result['phi_songs'])}")
    print(f"b19_songs count: {len(result['b19_songs'])}")
    print(f"divider_index: {result['divider_index']}")
    if result["phi_songs"]:
        print(f"First phi song: {result['phi_songs'][0]['song']}")
        print(f"Suggest: {result['phi_songs'][0]['suggest']}")
