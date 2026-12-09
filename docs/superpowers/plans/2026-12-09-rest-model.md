# Sus modeli (E7) uygulama planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ritim terimine korpustan sayılmış bir sus olasılığı q eklemek (`Config.rest`). Bunu E7 yan deneyinde "sus modeli yok / ölçü içi / ölçü + cümle" olarak karşılaştırmak.

**Architecture:** q, `Tables` içinde (4 × Q) sayaçlarla tutulur. `Tables.rest_term` HOLD ve REST için ek log-puanı döndürür. `Problem._build_nodes` ve `metrics.objective` aynı fonksiyonu kullanır. DP, ILP ve örnekleyici `node_score`'u okuduğu için bu çözücülere dokunulmaz.

**Tech Stack:** Python 3.11, numpy, music21 (korpus), OR-Tools, pytest, matplotlib.

**Spec:** `docs/superpowers/specs/2026-12-09-rest-model-design.md`

## Global Constraints

- `Config.rest` varsayılanı `"none"`. Bu ayarla her puan ve sonuç bugünküyle birebir aynı kalmalı.
- Geçerli değerler `"none" | "measure" | "phrase"`. Başka bir değer `ValueError` verir.
- Cümle uzunluğu sabit: `PHRASE = 4` ölçü. Ölçü sırası ilk tam ölçüden başlar (`first_full = 1 if pad_left > 0 else 0`). Ön çekim ölçüsü 4'e göre kalanda 3. satıra düşer.
- q, `RHYTHM_EPS` (1e-6) ile kırpılır.
- `tables.json` içindeki eski alanlar (`lo`, `hi`, `alpha`, `counts`, `rhythm_onsets`, `rhythm_counted`) ve `themes.json` yeniden üretimden sonra birebir aynı kalmalı.
- DP = ILP ve örnekleyicinin kesinliği yeni ayarlarda da korunmalı.
- Commit yok. Kullanıcı yalnızca istediğinde commit edilir (kullanıcı kuralı).
- Testler: `.venv/Scripts/python.exe -m pytest`.

## Review Focus

