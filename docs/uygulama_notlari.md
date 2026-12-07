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
  - **Çeşitlilik (v2, `metrics.variety`; tema değerleri özet dosyasındaki "theme" satırında):** λ çeşitlilik sorununu çözmüyor. λ = 0'da DP melodisinde tek bir nota süresi var (temalarda 3.75), ölçü başına farklı ritim kalıbı 0.14 (temalarda 0.60; 8 ölçüde 1/8 = 0.125 her ölçüde aynı ritim demek), büyük sıçrama payı 0.01 (temalarda 0.10), ortalama aralık 1.47 yarım ses (temalarda 2.05). λ = 3'te bile 1.43 süre, 0.18 ritim kalıbı, 0.03 sıçrama. `figures/e1_metrics.png`'nin alt sırası bu ölçüleri gösteriyor.
    - Sebep: ritim puanı her tick'i ayrı değerlendiriyor, K = 8'de en yüksek puanlı 8 konum her ölçüde aynı (sekizlikler). Bigram'ın en olası yolu da adım adım, sıçramasız. Optimizasyon doğru çalışıyor; "en yüksek puan" müzikal olarak tekdüze. E6 bunu kesin örneklemeyle ele alıyor.
- **E2 (`python -m experiments.e2_methods`):** 40 tema × K ∈ {4, 8, 12, 16} × λ ∈ {0, −1} = 320 durum, G1, güncel E (nota başlangıcı tanımı; her satırda `match = onset` yazıyor ve kod bunu doğruluyor). Yöntemler: DP, ILP, greedy, uniform rastgele, yerel normalizasyonlu örnekleme (yaklaşık; eski adıyla "Markov örnekleme") ve kesin örnekleme (τ = 1); örnekleyicilerde 100 örneğin en iyisi ve ortalaması.
  - **Doğruluk:** bütün çıktılar bağımsız denetleyicilerden geçti, her örnekleyicinin 100 örneğinin hepsi dahil. 320/320 durumda DP = ILP.
  - **Süre ölçümü:** her durum tek başına, başka iş çalışmazken ölçüldü (koşu 55 dk). Duvar saati süresi 5 tekrarın medyanı, CPU süresi (`time.process_time`) 5 tekrarın ortalaması (Windows'ta CPU saati ~15.6 ms adımlı). İşlem Windows güç kısıtlamasından çıkarıldı ve uyku engellendi (`src/timing.py`). Yük denetimi: greedy'nin kendi medyanının 2 katını aşan **0 durum** (bu yüzden yeniden ölçüm gerekmedi). En yavaş durumlar da normal: DP en fazla 0.14 sn, greedy 0.06 sn.
  - **Önceki koşulardaki süre anomalisi** (son blokta bütün yöntemlerin, CPU süresi dahil, 5–14 kat yavaşlaması) güç kısıtlaması kapatılınca kayboldu. Bu, Windows'un uzun süren arka plan işlemini hibrit işlemcide (i5-13420H, 4 P + 4 E çekirdek) yavaş çekirdeğe ya da düşük frekansa alması açıklamasını destekliyor; problem zorluğu ya da başka işlerin yükü değildi. E3 de aynı ayarla ölçülüyor.
  - **Dosyalar:** tablo `results/e2_table.md`'de; ham sonuçlar `results/e2_methods.csv` ve `e2_summary.csv`'de.

  Optimallik farkı, λ = 0 (ortalama; λ = −1 hemen hemen aynı). Göreli fark = (J_DP − J) / |J_DP|; mutlak fark = (J_DP − J) / ölçü sayısı, ölçü başına log-olasılık birimiyle:

  | | K = 4 | K = 8 | K = 12 | K = 16 |
  |---|---|---|---|---|
  | Greedy | %61.0 / 4.8 | %68.3 / 11.9 | %38.3 / 13.9 | %3.6 / 2.3 |
  | Kesin örnekleme τ = 1, 100'ün en iyisi | %9.6 / 0.8 | %16.1 / 2.8 | %13.0 / 4.7 | %7.6 / 4.9 |
  | Kesin örnekleme τ = 1, ortalama | %27.9 / 2.2 | %27.7 / 4.8 | %19.8 / 7.2 | %10.8 / 6.9 |
  | Yerel norm. (yaklaşık), 100'ün en iyisi | %31.5 / 2.5 | %57.3 / 10.0 | %31.9 / 11.6 | %9.5 / 6.1 |
  | Yerel norm. (yaklaşık), ortalama | %60.7 / 4.8 | %74.5 / 13.0 | %42.2 / 15.3 | %13.8 / 8.8 |
  | Uniform, 100'ün en iyisi | %154.7 / 12.2 | %141.0 / 24.6 | %77.1 / 28.0 | %38.0 / 24.3 |
  | Uniform, ortalama | %193.8 / 15.2 | %169.7 / 29.6 | %95.3 / 34.6 | %48.1 / 30.7 |

  Çeşitlilik ve Melody, K = 8, λ = 0 (ortalama; örnekleyicilerde 100 örneğin ortalaması):

  | | Melody | süre çeşidi | ritim kalıbı / ölçü | sıçrama > 4 | ort. aralık | tekrar |
  |---|---|---|---|---|---|---|
  | DP | 0.12 | 1.00 | 0.14 | 0.01 | 1.47 | 0.26 |
  | Greedy | 0.06 | 3.23 | 0.16 | 0.06 | 0.93 | 0.69 |
  | Kesin örnekleme τ = 1 | 0.07 | 3.41 | 0.71 | 0.08 | 1.94 | 0.23 |
  | Yerel norm. (yaklaşık) | 0.05 | 3.86 | 0.62 | 0.14 | 2.29 | 0.22 |
  | Uniform | 0.01 | 3.62 | 0.81 | 0.39 | 3.72 | 0.12 |
  | **Temalar** | 1.00 | 3.75 | 0.60 | 0.10 | 2.05 | 0.23 |

  Bulgular:
  - **DP ILP'den yaklaşık 12 kat hızlı** (duvar saati ve CPU süresi oranının medyanı 12.4 ve 12.3). Tipik süre DP'de 0.09 sn, ILP'de 1.1–1.3 sn.
  - **Göreli fark K'ya göre yanıltıcı:** K = 4'te J_DP küçük olduğu için yüzde büyük görünüyor. Mutlak fark ölçü başına log-olasılık birimiyle daha doğru kıyas veriyor. Örneğin greedy K = 8'de ölçü başına 11.9 birim kaybediyor: optimuma göre ölçü başına yaklaşık e^11.9 kat daha düşük olasılık.
  - **Kesin örnekleme bütün yaklaşık yöntemleri geçiyor.** 100 kesin örneğin en iyisi 320/320 durumda yerel normalizasyonlu örneklemenin en iyisinden, 241/320 durumda greedy'den yüksek puanlı; kesin örneklerin *ortalaması* bile 223/320 durumda yerel normalizasyonun *en iyisini* geçiyor. Optimumu hiçbir örnekleyici bulmuyor (bulmaları da beklenmez: τ = 1 optimumu değil dağılımı hedefliyor); greedy 320'nin 1'inde buldu.
  - **Puan ile çeşitlilik ters yönde.** DP en yüksek puanlı ama en tekdüze (tek süre, her ölçüde aynı ritim). Kesin örnekleme τ = 1 çeşitlilikte temalara en yakın yöntem; yerel normalizasyon sıçramaları ve aralıkları abartıyor, uniform çok abartıyor. Greedy'nin %69 tekrarı aynı notayı basmaya takılmasından. E6 bu dengeyi τ ile tarıyor.
  - **Yerel normalizasyonun en iyisi greedy'yi 232/320 durumda geçiyor.** İstisnası K = 16: orada greedy daha iyi (ölçü başına 2.3'e 6.1); her tick'te nota zorunlu olduğundan seçim yalnızca perdede kalıyor.
  - **Süre:** greedy 0.04 sn, 100 kesin örnek (ileri geçiş dahil) 0.2 sn, 100 yerel normalizasyonlu örnek 0.3 sn, DP 0.09 sn. Kesin örnekleme yerel normalizasyondan hızlı: ileri geçiş bir kez yapılıyor, örnek başına geri yürüyüş ucuz; yerel normalizasyon her adımda ulaşılabilirlik denetimi yapıyor.
  - **DP süresi K'dan bağımsız görünüyor, ama durum sayısı bağımsız değil.** Sayaç c1 = 0…K, yani K+1 değer alıyor (sabit 17 değil). Ortalama genişletilmiş durum sayısı |S|·(K+1): K = 4'te 176, 16'da 599 (|S| ortalaması 35).
    - Süreyi durum sayısı değil Python döngüsü belirliyor. DP her tick ve her hedef durum için birkaç küçük numpy işlemi çağırıyor; bir çözüm yaklaşık 214 bin fonksiyon çağrısı.
    - Diziler en fazla birkaç yüz elemanlı, bu boyutta çağrı başına sabit maliyet baskın.
    - Kontrol: G2 ve G3 açılınca durum sayısı 9 kat artıyor (612 → 5508), süre yalnızca 1.8 kat (95 → 173 ms).
    - Asimptotik karmaşıklık O(T·|S|²·(K+1)) yine geçerli; bu boyutta görünmüyor. E3 daha büyük durum uzaylarına bakıyor.
  - **ILP değişken sayısı K'dan bağımsız** (ortalama 37 607; temaya göre 9 275–64 045). G1 yalnızca her ölçü için bir eşitlik kısıtı ekliyor, değişken eklemiyor.
