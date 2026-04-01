"""旁白脚本生成器 - 将解题结果转为适合 TTS 朗读的脚本"""

import html
import re

from src.core.simple_classifier import SubjectType, SUBJECT_CONFIG


def _clean_for_tts(text: str) -> str:
    """清除 LaTeX / Markdown 标记，保留纯文本供 TTS 朗读"""
    s = text
    # LaTeX 公式定界符
    s = s.replace("$$", "").replace("$", "")
    # \text{内容} -> 内容
    s = re.sub(r"\\text\{([^}]*)\}", r"\1", s)
    # 常见 LaTeX 命令替换为可读文本
    s = s.replace("\\times", "×").replace("\\div", "÷")
    s = s.replace("\\leq", "≤").replace("\\geq", "≥")
    s = s.replace("\\neq", "≠").replace("\\approx", "≈")
    s = s.replace("\\cdot", "·").replace("\\pm", "±")
    s = s.replace("\\frac", "")
    # 清除剩余 \command 形式的 LaTeX 命令
    s = re.sub(r"\\[a-zA-Z]+", "", s)
    # Markdown 加粗 / 斜体
    s = s.replace("**", "").replace("__", "")
    s = s.replace("*", "").replace("_", "")
    # 清理多余花括号
    s = s.replace("{", "").replace("}", "")
    # 压缩多余空行
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def parse_solution(solution: str) -> dict:
    """将模型输出解析为 thinking（解题思路）和 answer（解题答案）"""
    thinking = ""
    answer = ""

    # 尝试按"解题思路"和"解题答案"拆分
    thinking_match = re.search(r"解题思路[：:](.*?)(?=解题答案[：:]|$)", solution, re.DOTALL)
    answer_match = re.search(r"解题答案[：:](.*?)(?=---|$)", solution, re.DOTALL)

    if thinking_match:
        thinking = thinking_match.group(1).strip()
    if answer_match:
        answer = answer_match.group(1).strip()

    # 如果解析失败，整段作为 thinking
    if not thinking and not answer:
        thinking = solution.strip()

    return {"thinking": thinking, "answer": answer}


def generate_script(solution: str, subject: SubjectType) -> str:
    """将解题内容转为 TTS 友好的朗读脚本"""
    parsed = parse_solution(solution)

    prefix = SUBJECT_CONFIG[subject]["narrator_prefix"]

    parts = [prefix]
    if parsed["thinking"]:
        parts.append("解题思路：\n" + _clean_for_tts(parsed["thinking"]))
    if parsed["answer"]:
        parts.append("\n\n最终答案：\n" + _clean_for_tts(parsed["answer"]))

    return "".join(parts)


def generate_svg_animation(solution: str) -> str:
    """为理科题目生成分步 SVG 动画（基于解题思路）"""
    parsed = parse_solution(solution)
    text = parsed["thinking"] or solution

    steps = [s.strip() for s in text.split("\n") if s.strip()]
    # 追加答案作为最后一步
    if parsed["answer"]:
        steps.append("答案：" + parsed["answer"].split("\n")[0].strip())

    svg_parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 600">']
    svg_parts.append('<style>')
    svg_parts.append('  .step { opacity: 0; animation: fadeIn 0.5s forwards; font-family: sans-serif; font-size: 18px; }')

    for i in range(len(steps[:15])):
        svg_parts.append(f'  .step-{i} {{ animation-delay: {i * 2}s; }}')

    svg_parts.append('  @keyframes fadeIn { to { opacity: 1; } }')
    svg_parts.append('</style>')

    y = 40
    for i, step in enumerate(steps[:15]):
        # Use html.escape() for proper XSS protection
        clean = html.escape(step, quote=False)
        svg_parts.append(f'  <text x="20" y="{y}" class="step step-{i}">{clean}</text>')
        y += 36

    svg_parts.append('</svg>')
    return "\n".join(svg_parts)


def generate_highlight_html(solution: str) -> str:
    """为文科题目生成文字高亮动画 HTML（基于解题思路）"""
    parsed = parse_solution(solution)
    text = parsed["thinking"] or solution

    paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
    # 追加答案段落
    if parsed["answer"]:
        paragraphs.append("答案：" + parsed["answer"].strip())

    parts = ['<div class="highlight-container">']
    parts.append('<style>')
    parts.append('  .highlight-p { opacity: 0.3; transition: opacity 0.5s; margin: 12px 0; font-size: 16px; line-height: 1.8; }')
    parts.append('  .highlight-p.active { opacity: 1; background: linear-gradient(120deg, #fff9c4 0%, #fff9c4 100%); }')
    parts.append('</style>')

    for i, p in enumerate(paragraphs):
        parts.append(f'  <p class="highlight-p" data-index="{i}">{html.escape(p)}</p>')

    parts.append('<script>')
    parts.append('  const ps = document.querySelectorAll(".highlight-p");')
    parts.append('  let idx = 0;')
    parts.append('  setInterval(() => { ps.forEach(p => p.classList.remove("active")); if(idx < ps.length) ps[idx++].classList.add("active"); }, 3000);')
    parts.append('</script>')
    parts.append('</div>')
    return "\n".join(parts)
