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

- **E0 beklentisi tam tutmuyor:** G1 olmadan (DP-yerel) optimum "iskelet + uzatma" değil. Ritim terimi, r'nin yüksek olduğu pos 12'ye nota koymayı ödüllendiriyor. İlk test temasında ölçü başına ortalama 3.1 nota çıktı (yalnızca iskelet olsa 2 olurdu). Yine de süsleme yok denecek kadar az; motivasyon aynen geçerli, cümle "iskelet + güçlü zamanlarda birkaç nota" diye düzeltilebilir.
- DP çözümlerinde aynı perdenin tekrarı sık görülüyor (ör. Sol–Sol–Sol): Essen bigram tablosunda tekrar geçişinin olasılığı yüksek. Çıktılar mekanik duyulursa `w_R` ile birlikte bakılacak noktalardan biri.
