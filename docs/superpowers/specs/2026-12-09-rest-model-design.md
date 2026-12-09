# Sus modeli (E7) - kısa tasarım

Tarih: 2026-12-09 · Durum: onay bekliyor

## Neden

Ritim terimi R yalnızca "bu kutuda nota başlıyor mu?" sorusunu soruyor: ON için
log r(k), HOLD ve REST için aynı log(1 − r(k)). Perde terimi M de HOLD ve REST'e 0
veriyor. Bu yüzden model uzatmak ile susmak arasında hiç ayrım yapamıyor:

- Counter DP hiç susmuyor (%0). Bu müzikal bir karar değil: beraberlikte `argmax`
  listede önce gelen HOLD'u seçiyor.
- Örnekleme her τ'da yaklaşık %25 susuyor (E6), çünkü beraberlik yazı tura demek.
- Temalar ise %5.5 susuyor.

Korpus taraması (1.825 eğitim şarkısı, 4/4) susların rastgele dağılmadığını
gösteriyor. Ölçünün ilk yarısında sus oranı %1–2, 3. vuruşta (kutu 8–11) %14–16.
4 ölçülük grubun 1. ölçüsünde %2.2, 4. ölçüsünde %10.8. Şarkının son ölçüsünde %22.
Bu taramada ölçü sırası ön çekimden bağımsız sayılmadı. Sayım, uygulamada aşağıdaki
hizalamayla yeniden yapılacak.

## Hedef

Korpustan sayılmış bir sus olasılığı ekleyerek HOLD/REST beraberliğini bozmak.
Bu bir **yan deney (ablation)** olacak. Ana modele ve makaledeki mevcut sayılara
dokunulmayacak. Sonuç iyi çıkarsa ana modele taşımak ayrı bir karar.

**Başarı ölçütü:** τ = 1 örneklerinde sus oranı %25'ten temalardaki düzeye
(yaklaşık %5–6) iner ve susların yeri temalara benzer (3. vuruş, cümle sonu).
Diğer kalite ölçüleri kötüleşmez.

**Hedef dışı:**
- Varsayılan modeli değiştirmek.
- E1–E6'yı yeniden koşmak.
- Dinleme sayfasını değiştirmek.
- Temanın kendi suslarına göre ödül vermek (yaklaşım C).
- Cümle sınırlarını korpustaki işaretlerden okumak.

**Kesinlikle olmaması gerekenler:**
- `rest="none"` ile herhangi bir puanın ya da sonucun değişmesi.
- DP = ILP eşitliğinin bozulması.
- Kesin örneklemenin kesinliğini kaybetmesi.

## Yaklaşımlar

| | Ne sayılır | Artı | Eksi |
|---|---|---|---|
| A | q(k): kutu k'da nota başlamadıysa sus olasılığı (16 sayı) | En basiti, r(k)'nin kardeşi | Cümle sonlarını bilmez |
| **B (seçildi)** | q(k, b mod 4): b ölçü sırası, ilk tam ölçü = 0 (64 sayı) | Ölçü içi ve cümle içi etkiyi birlikte yakalar | "Cümle = 4 ölçü, 1. ölçüde başlar" varsayımı yaklaşık |
| C | Temanın sustuğu yerde susmayı ödüllendir | Temaya özel, varsayımsız | λ = 0'da beraberliği bozmaz, E ile karışır |

Kullanıcı B'yi seçti. **Benim kararım:** A, aynı koddan bir ayarla (`rest="measure"`)
açılabilecek. Böylece deney üç satırı karşılaştırır: sus modeli yok / A / B. Bu da
cümle yapısının ayrı katkısını gösterir.

## Tasarım

**Puan.** Bir kutu ON değilse ritim puanı ikiye ayrılır:

    ON    : log r(k)
    HOLD  : log(1 − r(k)) + log(1 − q)
    REST  : log(1 − r(k)) + log q

Burada q = q(k) (A) ya da q(k, b mod 4) (B). Bu bir zincir kuralı:
P(REST) = P(ON değil) · P(sus | ON değil). `rest="none"` iken ek terim yoktur.

**Sayım** (`src/tables.py`, `count_tables`). Mevcut ritim verisinde (aligned notalar,
pad_left, end) bir kutu üç durumdan birindedir:
- nota başlıyorsa ON,
- bir nota sürüyorsa HOLD,
- hiçbir nota çalmıyorsa REST.

Ölçü sırası ilk tam ölçüden sayılır: `first_full = 1 if pad_left > 0 else 0`,
`b = t // Q − first_full`. Ön çekim ölçüsü böylece b = −1, yani mod 4'te 3 olur
(önceki cümlenin sonu). Bu hizalama temalarla aynı, çünkü `theme_from_parsed` ön
çekimi atıp ilk tam ölçüyü 0 yapıyor.

Yeni sayaçlar (4 × 16): `rest_ticks` ve `off_ticks` (ON olmayan kutular). A için
satırlar toplanır. q, r gibi `RHYTHM_EPS` ile kırpılır. `tables.json`'a iki yeni
alan eklenir. Eski alanlar birebir aynı kalmalı: yeniden üretimden sonra eski
alanların farkı sıfır olmalı.

**Model** (`src/model.py`). `Config.rest: str = "none"` (`"none" | "measure" | "phrase"`).
`_build_nodes`, HOLD ve REST satırlarına ek terimi koyar. DP, ILP ve örnekleyici
`node_score`'u kullandığı için başka çözücü kodu değişmez. `metrics.objective` aynı
terimi R'ye ekler, yoksa J kontrolleri tutmaz.

**Deney** (`experiments/e7_rests.py`). Ayarlar:
- K = 8, λ = 0, ana tema seti (40 tema).
- Üç satır: `rest ∈ {none, measure, phrase}`.
- Her satırda counter DP optimumu ve kesin örnekleme (τ = 1, 100 örnek).
- Referans olarak temaların kendi değerleri.

Ölçüler:
- sus oranı: toplam, 3. vuruşta (kutu 8–11), cümle sonu ölçülerinde (b mod 4 = 3),
  diğer yerlerde;
- E6'daki çeşitlilik ölçüleri;
- Melody(varyasyon, tema) ve musicality.

Çıktılar: `results/e7_rests.csv`, `results/e7_table.md`, `figures/e7_rests.png`.
Kontrol: `none` satırı E6'nın τ = 1 sus oranını (0.2507) birebir vermeli.

**Testler.**
- `rest="none"` ile `node_score` eskisiyle aynı.
- `rest="phrase"` ile küçük temalarda DP = ILP.
- `rest="phrase"` ile kesin örnekleyicinin dağılımı, küçük bir örnekte tam
  sayımla uyuşuyor (mevcut kesinlik testinin aynısı).
- q değerleri (0, 1) aralığında.

## Kurucuya kalanlar

Şekil düzeni, tablo biçimi ve test fikstürleri. Makaleye ne yazılacağı sonuçlar
görüldükten sonra ayrıca konuşulacak.
