# Olay tabanlı model (event model) — tasarım

Tarih: 2026-12-09. Dal: `event-model` (main + E7 commit'i). Onay: kullanıcı sohbette kararları verdi
(yan yana kurulum, sonunda commit / push yok, iş bitince bilgisayarı kapat); geri kalanı bu belgedeki
kararlarım.

## Neden

Izgara modeli her 16'lık kutuya ON / HOLD / REST etiketi veriyor. E7 iki sorunu gösterdi:

1. Sus tek kutu uzunluğunda çıkıyor (örnekleyicilerde 1.03–1.13 kutu, temalarda 4.62), çünkü her
   REST kutusu ayrı ceza ödüyor ve "susa devam" ile "sus başlat" ayrılmıyor.
2. HOLD ile REST aynı puanı alıyor (λ = 0'da optimum hiç susmuyor).

Kullanıcının çözümü: notayı ve susu **olay** olarak yazmak — (ne, ne kadar). REMI'deki Note-On +
Note-Duration fikri; optimizasyondaki adı yarı-Markov (semi-Markov) model. Sus uzunluğu tek karar olur.

## Hedefler

- Aynı problem (iskelet, K, λ, G1–G3), aynı API: `Problem`, `solve_dp`, `solve_local`, `solve_ilp`
  (+ LP gevşetmesi), `ExactSampler`, `greedy`, `sample`, `reachability`.
- Makalenin omurgası korunur: en iyi yol = DAG'da en uzun yol; sayaçlı DP = ILP; G'siz LP tamsayılı;
  "max yerine toplam" ile kesin örnekleme.
- Deneyler E0–E7 ve `verify_dp_ilp` iki modelle de koşar (`--model grid|event`); olay modelinin
  çıktıları `results/event/`, `figures/event/` altına yazılır. Izgara sonuçları değişmez.
- Sabah karar için bir karşılaştırma tablosu (`experiments/e8_compare.py`).

## Hedef olmayanlar

- Makale, dinleme sayfası ve grafik özet bu dalda değişmez (sonuçlar iyiyse ayrı iş).
- Izgara modelinin hiçbir sonucu değişmez; ızgara testleri aynen geçer.
- Susa göre koşullu nota başlangıcı (sustan sonra 3. vuruşta nota 0.19, notadan sonra 0.80): ayrı deney.

## Anti-hedefler

- Aynı melodinin iki farklı yazımı (sahte belirsizlik): sustan sonra sus yasak.
- Izgara ile olay modeli arasında gizli fark: köprü testi bunu yakalar (aşağıda).

## Yaklaşımlar

- **A. Ayrı paket `src/event/`, aynı API, deneylerde `--model` seçimi (seçilen).** Izgara kodu hiç
  değişmez; iki model aynı temalarda yan yana koşar.
- B. Izgarayı silip olay modeliyle değiştirmek: kullanıcı A'yı seçti (karşılaştırma ve teslim güvenliği).
- C. 4 türlü ızgara (REST_BAŞLA / REST_DEVAM): olay modeli bunu kapsıyor, gereksiz.

## Model

Melodi = [0, T) aralığını boşluksuz döşeyen olaylar. Olay = (başlangıç τ, süre d, tür, perde):
nota (perde p) veya sus (perde = bellek, yani son notanın perdesi). 1 ≤ d ≤ d_max (varsayılan 16:
korpusta 96.594 notanın 7'si daha uzun).

Kurallar (ızgara L1–L6'nın karşılığı):
- İlk olay τ = 0'da bir nota.
- İskelet tikinde (güçlü vuruş, tema sesli) iskelet perdesiyle bir nota **başlar**; hiçbir olay bir
  iskelet tikinin üzerinden geçemez.
- Perde P içinde; bellekten sıçrama ≤ max_leap (ilk nota hariç).
- Sustan sonra sus gelemez (her melodinin tek yazımı).

Graf (DAG), iki tür düğüm:
- B(τ, m, r): τ'da yeni olay başlıyor; bellek m; r = son olay sus muydu.
- U(τ, p): τ'da p perdeli nota başlıyor.

Kenarlar:
- B(τ, m, r) → U(τ, p) "perde seç": M = log P(p | m) (τ > 0) + w_R · kind_note(τ, r).
- U(τ, p) → B(τ + d, p, 0) "süre seç": w_R · dur_note(τ, d) + λ · E(τ, d, p).
- B(τ, m, 0) → B(τ + d, m, 1) "sus": w_R · (kind_rest(τ) + dur_rest(τ, d)).

U düğümü nota kenarını ikiye böler: (m, p, d) üçlüsü yerine (m, p) + (p, d). Böylece kenar sayısı
ızgara ile aynı mertebede kalır (ILP boyutu için önemli).

E(τ, d, p) = olayın kapladığı tiklerden E hedefinde olup hedef perdesi p olanların sayısı (ızgaradaki
E'nin aynısı, olay üzerinde toplanmış).

### Ritim puanı R: iki seçenek (`rhythm`)

- `"event"` (yeni model): her olay için tür kararı + süre.
  - kind_rest(τ) = log ρ(satır, konum), kind_note(τ, r=0) = log(1 − ρ), kind_note(τ, r=1) = 0
    (sustan sonra sus yasak → nota kesin), τ = 0'da 0. ρ = P(sus | önceki olay nota), korpustan
    (ölçü satırı mod 4, konum) bazında sayılır (E7'nin cümle etkisi).
  - dur_note(τ, d) = log P(d | nota, konum), dur_rest(τ, d) = log P(d | sus, konum); add-α (α = 0.1)
    ile d ∈ 1..d_max üzerinde düzeltilir.
- `"grid"` (köprü): ızgara R'sinin olay üzerinde toplamı. Nota: log r(τ) + Σ log(1 − r) (sonraki
  d − 1 tik); sus: Σ log(1 − r). Izgara ↔ olay dizileri arasında birebir eşleme var (sustan sonra sus
  yasak, ızgarada REST'ten sonra HOLD yasak), bu yüzden d_max ≥ T iken **optimum J ve log Z ızgara
  modeliyle birebir aynı** olmalı. Bu test, çözücülerin doğruluğunu ızgaradan bağımsız kanıtlar.

Satır: row(b) = (b − first_full) mod 4; first_full = 1 eğer temanın ilk notası 0'dan sonra başlıyorsa
(öncü vuruş ölçü 0'ın sonunda). Korpusta aynı kural (pad_left > 0). İki tarafta aynı tanım.

### Kısıtlar

- G1: her ölçüde başlayan nota sayısı = K. Bir olay ölçü çizgisini geçebilir; geçerken çıkılan ölçü
  K'ya ulaşmış olmalı; tamamen kaplanan bir ölçü G1 altında geçersizdir (0 ≠ K).
- G2: ölçüde başlayan büyük sıçramalı nota ≤ max_big_leaps.
- G3: ölçüde başlayan **sus olayı** ≤ max_rests (ızgarada sus tiki sayıyordu; kullanıcı kararı:
  olay sayılır, uzunluk serbest).

## Çözücüler

- DP: τ artan sırada B(τ) → U(τ) → ileri B'ler; sayaçlar (c1, c2, c3) ızgaradaki gibi; ölçü
  geçişinde sıfırlanır. Geri izleme ile olay listesi.
- ILP: kenar değişkenleri, akış korunumu, kaynak / havuz; G1–G3 ölçü başına doğrusal kısıt; sayaç yok.
  `relax=True` → GLOP ile LP.
- Kesin örnekleyici: aynı graf, max yerine log-sum-exp; geriye örnekleme.
- Taban çizgileri: adım = bir olay (perde + süre birlikte); geri erişilebilirlik tablosu ile hep
  geçerli; greedy / uniform / local_norm.

## Çıktı biçimi

`Solution.states` = olay listesi `(start, dur, kind, pitch)`. `prob.decode` olayları ızgaranın
(perde, ON/HOLD/REST) tik listesine çevirir; böylece metrikler, MIDI, piyano rulosu değişmeden çalışır.
`metrics.objective` ve `metrics.check_constraints` olay yapılandırmasını tanır (bağımsız yeniden hesap,
G3 olay sayar, d_max kontrolü).

## Testler

- Tablolar: oyuncak korpusta ρ ve süre sayımları.
- Köprü: `rhythm="grid"`, d_max = T → ızgara DP optimumu ve log Z ile aynı (birkaç tema, K, λ, G).
- DP = ILP (olay R'si; G1, G1+G2, G1+G2+G3; λ ∈ {0, −1, 1}).
- DP = ILP = kaba kuvvet (oyuncak, tüm olay dizileri sayılarak).
- Kesin örnekleme: ki-kare ve log Z kaba kuvvetle; küçük τ → DP optimumu.
- Taban çizgileri geçerli; greedy ≤ DP; LP ≥ ILP; G'siz LP tamsayılı.
- Bağımsız denetçiler: decode edilmiş çözümde J ve kısıtlar.

## Builder'a kalanlar

Vektörleştirme ayrıntıları, deney çıktılarının tam sütunları, karşılaştırma tablosunun biçimi.
