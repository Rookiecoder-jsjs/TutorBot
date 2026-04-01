"""语音与板书功能演示 - 实际播放语音 + 浏览器展示板书

用法:
  .venv/Scripts/python.exe demo_voice_board.py
  .venv/Scripts/python.exe demo_voice_board.py "求解方程 x^2-4=0"
  .venv/Scripts/python.exe demo_voice_board.py "请赏析李白《静夜思》的艺术特色"
"""

import os
import sys
import webbrowser
import subprocess
import platform
from pathlib import Path

import yaml

from src.core.simple_classifier import classify, SubjectType, SUBJECT_CONFIG, get_category, SubjectCategory
from src.core.narrator import generate_script, generate_svg_animation, generate_highlight_html
from src.services.minimax_tts import MinimaxTTS


OUTPUT_DIR = Path("demo_output")
OUTPUT_DIR.mkdir(exist_ok=True)


def load_config() -> dict:
    with open("config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def play_audio(path: str):
    """跨平台播放音频文件"""
    abs_path = os.path.abspath(path)
    system = platform.system()
    if system == "Windows":
        os.startfile(abs_path)
    elif system == "Darwin":
        subprocess.Popen(["afplay", abs_path])
    else:
        subprocess.Popen(["xdg-open", abs_path])


def open_in_browser(path: str):
    """在浏览器中打开文件"""
    webbrowser.open(f"file:///{os.path.abspath(path).replace(os.sep, '/')}")


def build_full_html(title: str, body_content: str, anim_type: str) -> str:
    """将板书动画包装成完整 HTML 页面"""
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>{title}</title>
<style>
  body {{ font-family: "Microsoft YaHei", sans-serif; background: #1a1a2e; color: #eee;
         display: flex; justify-content: center; padding: 40px; }}
  .container {{ max-width: 800px; width: 100%; }}
  h1 {{ text-align: center; font-size: 20px; margin-bottom: 24px; color: #a8d8ea; }}
  .board {{ background: #16213e; border-radius: 12px; padding: 32px; box-shadow: 0 4px 20px rgba(0,0,0,0.3); }}
  svg {{ width: 100%; height: auto; }}
  .highlight-p {{ color: #ccc; }}
  .highlight-p.active {{ color: #fff; background: rgba(168,216,234,0.15) !important; border-radius: 4px; padding: 4px 8px; }}
</style>
</head>
<body>
<div class="container">
  <h1>{title}</h1>
  <div class="board">{body_content}</div>
</div>
</body>
</html>"""


def run_demo(question: str):
    cfg = load_config()

    if not cfg.get("minimax_api_key") or not cfg.get("minimax_group_id"):
        print("错误: 请先在 config.yaml 中配置 minimax_api_key 和 minimax_group_id")
        sys.exit(1)

    # 1. 分类
    subject = classify(question)
    cfg_s = SUBJECT_CONFIG[subject]
    label = cfg_s["label"]
    print(f"[分类] {label}")

    # 2. 模拟解题结果（演示用，不调用 LLM）
    if get_category(subject) == SubjectCategory.SCIENCE:
        solution = (
            "解题过程：\n"
            "第一步：将方程 x²-4=0 移项\n"
            "第二步：x² = 4\n"
            "第三步：两边开方\n"
            "第四步：x = ±√4\n"
            "第五步：x = 2 或 x = -2\n"
            "答案：x₁ = 2, x₂ = -2"
        )
    else:
        solution = (
            "《静夜思》赏析：\n"
            "床前明月光，疑是地上霜。举头望明月，低头思故乡。\n"
            "这首诗是李白最广为流传的五言绝句之一。\n"
            "诗人以明月为媒介，将视觉感受与内心情感巧妙融合。\n"
            "\"疑是地上霜\"一句，以霜喻月光，既写出月色之皎洁，又暗含秋夜之清冷。\n"
            "\"举头\"与\"低头\"两个动作，勾勒出诗人从望月到思乡的心理转变。\n"
            "全诗语言朴素自然，却蕴含深沉的思乡之情，堪称千古绝唱。"
        )

    print(f"[解题] 已生成解题内容（{len(solution)}字）")

    # 3. 生成 TTS 脚本
    script = generate_script(solution, subject)
    print(f"[脚本] 已生成朗读脚本（{len(script)}字）")

    # 4. 生成板书动画
    anim_type = cfg_s["anim_type"]
    if anim_type == "svg":
        animation = generate_svg_animation(solution)
        title = f"{label}板书 - 方程求解"
    else:
        animation = generate_highlight_html(solution)
        title = f"{label}板书 - 诗词赏析"

    html_path = str(OUTPUT_DIR / "board.html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(build_full_html(title, animation, anim_type))
    print(f"[板书] 已生成: {html_path}")

    # 5. TTS 语音合成
    voice = cfg_s["voice"]
    voice_label = "男声（青涩）" if get_category(subject) == SubjectCategory.SCIENCE else "女声（少女）"
    audio_path = str(OUTPUT_DIR / "voice.mp3")

    print(f"[语音] 正在合成（{voice_label}）...")
    tts = MinimaxTTS(cfg["minimax_api_key"], cfg["minimax_group_id"])
    tts.synthesize(script, voice=voice, output_path=audio_path)
    size_kb = os.path.getsize(audio_path) / 1024
    print(f"[语音] 已生成: {audio_path} ({size_kb:.1f} KB)")

    # 6. 打开板书 + 播放语音
    print("\n正在打开板书动画...")
    open_in_browser(html_path)

    print("正在播放语音...\n")
    play_audio(audio_path)

    print("=" * 50)
    print(f"学科: {label}")
    print(f"声线: {voice_label}")
    print(f"板书: {html_path}")
    print(f"语音: {audio_path}")
    print("=" * 50)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        q = sys.argv[1]
    else:
        q = input("请输入题目（回车使用默认理科题）: ").strip()
        if not q:
            q = "求解方程 x^2-4=0"

    print(f"\n题目: {q}\n")
    run_demo(q)
