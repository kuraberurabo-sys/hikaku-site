"""商品名の照合と内容量の読み取りのテスト。

    python tests/test_match.py

data/*.json に区分を足したり条件を変えたりしたら、実在しそうな商品名の例を cases に
足してから実行する。全件通らない変更は公開しない。
"""
import json
import os
import pathlib
import sys
from collections import Counter

proj = str(pathlib.Path(__file__).resolve().parent.parent)
sys.path.insert(0, proj)
os.chdir(proj)
import build as b


def spec(file, name):
    data = json.loads(pathlib.Path("data", file).read_text(encoding="utf-8"))
    for s in data["products"]:
        if s["name"] == name:
            return data, s
    raise KeyError(name)


def check(file, name, item):
    """(一致するか, 読み取った内容量) を返す。"""
    data, s = spec(file, name)
    exclude = data["exclude"] + s.get("exclude", [])
    ok = b.matches(item, s["must"], exclude, s.get("single_units"), s.get("max_sizes", 1))
    ok = ok and not any(o is not s and b.matches(item, o["must"], o.get("exclude", [])) for o in data["products"])
    amount = b.parse_amount(item, s["amount_from"]) if "amount_from" in s else s.get("amount")
    return ok, amount


cases = [
    ("tansan.json", "炭酸水 500ml", "【最短翌日お届け】VOX 強炭酸水 500ml×24本 ラベルレス 炭酸水 日本の天然水", (True, 12.0)),
    ("tansan.json", "炭酸水 500ml", "【フレーバー・ラベルレス選べる】炭酸水 500ml 24本 送料無料 強炭酸 OZA SODA プレーン レモン", (True, 12.0)),
    ("tansan.json", "炭酸水 500ml", "VOX 強炭酸水 500ml 24本 35本 ラベルレス シリカ", (False, 12.0)),
    ("tansan.json", "炭酸水 500ml", "《1本当たり55円～！》 炭酸水 500ml 24本 選べるラベルレス 強炭酸水 アイリスオーヤマ", (False, 12.0)),
    ("tansan.json", "炭酸水 1L", "【最短翌日お届け】VOX 強炭酸水 1L ×15本 炭酸水 軟水 日本の天然水", (True, 15.0)),
    ("tansan.json", "炭酸水 1L", "＼激熱価格！／炭酸水 1L 15本 強炭酸水 富士山の強炭酸水 ラベルレス", (True, 15.0)),
    ("tansan.json", "炭酸水 1L", "【公式】炭酸水 500ml 48本 1L 15本 ラベルレス 強炭酸水 無糖", (False, 15.0)),
    ("tansan.json", "炭酸水 1L", "ソーダストリーム 炭酸水メーカー 1Lボトル 2本", (False, None)),
    ("rice.json", "白米 10kg", "新米 米 白米 10kg 送料無料 コシヒカリ 5kg×2袋 福島県産 令和8年産 一等米", (True, 10)),
    ("rice.json", "白米 10kg", "楽天ランキング受賞 お米 10kg 送料無料 家計応援まんぷく米 5kg×2袋 安い 米 10キロ", (True, 10)),
    ("rice.json", "白米 10kg", "【新米】令和8年産 福島県産コシヒカリ 白米 送料無料 5kg 10kg 20kg 30kg 米 お米", (False, 10)),
    ("rice.json", "白米 10kg", "新米 米 白米 5kg 10kg 選べる コシヒカリ", (False, 10)),
    ("protein.json", "ザバス ホエイプロテイン100 2200g", "ザバス ホエイプロテイン100 ストロベリー味 2200g 1袋 SAVAS 大容量 プロテイン", (True, 2200)),
    ("protein.json", "ザバス ホエイプロテイン100 2200g", "【コストコ】SAVAS ザバス ホエイプロテイン100 2200g リッチショコラ味", (True, 2200)),
    ("protein.json", "ザバス ホエイプロテイン100 2200g", "ザバス ホエイプロテイン 100 リッチショコラ味 1800g【2個セット】", (False, 2200)),
    ("protein.json", "ビーレジェンド ホエイプロテイン 900g", "プロテイン ビーレジェンド ミルキー ペコちゃん 900g （ホエイプロテイン 女性）", (True, 900)),
    ("protein.json", "ビーレジェンド ホエイプロテイン 900g", "ビーレジェンド WPC ホエイプロテイン ガトーショコラ 900g 人工甘味料不使用", (True, 900)),
    ("protein.json", "ビーレジェンド ホエイプロテイン 900g", "ソイプロテイン WEIGHT DOWN 900g ビーレジェンド プロテイン バナナ", (False, 900)),
    ("protein.json", "ゴールドスタンダード 100%ホエイ 2.27kg", "オプティマム ニュートリション ゴールドスタンダード 100%ホエイ プロテイン 2.27kg (5LB) 選べる10フレーバー以上", (True, 2270)),
    ("protein.json", "ゴールドスタンダード 100%ホエイ 2.27kg", "国内正規品 ゴールドスタンダード100％ ホエイ エクストリームミルクチョコレート(2.27kg)", (True, 2270)),
    ("protein.json", "ゴールドスタンダード 100%ホエイ 2.27kg", "【リニューアル】ゴールドスタンダード 100% ホエイ プロテイン 907g 2LB 選べる5フレーバー", (False, 2270)),
    ("protein.json", "マイプロテイン Impact ホエイ 1kg", "マイプロテイン Impact MYPROTEIN Myprotein ホエイ プロテイン 高タンパク 1kg 約30食分 全35種類", (True, 1000)),
    ("protein.json", "マイプロテイン Impact ホエイ 1kg", "マイプロテイン Impact ホエイ アイソレート（WPI） 1kg", (False, 1000)),
    ("protein.json", "マイプロテイン Impact ホエイ 1kg", "マイプロテイン ウェイト ゲイナー ブレンド 1kg 約10食分", (False, 1000)),
    ("danboru.json", "宅配60サイズ", "ダンボール 50サイズ 160枚 広告入 A5 (212×172×102) A5サイズ 段ボール 50 ダンボール箱 60サイズより小さい", (False, 160.0)),
    ("danboru.json", "宅配60サイズ", "ダンボール 60サイズ 120枚 広告入 B5 (264×194×114) 60サイズダンボール B5サイズ 段ボール 梱包資材", (True, 120.0)),
    ("danboru.json", "宅配60サイズ", "あす楽 ダンボール箱 段ボール 60サイズ (245×170×165) (無地×160枚) 送料無料 日本製", (True, 160.0)),
    ("danboru.json", "宅配60サイズ", "ダンボール 60サイズ (265×200×125) 20枚〜 茶色 白色 段ボール 引越し", (False, 20.0)),
    ("danboru.json", "宅配60サイズ", "【100枚セット】【日本製】ゆうパケット ダンボール 60サイズ 305×220×30 段ボール 箱", (False, 100.0)),
    ("danboru.json", "宅配80サイズ", "ダンボール 段ボール 箱 80サイズ 宅配80 20個 茶色 引越し 引っ越し 収納 メルカリ", (True, 20.0)),
    ("danboru.json", "宅配80サイズ", "ダンボール 80サイズ 10個 20個 30個 段ボール 引越し", (False, 10.0)),
    ("danboru.json", "宅配100サイズ", "ダンボール 段ボール 箱 100サイズ 宅配100 10個 茶 引越し 引っ越し 移動 収納", (True, 10.0)),
    ("danboru.json", "宅配100サイズ", "あす楽 ダンボール箱 段ボール 100サイズ A3対応 (430×310×250) (無地×10枚) 送料無料", (True, 10.0)),
    ("danboru.json", "宅配100サイズ", "引っ越しセット ダンボール 段ボール 大型中心 15枚入 (100/120/130サイズ各5枚+発泡シート30枚+布団袋)", (False, 15.0)),
    ("danboru.json", "宅配100サイズ", "ダンボール 100サイズ 120サイズ 各10枚 段ボール", (False, 10.0)),
    ("danboru.json", "宅配120サイズ", "【最安値に挑戦！】ダンボール 段ボール 箱 120サイズ 宅配120 10個 大きい 茶色 引越し", (True, 10.0)),
    ("danboru.json", "宅配120サイズ", "猫 爪とぎ ダンボール 120サイズ ハウス", (False, None)),
    ("opptape.json", "48mm×100m", "OPPテープ 48mm×100m巻 (透明) 50巻入 1箱 梱包テープ 梱包資材", (True, 50.0)),
    ("opptape.json", "48mm×100m", "OPPテープ 48mm 100m 50巻 透明『送料無料（一部地域除く）』", (True, 50.0)),
    ("opptape.json", "48mm×100m", "【スピード出荷】OPPテープ 48mm×100m 45μm 50巻セット 透明 梱包テープ 業務用 強粘着 梱包用テープ オーピーピーテープ 梱包資材", (True, 50.0)),
    ("opptape.json", "48mm×100m", "OPPテープ 50巻 100巻 200巻 透明 幅48mm×長さ100m 厚さ45μ 業務用 梱包テープ 透明テープ まとめ買い ケース販売", (False, 50.0)),
    ("opptape.json", "48mm×100m", "【2色選択】OPPテープ 50巻き 48mm × 100m 50μ5巻パック × 10セット 梱包テープ梱包資材 透明", (False, 50.0)),
    ("opptape.json", "48mm×100m", "OPPテープ 48mm×50m巻 (透明) 50巻+テープカッターセット 梱包資材 梱包テープ セロテープ 透明テープ クラフトテープ", (False, 50.0)),
    ("stretchfilm.json", "15μ 500mm×300m", "ストレッチフィルム 15ミクロン 500mm×300m 6本『送料無料（一部地域除く）』", (True, 6.0)),
    ("stretchfilm.json", "15μ 500mm×300m", "【6本セット】アイモニカ ストレッチフィルム 15μ×500mm×300m 6本", (True, 6.0)),
    ("stretchfilm.json", "15μ 500mm×300m", "「1巻あたり830円！」【楽天1位】ストレッチフィルム 15μ 500mm×300m 6巻セット 送料無料 業務用 梱包用 荷崩れ防止 透明 ラップ 引越し 倉庫", (True, 6.0)),
    ("stretchfilm.json", "15μ 500mm×300m", "(1ケース)RIVAI ストレッチフィルム 15ミクロン 300mm×500m 6本入り リヴァイ/透明フィルム/ラップ消耗品【梱包資材】業務用", (False, 6.0)),
    ("stretchfilm.json", "15μ 500mm×300m", "ストレッチフィルム 500mm ラップフィルム 15μ 相当品 厚み 12μ 強化フィルム 長さ300m 1ケース 6巻 紙管3インチ WRAPEACE", (False, 6.0)),
    ("stretchfilm.json", "18μ 500mm×300m", "ストレッチフィルム 18ミクロン 500mm×300m 6本『送料無料（一部地域除く）』", (True, 6.0)),
    ("stretchfilm.json", "18μ 500mm×300m", "積水樹脂 ストレッチフィルム (手巻用) R 18μ×500mm×300m 6巻/1箱 ラップ巻きフィルム パレットフィルム 手巻用ラップ", (True, 6.0)),
    ("stretchfilm.json", "18μ 500mm×300m", "ストレッチフィルム #18 18μ 0.018mm厚×500mm幅×300m巻 6本入 1ケース 梱包用ラップ パレット梱包 荷崩れ防止 業務用 物流資材 倉庫用", (True, 6.0)),
    ("stretchfilm.json", "18μ 500mm×300m", "【6本入】ストレッチフィルム 500mm×300m 18μ ハイパワース 相 強化フィルム ラップ 紙管φ78mm 梱包 包装 養生 荷役幅500mm 長さ300m", (False, 6.0)),
    ("stretchfilm.json", "18μ 500mm×300m", "積水樹脂 ストレッチフィルム (手巻用) R 18μ×300mm×500m 6巻/1箱 ラップ巻きフィルム パレットフィルム 手巻用ラップ", (False, 6.0)),
    ("stretchfilm.json", "18μ 500mm×300m", "アイリスオーヤマ ストレッチフィルム 500mm×300m 300mm×500m 12μ 15μ 18μ 梱包用ラップ 梱包材 業務用 荷崩れ防止", (False, None)),
    ("ssd.json", "M.2 NVMe 1TB", "Crucial P3 Plus 1TB M.2 NVMe SSD CT1000P3PSSD8", (True, 1)),
    ("ssd.json", "M.2 NVMe 1TB", "SSD 500GB 1TB 2TB 選べる NVMe M.2", (False, 1)),
    ("ssd.json", "M.2 NVMe 1TB", "外付け SSD 1TB NVMe ポータブル", (False, 1)),
    ("ssd.json", "2.5インチ SATA 1TB", "SanDisk SSD 1TB 2.5インチ SATA 内蔵", (True, 1)),
    ("ssd.json", "2.5インチ SATA 1TB", "WINTEN SSD 1TB 3年保証 SATA3 6Gbps 3D NANDフラッシュ搭載 2.5インチ", (True, 1)),
    ("ssd.json", "2.5インチ SATA 1TB", "SPD SSD 1TB 堅牢・軽量アルミ製筐体 内蔵 2.5インチ 7mm SATAIII 6Gb/s 550MB/s", (True, 1)),
    ("ssd.json", "2.5インチ SATA 1TB", "Fanxiang SSD 128GB/256GB/512GB/1TB/2TB/4TB 内蔵SSD SATA3.0 2.5インチ", (False, 1)),
    ("ssd.json", "2.5インチ SATA 1TB", "【CFD販売公式店】CFD MGAXシリーズ 3D NAND TLC採用 SATA 国内メーカー SATA接続 2.5型 SSD 1TB CSSD-S6L1TM", (True, 1)),
    ("ssd.json", "2.5インチ SATA 1TB", "中古ノートパソコン Core i5 SSD 1TB SATA Windows11 Office付き", (False, 1)),
    ("ssd.json", "M.2 NVMe 1TB", "デスクトップパソコン SSD 1TB NVMe M.2 Ryzen 5", (False, 1)),
    ("ssd.json", "2.5インチ SATA 1TB", "2.5インチ SSD HDD 外付け ケース USB3.0 SATA III 含むSSD 2TB、SSD 1TB", (False, 1)),
    ("memory.json", "DDR5 32GB（16GB×2枚）", "Crucial DDR5-5600 32GB(16GB×2枚) デスクトップ用メモリ", (True, 32)),
    ("memory.json", "DDR5 32GB（16GB×2枚）", "DDR5 64GB (32GB x2) メモリ", (False, 32)),
    ("memory.json", "DDR4 16GB（8GB×2枚）", "DDR4 16GB 8GBx2 SODIMM ノート用", (False, 16)),
    ("hdd.json", "3.5インチ 8TB", "WD Red Plus 8TB 3.5インチ 内蔵HDD NAS用 CMR", (True, 8)),
    ("sdcard.json", "microSD 256GB", "SanDisk microSDXC 256GB Extreme A2 V30 最大190MB/s", (True, 256)),
    ("sdcard.json", "microSD 256GB", "ドライブレコーダー 前後カメラ microSD 256GB対応", (False, 256)),
    ("psu.json", "750W GOLD", "玄人志向 電源ユニット 750W 80PLUS GOLD フルプラグイン ATX", (True, 750)),
    ("monitor.json", "24インチ前後 フルHD", "IODATA モニター 23.8インチ フルHD ADSパネル 100Hz", (True, None)),
    ("monitor.json", "24インチ前後 フルHD", "ゲーミングモニター 24.5インチ フルHD 180Hz", (False, None)),
    ("monitor.json", "24インチ前後 フルHD 144Hz以上", "ゲーミングモニター 24.5インチ フルHD 180Hz", (True, None)),
    ("monitor.json", "27インチ 4K", "モニターアーム 27インチ 4K モニター対応", (False, None)),
    ("battery.json", "10000mAh", "Anker モバイルバッテリー 10000mAh PSE認証 USB-C", (True, 10000)),
    ("battery.json", "10000mAh", "モバイルバッテリー 10000mAh / 20000mAh 選べる", (False, 10000)),
    ("console.json", "PlayStation 5", "PlayStation 5 本体 CFI-2000A01 PS5", (True, None)),
    ("console.json", "PlayStation 5", "PlayStation 5 Pro 本体 PS5", (False, None)),
    ("console.json", "PlayStation 5 Pro", "PlayStation 5 Pro 本体 PS5", (True, None)),
    ("console.json", "Nintendo Switch 2", "Nintendo Switch 2 本体 日本語・国内専用", (True, None)),
    ("console.json", "Nintendo Switch 2", "Nintendo Switch2 ケース カバー 本体保護", (False, None)),
    ("water.json", "水 500mlペットボトル", "サントリー 天然水 500ml×24本 ペットボトル 水", (True, 12.0)),
    ("water.json", "水 500mlペットボトル", "炭酸水 500ml 24本 強炭酸", (False, 12.0)),
    ("water.json", "水 2Lペットボトル", "い・ろ・は・す 天然水 2L 6本 水 ミネラルウォーター", (True, 12.0)),
    ("water.json", "水 2Lペットボトル", "水 2リットル 12本 9本 6本 アイリスオーヤマ ラベルレス 天然水 軟水", (False, 24.0)),
    ("water.json", "水 2Lペットボトル", "かぞく想いの天然水 2L×12本 (2箱) 2L×24本 (4箱) 2L×36本 (6箱)", (False, 24.0)),
    ("water.json", "水 2Lペットボトル", "【公式】水 2リットル 9本 天然水 ミネラルウォーター 2L 送料無料", (True, 18.0)),
    ("paper.json", "ダブル", "トイレットペーパー ダブル 12ロール×8パック 96ロール", (True, 96.0)),
    ("paper.json", "ダブル", "トイレットペーパー ダブル 2倍巻 12ロール", (False, 12.0)),
    ("tissue.json", "ボックスティッシュ", "ティッシュペーパー 5箱×12パック 60箱 150組", (True, 60.0)),
    ("diaper.json", "パンツ Mサイズ", "メリーズ パンツ Mサイズ(6-12kg) 58枚×3個", (True, 174.0)),
    ("diaper.json", "パンツ Mサイズ", "ムーニーマン パンツ XLサイズ 38枚", (False, 38.0)),
    ("diaper.json", "テープ Sサイズ", "パンパース テープ Sサイズ 82枚", (True, 82.0)),
    ("petfood.json", "ドッグフード（ドライ）", "ドッグフード ドライ 成犬用 チキン 10kg", (True, 10.0)),
    ("petfood.json", "ドッグフード（ドライ）", "ドッグフード 3kg 6kg 10kg 選べる", (False, 3.0)),
    ("petfood.json", "キャットフード（ドライ）", "キャットフード ドライ 2kg×4袋", (True, 8.0)),
    ("battery.json", "20000mAh", "PDA工房 Tuna モバイルバッテリー 20000mAh BC104PD100EB 対応 Crystal Shield 保護 フィルム", (False, 20000)),
    ("hdd.json", "3.5インチ 8TB", "エレコム ELECOM ELD-HTV 3.5インチ HDD ハードディスクドライブ 8TB(ELD-HTV080UBK) 取り寄せ商品", (False, 8)),
    ("diaper.json", "パンツ Mサイズ", "【3個セット】ユニチャーム マミーポコパンツ ドラえもん 紙おむつ 6〜13kg 大きめ Mサイズ 74枚入 男女共用", (True, 222.0)),
    ("diaper.json", "テープ Mサイズ", "【4個セット】メリーズファストプレミアム テープ Mサイズ48枚×4 おむつ 花王", (True, 192.0)),
    ("paper.json", "シングル", "トイレットペーパー シングル 業務用 50m 96ロール(12ロール×8パック) 再生紙『送料無料（一部地域除く）』", (True, 96.0)),
    ("copypaper.json", "A4", "コピー用紙 A4 5000枚(500枚×10冊)ペーパーワン（PAPER ONE） 高白色 カーボンニュートラル", (True, 5000.0)),
    ("copypaper.json", "A4", "TANOSEE　PPC用紙　Pure　White　A4　フタ無し箱　1箱（5000枚：500枚×10冊） 【送料無料】", (True, 5000.0)),
    ("copypaper.json", "A4", "カウネット　「カウコレ」プレミアム スタンダード高白色タイプA4　500枚×10冊1箱", (False, 5000.0)),
    ("copypaper.json", "A4", "【法人限定】高白色 コピー用紙 EX A4 5000枚 500枚×10冊 Forestway", (False, 5000.0)),
    ("copypaper.json", "A4", "あす楽 色上質紙 特厚口 A4 500枚 国産 カラーペーパー 選べる 32色 カラーコピー用紙 両面印刷可", (False, 500.0)),
    ("copypaper.json", "A4", "『最安挑戦』コピー用紙 A3 2500枚(500枚×5冊)ペーパーワン(PAPER ONE) 高白色", (False, 2500.0)),
    ("copypaper.json", "A3", "コピー用紙 A3 1500枚 (500枚×3冊) 高白色 無地 PEFC認証 まとめ買い 箱買い", (True, 1500.0)),
    ("copypaper.json", "A3", "高白色 コピー用紙 EX A3 1000枚 500枚×2冊 Forestway", (True, 1000.0)),
    ("copypaper.json", "A3", "コピー用紙 A4 5000枚 高白色（500枚×10冊） 印刷用紙 白紙 用紙 A4サイズ PPC用紙 OA用紙", (False, 5000.0)),
    ("copypaper.json", "A3", "シュレッダー 家庭用 業務用 電動 アイリスオーヤマ A3 コピー用紙 対応", (False, None)),
    ("copypaper.json", "B5", "コピー用紙 B5 5000枚 高白色(500枚×10冊) 印刷用紙 白紙 用紙 B5サイズ PPC用紙 OA用紙", (True, 5000.0)),
    ("copypaper.json", "B5", "Forestway コピーペーパー ノルディック B5 500枚×10冊[代引不可]", (True, 5000.0)),
    ("copypaper.json", "B5", "コピー用紙 A4 2500枚 (500枚×5冊) グリーン購入法適合 再生紙 無地", (False, 2500.0)),
    ("copypaper.json", "B5", "【 法人限定 】 高白色 コピー用紙 EX B5 2500枚 500枚×5冊", (False, 2500.0)),
    ("dishtab.json", "フィニッシュ パワーキューブ", "特大100回分 フィニッシュ 凝縮 パワーキューブ 食洗機用 タブレット洗剤 L(100個入×3袋セット)【フィニッシュ】", (True, 300.0)),
    ("dishtab.json", "フィニッシュ パワーキューブ", "フィニッシュ タブレット 150粒 パワーキューブ", (True, 150.0)),
    ("dishtab.json", "フィニッシュ パワーキューブ", "【大容量】finish フィニッシュ タブレット 大容量 150個入り or 100個入り 食洗機用洗剤 パワーキューブ", (False, 150.0)),
    ("dishtab.json", "フィニッシュ パワーキューブ", "【送料無料】finish ビッグパック 大容量 150個入り 3袋セット フィニッシュ 食洗機用洗剤 タブレット パワーキューブ", (True, 450.0)),
    ("dishtab.json", "フィニッシュ パワーキューブ", "フィニッシュオールインワンプレミアムパワーボールキューブM 42個入[食洗機　洗剤］", (False, 42.0)),
    ("dishtab.json", "フィニッシュ パワーキューブ", "フィニッシュ 食洗機庫内強力洗浄タブレット(17g×3個)【フィニッシュ】", (False, 3.0)),
    ("dishtab.json", "フィニッシュ ウルトラタブレット", "レキットベンキーザー フィニッシュ ウルトラタブレット M 35個入 食洗機専用 タブレット洗剤", (True, 35.0)),
    ("dishtab.json", "フィニッシュ ウルトラタブレット", "フィニッシュ ウルトラタブレット ジェル入り L 食洗機用洗剤(50個入×4セット(1個13g))【フィニッシュ】", (True, 200.0)),
    ("dishtab.json", "フィニッシュ ウルトラタブレット", "レキットベンキーザー フィニッシュ 濃縮 パワーキューブ 52個入 食洗機専用洗剤 タブレット洗剤", (False, 52.0)),
    ("dishtab.json", "フィニッシュ ウルトラタブレット", "フィニッシュ タブレット洗剤 オールインワン(58個入)【フィニッシュ】", (False, 58.0)),
    ("dishtab.json", "フィニッシュ オールインワン", "フィニッシュ タブレット洗剤 オールインワン(58個入×2袋セット)【フィニッシュ】", (True, 116.0)),
    ("dishtab.json", "フィニッシュ オールインワン", "フィニッシュ タブレット洗剤 プレミアムパワーボールキューブ オールインワン M 42個入 【フィニッシュ】 台所用洗剤", (True, 42.0)),
    ("dishtab.json", "フィニッシュ オールインワン", "【まとめ買い】フィニッシュ 食洗機 洗剤 タブレット パワーキューブ 100個入 ×2 袋 + 試供品付き (食洗機 洗剤 オールインワン プレミアム パワーボールキューブ 3個入)", (False, 200.0)),
    ("dishtab.json", "フィニッシュ オールインワン", "レキットベンキーザー フィニッシュ ウルトラタブレット L 50個入 食洗機専用 タブレット洗剤", (False, 50.0)),
    ("dishtab.json", "ジョイ ジェルタブ", "P&G ジョイジェルタブ 76個×3個セット | ジョイ ジェルタブ 76個 食洗機 洗剤 まとめ買い セット", (True, 228.0)),
    ("dishtab.json", "ジョイ ジェルタブ", "【今月のオススメ品】P&G ジョイ ジェルタブ PRO 76個入 大容量 食洗機用洗剤", (True, 76.0)),
    ("dishtab.json", "ジョイ ジェルタブ", "ジョイ ジェルタブ W除菌 食洗機用洗剤 【ジョイ(Joy)】 ジェルタブ クリスタル 76個入 / ジェルタブ 76個入 / ジェルタブ 100個入", (True, 76.0)),
    ("dishtab.json", "ジョイ ジェルタブ", "フィニッシュ タブレット 150粒 パワーキューブ", (False, 150.0)),
    ("dishtab.json", "フィニッシュ パワーキューブ", "【6袋】フィニッシュ パワーキューブ 150粒 タブレット タブレット洗剤 洗剤 食洗機用 食洗機用洗剤 食器洗い機用洗剤 食器洗い洗剤 食器洗浄機用洗剤 食器洗い機用 6袋セット 6個セット 凝縮パワーキューブ キッチン 台所 合成洗剤 除菌 タブレット洗剤 置くだけ 150個", (True, 900.0)),
    ("dishtab.json", "フィニッシュ パワーキューブ", "【3袋】フィニッシュ パワーキューブ 150粒 タブレット タブレット洗剤 洗剤 食洗機用 食洗機用洗剤 食器洗い機用洗剤 食器洗い洗剤 食器洗浄機用洗剤 食器洗い機用 3袋セット 3個セット 凝縮パワーキューブ キッチン 台所 合成洗剤 除菌 タブレット洗剤 置くだけ 150個", (True, 450.0)),
    ("dishtab.json", "ジョイ ジェルタブ", "ジョイ ジェルタブ クリスタル PRO洗浄 食洗器用洗剤 32個入り 【5セット】 まとめ買い P&G", (True, 160.0)),
    ("dishtab.json", "ジョイ ジェルタブ", "ジョイ PRO洗浄【食洗機用ジェルタブ クリスタル】110個 [大容量]×２袋", (True, 220.0)),
    ("dishtab.json", "ジョイ ジェルタブ", "食洗機用ジョイ 洗剤 粉末 オレンジピール成分入り つめかえ用 特大 930g", (False, None)),
    ("protein.json", "グロング ホエイプロテイン100 1kg", "GronG(グロング) プロテイン ホエイプロテイン100 ベーシック 風味付き 1kg 500g", (False, 1000)),
    ("protein.json", "グロング ホエイプロテイン100 1kg", "グロング プロテイン ホエイプロテイン 1kg スタンダード 風味付き ナチュラル ビタミン11種配合 GronG 置き換え ダイエット タンパク質 サプリメント アミノ酸スコア100 美味しい 送料無料 ポイント", (True, 1000)),
    ("wipes.json", "おしりふき", "おしりふき まとめ買い おしり拭き 水99.9 【送料無料】 ふんわり シート 80枚×20個 【1,600枚】【肌にやさしい】 レック ダイレクト お尻拭き お尻ふき ウエットシート", (True, 1600.0)),
    ("wipes.json", "おしりふき", "アカチャンホンポ 水99% おしりふき 90枚 16P アカチャン本舗 出産祝い ベビー お尻拭き 赤ちゃんお尻拭き 大容量 おしりふき 備蓄 ストック", (True, 1440.0)),
    ("wipes.json", "おしりふき", "900枚RICO★大人気/最新版★ 【Newおしりふき】RICO リコ　おしりふき　ベビーワイプ　900枚 100枚×9パック　【コストコ通販】カークランド 送料無料 りこ", (True, 900.0)),
    ("wipes.json", "おしりふき", "【レビューでプレゼント】おしりふき アメジスト やわらかタオルベビーローション入おしりふき 80枚入 36個セット(ケース)｜ 日本製 お尻拭き", (True, 2880.0)),
    ("wipes.json", "おしりふき", "【20個・36個セット】おしりふき 80枚20個 1,600枚 80枚×36個 2,880枚 送料無料 日本製 無香料 ノンアルコール 大容量 おしり拭き", (False, None)),
    ("wipes.json", "おしりふき", "【ネット限定】 ウェットシート ペット用 ウエットシート ペット用ウェットティッシュ 80枚 × 12個 （960枚） 犬 猫 ペット おしりふき まとめ買い", (False, 960.0)),
    ("wipes.json", "おしりふき", "おしりふき 厚手 単品 セット 90枚×6個 10枚×20個 新生児 肌にやさしい お尻拭き おしり拭き ウェットティッシュ 赤ちゃん", (False, 540.0)),
    ("wipes.json", "おしりふき", "おしりふき おしり拭き まとめ買い 水99.9 流せる シート【送料無料】60枚×15個【900枚】【肌にやさしい】お尻拭き お尻ふき 厚手 赤ちゃん", (False, 900.0)),
    ("wipes.json", "流せるおしりふき", "おしりふき おしり拭き まとめ買い 水99.9 流せる シート【送料無料】60枚×15個【900枚】【肌にやさしい】お尻拭き お尻ふき 厚手 赤ちゃん", (True, 900.0)),
    ("wipes.json", "流せるおしりふき", "おしり拭き 水99.9 おしりふき 流せる シート 【送料無料】【大容量2,880枚!】60枚×48個 まとめ買い レック ダイレクト", (True, 2880.0)),
    ("wipes.json", "流せるおしりふき", "おしりふき まとめ買い 水99.9 おしり拭き 厚手 シート 【送料無料】【大容量1,296枚!】 54枚×24個 レック ダイレクト", (False, 1296.0)),
    ("wipes.json", "流せるおしりふき", "大容量 大きめ おむつストッカー オムツストッカー おむつポーチ ボックス バッグ おむつ 小物 小物入れ ベビー用品 おしりふき おしゃれ", (False, None)),
    ("kandenchi.json", "単3形", "単3形 40本 三菱電機 アルカリ乾電池 LR6N/10S x4パック 水銀0 三菱 単3 アルカリ 電池 乾電池", (True, 40.0)),
    ("kandenchi.json", "単3形", "【1000円 ポッキリ ぽっきり】送料無料 アルカリ 単3 電池 単三 防災 備えに 乾電池 おすすめ ゆうパケット発送 MITSUBISHI 三菱 単3形 アルカリ乾電池 10本パック×3個 (計30本) LR6N/10S", (True, 30.0)),
    ("kandenchi.json", "単3形", "単3 アルカリ 乾電池 電池 30本[10本×3セット] 三菱電機【送料無料 防災 備蓄 地震 台風】(長持ち パック 単3電池 アルカリ乾電池", (True, 30.0)),
    ("kandenchi.json", "単3形", "パナソニック単3アルカリ乾電池24本【EVOLTA NEO LR6NJ/12SW x2点セット】Panasonicエボルタ アルカリ乾電池 単3 単3電池", (True, 24.0)),
    ("kandenchi.json", "単3形", "40本 単3形 x20本、 単4形 x20本ずつ 三菱電機 アルカリ乾電池 三菱 単3 単4 アルカリ 電池 乾電池", (False, 40.0)),
    ("kandenchi.json", "単3形", "【楽天一位 送料無料】単三形 単四形 アルカリ乾電池 電池 40本 10本単位 選べる セット まとめ買い 単3電池 単4電池 乾電池", (False, 40.0)),
    ("kandenchi.json", "単4形", "単4形 40本 三菱電機 アルカリ乾電池 LR03N/10S x4パック 水銀0 三菱 単4アルカリ 電池 乾電池", (True, 40.0)),
    ("kandenchi.json", "単4形", "アルカリ 乾電池 単4形 LR03XJ20SW パナソニック クリックポスト 送料無料 20本パック 10年保存可能 液漏れ防止製法 お買得パック", (True, 20.0)),
    ("kandenchi.json", "単4形", "＼1000円ポッキリ／【選べるセット】乾電池 単3 単4 40本セット 100本セット 単三 単四 電池 アルカリ乾電池 BIGCAPA basic セット", (False, 40.0)),
    ("kandenchi.json", "単4形", "東芝 アルカリ乾電池 単3形 20本まとめパック LR6AN 20MP", (False, 20.0)),
    # 組が2つ並ぶ出品は選ぶ形式。量を0と読ませて amount_range で落とす
    ("wipes.json", "おしりふき", "おしりふき 厚手 大判 80枚×12個 20枚×20個 送料無料 水99% ノンアルコール フタ付き 新生児 赤ちゃん お尻拭き おしり拭き", (True, 0.0)),
    ("wipes.json", "おしりふき", "おしりふき 厚手 大判 シート Sururin 80枚入×8個 15枚入×48個 大容量 出産準備 出産祝い お尻拭き するりん", (True, 0.0)),
    ("wipes.json", "おしりふき", "【80枚×40個】おしりナップ やわらか厚手仕上げ 限定デザイン(森のかくれんぼ) | 0ヵ月〜 おしり拭き お尻拭き お尻ふき おしりふき", (True, 3200.0)),
    ("wipes.json", "おしりふき", "おしりふき 80枚×20個 80枚×20個セット 送料無料", (True, 1600.0)),  # 想定例: 同じ組の繰り返しは選ぶ形式ではない
    ("wipes.json", "流せるおしりふき", "おしりふき 大容量 100枚 4個 20×15cm アクティ トイレに流せるたっぷりおしりふき (まとめ買い)", (True, 400.0)),
    ("wipes.json", "おしりふき", "手口ふき 赤ちゃん 80枚×15・36個 おしりふき 送料無料 手口拭き ウェットティッシュ ウエットティッシュ ケース ベビー 赤ちゃん", (True, 80.0)),
    ("wipes.json", "流せるおしりふき", "【70枚×15個・30個】おしりふき 流せる まとめ買い 送料無料 70枚×30個セット 流せるおしりふき ノンアルコール 大容量", (False, None)),
    ("wipes.json", "おしりふき", "パンパース おしりふき 肌へのいちばん(56枚*12個入*2セット)【パンパース 肌へのいちばん】", (True, 1344.0)),
    ("usbmemory.json", "USBメモリ 64GB", "USBメモリ USB 64GB SanDisk サンディスク Cruzer Glide USB3.0 海外リテール SDCZ600-064G-G35 ◆メ", (True, 64)),
    ("usbmemory.json", "USBメモリ 64GB", "【期間限定 最大20％OFF】USBメモリ 64GB USB3.2 Gen1 日本製【翌日配達送料無料】 KIOXIA TransMemory U301 キャップ式 ホワイト LU301W064GG4", (True, 64)),
    ("usbmemory.json", "USBメモリ 64GB", "USBメモリ フラッシュメモリ USBメモリー フラッシュドライブ Lexar 16GB 32GB 64GB 128GB USB2.0 スライド式キャップ USB Type-A タイプA Window", (False, 64)),
    ("usbmemory.json", "USBメモリ 64GB", "SDカード SD 64GB SDXC SanDisk サンディスク Extreme PRO Class10 UHS-I U3 V30 4K R:200MB/s W:90MB/s 海外リテール SDSDXXU-064G-G", (False, 64)),
    ("usbmemory.json", "USBメモリ 128GB", "USBメモリ USB 128GB SanDisk サンディスク Ultra Fit USB 3.1 Gen1 R:400MB/s 超小型設計 ブラック 海外リテール SDCZ430-128G-G46 ◆メ", (True, 128)),
    ("usbmemory.json", "USBメモリ 128GB", "シリコンパワー USBメモリ 128GB USB3.1 USB3.0 3.2 USB-A メモリー USBメモリー メモリスティック 外付けメモリ 容量不足 写真 データ転送 バックアップ フラッシュ データ キャップ式", (True, 128)),
    ("usbmemory.json", "USBメモリ 128GB", "USBメモリ usbフラッシュメモリ usb2.0 128gb タブレットPC カーオーディオ 小型 メモリースティック タブレットPC 1年保証 高性能 高い互換性 音楽プレーヤー用 高速 容量 お", (False, 128)),
    ("usbmemory.json", "USBメモリ 128GB", "マイクロSDカード 128GB microSDカード microSDXC SanDisk サンディスク Extreme UHS-I U3 V30 A2 R:190MB/s W:90MB/s Nintendo Switch", (False, 128)),
    ("usbmemory.json", "USBメモリ 256GB", "USBメモリ 256GB USB3.2 Gen1(USB3.0) KIOXIA キオクシア TransMemory U301 キャップ式 ホワイト 海外リテール LU301W256GG4 ◆メ", (True, 256)),
    ("usbmemory.json", "USBメモリ 256GB", "USBメモリ USB 256GB SanDisk サンディスク Ultra Fit USB 3.1 Gen1 R:400MB/s 超小型設計 ブラック 海外リテール SDCZ430-256G-G46 ◆メ", (True, 256)),
    ("usbmemory.json", "USBメモリ 256GB", "エイデータ USBメモリ 32GB/64GB/128GB/256GB/512GB UV128 USB3.2 Gen1 高速 大容量 AUV128-256G-RBE-I ブラック/ブルー(スナップ式)", (False, 256)),
    ("usbmemory.json", "USBメモリ 256GB", "マイクロSDカード microSD 256GB microSDカード microSDXC SanDisk サンディスク Ultra Class10 UHS-I A1 R:150MB/s Nintendo Switch動作", (False, 256)),
    ("usbmemory.json", "USBメモリ 512GB", "USBメモリ USB 512GB USB3.1 Gen1(USB3.0) SanDisk サンディスク Ultra Fit R:400MB/s 超小型 ブラック 海外リテール SDCZ430-512G-G46 ◆メ", (True, 512)),
    ("usbmemory.json", "USBメモリ 512GB", "USBメモリ USB 512GB USB3.0 SanDisk サンディスク Ultra Flair R:150MB/s 小型 金属製 海外リテール SDCZ73-512G-G46 ◆メ", (True, 512)),
    ("usbmemory.json", "USBメモリ 512GB", "ebamaz フラッシュドライブ USBメモリ2.0スティックマルチカラー 5個セット (512MB, 低容量, 512GBではない)", (False, 512)),
    ("usbmemory.json", "USBメモリ 512GB", "SanDisk USB3.1 Gen1 Type-A/C パッケージ サンディスク (USB3.0フラッシュメモリー) 32GB / 64GB / 128GB / 256GB / 512GB", (False, 512)),
    ("lifepo4.json", "12V 50Ah", "LiTime 12V 50Ah リン酸鉄リチウムイオンバッテリー 4000回以上ディープサイクル 容量640Wh 大幅な軽量化 LiFePO4 ボート マリン トローリング モーター キャンプ RV キャンプ シニアカー", (True, 50)),
    ("lifepo4.json", "12V 50Ah", "Redodo 12V 50Ah PRO リン酸鉄リチウムイオンバッテリー 640Wh 10年寿命 軽量 小型化12v LiFePO4 BMS保護 充放電サイクル4000回以上 RV キャンピングカー キャンプ ボート ア", (True, 50)),
    ("lifepo4.json", "12V 50Ah", "【魚探/電動リール用】LiTime 12V 50Ah リン酸鉄リチウムイオンバッテリー 14.6V10A専用充電器付き 内蔵BMS保護 4000回以上サイクル 長寿命 環境に優しいLiFePO4バッテリー ボート釣り用", (False, 50)),
    ("lifepo4.json", "12V 50Ah", "【船検適合品】LiTime 24V50Ah TM リン酸鉄リチウムバッテリー Bluetooth 低温保護 1280Wh 4000回以上サイクル スマート トローリングモーター エレキ 船 オフグリッド マリン ボート", (False, 50)),
    ("lifepo4.json", "12V 100Ah", "【ランキング1位】LiTime 12V 100Ah リン酸鉄リチウムイオンバッテリー グループ 31 内蔵100AのBMS 4000~15000サイクル回数 RV ソーラー 家庭用蓄電 バックアップ電源 オフグリッド ア", (True, 100)),
    ("lifepo4.json", "12V 100Ah", "Redodo 12V 100Ah リン酸鉄リチウムイオンバッテリー 1280Wh 10年寿命 充放電サイクル4000回以上 LiFePO4 BMS保護 容量拡張 車中泊 オフグリッド 防災対策 ソーラーシステム 推力30", (True, 100)),
    ("lifepo4.json", "12V 100Ah", "【Group24規格】LiTime 12V100Ah リン酸鉄リチウムイオンバッテリー Bluetooth機能付き BCI Group24サイズ 100A充放電電流 1280Wh 4000以上サイクル スマート LiFe", (True, 100)),
    ("lifepo4.json", "12V 100Ah", "【2SET】LiTime 12V 100Ah リン酸鉄リチウムイオンバッテリー グループ 31 内蔵100AのBMS 4000~15000サイクル回数 RV、ソーラー、バックアップ電源、オフグリッド アプリケーション、ボ", (False, 100)),
    ("lifepo4.json", "12V 100Ah", "Redodo 24V 100Ahリン酸鉄リチウムイオンバッテリー 2560Wh LiFePO4バッテリー 10年寿命 最大電力2560W BMS保護 充放電サイクル4000~15000回 容量拡張可能 RV キャンピング", (False, 100)),
    ("lifepo4.json", "12V 100Ah", "送料無料 LONG 12V100Ah 耐久性2倍 期待寿命10〜15年 密閉型ゲルバッテリー LGK100-12N 長寿命 密封型鉛蓄電池 ソーラー発電～キャンピングカーのサブバッテリー などに特に最適", (False, 100)),
    ("lifepo4.json", "12V 200Ah", "LiTime 12V 200Ah リン酸鉄リチウムイオンバッテリー 内蔵100AのBMS 最大2.56kWhエネルギー 15000回までサイクル可能 RV ソーラー マリン 監視設備 トローリングモーター 小型トラック", (True, 200)),
    ("lifepo4.json", "12V 200Ah", "【Grade-A電池セル-5年保証】LVYUAN 12.8V/200AH リン酸鉄リチウムイオンバッテリー 2.56KWH 大容量 12V 内蔵200A BMS LiFePO4バッテリー 並列直列接続可能 キャンピングカ", (True, 200)),
    ("lifepo4.json", "12V 200Ah", "【プライム感謝祭セール 自己加熱】RENOGY 12V 300Ah リン酸鉄リチウムイオンバッテリー 自己加熱 大容量 BMS保護 サイクル5000回以上 PSE技適認証取得 最大8台並列 発熱 寒冷地対応 レノジー C", (False, 200)),
    ("lifepo4.json", "12V 200Ah", "【蓄電池太陽光用最適】LiTime 51.2V 100Ah LiFePO4リチウムバッテリー グループ8D 内蔵100A BMS、グレードAセル、最大5120W 負荷電力 4000-15000 回サイクル&10", (False, 200)),
    ("kairo.json", "貼るカイロ レギュラー", "カイロ 貼る 貼るカイロ レギュラー 240枚 480枚 大容量 まとめ買い 使い捨て 12時間持続 使い捨てカイロ あったかグッズ お腹 背中 防寒 寒さ対策 冷え対策 通勤 通学 アウトドア 防災 備蓄 アイリスオーヤマ#", (True, 240.0)),
    ("kairo.json", "貼るカイロ レギュラー", "使い捨てカイロ * 楽々カイロ 貼る レギュラーサイズ 240個セット(1c/s)(16Ｆ) * らくらくカイロ 激安カイロ 業務用カイロ イベント販促品 大量購入 お得 貼るカイロ 激安使い捨てカイロ 防寒用品 防災用品 粗品 景品 まとめ買い イベント 営業販促品 【コンビニ受取対応】", (True, 240.0)),
    ("kairo.json", "貼るカイロ レギュラー", "カイロ 貼る アイリスオーヤマ 使い捨てカイロ まとめ買い レギュラー 120枚入り 送料無料 タイプ サイズ 普通 使い捨て 備蓄 防寒 寒さ対策 冬 通勤通学 アウトドア レジャー", (True, 120.0)),
    ("kairo.json", "貼るカイロ レギュラー", "★嬉しい大容量！★カイロ 貼る アイリスオーヤマ 使い捨てカイロ まとめ買い レギュラー 240枚 480枚 10枚入×24個セット 10枚入×48個セット 使い捨て タイプ 大容量 24個セット（240枚） 48個セット（480枚）", (False, 240.0)),
    ("kairo.json", "貼るカイロ レギュラー", "【240枚/480枚入選べる】カイロ 貼るカイロ 貼らないカイロ レギュラー 240枚 使い捨てカイロ 貼る 貼らない 防寒 寒さ対策 防災 腰 お腹 持ち運び 通勤 通学 キャンプ アイリスオーヤマ ぽかぽか家族 * PKN-30HR", (False, 240.0)),
    ("kairo.json", "貼るカイロ レギュラー", "使い捨てカイロ 貼るオンパックス くつ下用 白 240個（15個×16）／ケース 45402 エステー", (False, 240.0)),
    ("kairo.json", "貼るカイロ レギュラー", "カイロ 貼る ミニ アイリスオーヤマ 240枚入り貼るカイロ 貼れる 240枚入り ミニサイズ 使い捨て 使い捨てカイロ 備蓄 防寒 寒さ対策 冬 通勤通学 アウトドア レジャー スポーツ観戦【iris_dl03】", (False, 240.0)),
    ("kairo.json", "貼るカイロ ミニ", "カイロ 貼る ミニ アイリスオーヤマ 240枚入り貼るカイロ 貼れる 240枚入り ミニサイズ 使い捨て 使い捨てカイロ 備蓄 防寒 寒さ対策 冬 通勤通学 アウトドア レジャー スポーツ観戦【iris_dl03】", (True, 240.0)),
    ("kairo.json", "貼るカイロ ミニ", "* カイロ 貼る ミニ 2,400個セット(5c/s)* アイリス 使い捨てカイロ 大量 まとめ買い 衣類 貼れる 国産 ぬくっこ", (True, None)),
    ("kairo.json", "貼るカイロ ミニ", "カイロ 貼る 貼るカイロ レギュラー 240枚 480枚 大容量 まとめ買い 使い捨て 12時間持続 使い捨てカイロ あったかグッズ お腹 背中 防寒 寒さ対策 冷え対策 通勤 通学 アウトドア 防災 備蓄 アイリスオーヤマ#", (False, 240.0)),
    ("kairo.json", "貼るカイロ ミニ", "【即納】カイロ 貼らない 白くまカイロ 貼らないミニ 10個〜4,800個セット 使い捨てカイロ 貼れないカイロ はらない はれない ミニカイロ カイロまとめ買い 業務用 大量 販促品 備蓄 携帯カイロ コンパクト【一部コンビニ受取対応】", (False, None)),
    ("kairo.json", "貼らないカイロ レギュラー", "カイロ 貼らないカイロ レギュラー 240枚 480枚 使い捨てカイロ まとめ買い", (True, 240.0)),
    ("kairo.json", "貼らないカイロ レギュラー", "【240枚】 カイロ 貼れない レギュラーサイズ 使い捨てカイロ まとめ買い 10枚入×24個セット アイリスオーヤマ", (True, 240.0)),
    ("kairo.json", "貼らないカイロ レギュラー", "【240枚/480枚入選べる】カイロ 貼るカイロ 貼らないカイロ レギュラー 240枚 使い捨てカイロ 貼る 貼らない 防寒 寒さ対策 防災 腰 お腹 持ち運び 通勤 通学 キャンプ アイリスオーヤマ ぽかぽか家族 * PKN-30HR", (False, 240.0)),
    ("kairo.json", "貼らないカイロ レギュラー", "【即納】カイロ 貼らない 白くまカイロ 貼らないミニ 10個〜4,800個セット 使い捨てカイロ 貼れないカイロ はらない はれない ミニカイロ カイロまとめ買い 業務用 大量 販促品 備蓄 携帯カイロ コンパクト【一部コンビニ受取対応】", (False, None)),
    ("kairo.json", "貼らないカイロ ミニ", "【240枚】 カイロ 貼らない ミニサイズ 使い捨てカイロ まとめ買い 10枚入×24個セット アイリスオーヤマ", (True, 240.0)),
    ("kairo.json", "貼らないカイロ ミニ", "カイロ 貼らないカイロ レギュラー 240枚 480枚 使い捨てカイロ まとめ買い", (False, 240.0)),
    ("kairo.json", "貼らないカイロ ミニ", "【即納】カイロ 貼らない 白くまカイロ 貼らないミニ 10個〜4,800個セット 使い捨てカイロ 貼れないカイロ はらない はれない ミニカイロ カイロまとめ買い 業務用 大量 販促品 備蓄 携帯カイロ コンパクト【一部コンビニ受取対応】", (False, None)),
    ("regiroll.json", "58×80×12mm", "ビジコム 感熱レジロール 紙幅58mm 外径80mm 内径12mm 80巻入/中保存【輸入紙・国内加工】感熱ロール紙 感熱紙 感熱 レシート サーマルロール紙 用紙 ロールペーパー/mC-Print3 TM886 TM30UBE TM302H XE-A147/レジ レシートプリンタ レジスター/ST588012Y-80H", (True, 80.0)),
    ("regiroll.json", "58×80×12mm", "感熱レジロール紙 (高保存) 58×80×12mm 【80巻入】 (1梱包) レジペーパー レジ用感熱紙 レジ用紙 レシート 汎用 レジ用感熱紙 レジスター", (True, 80.0)),
    ("regiroll.json", "58×80×12mm", "日本ロイヤル サーマルロール ５８×８０×１２ 高保存 ８０巻", (True, 80.0)),
    ("regiroll.json", "58×80×12mm", "汎用感熱レジロール紙 紙幅58×外径80×内径12mm 80巻入り (エプソン TM-T88V-iシリーズ 対応) あす楽対応(送料無料) ｜レジペーパー/ロール紙レジ用感熱紙 汎用 レジスター レジ用紙 レシート サーマルTMT885I771 TMT885I773｜", (True, 80.0)),
    ("regiroll.json", "58×80×12mm", "感熱レジロール 幅58mm×直径80mm×芯径12mm 高品質 80巻入 ロール紙 サーマルロール レジ 感熱紙 レシート 業務用 レジスター レジロール まとめ買い", (True, 80.0)),
    ("regiroll.json", "58×80×12mm", "ビジコム 感熱ロール紙 紙幅58mm 外径80mm 内径12mm 50巻入/中保存/【国内大手製紙メーカー製・国産】 感熱紙 感熱 レジロール レシート サーマルロール紙 用紙/mC-Print3 TM886 TM30UBE TM302H XE-A147/レジ レシートプリンタ レジスター/ST588012-50N", (True, 50.0)),
    ("regiroll.json", "58×80×12mm", "感熱ロール紙 58mm×80mm×12mm 75μ 80巻 ブルー サーマルロール紙 レジロール 感熱レジロール紙 送料無料", (False, 80.0)),
    ("regiroll.json", "58×80×12mm", "感熱紙レジロール紙 紙幅80×外径80×内径12mm 50巻入り", (False, 50.0)),
    ("regiroll.json", "58×80×12mm", "レジ用感熱ロール紙 レシートロール 幅80mm×外径80mm 【大容量80m/巻・4巻/5巻/20巻/80巻】 レジ用感熱ロールペーパー サーマルロール レジロール感熱紙 キャッシュレス決済端末 ポータブルPOS端末対応 trp-8080", (False, None)),
    ("regiroll.json", "80×80×12mm", "感熱紙レジロール紙 紙幅80×外径80×内径12mm 50巻入り", (True, 50.0)),
    ("regiroll.json", "80×80×12mm", "ビジコム 紙幅80mm 外径80mm 内径12mm 50巻入/超高保存【国内大手製紙メーカー製・国産】感熱ロール紙 感熱紙 感熱 レジロール レシート サーマルロール紙 用紙/スター精密 TSP143シリーズ セイコー SII RP-D10/領収書 クーポン用/レシートプリンタ用/ST808012EX-50N", (True, 50.0)),
    ("regiroll.json", "80×80×12mm", "50巻入 〇【個包装】幅80mm×外径80mm×内径12mm《SB即納 レジ汎用》感熱ロールペーパー(サーマルロール紙) 国内倉庫 感熱ロール紙(ノーマル保存) 80ｍｍ(紙幅)×80ｍｍ(外径)×12ｍｍ(内径)最大保存年数：3〜5年保存 808012", (True, 50.0)),
    ("regiroll.json", "80×80×12mm", "《ノーマル》感熱カラーレジロール80mm×80φ×12mm 50巻 【ピンクブルーイエローグリーン】レジスタ用 サーマル ロールペーパー 感熱ロール紙 感熱紙 感熱【三菱製紙】【代引手数料無料】♪", (False, 50.0)),
    ("regiroll.json", "80×80×12mm", "感熱レジロール紙 (高保存) 58×80×12mm 【80巻入】 (1梱包) レジペーパー レジ用感熱紙 レジ用紙 レシート 汎用 レジ用感熱紙 レジスター", (False, 80.0)),
    ("regiroll.json", "80×80×12mm", "レジ用感熱ロール紙 レシートロール 幅80mm×外径80mm 【大容量80m/巻・4巻/5巻/20巻/80巻】 レジ用感熱ロールペーパー サーマルロール レジロール感熱紙 キャッシュレス決済端末 ポータブルPOS端末対応 trp-8080", (False, None)),
]
bad = []
for file, name, item, want in cases:
    got = check(file, name, item)
    if got[0] != want[0] or (want[0] and got[1] != want[1]):
        bad.append((name, item, got, want))
