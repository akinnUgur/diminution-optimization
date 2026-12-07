# Formülasyon — Kısıtlı Süsleme Varyasyonu Üretimi (CSE 5013 dönem projesi)

> Bu doküman hem uygulamanın spec'idir (Claude Code buradan kodlar) hem de makalenin III. (Problem Formulation) ve IV. (Method) bölümlerinin kaynağıdır.
> Son güncelleme: 6 Aralık 2026 (akşam: gam dışı notalar, anacrusis, bigram tabloları, Melody metriğinin tam tanımı; E'nin v2 tanımı). Teslim: 13 Aralık 2026.

## 0. Özet

Monofonik bir temadan, neural network kullanmadan, süsleme varyasyonu (diminution) üretiyoruz. Temanın güçlü vuruşlardaki notaları (iskelet) korunuyor, aradaki tick'ler optimizasyonla dolduruluyor. Her aday melodiye bir puan veriliyor (müzikalite + ritim + λ · temaya eşleşme) ve kısıtları sağlayan en yüksek puanlı melodi aranıyor.

- Sadece yerel kısıtlar varsa problem bir DAG üzerinde en uzun yol (−puan cinsinden en kısa yol) problemi → **DP / Viterbi**, polinom zamanda kesin çözüm.
- Global kısıt (ölçü başına nota sayısı vb.) Markov yapısını bozuyor → **sayaçlı DP** (kesin, durum uzayı çarpımsal büyür) ve **ILP** (kesin, genel ama süresi öngörülemez).
- Baseline'lar: greedy, uniform rastgele, yerel normalizasyonlu (yaklaşık) örnekleme. Ayrıca aynı kafes üzerinde **kesin kısıtlı örnekleme** (sıcaklık τ; τ → 0 DP optimumu).
- Doğruluk kanıtı: sayaçlı DP ve ILP her örnekte aynı optimum değeri vermeli.

---

## 1. Veri ve ön işleme

**Kaynak:** music21'in kendi korpusu (ek indirme yok).
- Essen halk şarkıları koleksiyonu → Markov ve ritim tabloları + ana test seti
- Bach koralleri (soprano partisi) → stil testi

> Claude Code ilk iş olarak music21 korpusunda Essen koleksiyonunun ve koralin ne kadarının mevcut olduğunu kontrol etmeli, sayıları raporlamalı.

**Filtreler (sırayla):**
1. Sadece 4/4 ölçülü parçalar.
2. Monofonik melodi çıkar (Essen zaten monofonik; koralde part 0 = soprano).
3. Q=16 ızgaraya oturmayan notası olan parçaları at (triole, otuz ikilik vb.). Yuvarlama yapma, at.
4. **Anacrusis (eksik ilk ölçü):**
   - *Test temalarında:* anacrusis notaları atılır, tema ilk tam ölçüden başlar. Bu yüzden eksik kalan son ölçü, son nota HOLD ile uzatılarak 16 tick'e tamamlanır.
   - *Tablolarda:* anacrusis atılmaz. Notalar ölçü içindeki doğru konumlarına hizalanır (anacrusis ölçünün sonuna denk gelir); sol dolgu tick'leri ritim tablosunda sayılmaz.
   - Veri istatistiği (makalenin veri bölümü için): uygun 4/4 Essen melodilerinin %80'i, Bach sopranolarının %73'ü anacrusis ile başlıyor.
5. Gam dışı nota içeren parçalar **atılmaz** (bkz. bölüm 2, perde kümesi P).

**Normalizasyon:** Her parçayı music21 ton analizine göre Do majör ya da La minöre transpoze et.

**Gam:**
- Majör: Do Re Mi Fa Sol La Si
- Minör: La Si Do Re Mi Fa Sol + Sol# (yeden). Armonik minörün yedenini doğal minöre ekliyoruz, 8 nota.
- Veri istatistiği: transpozisyon sonrası Essen parçalarının %20'sinde (minörde %54) ve Bach sopranolarının %49'unda gam dışı nota var. Muhtemel kaynaklar: melodik minör, modal halk şarkıları (Dorian vb.), kromatik geçiş notaları. Sayılar `results/data_stats.csv`'ye yazılır.

**Bölme (Essen):** Rastgele, seed sabit. Eğitim (tablolar) / test ayrık.
- Test seti: 40 melodi, 4/4, 2–8 ölçü uzunluğunda (uzunsa ilk 8 ölçü).
- Kalan her şey tablolara gider (bigram için bütün ölçüler, ritim için sadece 4/4; bkz. bölüm 3).

**Test setleri:**
| Set | İçerik | Amaç |
|---|---|---|
| Ana set | Essen test bölmesinden 40 melodi | Sayısal sonuçlar, ortalama ± std |
| Stil testi | 10 Bach koral sopranosu (4/4) | Essen tablosu farklı stilde ne yapıyor |
| Vitrin | Mozart K. 265 teması (+ Mozart'ın Var. 1'i referans), Händel "Harmonious Blacksmith", Paganini Kapris 24 teması | Dinlenebilir örnekler, gerçek besteciyle kıyas |

Vitrin temaları korpusta yoksa MuseScore/IMSLP'den MusicXML alınır ya da music21 ile elle girilir (8–16 ölçü).

---

## 2. Izgara ve durumlar

- Bir ölçü = 16 tick (her tick bir on altılık). B ölçülük tema için T = 16·B tick, t = 0 … T−1.
- **Güçlü vuruşlar:** her ölçüde pos = t mod 16 ∈ {0, 8}.
- **İskelet:** güçlü vuruşlarda temada çalan nota (yeni başlıyor ya da devam ediyor olabilir). Temada o tick sus ise iskelet yok.
- **Perde kümesi P (tema başına):** (temanın en pes ve en tiz notasının ± `pad` gam notası genişletilmiş aralığındaki gam notaları) **∪ (temada geçen bütün perdeler)**. Varsayılan `pad = 2`.
  - Gerekçe: varyasyon temanın kendi ses malzemesini kullanır. Tema gam dışı bir nota (ör. Fa#) kullanıyorsa o nota P'ye girer; böylece iskelet notaları her zaman P'de olur ve L2 ile L3 çelişmez. Temada geçmeyen kromatik notalar kullanılmaz.
  - Twinkle örneği: tema Do4–La4, gam dışı notası yok → P = {La3, Si3, Do4, Re4, Mi4, Fa4, Sol4, La4, Si4, Do5}, |P| = 10.
- **Durum kümesi S:** her p ∈ P için üç durum
  - `(p, ON)` — p perdesinde yeni nota başlıyor
  - `(p, HOLD)` — p çalmaya devam ediyor
  - `(p, REST)` — sus; en son çalan nota p (geçiş puanı için hafıza)
  - |S| = 3·|P| (Twinkle: 30)
- **Melodi** = her tick için bir durum: s_0, s_1, …, s_{T−1}.
- `mem(s)` = durumun taşıdığı perde (üç türde de p).

---

## 3. Amaç fonksiyonu

**Maksimize et:**

```
J(s) = M(s) + R(s) + λ · E(s)
```

### 3.1 Müzikalite M (perde geçiş tablosu)

```
M(s) = Σ_{t ≥ 1, s_t = (p, ON)}  log P_perde(p | mem(s_{t−1}))
```

- P_perde: transpozeli Essen eğitim setinden sayılan **perde bigram** tablosu (MIDI perde → MIDI perde). Transpozisyon sayesinde tondan bağımsız; mutlak perde kullandığımız için yön ve oktav bilgisi korunuyor (gam derecesi bigramı Do→Re yukarı ile Do→Re aşağıyı ayırt edemezdi).
- **Majör ve minör için ayrı tablo.** Tema hangi moddaysa o tablo kullanılır (aynı notalar, farklı çekim merkezi; minörde yeden → tonik).
- Tablolar **bütün ölçülerden** sayılır (test melodileri hariç ~8500 melodi). Perde geçişleri ölçüden bağımsız; 4/4'te sadece 337 minör melodi olduğu için bu, minör tabloyu seyreklikten kurtarır.
- Gam dışı notalar sayıma dahildir (atılmaz).
- Ardışık iki nota arasındaki geçişi sayarken araya giren sus atlanır (sus öncesi son nota → sus sonrası ilk nota).
- Smoothing: add-α, α = 0.1, ilgili aralıktaki **12 yarım sesin hepsi** üzerinde normalize (P'ye giren kromatik notaların geçiş puanı tanımlı olsun diye).
- İlk tick'teki notanın (t = 0) geçiş puanı yok (iskelet zaten sabit).

### 3.2 Ritim R (metrik konum tablosu)

```
R(s) = Σ_t  [ s_t ON ise log r(pos_t),  değilse log(1 − r(pos_t)) ]
```

- r(pos): Essen eğitim setinin **sadece 4/4** melodilerinde ölçünün pos konumunda (0–15) nota başlama sıklığı. Anacrusis dolgu tick'leri sayılmaz.
- Neden gerekli: G1 sadece ölçüde kaç nota olacağını söylüyor, notaların ölçünün **neresine** düşeceğini söylemiyor. R olmadan K notanın konumu keyfi kalır (ör. hepsi ölçünün başına yığılır). R, vuruş başlarını ve sekizlikleri on altılık arası konumlara tercih ettiriyor.
- Ağırlığı 1 (M ile aynı log ölçeğinde). İstenirse `w_R` parametresi.

### 3.3 Eşleşme E ve λ

```
E(s) = Σ_{t ∈ O}  1[ varyasyonda t'de çalan perde = temanın t'de başlayan notasının perdesi ]
O = { t : t güçlü vuruş değil ve temada t'de yeni bir nota başlıyor }
```

- "Çalan perde": ON veya HOLD durumundaki p. Sus ise çalan perde yok (eşleşme 0).
- Temanın uzayan (HOLD) tick'leri E'ye girmez; yalnızca temanın nota başlangıçları sayılır. Eşleşme oranı = E / |O|.
- **Değişiklik gerekçesi (v2):** eski tanım (zayıf zamanda temada *çalan* perdeyle eşleşme), G1 ile birlikte temanın uzun notalarını aynı perdeyi yeniden basarak doldurmayı ödüllendiriyordu; yeni tanım temanın notalarının uzunluğunu değil yerini ödüllendirir (eski tanım ablasyon için `Config(match="sounding")` olarak kodda duruyor; sonuçları `results/e1_v1/`'de).
- **λ tek düğme:**
  - λ > 0 → temayı kopyalamak ödüllendirilir (sadakat)
  - λ = 0 → tema iskelet dışında umursanmaz
  - λ < 0 → kopyalamak cezalandırılır (özgünlük)
- Tarama aralığı: λ ∈ {−3, −2, −1, −0.5, 0, 0.5, 1, 2, 3}. (Bir geçişin log-olasılığı tipik olarak −1 … −5 arası olduğundan bu aralık M ile aynı ölçekte.)

**Sezgi (makalede anlatılacak):** log-olasılıklar negatif, yani her yeni nota puan kaybettirir. Global kısıt olmasa optimum "iskeleti çal, uzat" olur; hiç süsleme çıkmaz. Yoğunluk kısıtı (G1) süslemeyi var eden şeydir.

---

## 4. Kısıtlar

### 4.1 Yerel kısıtlar (DP'de durum/geçiş yasağı olarak, ek maliyetsiz)

| # | Kısıt |
|---|---|
| L1 | Her tick'te tam olarak bir durum (tek ses) |
| L2 | **İskelet:** her güçlü vuruşta, temanın çalan notası p* ise s_t = (p*, ON) |
| L3 | Sadece P'deki perdeler: gam notaları + temanın kendi notaları (P zaten böyle kurulu) |
| L4 | Perde aralığı: tema aralığı ± `pad` gam notası (P zaten böyle kurulu) |
| L5 | **En büyük sıçrama:** s_t = (p, ON) ise \|p − mem(s_{t−1})\| ≤ `max_leap` yarım ses |
| L6 | **Durum geçişleri:** `(p, HOLD)` sadece `(p, ON)` veya `(p, HOLD)`'dan gelir; `(p, REST)` sadece mem = p olan bir durumdan gelir; `(p, ON)` her durumdan gelebilir (L5'e tabi) |

- `max_leap` = max(7, temadaki ardışık iki iskelet notası arasındaki en büyük sıçrama). Böylece iskelet her zaman ulaşılabilir kalır.
- L2 yüzünden ölçü sınırında bağ (tie) oluşmaz; temada tick 0 sus ise oluşabilir, bu serbest.

### 4.2 Global kısıtlar (sayaç gerektirir)

| # | Kısıt | Kullanım |
|---|---|---|
| G1 | Her ölçüde tam **K** adet ON (iskelet dahil). Varsayılan K = 8 | Bütün deneyler |
| G2 | Her ölçüde en fazla **2** büyük sıçrama (ON geçişinde \|p − mem\| > 4 yarım ses) | Ölçeklenme deneyi |
| G3 | Her ölçüde en fazla **2** REST tick'i | Ölçeklenme deneyi |

- Geçerlilik: (ölçüdeki iskelet notası sayısı) ≤ K ≤ 16. Değilse o tema/K kombinasyonu atlanır ve raporlanır.

---

## 5. Yöntemler

### 5.1 DP-yerel (Viterbi, sadece L1–L6)
- V[t][s] = t'ye s durumunda gelen en iyi kısmi puan; geri izleme pointer'ı.
- Karmaşıklık O(T · |S|²).
- **Ablasyon olarak** kullanılır: G1 olmadan ne çıktığını göstermek için (beklenti: iskelet + uzatma).

### 5.2 Sayaçlı DP (L1–L6 + G1 [+ G2, G3])
- Genişletilmiş durum: (s, c1 [, c2, c3]). c1 = ölçüde şimdiye kadarki ON sayısı (0…K), c2 = büyük sıçrama sayısı (0…2), c3 = REST sayısı (0…2).
- Sayaçlar her ölçü başında sıfırlanır. Ölçünün son tick'inden sonraki geçişte sadece c1 = K (ve c2 ≤ 2, c3 ≤ 2) olan durumlar devam edebilir.
- Sayaç sınırı aşan geçişler budanır.
- Karmaşıklık O(T · |S|² · (K+1) · 3 · 3).

### 5.3 ILP (OR-Tools `pywraplp`, SCIP backend)
- Değişkenler:
  - x[t, s] ∈ {0, 1}: t'de s durumu seçili
  - y[t, s, s'] ∈ {0, 1}: t'den t+1'e s → s' geçişi (sadece L5–L6'ya uyan geçişler için oluşturulur)
- Kısıtlar:
  - Σ_s x[t, s] = 1 (her t)
  - Akış: Σ_{s'} y[t, s, s'] = x[t, s] ve Σ_s y[t, s, s'] = x[t+1, s']
  - L2: iskelet tick'lerinde x[t, (p*, ON)] = 1
  - G1: her ölçü b için Σ_{t ∈ b} Σ_p x[t, (p, ON)] = K
  - G2: her ölçü için Σ (büyük sıçramalı ON geçişlerinin y'leri) ≤ 2
  - G3: her ölçü için Σ_{t ∈ b} Σ_p x[t, (p, REST)] ≤ 2
- Amaç: Σ y · (geçiş puanı) + Σ x · (düğüm puanı: ritim + λ·eşleşme)
- Not: log-olasılıklar ondalıklı olduğu için CP-SAT değil MIP çözücü (SCIP) kullanılır.
- **Makale notu:** sadece yerel kısıtlarla bu model bir en kısa yol / ağ akışı problemidir; kısıt matrisi tamamen birimsel modüler (totally unimodular), LP gevşetmesi tamsayılı çıkar, çözücü dallanmadan biter. Global kısıtlar (G1–G3) ölçü başına yan kısıt ekler ve bu garantiyi kaldırır. İlk beklenti branch & bound'un devreye gireceği ve ILP süresinin buradan büyüyeceğiydi. E3 bunu göstermedi:
  - 240 ILP'nin 238'inde LP optimumu G1–G3 ile bile tamsayılı çıktı, SCIP kök düğümde bitirdi (en fazla 2 düğüm, en büyük LP farkı %0.07).
  - Garanti yok, ama yan kısıtlar (ölçü başına tek eşitlik / eşitsizlik) yapıyı pratikte bozmuyor.
  - Bu boyutlarda ILP süresinin kaynağı dallanma değil, LP'nin büyüklüğü (değişken sayısı ~T·|P|²) ve model kurma süresi (%13–20).
  - DP'nin ILP'ye üstünlüğü bu yüzden "tamsayılılık bedeli"nden değil, akış yapısını doğrudan kullanmasından geliyor.

### 5.4 Baseline'lar
Hepsi aynı kısıtlara uyar. Bunun için önce geriye doğru bir **ulaşılabilirlik tablosu** hesaplanır: "t'de bu (durum, sayaç) ile kalanı kısıtları sağlayarak bitirmek mümkün mü?" Baseline'lar sadece ulaşılabilir seçenekler arasından seçer, böylece her zaman geçerli melodi üretirler.

| Baseline | Kural |
|---|---|
| Greedy | Soldan sağa, her tick'te o anki adım puanı (geçiş + düğüm) en yüksek ulaşılabilir durumu seç |
| Uniform rastgele | Her tick'te ulaşılabilir durumlar arasından eşit olasılıkla seç; N = 100 örnek, ortalama ve en iyisi raporlanır |
| Yerel normalizasyonlu örnekleme (yaklaşık; ilk taslaklarda "Markov örnekleme") | Her tick'te ulaşılabilir durumlar arasından adım puanının exp'i ile orantılı örnekle; N = 100. Normalizasyon her adımda yerel yapıldığı için bir seçimin arkasındaki olasılık kütlesini hesaba katmaz; p(x) ∝ exp(J(x)) dağılımından örnek çekmez (5.5'teki test bunu gösteriyor). (Pachet ve ark. 2017'nin örnekleme yaklaşımına karşılık: "örneklemek mi, optimize etmek mi?") |

### 5.5 Kesin kısıtlı örnekleme (`src/sampling.py`)
Geçerli melodiler (L1–L6 ve aktif G'ler) üzerinde

  p_τ(x) = exp(J(x)/τ) / Z_τ,   Z_τ = Σ_{x geçerli} exp(J(x)/τ)

dağılımından **tam olarak** örnek çeker. Sayaçlı DP'nin aynı genişletilmiş durumlarını (s, c1, c2, c3) ve aynı geçişlerini kullanır; ileri geçişte max yerine log-sum-exp alınır (puanlar 1/τ ile ölçeklenmiş):

  α_t(s, c) = log Σ_{(s', c') → (s, c)} exp(α_{t−1}(s', c') + trans(s', s)/τ) + node_t(s)/τ

Son durum α_{T−1}(·, c1 = K)'ya, her önceki durum exp(α_{t−1}(önceki) + trans/τ)'ya orantılı olasılıkla geriye doğru çekilir (forward filtering, backward sampling). Reddetme yok; her örnek geçerli.
- **τ → 0:** bütün kütle optimumda; örnek DP çözümüdür (birden fazla optimum varsa aralarında eşit olasılıkla).
- **τ = 1:** modelin kendi dağılımı (J log-olasılıklardan oluştuğu için).
- **τ > 1:** modelden daha düz.
- **Maliyet:** bir ileri geçiş, O(T·|S|²·(K+1)), DP ile aynı; sonra örnek başına O(T·|S|).
- **Makale notu:** max-product (optimizasyon) ile sum-product (örnekleme) aynı kafes üzerinde aynı yapı; τ ikisi arasındaki geçiş. λ temaya sadakati, τ çeşitliliği ayarlar.

### 5.6 Çeşitlilik ölçüleri (`metrics.variety`)
Değerlendirmede kullanılır, amaç fonksiyonuna girmez. Hepsi temaya da aynı tanımla uygulanır (`metrics.theme_melody`), tema değerleri referans olarak raporlanır.
- **Farklı nota süresi sayısı:** çalan notaların (ON + ardından gelen HOLD'lar) farklı sürelerinin sayısı.
- **Ölçü başına farklı ritim kalıbı:** ölçü içindeki nota başlangıcı konumlarından oluşan farklı kalıpların sayısı / ölçü sayısı. 1/ölçü sayısı = her ölçüde aynı ritim; 1 = her ölçüde yeni ritim.
- **Büyük sıçrama payı:** ardışık notalar arası aralıklardan |aralık| > 4 yarım ses olanların payı.
- **Ortalama aralık:** ardışık notalar arası ortalama |aralık|, yarım ses.
- **Tekrar oranı:** aralığı 0 olan (aynı perdeyi tekrar eden) geçişlerin payı.

---

## 6. Doğrulama (testler; hepsi yeşil olmadan iş bitmiş sayılmaz)

1. **DP = ILP:** bütün test melodilerinde ve K ∈ {4, 8, 12, 16} için sayaçlı DP ile ILP'nin amaç değeri eşit (tolerans 1e-6).
2. **Kaba kuvvet:** çok küçük bir örnekte (1 ölçü, 8 tick'e indirgenmiş ızgara, |P| = 4) bütün melodiler sayılır; optimum DP ile aynı.
3. **Bağımsız kısıt denetleyici:** her yöntemin her çıktısı L1–L6 ve aktif G'ler için ayrı bir fonksiyonla kontrol edilir.
4. **Puan denetleyici:** çıktının puanı ayrı bir fonksiyonla baştan hesaplanır, yöntemin raporladığı puanla eşit.
5. **Sıralama:** greedy ≤ DP ve her rastgele örnek ≤ DP.
6. **Kesin örnekleme (`tests/test_sampling.py`):**
   - (a) 2 ölçülük küçük bir örnekte (4 tick'lik ızgara, |P| = 4, birkaç G ve τ birleşimi) bütün geçerli melodiler sayılıp kesin dağılım hesaplanır; 10 000 örneğin frekansları bununla ki-kare testinde uyuşur (beklenen sayısı 5'ten az olanlar tek kutuda birleştirilir). log Z ve her örneğin log p_τ değeri kaba kuvvetle aynı. Aynı test yerel normalizasyonlu örnekleyicinin bu dağılımdan örnek **çekmediğini** gösterir (p < 10⁻⁶).
   - (b) τ = 10⁻⁶'da her örneğin puanı DP optimumuna eşit; küçük örnekte örnekler optimumlar kümesinin içinde ve eşit puanlı optimumlar arasında düzgün dağılmış.
   - (c) her örnek bağımsız kısıt ve puan denetleyicilerinden geçer.

---

## 7. Deneyler

| # | Deney | Ayar | Ölçülenler | Çıktı |
|---|---|---|---|---|
| E0 | Ablasyon: G1 yok | DP-yerel, ana set | ortalama nota yoğunluğu, örnek piano roll | Motivasyon şekli |
| E1 | **λ taraması** | Sayaçlı DP, K = 8, λ listesi, ana set | Benzerlik (Melody, tam melodi üzerinde), müzikalite (geçiş başına ortalama log-olasılık), eşleşme oranı | Trade-off eğrisi (ort. ± std) — ana grafik |
| E2 | Yöntem kıyası | Bütün yöntemler (kesin örnekleme τ = 1 dahil), K ∈ {4, 8, 12, 16}, λ = 0 ve λ = −1 | Amaç değeri, optimallik farkı (% ve ölçü başına mutlak), çeşitlilik ölçüleri + Melody (tema değerleriyle), süre (duvar saati + CPU) | Tablo |
| E3 | Ölçeklenme | DP vs ILP, K = 8, λ = 0, ≥ 16 ölçülü 10 tema; G1 / G1+G2 / G1+G2+G3 / sıkı (sıçrama eşiği 2, ölçüde ≤ 1 sıçrama, ≤ 1 sus); uzunluk 2, 4, 8, 16 ölçü; pad 2, 4, 6 | Süre (duvar saati + CPU, log ölçek), durum sayısı, ILP değişken sayısı, LP gevşetme farkı, kesirli LP, B&B düğüm sayısı, model kurma süresi | Tablo + grafik |
| E4 | Stil testi | Essen tablosu, Bach soprano seti | E1 metrikleri, Essen'deki değerlerle kıyas | Kısa tablo + yorum |
| E5 | Vitrin | K.265 teması, K = 16, λ taraması; diğer vitrin temaları | Melody(bizim varyasyon, Mozart Var. 1); doğrulama: Melody(iskelet(Mozart Var. 1), iskelet(tema)); dinleme | MIDI, piano roll |
| E6 | Sıcaklık taraması | Kesin örnekleme, K = 8, λ = 0, τ ∈ {0.1, 0.25, 0.5, 1, 2}, 100 örnek; referans: DP, yerel normalizasyonlu örnekleme, tema | Puan, optimallik farkı, çeşitlilik ölçüleri, Melody, müzikalite | Tablo + grafik |

**Benzerlik metriği — Melody** (Luo ve ark. 2026, "How Close to the Theme?", Tablo 1 ve ek Measures bölümü):
- **Melodi:** her onset'teki en tiz nota (skyline). Bizim melodiler zaten monofonik, melodinin kendisi.
- **Aralık dizisi:** ardışık notalar arası aralıklar, yarım ses cinsinden. Süreler ve suslar yok sayılır (sadece onset sırası).
- **Üç aralıklık diziler:** ardışık 3 aralık (yani 4 notalık pencere) birer örüntü. Her melodiden bu örüntülerin **farklı olanlarının kümesi** çıkarılır (tekrar sayısı önemsiz).
- **Skor:** Jaccard = |A ∩ B| / |A ∪ B|. Kümelerden biri boşsa (melodi 4 notadan kısaysa) skor 0.
- Aralıkla çalıştığı için transpozisyondan etkilenmez.
- Makale aralıkların işaretli olduğunu açıkça yazmıyor; işaretli (yönlü: +2 ≠ −2) uyguluyoruz (aynı makaledeki Melody-Intervals ölçüsü de −12…+12 işaretli aralık kullanıyor). Makalede bu varsayım belirtilecek.
- Neden bu metrik: makalenin Tablo 1'inde hem bölüm etiketleriyle (0.92) hem dinleyici puanlarıyla (r = 0.62) en iyi uyuşan ölçü.
- Sadece değerlendirmede kullanılır, amaç fonksiyonuna girmez (global bir ölçü, DP'nin Markov yapısını bozardı).

**Nerede hesaplanır (önemli):**
- L2 iskeleti kesin kısıt olarak sabitlediği için, bizim çıktılarımızın iskeleti her zaman temanın iskeletine eşittir; iskelet üzerinde hesaplanan Melody bütün yöntemler ve λ'lar için 1 çıkar, hiçbir şey ölçmez.
- Bu yüzden **E1'de Melody tam melodiler üzerinde** hesaplanır: Melody(varyasyon, tema). λ > 0 temanın örüntülerinin varyasyonda yeniden görünmesini artırır; ölçülen şey tam olarak "temanın melodisi ne kadar yeniden duyuluyor" (makalenin bulgusuyla da uyumlu: yüksek benzerlik çoğunlukla temanın melodisinin yeniden belirmesinden geliyor).
- **E5'te** asıl karşılaştırma Melody(bizim varyasyon, Mozart Var. 1): iki diminution'ı tam melodi olarak kıyaslar. Ek doğrulama: Mozart Var. 1'in güçlü vuruş notalarından çıkarılan iskelet ile temanın iskeleti arasındaki Melody yüksek çıkmalı; bu, iskeleti kesin kısıt yapma kararımızı gerçek bir besteci üzerinde destekler.

**Raporlama:** her sayısal sonuç ana sette ortalama ± standart sapma. Süreler aynı makinede, 5 tekrarın medyanı.

---

## 8. Çıktılar

- Her üretim için MIDI, iki versiyon:
  - Sadece melodi
  - Eşlikli: sol el = her güçlü vuruşta iskelet notasının bir oktav altı, yarım nota (sadece çalma amaçlı, optimizasyona dahil değil)
- Piano roll PNG'leri (tema ve varyasyon üst üste)
- `results/*.csv` (her deney için ham sonuçlar) ve `figures/` (makale grafikleri)
- Sonra: dinleme sayfası (tema / varyasyon yan yana, λ seçici)

## 9. Önerilen repo yapısı

```
src/
  data.py        # korpus okuma, filtreler, transpozisyon, ızgara, bölme
  tables.py      # perde bigram + ritim tablosu
  model.py       # P, S, iskelet, geçiş/düğüm puanları, kısıt tanımları
  dp.py          # DP-yerel, sayaçlı DP
  ilp.py         # OR-Tools modeli
  baselines.py   # ulaşılabilirlik tablosu, greedy, uniform rastgele, yerel normalizasyonlu örnekleme
  sampling.py    # kesin kısıtlı örnekleme (ileri log-sum-exp, geriye örnekleme)
  timing.py      # süre ölçümü (duvar saati + CPU), güç kısıtlamasını kapatma
  showcase.py    # vitrin teması (Twinkle Twinkle)
  metrics.py     # Melody Jaccard, müzikalite, eşleşme, kısıt/puan denetleyici
  render.py      # MIDI, eşlik, piano roll
experiments/     # E0–E6 scriptleri, dinleme sayfası üretici (build_listening.py)
listen/          # dinleme sayfası (index.html, file:// ile açılır)
tests/           # bölüm 6'daki testler (pytest)
results/  figures/  paper/
docs/formulasyon.md
```
Bağımlılıklar: Python 3.11+, music21, ortools, numpy, matplotlib, pytest. Her yerde sabit seed.

## 10. Açık noktalar

- Minör gam tanımı (doğal minör + yeden) uygun mu, ilk sonuçlara bakınca gözden geçirilecek.
- K.265 Var. 1 ve diğer vitrin temalarının kaynağı. music21 korpusunda K.265 yok; Var. 1 MusicXML olarak `data/showcase/k265_var1.musicxml`'e konursa E5 Mozart kıyasını kendiliğinden hesaplar. Notalar ezberden yazılmıyor.
- **Sus oranı:** bir notadan sonra HOLD ile REST aynı puanı alıyor (ritim tablosu ikisini ayırmıyor), görülmemiş bigram'lar da aynı yumuşatılmış olasılığı paylaşıyor. Sonuç: optimum tek değil ve örnekleyiciler tick'lerin ~%25'inde sus seçiyor (temalarda %6). Düzeltme: REST'e kendi olasılığını veren bir terim (ör. korpustan sus/uzatma oranı). Henüz yapılmadı; sonuçlar bu haliyle raporlanıyor.
- Telifli melodilerle deneme sonra düşünülecek.
- `w_R` (ritim ağırlığı) 1 ile başlıyor; çıktılar mekanik duyulursa ayarlanacak.
- İsteğe bağlı ikinci metrik: aynı makalenin Rhythm ölçüsü (onset'ler arası sürelerin, on altılık cinsinden ve bir ölçüyle sınırlı, Mallows/EMD mesafesi). Vakit kalırsa.

## 11. Kapsam dışı (teze kalıyor)

Çok sesli doku / kontrpuan, beat switch ve 4/4 dışı ölçüler, neural model. Sınırlamalar bölümündeki köprü cümlesi: kural tabanlı optimizasyon tek seste süsleme yapabiliyor, ama sesler arası etkileşim ve doku değişimi (ör. K.265 Var. 8) kural sayısını patlatıyor → öğrenen bir model gerekiyor.
