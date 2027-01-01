#!/usr/bin/env python3
"""stats.json 產生器：GA4 Data API all-time 累計 -> stats.json。

欄位契約（2026-12-14 公司小幫手實查 stats.html 18 卡，總機確認）：
- meta 只讀 generated_at / period；period 必填（頁面不寫死累計口徑）。
- cards 為清單，每卡只讀 id / visible / value / unit / detail；
  visible=true 且 value 非 null 才顯示 value+unit，detail 缺省用預設文案。
- 門檻（>=5 人、>=100 事件）前端不驗算、只認 visible，判斷在產生端。
- visible=false 的卡 value=null、detail/unit 清空（detail 缺省用預設文案），
  不公開小樣本數字，否則 detail 會繞過門檻（2026-12-15 外包退回 T-002）。

需環境變數 GA4_SA_KEY_JSON（service account 金鑰，僅放 Actions secret）。
逐卡查詢（2026-12-15 補上）：只用後台實際註冊的 18 維度／21 指標
（實際註冊清單-20261215.md；先前轉述 19 維度有誤，實為 18）。
每卡獨立 try：查不到／未註冊／無資料的卡維持 null，不拖垮整份產出。

T-124 第④段（2026-12-22）：全服頁去金銀銅的產生端配套——
- 城市卡修復：reached_city 同時認中文縣市名與英文 slug（taoyuan…tainan，
  全域 county 參數送的是 slug，兩邊格式不一致時舊版會整卡被過濾掉）；
  查詢先帶 explore_end、查不到再退回不帶事件過濾查一次（事件名對不上時
  仍救得回來）；人數改用 totalUsers（走到該縣的人），次數保留在 detail。
  GA 後台自訂定義（reached_city 與新維度 county/house_level/content_type/
  content_id 等）已由 Leo 於 2026-12-21 21:38 回報註冊完成，程式面只負責
  查詢與判定；若 workflow log 仍出現 card city_reached skipped，先查後台
  註冊與 SA 權限，不要改前端門檻。
- 新增八縣在地紀錄卡 county_<slug>（每縣一張，該縣走到的人 >=5 才給值，
  不足維持 visible=false，前端顯示資料累積中）：走到這縣的比例（value，
  reached_city 的 totalUsers／全服 totalUsers）、蓋到 Lv6 的人數
  （content_unlock house_level <slug>_lv6 的 totalUsers）、最常收的打卡點
  （content_unlock checkin <slug>_<1-5> 的 totalUsers 最大者）、兩隻屍王
  被打倒次數（content_unlock boss <slug>_heavy／<slug>_giant 的
  eventCount）、在地料理煮了幾次（cooking_done recipe_id，舊資料就有）。
  content_unlock 是第②段推送後才開始收的新事件：查不到時該段寫
  「資料累積中」，卡片照常顯示舊資料段（走到比例、在地料理），不整卡消失。
- 新增全服在地成就達成率卡 achievement_rates：value=全服 totalUsers
  （分母）、detail 為 content_unlock achievement 依 content_id 的
  totalUsers（只認 48 成就清單內的 id，未知 id 不公開）；前端算達成率。
  無資料維持 visible=false（資料累積中）。
- 向後相容：舊 stats.json（無新卡）前端照常渲染；新卡 id 附加在清單尾，
  既有 22 卡 id／順序／欄位不變。
T-199 趣味統計 v4（2026-12-30）新增兩張卡，附加在清單尾、舊卡不變：
- daily_rhythm「少波的一天」：GA 內建維度 hour × 四種活動
  （explore_end 出門探索／battle_end 打架／pet_feed 餵食／sleep_start 哄睡）
  的 eventCount。value=探索最多的那個小時，detail 帶四種活動 0-23 點的
  完整次數（前端畫 24 格×四列並算各自最熱門的小時＋次數）。四種活動
  總次數 <100 或查不到探索資料時不給值（前端顯示資料累積中）；全域門檻
  （>=5 人、>=100 事件）照舊在 build_output 判。
  注意：hour 是 GA 資源設定的時區，本機無法確認資源設定，交件時須確認
  資源時區是台北時間，不要假設已確認（yesterday 的「昨天」同理）。
- yesterday_report「昨日戰報」：date=昨天（資源時區，Data API 的
  "yesterday" 相對日期），查 explore_move 次數、battle_end＋shooting_end
  的 kills 加總、sleep_settlement 的 loot_items_today 加總、pet_pet 次數
  與當天 totalUsers。value=昨天人數，detail 依序帶四個數字＋人數。
  kills／loot_items_today 已在 2026-12-15 實際註冊清單 21 指標內，
  但查詢仍逐格容錯：某一格查不到就省略該鍵（前端該格寫資料累積中），
  不擋其他格。昨天人數 <5 時整卡只給 quiet 標記（value=0），不公開
  小數字，前端顯示「昨天比較安靜」。
T-211 步數卡修正：steps_bucket 只數 sleep_settlement（一人一天一筆，不再混
game_start 約九成）、列全部 17 區間、單位改「天」；平均步數只算有走路的天，
另列 0 步天佔比。sleep_settlement 新增整數參數 day_steps（當天步數池、
上限 30,000，GA 已註冊）：day_steps 總和累積到接近全期中點估算總量
（>=90%）才改用真值平均，累積前用區間中點估算並標「約」；查不到／無資料
退回中點估算，不拖垮整卡。value 改平均步數（步），detail 前段 17 區間天數、
後段平均與 0 步佔比。
T-213 步數區間合併（Leo 1/1 20:42 更正：顯示項目縮到現行 1/3）：detail
前段改列合併後 5 組（0／1–2,999／3,000–5,999／6,000–9,999／10,000+），
平均仍以原 17 區間中點（或 day_steps 真值）計算、0 步佔比與稱號門檻
1,000／6,000 都不變；遊戲 steps_bucket 代碼不動。
--metadata：用 SA 印 Data API 欄位清單（customEvent:*），供核對註冊狀態。
離線驗證輸出形狀：python3 generate_stats.py --sample
"""
import json, sys
from datetime import datetime, timezone

