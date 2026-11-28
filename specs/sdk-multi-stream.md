# SDK multi-stream session model

## 1. Scope

本仕様は、Hapbeat SDK が WifiUdp の `STREAM_BEGIN / STREAM_DATA / STREAM_END` を用いて、1 アプリから複数の論理 source を複数の target へ同時送信するための共通契約を定める。wire format は `message-format.md` と `stream-session.md`（Stream Gen 2）に従う。

EspNowStreamSource / EspNowStreamReceiver / EspNowStreamRepeater は会場向け連続音声 transport であり、本仕様の SDK sender session には含めない。Python SDK を利用する TouchDesigner / VRChat integration は Python SDK の実装を共有し、独自の mixer や wire session を複製しない。

## 2. Terms

| 用語 | 定義 |
|---|---|
| logical source | clip、PCM buffer、live push、generator など、アプリが独立に開始・停止・調整する音声 source |
| Playback | 1 logical source の生存期間を表す handle。source ID、状態、gain、pan、loop、stop を所有する |
| device endpoint | PONG で確認した `(IPv4, UDP port, device address)` の組 |
| endpoint session | 1 device endpoint へ送る 1 本の wire stream。対応する全 logical source を混合した PCM を運ぶ |
| StreamHub | source、endpoint 解決、endpoint session、mixing、packet pacing を隠蔽する SDK 内の深い module |

## 3. Public capability

各言語の命名規則には従ってよいが、SDK は概念上、次の capability を 1 つの StreamHub から提供する。

```text
playStream(source, options) -> Playback

Playback:
  id
  status = Deferred | Active | Stopped
  deferredReason = NoResolvedEndpoint | UnknownClass | LeaseUnavailable | Superseded | None
  gain
  pan
  loop
  stop()  // idempotent
```

`deferredReason` の `UnknownClass`（照合済みの PONG がまだ無い）・`LeaseUnavailable`（lease が無い・失効した）・`Superseded`（別のアプリが後から再生した）は 1.x で追加する（`stream-session.md` Sender requirements 6）。0.x の SDK は `NoResolvedEndpoint` だけを持つ。

- 一致する endpoint ごとに理由が違うときは、`Superseded` > `LeaseUnavailable` > `UnknownClass` > `NoResolvedEndpoint` の順で 1 つを報告する。1 つでも再生中の endpoint があれば `Active` とする。
- Stream Gen 1 の endpoint の 300 ms guard を待つ間は Deferred にしない（§6.10 のとおり Active のまま扱ってよい）。

1.x の SDK は、endpoint ごとの状態も公開する（名前は各言語の規則に従う）:

```text
streamEndpoints() -> list of StreamEndpointInfo
StreamEndpointInfo:
  address           // PONG が報告した完全な device address
  ip
  streamClass = Gen1 | Gen2 | Unknown
  leaseState  = Valid | Unavailable | Superseded | None   // Gen2 のみ。他は None
onStreamEndpointChanged(StreamEndpointInfo)   // class・leaseState が変わったとき
```

既存の `playClip`、`streamPcm`、`openStream`、generator helper 等の利便 API は残してよい。ただし、それぞれが独自の単一 session を管理してはならず、同じ StreamHub に source を登録する薄い入口にする。

## 4. Endpoint resolution

1. target 文字列は `device-addressing.md` の規則で、PONG が報告した完全な device address に照合する。
2. target に一致した各 device endpoint に 1 endpoint session を割り当てる。`STREAM_BEGIN.target` には PONG が報告した完全な device address を入れる。
3. `STREAM_DATA` と `STREAM_END` は target を持たないため、同じ endpoint session の全 packet を対応 endpoint の exact unicast へ送る。
4. target に一致する既知 endpoint が 0 台なら Playback を `Deferred(NoResolvedEndpoint)` とする。stream packet を broadcast してはならない。
5. 新しい PONG または endpoint expiry の後、StreamHub は source と endpoint の対応を再評価する。Deferred source が初めて解決した場合、有限 source は先頭から開始する。
6. device address または宛先 route の変更だけで STREAM_END / STREAM_BEGIN を交差経路へ送ってはならない。`message-format.md` の順序制約に従う。