- **E3 (`python -m experiments.e3_scaling`):** ölçeklenme. K = 8, λ = 0, en az 16 ölçülü ilk 10 tema. İki tarama:
  - uzunluk: 2 / 4 / 8 / 16 ölçü, pad 2;
  - perde aralığı: pad 2 / 4 / 6, 8 ölçü.

  Her birinde dört kısıt kümesi: G1; G1+G2; G1+G2+G3; "sıkı" (büyük sıçrama eşiği 2 yarım ses, ölçüde en fazla 1 büyük sıçrama, en fazla 1 sus). Toplam 480 çözüm (240 DP + 240 ILP).

  - **Doğruluk:** 480/480 çözüm denetleyicilerden geçti. Her durumda DP = ILP, bütün ILP'ler optimal, 300 sn zaman sınırına takılan yok (en uzun ILP 6.7 sn).
  - **Süre ölçümü:** E2 ile aynı protokol. Durumlar sırayla, başka iş yokken ölçüldü; işlem güç kısıtlamasından çıkarıldı. Duvar saati 5 tekrarın medyanı; 10 sn'yi aşan ILP'ler tekrarlanmadı (hiçbiri aşmadı). Koşu 38 dk sürdü.
  - **Dosyalar:** tablo `results/e3_table.md`, grafik `figures/e3_scaling.png`, ham sonuçlar `results/e3_scaling.csv` ve `e3_summary.csv`.

  Uzunluk taraması, G1 (10 temanın medyanı):

  | ölçü | DP sn | ILP sn | ILP / DP | ILP model kurma sn | genişletilmiş durum | ILP değişkeni |
  |---|---|---|---|---|---|---|
  | 2 | 0.018 | 0.152 | 8.7 | 0.031 | 232 | 6 338 |
  | 4 | 0.041 | 0.385 | 9.4 | 0.072 | 284 | 14 684 |
  | 8 | 0.090 | 1.267 | 14.1 | 0.189 | 313 | 40 531 |
  | 16 | 0.202 | 4.169 | 20.6 | 0.495 | 359 | 106 564 |

  Bulgular:
  - **DP uzunlukla doğrusal, ILP doğrusaldan hızlı büyüyor.** Ölçü sayısı 8 katına çıkınca DP 11 kat, ILP 27 kat yavaşlıyor; oran 8.7'den 20.6'ya çıkıyor. ILP değişken sayısı da doğrusaldan hızlı büyüyor (17 kat), çünkü uzun temalarda perde aralığı |P| genişliyor ve y değişkenleri |P|² ile artıyor.
  - **Global kısıtlar DP'yi az yavaşlatıyor.** 16 ölçüde G1+G2+G3 ile genişletilmiş durum sayısı 9 kat artıyor (359 → 3 232), DP süresi yalnızca 1.65 kat (0.20 → 0.33 sn). E2'deki açıklama geçerli: bu boyutta süreyi Python döngüsü belirliyor, dizi boyutu değil.
  - **Global kısıtlar ILP'yi yavaşlatmıyor;** bazen hızlandırıyor (16 ölçü: G1'de 4.17, G1+G2+G3'te 3.81 sn). ILP / DP oranı bu yüzden G1'de en yüksek.
  - **Perde aralığı iki yöntemi de benzer oranda yavaşlatıyor.** Pad 2 → 6'da (|P| ortalaması 11.6 → 19.6) DP 1.7 kat, ILP 1.9 kat; ILP / DP oranı 14–15'te sabit.
  - **ILP süresinin %13–20'si model kurma** (Python'da değişken ve kısıt oluşturma, SCIP başlamadan önce). Geri kalanı LP çözümü.
  - **Asıl bulgu, LP gevşetmesi neredeyse her zaman tamsayılı.** Formülasyon 5.3'teki beklenti "global kısıtlar ağ akışı yapısını bozar, branch & bound devreye girer" idi. Bu beklenti verilerde görünmüyor:
    - 240 ILP'nin 238'inde LP optimumu zaten tamsayılı çıktı, SCIP 1 düğümde (kökte) bitirdi.
    - İstisna 1: fink0/0266 (4 ölçü, sıkı). LP optimumu kesirli, LP farkı %0.068, 2 düğüm.
    - İstisna 2: fink0/0229 (16 ölçü, sıkı). LP optimumu kesirli ama LP değeri ILP'ye eşit (fark 0), 1 düğüm.
    - Sonuç: bu boyutlarda ILP süresi dallanmadan değil, LP'nin ve modelin boyutundan geliyor. Global kısıtlar sınır değeri gevşek (ölçü başına 1–2), çoğu optimumda zaten bağlayıcı değil. Bağlayıcı olduklarında da (sıkı küme) LP nadiren kesirli çıkıyor. G1 ise her ölçüde eşitlik ama yalnızca x'in toplamı üzerinde; akış matrisinin yapısını pratikte bozmuyor.
    - Tablodaki "−0.000" LP farkları kayan nokta gürültüsü: LP değeri ILP'nin çok az altında çıkmış, yuvarlanınca 0 (|fark| < %0.0005).