PROPERTY = "properties/569384411"
DATE_RANGE = {"start_date": "2025-01-01", "end_date": "today"}
MIN_USERS, MIN_EVENTS = 5, 100  # T-203：人數門檻 30 -> 5，事件門檻 100 不變
PERIOD = "開服以來累計"

# city_reached 卡：reached_city 自 2026-12-15 起改送真縣市（桃園→台南）；
# 更早的資料送的是深度帶 band0–band3，查詢彙總時一律過濾掉，
# 只認這 8 個縣市，避免舊 band 混進「走到哪個縣市」統計。
CITIES = ["桃園", "新竹", "苗栗", "台中", "彰化", "雲林", "嘉義", "台南"]
# 全域 county 參數與 content_id 用英文 slug（遊戲 CITIES 陣列），
# reached_city 送中文縣市名；兩種格式都認，避免格式不一致整卡被過濾掉。
CITY_SLUGS = ["taoyuan", "hsinchu", "miaoli", "taichung",
              "changhua", "yunlin", "chiayi", "tainan"]
SLUG_TO_CITY = dict(zip(CITY_SLUGS, CITIES))
CITY_TO_SLUG = dict(zip(CITIES, CITY_SLUGS))
# 每縣在地料理 recipe_id（achievements_v3 taste 成就：桃園 6 … 台南 13）
LOCAL_RECIPE = dict(zip(CITY_SLUGS, range(6, 14)))
LOCAL_RECIPE_NAME = {"taoyuan": "豆干滷味", "hsinchu": "米粉大餐",
                     "miaoli": "粄條湯", "taichung": "太陽餅茶點",
                     "changhua": "肉圓大餐", "yunlin": "花生湯",
                     "chiayi": "火雞肉飯大餐", "tainan": "牛肉湯大餐"}