# 区分ごとに「一致すべき例」と「外すべき例」が2件ずつあるかを確かめる。
# LACK_ALLOWED は、この確認を入れる前（2026-12-22）から例が足りない区分の数。
# 例を足したら減らす。数を増やして通してはいけない。
LACK_ALLOWED = {
    "battery.json": 2, "console.json": 4, "danboru.json": 2, "diaper.json": 5,
    "hdd.json": 3, "kairo.json": 1, "memory.json": 4, "monitor.json": 5,
    "paper.json": 2, "petfood.json": 2, "protein.json": 10, "psu.json": 4,
    "rice.json": 3, "sdcard.json": 4, "ssd.json": 5, "tissue.json": 1,
    "water.json": 1,
}
counts = Counter((file, name, want[0]) for file, name, _, want in cases)
lack_total = 0
for path in sorted(pathlib.Path("data").glob("*.json")):
    products = json.loads(path.read_text(encoding="utf-8")).get("products", [])
    lack = [s["name"] for s in products
            if min(counts[path.name, s["name"], True], counts[path.name, s["name"], False]) < 2]
    lack_total += len(lack)
    if len(lack) > LACK_ALLOWED.get(path.name, 0):
        bad.append((path.name, "例が2件ずつ足りない区分", lack))

# 並べ方: 送料別で3,980円未満の出品は送料込みの後ろ、3,980円以上は単価順のまま。
# 価格順の検索で1ページ目が送料別だけなら、2ページ目も見て送料込みを探す
def item(shop, price, postage):
    return {"itemName": "テスト品", "itemPrice": price, "postageFlag": postage, "shopName": shop, "pointRate": 1}


