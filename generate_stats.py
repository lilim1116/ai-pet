#!/usr/bin/env python3
"""stats.json 產生器：GA4 Data API all-time 累計 -> stats.json。

欄位契約（2026-12-14 公司小幫手實查 stats.html 18 卡，總機確認）：
- meta 只讀 generated_at / period；period 必填（頁面不寫死累計口徑）。
- cards 為清單，每卡只讀 id / visible / value / unit / detail；
  visible=true 且 value 非 null 才顯示 value+unit，detail 缺省用預設文案。
- 門檻（>=30 人、>=100 事件）前端不驗算、只認 visible，判斷在產生端。
- visible=false 的卡 value=null、detail/unit 清空（detail 缺省用預設文案），
  不公開小樣本數字，否則 detail 會繞過門檻（2026-12-15 外包退回 T-002）。

需環境變數 GA4_SA_KEY_JSON（service account 金鑰，僅放 Actions secret）。
逐卡查詢（2026-12-15 補上）：只用後台實際註冊的 18 維度／21 指標
（實際註冊清單-20261215.md；先前轉述 19 維度有誤，實為 18）。
每卡獨立 try：查不到／未註冊／無資料的卡維持 null，不拖垮整份產出。
--metadata：用 SA 印 Data API 欄位清單（customEvent:*），供核對註冊狀態。
離線驗證輸出形狀：python3 generate_stats.py --sample
"""
import json, sys
from datetime import datetime, timezone

PROPERTY = "properties/569384411"
DATE_RANGE = {"start_date": "2025-01-01", "end_date": "today"}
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
    # 2026-12-16 成就牆 v2 新增：只用遊戲已送、腳本已在查的參數（result、cat_id）
    # 與 GA 內建維度 hour，不需要新增任何自訂定義。
    "choice_luck", "ammo_out", "cat_collector", "bedtime_hour",
]


def build_output(users, events, card_values=None):
    """依契約組 stats.json。card_values: {card_id: (value, unit, detail)}。"""
    gate_open = users >= MIN_USERS and events >= MIN_EVENTS
    card_values = card_values or {}
    cards = []
    for cid in CARD_IDS:
        value, unit, detail = card_values.get(cid, (None, "", ""))
        visible = bool(gate_open and value is not None)
        cards.append({
            "id": cid,
            "visible": visible,
            # visible=false 一律不公開小樣本數字：value=null，
            # detail（含各卡計數）與 unit 清空，前端 detail 缺省用預設文案。
            "value": value if visible else None,
            "unit": unit if visible else "",
            "detail": detail if visible else "",
        })
    return {
        "meta": {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "period": PERIOD,
        },
        "cards": cards,
    }


def run_report(client, dimensions, metrics, event=None):
    from google.analytics.data_v1beta.types import (DateRange, Dimension,
        Filter, FilterExpression, Metric, RunReportRequest)
    req = RunReportRequest(property=PROPERTY,
        dimensions=[Dimension(name=d) for d in dimensions],
        metrics=[Metric(name=m) for m in metrics],
        date_ranges=[DateRange(**DATE_RANGE)])
    if event:
        req.dimension_filter = FilterExpression(filter=Filter(
            field_name="eventName",
            string_filter=Filter.StringFilter(value=event)))
    return client.run_report(req)


def rows_of(resp):
    """-> [([dim...], [float metric...]), ...]"""
    return [([d.value for d in r.dimension_values],
             [float(m.value or 0) for m in r.metric_values])
            for r in resp.rows]


def dim_counts(client, dim, event=None):
    """自訂維度分布 -> [(值, eventCount)] 依量降冪，濾 (not set)。"""
    resp = run_report(client, [f"customEvent:{dim}"], ["eventCount"], event)
    out = [(d[0], int(m[0])) for d, m in rows_of(resp)
           if d[0] not in ("(not set)", "", "(other)")]
    return sorted(out, key=lambda x: -x[1])


def metric_sums(client, metrics, event=None):
    """自訂指標總和 -> (eventCount, {metric: sum})"""
    resp = run_report(client, [], ["eventCount"] +
                      [f"customEvent:{m}" for m in metrics], event)
    if not resp.rows:
        return 0, {m: 0.0 for m in metrics}
    vals = rows_of(resp)[0][1]
    return int(vals[0]), dict(zip(metrics, vals[1:]))


def pct(part, whole):
    return round(100.0 * part / whole, 1) if whole else None


def top_detail(counts, n=3):
    return "、".join(f"{k}：{v}" for k, v in counts[:n])