# 每縣打卡點 1–5 名稱（遊戲 CHECKIN_DEFS，content_id=<slug>_<1-5>）
CHECKIN_NAMES = {
    "taoyuan": ["青埔高鐵站", "大溪老街", "桃園忠烈祠", "小烏來天空步道", "桃園的安全屋"],
    "hsinchu": ["東門城（迎曦門）", "南寮漁港", "北埔老街", "六福村", "新竹的安全屋"],
    "miaoli": ["後龍好望角", "通霄神社", "明德水庫吊橋", "龍騰斷橋", "苗栗的安全屋"],
    "taichung": ["國家歌劇院", "宮原眼科", "彩虹眷村", "高美濕地", "台中的安全屋"],
    "changhua": ["八卦山天空步道", "彰化孔廟", "鹿港龍山寺", "王功燈塔", "彰化的安全屋"],
    "yunlin": ["西螺大橋", "虎尾糖廠鐵橋", "劍湖山", "古坑綠色隧道", "雲林的安全屋"],
    "chiayi": ["民雄劉家古厝", "蘭潭", "阿里山神木", "北回歸線標誌", "嘉義的安全屋"],
    "tainan": ["井仔腳瓦盤鹽田", "四草綠色隧道", "林百貨", "奇美博物館", "台南的安全屋"],
}
# 48 在地成就 id（achievements_v3.json：每縣 5 + 旅程 8；前端有對照標題表，
# 這裡只用來過濾 content_id，未知 id 不公開）
ACHIEVEMENT_IDS = [
    f"{slug}_{kind}" for slug in CITY_SLUGS
    for kind in ("home", "postcards", "heavy", "giant", "taste")
] + ["all_homes", "all_postcards", "ending_a", "ending_b", "epilogue",
     "three_cats", "all_letters", "all_bosses"]


def normalize_city(value):
    """reached_city 值 -> 中文縣市名；認中文名與英文 slug，其餘回 None。"""
    v = str(value or "").strip()
    if v in CITIES:
        return v
    return SLUG_TO_CITY.get(v.lower())


def filter_city_rows(rows):
    """rows: [(reached_city, count), ...] -> 只留真縣市，依路線順序排。

    中文名與英文 slug 同縣時合併（兩種格式都可能進 GA）。"""
    counts = {}
    for raw, n in rows:
        city = normalize_city(raw)
        if city:
            counts[city] = counts.get(city, 0) + n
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
    # T-124 第④段：八縣在地紀錄（每縣走到的人 >=5 才給值）＋在地成就達成率
    *[f"county_{slug}" for slug in CITY_SLUGS],
    "achievement_rates",
    # T-199 v4：少波的一天（作息表）＋昨日戰報
    "daily_rhythm", "yesterday_report",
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


def run_report(client, dimensions, metrics, event=None, dim_filters=None,
               date_range=None):
    """dim_filters: [(欄位名, 值), ...] 與 event 一起 AND（content_unlock
    依 content_type 篩選用）。date_range 缺省用 all-time DATE_RANGE；
    昨日戰報傳 {"start_date": "yesterday", "end_date": "yesterday"}
    （相對日期以 GA 資源時區為準，交件時確認是台北時間）。"""
    from google.analytics.data_v1beta.types import (DateRange, Dimension,
        Filter, FilterExpression, FilterExpressionList, Metric,
        RunReportRequest)
    req = RunReportRequest(property=PROPERTY,
        dimensions=[Dimension(name=d) for d in dimensions],
        metrics=[Metric(name=m) for m in metrics],
        date_ranges=[DateRange(**(date_range or DATE_RANGE))])
    exprs = []
    if event:
        exprs.append(FilterExpression(filter=Filter(
            field_name="eventName",
            string_filter=Filter.StringFilter(value=event))))
    for field, value in dim_filters or []:
        exprs.append(FilterExpression(filter=Filter(
            field_name=field,
            string_filter=Filter.StringFilter(value=value))))
    if len(exprs) == 1:
        req.dimension_filter = exprs[0]
    elif exprs:
        req.dimension_filter = FilterExpression(
            and_group=FilterExpressionList(expressions=exprs))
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


def dim_users(client, dim, event=None):
    """自訂維度分布 -> [(值, totalUsers, eventCount)]，濾 (not set)。"""
    resp = run_report(client, [f"customEvent:{dim}"],
                      ["totalUsers", "eventCount"], event)
    return [(d[0], int(m[0]), int(m[1])) for d, m in rows_of(resp)
            if d[0] not in ("(not set)", "", "(other)")]


