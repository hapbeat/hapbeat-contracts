# Changelog

本 repo の版は [specs/versioning.md](specs/versioning.md) §3.7 に従う。major は全製品の major、minor は追加だけの仕様変更、patch は文言の修正である。1.0.0 までは tag を打たず、変更を「Unreleased」に積む。各項目には `versioning.md` §6 の分類（追加・破壊・修正）を付ける。

## Unreleased（1.0.0 に含める）

### 追加

- `versioning.md` を全面改訂（DEC-096）: 全製品の major を揃える規則、「SDK・helper の major ≥ ファームの major なら動く」、同じ major の中は追加だけ、製品単独で major を上げない、方式の世代（Stream Gen 1 / Gen 2）の呼び方、変更の分類表、無視する規則と拒否する規則、凍結している形式、永続データの版、0.x → 1.x の移行表、1.0 の条件。
- `message-format.md`: §4.0 拡張の規則と command_type の割当、0x12 CAPS_REQ / 0x13 CAPS（能力申告）、0xFF ERROR のコード表と返す規則、`protocol_version` の意味、STOP_ALL が stream session を終えること、PING・PONG の凍結。
- `serial-config.md`: `get_info` の `caps`・`stream_protocol`・`storage_incompatible`、§4.23 `reset_storage`。
- `stream-session.md`: 1.x の要件（拡張 PING は unicast で TTL/3 以下、lease slot は 32 以上、再発行の規則と tail の flag bit 2 `lease_reissued`、stream を受けないノードの tail、受信側の判定順と ERROR、送信側の要件、診断の項目）と、1.x の SDK の PONG の分類規則（32 byte 以上の tail を読み、予約と未知の flag を無視する）。superseded の保留を解くのは `lease_reissued` の応答だけ。
- `sdk-multi-stream.md`: `deferredReason` の値の追加、BEGIN の再送、live source の無入力時の無音、STOP_ALL で止まった endpoint の扱い（§6.13）。
- `helper-streaming.md`: 既存の `stream_ack`・`stream_displaced` の定義、`stream_lost` と `stream_begin.takeover`（1.x）。
- `helper-ws.md`（新規）: `helper_hello` の `generation`・`types`・`features` と、Studio・ブラウザの client が能力で機能を判定する規則。
- `sdk-multi-stream.md` §6.14 差し替え（re-splice、Unity SDK の実装を契約にした）と §6.15 モーター 1 個の endpoint では pan を適用しない混合。`message-format.md`: モーター 1 個の受信機は stereo の stream を (L+R)/2 で鳴らす、`haptic_channels` はモーターの数、BEGIN の flush の閾値 32 ms を契約として扱う。
- `kit-format.md`: `caps.kit_schema` と `caps.kit_clip_formats` による照合。
- fixture `stream-session-cases.json`（PONG の分類と受信側の判定）、`wire-extension-cases.json`（CAPS・ERROR・PLAY の末尾・PING の長さ）と、その参照テスト `tests/test_wire_compat.py`。
- `display-layout.md`「UI 設定のボタンと画面の向き」（DEC-098）: UI 設定（ui-config）の `display.orientation` と `display.button_actions`。ボタンの ID は画面の文字が読める向きで見た位置（Band は左・中央・右、Duo は 3 個の列の上・中・下と 2 個の列の上・下）で、機器が向きに応じて物理スイッチへ割り当てる。Wi-Fi 選択画面の操作も位置で固定する。
- `scene-recording.md` §2 の `takes`、§5 記録のログ（JSON Lines の `start` / `take` / `take_end` / `cue` / `level` / `fail` / `end`、印 `HAPBEAT_SCENE `）、§6 プロジェクトの設定 `hapbeat-scene.json`、§7 記録と cue 表の突き合わせ。`cue-table.md` §10 イベントの一覧（`inventory.json`）と Event Map から cue 表の初版を作る規則（DEC-101）。schema `scene-log-record`・`scene-project`・`cue-inventory` と `scene-session` の `takes`、fixture `sample-scene-log.jsonl`・`sample-scene-project.json`・`sample-cue-inventory.json`。
- `scene-recording.md`: 動画のプロジェクト（ゲームの記録を使わず、映像に触覚を付ける。`viewer-data.json` が原本）、§3.2.1 `viewer-data.json` の任意の `chapters`（映像の区切り。選んで再生・範囲で繰り返す目印）、§3.3 映像の音声トラックは任意で、動画のプロジェクトでは再生する側が番組の音として流してよい。schema `scene-viewer-data` の `chapters`。
- `demo-session.md`「デモごとの設定」と descriptor の option の `scope`（`session` / `device`）、`demo-switch-control.md`「Demo settings」の `DEMO_SETTINGS_GET` / `DEMO_SETTINGS` / `DEMO_SETTINGS_SET`（DEC-099）。`DEMO_SETTINGS` の `hub_id`。schema と fixture（`descriptor_boxing`、`unsigned_demo_settings_*`）。
- `demo-session.md`「触覚の送り方」: descriptor と ticket の最上位の `haptics_delivery`（`stream` / `fire`。descriptor のキーがあれば受け取れる、配列の `fire` で使える。Hub は設定が `fire`、すべての step の descriptor にキーがあり、1 つ以上が `fire` を宣言した ticket にだけ書く。runtime は受け取った値を保存する）。`demo-switch-control.md` の `HUB_SETTINGS` / `HUB_SETTINGS_SET` の任意の `haptics_delivery`（署名の最後に、あるときだけ）。schema と fixture（`descriptor_fire`、`descriptor_stream_only`、`ticket_fire`、`unsigned_hub_settings*_delivery`）。

