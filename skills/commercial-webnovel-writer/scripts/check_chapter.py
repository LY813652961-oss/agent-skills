#!/usr/bin/env python3
"""Commercial web novel chapter QA & anti-AI-slop linter (stdlib only)."""

from __future__ import annotations

import argparse
import io
import re
import sys
from collections import Counter
from pathlib import Path

# Ensure UTF-8 stdout on Windows PowerShell
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Banned modern PPT / corporate buzzwords for period fiction narration & non-MC speech
PPT_BUZZWORDS = [
    "VIP",
    "闭环",
    "赋能",
    "抓手",
    "底层逻辑",
    "颗粒度",
    "成本结构",
    "审计底稿",
    "固定收益",
    "结构件",
    "杠杆",
    "精细化管理",
    "绩效管理",
    "赛道",
    "降维打击",
    "投放",
    "心智",
    "复盘模型",
]

# Overused AI clichés / pet phrases to track density
AI_CLICHES = [
    "假牙",
    "盘核桃",
    "瞳孔猛地一缩",
    "冷笑一声",
    "嘴角勾起",
    "不由得",
    "心中一凛",
    "暗暗心惊",
    "大大的",
    "冷冷道",
    "像一盆冷水",
    "这一刻",
    "深吸一口气",
    "喉结滚动",
]

# Anti-pattern ending words (weak prose-style wrap-ups instead of commercial hooks)
WEAK_ENDING_WORDS = [
    "吹灯",
    "吹灭",
    "吹熄",
    "熄灯",
    "熄灭",
    "睡去",
    "闭上眼",
    "闭眼",
    "梆子",
    "更鼓",
    "犬吠",
    "慢慢淡了",
    "才去睡",
    "躺下",
]

# Anti-pattern opening words (slow weather / time-skip boilerplate)
WEAK_OPENING_PATTERNS = [
    r"^(?:第二天|次日|第三天|过了几天|又过了两天|天刚亮|夜幕降临|太阳|春风|夏风|雨停了)",
]

# Meta-narrative break regex (e.g., "第二章里", "第12章提到")
META_LEAK_RE = re.compile(r"第[一二三四五六七八九十百千0-9]+章(?:里|中|的|说|写|提|那)")

# Symmetrical AI maxim detectors
MAXIM_PATTERNS = [
    re.compile(r"[^，。！？；\n]{2,10}是[^，。！？；\n]{2,10}[，；][^，。！？；\n]{2,10}是[^，。！？；\n]{2,10}"),
    re.compile(r"[^，。！？；\n]{2,8}能救命[，；][^，。！？；\n]{2,8}要命"),
    re.compile(r"明面[^，。！？；\n]{1,8}[，；]暗面[^，。！？；\n]{1,8}"),
    re.compile(r"流程要冷|情绪救不了"),
]