def content_unlock_counts(client, content_type):
    """content_unlock 依 content_id -> {content_id: (totalUsers, eventCount)}。
    新事件（第②段推送後才有資料）查不到／未註冊時回 {}，不拖垮其他段。"""
    try:
        resp = run_report(client, ["customEvent:content_id"],
                          ["totalUsers", "eventCount"], "content_unlock",
                          dim_filters=[("customEvent:content_type",
                                        content_type)])
    except Exception as e:
        print(f"content_unlock {content_type} skipped: {e}", file=sys.stderr)
        return {}
    return {d[0]: (int(m[0]), int(m[1])) for d, m in rows_of(resp)
            if d[0] not in ("(not set)", "", "(other)")}


def county_card(slug, reached_users, total_users, house_lv6_users,
                checkin_counts, boss_counts, local_cooked):
    """組一張八縣在地紀錄卡 -> (value, unit, detail) 或 None（樣本 <5）。
    checkin_counts/boss_counts: {content_id: (users, events)}；
    house_lv6_users/local_cooked: 數字或 None（無資料段寫資料累積中）。"""
    if not total_users or reached_users is None or reached_users < MIN_USERS:
        return None
    city = SLUG_TO_CITY[slug]
    segs = [f"走到{city}：{reached_users} 人"]
    segs.append("蓋到 Lv6：" + (f"{house_lv6_users} 人"
                                if house_lv6_users is not None
                                else "資料累積中"))
    spots = [(CHECKIN_NAMES[slug][i - 1], checkin_counts.get(f"{slug}_{i}"))
             for i in range(1, 6)]
    spots = [(name, v[0]) for name, v in spots if v]
    if spots:
        name, users = max(spots, key=lambda x: x[1])
        segs.append(f"最常收的打卡點：{name}（{users} 人）")
    else:
        segs.append("最常收的打卡點：資料累積中")
    for kind, label in (("heavy", "重擊型屍王"), ("giant", "巨體型屍王")):
        v = boss_counts.get(f"{slug}_{kind}")
        segs.append(f"{label}被打倒：" + (f"{v[1]} 次" if v else "資料累積中"))
    segs.append(f"{LOCAL_RECIPE_NAME[slug]}煮了：" +
                (f"{local_cooked} 次" if local_cooked is not None
                 else "資料累積中"))
    return (pct(reached_users, total_users), "%", "；".join(segs))


def achievement_card(counts, total_users):
    """counts: {content_id: (users, events)} -> (分母, '人', detail) 或 None。
    只認 48 成就 id；完全無資料回 None（前端資料累積中）。"""
    known = [(cid, counts[cid][0]) for cid in ACHIEVEMENT_IDS
             if cid in counts]
    if not total_users or not known:
        return None
    return (total_users, "人", "、".join(f"{cid}：{users}"
                                         for cid, users in known))


def pct(part, whole):
    return round(100.0 * part / whole, 1) if whole else None


def top_detail(counts, n=3):
    return "、".join(f"{k}：{v}" for k, v in counts[:n])


# T-211 步數區間（遊戲 stepsBucket：0、1_999、每千一格、15000_plus，共 17 格）
STEPS_BUCKETS = (["0", "1_999"]
                 + [f"{lo}_{lo + 999}" for lo in range(1000, 15000, 1000)]
                 + ["15000_plus"])

# T-213 顯示合併組：17 區間 -> 5 組（現行 1/3 以內），切點保留稱號門檻
# 6,000 邊界；平均估算仍用原 17 區間中點，不受合併影響。
STEPS_GROUPS = [
    ("0", ["0"]),
    ("1_2999", ["1_999", "1000_1999", "2000_2999"]),
    ("3000_5999", ["3000_3999", "4000_4999", "5000_5999"]),
    ("6000_9999", ["6000_6999", "7000_7999", "8000_8999", "9000_9999"]),
    ("10000_plus", ["10000_10999", "11000_11999", "12000_12999",
                    "13000_13999", "14000_14999", "15000_plus"]),
]