- **E4 (`python -m experiments.e4_style`):** stil testi. Essen tablolarıyla aynı model (sayaçlı DP, G1, K = 8, E1'in λ'ları) 10 Bach koral sopranosunda (ilk 8 ölçü); ayrıca λ = 0'da kesin örnekleme (τ = 1, 100 örnek). Bütün çıktılar denetleyicilerden geçti. Tablo `results/e4_table.md`; her hücre Bach / Essen (E1).

  | | Melody | müzikalite | eşleşme | süre çeşidi | ritim kalıbı / ölçü | sıçrama > 4 | ort. aralık | tekrar |
  |---|---|---|---|---|---|---|---|---|
  | DP, λ = 0 | 0.19 / 0.12 | −1.29 / −1.31 | 0.19 / 0.32 | 1.00 / 1.00 | 0.12 / 0.14 | 0.01 / 0.01 | 1.58 / 1.47 | 0.20 / 0.26 |
  | DP, λ = 3 | 0.13 / 0.19 | −1.42 / −1.44 | 1.00 / 0.97 | 1.60 / 1.43 | 0.17 / 0.18 | 0.01 / 0.03 | 1.44 / 1.56 | 0.27 / 0.26 |
  | Kesin örnekleme τ = 1, λ = 0 | 0.08 / 0.07* | −1.69 / −1.70* | 0.21 / – | 3.46 / 3.41* | 0.71 / 0.71* | 0.08 / 0.08* | 1.92 / 1.94* | 0.22 / 0.23* |
  | **Temalar** | | −1.65 / −1.78 | | 3.90 / 3.75 | 0.57 / 0.60 | 0.05 / 0.10 | 1.69 / 2.05 | 0.16 / 0.23 |

  \* Essen'in kesin örnekleme değerleri E6'dan (τ = 1).

  Bulgular:
  - **Çıktının üslubunu tema değil tablo belirliyor.** DP'nin ve kesin örneklemenin Bach temalarındaki değerleri Essen'dekilerle neredeyse aynı (müzikalite −1.29 / −1.31, τ = 1'de süre çeşidi 3.46 / 3.41, ritim kalıbı 0.71 / 0.71). Bach sopranosunun kendi istatistikleri farklı olsa da (daha az sıçrama 0.05, daha küçük aralık 1.69, daha az tekrar 0.16) varyasyon Essen'in halk şarkısı istatistiklerini taşıyor. Farklı bir üslup için o üsluptan sayılmış tablolar gerekir; bu, teze geçişin gerekçelerinden biri.
  - **Bach sopranoları Essen modeline göre daha "tipik":** müzikaliteleri −1.65, Essen temalarınınki −1.78. Koral sopranoları çoğunlukla adım adım ilerliyor, bigram tablosu da adım geçişlerine yüksek olasılık veriyor.
  - **λ = 0'da Melody Bach'ta daha yüksek** (0.19 / 0.12): DP'nin adım adım çizgisi koralin adım adım çizgisine daha çok benziyor. λ = 3'te tersine dönüyor (0.13 / 0.19).
  - **Sınırlılık:** yalnızca 10 tema; farklar küçük örneklem içinde yorumlanmalı.
- **E5 (`python -m experiments.e5_showcase`):** vitrin, Twinkle Twinkle (Mozart K. 265 teması, 12 ölçü). Sayaçlı DP K = 16 ve K = 8 için E1'in bütün λ'ları; λ = 0 ve 1'de birer kesin örnek (τ = 0.5 ve 1). 27/27 melodi denetleyicilerden geçti. Tablo `results/e5_table.md`, MIDI'ler `results/e5_midi/` (sol el eşlikli), piano roll `figures/e5_twinkle.png`.
  - **K = 16'da her tick nota** (Mozart'ın Var. 1'i gibi kesintisiz on altılıklar), yani ritim sabit, seçim yalnız perdede. DP'nin çizgisi çok tekrarlı (tekrar oranı 0.42–0.48, ortalama aralık 1.1 yarım ses): aynı notayı basmak bigram'da yüksek olasılıklı. Kesin örnekleme τ = 0.5, λ = 1 bunu kırıyor (tekrar 0.20, ortalama aralık 1.67), eşleşme 0.72'de kalıyor.
  - **λ ≥ 0.5'te eşleşme 1.0:** temanın zayıf zamanda başlayan bütün notaları duyuluyor. λ < 0 değerleri birbirinin aynı (cezalandırılacak eşleşme zaten yok).
  - **Melody(varyasyon, tema) düşük (0.03–0.12):** ölçüde 16 (ya da 8) nota, temada 3–4; E1'deki yapısal sınırlılık burada daha belirgin.
  - **Mozart'ın Var. 1'iyle kıyas yapılmadı:** notalar repoda yok, ezberden de girilmedi. `data/showcase/k265_var1.musicxml` (sağ el part 0'da, Do majör) konursa betik Melody(varyasyon, Var. 1) ve Melody(iskelet(Var. 1), iskelet(tema)) sütunlarını ekliyor. music21 korpusunda K. 265, Händel'in "Harmonious Blacksmith"i ve Paganini'nin 24. kaprisi yok; diğer vitrin temaları da bu yüzden eklenmedi.
- **E6 (`python -m experiments.e6_tau`):** kesin kısıtlı örnekleme (`src/sampling.py`, formülasyon 5.5), K = 8, λ = 0, 40 tema, τ başına 100 örnek. Referans satırları: DP (τ → 0), yerel normalizasyonlu örnekleme (eski adıyla Markov), tema. 40/40 temada bütün örnekler bağımsız denetleyicilerden geçti. Tablo `results/e6_table.md`, grafik `figures/e6_tau.png`.

  100 örneğin ortalaması, temalar üzerinden ortalama:

  | | fark / ölçü | müzikalite | Melody | süre çeşidi | ritim kalıbı / ölçü | sıçrama > 4 | ort. aralık | tekrar | sus payı |
  |---|---|---|---|---|---|---|---|---|---|
  | DP (τ → 0) | 0 | −1.31 | 0.12 | 1.00 | 0.14 | 0.01 | 1.47 | 0.26 | 0.00 |
  | τ = 0.1 | 0.11 | −1.32 | 0.12 | 2.00 | 0.14 | 0.01 | 1.48 | 0.26 | 0.25 |
  | τ = 0.25 | 0.56 | −1.38 | 0.12 | 2.03 | 0.14 | 0.02 | 1.50 | 0.26 | 0.25 |
  | τ = 0.5 | 1.71 | −1.49 | 0.10 | 2.53 | 0.30 | 0.03 | 1.63 | 0.26 | 0.25 |
  | **τ = 1** | 4.84 | −1.70 | 0.07 | 3.41 | 0.71 | 0.08 | 1.94 | 0.23 | 0.25 |
  | τ = 2 | 10.69 | −2.04 | 0.04 | 3.83 | 0.96 | 0.17 | 2.44 | 0.20 | 0.25 |
  | Yerel norm. (yaklaşık) | 13.01 | −1.88 | 0.05 | 3.86 | 0.62 | 0.14 | 2.29 | 0.22 | 0.36 |
  | **Temalar** | | −1.78 | 1.00 | 3.75 | 0.60 | 0.10 | 2.05 | 0.23 | 0.06 |

  Bulgular:
  - **τ = 1 temaların istatistiklerine en yakın nokta.** Müzikalite (−1.70 / −1.78), ortalama aralık (1.94 / 2.05), sıçrama payı (0.08 / 0.10), tekrar oranı (0.23 / 0.23) ve ritim kalıbı (0.71 / 0.60) temalara yakın. Bu beklenen: τ = 1'de örnekler modelin kendi dağılımından, model de bu korpustan sayıldı.
  - **Kesin örnekleme yerel normalizasyonlu örneklemeyi iki yönden de geçiyor.** Ortalama optimallik farkı ölçü başına 4.8'e karşı 13.0 (100'ün en iyisi: 2.8'e karşı 10.0); çeşitlilik de temaya daha yakın (yerel normalizasyon sıçramaları ve aralıkları abartıyor: 0.14 ve 2.29). Yerel normalizasyonun ilk adımlarda geleceği görmeden seçmesi, sonra kısıtları tutturmak için zorlanmasıyla açıklanabilir; `tests/test_sampling.py` bu örnekleyicinin p_1'den örnek çekmediğini ki-kare testiyle gösteriyor.
  - **τ puan ile çeşitlilik arasında düzgün bir ayar.** τ = 0.25'e kadar örnekler optimuma çok yakın (ölçü başına 0.56) ama ritim hâlâ tekdüze; ritim kalıbı τ = 0.5 ile 1 arasında açılıyor.
  - **Melody τ arttıkça düşüyor** (0.12 → 0.07 → 0.04). Örnekleme temaya sadakati kendiliğinden artırmıyor; λ ve τ birlikte kullanılmalı (λ sadakat, τ çeşitlilik). E6 yalnızca λ = 0'da.
  - **Modelde bir boşluk: sus.** Bir notadan sonra HOLD ile REST aynı puanı alıyor (ikisinin de geçiş puanı 0, düğüm puanı log(1 − r)). Bu yüzden örnekleyiciler tick'lerin ~%25'inde sus koyuyor; temalarda bu oran %6. DP'de 0 çıkması yalnızca eşitlik bozmada HOLD'un önce gelmesinden. Sonuçları:
    - τ = 0.1'de "süre çeşidi" 1'den 2'ye çıkıyor ama bu ritim çeşitliliği değil: sus, notaları rastgele kısaltıyor. Süre çeşidi bu nedenle küçük τ'da biraz şişkin.
    - Örnekler dinlerken kesik kesik (staccato) duyulabilir.
    - Optimum tek değil: HOLD/REST seçimi ve hiç görülmemiş bigram'ların eşit düzeltilmiş olasılığı eşit puanlı birden fazla optimum yaratıyor. Testler bu yüzden küçük τ'da melodinin değil puanın eşitliğini istiyor.
    - Düzeltme modeli değiştirmek demek (ör. korpustan sus olasılığı); bu turda yapılmadı.
- DP çözümlerinde aynı perdenin tekrarı sık görülüyor (ör. Sol–Sol–Sol): Essen bigram tablosunda tekrar geçişinin olasılığı yüksek. Çıktılar mekanik duyulursa `w_R` ile birlikte bakılacak noktalardan biri.