- `demo-session.md`「端末ごとの入力の設定」: 端末の中のファイル `hapbeat-demo-input.json`（`{"version":1,"pause_gesture":<bool>}`）。false のとき手のジェスチャーで共通の一時停止を開かない（≡ ボタンと `CONTROL` `menu_open` は効く）。無い・不正なら今までどおり。Android リモコンが adb で書く。schema `demo-input` と fixture `demo_input`。
- `demo-switch-control.md`: `CONTROL` `haptics_test` の `scene_id` で部位（`neck` / `right_wrist` / `left_wrist`）を 1 つ指定できる。指定すると Hub はその部位（`pos_neck` / `pos_r_wrist` / `pos_l_wrist`）だけへ 100 Hz を 0.6 秒鳴らす。空なら今までどおり宛先全体へ 1 秒。左右の付け間違いを確かめるため、リモコンは首 → 右手首 → 左手首の順に 1 つずつ送る。schema（`haptics_test` の `scene_id` の値）。
- `demo-session.md`「リモコンへのプリセット受け渡し」: 取り込んだプリセットは Hub のプリセット 1〜3 に書かず、リモコン内の「QR の取り込み」枠（1 つ、取り込むたびに入れ替わる）に保存し、先頭から選んだ本数までを保存しない plan（`HUB_START` または起動 extra の `steps`）として始める。形式（QR・リンク・payload）は変えない。

### 破壊

- なし。0.x のうち Stream Gen 2 に対応した SDK（`versioning.md` §9）は、1.x のファームとつながる（PING・PONG と Stream Gen 2 のパケットの形は変えていない）。0.x の SDK は、1.x のファームが送る ERROR を無視するかログに出すだけで、`lease_reissued` の付いた応答は不正な tail として無視する（0.5.0 と同じく保留のまま）。実機で確認する。
- Kit の `firmware_version_min` は major だけを比べ、`firmware_version_max` は照合しない（`versioning.md` §11）。0.x のファームは semver 全体で比べるため、1.x の書き手が `1.0.0` と書いた Kit を 0.x の機体は拒否する（意図どおり）。
- UI 設定のボタンの ID の意味（DEC-098）: これまで機器は ID を回転させない向きの物理位置として割り当てていた。`orientation: "flipped"` の UI 設定では、左右（Duo は列の上下と左右）の働きが入れ替わる。Studio の表示も見た目の位置に揃える。

### 修正

- `stream-session-v2.md` を `stream-session.md` に改名し、「v1 / v2」を Stream Gen 1（セッションなし方式）/ Stream Gen 2（セッション方式）に改めた。fixture `stream-session-v2.json` は各 SDK のテストが参照しているため名前を変えていない。
- `message-format.md`: パケットの上限（送信側 1472 bytes 以下、受信側 1500 bytes まで）、BEGIN は 28 bytes 以上で target は NUL を含め 64 bytes 以内、STREAM 系の seq の扱い。
- `stream-session.md`: lease の追い出しは最後の PING が最も古いもの、greater END の意図、DATA は 1 byte 以上の音声を持つ、前提（同時に 1 session、PING と stream は同じ socket）。