def steps_midpoint(code):
    """區間中點（估算用）：1_999->500、6000_6999->6499.5、
    15000_plus 以步數池上限 30,000 為頂 -> 22500。未知代碼回 0。"""
    if code == "0":
        return 0.0
    if code == "1_999":
        return 500.0
    if code == "15000_plus":
        return 22500.0
    try:
        lo, hi = code.split("_")
        return (int(lo) + int(hi)) / 2
    except (ValueError, AttributeError):
        return 0.0


def steps_card(counts, day_steps_sum=None):
    """步數卡 -> (平均步數, '步', detail) 或 None（無結算天數）。

    counts: sleep_settlement 的 steps_bucket 分布 [(區間, 天數)]（一天一筆）。
    平均只算有走路的天（不含 0 步），detail 列合併後 5 組天數＋0 步佔比
    （T-213；平均以原 17 區間中點估算，不因合併改變）。
    day_steps_sum: sleep_settlement 的 day_steps 指標總和（新參數，舊結算
    沒有）；分母是全期有走路天數，總和未累積到中點估算總量 90% 前用中點
    估算標「約」，達到才用真值（且總和不得超過 30,000×有走路天數，
    超過視為資料不一致、維持估算）。"""
    by = {}
    for code, n in counts or []:
        if code in STEPS_BUCKETS:
            by[code] = by.get(code, 0) + int(n)
    total = sum(by.values())
    if not total:
        return None
    zero = by.get("0", 0)
    walking = total - zero
    mid_total = sum(steps_midpoint(c) * n for c, n in by.items() if c != "0")
    approx, avg = True, 0
    if walking:
        avg = round(mid_total / walking)
        if (day_steps_sum and 0 < day_steps_sum <= 30000 * walking
                and mid_total and day_steps_sum >= 0.9 * mid_total):
            avg, approx = round(day_steps_sum / walking), False
    detail = ("、".join(f"{g}：{sum(by.get(c, 0) for c in codes)}"
                         for g, codes in STEPS_GROUPS)
              + f"；平均步數（有走路的天）："
                f"{'約 ' if approx and walking else ''}{avg} 步"
              + f"；0步的天佔 {pct(zero, total)}%（{zero}/{total} 天）")
    return (avg, "步", detail)


# T-199 作息表四種活動（事件名 -> 前端列名在 stats.html 對照）
RHYTHM_EVENTS = ["explore_end", "battle_end", "pet_feed", "sleep_start"]
YESTERDAY = {"start_date": "yesterday", "end_date": "yesterday"}


def rhythm_card(hours_by_event):
    """hours_by_event: {event: [24 個次數]} -> (探索峰值小時, '點', detail)
    或 None（無探索資料／四種活動總次數 <100，資料累積中）。
    detail 帶四種活動完整 0-23 點次數，前端算各自最熱門的小時＋次數。"""
    explore = hours_by_event.get("explore_end") or []
    total = sum(sum(hours_by_event.get(ev) or []) for ev in RHYTHM_EVENTS)
    if not explore or not any(explore) or total < MIN_EVENTS:
        return None
    peak = max(range(24), key=lambda h: explore[h] if h < len(explore) else 0)
    segs = []
    for ev in RHYTHM_EVENTS:
        hours = hours_by_event.get(ev) or [0] * 24
        segs.append(ev + "：" + ",".join(
            f"{h}={int(hours[h]) if h < len(hours) else 0}" for h in range(24)))
    return (peak, "點", "；".join(segs))


def yesterday_card(users, moves, kills, loot, pets):
    """昨日戰報 -> (昨天人數, '人', detail)；users 查不到回 None，
    人數 <5 只給 quiet 標記不公開小數字。kills／loot 為 None（查不到／
    未註冊）時省略該鍵，前端該格寫資料累積中，不擋其他格。"""
    if users is None:
        return None
    if users < 5:
        return (0, "人", "quiet：1")
    parts = [f"users：{int(users)}"]
    if moves is not None:
        parts.append(f"moves：{int(moves)}")
    if kills is not None:
        parts.append(f"kills：{int(kills)}")
    if loot is not None:
        parts.append(f"loot：{int(loot)}")
    if pets is not None:
        parts.append(f"pets：{int(pets)}")
    return (int(users), "人", "、".join(parts))