- Ön çekimli şarkılar: ön çekim ölçüsü q'nun 3. satırına sayılmalı, ilk tam ölçü 0. satıra (Task 1 testi).
- Sayacı 0 olan hücre (hiç gözlem yok): `rest_term` sonlu bir değer döndürmeli, `log(0)` çıkmamalı (Task 1 testi).
- 4'ten kısa ya da 4'ün katı olmayan temalar (2, 6 ölçü): ölçü sırası 4'e göre kalanla doğru dönmeli (Task 3'teki 2 ölçülük DP = ILP testi).
- Rest alanları olmayan eski bir `tables.json` `rest="none"` ile çalışmalı. `rest != "none"` ile açık bir hata vermeli (Task 1 testi).
- Rapor edilen skor, bağımsız olarak yeniden hesaplanan J ile eşit olmalı. Bu, `metrics.objective` sus terimini atlarsa yakalanır (Task 3'teki `assert_valid` testi).

---

### Task 1: q sayaçları ve `Tables.rest_term`

**Files:**
- Modify: `src/tables.py` (`Tables` dataclass, `count_tables`, `save`, `load`)
- Test: `tests/test_data.py`

**Interfaces:**
- Produces:
  - `PHRASE = 4` (modül sabiti)
  - `Tables.rest_ticks: np.ndarray | None = None` ve `Tables.off_ticks: np.ndarray | None = None`: şekil (PHRASE, Q). Satır = ilk tam ölçüden sayılan ölçü sırasının 4'e göre kalanı, sütun = ölçü içindeki konum. `off` = ON olmayan gözlenen kutular, `rest` = bunlardan hiçbir notanın çalmadığı kutular.
  - `Tables.q(pos: int, bar: int, rest: str) -> float`: `"phrase"` → hücre oranı, `"measure"` → satırlar toplanmış oran. Sonuç `RHYTHM_EPS` ile kırpılır.
  - `Tables.rest_term(kind: int, pos: int, bar: int, rest: str) -> float`: şunu döndürür:
    - `rest == "none"` ya da `kind == ON` ise 0.0,
    - HOLD için `log(1 − q)`,
    - REST için `log q`.

    `bar` temanın ölçü sırasıdır (`t // Q`). `kind` sabitleri `src.model` ile aynıdır: ON 0, HOLD 1, REST 2. Döngüsel importtan kaçınmak için tables.py'de yerel sabit olarak tanımlanır.
  - `rest != "none"` iken sayaçlar yoksa `ValueError("tables have no rest counts; rebuild with python -m src.data")`.

- [ ] **Step 1: Testleri yaz** (`tests/test_data.py`)

```python
def test_count_tables_rest_counts_without_pickup():
    tab = count_tables([("major", [60, 62])], [([[0, 4, 60], [8, 4, 62]], 0, 16)], alpha=0.1)
    assert tab.off_ticks[0].sum() == 14 and tab.rest_ticks[0].sum() == 8      # rests at 4-7, 12-15
    assert list(np.flatnonzero(tab.rest_ticks[0])) == [4, 5, 6, 7, 12, 13, 14, 15]
    assert tab.off_ticks[1:].sum() == 0

def test_count_tables_rest_counts_pickup_goes_to_last_phrase_row():
    tab = count_tables([("major", [60, 62])], [([[12, 4, 60], [16, 16, 62]], 12, 32)], alpha=0.1)
    assert list(np.flatnonzero(tab.off_ticks[3])) == [13, 14, 15]           # anacrusis measure -> row 3
    assert tab.rest_ticks.sum() == 0 and tab.off_ticks[0].sum() == 15         # first full measure -> row 0

def test_rest_term_values_and_pooling():
    tab = count_tables(..., ...)   # same data as the first test
    assert tab.rest_term(0, 4, 0, "phrase") == 0.0                            # ON
    assert tab.rest_term(2, 4, 0, "none") == 0.0
    assert tab.rest_term(2, 4, 0, "phrase") == pytest.approx(math.log(1 - 1e-6))  # q clipped at 1 - eps
    assert math.isfinite(tab.rest_term(1, 4, 0, "phrase"))                    # log(1 - q) at q = 1 - eps
    assert math.isfinite(tab.rest_term(2, 4, 2, "phrase"))                    # empty cell
    assert tab.q(4, 5, "phrase") == tab.q(4, 1, "phrase")                     # bar 5 -> row 1

def test_tables_roundtrip_keeps_rest_counts(tmp_path): ...   # save -> load, arrays equal

def test_tables_without_rest_counts():
    tab = Tables(55, 72, {...}, 0.1, onsets=np.ones(16), counted=np.full(16, 2.0))
    assert tab.rest_term(2, 3, 0, "none") == 0.0
    with pytest.raises(ValueError):
        tab.rest_term(2, 3, 0, "phrase")
```

- [ ] **Step 2: Çalıştır, kırmızı olsun.** `.venv/Scripts/python.exe -m pytest tests/test_data.py -k "rest" -v` → FAIL (alanlar yok).
- [ ] **Step 3: Uygula.**
  - `count_tables` her gözlenen t için kutuyu sınıflandırır: başlangıç → ON, bir notanın [s, s+dur) aralığında → HOLD, hiçbiri → REST. `row = (t // Q − first_full) % PHRASE`.
  - `save`/`load`: `"rest_ticks"` ve `"off_ticks"` int listeleri olarak yazılır. `load` alan yoksa `None` bırakır.
- [ ] **Step 4: Çalıştır, yeşil olsun.** Aynı komut → PASS. Sonra `tests/test_data.py` tümü → PASS.

### Task 2: `tables.json`'ı yeniden üret

**Files:**
- Modify (üretilen): `data/processed/tables.json`. `themes.json` ve `results/data_stats.csv` değişmemeli.

**Interfaces:**
- Consumes: Task 1'deki `count_tables`.
- Produces: `rest_ticks` ve `off_ticks` alanları olan `tables.json`.

- [ ] **Step 1:** Eski dosyanın kopyasını scratchpad'e al. `.venv/Scripts/python.exe -m src.data` çalıştır (yaklaşık 1 dakika).
- [ ] **Step 2: Doğrula.**
  - Eski altı alan yeni dosyada birebir eşit olmalı (küçük bir Python karşılaştırması).
  - `git diff --stat data/processed/themes.json results/data_stats.csv` boş çıkmalı.
  - Bilgi için yazdır: `q` toplam oranı yaklaşık 0.057, 4 satırın sus oranları ve 3. vuruş oranı. Bunlar kullanıcıya rapor edilecek.

### Task 3: Modele ve J'ye sus terimi

**Files:**
- Modify: `src/model.py` (`Config.rest`, `Config.__post_init__` doğrulaması, `_build_nodes`)
- Modify: `src/metrics.py:235-243` (`objective`) ve yeni `rest_regions`
- Test: `tests/test_solvers.py`, `tests/test_sampling.py`, `tests/test_metrics.py`

**Interfaces:**
- Consumes: `Tables.rest_term`.
- Produces:
  - `Config.rest: str = "none"`.
  - `_build_nodes` bütün t, s için `score[t] += cfg.w_R * tab.rest_term(kind, t % Q, t // Q, cfg.rest)` ekler. Uygulamada `kind_of` üzerinden vektörleştirilir.
  - `metrics.objective`'in R'si her kutu için aynı terimi içerir (`kind` adı `"ON"/"HOLD"/"REST"` → 0/1/2).
  - `metrics.rest_regions(mel: Decoded, Q: int = 16) -> dict[str, float]`. Anahtarlar `rest_share`, `rest_beat3` (konum 8–11), `rest_phrase_end` (`(t // Q) % 4 == 3` olan ölçüler), `rest_other` (geri kalan kutular). Her biri o bölgedeki REST oranıdır, bölge boşsa `nan`.

- [ ] **Step 1: Testleri yaz.**
  - `test_solvers.py::test_rest_none_keeps_node_scores`: `Config(K=8)` ile `node_score`, `np.where(kind_of == ON, log_r, log_not_r)` formülünden test içinde hesaplanan değere eşit (λ = 0, tema `THEMES[0]`).
  - `test_solvers.py::test_rest_model_breaks_hold_rest_tie`: `rest="phrase"` ile, ON zorunlu olmayan bir t'de aynı perdenin HOLD ve REST puanları farklı.
  - `test_solvers.py::test_dp_equals_ilp_rest`: `QUICK_THEMES` (2 ölçü), K ∈ {4, 8}, `rest ∈ {"measure", "phrase"}`. `dp.score == ilp.score` ve ikisi için de `assert_valid`.
  - `test_sampling.py`: `toy_tables` rastgele `rest_ticks`/`off_ticks` (şekil (4, q), rest ≤ off) da üretir. `EXACT_CASES`'e `(Config(K=3, lam=0.5, rest="phrase"), 1.0)` eklenir, id `"rest"`.
  - `test_metrics.py::test_rest_regions`: 2 ölçülük elle yazılmış bir melodide bölge oranları beklenen kesirler. Ayrıca `Config(rest="bogus")` → `ValueError`.
- [ ] **Step 2: Çalıştır, kırmızı olsun.** `.venv/Scripts/python.exe -m pytest tests/test_solvers.py tests/test_sampling.py tests/test_metrics.py -k "rest" -v` → FAIL.
- [ ] **Step 3: Uygula** (yukarıdaki arayüzlerle).
- [ ] **Step 4: Çalıştır, yeşil olsun.** Yukarıdaki komut → PASS. Sonra tüm hızlı test paketi: `.venv/Scripts/python.exe -m pytest -q` → hepsi PASS. Varsayılan sonuçların değişmediğinin kanıtı bu.

### Task 4: E7 deneyi

**Files:**
- Create: `experiments/e7_rests.py`
- Test: `tests/test_experiments.py` (`test_e7_runs_and_is_consistent`)

**Interfaces:**
- Consumes: `Config.rest`, `metrics.rest_regions`, E6'dan `quality`, `summarize`, `write_csv` ve renk sabitleri. Mümkün olduğunca import edilir, kopyalanmaz.
- Produces:
  - `run_theme(theme, tab=None, n=N_SAMPLES) -> list[dict]`. Satır yöntemleri:
    - `rest ∈ ("none", "measure", "phrase")` × {`dp`, `tau1`},
    - ve `theme` referansı.

    Yöntem adları `"<rest>/dp"` ve `"<rest>/tau1"`. Sütunlar E6'nın `quality` alanları, `rest_regions` alanları ve `problems`.
  - `main()`. `argparse` ile `--workers` ve `--themes` alır, E6 gibi `ProcessPoolExecutor` kullanır. Çıktılar `results/e7_rests.csv`, `results/e7_summary.csv`, `results/e7_table.md` ve `figures/e7_rests.png`. Şekilde iki panel var:
    - sus oranının bölgelere göre dağılımı (toplam / 3. vuruş / cümle sonu / diğer), üç ayar ve temalar yan yana;
    - nota süresi çeşitliliği ve Melody(varyasyon, tema).

    Şekilde başlık yazısı yok, makaleye uyumlu olsun diye.
  - Sabitler: `K, LAM, TAU, N_SAMPLES = 8, 0.0, 1.0, 100`, `RESTS = ("none", "measure", "phrase")`.

- [ ] **Step 1: Testi yaz.** E6 testinin kalıbıyla:
  - `run_theme(load_themes()[0].truncate(2), tab, n=20)`. Her satırda `problems == ""`.
  - `"none/tau1"` satırının `rest_share_mean` değeri, aynı tohumla E6'nın `run_theme(..., taus=(1.0,), n=20)` sonucundaki `tau1` ile birebir eşit.
  - `table_md` çıktısında "E7" geçiyor.
- [ ] **Step 2: Çalıştır, kırmızı olsun** → FAIL (modül yok).
- [ ] **Step 3: Uygula.** Her satırda E6'daki gibi kısıt, skor ve "DP'yi geçmez" kontrolleri yapılır.
- [ ] **Step 4: Çalıştır, yeşil olsun** → PASS. Sonra tüm hızlı paket → PASS.

### Task 5: E7'yi koştur ve sonucu oku

- [ ] **Step 1:** `.venv/Scripts/python.exe -m experiments.e7_rests` (40 tema, arka planda). Süre ölçülmediği için makinenin boş olması gerekmiyor.
- [ ] **Step 2: Doğrula.**
  - `none/tau1` sus oranı 0.2507 olmalı (E6 ile aynı tohum ve ayar).
  - `problems` sütunu boş olmalı.
- [ ] **Step 3:** Tabloyu ve şekli kullanıcıya sade Türkçe anlat:
  - sus oranı ve yerleri temalara yaklaştı mı,
  - A ile B arasındaki fark (cümle bilgisinin katkısı),
  - diğer ölçüler kötüleşti mi.

  Makaleye ekleme ve ana modele taşıma kararları kullanıcıya kalır.