filler = [{"itemName": "別の物", "itemPrice": 1, "shopName": "x"}] * 28
result_pages = {1: [item("送料別の安い店", 3000, 1), item("送料別の店2", 3100, 1)] + filler, 2: [item("送料込みの店", 3500, 0), item("高い送料別", 3980, 1)]}
b.LIVE, saved = True, (b.LIVE, b.api_search)
b.api_search = lambda keyword, low, page, *rest: result_pages.get(page, [])
order = [o["shop"] for o in b.offers_for({"name": "t", "keyword": "t", "min_price": 1, "must": [["テスト品"]]}, [], limit=4)]
b.LIVE, b.api_search = saved
if order != ["送料込みの店", "高い送料別", "送料別の安い店", "送料別の店2"]:
    bad.append(("送料別の並べ方", order))

# 「一緒に買うなら」の組み合わせに、無いページや自分自身が入っていないか
names = {n for _, _, _, entries in b.SECTIONS for n, _ in entries}
for name, others in b.TOGETHER.items():
    if name not in names or name in others or len(set(others)) != 4 or not set(others) <= names:
        bad.append(("一緒に買うならの組み合わせ", name, others))

print("cases", len(cases), "/ fail", len(bad), "/ 例が足りない既存の区分", lack_total)
for row in bad:
    print("  FAIL", row)
sys.exit(1 if bad else 0)