def count_chinese_chars(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", text))


def strip_markdown_meta(text: str) -> str:
    """Drop markdown title lines and italic author notes before checking prose."""
    lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#") or stripped.startswith("*(") or stripped.startswith(">"):
            continue
        lines.append(line)
    return "\n".join(lines).strip()


def find_repeated_sentences(prose: str, min_len: int = 12) -> list[tuple[str, int]]:
    sents = [
        s.strip()
        for s in re.split(r"[。！？!?；;\n]+", prose)
        if len(re.findall(r"[\u4e00-\u9fff]", s)) >= min_len
    ]
    counts = Counter(sents)
    return [(s, c) for s, c in counts.items() if c >= 2]


def find_repeated_lines_with_phrase(text: str, phrase: str) -> list[int]:
    hits = []
    for idx, line in enumerate(text.splitlines(), start=1):
        if phrase in line:
            hits.append(idx)
    return hits


def analyze_chapter(
    text: str,
    label: str,
    min_chars: int = 2200,
    max_chars: int = 3800,
    forbidden: list[str] | None = None,
    skip_wordcount: bool = False,
) -> int:
    prose = strip_markdown_meta(text)
    char_count = count_chinese_chars(prose)
    fails: list[str] = []
    warns: list[str] = []

    print(f"\n=== 商业网文质检报告：{label} ===")
    print(f"中文字数：{char_count}")

    # 1. Word count band
    if not skip_wordcount:
        if char_count < min_chars:
            warns.append(f"字数偏短（{char_count} < {min_chars}），注意是否剧情单薄。")
        elif char_count > max_chars:
            warns.append(f"字数偏长（{char_count} > {max_chars}），检查是否有同义扩写或灌水。")

    # 2. Meta-narrative leak (hard fail)
    meta_hits = []
    for idx, line in enumerate(text.splitlines(), start=1):
        if line.strip().startswith("#"):
            continue
        for m in META_LEAK_RE.finditer(line):
            meta_hits.append(f"L{idx}: {m.group(0)}")
    if meta_hits:
        fails.append(f"发现元叙事穿帮词（正文出现章节号）：{'; '.join(meta_hits[:8])}")

    # 3. Forbidden cross-volume unlock leaks (hard fail)
    if forbidden:
        for term in forbidden:
            term = term.strip()
            if not term:
                continue
            lines = find_repeated_lines_with_phrase(text, term)
            if lines:
                fails.append(f"命中未解锁/禁用词「{term}」（行：{', '.join(map(str, lines[:10]))}）")

    # 4. Modern PPT buzzwords
    ppt_found = []
    for bw in PPT_BUZZWORDS:
        cnt = text.count(bw)
        if cnt:
            ppt_found.append(f"{bw}×{cnt}")
    if ppt_found:
        warns.append(f"发现现代PPT/职场黑话（检查是否出自旁白或土著角色）：{', '.join(ppt_found)}")

    # 5. AI cliché density
    cliche_found = []
    cliche_total = 0
    for cl in AI_CLICHES:
        cnt = prose.count(cl)
        if cnt:
            cliche_found.append(f"{cl}×{cnt}")
            cliche_total += cnt
    if cliche_total >= 5:
        warns.append(f"高频AI味/重复意象偏密（总计 {cliche_total} 次）：{', '.join(cliche_found)}")
    elif cliche_found:
        print(f"提示 - 零星套话：{', '.join(cliche_found)}")

    # 6. Symmetrical maxim patterns
    maxim_hits = []
    for pat in MAXIM_PATTERNS:
        for m in pat.finditer(prose):
            snippet = m.group(0).strip()
            if snippet not in maxim_hits:
                maxim_hits.append(snippet)
    if len(maxim_hits) > 3:
        warns.append(
            f"对称式金句/排比疑似超额（检测到 {len(maxim_hits)} 处，建议 ≤ 2 处）："
            + " | ".join(h[:24] for h in maxim_hits[:5])
        )

    # 7. Weak opening check
    first_para = ""
    for line in prose.splitlines():
        if line.strip():
            first_para = line.strip()
            break
    for wp in WEAK_OPENING_PATTERNS:
        if re.search(wp, first_para):
            warns.append(f"弱开场嫌疑（时间/天气流水起笔）：「{first_para[:32]}...」")
            break

    # 8. Weak ending check (last 180 chars)
    tail = prose[-180:] if len(prose) > 180 else prose
    end_hits = [w for w in WEAK_ENDING_WORDS if w in tail]
    if end_hits:
        warns.append(f"弱收尾嫌疑（末尾含吹灯/犬吠/睡去等散文式总结词）：{', '.join(end_hits)}")

    # 9. Duplicate sentences inside chapter
    dups = find_repeated_sentences(prose)
    if dups:
        sample = "; ".join(f"「{s[:24]}...」×{c}" for s, c in dups[:5])
        fails.append(f"发现完全重复的句子（疑似扩写复读/拼接撞车）：{sample}")

    # 10. Print summary
    if fails:
        for f in fails:
            print(f"[FAIL] {f}")
    if warns:
        for w in warns:
            print(f"[WARN] {w}")
    if not fails and not warns:
        print("[PASS] 未检出穿帮、复读、黑话、弱开合或AI套话超标！")
    elif not fails:
        print("[PASS-WITH-WARN] 无硬伤，但请人工核改上述 WARN 项。")

    return 1 if fails else 0


def split_markdown_chapters(text: str) -> list[tuple[str, str]]:
    parts = re.split(r"(?m)^(##\s+第.+)$", text)
    if len(parts) < 3:
        return [("全文", text)]
    chapters = []
    for i in range(1, len(parts), 2):
        title = parts[i].strip()
        body = parts[i + 1] if i + 1 < len(parts) else ""
        chapters.append((title, f"{title}\n{body}"))
    return chapters


def read_text_auto(path: Path) -> str:
    raw = path.read_bytes()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw.decode("utf-8-sig")
    for enc in ("utf-8", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def find_cross_chapter_duplicates(chapters: list[tuple[str, str]], min_chars: int = 14) -> list[tuple[str, list[str]]]:
    seen: dict[str, set[str]] = {}
    for title, body in chapters:
        if not re.match(r"##\s+第[一二三四五六七八九十百千0-9]+章", title):
            continue
        short_title = title.lstrip("# ").strip().split()[0]
        prose = strip_markdown_meta(body)
        for s in re.split(r"[。！？!?；;\n]+", prose):
            s = s.strip()
            if count_chinese_chars(s) >= min_chars:
                seen.setdefault(s, set()).add(short_title)
    return [(s, sorted(ts)) for s, ts in seen.items() if len(ts) >= 2]


def main() -> int:
    parser = argparse.ArgumentParser(description="检查商业网文章节的去AI味与防穿帮质量。")
    parser.add_argument("path", help="章节或整卷 Markdown/TXT 文件路径")
    parser.add_argument("--forbidden", default="", help="逗号分隔的未解锁/禁用词清单")
    parser.add_argument("--split", action="store_true", help="按 '## 第...' 自动拆章逐章检查")
    parser.add_argument("--min-chars", type=int, default=2200)
    parser.add_argument("--max-chars", type=int, default=3800)
    args = parser.parse_args()

    file_path = Path(args.path)
    if not file_path.exists():
        print(f"[ERROR] 文件不存在：{file_path}", file=sys.stderr)
        return 2

    text = read_text_auto(file_path)
    forbidden = [x.strip() for x in args.forbidden.split(",") if x.strip()]

    rc = 0
    if args.split:
        chapters = split_markdown_chapters(text)
        print(f"共识别 {len(chapters)} 节，开始逐章质检...")
        fail_chapters = 0
        for title, body in chapters:
            if not re.match(r"##\s+第[一二三四五六七八九十百千0-9]+章", title):
                continue
            code = analyze_chapter(
                body,
                title.lstrip("# ").strip(),
                min_chars=args.min_chars,
                max_chars=args.max_chars,
                forbidden=forbidden,
            )
            if code != 0:
                fail_chapters += 1
                rc = 1
        cross_dups = find_cross_chapter_duplicates(chapters)
        if cross_dups:
            print(f"\n=== 跨章完全重复句预警（共 {len(cross_dups)} 句）===")
            for s, ts in cross_dups[:10]:
                print(f"[WARN] ({', '.join(ts)}) {s[:42]}")
        print(f"\n=== 汇总：存在 [FAIL] 的章节数 = {fail_chapters} ===")
    else:
        rc = analyze_chapter(
            text,
            file_path.name,
            min_chars=args.min_chars,
            max_chars=args.max_chars,
            forbidden=forbidden,
        )
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