def card_values(client):
    """逐卡查詢 -> {card_id: (value, unit, detail)}；查不到的卡不放。"""
    out = {}

    def put(cid, fn):
        try:
            v = fn()
            if v is not None and v[0] is not None:
                out[cid] = v
        except Exception as e:  # 未註冊維度/無資料只跳過該卡
            print(f"card {cid} skipped: {e}", file=sys.stderr)

    def steps():
        c = dim_counts(client, "steps_bucket")
        return (c[0][0], "步區間", top_detail(c, 4)) if c else None
    put("steps_distribution", steps)

    def recipes():
        c = dim_counts(client, "recipe_id", "cooking_done")
        return (c[0][0], "", f"料理 Top 3：{top_detail(c)}") if c else None
    put("top_recipes", recipes)

    def pets():
        resp = run_report(client, ["date"], ["eventCount"], "pet_pet")
        days = [(d[0], int(m[0])) for d, m in rows_of(resp)]
        total = sum(v for _, v in days)
        if not days or not total:
            return None
        return (round(total / len(days), 1), "次/天",
                f"累計摸 {total} 次／{len(days)} 天有紀錄")
    put("pets_per_day", pets)

    def battle():
        n, s = metric_sums(client, ["turns"], "battle_end")
        if not n:
            return None
        res = dict(dim_counts(client, "result", "battle_end"))
        flee = pct(res.get("flee", 0), sum(res.values()))
        return (round(s["turns"] / n, 1), "回合",
                f"{n} 場戰鬥，逃跑率 {flee}%")
    put("battle_turns", battle)

    def horde():
        res = dict(dim_counts(client, "result", "zombie_wave_end"))
        total = sum(res.values())
        if not total:
            return None
        return (pct(res.get("survived", 0), total), "%",
                f"屍潮 {total} 次，存活 {res.get('survived', 0)} 次")
    put("horde_survival", horde)

    def food():
        c = dim_counts(client, "food_id", "pet_feed")
        return (c[0][0], "", f"餵食 Top 3：{top_detail(c)}") if c else None
    put("top_food", food)

    def dispatch():
        c = dim_counts(client, "cat_id", "cat_dispatched")
        if not c:
            return None
        res = dict(dim_counts(client, "result", "cat_returned"))
        total = sum(res.values())
        rate = pct(res.get("startled", 0), total) if total else 0
        return (c[0][0], "", f"派遣 Top 3：{top_detail(c)}；受驚率 {rate}%")
    put("cat_dispatch", dispatch)

    def city():
        c = dict(dim_counts(client, "reached_city", "explore_end"))
        got = filter_city_rows(list(c.items()))
        if not got:
            return None
        return (got[-1][0], "",
                "、".join(f"{k}：{v}" for k, v in got))
    put("city_reached", city)

    def ball():
        n, s = metric_sums(client,
            ["balls_thrown", "balls_caught", "balls_perfect"], "pet_play")
        if not s["balls_thrown"]:
            return None
        miss = pct(s["balls_thrown"] - s["balls_caught"], s["balls_thrown"])
        return (miss, "%",
                f"丟 {int(s['balls_thrown'])} 球、接中 {int(s['balls_caught'])}"
                f"、完美 {int(s['balls_perfect'])}（角色：少波）")
    put("ball_miss_rate", ball)

    def halfway():
        c = dim_counts(client, "return_reason", "explore_end")
        total = sum(v for _, v in c)
        if not c or not total:
            return None
        return (c[0][0], "",
                f"回家原因分布：{top_detail(c, 4)}（共 {total} 趟）")
    put("explore_halfway_home", halfway)

    def rare():
        c = dict(dim_counts(client, "event_rarity", "event_triggered"))
        total = sum(c.values())
        if not total:
            return None
        rare_n = c.get("rare", 0) + c.get("ultra_rare", 0)
        return (pct(rare_n, total), "%", f"事件 {total} 次，稀有 {rare_n} 次")
    put("rare_event_rate", rare)

    def shooting():
        n, s = metric_sums(client, ["shots", "hits"], "shooting_end")
        if not s["shots"]:
            return None
        return (pct(s["hits"], s["shots"]), "%",
                f"命中 {int(s['hits'])}／射擊 {int(s['shots'])}")
    put("shooting_accuracy", shooting)

    def depth():
        n, s = metric_sums(client, ["max_depth", "moves_count"], "explore_end")
        if not n:
            return None
        return (round(s["max_depth"] / n, 1), "格",
                f"{n} 趟探索，平均移動 {round(s['moves_count'] / n, 1)} 步")
    put("explore_depth", depth)

    def loot():
        c = dim_counts(client, "loot_total_bucket", "sleep_settlement")
        return (c[0][0], "件區間", f"累計件數分布：{top_detail(c, 4)}") if c else None
    put("loot_achievement", loot)

    def letters():
        n, s = metric_sums(client, ["letters_unlocked", "letters_total"],
                           "sleep_settlement")
        if not n:
            return None
        return (round(s["letters_unlocked"] / n, 1), "封",
                f"平均解鎖（{n} 次結算回報，總封數回報均值 "
                f"{round(s['letters_total'] / n, 1)}）")
    put("letters_unlocked", letters)

    def diary():
        n, s = metric_sums(client, ["diary_count"], "sleep_settlement")
        if not n:
            return None
        return (round(s["diary_count"] / n, 1), "篇",
                f"平均篇數（{n} 次結算回報，角色：少波）")
    put("diary_count", diary)

    def sleep():
        c = dim_counts(client, "sleep_duration_bucket", "wake_up")
        return (c[0][0], "", f"睡眠時長分布：{top_detail(c, 4)}") if c else None
    put("sleep_duration", sleep)

    def rest():
        res = dict(dim_counts(client, "result", "pet_rest"))
        started = res.get("started", 0)
        interrupted = res.get("interrupted", 0)
        base = started or sum(res.values())
        if not base:
            return None
        return (pct(interrupted, base), "%",
                f"開始休息 {started} 次、被打斷 {interrupted} 次、"
                f"完成 {res.get('completed', 0)} 次")
    put("rest_interrupted", rest)

    def choice_luck():
        # event_choice.result：success 撈到好處／neutral 沒事／fail 偷溜失敗
        res = dict(dim_counts(client, "result", "event_choice"))
        total = sum(res.values())
        if not total:
            return None
        keys = ["success", "neutral", "fail"]
        return (pct(res.get("success", 0), total), "%",
                "、".join(f"{k}：{res.get(k, 0)}" for k in keys) +
                f"；共 {total} 次選擇")
    put("choice_luck", choice_luck)

    def ammo_out():
        # shooting_end.result：win／out_of_ammo（子彈打光被貼身）／retreat
        res = dict(dim_counts(client, "result", "shooting_end"))
        total = sum(res.values())
        if not total:
            return None
        keys = ["win", "out_of_ammo", "retreat"]
        return (pct(res.get("out_of_ammo", 0), total), "%",
                "、".join(f"{k}：{res.get(k, 0)}" for k in keys) +
                f"；共 {total} 場")
    put("ammo_out", ammo_out)

    def cat_collector():
        c = dim_counts(client, "cat_id", "cat_recruited")
        if not c:
            return None
        return (len(c), "種", top_detail(c, 3))
    put("cat_collector", cat_collector)

    def bedtime_hour():
        # sleep_start 依 GA 內建維度 hour（資源設定的時區）；0–4 點算熬夜
        resp = run_report(client, ["hour"], ["eventCount"], "sleep_start")
        hours = sorted(((d[0], int(m[0])) for d, m in rows_of(resp)
                        if d[0].isdigit()), key=lambda x: -x[1])
        total = sum(v for _, v in hours)
        if not total:
            return None
        late = sum(v for h, v in hours if int(h) < 5)
        return (pct(late, total), "%",
                "、".join(f"{int(h)}：{v}" for h, v in hours[:5]) +
                f"；共 {total} 次")
    put("bedtime_hour", bedtime_hour)

    return out