### 4.1 Address Override の即時反映

Playback の Address Override（target）を変更した場合、StreamHub は次の tick を待たずに
新しい effective target で active source を再解決し、endpoint session の所属を Reconcile
しなければならない。再生を stop / play し直すことは要求しない。

1. 旧 effective target にだけ一致していた endpoint から source を直ちに除外し、Reconcile
   完了後の STREAM_DATA を直ちに停止する。最後の source の END は §6 の endpoint lifecycle と
   実装の linger 方針に従って exact unicast で送る（Address Override 自体は即時 END を要求しない）。
2. 新 effective target に一致する既知 endpoint には直ちに source を追加し、必要ならその
   endpoint だけへ BEGIN を送って送信を開始する。新 endpoint の cursor は既存の late-join 規約に
   従い、有限 source は frame 0 から開始する。
3. 新 effective target に一致する既知 endpoint が 0 台なら、source は
   `Deferred(NoResolvedEndpoint)` となり、SDK は直ちに discovery PING を送る。STREAM packet
   を broadcast してはならない。対応する PONG を受信したら、その endpoint を自動参加させる。
4. override による endpoint membership の変更は route-only update ではない。旧 endpoint の
   END と新 endpoint の BEGIN が必要になる場合でも、それぞれの endpoint への exact unicast
   に限定する。この別 endpoint session の終了・開始は、同一 endpoint session の packet を
   宛先集合をまたいで送る禁止事項には該当しない。caller が `playStream` を再発行したり Playback
   handle を置換したりする必要はない。この禁止は新 endpoint の frame 0 late-join を妨げない。

## 5. Mixing and wire profile

1. 同じ device endpoint に一致する logical source は、送信側で 1 endpoint session に混合する。異なる endpoint の source は別 session に分離する。
2. 標準出力は **16,000 Hz / stereo / PCM16 little-endian** とする。入力 source は StreamHub 内でこの形式へ正規化する。
3. source ごとに gain と linear-balance pan を適用してから加算する。和は §5.8 の limiter を通し、最後に 1 回だけ PCM16 範囲へ飽和させる。
4. pan は `-1.0` で left のみ、`0.0` で中央、`+1.0` で right のみとし、係数は次を用いる。

```text
leftGain  = gain * (pan <= 0 ? 1 : 1 - pan)
rightGain = gain * (pan >= 0 ? 1 : 1 + pan)
```

5. endpoint session の `STREAM_BEGIN` は `sample_rate=16000`、`channels=2`、`format=PCM16`、`total_samples=0`、`gain=1.0` とする。source gain / pan は PCM に適用済みとする。source gain は、その source の `clamp(clip_gain × app_gain, 0, 1)`（[`kit-format.md`](kit-format.md)「強さの式（正本）」。Kit の無い source の `clip_gain` は 1）。
6. 1 logical source が複数 endpoint に一致する場合、各 endpoint session がその source の独立 cursor を持つ。endpoint 間の packet 到達同期は保証しない。
7. **パラメータ変更の平滑化**: Playback の gain / pan を再生中に変えた場合、mixer は各 source の
   channel gain（§5.4 の leftGain / rightGain）を、直前の mix block の値から新しい値まで、その
   block 内でサンプルごとに線形補間する。block 境界での階段状の変化（zipper）を作ってはならない。
   新しく加わった source の最初の block は補間せず、指定値から始める（onset は source の PCM が持つ）。
