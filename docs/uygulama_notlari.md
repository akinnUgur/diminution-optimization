# Uygulama notları

`formulasyon.md`'nin açık bıraktığı ya da uygulamada netleşen noktalar. Makalede yöntem/sınırlılıklar bölümüne girebilir.

## Veri

- **Korpus sayıları:** `results/data_stats.csv`. Essen: 8514 melodi, 1865'i 4/4 + Q=16 ızgarasına uygun (%80 anacrusis; gam dışı nota majörde %20.1, minörde %54.9, toplam %26.2). Bach: 315 uygun koral sopranosu (%71.7 anacrusis, %46.7 gam dışı nota).
- **Bölünmüş ölçüler:** Bach koralleri cümle sonlarında ölçüyü iki parçaya bölüyor (ör. 12 + 4 tick). Bunlar atılmıyor. Kural şu: 4/4 ızgarası ilk ölçünün (anacrusis) sonundan başlar, notasyondaki hiçbir ölçü bu ızgaranın bir ölçü çizgisini kesemez. Kesen parça "düzensiz" sayılıp atılır (Essen'de 45, Bach'ta 7 parça).
- **Bağlar (tie):** bağlı notalar tek nota sayılır (`stripTies`). Bigram tablosunda sahte bir "aynı perde tekrarı" geçişi oluşmaz.
- **Ton analizi:** music21 `analyze("key")`. Transpozisyon −6…+5 yarım ses arasında seçilir, böylece oktav kayması olmaz.
- **Test temaları** `data/processed/themes.json`'da en fazla 16 ölçü olarak saklanır (E3 ölçeklenme deneyi için). `load_themes()` varsayılan olarak ilk 8 ölçüye keser. Anacrusis atıldıktan sonra son ölçü eksik kalırsa son nota uzatılarak 16 tick'e tamamlanır (melodi susla bitiyorsa sus uzatılır).
- **Bölme** `random.Random(42)` ile yapılır. Uygun Essen adayları kimliğe göre sıralanıp içlerinden 40 tema seçilir; Bach için de aynı yolla 10 tema.

## Tablolar

- **Bigram normalizasyon aralığı:** eğitim setindeki en pes ile en tiz perde arasındaki bütün yarım sesler (`tables.json` içindeki `lo`…`hi`). Bu aralığın dışında kalan perdeler sayısı 0 olarak smoothing'e girer.
- **r(pos):** log r ve log(1 − r) sonlu kalsın diye [1e-6, 1 − 1e-6] aralığına kırpılır. Gerçek değerler: pos 0 → 0.99, pos 8 → 0.79, pos 12 → 0.80, on altılık konumları → 0.003–0.04.

## Model

- **İlk tick:** t = 0'da yalnızca ON durumlarına izin verilir (melodi bir notayla başlar). Spec'te tanımsızdı: t = 0'da HOLD anlamsız, REST ise "son çalan nota" belleğini serbest bırakıp ilk geçiş puanını keyfi yapardı. Tema t = 0'da çalıyorsa bu zaten L2'den gelir.
- **Bağımsız denetleyiciler** (`metrics.check_constraints`, `metrics.objective`) `model.Problem`'in derlenmiş dizilerini kullanmaz, kısıtları ve puanı spec'teki tanımlardan baştan hesaplar.

## ILP

- **SCIP ayarı:** varsayılan SCIP'te sürenin neredeyse hepsi presolve'daki *probing* adımına gidiyor (tek ölçülük bir örnekte 18 sn; optimum sonra kök düğümde bulunuyor). `solve_ilp(probing=False)` varsayılanı bu adımı kapatır (`propagating/probing/maxprerounds = 0`). Model ve optimum değişmez. Tam doğrulamada (40 tema × K ∈ {4, 8, 12, 16}, λ = 0) toplam ILP süresi 3478 sn'den 571 sn'ye indi, en kötü durum 350 sn'den 9 sn'ye. İki koşuda da 160/160 durumda DP = ILP. Ham sonuçlar: `results/verify_dp_ilp_lam0.csv` ve `results/verify_dp_ilp_lam0_probing.csv`. Bu süreler paralel çalışırken ölçüldü, makale süreleri için kullanılmamalı (E3 bunları ayrıca ölçecek).
- Bu bulgu E3 için de önemli: ILP süresinin "öngörülemezliğinin" bir kısmı model yapısından değil, çözücünün ön işlemesinden geliyor. E3'te iki ayar da raporlanabilir.

