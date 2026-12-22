"""サイト生成スクリプト。標準ライブラリのみで動く。

環境変数 RAKUTEN_APP_ID / RAKUTEN_ACCESS_KEY があれば楽天市場商品検索APIから
価格を取得し、なければサンプルデータで生成する（動作確認用。noindex を付ける）。
取得したデータはファイルに保存せず、生成したHTMLにだけ反映する。
"""
import datetime
import html
import json
import math
import os
import re
import shutil
import statistics
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zlib
from pathlib import Path

ROOT = Path(__file__).parent
DIST = ROOT / "dist"
ENDPOINT = "https://openapi.rakuten.co.jp/ichibams/api/IchibaItem/Search/20260701"
REQUEST_INTERVAL = 1.5  # 秒。1秒1回程度の制限に対する余裕

APP_ID = os.environ.get("RAKUTEN_APP_ID", "")
ACCESS_KEY = os.environ.get("RAKUTEN_ACCESS_KEY", "")
AFFILIATE_ID = os.environ.get("RAKUTEN_AFFILIATE_ID", "")
LIVE = bool(APP_ID and ACCESS_KEY)

SITE = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))
JST = datetime.timezone(datetime.timedelta(hours=9))
NOW = datetime.datetime.now(JST)
STAMP = NOW.strftime("%Y年%m月%d日 %H:%M")

CREDIT = (
    '<!-- Rakuten Web Services Attribution Snippet FROM HERE -->\n'
    '<a href="https://webservice.rakuten.co.jp/" target="_blank"><img src="https://webservice.rakuten.co.jp/img/credit/200709/credit_22121.gif" border="0" alt="Rakuten Web Service Center" title="Rakuten Web Service Center" width="221" height="21"/></a>\n'
    '<!-- Rakuten Web Services Attribution Snippet TO HERE -->'
)

NAV = [("", "トップ"), ("tanka/", "日用品・食品"), ("pc/", "PCパーツ"), ("gadget/", "ガジェット"),
       ("denki/", "電気代"), ("size/", "サイズ早見表"), ("tools/", "計算ツール"), ("about/", "このサイトについて")]

# 楽天APIを使うセクション。(データファイル名, ページの種類) を並べる。
# value: スコア÷価格のランキング / unit: 単価のランキング / cheapest: 区分ごとの最安
SECTIONS = [
    ("tanka/", "日用品・食品の単価比較", "内容量の違う商品を、同じ量あたりの実質価格で比べます。",
     [("protein", "unit"), ("rice", "unit"), ("water", "unit"), ("paper", "unit"), ("tissue", "unit"), ("diaper", "unit"), ("petfood", "unit"), ("copypaper", "unit"), ("dishtab", "unit"), ("wipes", "unit"), ("kandenchi", "unit"), ("kairo", "unit"), ("regiroll", "unit"), ("danboru", "unit"), ("tansan", "unit"), ("opptape", "unit"), ("stretchfilm", "unit")]),
    ("pc/", "PCパーツの価格比較", "グラフィックボード、CPU、SSD、メモリなどを、楽天市場の実質価格で比べます。",
     [("gpu", "value"), ("cpu", "value"), ("ssd", "unit"), ("memory", "unit"), ("hdd", "unit"), ("psu", "unit"), ("monitor", "cheapest")]),
    ("gadget/", "ガジェットの価格比較", "microSDカード、USBメモリ、モバイルバッテリー、リン酸鉄バッテリーを、楽天市場の実質価格で比べます。",
     [("sdcard", "unit"), ("usbmemory", "unit"), ("battery", "unit"), ("lifepo4", "unit")]),
]

stats = {"ok": 0, "fail": 0}
_last_request = 0.0
PAGES = []
STATUS = []
TILES = {}  # トップと分野ページに並べる品目。{ページのパス: tile() の引数}

# 一覧のすぐ下に出す「一緒に買うなら」の品目。左のページに、右の品目を並べる。無いページは同じ分野の先頭4つになる
TOGETHER = {
    "protein": ["water", "tansan", "rice", "dishtab"], "rice": ["water", "tansan", "protein", "dishtab"],
    "water": ["tansan", "rice", "kandenchi", "paper"], "tansan": ["water", "rice", "protein", "paper"],
    "paper": ["tissue", "dishtab", "wipes", "water"], "tissue": ["paper", "wipes", "dishtab", "kairo"],
    "diaper": ["wipes", "tissue", "paper", "water"], "wipes": ["diaper", "tissue", "paper", "water"],
    "petfood": ["paper", "tissue", "water", "rice"], "dishtab": ["paper", "tissue", "rice", "tansan"],
    "kandenchi": ["kairo", "battery", "water", "sdcard"], "kairo": ["kandenchi", "water", "tissue", "battery"],
    "copypaper": ["regiroll", "opptape", "danboru", "usbmemory"], "regiroll": ["copypaper", "opptape", "danboru", "kandenchi"],
    "danboru": ["opptape", "stretchfilm", "copypaper", "regiroll"], "opptape": ["danboru", "stretchfilm", "copypaper", "regiroll"],
    "stretchfilm": ["danboru", "opptape", "copypaper", "regiroll"],
    "gpu": ["cpu", "psu", "memory", "monitor"], "cpu": ["gpu", "memory", "ssd", "psu"], "ssd": ["memory", "hdd", "cpu", "usbmemory"],
    "memory": ["cpu", "ssd", "gpu", "psu"], "hdd": ["ssd", "usbmemory", "psu", "sdcard"], "psu": ["gpu", "cpu", "memory", "ssd"],
    "monitor": ["gpu", "cpu", "ssd", "memory"],
    "sdcard": ["usbmemory", "battery", "ssd", "kandenchi"], "usbmemory": ["sdcard", "ssd", "hdd", "battery"],
    "battery": ["sdcard", "kandenchi", "usbmemory", "lifepo4"], "lifepo4": ["battery", "kandenchi", "sdcard", "water"],
}

# 品名検索で、ページの題名や区分名に出てこない呼び方を拾うための言葉
SEARCH_WORDS = {
    "protein": "ぷろていん WPC SAVAS", "rice": "こめ 米 白米", "water": "みず ミネラルウォーター 天然水", "paper": "といれっとぺーぱー トイペ",
    "tissue": "てぃっしゅ", "diaper": "おむつ オムツ ベビー 赤ちゃん", "petfood": "犬 猫 いぬ ねこ ペット", "copypaper": "プリンター 用紙 印刷",
    "dishtab": "食洗機 しょくせんき 洗剤", "wipes": "お尻拭き ベビー 赤ちゃん ウェットティッシュ", "kandenchi": "かんでんち 電池", "kairo": "ホッカイロ",
    "regiroll": "レシート レジ", "danboru": "段ボール 引越し 箱 梱包", "tansan": "たんさんすい 強炭酸", "opptape": "梱包 ガムテープ 透明テープ",
    "stretchfilm": "梱包 ラップ", "gpu": "グラボ ビデオカード", "cpu": "プロセッサー", "ssd": "ストレージ", "memory": "RAM", "hdd": "ハードディスク ストレージ",
    "psu": "電源", "monitor": "ディスプレイ 液晶", "sdcard": "SDカード マイクロSD", "usbmemory": "USBメモリー", "battery": "充電器 携帯", "lifepo4": "サブバッテリー",
}


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