8. **limiter**: limiter 係数が 1.0（非作動・release 完了後）で、和の絶対値のピークが 32768 以下
   （PCM16 の -32768 を含む値域。full scale の clip 1 本だけでは作動しない）の block は値を一切変えない
   （soft knee も掛けない。limiter を通しても bit 単位で同一。+32768 は §5.3 の飽和で 32767 になる）。
   ピークが 32768 を超える場合は gain reduction を掛ける。release 途中（係数 < 1.0）の
   block は、ピークが full scale 以下でも残りの係数と soft knee を適用する。
   - 目標: その block のピークを `0.9 × full scale` に収める係数 `0.9 × FS / peak`。
   - attack: 係数を下げる変化は、その block 内でサンプルごとに線形に適用する。
   - release: 係数を上げる変化は 1 block あたり最大 `+0.05` とし、1.0 まで戻す。
   - soft knee: 係数を掛けた後の値が `0.95 × FS` を超える部分は
     `0.95·FS + 0.05·FS · tanh((|v| − 0.95·FS) / (0.05·FS))` で丸める。
   - 最後に §5.3 の飽和を 1 回だけ行う。hard clamp だけで過大な和を処理してはならない。
9. **入力 resample**: 16,000 Hz 以外の入力は、少なくとも線形補間で変換する（最近傍は不可）。
10. mix block の長さ（例: 10 ms / 256 frame）と send-ahead は実装依存とするが、§5.7 / §5.8 はどの block 長でも満たす。
11. **再生速度（playback rate）**: 有限・loop の source は、source ごとの再生速度 `rate`（0.25〜4.0、既定 1.0。範囲の外は収める）を持つ。mixer は、§5.2 の形式へ正規化した source の PCM を、読み位置（小数を含む frame）を出力 1 frame あたり `rate` ずつ進めながら、隣り合う 2 frame の線形補間で読む（最近傍は不可）。周波数と長さが一緒に変わる（`rate` 2 = 周波数 2 倍・長さ半分）。gain と pan（§5.3）は、読んだ後の値に掛ける。
    - `rate` が 1.0 の間、読み位置の進み方は再生速度の機能が無い実装と同じで、出力は bit 単位で同じになる。例外は、読み位置に端数がある loop の source（16 kHz 以外の入力を読みながら変換する実装、開始を sample より細かく置く実装）の末尾の frame で、下の折り返しの補間で値が変わってよい。
    - 再生中の変更は、次の mix block の先頭から効く。読み位置は引き継ぎ、飛ばさない。block の中での `rate` の補間は求めない。
    - loop の source は、読み位置が末尾を越えたら source の長さで折り返し、末尾の frame と先頭の frame の間も補間する。有限 source は、読み位置が末尾に達した時点で完了とし、最後の frame の先は補間しない（最後の frame の値を使う）。
    - §5.6 の endpoint ごとの cursor、§6.10 の完了、§6.14 の差し替えで戻す位置は、この読み位置で数える。差し替えでは、送った block ごとに進めた量だけ戻す（block 数 × block 長ではない）。
    - live push source には適用しない。
    - PLAY コマンド（`message-format.md` §0x01）で鳴らす Kit の clip には適用しない（stream の source だけ）。

## 6. Lifecycle

1. endpoint session は最初の source が active になった時に始める（新しい世代の BEGIN）。1.x では、同じ BEGIN を `stream-session.md` の Sender requirements 2 のとおり再送する（同じ tuple の再送であり、新しい session ではない）。
2. source の追加・削除・gain / pan 変更だけでは新しい session を始めず、END も送らない。例外は §6.14 の差し替え（Stream Gen 2 の endpoint だけ）。
3. endpoint session の最後の source が停止または完了した時に END を 1 回送る。
4. 1 source の stop は同じ endpoint session の sibling source を停止してはならない。
5. Playback の stop は複数回呼んでも結果が変わらない。
6. live push source が Deferred の間、SDK は入力を無制限に保持してはならない。SDK は未解決中の write を drop するか、bounded buffer / backpressure を提供し、その方針を API 文書へ明記する。
7. 最後の source を外した endpoint session は、実装が既に持つ linger を適用してから END を送ってよい。
   linger 中も外れた source の DATA を送ってはならない。
