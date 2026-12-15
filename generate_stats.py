#!/usr/bin/env python3
"""stats.json 產生器：GA4 Data API all-time 累計 -> stats.json。

欄位契約（2026-12-14 公司小幫手實查 stats.html 18 卡，總機確認）：
- meta 只讀 generated_at / period；period 必填（頁面不寫死累計口徑）。
- cards 為清單，每卡只讀 id / visible / value / unit / detail；
  visible=true 且 value 非 null 才顯示 value+unit，detail 缺省用預設文案。
- 門檻（>=30 人、>=100 事件）前端不驗算、只認 visible，判斷在產生端。

需環境變數 GA4_SA_KEY_JSON（service account 金鑰，僅放 Actions secret）。
前置未齊（自訂維度/指標註冊、BigQuery、SA）前，各卡 value 維持 null、
visible=false；查詢邏輯待前置核對完成後逐卡補上。
離線驗證輸出形狀：python3 generate_stats.py --sample
"""
import json, sys
from datetime import datetime, timezone

PROPERTY = "properties/569384411"
DATE_RANGE = {"startDate": "2025-01-01", "endDate": "today"}
MIN_USERS, MIN_EVENTS = 30, 100
PERIOD = "開服以來累計"

# city_reached 卡：reached_city 自 2026-12-15 起改送真縣市（桃園→台南）；
# 更早的資料送的是深度帶 band0–band3，查詢彙總時一律過濾掉，
# 只認這 8 個縣市，避免舊 band 混進「走到哪個縣市」統計。
CITIES = ["桃園", "新竹", "苗栗", "台中", "彰化", "雲林", "嘉義", "台南"]


def filter_city_rows(rows):
    """rows: [(reached_city, count), ...] -> 只留真縣市，依路線順序排。"""
    counts = {c: n for c, n in rows if c in CITIES}
    return [(c, counts[c]) for c in CITIES if c in counts]

# 18 卡 id（stats.html 實查順序）；unit/detail 為產生端預設，逐卡查詢補上時再定版
CARD_IDS = [
    "steps_distribution", "top_recipes", "pets_per_day", "battle_turns",
    "horde_survival", "top_food", "cat_dispatch", "city_reached",
    "ball_miss_rate", "explore_halfway_home", "rare_event_rate",
    "shooting_accuracy", "explore_depth", "loot_achievement",
    "letters_unlocked", "diary_count", "sleep_duration", "rest_interrupted",
]


def build_output(users, events, card_values=None):
    """依契約組 stats.json。card_values: {card_id: (value, unit, detail)}。"""
    gate_open = users >= MIN_USERS and events >= MIN_EVENTS
    card_values = card_values or {}
    cards = []
    for cid in CARD_IDS:
        value, unit, detail = card_values.get(cid, (None, "", ""))
        cards.append({
            "id": cid,
            "visible": bool(gate_open and value is not None),
            "value": value if gate_open else None,
            "unit": unit,
            "detail": detail,
        })
    return {
        "meta": {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "period": PERIOD,
        },
        "cards": cards,
    }


def run_report(client, dimensions, metrics):
    from google.analytics.data_v1beta.types import (DateRange, Dimension,
        Metric, RunReportRequest)
    req = RunReportRequest(property=PROPERTY,
        dimensions=[Dimension(name=d) for d in dimensions],
        metrics=[Metric(name=m) for m in metrics],
        date_ranges=[DateRange(**DATE_RANGE)])
    return client.run_report(req)


def main():
    if "--sample" in sys.argv:
        out = build_output(users=0, events=0)
        assert out["meta"]["period"] == PERIOD
        assert [c["id"] for c in out["cards"]] == CARD_IDS
        assert all(set(c) == {"id", "visible", "value", "unit", "detail"}
                   for c in out["cards"])
        assert all(c["visible"] is False and c["value"] is None
                   for c in out["cards"])
        # 舊 band 資料必須被過濾，只留真縣市且照路線順序
        assert filter_city_rows(
            [("band0", 9), ("台南", 2), ("band3", 4), ("桃園", 7),
             ("(not set)", 1)]) == [("桃園", 7), ("台南", 2)]
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    import os
    key = os.environ.get("GA4_SA_KEY_JSON")
    if not key:
        print("缺 GA4_SA_KEY_JSON（Actions secret）", file=sys.stderr); return 2
    from google.analytics.data_v1beta import BetaAnalyticsDataClient
    from google.oauth2 import service_account
    creds = service_account.Credentials.from_service_account_info(json.loads(key))
    client = BetaAnalyticsDataClient(credentials=creds)
    totals = run_report(client, [], ["totalUsers", "eventCount"])
    users = int(totals.rows[0].metric_values[0].value)
    events = int(totals.rows[0].metric_values[1].value)
    # TODO: 前置四項齊後，依註冊清單逐卡查詢填 card_values
    out = build_output(users, events)
    with open("stats.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"users={users} events={events} gate="
          f"{users >= MIN_USERS and events >= MIN_EVENTS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
