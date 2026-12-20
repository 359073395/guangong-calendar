#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成适用于 iPhone 日历订阅的「关公上香提醒」.ics 文件（2026-01-01 至 2045-12-31）。"""

from __future__ import annotations

import datetime
from pathlib import Path
from lunar_python import Solar

START_DATE = datetime.date(2026, 1, 1)
END_DATE = datetime.date(2045, 12, 31)
OUTPUT_FILE = Path(__file__).resolve().parent / "guangong-reminders.ics"

PRODID = "-//Guangong Reminders//Lunar Incense Calendar 2026-2045//ZH"
CAL_NAME = "关公上香提醒"
TIMEZONE = "Asia/Shanghai"


def escape_ics_text(text: str) -> str:
    """按 RFC 5545 规范转义 TEXT 字段中的特殊字符。"""
    return (
        text.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def fold_ics_line(line: str, max_octets: int = 75) -> str:
    """按 RFC 5545 规范对超过 75 字节的行按 UTF-8 字符边界折行。"""
    if len(line.encode("utf-8")) <= max_octets:
        return line

    parts: list[str] = []
    current = ""
    current_bytes = 0
    limit = max_octets

    for ch in line:
        ch_bytes = len(ch.encode("utf-8"))
        if current_bytes + ch_bytes > limit:
            parts.append(current)
            current = " " + ch
            current_bytes = 1 + ch_bytes
            limit = max_octets
        else:
            current += ch
            current_bytes += ch_bytes

    if current:
        parts.append(current)
    return "\r\n".join(parts)


def match_event(lunar) -> tuple[str, str, str] | None:
    """根据农历对象判断是否命中提醒规则，返回 (事件编码, SUMMARY, 规则说明)。"""
    month = lunar.getMonth()  # 正数为平月，负数为闰月（如 -5 表示闰五月）
    day = lunar.getDay()
    month_cn = lunar.getMonthInChinese()
    day_cn = lunar.getDayInChinese()
    is_leap = month < 0

    if day == 1:
        summary = f"上香提醒｜农历{month_cn}月初一" if is_leap else "上香提醒｜农历初一"
        rule_label = "农历每月初一"
        return "lunar-01", summary, rule_label

    if day == 15:
        summary = f"上香提醒｜农历{month_cn}月十五" if is_leap else "上香提醒｜农历十五"
        rule_label = "农历每月十五"
        return "lunar-15", summary, rule_label

    # 传统节日/诞辰只取正月初五、六、九月（不包含闰月）
    if month == 5 and day == 13:
        return "guangong-0513", "关公磨刀日｜农历五月十三", "农历五月十三关公磨刀日"

    if month == 6 and day == 24:
        return "guangong-0624", "关圣帝君诞辰｜农历六月二十四", "农历六月二十四关圣帝君诞辰"

    if month == 9 and day == 13:
        return "guangong-0913", "关公得道日｜农历九月十三", "农历九月十三关公得道升天纪念日"

    _ = day_cn
    return None


def build_ics() -> tuple[str, list[dict[str, str]]]:
    dtstamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    lines: list[str] = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{PRODID}",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{escape_ics_text(CAL_NAME)}",
        f"X-WR-TIMEZONE:{TIMEZONE}",
        "BEGIN:VTIMEZONE",
        f"TZID:{TIMEZONE}",
        f"X-LIC-LOCATION:{TIMEZONE}",
        "BEGIN:STANDARD",
        "TZOFFSETFROM:+0800",
        "TZOFFSETTO:+0800",
        "TZNAME:CST",
        "DTSTART:19700101T000000",
        "END:STANDARD",
        "END:VTIMEZONE",
    ]

    records: list[dict[str, str]] = []
    cur = START_DATE
    while cur <= END_DATE:
        lunar = Solar.fromYmd(cur.year, cur.month, cur.day).getLunar()
        matched = match_event(lunar)
        if matched:
            code, summary, rule_label = matched
            next_day = cur + datetime.timedelta(days=1)
            dtstart = cur.strftime("%Y%m%d")
            dtend = next_day.strftime("%Y%m%d")
            lunar_date_full = (
                f"农历{lunar.getYear()}年（{lunar.getYearInGanZhi()}年）"
                f"{lunar.getMonthInChinese()}月{lunar.getDayInChinese()}"
            )
            description = (
                f"提醒给关老爷上香；{lunar_date_full}（{rule_label}）；可按家中习俗调整。"
            )
            uid = f"guangong-{dtstart}-{code}@guangong-reminders.local"

            lines.extend(
                [
                    "BEGIN:VEVENT",
                    f"UID:{uid}",
                    f"DTSTAMP:{dtstamp}",
                    f"DTSTART;VALUE=DATE:{dtstart}",
                    f"DTEND;VALUE=DATE:{dtend}",
                    f"SUMMARY:{escape_ics_text(summary)}",
                    f"DESCRIPTION:{escape_ics_text(description)}",
                    "TRANSP:TRANSPARENT",
                    "BEGIN:VALARM",
                    "ACTION:DISPLAY",
                    f"DESCRIPTION:{escape_ics_text(f'明日上香提醒：{summary}')}",
                    "TRIGGER:-PT4H",
                    "END:VALARM",
                    "BEGIN:VALARM",
                    "ACTION:DISPLAY",
                    f"DESCRIPTION:{escape_ics_text(f'今日上香提醒：{summary}')}",
                    "TRIGGER:PT7H",
                    "END:VALARM",
                    "END:VEVENT",
                ]
            )

            records.append(
                {
                    "solar": cur.isoformat(),
                    "lunar": lunar_date_full,
                    "summary": summary,
                    "uid": uid,
                }
            )
        cur += datetime.timedelta(days=1)

    lines.append("END:VCALENDAR")
    folded = [fold_ics_line(line) for line in lines]
    content = "\r\n".join(folded) + "\r\n"
    return content, records


def main() -> None:
    content, records = build_ics()
    OUTPUT_FILE.write_bytes(content.encode("utf-8"))

    print(f"已生成: {OUTPUT_FILE}")
    print(f"事件总数: {len(records)} 条（{START_DATE} 至 {END_DATE}）")
    print(f"文件大小: {OUTPUT_FILE.stat().st_size} 字节")
    print("\n前 10 个事件:")
    for idx, item in enumerate(records[:10], start=1):
        print(f"{idx:2d}. {item['solar']} | {item['lunar']} | {item['summary']}")


if __name__ == "__main__":
    main()
