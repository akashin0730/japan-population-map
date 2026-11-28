"""データセンター（稼働中・建設中・計画）の手作業リスト → data/datacenters.geojson

事業者・自治体の発表や報道を見て、要点だけを自分の言葉で書き起こしたもの（2026年11月時点）。
位置は市区町村や工業団地くらいの目安で、建物の正確な場所ではない。
すべてを網羅した一覧ではない。各項目の状況・規模は出典の時点のもの。

列: 事業者, 名前, 場所, 緯度, 経度, 状況(op 稼働中 / uc 建設中 / pl 計画・構想), 規模(MW, 不明は None), 開業の時期, 補足, 出典URL
"""
import json

DC = [
    # 北海道
    ('ソフトバンク', '北海道苫小牧AIデータセンター', '北海道苫小牧市', 42.62, 141.75, 'uc', 300, '2026年度（当初50MW）', '将来300MW超へ拡張の計画',
     'https://www.softbank.jp/business/service/platform/datacenter/tomakomai/'),
    ('さくらインターネット', '石狩データセンター', '北海道石狩市', 43.23, 141.36, 'op', None, '2011年〜', '増設を進めている',
     'https://japandatacenter.org/prefectures'),
    ('フラワーコミュニケーションズ', '石狩再エネデータセンター第1号', '北海道石狩市', 43.21, 141.32, 'uc', None, '2026年春予定', '再生可能エネルギーで動かす計画',
     'https://aiteller.jp/blog/nihon-ai-datacenter-kensetsu-keikaku'),
    ('ゲットワークス', 'コンテナ型データセンター', '北海道苫小牧市', 42.68, 141.67, 'uc', None, '2026年3月予定', '',
     'https://aiteller.jp/blog/nihon-ai-datacenter-kensetsu-keikaku'),
    ('電源開発（J-POWER）', 'データセンター計画', '北海道上ノ国町', 41.80, 140.10, 'pl', None, '', '',
     'https://japandatacenter.org/prefectures'),
    # 東北
    ('秋田県・秋田市（事業者は調整中）', '秋田AIデータセンター構想', '秋田県秋田市（下新城・北部工業団地が候補）', 39.79, 140.07, 'pl', 500, '2030年代前半', '整備費は約2兆円とされる。報道ベース',
     'https://www.2sheep.jp/news/japan-dc-investment-report-2026-10'),
    ('fantasista', 'データセンター計画', '宮城県仙台市', 38.27, 140.87, 'pl', None, '', '',
     'https://japandatacenter.org/prefectures'),
    # 関東
    ('NTTデータグループ', '東京TKY11', '千葉県白井市', 35.79, 140.06, 'uc', 50, '2027年4月予定', '',
     'https://www.nttdata.com/global/ja/news/release/2026/041700/'),
    ('NTTデータグループ', '東京TKY12', '千葉県白井市', 35.805, 140.085, 'pl', 200, '第1期は2030年以降', '国内最大級のキャンパス計画',
     'https://www.nttdata.com/global/ja/news/release/2026/041700/'),
    ('STT GDC', 'STT Tokyo 2', '千葉県印西市（グッドマンビジネスパーク内）', 35.80, 140.15, 'uc', 38, '2027年初め予定', 'キャンパス全体では最大70MW',
     'https://cloud.watch.impress.co.jp/docs/wdc/1597069.html'),
    ('MCデジタル・リアルティ', 'NRTキャンパス', '千葉県印西市', 35.785, 140.17, 'op', None, '', '印西で複数棟を運営・増設',
     'https://japandatacenter.org/facilities'),
    ('大和ハウス工業', 'DPDC印西パーク', '千葉県印西市', 35.82, 140.13, 'uc', 600, '段階的に開業', '複数棟の大型開発',
     'https://japandatacenter.org/facilities'),
    ('Google', 'データセンター用地', '千葉県印西市（千葉ニュータウン）', 35.79, 140.20, 'pl', None, '', '用地取得の報道',
     'https://cafe-dc.com/special/foreign-owned-data-centers-expanding-into-japan-2024-2025/'),
    ('AirTrunk', 'TOKキャンパス', '千葉県印西市（千葉ニュータウン）', 35.775, 140.19, 'pl', None, '', '',
     'https://cafe-dc.com/special/foreign-owned-data-centers-expanding-into-japan-2024-2025/'),
    ('CloudHQ', 'データセンター計画', '千葉県印西市（牧の原）', 35.81, 140.19, 'pl', None, '', '',
     'https://cafe-dc.com/special/foreign-owned-data-centers-expanding-into-japan-2024-2025/'),
    ('JERA', '千葉火力発電所構内のデータセンター計画', '千葉県千葉市中央区', 35.57, 140.10, 'pl', 400, '', '発電所の敷地を活用する計画',
     'https://aiteller.jp/blog/nihon-ai-datacenter-kensetsu-keikaku'),
    ('KDDI', '多摩の新データセンター', '東京都多摩市', 35.64, 139.45, 'uc', 18, '2027年秋予定', '多摩地区全体で最大100MW',
     'https://www.nikkei.com/article/DGXZQOUC126EO0S5A610C2000000/'),
    ('FLOW', 'TK7', '東京都心部（詳しい場所は非公表）', 35.69, 139.75, 'uc', 6, '2027年1〜3月予定', '敷地全体で30MWの見込み',
     'https://cloud.watch.impress.co.jp/docs/wdc/2052926.html'),
    ('ESR', '有明のデータセンター計画', '東京都江東区有明', 35.635, 139.79, 'pl', 60, '', '',
     'https://japandatacenter.org/prefectures'),
    ('三井不動産', 'データセンター計画', '東京都日野市', 35.67, 139.39, 'pl', None, '', '',
     'https://japandatacenter.org/prefectures'),
    ('Princeton Digital Group', 'TY1', '埼玉県さいたま市', 35.86, 139.65, 'pl', 96, '', '',
     'https://cafe-dc.com/special/foreign-owned-data-centers-expanding-into-japan-2024-2025/'),
    ('グッドマン', 'データセンター計画', '神奈川県相模原市', 35.57, 139.37, 'pl', None, '', '',
     'https://japandatacenter.org/prefectures'),
    ('NTTデータグループ', '栃木のデータセンター計画', '栃木県栃木市', 36.38, 139.73, 'pl', 100, '第1棟は2028年度予定', '用地を取得済み',
     'https://www.nttdata.com/global/ja/news/topics/2025/020500/'),
    # 中部
    ('GigaStream ほか', '南砺キャンパス', '富山県南砺市', 36.56, 136.88, 'pl', 300, '', '2026年6月に市と協定',
     'https://www.city.nanto.toyama.jp/soshiki/shokokigyoritchi/7142.html'),
    # 関西
    ('MCデジタル・リアルティ', 'KIX15', '大阪府茨木市', 34.82, 135.57, 'uc', 24, '2028年10〜12月予定', '2026年10月着工',
     'https://built.itmedia.co.jp/bt/articles/2610/28/news077.html'),
    ('関西電力・サイラスワン', '箕面のデータセンター', '大阪府箕面市', 34.83, 135.47, 'uc', None, '2029年7月完成予定', '延床約3万㎡',
     'https://kansai-sanpo.com/kanden-dc-osk2/'),
    ('ESR・Colt', '箕面のデータセンター計画', '大阪府箕面市', 34.85, 135.50, 'pl', 130, '', '',
     'https://japandatacenter.org/prefectures'),
    ('KDDI', '大阪堺データセンター', '大阪府堺市堺区（シャープ堺工場跡）', 34.565, 135.45, 'op', None, '2026年1月', '工場の設備を再利用',
     'https://aiteller.jp/blog/nihon-ai-datacenter-kensetsu-keikaku'),
    ('ソフトバンク', '堺AIデータセンター', '大阪府堺市堺区（シャープ堺工場跡）', 34.555, 135.435, 'uc', 150, '', '当初は50MW規模とする報道もある',
     'https://japandatacenter.org/facilities'),
    ('オプテージ', '曽根崎データセンター', '大阪府大阪市北区', 34.70, 135.50, 'op', 7.4, '2026年1月', '都市型',
     'https://news.mynavi.jp/techplus/article/20230126-2575926/'),
    ('NTTデータグループ', '京阪奈OSK11', '京都府精華町', 34.76, 135.79, 'op', 30, '2026年', '',
     'https://www.nttdata.com/global/ja/news/topics/2026/040900/'),
    ('EdgeConneX', '京田辺のデータセンター', '京都府京田辺市', 34.81, 135.76, 'uc', None, '2027年10〜12月予定', '八幡市と合わせて140MW超',
     'https://aiteller.jp/blog/nihon-ai-datacenter-kensetsu-keikaku'),
    ('EdgeConneX', '八幡のデータセンター', '京都府八幡市', 34.87, 135.71, 'uc', None, '2027年10〜12月予定', '京田辺市と合わせて140MW超',
     'https://aiteller.jp/blog/nihon-ai-datacenter-kensetsu-keikaku'),
    ('NTTデータグループ（報道）', '大阪湾岸のAIデータセンター構想', '大阪府大阪市（湾岸部）', 34.64, 135.42, 'pl', 500, '', 'Anthropic向けとの報道。正式発表ではない',
     'https://saitoshika-west.com/blog-entry-10480.html'),
    # 九州
    ('NTT西日本', '博多のデータセンター', '福岡県福岡市', 33.59, 130.42, 'pl', 5, '2029年度予定', '',
     'https://aiteller.jp/blog/nihon-ai-datacenter-kensetsu-keikaku'),
    ('APL', '北九州学研都市のデータセンター計画', '福岡県北九州市若松区', 33.89, 130.71, 'pl', 120, '', '',
     'https://aiteller.jp/blog/nihon-ai-datacenter-kensetsu-keikaku'),
    ('（事業者は報道参照）', '糸島のデータセンター計画', '福岡県糸島市', 33.56, 130.20, 'pl', 300, '', '',
     'https://www.data-max.co.jp/article/75124'),
    ('JR九州電気システム', '久留米のデータセンター', '福岡県久留米市', 33.32, 130.51, 'uc', 1, '2027年4月予定', '',
     'https://aiteller.jp/blog/nihon-ai-datacenter-kensetsu-keikaku'),
    ('（市が公表）', '薩摩川内のAIデータセンター計画', '鹿児島県薩摩川内市', 31.81, 130.30, 'pl', 350, '', '累計の規模。投資予定額は約8,500億円',
     'https://www.2sheep.jp/news/japan-dc-investment-report-2026-10'),
]


def main():
    feats = []
    for op, name, place, lat, lng, st, mw, when, note, src in DC:
        assert st in ('op', 'uc', 'pl'), name
        p = {'o': op, 'n': name, 'a': place, 's': st, 'src': src}
        if mw is not None:
            p['mw'] = mw
        if when:
            p['w'] = when
        if note:
            p['x'] = note
        feats.append({'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [lng, lat]}, 'properties': p})
    json.dump({'type': 'FeatureCollection', 'features': feats}, open('data/datacenters.geojson', 'w'), ensure_ascii=False, separators=(',', ':'))
    print(len(feats), {s: sum(f['properties']['s'] == s for f in feats) for s in ('op', 'uc', 'pl')})


if __name__ == '__main__':
    main()