## Gözlemler (deneylere girdi)

- **E0 sonucu (`python -m experiments.e0_ablation`):** spec'teki "iskelet + uzatma" beklentisi tam tutmuyor, ama motivasyon geçerli. 40 temada, λ = 0:

  | | ölçü başına nota (ort. ± std) |
  |---|---|
  | yalnız iskelet | 1.84 ± 0.17 |
  | DP-yerel (G1 yok) | 2.97 ± 0.26 (min 2.1, maks 3.5) |
  | tema | 4.31 ± 1.05 |
  | sayaçlı DP (G1, K = 8) | 8 |

  - DP-yerel'in bütün notaları çeyrek konumlarında (pos 0, 4, 8, 12). Hiç sekizlik ya da on altılık nota yok, hiç sus yok.
  - İskelete eklenen notalar çoğunlukla pos 12'de (bütün notaların %28'i), az sayıda da pos 4'te (%6).
  - Nedeni ritim teriminin bir konumda nota başlatmaya verdiği kazanç, log r − log(1 − r): pos 12'de +1.36, pos 4'te +0.29. Sekizlik ve on altılık konumlarda kazanç negatif (pos 6 −0.69, pos 14 −0.52, on altılıklarda −3…−6). Yeni bir notanın geçiş maliyetini yalnız pos 12 rahatça karşılıyor.
  - Makaledeki cümle şöyle düzeltilebilir: "G1 olmadan optimum, iskeleti çeyrek notalarla doldurmanın ötesine geçmez; süsleme çıkmaz."
  - Sayaçlı DP K = 8'de notalar sekizlik konumlara eşit dağılıyor (her birine %12.5): λ = 0'da bu düz sekizlikler demek.
  - Ham sonuçlar: `results/e0_ablation.csv`, `e0_positions.csv`, `e0_summary.csv`. Şekiller: `figures/e0_density.png`, `figures/e0_example.png`.