8. `stream-session.md` の device-issued lease と generation を全 stream に付ける（Stream Gen 2）。END 後の 300 ms cooldown は持たず、次の世代を即開始できる。linger と cooldown を混同しない。
9. Stream Gen 2 に対応しない（0.4.x 以前の）ファームの機器には、`stream-session.md` の Legacy receiver fallback に従い、その機器だけ Stream Gen 1 と 300 ms の END→BEGIN guard で送る。SDK だけの更新で旧いファームの機器を無音にしない。
10. **有限 source の完了**: 有限 source は、一致する全 endpoint で最後まで再生した時点で完了する。
    legacy endpoint の END→BEGIN guard を待っている endpoint は「未再生（保留）」として数え、guard 明けに
    frame 0 から再生してから完了とする。保留中の endpoint が消えた（expiry）・target に一致しなくなった
    場合は保留から外し、その時点で完了を再評価する（再評価をその endpoint の次回 pump に依存させない）。
    保留の間、他 endpoint で再生済みでも Playback は Active のまま扱ってよい。
11. legacy guard は endpoint（IPv4, UDP port, device address の組）単位で掛ける。同じ address を持つ
    別の機器へ波及させない。
12. session を開いている間は、無音を含めて DATA を送り続ける。live source に新しい入力が無い間は、
    その source を無音として混合する（DATA を止めない。`stream-session.md` の Inactivity timeout）。
13. **[1.x] STOP_ALL による停止**: ある endpoint の session が STOP_ALL で終わったこと（ERROR
    `STREAM_STOPPED`、`message-format.md` §0xFF）を受けたら、その時点でその endpoint に一致していた
    source を、その endpoint から外す。外した source は、同じ Playback のうちはその endpoint に
    再参加しない（新しい世代の BEGIN を自動で送らない）。他の endpoint での再生は続ける。その
    endpoint で Playback が残らなければ、その Playback の状態は §6.10 の完了の判定に従う（外した endpoint は「再生済み」として数える）。loop・live の source が全 endpoint から外れた場合は `Stopped` にする。新しい
    `playStream` で作った Playback は、その endpoint にも通常どおり参加する。
14. **[1.x] 差し替え（re-splice）**: SDK は send-ahead の分だけ先にブロックを送っている。新しい source の
    開始がすでに送ったブロックの中に入る場合、何もしなければその source は次の未送信のブロックから
    混ざり、send-ahead の分だけ遅れて鳴る（他の source の有無で遅れが変わる）。これを避けるため、
    Stream Gen 2 の endpoint では次のとおり session を差し替える（Unity SDK の実装、DEC-093）。
    - 条件: endpoint が Stream Gen 2 で、session の BEGIN と DATA を送り済みで、新しい source の開始より後の
      送り済みの音が機体に 40 ms 以上たまっている見込みのとき（受信機の BEGIN の flush の閾値 32 ms
      （`message-format.md` §0x30）に、通信中の packet の余裕を足した値）。条件を満たさないときは、
      source は次の未送信のブロックから混ざる。
    - 手順: 新しい source の開始を含むブロックまで、他の source の cursor を戻す（loop の source は周期で
      巻き戻す。そのブロックより後に始まる source は開始前の位置にする）。新しい source は先頭から入れる。
      今の世代の END を送り、同じ lease で新しい世代の BEGIN を送り、作り直したブロックをすぐに送る。
      受信機は、32 ms を超えてたまった音をその BEGIN で捨てるので、作り直した混合に置き換わる。
    - 送り直す範囲の中で終わった one-shot は、送り直さない（その最後の数 ms は鳴らない）。
    - Stream Gen 1 の endpoint では行わない（300 ms の guard があるため）。
    - これは §6.2 の例外であり、新しい世代は同じ lease の中で上げる。
15. **[1.x] 触覚出力が 1 系統の endpoint**: CAPS の `haptic_channels` が 1 の endpoint（モーターが 1 個の
    機体）では、source の pan を適用せずに混合する（左右に同じ値を入れる）。受信機は stereo の stream を
    (L+R)/2 で mono にして鳴らすので（`message-format.md` §0x31）、pan で片側に寄せた音が弱く・無音に
    ならない。能力申告の無い機体（0.x）は `haptic_channels` が分からないので、今どおり pan を適用する。