# ---------- 商品名の照合 ----------

SEPARATORS = r"[\s\-‐ー_/]"
UNIT_ALIASES = {"キロ": "KG", "リットル": "L"}


def norm(text):
    """全角半角と大文字小文字の違いを吸収する。"""
    # 商標記号は NFKC で "TM" になり型番の照合を壊すので先に消す
    return unicodedata.normalize("NFKC", re.sub("[™®©]", "", text)).upper()


def has_token(name, token):
    """空白やハイフンの有無を無視して token を探す（"RTX5070" は "RTX 5070" に一致）。

    別の語の一部には一致させない。"5KG" は "15KG" に、"B570" は "B570170K" に、
    "ARC" は "BARCO" に一致しない。
    """
    chars = re.sub(SEPARATORS, "", norm(token))
    before = ""
    if chars[:1].isdigit():
        before = r"(?<![\d.])"
    elif chars[:1].isascii() and chars[:1].isalpha() and len(chars) <= 4:
        # 長いトークンは "GEFORCERTX5070" のような連結表記を拾えるよう前方は縛らない
        before = r"(?<![A-Z])"
    after = r"(?![A-Z0-9])" if chars[-1:].isascii() and chars[-1:].isalnum() else ""
    pattern = before + (SEPARATORS + "*").join(re.escape(c) for c in chars) + after
    return re.search(pattern, name) is not None


def distinct_sizes(name, units):
    """units の単位で書かれた量を重複なく集める（"5kg 10kg 選べる" → 2種類）。"""
    pattern = r"(?<![\d.])(\d+(?:\.\d+)?)\s*(" + "|".join(re.escape(u) for u in units) + r")(?![A-Z])"
    return {(float(number), UNIT_ALIASES.get(unit, unit)) for number, unit in re.findall(pattern, name)}


def matches(item_name, must, exclude, single_units=None, max_sizes=1):
    """must は「いずれかを含む」グループのリスト。全グループを満たし、exclude を含まなければ一致。"""
    name = norm(item_name)
    # 複数の容量が書かれた出品は「選べる容量」で、表示価格が最小サイズのものなので外す。
    # "58枚×3（174枚）" のように同じ商品で2通り書かれる単位は max_sizes=2 で許す
    if single_units and len(distinct_sizes(name, single_units)) > max_sizes:
        return False
    if any(has_token(name, t) for t in exclude):
        return False
    return all(any(has_token(name, t) for t in group) for group in must)


def parse_amount(item_name, rules):
    """商品名から内容量を読む。rules は [正規表現, 倍率] のリストで、最初に一致したものを使う。

    グループが2つある規則は掛け合わせる（"500ML×24本" → 500×24×倍率）。
    """
    compact = re.sub(r"\s", "", norm(item_name))
    for pattern, scale in rules:
        found = re.search(pattern, compact)
        if found:
            value = scale
            for group in found.groups():
                value *= float(group)
            return value
    return None


# ---------- 楽天API ----------

def api_search(keyword, min_price, page=1, ng_keyword="", max_price=None, sort="+itemPrice"):
    global _last_request
    query = {
        "applicationId": APP_ID,
        "accessKey": ACCESS_KEY,
        "keyword": keyword,
        "format": "json",
        "formatVersion": 2,
        "hits": 30,
        "page": page,
        "sort": sort,
        "availability": 1,
        "minPrice": min_price,
    }
    if AFFILIATE_ID:
        query["affiliateId"] = AFFILIATE_ID
    if ng_keyword:
        query["NGKeyword"] = ng_keyword
    if max_price:
        query["maxPrice"] = max_price
    parts = urllib.parse.urlsplit(SITE["base_url"])
    origin = f"{parts.scheme}://{parts.netloc}"
    request = urllib.request.Request(
        ENDPOINT + "?" + urllib.parse.urlencode(query),
        # 楽天側の「許可されたWebサイト」と照合されるので、公開サイトのURLを名乗る
        headers={"Referer": SITE["base_url"], "Origin": origin, "User-Agent": "hikaku-site-builder"},
    )
    for attempt in range(3):
        wait = REQUEST_INTERVAL - (time.monotonic() - _last_request)
        if wait > 0:
            time.sleep(wait)
        _last_request = time.monotonic()
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                stats["ok"] += 1
                return json.loads(response.read().decode("utf-8")).get("Items", [])
        except urllib.error.HTTPError as error:
            if error.code == 404:  # 該当なし
                stats["ok"] += 1
                return []
            # URLにはキーが含まれるので出さない。応答本文のエラー内容だけを出す
            detail = error.read().decode("utf-8", "replace")[:200].replace("\n", " ")
            print(f"  API error {error.code} ({keyword}) attempt {attempt + 1}: {detail}", file=sys.stderr)
            if error.code not in (429, 500, 503):
                break
            time.sleep(5 * (attempt + 1))
        except (urllib.error.URLError, TimeoutError) as error:
            print(f"  network error ({keyword}): {type(error).__name__}", file=sys.stderr)
            time.sleep(5)
    stats["fail"] += 1
    if stats["ok"] == 0 and stats["fail"] >= 3:
        # 認証や設定の問題なので、残りを試さずに止める（前回の公開内容が残る）
        sys.exit("first API requests all failed; aborting so the previous deployment stays")
    return None