- **E1 (`python -m experiments.e1_lambda`):** sayaçlı DP, K = 8, 40 tema × 9 λ. İki sürüm var:
  - **v1:** E'nin ilk tanımı, zayıf zamanda temada *çalan* perdeyle eşleşme. Sonuçlar `results/e1_v1/` ve `figures/e1_v1_*.png` altında; makalede ablasyon olarak kullanılacak. Eski tanım kodda `Config(match="sounding")` olarak duruyor; `python -m experiments.e1_lambda --match sounding` bu sonuçları yeniden üretir (arşivle birebir aynı, yalnız süre sütunu farklı). Bu tanımda da DP = ILP test ediliyor.
  - **v2 (güncel):** yalnızca temanın zayıf zamanda *başlayan* notaları sayılıyor (`formulasyon.md` 3.3). Sonuçlar `results/e1_lambda.csv`, `results/e1_summary.csv`, `figures/e1_tradeoff.png`, `figures/e1_metrics.png`.
  - İki sürümde de 360/360 çözüm bağımsız denetleyicilerden geçti.

  Ortalamalar (std'ler `results/e1_v1_vs_v2.csv`'de):

  | λ | Melody v1 | Melody v2 | birleşik v1 | birleşik v2 | tekrar v1 | tekrar v2 | müzikalite v1 | müzikalite v2 | eşleşme v1* | eşleşme v2* |
  |---|---|---|---|---|---|---|---|---|---|---|
  | −3 | 0.12 | 0.13 | 0.17 | 0.18 | 0.20 | 0.23 | −1.36 | −1.33 | 0.00 | 0.00 |
  | −1 | 0.12 | 0.12 | 0.17 | 0.18 | 0.20 | 0.23 | −1.36 | −1.33 | 0.00 | 0.00 |
  | −0.5 | 0.12 | 0.12 | 0.17 | 0.18 | 0.20 | 0.24 | −1.34 | −1.32 | 0.02 | 0.03 |
  | 0 | 0.12 | 0.12 | 0.18 | 0.18 | 0.26 | 0.26 | −1.31 | −1.31 | 0.40 | 0.32 |
  | 0.5 | 0.16 | 0.14 | 0.37 | 0.20 | 0.51 | 0.27 | −1.47 | −1.33 | 0.87 | 0.65 |
  | 1 | 0.21 | 0.14 | 0.60 | 0.23 | 0.55 | 0.27 | −1.56 | −1.36 | 0.96 | 0.82 |
  | 2 | 0.24 | 0.18 | 0.74 | 0.26 | 0.55 | 0.27 | −1.62 | −1.41 | 0.99 | 0.93 |
  | 3 | 0.24 | 0.19 | 0.75 | 0.29 | 0.55 | 0.26 | −1.64 | −1.44 | 0.99 | 0.97 |
  | (temalar) | | | | | 0.23 | 0.23 | −1.78 | −1.78 | | |

  Sütunlar:
  - **birleşik:** ardışık tekrar notaları iki melodide de birleştirildikten sonra hesaplanan Melody. Tanı amaçlı, spec'te yok.
  - **tekrar:** aynı perdeyi tekrar eden geçişlerin payı.
  - **\*eşleşme:** her sürüm kendi E tanımına göre hesaplıyor, bu yüzden v1 ile v2 sütunları doğrudan kıyaslanamaz. λ = −2 satırı λ = −3 ile birebir aynı.

  Bulgular:
  - **v1'deki sorun:** E, G1 (ölçüde 8 nota, temada ort. 4.3) ile birlikte temanın uzun notalarını aynı perdeyi yeniden basarak doldurmayı ödüllendiriyordu. λ ≥ 1'de geçişlerin %55'i tekrardı, müzikalite −1.64'e düştü. Birleşik Melody'nin yüksek çıkması (0.75), varyasyonun tekrarlar çıkarılınca temanın kopyası olmasından geliyordu.
  - **v2'de tekrar sorunu çözüldü:** tekrar oranı her λ'da 0.23–0.27, temalarınkine (0.23) yakın. λ > 0'da müzikalite kaybı da yarı yarıya azaldı (λ = 3: −1.44, v1'de −1.64). Eşleşme yine 1'e yaklaşıyor (λ = 3: 0.97): temanın notaları yerlerinde duyuluyor.
  - **Ama Melody v2'de daha düşük (λ = 3: 0.19).** Varyasyon temanın notalarını doğru yerde çalıyor, aralarına da süsleme notaları ekliyor. Melody ardışık 4 notalık pencerelere baktığı için araya giren her nota temanın örüntüsünü bozuyor. Yoğun bir diminution'da (ölçüde 8 nota, temada 4.3) tam melodi üzerindeki Melody yapısal olarak düşük kalıyor. Bu, metriğin bu görev için bir sınırlılığı; makalede tartışılmalı.
  - **λ < 0 tarafı iki sürümde de neredeyse düz:** λ = 0'da temanın örüntüleri zaten az görünüyor (Melody 0.12), cezalandırmanın azaltacağı bir şey kalmıyor. λ = −3 ile −2 sonuçları birebir aynı.
  - **Varyasyonlar temalardan "daha tipik":** her λ'da müzikalite temaların kendi değerinden (−1.78) yüksek. Optimizasyon tablodaki yüksek olasılıklı geçişleri seçiyor.
  - `--midi` ile örnek MIDI'ler `out/e1/` altına yazılır.
- DP çözümlerinde aynı perdenin tekrarı sık görülüyor (ör. Sol–Sol–Sol): Essen bigram tablosunda tekrar geçişinin olasılığı yüksek. Çıktılar mekanik duyulursa `w_R` ile birlikte bakılacak noktalardan biri.