## 7. Conformance cases

各 SDK の memory / fake transport test は最低限、次を確認する。

1. 異なる 2 endpoint の source が別 endpoint session へ送られ、全 STREAM packet が exact unicast である。
2. 同じ endpoint の 2 source が 1 session で混合され、session（BEGIN の tuple）は 1 つだけである（同じ BEGIN の再送は数えない）。
3. source ごとの gain / pan / stop が sibling source に影響しない。
4. endpoint 未解決時は packet を送らず Deferred となり、PONG 後に source 先頭から Active になる。
5. 最後の source 停止時だけ END が 1 回送られる。
6. broadcast の STREAM packet が存在しない。Stream Gen 2 の機器では、旧い世代の END / BEGIN / DATA を遅延・並替えしても、新しい世代の再生を停止・再初期化・汚染しない。終了直後の新しい世代に 300 ms の待ちが入らない。Stream Gen 1 の機器には Stream Gen 1 で送り、300 ms guard はその機器だけに掛かる。
7. Active source の Address Override は即時に endpoint membership を Reconcile し、旧 endpoint
   への DATA を停止する。最後の source の END は linger 方針に従い、既知の新 endpoint は frame 0
   で即参加する。caller が Playback を再発行せず、未知の新 target は即時 PING と PONG 後の自動参加
   になる。

8. 再生中に gain / pan を変えても、出力 PCM の隣接サンプル間の差が、変更前後それぞれの定常出力で
   生じる最大差を大きく超えない（block 境界に段差がない）。
9. limiter 非作動中の full scale 以下の和は limiter 前後で同一（0.95·FS〜FS の和も無加工）。full gain の正弦波 source を 4 本重ねても、出力が
   attack の最初の 2 block を除き ±32767 に張り付くサンプルは生じず（soft knee により < FS）、ピークは
   0.85〜0.95·FS に収まり、block 境界に段差がない。attack 中の block は係数が 1.0 から線形に下がるため、
   block 前半で knee の上限に達してよい。

10. live source に入力が無い間も、開いている session の DATA（無音）が途切れない（§6.12）。
11. **[1.x]** 送り済みのブロックの中に始まる source を足すと、条件（§6.14）を満たす Stream Gen 2 の endpoint では
    END と新しい世代の BEGIN の後に作り直したブロックが続き、新しい source は先頭から入る。条件を満たさない
    場合と Stream Gen 1 の endpoint では、session は変わらず次の未送信のブロックから混ざる。
12. **[1.x]** `haptic_channels` が 1 の endpoint では、pan を付けた source でも左右の PCM が同じになる（§6.15）。
13. **[1.x]** `rate` 1.0 の出力は、再生速度を設定しない場合と bit 単位で同じ。`rate` 2.0 の 100 Hz の正弦波 source は 200 Hz・半分の長さで、0.5 では 50 Hz・2 倍の長さで出る。loop の source で再生中に `rate` を変えても、block 境界で読み位置が連続する（隣り合うサンプルの差が、変更の前後それぞれの定常の最大差を大きく超えない）。

共通 fixture は `../fixtures/sdk-multi-stream-routing.json` を用いる。

## 8. SDK applicability

| SDK / integration | 適用方法 |
|---|---|
| Unity | StreamHub 相当の endpoint mixer と Playback handle を SDK 内に持つ |
| Unreal | subsystem / runner から endpoint session map を所有する StreamHub 相当へ委譲する |
| Python | 共通 StreamHub を実装し、clip / live / integration から共有する |
| JavaScript | 共通 StreamHub を実装し、Node / React Native / Browser transport で同じ endpoint semantics を使う |
| Arduino | 固定容量 source / endpoint pool と cooperative tick で同じ状態遷移を実装する |
| Godot | engine node に StreamHub 相当を持ち、Playback object を返す |
| TouchDesigner / VRChat | Python SDK の StreamHub と Playback を利用する。独自実装は持たない |
| EspNowStream receiver library | 対象外。EspNowStream transport 契約に従う |
