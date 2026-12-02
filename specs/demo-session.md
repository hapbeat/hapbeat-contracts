# Demo Session

Quest 上の独立 demo runtime（Unity / Unreal の別 APK）を、体験者が自分で順番に進めるための契約。Hub runtime が「プラン」を組み、**セッション票**（session ticket）を launch context として 1 本目に渡す。各 demo は完了時に終了パネルを出し、体験者の操作で次の demo を直接起動する。自動では遷移しない。

[Demo Switch control protocol](demo-switch-control.md)（UDP 7710）とは独立して動作する。Demo Switch は operator 用の外部操作として併存し、セッション票の有無に関係なく従来どおり使える。

## 用語

- **descriptor**: demo APK が自分自身を説明する JSON。Hub はこれを読んでカタログとオプション UI を作る。
- **plan**: Hub 上で編集する step の並び。Hub 内に保存される（形式は Hub 実装の内部仕様）。
- **step**: plan の 1 要素。1 つの demo を 1 回体験する単位（例: 「Volley ブロック 3 点先取」）。同じ demo を複数 step に置いてよい。
- **session ticket**: 実行中 plan の不変部分と現在位置を持つ JSON。runtime 間を Intent extra で受け渡す。

## Descriptor

- demo APK は Android assets の root に `hapbeat-demo-session.json` を同梱する（Unity は `Assets/StreamingAssets/`、Unreal は UPL で `assets/` へ copy）。UTF-8、最大 16384 bytes。
- Schema: [`demo-session-descriptor.schema.json`](../schemas/demo-session-descriptor.schema.json)。例: [`sample-demo-session.json`](../fixtures/sample-demo-session.json) の `descriptor_*`。
- `demo_id` は Demo Switch と同じ identifier 規則（`[a-z0-9][a-z0-9._-]{0,63}`）。
- `options` は列挙型だけを持つ。各 option は `id`、`label`、`values`（`value` と `label`）、`default` を持つ。`value` は文字列。`when` を持つ option は、指定した別 option の値がいずれかに一致するときだけ有効で、それ以外では ticket に含めない。
- `scope`（任意、既定 `session`）は option の種類。`session` は体験ごとに選ぶもの（プリセットや plan の step が持つ）。`device` はその端末でのデモごとの調整（例: Boxing の触覚の強さ `haptics_db`）で、step は持たず、Hub の「デモごとの設定」から ticket に入る（下の [デモごとの設定](#デモごとの設定)）。
- `supports.haptics_toggle` が true の demo は、実行中の触覚 ON/OFF（下記）を実装する。
- `minutes` は 1 step の目安時間（分、表示用）。
- `haptics_delivery`（任意）は、その demo が対応する触覚の送り方の配列（`"stream"` と `"fire"`、重複なし。例 `["stream","fire"]`）。**キーがあること**は、その runtime が ticket の最上位の `haptics_delivery` を受け取れる（拒否しない）ことを表す。配列に `fire` があることは、fire を実際に使えることを表す。`["stream"]` は「受け取れるが、常にストリーム」。キーが無い demo は、この項目を含む ticket を拒否する古い runtime として扱う（下の [触覚の送り方](#触覚の送り方)）。

Hub は package / activity を **descriptor から取らない**。PackageManager で launcher activity を列挙し、各 package の assets から descriptor を読めたものだけをカタログに載せ、起動先 component は PackageManager の解決結果を使う。

## Session ticket

- Android Intent の String extra `com.hapbeat.demo_session.ticket` に JSON 文字列 1 本として載せる。UTF-8、最大 16384 bytes。
- Schema: [`demo-session-ticket.schema.json`](../schemas/demo-session-ticket.schema.json)。

```json
{"version":1,"session_id":"0f3a9c2e7b1d4a56","index":1,"haptics_ui":false,
 "steps":[
  {"demo_id":"volley","title":"バレー ブロック 3点","package":"jp.hapbeat.volley","activity":"com.unity3d.player.UnityPlayerGameActivity","options":{"scene":"block","points":"3"},"retry":true},
  {"demo_id":"trex-encounter","title":"T-Rex","package":"com.hapbeat.trexencounter","activity":"com.epicgames.unreal.GameActivity","options":{},"retry":false}],
 "finish":{"package":"jp.hapbeat.demohub","activity":"com.unity3d.player.UnityPlayerGameActivity"}}
```

- `index` は起動される側の step 位置（0 始まり）。`index == len(steps)` は「全 step 完了」を表し、`finish` の runtime（Hub）だけが受け取る。
- `title` は終了パネルの「次へ：<title>」表示に使う。
- `options` は該当 descriptor の有効 option をすべて含む。受け手は未知 option・未知 value を既定値に置き換えて続行し、警告ログを出す（体験を止めない）。
- `retry` が true の step だけ、終了パネルに「もう一度」を出す。
- `haptics_ui` は触覚 ON/OFF ボタンの表示状態。session 全体で引き継ぐ。
- `recenter_ui`（任意、既定 false）は「視線をリセット」ボタンの表示状態。`haptics_ui` と同じく session 全体で引き継ぐ。
- `hand_style`（任意）は共通の手の見た目（`ghost` / `skin`）。Hub の管理画面（またはリモコンの `HUB_SETTINGS_SET`）で選び、共通の手を使う runtime だけが従う。自前の手を持つ runtime は無視してよい。省略時は各 runtime の既定。実行中は Demo Switch の `CONTROL`（`hand_style_ghost` / `hand_style_skin`）で変えられ、変えた見た目は同じ session の以降の step に引き継ぐ（次の ticket の `hand_style`）。
- `narration_volume`（任意、既定 50）はナレーション（案内音声）の音量。0〜100 の 10 刻みの整数（0 は無音）。Hub の管理画面（またはリモコンの `HUB_SETTINGS_SET`）で決め、ナレーションを持つ runtime が下の「ナレーションの音量」の規則で再生ゲインに使う。session 全体で引き継ぐ。省略時は 50。
- `haptics_delivery`（任意、`"stream"` | `"fire"`、省略 = `stream`）は触覚の送り方。Hub は値が `fire` のときだけ、下の [触覚の送り方](#触覚の送り方) の条件で書く。session 全体で引き継ぐ。

### 受け取り

1. runtime は起動時（cold start）に extra を読み、schema 検証し、自分の `demo_id` と `steps[index].demo_id` が一致する場合だけ session mode に入る。不一致・不正なら警告ログを出し、extra が無い場合と同じ通常動作にする。
2. 読み取った extra は Intent から削除する。session mode は process 内でだけ保持し、永続化しない。
3. session mode では `steps[index].options` を適用し、demo の自動再開（試合の自動リスタート等）を止め、完了時に終了パネルを出す。

### 次の runtime の起動

- 起動側は ticket の `index` を 1 進め、`haptics_ui` を現在値に更新した ticket を付けて、`steps[index+1]`（最後なら `finish`）の component を **明示 Intent**（`setClassName`）、flags `FLAG_ACTIVITY_NEW_TASK | FLAG_ACTIVITY_CLEAR_TASK` で起動する。
- 起動要求が成功したら、自分の触覚・音・7710 listener を止めて自分の task を終了する（`finishAndRemoveTask` 相当）。次の runtime は毎回 cold start で ticket を読む前提とする。
- 起動に失敗したら終了パネルにエラーを表示し、自分は終了しない。
- 起動先 component は ticket（= Hub が端末内で解決した値）だけから取る。network command から package / activity を受け取らない原則（Demo Switch）は維持する。

## 終了パネル

session mode の runtime は、demo 固有の完了イベントで、体験者の正面に終了パネルを出す。

- 表示: 見出し「体験完了」、`<index+1> / <len(steps)>`、ボタン。
- ボタン: `retry` が true なら「もう一度」。次 step があれば「次へ：<次 step の title>」、最後なら「デモを終了」。runtime はこの間にデモ独自のボタン（同じ step の別のモードへ進むなど）を置いてよく、これは `retry` に関係なく出す。
- 表示後 1.0 秒間はボタンを受け付けない（誤操作防止）。パネル表示中はゲーム入力を止める。
- 入力: 人差し指先のポーク（ハンドトラッキング）と、コントローラの ray + trigger の両方。
- 「もう一度」は同じ step を demo 内で再開する（process 再起動ではない）。終了パネルを閉じる。

- 置く位置は runtime ごとに指定できる（Unity: scene の `DemoSessionPanelAnchor`、Unreal: `UHapbeatDemoSessionPanelAnchor`）。指定が無ければ HMD 正面。表示後は空間に固定し、頭に追従させない。

## 共通の一時停止

- 自前のメニューを持たない runtime は、共通の一時停止パネル（再開 / 最初からやり直す / 視線をリセット / Hub に戻る）を持つ。自前のメニューを持つ runtime はそちらを使い、共通の一時停止は無効にする。
- 開閉は左手の Quest 標準メニュー操作（ハンドトラッキングの system menu gesture）とコントローラの ≡ ボタン。設定で「左手のひらを顔に向けて親指と人差し指をつまみ 2 秒保持」に切り替えられる。手のジェスチャーは端末ごとに無効にできる（「端末ごとの入力の設定」）。
- 一時停止中はゲーム進行・音（ナビ音声を含む）・触覚を止める。パネルは HMD 正面に出して固定する。「Hub に戻る」は Hub がインストールされているときだけ出す。
- 終了パネルの表示中も開ける（終了パネルが手の届かない場所に出たときに、正面へ戻すか Hub へ戻れるように）。このとき終了パネルは一時停止を閉じるまで隠し、一時停止パネルは「閉じる / 視線をリセット / Hub に戻る」だけを出す（もう一度・次へは終了パネルが受け持つ）。閉じると終了パネルが再び出て、ゲームは止まったまま。`CONTROL` の `menu_open` も同じ。

## 触覚 ON/OFF

- step 開始時の触覚は常に ON。
- `supports.haptics_toggle` の demo は、`haptics_ui` が true の間、視界の左下に触覚 ON/OFF ボタンを常時表示する。表示文言は「Haptics / ON」「Haptics / OFF」（位置は「視線をリセット」節）で、どちらでも幅は変えない。ボタンはポークとコントローラ ray で切り替える。
- OFF は Hapbeat への出力だけを止める。音・映像は変えない。OFF にした時点で再生中のループ・Stream も止める。
- `haptics_ui` の初期値は Hub の plan 設定（既定 false）。実行中は Demo Switch の `CONTROL` `haptics_ui_show` / `haptics_ui_hide` で変更でき、次の step へ引き継ぐ。触覚自体の ON/OFF は `haptics_on` / `haptics_off` で外部から指定でき、step を跨いで引き継がない。
- session mode でなくても、descriptor が `haptics_toggle` を宣言した demo は同じ CONTROL を受け付ける（`haptics_ui` の初期値 false）。

## 視線をリセット

- すべての runtime（Hub を含む）は、視界の左下に頭へ追従する「視線をリセット」ボタンを持つ（触覚ボタンと横並び、視線をリセットが左。目から 0.45 m・下 30°、左 19.5° / 左 5°、各 88×64 mm、英語 2 行ラベル Reset / View・Haptics / ON・OFF。頭の水平の向きへゆっくり追従し、上下の傾きは無視）。既定は非表示。表示は ticket の `recenter_ui`（Hub の管理画面で設定）と、Demo Switch の `CONTROL` `recenter_ui_show` / `recenter_ui_hide` で切り替え、次の step へ引き継ぐ。
- 押すと（または `CONTROL` `recenter`）、体験者の今の頭の位置と向きを、その runtime の開始位置・正面として合わせ直す（アプリ空間のリセンター。OS の再センタリングは使わない）。表示中の共通パネル（Hub・終了・一時停止）も正面へ置き直す。床の高さは変えない。
- 「向き」は頭の水平の向き。ただし頭が水平から 20° を超えて傾いている間（ボタンや左手を見下ろしている間）は、直前に水平近く（20° 以内）を見ていたときの向きを使う（3 秒以内かつ今の向きとの差が 60° 以内のときだけ）。左下のボタンを見て押すと、その視線の向きが正面になってしまうため。共通パネルを HMD 正面に出すときの「正面」も同じ。
- Quest の Meta ボタン長押し（OS のリセンター）を検知したときも、表示中の共通パネルを正面へ置き直す。

## 共通パネルの描画

- 共通パネル（Hub・終了パネル・一時停止パネル・触覚ボタン・視線をリセット）は、シーンのモデルに隠れないよう常に最前面に描く。手（共通の手）がパネルより手前にあるときは手を前に描く。
- パネルの見た目（配色・フォント・ボタンの縦並び・大きさ）は Unity と Unreal で揃える。
- 一時停止中も手のトラッキングと手の表示は止めない（パネルを操作できるように）。

## 端末ごとの Hapbeat 宛先（device address file）

複数の HMD を同時に使う展示で、HMD ごとに触覚の宛先（player / group）を分けるための端末単位の設定。アプリを開いて個別に変える手間をなくすため、インストール時に operator の PC から書き込む。

- 置き場所: 各 demo runtime（Hub を含む）の app-specific external files directory 直下の `hapbeat-device.json`（Android の `Context.getExternalFilesDir(null)`。Quest では `/sdcard/Android/data/<package>/files/`）。runtime は追加の権限なしで読める。adb から `adb push`（または adb shell での書き込み）で書ける。書くのは operator の PC（`hapbeat-demos/tools/install-demos.ps1 -Group n`）か、Wi-Fi adb でつないだ Android リモコン（その HMD に入っている全 demo の分を一度に書き換える）。
- 形式: `{"version":1,"player":<int>,"group":<int>}`。値は 1〜99、または -1（その軸は指定しない）。schema: [`demo-device-address.schema.json`](../schemas/demo-device-address.schema.json)。最大 1024 bytes。
- 適用: runtime は起動時、Hapbeat SDK の初期化後に 1 回読み、-1 でない軸を SDK の address override（`SetAddressOverride(player, group, persist: false)`）に設定する。ビルドで固定された軸（Unity `HapbeatConfig.buildOverride*`、Unreal `ForcedOverride*`）はそちらが優先し、ファイルでは変わらない。ファイルの値は、端末に保存された override（PlayerPrefs 等）より優先する。実行中に runtime の UI や API で変えるのは自由。
- ファイルが無い・壊れている場合は何もしない（不正なら警告ログ）。適用結果をログ `HAPBEAT_DEVICE_ADDRESS player=<n> group=<n>` で出す。
- Hub は自身のファイルを読み、待機画面に「この端末: player / group」を表示する。Hub が触覚を出すのは、管理画面の「触覚テスト」とリモコンの `CONTROL` `haptics_test`（100 Hz の正弦波を 1 秒、この宛先へ。`scene_id` で部位〔首・右手首・左手首〕を指定すると、その部位だけへ 0.6 秒）だけ。端末の Hapbeat に届くか、グループが合っているかを設営時に確かめるため。
- session ticket はこの値を運ばない。各 runtime が自分のファイルを読む。

## 端末ごとの入力の設定（demo input file）

展示で体験者が左手のジェスチャーで誤って共通の一時停止を開き、デモが止まるのを防ぐための端末単位の設定。session ticket・Hub の設定には入れず（ticket は知らない項目を拒否するため、食い違うと runtime が起動しない）、宛先のファイルと同じく端末の中のファイルで切り替える。

- 置き場所: 共通の一時停止を持つ各 demo runtime の app-specific external files directory 直下の `hapbeat-demo-input.json`（`hapbeat-device.json` と同じディレクトリ。Quest では `/sdcard/Android/data/<package>/files/`）。`hapbeat-device.json` には混ぜない。書くのは Wi-Fi adb でつないだ Android リモコン（その HMD に入っている、共通の一時停止を持つ全 demo の分を一度に書く）。Hub と、共通の一時停止を持たない runtime は読まない。
- 形式: `{"version":1,"pause_gesture":<bool>}`。schema: [`demo-input.schema.json`](../schemas/demo-input.schema.json)。最大 1024 bytes。
- `pause_gesture`: false のとき、手のジェスチャー（左手の Quest 標準メニュー操作、および設定で選んだ「手のひらを顔に向けてつまみ 2 秒保持」）で共通の一時停止を開閉しない。コントローラの ≡ ボタンと `CONTROL` の `menu_open` / `menu_close` は今までどおり効き、一時停止パネルのボタン（再開・閉じる）でも閉じられる。true はファイルが無いときと同じ。
- 適用: runtime は起動時に 1 回読む。実行中の書き換えは次の起動から効く。
- ファイルが無い・読めない・1024 bytes を超える・形が違う（知らない version、知らない項目を含む）場合は、ジェスチャーを有効（今までどおり）にする。不正なら警告ログ。結果をログ `HAPBEAT_DEMO_INPUT pause_gesture=<true|false> source=<path|(none)>` で 1 行出す。
- 共通の一時停止を使わず自前のメニューを持つ runtime は、このファイルを読まない（自前のメニューの操作は runtime が決める）。

## Hub を外部から起動してセッションを始める

- Hub は起動 Intent の String extra `com.hapbeat.demo_hub.start` を受け付ける。値は JSON 1 個（最大 4096 bytes）:
  - `{"version":1,"preset":1}` … Hub のプリセット 1〜3 の plan で session を開始。
  - `{"version":1,"demo_id":"handdemo","options":{"tutorial":"on"}}` … そのデモ 1 本の session（options は省略可、未指定・未知値はデモごとの設定の値、retry=false、finish=Hub、`haptics_ui` / `recenter_ui` / `hand_style` は Hub の管理画面の設定）。
  - `{"version":1,"steps":[{"demo_id":"handdemo","options":{"tutorial":"on"},"retry":true},{"demo_id":"trex-encounter"}]}` … 外部（リモコン）で組んだ plan の session。`steps` は 1〜32 件、各 step は `demo_id`（必須）、`options`（任意、規則は 1 本指定と同じ）、`retry`（任意、既定 false）だけを持つ。`haptics_ui` / `recenter_ui` / `hand_style` と `finish` は 1 本指定と同じく Hub が決める。未インストール・不正な step が 1 つでもあれば全体を開始しない。Hub のプリセット 1〜3 は変えない（外部の plan は保存しない）。
  - `preset` / `demo_id` / `steps` はどれか 1 つだけ。未知フィールドは不正。
- 受け付けたら Hub は自分のトップ画面を出さずに ticket を作って 1 本目を起動する（起動遷移の規則は同じ）。不正・未インストールなら Hub のトップを開いてステータス行に理由を出す。
- 外部リモコンは Wi-Fi adb の `am start -n jp.hapbeat.demohub/com.unity3d.player.UnityPlayerGameActivity --es com.hapbeat.demo_hub.start '<json>'` でこれを使う。Hub が前面にあるときは、adb を使わずに Demo Switch の `HUB_START` / `PRESET_START`（[Hub start](demo-switch-control.md#hub-start)）でも同じ session を始められる。Demo Switch の `SWITCH`（UDP）は従来どおり ticket なしの直接起動で、session にはならない。

## リモコンへのプリセット受け渡し（QR / リンク）

Web のデモ紹介ページ（devtools-site のショーケース）で来場者が組んだ plan（希望順のプレイリスト）を、Android リモコン（`hapbeat-demos/android/demo-remote`）に渡して、そのまま session として始めるための形式。Hub のプリセット 1〜3 はスタッフがあらかじめ作る本番用なので、取り込みでは書き換えない。リモコンは取り込んだ内容をリモコン内の「QR の取り込み」枠（1 つ。取り込むたびに入れ替わる）に保存し、開始は Hub に保存しない plan の起動（Demo Switch の `HUB_START`（[Hub start](demo-switch-control.md#hub-start)）、または「Hub を外部から起動してセッションを始める」の `steps`）で行う。ページから LAN 内の端末へ直接送る方式は採らない（HTTPS のページから `http://<LAN の IP>` への送信はブラウザが制限するため）。

- ペイロード: JSON 1 個。UTF-8 で最大 **700 bytes**（QR を誤り訂正 M で読みやすい大きさに保つため）。Schema: [`demo-remote-preset.schema.json`](../schemas/demo-remote-preset.schema.json)。例: [`sample-demo-remote-preset.json`](../fixtures/sample-demo-remote-preset.json)。
  ```json
  {"version":1,"presets":[{"name":"XR Kaigi A","steps":[{"demo_id":"energy-duel","options":{"tutorial":"on"},"retry":true},{"demo_id":"volley","options":{"scene":"match"}}]}]}
  ```
  - `presets` は 1〜3 件。`name` は 1〜40 文字（Unicode のコードポイントで数える）で、空白以外の文字を 1 つ以上含み、制御文字（U+0000〜U+001F、U+007F〜U+009F）と行区切り（U+2028、U+2029）を含まない。
  - `steps` は 1〜32 件で、各 step の規則は「Hub を外部から起動してセッションを始める」の `steps` と同じ（`demo_id` 必須、`options` と `retry` は任意、それ以外のフィールドは不正）。`options` のキーと値は、その demo の descriptor の `options`（`id` と `values[].value`）に従い、schema の pattern（`[a-z0-9][a-z0-9._-]*`）を満たす。
  - schema に違反するもの（未知のフィールド、型や pattern の違反、`version` が 1 以外、件数や長さの超過）と、重複したキーを持つ JSON は、全体を拒否する（一部だけ取り込まない）。
  - Web 側は、組み立て中に残りのバイト数を表示し、700 bytes を超える組み合わせを QR にしない。
- 符号化: ペイロードの UTF-8 bytes を base64url（RFC 4648 §5、`=` の padding なし）にし、先頭に `v1.` を付けた文字列を **トークン** とする。トークンは最大 937 文字で、`v1.` の後は `A-Z a-z 0-9 - _` だけからなる。
- QR とページのリンク: `https://devtools.hapbeat.com/remote/preset#<トークン>`。トークンは fragment に置くのでサーバーには送られない。QR は誤り訂正 L か M、byte モードで作る。このページは、リモコン以外の端末で開いたときの説明と、Android で開いたときの「アプリで開く」ボタンを持つ。
- アプリを開くリンク: `hapbeat-remote://preset?d=<トークン>`。Android の Chrome では `intent://preset?d=<トークン>#Intent;scheme=hapbeat-remote;package=com.hapbeat.demoremote;S.browser_fallback_url=<上の https のリンクを URL エンコードしたもの>;end` を使う（アプリが無い端末ではストアではなくこのページに戻る）。
- リモコンが受け付ける入力は次の 2 つだけ。それ以外の URL は無視する。
  - アプリ内の QR 読み取りで得た文字列が `https://devtools.hapbeat.com/remote/preset#` で始まる場合の、`#` より後。
  - `hapbeat-remote://preset` のリンクの、クエリ `d` の値。
- 受け取り側（リモコン）の規則:
  - デコードの前にトークンを検査する（`v1.` で始まる、937 文字以下、`=`・`+`・`/` などの許可外の文字を含まない）。base64url をデコードしたバイト列は、不正な UTF-8 を置き換えずに拒否する。そのうえで schema と重複キーを検査する。
  - `demo_id` は端末内の許可リスト（Hub に渡せる demo）で検証し、1 つでも外れたら全体を拒否して、外れた `demo_id` を表示する。
  - 取り込む前に、名前と demo の並び（options を含む）を確認画面で見せ、利用者の承認を得る。読み取っただけで Hub やセッションを起動しない（開始は確認画面か「QR の取り込み」枠での利用者の操作）。
  - 取り込んだ step は `options` と `retry` を含めて保存し、Hub に渡すときは検証済みの値から JSON を組み立て直す（受け取った文字列をそのまま使わない）。`name` は表示と保存にだけ使い、コマンドや JSON の組み立てに入れない。Hub へのコマンドに値を埋め込む実装（adb の `am start ... '<json>'` 等）は、pattern の検証に加えて、シェルの引用を正しくエスケープする。
  - 承認した取り込みは、リモコン内の「QR の取り込み」枠に保存する（アプリを閉じても残る。次の取り込みで入れ替わる。利用者が削除できる）。Hub のプリセット 1〜3 には書き込まない。
  - 開始するときは、プレイリストの先頭から、利用者（スタッフ）が選んだ本数（混み具合に合わせて 3・4・すべて など）までを 1 つの plan として渡す。枠には並びを全部残し、本数は開始のときに当てる。確認画面では、始める分と今回は入らない分を見分けられるように示す。

## デモごとの設定

端末（Hub）ごとに、各デモの option の値を 1 組ずつ持つ。どこから起動しても（プリセット、タイル、外部からの起動、ticket なしの直接起動）同じ調整で動かすため。

- Hub は、カタログの各 demo について、その descriptor の option ごとの値（デモごとの設定）を持ち、端末に保存する（再起動しても残る）。Hub の管理画面と Demo Switch の [Demo settings](demo-switch-control.md#demo-settings) で変更する。初期値は descriptor の `default`。descriptor が変わって保存した値が無効になったものは、`default` に戻して警告ログを出す。
- Hub が ticket を作るとき（プリセット、タイル、外部からの起動、`HUB_START` / `PRESET_START`）:
  - `scope` が `device` の option には、常にデモごとの設定の値を入れる。step が同じ option を持っていたら使わず、警告ログを出す。
  - `scope` が `session` の option には、step が持つ値を使い、持たなければ descriptor の `default` を使う（プリセットと plan の中身は step だけで決まり、編集画面に出る値のとおりに始まる）。step を持たない起動、つまりタイルと 1 本指定の外部起動（`demo_id`。`options` で指定しなかった option）だけは、デモごとの設定の値を使う。
- 古い Hub で保存したプリセットが `scope` が `device` の option を持っていたら、Hub は読み込むときに外して警告ログを出す（値は移さない。device の値はデモごとの設定だけが持つ）。
- プリセット（Hub の管理画面、`PRESET_SET`）、外部の plan、リモコンが取り込んだプリセットは、`scope` が `device` の option を持たない。Hub とリモコンは書き込み・取り込みのときに外し、確認画面で外したことを示す。
- `scope` が `device` の option を宣言した runtime は、ticket で受け取ったその値を端末内（アプリの保存領域）に保存し、ticket なしで起動されたとき（Quest のアプリ一覧、Demo Switch の `SWITCH`）は保存した値を使う（無ければ descriptor の `default`）。保存するのは device の option の値だけで、session mode は永続化しない（「受け取り」の 2）。

## Hub

- Hub は自身の `demo_id` を `demo_hub` とし、descriptor を持たない。
- ticket なしで起動された場合は待機 / plan 編集画面。`index == len(steps)` の ticket で起動された場合は終了画面（ヘッドセットを外す案内と、同じ plan での再開操作）を出す。
- Hub はプリセット 1〜3 を持つ。各プリセットは名前（空可）、トップ画面に出すか（`visible`）、steps を持ち、Hub の管理画面と、Demo Switch の [Hub presets](demo-switch-control.md#hub-presets)（リモコンからの読み書き・開始）で変更する。リモコンが取り込んだプリセット（上の QR / リンク）は Hub の枠に書き込まず、保存しない plan として始める。
- Hub 全体の設定（`haptics_ui`、`recenter_ui`、`hand_style`、`narration_volume`、`haptics_delivery`、スタッフ待機モード、トップに出すデモのタイル）は、Hub の管理画面と Demo Switch の [Hub settings](demo-switch-control.md#hub-settings) で、[デモごとの設定](#デモごとの設定) は管理画面と [Demo settings](demo-switch-control.md#demo-settings) で変更する。管理画面を閉じる・終了画面の操作（トップへ、最初から）は `CONTROL` の `hub_top` / `hub_replay` でもできる。Hub の管理画面でできることは、端末の宛先（adb で書く）を除いてすべてリモコンからもできる。
- plan の保存形式と編集 UI は Hub 実装に委ねる。

## ナレーションの音量

Unity と Unreal のデモで、ナレーションが同じ大きさに聞こえるようにする規則。管理者は Hub の `narration_volume` だけで全デモの音量を変えられる。

- 音声ファイル: 事前生成のナレーション（`hapbeat-demos/tools/tts`）は、1 行ごとに積分ラウドネス **-20 LUFS**（ITU-R BS.1770、true peak -1.5 dBTP 以下）に正規化してから各デモに入れる。既製の音声（Boxing の英語音声など）も同じ値に正規化する。
- 再生ゲイン: `narration_volume / 100 × エンジン補正係数`。エンジン補正係数は Unity と Unreal の共通部品（`com.hapbeat.demo-switch`、`HapbeatDemoSession`）が 1 つずつ持ち、同じ音声ファイルを同じ `narration_volume` で鳴らしたときに Quest の出力の大きさが揃う値にする（初期値は両方 1.0。実機の録音で測って直す）。各デモは自分で音量の定数を持たず、共通部品からゲインを得る。
- 既定の 50 は、-20 LUFS のファイルを約 -26 LUFS で鳴らす。これは 2026-10 時点の Unity デモの音量（約 -27 LUFS）に合わせた小さめの値。100 は約 -20 LUFS。
- ナレーション中に効果音を下げる（ducking）など、デモ内の音のバランスは各デモの責務のまま。

## 触覚の送り方

会場の Wi-Fi が不安定でも単発の触覚が届くよう、Hapbeat 本体に保存した Kit のクリップを PLAY コマンドで鳴らす（FIRE）か、従来どおり音声をストリームするかを、Hub 全体の設定 `haptics_delivery` で切り替える。

- 値: `stream`（既定。すべての触覚をストリーム）/ `fire`（本体に保存したクリップのうち、ループせず再生中に強さを変えない単発を PLAY で鳴らし、それ以外はストリームのまま）。どのクリップを PLAY にするかは各 runtime（SDK と demo が持つ FIRE 表）が決め、ticket は運ばない。
- Hub は管理画面と [Hub settings](demo-switch-control.md#hub-settings) で値を決め、端末に保存する（既定 `stream`）。
- Hub は ticket の最上位に `"haptics_delivery":"fire"` を、次のすべてを満たすときだけ書く: Hub の設定が `fire`、ticket の **すべての** step の descriptor に `haptics_delivery` のキーがある（値は問わない）、少なくとも 1 つの step の descriptor が `fire` を含む。それ以外は書かない。ticket は session のすべての step に渡り、この項目を知らない古い runtime（descriptor にキーが無い）は未知の最上位の項目を含む ticket を丸ごと拒否するため。キーの無い demo を 1 つでも含む plan は、全体がストリームになる（Hub は警告ログを出す）。
- `fire` の ticket を受け取った runtime のうち、descriptor が `fire` を含むものだけが fire を使う。`["stream"]` の runtime は値を検証して受け取り、ストリームのまま動く（保存もしない）。
- `fire` を宣言した runtime は ticket で受け取った値を端末内（アプリの保存領域）に保存し、ticket なしで起動されたとき（Quest のアプリ一覧、Demo Switch の `SWITCH`）も保存した値を使う（無ければ `stream`）。ticket に `haptics_delivery` が無いときは `stream` を保存する（Hub でストリームに戻すと、次の起動から戻る）。保存するのは送り方の値だけで、session mode は永続化しない（「受け取り」の 2）。
- 次の runtime の ticket には、受け取った値をそのまま引き継ぐ（`stream` は書かない）。
- `fire` の runtime でも、FIRE 表に無いクリップはストリームで鳴らす。本体に Kit が入っているかを runtime は確かめない（Kit を入れるのは operator）。