def card_values(client, total_users=None):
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
        # T-211：只數 sleep_settlement（一人一天一筆），不混 game_start；
        # day_steps 查不到／未註冊只退回中點估算，不拖垮整卡。
        c = dim_counts(client, "steps_bucket", "sleep_settlement")
        if not c:
            return None
        day_steps_sum = None
        try:
            _, s = metric_sums(client, ["day_steps"], "sleep_settlement")
            day_steps_sum = s.get("day_steps") or None
        except Exception as e:
            print(f"steps day_steps skipped: {e}", file=sys.stderr)
        return steps_card(c, day_steps_sum)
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

    # 城市卡與八縣卡共用 reached_city 人數：先帶 explore_end 查，
    # 查不到真縣市再退回不帶事件過濾（事件名對不上時救回來）；
    # 兩次都查不到才讓卡維持資料累積中（後台註冊見檔頭註解）。
    reached = {}

    def load_reached():
        if reached:
            return reached
        for event in ("explore_end", None):
            try:
                rows = dim_users(client, "reached_city", event)
            except Exception as e:
                print(f"reached_city ({event}) skipped: {e}",
                      file=sys.stderr)
                continue
            users = dict(filter_city_rows([(v, u) for v, u, _ in rows]))
            if users:
                events = dict(filter_city_rows([(v, n) for v, _, n in rows]))
                reached.update(users=users, events=events)
                return reached
        return reached

    def city():
        got = load_reached().get("users") or {}
        if not got:
            return None
        ordered = [(c, got[c]) for c in CITIES if c in got]
        return (ordered[-1][0], "",
                "、".join(f"{k}：{v}" for k, v in ordered))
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

    # ---- T-124 第④段：八縣在地紀錄＋在地成就達成率 ----
    # content_unlock 各 content_type 各查一次，八縣共用；查不到回 {}
    # （新事件推送前／維度未註冊），對應段落顯示資料累積中。
    def county_cards():
        users_by_city = load_reached().get("users") or {}
        if not users_by_city or not total_users:
            return
        house = content_unlock_counts(client, "house_level")
        checkin = content_unlock_counts(client, "checkin")
        boss = content_unlock_counts(client, "boss")
        try:
            cooked = dict(dim_counts(client, "recipe_id", "cooking_done"))
        except Exception as e:
            print(f"cooking_done skipped: {e}", file=sys.stderr)
            cooked = {}
        for slug in CITY_SLUGS:
            lv6 = house.get(f"{slug}_lv6")
            card = county_card(
                slug, users_by_city.get(SLUG_TO_CITY[slug]), total_users,
                lv6[0] if lv6 else None, checkin, boss,
                cooked.get(str(LOCAL_RECIPE[slug])))
            if card is not None:
                out[f"county_{slug}"] = card
    try:
        county_cards()
    except Exception as e:
        print(f"county cards skipped: {e}", file=sys.stderr)

    def achievements():
        return achievement_card(
            content_unlock_counts(client, "achievement"), total_users)
    put("achievement_rates", achievements)

    # ---- T-199：少波的一天（hour × 四種活動）----
    # hour 是 GA 資源設定的時區；交件時確認資源時區是台北時間（見檔頭）。
    def daily_rhythm():
        hours_by_event = {}
        for ev in RHYTHM_EVENTS:
            try:
                resp = run_report(client, ["hour"], ["eventCount"], ev)
                hours = [0] * 24
                for d, m in rows_of(resp):
                    if d[0].isdigit() and int(d[0]) < 24:
                        hours[int(d[0])] = int(m[0])
                hours_by_event[ev] = hours
            except Exception as e:  # 單一活動查不到不拖垮整卡
                print(f"daily_rhythm {ev} skipped: {e}", file=sys.stderr)
        return rhythm_card(hours_by_event)
    put("daily_rhythm", daily_rhythm)

    # ---- T-199：昨日戰報（date=昨天，資源時區）----
    def yesterday_report():
        def event_count(event):
            resp = run_report(client, [], ["eventCount"], event,
                              date_range=YESTERDAY)
            return int(rows_of(resp)[0][1][0]) if resp.rows else 0

        def metric_sum(event, metric):
            # kills／loot_items_today 已註冊（2026-12-15 清單 21 指標），
            # 仍逐格容錯：查不到回 None，該格資料累積中、不擋其他格。
            try:
                resp = run_report(client, [], [f"customEvent:{metric}"],
                                  event, date_range=YESTERDAY)
                return float(rows_of(resp)[0][1][0]) if resp.rows else 0.0
            except Exception as e:
                print(f"yesterday {event}.{metric} skipped: {e}",
                      file=sys.stderr)
                return None

        resp = run_report(client, [], ["totalUsers"], date_range=YESTERDAY)
        users = int(rows_of(resp)[0][1][0]) if resp.rows else 0
        if users < 5:
            return yesterday_card(users, None, None, None, None)
        moves = pets = None
        try:
            moves = event_count("explore_move")
        except Exception as e:
            print(f"yesterday explore_move skipped: {e}", file=sys.stderr)
        try:
            pets = event_count("pet_pet")
        except Exception as e:
            print(f"yesterday pet_pet skipped: {e}", file=sys.stderr)
        kills_parts = [metric_sum("battle_end", "kills"),
                       metric_sum("shooting_end", "kills")]
        kills = (sum(v for v in kills_parts if v is not None)
                 if any(v is not None for v in kills_parts) else None)
        loot = metric_sum("sleep_settlement", "loot_items_today")
        return yesterday_card(users, moves, kills, loot, pets)
    put("yesterday_report", yesterday_report)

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
        # T-124④：英文 slug 與中文名同縣合併、未知值濾掉
        assert filter_city_rows(
            [("taoyuan", 3), ("桃園", 4), ("tainan", 1),
             ("nowhere", 9)]) == [("桃園", 7), ("台南", 1)]
        # 八縣卡：樣本 <5 不給值；>=5 組卡（T-203），新事件無資料段寫資料累積中
        assert county_card("taoyuan", 4, 100, None, {}, {}, 43) is None
        assert county_card("taoyuan", 5, 100, None, {}, {}, 43) is not None
        assert county_card("taoyuan", 29, 100, None, {}, {}, 43) is not None
        card = county_card("taoyuan", 62, 100, None, {}, {}, 43)
        assert card[0] == 62.0 and card[1] == "%", card
        assert "走到桃園：62 人" in card[2] and "豆干滷味煮了：43 次" in card[2]
        assert card[2].count("資料累積中") == 4, card
        full = county_card("taichung", 40, 100, 12,
                           {"taichung_4": (25, 25), "taichung_1": (10, 10)},
                           {"taichung_heavy": (9, 30),
                            "taichung_giant": (5, 18)}, 7)
        assert "蓋到 Lv6：12 人" in full[2], full
        assert "最常收的打卡點：高美濕地（25 人）" in full[2], full
        assert "重擊型屍王被打倒：30 次" in full[2], full
        assert "巨體型屍王被打倒：18 次" in full[2], full
        # 成就達成率：只認 48 id、無資料回 None、分母為全服人數
        assert achievement_card({}, 100) is None
        assert achievement_card({"unknown_id": (5, 5)}, 100) is None
        ach = achievement_card({"taoyuan_home": (12, 12),
                                "ending_b": (3, 3)}, 100)
        assert ach == (100, "人", "taoyuan_home：12、ending_b：3"), ach
        assert len(ACHIEVEMENT_IDS) == 48
        # T-199 作息表：探索峰值小時、四列完整 24 格；總次數 <100 不給值
        explore = [0] * 24; explore[23] = 120; explore[22] = 90
        battle = [0] * 24; battle[1] = 80
        feed = [0] * 24; feed[19] = 60
        sleep = [0] * 24; sleep[23] = 70
        rhythm = rhythm_card({"explore_end": explore, "battle_end": battle,
                              "pet_feed": feed, "sleep_start": sleep})
        assert rhythm[0] == 23 and rhythm[1] == "點", rhythm
        assert rhythm[2].count("；") == 3, rhythm
        assert "explore_end：0=0" in rhythm[2] and "23=120" in rhythm[2]
        assert "battle_end：" in rhythm[2] and "1=80" in rhythm[2]
        assert rhythm_card({"explore_end": [1] * 24}) is None  # 總次數 <100
        assert rhythm_card({}) is None
        # T-199 昨日戰報：人數 <5 只給 quiet、不公開小數字；kills/loot
        # 查不到（None）省略該鍵、不擋其他格；users 查不到整卡不給值
        assert yesterday_card(4, 999, 999, 999, 999) == (0, "人", "quiet：1")
        assert yesterday_card(None, 1, 1, 1, 1) is None
        yday = yesterday_card(23, 1280, 3100, 860, 410)
        assert yday == (23, "人",
                        "users：23、moves：1280、kills：3100、loot：860、pets：410"), yday
        partial = yesterday_card(23, 1280, None, None, 410)
        assert "kills" not in partial[2] and "loot" not in partial[2], partial
        assert "moves：1280" in partial[2] and "pets：410" in partial[2]
        # 新卡在資料不足（全域門檻未過）時 visible=false、value=null
        new_values = {"daily_rhythm": rhythm, "yesterday_report": yday}
        masked_new = build_output(users=5, events=10, card_values=new_values)
        for cid in ("daily_rhythm", "yesterday_report"):
            card = next(c for c in masked_new["cards"] if c["id"] == cid)
            assert card["visible"] is False and card["value"] is None, card
            assert card["detail"] == "" and card["unit"] == "", card
        shown_new = build_output(users=MIN_USERS, events=MIN_EVENTS,
                                 card_values=new_values)
        for cid in ("daily_rhythm", "yesterday_report"):
            card = next(c for c in shown_new["cards"] if c["id"] == cid)
            assert card["visible"] is True and card["value"] is not None, card
        # T-211/T-213 步數卡：合併後 5 組、平均只算有走路的天、0 步佔比另列
        assert [c for _, codes in STEPS_GROUPS for c in codes] == STEPS_BUCKETS
        assert steps_card([]) is None  # 只有 game_start／無結算 -> 不給值
        assert steps_card([("0", 7)]) == (
            0, "步", steps_card([("0", 7)])[2])
        zero_only = steps_card([("0", 7)])
        assert "0步的天佔 100.0%（7/7 天）" in zero_only[2], zero_only
        assert "約" not in zero_only[2], zero_only
        mix = steps_card([("0", 10), ("1_999", 10), ("6000_6999", 10),
                          ("15000_plus", 10), ("unknown_x", 99)])
        # 中點估算：(500+6499.5+22500)*10/30 = 9833.16 -> 約 9833，未知區間不計
        assert mix[0] == 9833 and mix[1] == "步", mix
        assert "平均步數（有走路的天）：約 9833 步" in mix[2], mix
        assert "0步的天佔 25.0%（10/40 天）" in mix[2], mix
        # T-213：17 區間合併為 5 組（0／1_2999／3000_5999／6000_9999／
        # 10000_plus），平均 9833 與 0 步佔比與合併前相同
        assert mix[2].split("；")[0] == (
            "0：10、1_2999：10、3000_5999：0、6000_9999：10、10000_plus：10"), mix
        # day_steps 累積不足（總和遠小於中點總量）維持約；累積足夠改真值
        small = steps_card([("0", 10), ("6000_6999", 10)], day_steps_sum=1000)
        assert "約" in small[2], small
        exact = steps_card([("0", 10), ("1_999", 10), ("6000_6999", 10),
                            ("15000_plus", 10)], day_steps_sum=300000)
        assert exact[0] == 10000 and "約" not in exact[2], exact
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
    out = build_output(users, events, card_values(client, users))
    with open("stats.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"users={users} events={events} gate="
          f"{users >= MIN_USERS and events >= MIN_EVENTS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