def main():
    if "--sample" in sys.argv:
        out = build_output(users=0, events=0)
        assert out["meta"]["period"] == PERIOD
        assert [c["id"] for c in out["cards"]] == CARD_IDS
        assert all(set(c) == {"id", "visible", "value", "unit", "detail"}
                   for c in out["cards"])
        assert all(c["visible"] is False and c["value"] is None
                   for c in out["cards"])
        # T-002：門檻未過時 detail 不得洩漏小樣本數字；門檻過了照常顯示
        sample_values = {"pets_per_day": (3.0, "次/天", "累計摸 7 次／2 天有紀錄")}
        masked = build_output(users=5, events=10, card_values=sample_values)
        card = next(c for c in masked["cards"] if c["id"] == "pets_per_day")
        assert card == {"id": "pets_per_day", "visible": False,
                        "value": None, "unit": "", "detail": ""}, card
        shown = build_output(users=MIN_USERS, events=MIN_EVENTS,
                             card_values=sample_values)
        card = next(c for c in shown["cards"] if c["id"] == "pets_per_day")
        assert card["visible"] is True and card["value"] == 3.0
        assert card["unit"] == "次/天" and "7" in card["detail"], card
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
    if "--metadata" in sys.argv:
        from google.analytics.data_v1beta.types import GetMetadataRequest
        md = client.get_metadata(GetMetadataRequest(
            name=f"{PROPERTY}/metadata"))
        dims = sorted(d.api_name for d in md.dimensions
                      if d.api_name.startswith("custom"))
        mets = sorted(m.api_name for m in md.metrics
                      if m.api_name.startswith("custom"))
        print(json.dumps({"custom_dimensions": dims,
                          "custom_metrics": mets},
                         ensure_ascii=False, indent=2))
        return 0
    totals = run_report(client, [], ["totalUsers", "eventCount"])
    users = int(totals.rows[0].metric_values[0].value)
    events = int(totals.rows[0].metric_values[1].value)
    out = build_output(users, events, card_values(client))
    with open("stats.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"users={users} events={events} gate="
          f"{users >= MIN_USERS and events >= MIN_EVENTS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