def sample_items(spec):
    """APIキーがないときの仮データ。実在の価格ではない。"""
    price = int(spec["min_price"] * 1.7 // 10 * 10)
    name = spec["name"] + " " + " ".join(g[0] for g in spec["must"])
    return [{"itemName": name, "itemPrice": price, "pointRate": 1, "postageFlag": 0,
             "shopName": "サンプル店", "itemUrl": "#", "mediumImageUrls": []}]


FREE_SHIPPING_LINE = 3980  # 楽天では、この額以上で送料無料になる店が多い


def extra_postage(offer):
    """送料が別にかかる見込みの出品か。送料の額はAPIで取れず単価に足せないので、送料込みの後ろに並べる。"""
    return offer["postage_extra"] and offer["price"] < FREE_SHIPPING_LINE


def rank_key(offer):
    return extra_postage(offer), offer["unit_price"]


def offers_for(spec, common_exclude, ng_keyword="", limit=1, siblings=()):
    """spec に一致する出品を、内容量あたりの実質価格が安い順に返す。取得失敗は None。

    送料が別にかかる見込みの出品は、送料込みの後ろに回す（rank_key）。

    siblings は同じ表に並ぶ他の spec。複数モデルから選ぶ形式の出品は、表示価格が
    最安モデルのものなので、他の spec にも一致する出品は外す。
    """
    exclude = common_exclude + spec.get("exclude", []) + ["ふるさと納税"]
    single_units = spec.get("single_units") or (["KG", "キロ"] if spec.get("single_size") else None)

    def is_other_model(name):
        return any(
            other is not spec and matches(name, other["must"], other.get("exclude", []))
            for other in siblings
        )

    ng_keyword = " ".join(filter(None, [ng_keyword, spec.get("ng_keyword", "")]))
    # 価格の安い順だと、まとめ売りのように「高いが単価は安い」出品を拾えない。
    # 内容量を読んで単価を比べる商品は、レビュー数順などで広く取ってから並べ直す
    sort = spec.get("sort", "+itemPrice")
    offers = []
    for page in range(1, spec.get("pages", 2) + 1):
        if LIVE:
            items = api_search(spec["keyword"], spec["min_price"], page, ng_keyword, spec.get("max_price"), sort)
        else:
            items = sample_items(spec) if page == 1 else []
        if items is None:
            return None
        for raw in items:
            item = raw.get("Item", raw)
            name = item.get("itemName", "")
            if not matches(name, spec["must"], exclude, single_units, spec.get("max_sizes", 1)) or is_other_model(name):
                continue
            # 商品名に「中古」と書かない買取店などは、店名で外す
            if any(word in item.get("shopName", "") for word in spec.get("exclude_shops", [])):
                continue
            if "amount_from" in spec:
                # 内容量を商品名から読む。読めない出品は単価を出せないので外す
                amount = parse_amount(name, spec["amount_from"])
                if amount is None and not LIVE:
                    amount = spec.get("sample_amount", 1)
                low, high = spec.get("amount_range", [0, float("inf")])
                if amount is None or not low <= amount <= high:
                    continue
            else:
                amount = spec.get("amount", 1)
            price = item["itemPrice"]
            points = price * int(item.get("pointRate") or 1) // 100
            images = item.get("mediumImageUrls") or []
            image = images[0] if images else ""
            offers.append({
                "name": name,
                "image": image.get("imageUrl", "") if isinstance(image, dict) else image,
                "price": price,
                "points": points,
                "effective": price - points,
                "amount": amount,
                "unit_price": (price - points) / amount,
                "shop": item.get("shopName", ""),
                "url": item.get("affiliateUrl") or item.get("itemUrl", "#"),
                "postage_extra": item.get("postageFlag") == 1,
            })
        # 価格順なら、見つかった時点でそれより安い出品は無いので打ち切れる。送料別しか無いうちは次も見る
        if len(items) < 30 or (sort == "+itemPrice" and not all(map(extra_postage, offers))):
            break
    if not offers:
        return []
    # 付属品の混入や内容量の読み違いを避けるため、中央値から大きく外れて安いものを落とす
    median = statistics.median(o["unit_price"] for o in offers)
    floor = median * spec.get("outlier", 0.6)
    offers = sorted((o for o in offers if o["unit_price"] >= floor), key=rank_key)
    # 同じ店が色違いや重複出品で並ぶので、店ごとに最安の1件だけ残す
    by_shop = {}
    for offer in offers:
        by_shop.setdefault(offer["shop"], offer)
    return list(by_shop.values())[:limit]


# ---------- HTML ----------

FAVICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E"
           "%3Crect width='64' height='64' rx='14' fill='%230b6e4f'/%3E"
           "%3Crect x='14' y='34' width='9' height='16' fill='%23fff'/%3E%3Crect x='27.5' y='24' width='9' height='26' fill='%23fff'/%3E"
           "%3Crect x='41' y='14' width='9' height='36' fill='%23fff'/%3E%3C/svg%3E")
CSS_VERSION = zlib.crc32((ROOT / "assets" / "style.css").read_bytes())  # デザインを変えた日に、古いCSSのまま表示されるのを防ぐ
MONTH = f"【{NOW.year}年{NOW.month}月】"
UPDATE_FAQ = [
    ("価格はいつ更新されますか？", "1日1回、楽天市場の商品検索から自動で取得し直しています。ページに表示している時刻より後の値動きは反映されません。"),
    ("実質価格とは何ですか？", "販売価格から、商品ごとの通常ポイント還元分を引いた金額です。キャンペーンや会員ランクによる上乗せ、送料は含みません。"),
]


def esc(value):
    return html.escape(str(value), quote=True)


def yen(value):
    return f"{value:,}円"


def number(value, decimals=0):
    return f"{value:,.{decimals}f}"


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def json_ld(data):
    # </script> で閉じられないよう "<" をエスケープする
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace("<", "\\u003c") + "</script>\n"


def page(path, title, description, body, uses_api=False, parents=(), dated=False, extra_ld=(), heading=None, ads=False):
    """path は dist からの相対ディレクトリ（"" がトップ）。parents はパンくずの親 [(path, 表示名), ...]。

    dated のページは、検索結果で新しさが伝わるよう title に年月を付ける。
    heading は画面に出す見出しのHTML。省くと title をそのまま使う。
    ads は、楽天のAPIを使わないページに紹介リンクを置くときに True（広告の表示を出す）。
    """
    depth = len([p for p in path.split("/") if p])
    rel = "../" * depth
    url = SITE["base_url"] + path
    full_title = f"{MONTH if dated else ''}{title} | {SITE['name']}" if path else f"{SITE['name']} | {title}"
    head_extra = ""
    if SITE.get("search_console_verification"):
        head_extra += f'<meta name="google-site-verification" content="{esc(SITE["search_console_verification"])}">\n'
    notices = ""
    if uses_api:
        notices += f'<p class="notice">{NOW.month}月{NOW.day}日 {NOW:%H:%M} 更新。ポイント分を引いた価格です。</p>\n'
        notices += '<p class="notice">本ページはアフィリエイト広告を利用しています。</p>\n'
        if not LIVE:
            head_extra += '<meta name="robots" content="noindex">\n'
            notices += '<p class="notice warn">表示中の価格はサンプルデータです。実在の価格ではありません。</p>\n'
    elif ads:
        notices += '<p class="notice">本ページはアフィリエイト広告を利用しています。</p>\n'

    crumbs = ""
    if path:
        trail = [("", "トップ"), *parents]
        crumbs = '<nav class="crumbs" aria-label="パンくずリスト">' + "".join(
            f'<a href="{rel}{href}">{esc(label)}</a>' for href, label in trail) + "</nav>"
        head_extra += json_ld({
            "@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i, "name": label, "item": SITE["base_url"] + href}
                                for i, (href, label) in enumerate([*trail, (path, title)], 1)],
        })
    for data in extra_ld:
        head_extra += json_ld(data)

    if not uses_api and path != "about/":
        body += share_links(url, title)
    current = path.split("/")[0] + "/" if path else ""
    nav = "".join(f'<a href="{rel}{href}"{" class=on" if href == current else ""}>{esc(label)}</a>' for href, label in NAV)
    items_link = f'<a class="menu" href="{rel}#items">品目の一覧</a>'
    credit = f'<div class="credit">{CREDIT}</div>' if uses_api else ""
    document = f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{esc(url)}">
<meta property="og:type" content="{"website" if not path else "article"}">
<meta property="og:site_name" content="{esc(SITE["name"])}">
<meta property="og:title" content="{esc(full_title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(url)}">
<meta property="og:locale" content="ja_JP">
<meta name="twitter:card" content="summary">
<meta name="theme-color" content="#0b6e4f">
<link rel="icon" href="{FAVICON}">
{head_extra}<link rel="stylesheet" href="{rel}style.css?v={CSS_VERSION}">
</head>
<body>
<header><div class="bar"><a class="brand" href="{rel or './'}">{esc(SITE["name"])}</a><nav aria-label="分野">{nav}</nav>{items_link}</div></header>
<main>
{crumbs}
<h1>{heading or esc(title)}</h1>
{notices}{body}
</main>
<footer><div class="bar"><nav aria-label="分野">{nav}</nav>{credit}<p>&copy; {NOW.year} {esc(SITE["name"])}</p></div></footer>
</body>
</html>
"""
    target = DIST / path
    target.mkdir(parents=True, exist_ok=True)
    (target / "index.html").write_text(document, encoding="utf-8")
    PAGES.append(path)


def table(headers, rows, left=(1,)):
    """left は左寄せにする列（0始まり）。それ以外は数値として右寄せ。

    各セルに見出しを data-label で持たせ、スマホでは1行を1枚のカードとして表示する。
    """
    def cell(tag, i, value):
        label = f' data-label="{esc(headers[i])}"' if tag == "td" else ""
        return f'<{tag}{" class=l" if i in left else ""}{label}>{value}</{tag}>'

    head = "".join(cell("th", i, esc(h)) for i, h in enumerate(headers))
    body = "".join("<tr>" + "".join(cell("td", i, v) for i, v in enumerate(row)) + "</tr>" for row in rows)
    return f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def offer_link(offer, label, css="", tabindex=None):
    attrs = (f" class={css}" if css else "") + (f' tabindex="{tabindex}" aria-hidden="true"' if tabindex is not None else "")
    return f'<a{attrs} href="{esc(offer["url"])}" rel="nofollow sponsored noopener" target="_blank">{label}</a>'


def share_links(url, title):
    """楽天APIを使わないページ用。APIを使う部分には楽天以外へのリンクを置けない。"""
    u, t = urllib.parse.quote(url, safe=""), urllib.parse.quote(title, safe="")
    targets = [("X", f"https://twitter.com/intent/tweet?url={u}&text={t}"),
               ("LINE", f"https://social-plugins.line.me/lineit/share?url={u}"),
               ("はてなブックマーク", f"https://b.hatena.ne.jp/entry/panel/?url={u}")]
    return '<p class="share">このページを共有: ' + "".join(
        f'<a href="{esc(href)}" target="_blank" rel="noopener">{label}</a>' for label, href in targets) + "</p>"


def short(name, length=70):
    return name[:length] + ("…" if len(name) > length else "")


PROMO = re.compile(r"【[^】]*(?:クーポン|ポイント|OFF|オフ|限定|ランキング|倍|SALE|セール|最大|特価|送料無料)[^】]*】|＼[^／]*／|[★☆◆■●]+")


def clean_name(name):
    """表示用に、商品名の頭に付く宣伝文句を外す。照合や status.json には元の商品名を使う。"""
    cleaned = " ".join(PROMO.sub(" ", name).split())
    return cleaned if len(cleaned) >= 8 else name


def tag(label, value, suffix="円"):
    """棚札。左に「1kgあたり」、右に数字。label の「あたり」の前で改行する。"""
    return (f'<span class="tag"><small>{esc(label).replace("あたり", "<br>あたり")}</small>'
            f'<b>{esc(value)}<u>{esc(suffix)}</u></b></span>')


def gap_text(value, first):
    """1位との差。画面側の絞り込み（FILTER_JS）でも同じ文を作る。"""
    percent = math.floor((value / first - 1) * 100 + 0.5)
    return f"1位より {percent:+d}%" if percent else "1位とほぼ同じ"


def listing(entries, label, suffix="円", win="いちばん安い"):
    """順位つきの一覧。entries は次の辞書のリスト（順位順）。

    title: 見出しのHTML / sub: 補足 / value: 比べる数値 / text: 表示する数値 / detail: 価格の内訳のHTML / offer / group: 絞り込みの番号
    """
    rows = ""
    late_first = bool(entries) and extra_postage(entries[0]["offer"])
    separated = late_first
    for rank, e in enumerate(entries, 1):
        offer = e["offer"]
        late = extra_postage(offer)
        if late and not separated:
            rows += '<li class="sep">ここから下は、送料が別にかかる商品です。送料を足すと高くなるため、後ろに並べています。</li>'
            separated = True
        image = '<span class="empty"></span>'
        if offer.get("image"):
            lazy = ' loading="lazy"' if rank > 3 else ""
            image = f'<img src="{esc(offer["image"])}" alt="" width="84" height="84"{lazy}>'
        postage = ' <em>送料別</em>' if offer["postage_extra"] else ""
        if rank == 1:
            gap = "送料を除いて最安" if late else win
        else:
            gap = "送料を除いた値段" if late and not late_first else gap_text(e["value"], entries[0]["value"])
        rows += (
            f'<li class="r{" win" if rank == 1 else ""}" data-v="{e["value"]:.6g}" data-g="{e.get("group", 0)}" data-ship="{int(offer["postage_extra"])}" data-late="{int(late)}">'
            f'<div class="ph">{offer_link(offer, image, tabindex=-1)}<i>{rank}</i></div>'
            f'<div class="t"><p class="nm">{e["title"]}</p><p class="sh">{esc(e["sub"])}</p><p class="sh">{esc(offer["shop"])}</p>'
            f'<p class="tg">{tag(label, e["text"], suffix)}<span class="up">{esc(gap)}</span></p></div>'
            f'<div class="ft"><p>{e["detail"]}{postage}<small>販売価格 {yen(offer["price"])}、{offer["points"]:,}ポイント</small></p>'
            f'{offer_link(offer, "楽天で見る", "go")}</div></li>')
    return f'<ol class="list" data-win="{esc(win)}">{rows}</ol>'


FILTER_JS = """<script>
(() => {
  const bar = document.querySelector(".pick"), list = document.querySelector(".list"), none = document.querySelector(".none");
  const rows = [...list.querySelectorAll(".r")], sep = list.querySelector(".sep");
  let group = "", free = false;
  bar.addEventListener("click", event => {
    const button = event.target.closest("button");
    if (!button) return;
    if ("free" in button.dataset) free = !free; else group = button.dataset.g;
    bar.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", "free" in b.dataset ? free : b.dataset.g === group));
    let rank = 0, first = 0, firstLate = false, late = false;
    rows.forEach(row => {
      row.hidden = (group !== "" && row.dataset.g !== group) || (free && row.dataset.ship === "1");
      if (row.hidden) return;
      const value = Number(row.dataset.v);
      late = row.dataset.late === "1";
      if (++rank === 1) { first = value; firstLate = late; }
      const percent = Math.round((value / first - 1) * 100);
      row.classList.toggle("win", rank === 1);
      row.querySelector(".ph i").textContent = rank;
      row.querySelector(".up").textContent = rank === 1 ? (late ? "送料を除いて最安" : list.dataset.win) : late && !firstLate ? "送料を除いた値段" : percent ? "1位より " + (percent > 0 ? "+" : "") + percent + "%" : "1位とほぼ同じ";
    });
    // 後ろの行ほど送料別なので、最後に見えている行が送料別で、先頭がそうでなければ区切りを出す
    if (sep) sep.hidden = !late || firstLate;
    none.hidden = rank > 0;
  });
})();
</script>"""


def filter_bar(groups, entries):
    """区分と送料で絞り込むボタン。groups は [(番号, 表示名)]。絞る意味がないときは空を返す。"""
    counts = {g: sum(e.get("group", 0) == g for e in entries) for g, _ in groups}
    groups = [(g, label) for g, label in groups if counts[g]]
    postage = sum(e["offer"]["postage_extra"] for e in entries)
    buttons = ""
    if len(groups) > 1:
        buttons += f'<button type="button" data-g="" aria-pressed="true">すべて {len(entries)}</button>'
        buttons += "".join(f'<button type="button" data-g="{g}" aria-pressed="false">{esc(label)} {counts[g]}</button>' for g, label in groups)
    if 0 < postage < len(entries):
        buttons += '<button type="button" data-free aria-pressed="false">送料込みだけ</button>'
    if not buttons:
        return "", ""
    return (f'<div class="pick" role="group" aria-label="絞り込み">{buttons}</div><noscript><style>.pick{{display:none}}</style></noscript>',
            '<p class="none" hidden>条件に合う商品がありません。別の条件を選んでください。</p>' + FILTER_JS)


def stats_bar(items):
    return '<dl class="stats">' + "".join(f"<div><dt>{esc(k)}</dt><dd>{esc(v)}</dd></div>" for k, v in items) + "</dl>"


def faq(pairs):
    """よくある質問のHTMLと、同じ内容の構造化データを返す。"""
    body = "<h2>よくある質問</h2>" + "".join(f"<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>" for q, a in pairs)
    data = {"@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in pairs]}
    return body, data


def record(path, title, count, missing, top, metrics):
    """週次の確認用に、ランキングの要約を残す（status.json に出す）。

    確認する側が全ページを開かなくて済むよう、件数・該当なし・上位3件と、
    1位が中央値からどれだけ離れているかを入れる。離れすぎは照合の誤りを疑う目印。
    """
    spread = None
    if len(metrics) >= 3:
        middle = statistics.median(metrics)
        spread = round(metrics[0] / middle, 2) if middle else None
    STATUS.append({"path": path, "title": title, "count": count, "missing": missing, "top": top, "first_vs_median": spread})


def price_note(path):
    rel = "../" * path.count("/")
    return (f'<p class="note">価格は{STAMP}時点で楽天市場の商品検索から取得したものです。'
            "ポイントは商品ごとの通常倍率のみで計算しており、キャンペーンや会員ランクによる上乗せは含みません。"
            "商品名から自動で照合しているため、条件と違う商品が混ざることがあります。"
            f"送料別で{FREE_SHIPPING_LINE:,}円未満の商品は、送料を足すと高くなるため、送料込みの商品の後ろに並べています。"
            f"{FREE_SHIPPING_LINE:,}円以上の「送料別」は、送料無料になる店が多いため、そのままの順位です。送料がかかる店もあります。"
            "最新の価格・送料・在庫・商品内容はリンク先でご確認ください。</p>"
            '<p class="note">楽天モバイルの契約者は、楽天市場のポイントが+4倍（要エントリー、月2,000ポイントまで）になります。'
            f'<a href="{rel}tools/rakuten-mobile/">楽天モバイルは得か計算する</a></p>')


def missing_note(missing, label):
    if not missing:
        return ""
    return f'<p class="note">現在、条件に合う出品が見つからなかった{label}: ' + esc("、".join(missing)) + "</p>"


def related_links(path, data):
    """data["related"] は [ページからの相対パス, 表示名] のリスト。「一緒に買うなら」に出ている品目は省く。"""
    shown = together_names(path)
    links = "".join(f'<li><a href="{esc(href)}">{esc(label)}</a></li>' for href, label in data.get("related", [])
                    if href.rstrip("/").split("/")[-1] not in shown)
    return f"<h2>関連ページ</h2><ul>{links}</ul>" if links else ""


def together_names(path):
    """path（例: pc/gpu/、pc/gpu/radeon-rx-7600/）のページに出す品目のデータファイル名。"""
    section, name = path.split("/")[:2]
    same = next([n for n, _ in entries if n != name][:4] for s, _, _, entries in SECTIONS if s == section + "/")
    return TOGETHER.get(name, same)


def together_mark(path):
    """「一緒に買うなら」の置き場所。ほかのページの最安が要るので、全ページができてから fill_together で埋める。"""
    return f"<!--together {path}-->"


def fill_together():
    paths = {path.split("/")[1]: path for path in TILES}
    for path in PAGES:
        file = DIST / path / "index.html"
        text = file.read_text(encoding="utf-8")
        mark = together_mark(path)
        if mark in text:
            block = "<h2>一緒に買うなら</h2>" + tiles([paths[n] for n in together_names(path)], "../" * path.count("/"))
            file.write_text(text.replace(mark, block), encoding="utf-8")


def cards(items):
    return '<div class="cards">' + "".join(
        f'<a class="card" href="{esc(href)}"><strong>{esc(title)}</strong><span>{esc(text)}</span></a>'
        for href, title, text in items) + "</div>"


def split_title(title):
    """「水の1Lあたり価格ランキング（500ml・2L）」を（品名, 1Lあたり, （500ml・2L））に分ける。"""
    m = re.fullmatch(r"(.+?)の(1.*?あたり)価格ランキング(（.*）)?", title)
    if m:
        return m[1], m[2], m[3] or ""
    return re.sub(r"の(コスパランキング|サイズ・解像度別の最安値)$", "", title), "", ""


def set_tile(path, data, label="", text="", offer=None):
    name = split_title(data["title"])[0]
    specs = " ".join(s["name"] for s in data.get("products") or data.get("models"))
    TILES[path] = {"name": name, "label": label, "text": text, "image": (offer or {}).get("image", ""),
                   "words": f'{name} {data["title"]} {specs} {SEARCH_WORDS.get(path.split("/")[-2], "")}'}


def tiles(paths, rel):
    """品目を、写真と今日の最安単価つきで並べる。rel はこのページから見たサイトの先頭。"""
    out = ""
    for i, path in enumerate(paths):
        t = TILES[path]
        image = f'<img src="{esc(t["image"])}" alt="" width="72" height="72" loading="lazy">' if t["image"] else '<span class="empty"></span>'
        price = tag(t["label"], t["text"]) if t["text"] else ""
        out += f'<a href="{rel}{path}" data-w="{esc(t["words"])}">{image}<span class="nm">{esc(t["name"])}</span>{price}</a>'
    return f'<div class="tiles">{out}</div>'


# ---------- value: スコア÷価格のランキングと、モデル別の最安値ページ ----------

def build_value(path, data, section):
    rows, missing = [], []
    for spec in data["models"]:
        offers = offers_for(spec, data["exclude"], data.get("ng_keyword", ""), limit=5, siblings=data["models"])
        if not offers:
            missing.append(spec["name"] + ("（取得失敗）" if offers is None else ""))
            continue
        rows.append((spec["score"] / offers[0]["effective"] * 10000, spec, offers))
    rows.sort(key=lambda r: -r[0])

    entries = []
    for index, (value, spec, offers) in enumerate(rows):
        detail = slug(spec["name"]) + "/"
        entries.append({"title": f'<a href="{detail}">{esc(spec["name"])}</a>', "sub": f'{data["score_label"]} {spec["score"]:,}', "offer": offers[0],
                        "value": value, "text": f"{value:,.0f}", "detail": f'実質 <b>{yen(offers[0]["effective"])}</b>'})
        neighbors = [(rows[i][1]["name"], i + 1) for i in (index - 1, index + 1) if 0 <= i < len(rows)]
        build_model_page(path + detail, data, spec, offers, value, index + 1, len(rows), neighbors, [section, (path, data["title"])])

    body = ""
    pairs = list(UPDATE_FAQ)
    if rows:
        value, spec, offers = rows[0]
        bar, script = filter_bar([], entries)
        body += bar + listing(entries, "1万円あたり", "点", "いちばんコスパが良い") + script
        pairs.insert(0, ("いまコスパが一番良いのはどれですか？",
                         f'{STAMP}時点では{spec["name"]}です。楽天市場の実質価格{yen(offers[0]["effective"])}に対して'
                         f'{data["score_label"]}が{spec["score"]:,}で、1万円あたりのスコアは{value:,.0f}でした。'))
        set_tile(path, data, "コスパ1位", f'{offers[0]["effective"]:,}', offers[0])
    else:
        set_tile(path, data)
    body += together_mark(path)
    body += f'<h2>この順位の見方</h2><p class="lead">{esc(data["lead"])}</p>'
    body += price_note(path)
    body += f'<p class="note">{esc(data["score_note"])}</p>'
    body += missing_note(missing, "モデル")
    record(path, data["title"], len(rows), missing,
           [{"name": s["name"], "shop": o[0]["shop"], "price": o[0]["effective"], "metric": round(v)} for v, s, o in rows[:3]],
           [v for v, _, _ in rows])
    faq_html, faq_data = faq(pairs)
    body += faq_html + related_links(path, data)
    page(path, data["title"], data["description"], body, uses_api=True, parents=[section], dated=True, extra_ld=[faq_data],
         heading=f'{esc(split_title(data["title"])[0])}<br>コスパの良い順')


def price_entries(offers):
    """実質価格そのものを比べる一覧（モデル別・区分別の最安値）の中身。"""
    return [{"title": esc(short(clean_name(o["name"]), 60)), "sub": "", "offer": o, "value": o["effective"], "text": f'{o["effective"]:,}', "detail": ""}
            for o in offers]


def build_model_page(path, data, spec, offers, value, rank, total, neighbors, parents):
    best = offers[0]
    entries = price_entries(offers)
    bar, script = filter_bar([], entries)
    body = bar + listing(entries, "実質価格") + script
    body += together_mark(path)
    body += (f'<h2>この順位の見方</h2><p class="lead">{esc(spec["name"])}の、楽天市場で在庫のある新品の出品を、ポイント還元を引いた実質価格が安い順に並べています。'
             f'最安は{esc(best["shop"])}の{yen(best["effective"])}（実質）です。</p>')
    body += (f'<h2>コスパ</h2><p>{esc(data["score_label"])}は{spec["score"]:,}で、実質価格1万円あたりのスコアは{value:,.0f}です。'
             f'<a href="../">{esc(data["title"])}</a>では{total}モデル中{rank}位です。</p>')
    if neighbors:
        body += "<h2>順位の近いモデル</h2><ul>" + "".join(
            f'<li><a href="../{slug(name)}/">{esc(name)}</a>（{position}位）</li>' for name, position in neighbors) + "</ul>"
    body += price_note(path)
    body += f'<p class="note">{esc(data["score_note"])}</p>'
    page(path, f'{spec["name"]}の最安値（楽天市場）',
         f'{spec["name"]}を楽天市場のポイント込み実質価格が安い順に比較。最安は実質{yen(best["effective"])}。毎日自動更新。',
         body, uses_api=True, parents=parents, dated=True, heading=f'{esc(spec["name"])}<br>楽天市場の安い順')


# ---------- unit: 内容量あたりの単価のランキング ----------

def build_unit(path, data, section):
    decimals = data.get("decimals", 0)
    rows, missing = [], []
    for spec in data["products"]:
        offers = offers_for(spec, data["exclude"], data.get("ng_keyword", ""), limit=spec.get("limit", 1), siblings=data["products"])
        if not offers:
            missing.append(spec["name"] + ("（取得失敗）" if offers is None else ""))
            continue
        rows += [(offer["unit_price"] * data["per"], spec, offer) for offer in offers]
    rows.sort(key=lambda r: rank_key(r[2]))

    def amount_text(offer):
        return number(offer["amount"], 0 if float(offer["amount"]).is_integer() else 1) + data["unit"]

    # 絞り込みの区分。data["filters"] があれば内容量の範囲で、なければ spec ごとに分ける
    if "filters" in data:
        groups = [(i, f["label"]) for i, f in enumerate(data["filters"], 1)]

        def group_of(spec, offer):
            return next((i for i, f in enumerate(data["filters"], 1) if f.get("min", 0) <= offer["amount"] < f.get("max", float("inf"))), 0)
    else:
        # 「microSD 128GB」「microSD 256GB」のように頭が同じなら、ボタンでは省く
        names = [s.get("short", s["name"]) for s in data["products"]]
        cut = os.path.commonprefix(names).rfind(" ") + 1 if len(names) > 1 else 0
        groups = [(i, n[cut:]) for i, n in enumerate(names, 1)]

        def group_of(spec, offer):
            return data["products"].index(spec) + 1
    entries = [{"title": esc(spec["name"]), "sub": short(clean_name(offer["name"])), "offer": offer, "value": unit_price,
                "text": number(unit_price, decimals), "group": group_of(spec, offer),
                "detail": f'{esc(amount_text(offer))}で実質 <b>{yen(offer["effective"])}</b>'} for unit_price, spec, offer in rows]
    body = ""
    name, _, suffix = split_title(data["title"])
    pairs = list(UPDATE_FAQ)
    if rows:
        unit_price, spec, offer = rows[0]
        best = f"{number(unit_price, decimals)}円"
        bar, script = filter_bar(groups, entries)
        body += bar + listing(entries, data["per_label"]) + script
        pairs.insert(0, (f'いま{data["per_label"]}が一番安いのはどれですか？',
                         f'{STAMP}時点では、{offer["shop"]}の「{short(offer["name"], 50)}」です。'
                         f'内容量{amount_text(offer)}で実質{yen(offer["effective"])}、{data["per_label"]}{best}でした。'))
        pairs.append(("単価はどう計算していますか？", f'ポイント還元を引いた実質価格を内容量で割り、{data["per_label"]}の金額に直しています。'))
        set_tile(path, data, data["per_label"], number(unit_price, decimals), offer)
    else:
        set_tile(path, data)
    body += together_mark(path)
    body += f'<h2>この順位の見方</h2><p class="lead">{esc(data["lead"])}</p>'
    body += price_note(path)
    if data.get("note"):
        body += f'<p class="note">{esc(data["note"])}</p>'
    body += missing_note(missing, "商品")
    record(path, data["title"], len(rows), missing,
           [{"name": short(o["name"], 60), "bucket": s["name"], "shop": o["shop"], "price": o["effective"],
             "amount": o["amount"], "metric": round(u, 2)} for u, s, o in rows[:3]],
           [u for u, _, _ in rows])
    faq_html, faq_data = faq(pairs)
    body += faq_html + related_links(path, data)
    page(path, data["title"], data["description"], body, uses_api=True, parents=[section], dated=True, extra_ld=[faq_data],
         heading=f'{esc(name + ("" if len(data["products"]) > 1 else suffix))}<br>{esc(data["per_label"])}の安い順')


# ---------- cheapest: 区分ごとの最安 ----------

def build_cheapest(path, data, section):
    groups, missing = [], []
    for spec in data["products"]:
        offers = offers_for(spec, data["exclude"], data.get("ng_keyword", ""), limit=spec.get("limit", 3), siblings=data["products"])
        if not offers:
            missing.append(spec["name"] + ("（取得失敗）" if offers is None else ""))
            continue
        groups.append((spec, offers))
    count = sum(len(offers) for _, offers in groups)
    body = ""
    if groups:
        body += '<nav class="pick" aria-label="区分">' + "".join(f'<a href="#g{i}">{esc(spec["name"])}</a>' for i, (spec, _) in enumerate(groups, 1)) + "</nav>"
        body += "".join(f'<h2 id="g{i}">{esc(spec["name"])}</h2>' + listing(price_entries(offers), "実質価格") for i, (spec, offers) in enumerate(groups, 1))
        cheapest = min((offers[0] for _, offers in groups), key=lambda o: o["effective"])
        set_tile(path, data, "最安", f'{cheapest["effective"]:,}', cheapest)
    else:
        set_tile(path, data)
    body += together_mark(path)
    body += f'<h2>この順位の見方</h2><p class="lead">{esc(data["lead"])}</p>'
    body += price_note(path)
    if data.get("note"):
        body += f'<p class="note">{esc(data["note"])}</p>'
    body += missing_note(missing, "区分")
    record(path, data["title"], count, missing, [], [])
    faq_html, faq_data = faq(UPDATE_FAQ)
    body += faq_html + related_links(path, data)
    page(path, data["title"], data["description"], body, uses_api=True, parents=[section], dated=True, extra_ld=[faq_data],
         heading=esc(data["title"]).replace("の", "の<br>", 1))


BUILDERS = {"value": build_value, "unit": build_unit, "cheapest": build_cheapest}


# ---------- 計算ツール ----------

def build_tools():
    tools = []
    for source in sorted((ROOT / "tools").glob("*.html")):
        text = source.read_text(encoding="utf-8")
        meta = dict(re.findall(r"^<!--\s*(title|description|pr):\s*(.+?)\s*-->$", text, re.M))
        page(f"tools/{source.stem}/", meta["title"], meta["description"], text, parents=[("tools/", "計算ツール")], ads="pr" in meta)
        tools.append((f"{source.stem}/", meta["title"], meta["description"]))
    page("tools/", "計算ツール", "買い物や家計で使える無料の計算ツール集。", cards(tools))
    return tools


# ---------- 家電の電気代早見表（楽天APIは使わない） ----------

def build_denki():
    data = load("denki.json")
    rate = data["rate"]
    items = []
    for item in data["items"]:
        watt = item["watt"]
        rows = []
        for hours, label in item["hours"]:
            day = watt / 1000 * hours * rate
            rows.append([esc(label), f"{day:,.1f}円", yen(round(day * 30)), yen(round(day * 365))])
        hour_cost = watt / 1000 * rate
        body = (f'<p class="lead">{esc(item["name"])}の消費電力を{watt:,}Wとすると、1時間あたりの電気代は約{hour_cost:,.1f}円です。'
                f'電気料金の単価は1kWhあたり{rate}円で計算しています。</p>')
        body += stats_bar([("消費電力の目安", f"{watt:,}W"), ("1時間あたり", f"約{hour_cost:,.1f}円"), ("電気料金の単価", f"{rate}円/kWh")])
        body += table(["使う時間", "1日", "1か月", "1年"], rows, left=(0,))
        body += f'<p class="note">{esc(item["note"])} {esc(data["note"])}</p>'
        body += f"""<h2>自分の機種で計算する</h2>
<div class="tool">
  <label for="watt">消費電力（W）</label>
  <input id="watt" type="number" inputmode="decimal" min="0" value="{watt}">
  <label for="hours">1日の使用時間（時間）</label>
  <input id="hours" type="number" inputmode="decimal" min="0" max="24" step="any" value="{round(item["hours"][0][0], 2)}">
  <label for="rate">電気料金の単価（円/kWh）</label>
  <input id="rate" type="number" inputmode="decimal" min="0" value="{rate}">
  <div class="result" id="result"></div>
</div>
<script>
const ids = ["watt", "hours", "rate"];
function update() {{
  const [watt, hours, rate] = ids.map(id => parseFloat(document.getElementById(id).value));
  const result = document.getElementById("result");
  if (!(watt > 0) || !(hours > 0) || !(rate > 0)) {{ result.textContent = ""; return; }}
  const day = watt / 1000 * hours * rate;
  const yen = v => Math.round(v).toLocaleString("ja-JP") + "円";
  result.innerHTML = `1日: <strong>${{day.toFixed(1)}}円</strong><br>1か月: <strong>${{yen(day * 30)}}</strong><br>1年: <strong>${{yen(day * 365)}}</strong>`;
}}
ids.forEach(id => document.getElementById(id).addEventListener("input", update));
update();
</script>"""
        pairs = [
            (f'{item["name"]}の電気代は1時間いくらですか？', f'消費電力{watt:,}W、電気料金{rate}円/kWhの場合、1時間あたり約{hour_cost:,.1f}円です。{item["note"]}'),
            ("電気代はどう計算しますか？", "消費電力(W) ÷ 1000 × 使用時間(時間) × 電気料金の単価(円/kWh) で計算できます。"),
        ]
        faq_html, faq_data = faq(pairs)
        body += faq_html
        title = f'{item["name"]}の電気代（1時間・1か月の目安）'
        description = f'{item["name"]}の電気代を、消費電力{watt:,}Wの場合で計算。1時間あたり約{hour_cost:,.1f}円。機種の消費電力を入れて計算し直せます。'
        page(f'denki/{item["slug"]}/', title, description, body, parents=[("denki/", "電気代早見表")], extra_ld=[faq_data])
        items.append((f'{item["slug"]}/', f'{item["name"]}の電気代', f"{watt:,}Wで1時間あたり約{hour_cost:,.1f}円"))
    page("denki/", "家電の電気代早見表", "ドライヤー、電気ケトル、ヒーターなど、家電ごとの電気代の目安を一覧に。",
         f'<p class="lead">家電ごとの電気代の目安です。電気料金の単価は1kWhあたり{rate}円で計算しています。</p>' + cards(items))
    return items


# ---------- 画面サイズ早見表（楽天APIは使わない） ----------

def screen_size(inches, ratio_w=16, ratio_h=9):
    diagonal = inches * 2.54
    scale = diagonal / math.hypot(ratio_w, ratio_h)
    return ratio_w * scale, ratio_h * scale


def build_size():
    formula = "対角のインチ数 × 2.54cm を、画面の縦横比で分けて計算しています。枠（ベゼル）やスタンドは含みません。"
    parents = [("size/", "サイズ早見表")]

    rows = []
    for inches, ratio in [(21.5, (16, 9)), (23.8, (16, 9)), (24, (16, 9)), (24.5, (16, 9)), (27, (16, 9)), (31.5, (16, 9)),
                          (32, (16, 9)), (34, (21, 9)), (38, (21, 9)), (43, (16, 9)), (49, (32, 9))]:
        width, height = screen_size(inches, *ratio)
        rows.append([f"{inches}インチ", f"{ratio[0]}:{ratio[1]}", f"{width:.1f}cm", f"{height:.1f}cm"])
    body = '<p class="lead">モニターの画面サイズ（インチ）を、横幅と高さのセンチに直した早見表です。机に置けるかの確認に使えます。</p>'
    body += table(["サイズ", "縦横比", "画面の横幅", "画面の高さ"], rows, left=(0,))
    body += f'<p class="note">{formula}</p>'
    body += '<h2>関連ページ</h2><ul><li><a href="../../pc/monitor/">PCモニターのサイズ・解像度別の最安値</a></li></ul>'
    page("size/monitor/", "モニターのサイズ早見表（インチ→cm）", "21.5〜49インチのモニターの横幅と高さをセンチで一覧に。ウルトラワイドにも対応。", body, parents=parents)

    rows = []
    for inches in (24, 32, 40, 43, 50, 55, 65, 75, 85):
        width, height = screen_size(inches)
        rows.append([f"{inches}型", f"{width:.1f}cm", f"{height:.1f}cm", f"約{height * 1.5 / 100:.1f}m", f"約{height * 3 / 100:.1f}m"])
    body = '<p class="lead">テレビの画面サイズ（型）を、横幅と高さのセンチに直した早見表です。視聴距離の目安も付けています。</p>'
    body += table(["サイズ", "画面の横幅", "画面の高さ", "視聴距離（4K）", "視聴距離（フルHD）"], rows, left=(0,))
    body += (f'<p class="note">{formula} 視聴距離は、一般に言われる「4Kは画面の高さの約1.5倍、フルHDは約3倍」という目安で計算しています。'
             "好みや部屋の条件で変わるので、参考としてください。</p>")
    page("size/tv/", "テレビのサイズ早見表（型→cm・視聴距離）", "24〜85型のテレビの横幅・高さと、4K・フルHDの視聴距離の目安を一覧に。", body, parents=parents)

    items = [("monitor/", "モニターのサイズ早見表", "21.5〜49インチの横幅と高さ"),
             ("tv/", "テレビのサイズ早見表", "24〜85型の横幅・高さと視聴距離の目安")]
    page("size/", "サイズ早見表", "モニターとテレビの画面サイズを、インチからセンチに直した早見表。", cards(items))
    return items


# ---------- 全体 ----------

def home_section(path, title, items):
    links = "".join(f'<a href="{esc(path + href)}" data-w="{esc(label)}">{esc(label)}</a>' for href, label, _ in items)
    return f'<section><h2><a href="{esc(path)}">{esc(title)}</a></h2><div class="links">{links}</div></section>'


SEARCH_JS = """<script>
(() => {
  const input = document.getElementById("find"), none = document.querySelector(".none");
  // ひらがなとカタカナ、大文字と小文字、全角と半角の違いを無視する
  const norm = t => t.normalize("NFKC").toLowerCase().replace(/[\\s\u30fc-]/g, "").replace(/[\u30a1-\u30f6]/g, c => String.fromCharCode(c.charCodeAt(0) - 96));
  const links = [...document.querySelectorAll("[data-w]")].map(a => [a, norm(a.dataset.w)]);
  const hits = () => links.filter(([a]) => !a.hidden);
  input.addEventListener("input", () => {
    const words = input.value.split(/\\s+/).map(norm).filter(Boolean);
    links.forEach(([a, text]) => { a.hidden = !words.every(w => text.includes(w)); });
    document.querySelectorAll("main section").forEach(s => { s.hidden = !s.querySelector("[data-w]:not([hidden])"); });
    none.hidden = hits().length > 0;
  });
  input.addEventListener("keydown", event => { if (event.key === "Enter" && input.value && hits().length) location.href = hits()[0][0].href; });
})();
</script>"""


def main():
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    shutil.copy(ROOT / "assets" / "style.css", DIST / "style.css")
    print("mode:", "live" if LIVE else "sample")

    labels = dict(NAV)
    home = ""
    for section_path, title, description, entries in SECTIONS:
        section_paths = []
        for name, kind in entries:
            data = load(name + ".json")
            BUILDERS[kind](f"{section_path}{name}/", data, (section_path, labels[section_path]))
            section_paths.append(f"{section_path}{name}/")
            print(f"  built {section_path}{name}/  api ok: {stats['ok']}  fail: {stats['fail']}", flush=True)
        page(section_path, title, description, f'<p class="lead">{esc(description)}</p>' + tiles(section_paths, "../"), uses_api=True)
        home += f'<section><h2><a href="{section_path}">{esc(labels[section_path])}</a></h2>{tiles(section_paths, "")}</section>'

    home += home_section("denki/", "家電の電気代早見表", build_denki())
    home += home_section("size/", "サイズ早見表", build_size())
    home += home_section("tools/", "計算ツール", build_tools())

    about = (ROOT / "about.html").read_text(encoding="utf-8").replace("{{operator}}", esc(SITE["operator"])).replace("{{contact}}", esc(SITE["contact"]))
    page("about/", "このサイトについて", "運営者情報、広告、免責事項について。", about)

    hero = ('<p class="lead">楽天市場の価格を、同じ量あたりにそろえて毎日比べています。</p>'
            '<input id="find" class="find" type="search" placeholder="品名でさがす（米、おむつ、SSD）" aria-label="品名でさがす" autocomplete="off">'
            '<p class="none" hidden>見つかりませんでした。短い言葉か、別の呼び方でためしてください。</p><div id="items"></div>')
    fill_together()

    website = {"@context": "https://schema.org", "@type": "WebSite", "name": SITE["name"], "url": SITE["base_url"], "description": SITE["description"]}
    page("", SITE["tagline"], SITE["description"], hero + home + SEARCH_JS, uses_api=True, extra_ld=[website], heading="同じ量なら、どれがいちばん安い？")

    if LIVE and stats["ok"] == 0:
        # 全滅したときは空のサイトで上書きしない（前回の公開内容が残る）
        sys.exit("all API requests failed; aborting so the previous deployment stays")

    # 存在しないURLに来た人をトップと各分野へ案内する（GitHub Pages は 404.html を使う）
    base = SITE["base_url"]
    links = "".join(f'<li><a href="{esc(base + href)}">{esc(label)}</a></li>' for href, label in NAV)
    (DIST / "404.html").write_text(
        f'<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<meta name="robots" content="noindex"><title>ページが見つかりません | {esc(SITE["name"])}</title>'
        f'<link rel="stylesheet" href="{esc(base)}style.css"></head><body><main><h1>ページが見つかりません</h1>'
        f'<p class="lead">お探しのページは、移動したか、なくなりました。下のリンクからお探しください。</p><ul>{links}</ul></main></body></html>',
        encoding="utf-8")
    # IndexNow（Bing など）に更新を知らせるための鍵ファイル。公開してよい値
    if SITE.get("indexnow_key"):
        (DIST / f'{SITE["indexnow_key"]}.txt').write_text(SITE["indexnow_key"], encoding="utf-8")

    # 週次の確認が1回の取得で全体を見られるようにする要約。公開ページと同じ内容で、履歴は持たない
    (DIST / "status.json").write_text(json.dumps(
        {"generated": NOW.isoformat(timespec="minutes"), "live": LIVE, "pages": len(PAGES),
         "api_ok": stats["ok"], "api_fail": stats["fail"], "rankings": STATUS}, ensure_ascii=False, indent=1), encoding="utf-8")

    today = NOW.strftime("%Y-%m-%d")
    urls = "".join(f"<url><loc>{esc(SITE['base_url'] + p)}</loc><lastmod>{today}</lastmod></url>" for p in sorted(PAGES))
    (DIST / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>', encoding="utf-8")
    (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE['base_url']}sitemap.xml\n", encoding="utf-8")
    print(f"pages: {len(PAGES)}  api ok: {stats['ok']}  api fail: {stats['fail']}")


if __name__ == "__main__":
    main()
