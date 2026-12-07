# diminution-optimization

Kısıtlı süsleme varyasyonu (diminution) üretimi — CSE 5013 dönem projesi.

Monofonik bir temadan, neural network kullanmadan, süsleme varyasyonu üretilir. Temanın güçlü vuruşlarındaki notalar (iskelet) korunur, aradaki tick'ler optimizasyonla (DP / Viterbi, sayaçlı DP, ILP) doldurulur. Ayrıntılı formülasyon: [docs/formulasyon.md](docs/formulasyon.md).

## Gereksinimler

- **Python 3.11 veya üstü** (3.11, 3.12, 3.13 desteklenir)
- git

Ek veri indirmeye gerek yok: kullanılan korpus (Essen halk şarkıları, Bach koralleri) music21 paketiyle birlikte gelir. ILP çözücüsü (SCIP) OR-Tools paketinin içindedir.

## Kurulum

### Windows (PowerShell)

```powershell
git clone https://github.com/akinnUgur/diminution-optimization.git
cd diminution-optimization
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

> PowerShell betik çalıştırmaya izin vermezse: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` ya da aktive etmeden doğrudan `.\.venv\Scripts\python.exe -m pytest` kullanın.

### Linux / macOS

```bash
git clone https://github.com/akinnUgur/diminution-optimization.git
cd diminution-optimization
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Testler

```bash
python -m pytest
```

Yaklaşık 2 dakika sürer. Bütün testlerin geçmesi gerekir. Kapsam:

- ortam (Python sürümü, bağımlılıklar, SCIP çözücüsü, music21 korpusu)
- veri işleme (anacrusis hizalama, bağlar, tablolar)
- Melody metriği
- spec bölüm 6'daki doğrulamalar: DP = ILP, kaba kuvvet, bağımsız kısıt denetleyici, bağımsız puan denetleyici, greedy/örnekler ≤ DP

Çıktıdaki **160 "skipped" test normaldir:** bunlar her test temasında tam DP = ILP kontrolü yapan yavaş testlerdir. İki yolla çalıştırılabilir:

```bash
python -m experiments.verify_dp_ilp          # paralel, ~5-10 dk, sonuç: results/verify_dp_ilp_lam0.csv
python -m pytest --runslow                   # aynı kontrol, sıralı, ~5 dk
```

## Veri

İşlenmiş veri repoda hazır gelir (`data/processed/tables.json`, `data/processed/themes.json`, `results/data_stats.csv`), korpusu yeniden işlemek gerekmez. Baştan üretmek için (birkaç dakika sürer):

```bash
python -m src.data
```

## Deneyler

Her deney `results/` altına ham CSV, `figures/` altına grafik yazar. Sonuçlar repoda hazır gelir.

```bash
python -m experiments.e0_ablation    # E0: G1 olmadan nota yoğunluğu (~10 sn)
python -m experiments.e1_lambda      # E1: λ taraması (~15 sn; --midi ile out/e1/ altına örnek MIDI)
python -m experiments.e1_lambda --match sounding   # E'nin ilk tanımıyla (ablasyon): results/e1_v1/, figures/e1_v1_*.png
python -m experiments.e2_methods     # E2: yöntem kıyası, 320 durum, 5 tekrar (~1 sa; tablo: results/e2_table.md)
python -m experiments.e3_scaling     # E3: ölçeklenme, DP vs ILP, uzunluk ve perde aralığı (~40 dk; tablo: results/e3_table.md)
python -m experiments.e4_style       # E4: stil testi, Essen tabloları Bach sopranolarında (~10 sn; tablo: results/e4_table.md)
python -m experiments.e5_showcase    # E5: vitrin, Twinkle Twinkle (MIDI: results/e5_midi/, şekil: figures/e5_twinkle.png)
python -m experiments.e6_tau         # E6: kesin örneklemede sıcaklık τ taraması (~20 sn; tablo: results/e6_table.md)
```

E2 ve E3 süre ölçtüğü için makinede başka hiçbir iş çalışmıyorken ve tek başına çalıştırılmalı.

## Makale ve grafik özet

- Makale (IEEE konferans formatı, 8 sayfa): [paper/main.pdf](paper/main.pdf), kaynak dosyaları `paper/` altında (`main.tex`, `sections/`, `refs.bib`, `figures/`).
- Grafik özet: [figures/graphical_abstract.png](figures/graphical_abstract.png)

Makaledeki her sayı ve şekil yukarıdaki deney scriptlerinin çıktısıdır (`results/`, `figures/`). Grafik özeti yeniden üretmek için (E6 sonuçlarını okur, birkaç saniye):

```bash
python -m experiments.graphical_abstract
```

Makaleyi derlemek için (pdfLaTeX + BibTeX, ör. MiKTeX ya da TeX Live), `paper/` klasöründe:

```bash
pdflatex main.tex
bibtex main
pdflatex main.tex
pdflatex main.tex
```

Makaledeki şekiller `figures/` altındaki dosyaların kopyasıdır (`paper/figures/`); bir deneyi yeniden çalıştırırsanız ilgili PNG'yi oraya da kopyalayın.

## Dinleme sayfası

`listen/index.html` dosyasını tarayıcıda açın (çift tıklamak yeterli, sunucu ya da internet gerekmez). Tema ile varyasyonu dinleyebilir, yöntem (DP, kesin örnekleme, greedy, yerel normalizasyonlu örnekleme, rastgele, DP-yerel), K, λ ve kesin örneklemede sıcaklık τ seçebilir, çeşitlilik ölçülerini temanınkilerle kıyaslayabilir, piano roll'da izleyebilirsiniz. Ses tarayıcıda basit bir sentezleyiciyle çalınır.

Sayfanın verisi (`listen/data.js`) repoda hazır gelir. Baştan üretmek için (12 çekirdekte ~5 dk):

```bash
python -m experiments.build_listening
```

## Kullanım örneği

```python
from src.data import load_themes
from src.tables import Tables
from src.model import Config, Problem
from src.dp import solve_dp
from src.ilp import solve_ilp
from src.render import write_midi, piano_roll

theme = load_themes("essen_test")[0]            # 40 Essen test temasından biri
prob = Problem(theme, Tables.load(), Config(K=8, lam=-1.0))
sol = solve_dp(prob)                             # sayaçlı DP (kesin)
print(sol.score, solve_ilp(prob).score)          # ILP aynı optimumu verir
from src.sampling import sample_exact
samples = sample_exact(prob, tau=1.0, n=10)      # kesin örnekleme; tau küçüldükçe optimuma yaklaşır
mel = prob.decode(sol.states)                    # [(midi_perde, "ON"|"HOLD"|"REST"), ...]
write_midi(mel, theme, "out/variation.mid", accompaniment=True)
piano_roll(theme, mel, "out/variation.png")
```

## Repo yapısı

```
src/
  config.py      # sabitler, seed, yollar
  data.py        # korpus okuma, filtreler, transpozisyon, ızgara, bölme
  tables.py      # perde bigram (majör/minör) + ritim tablosu
  model.py       # P, S, iskelet, geçiş/düğüm puanları, kısıtlar
  dp.py          # DP-yerel (Viterbi), sayaçlı DP
  ilp.py         # OR-Tools / SCIP modeli
  baselines.py   # ulaşılabilirlik tablosu, greedy, rastgele, yerel normalizasyonlu (yaklaşık) örnekleme
  sampling.py    # kesin kısıtlı örnekleme (sıcaklık τ), sayaçlı DP kafesi üzerinde
  timing.py      # süre ölçümü (duvar saati + CPU), Windows güç kısıtlamasını kapatma
  metrics.py     # Melody benzerliği, müzikalite, eşleşme, çeşitlilik ölçüleri, kısıt/puan denetleyici
  render.py      # MIDI, eşlik, piano roll
  showcase.py    # elle girilmiş vitrin temaları (Twinkle Twinkle = Mozart K. 265 teması)
listen/          # dinleme sayfası (index.html, data.js)
experiments/     # deney scriptleri (verify_dp_ilp.py, e0_ablation.py … e6_tau.py, build_listening.py, graphical_abstract.py)
tests/           # pytest testleri
data/processed/  # işlenmiş veri (tablolar, test temaları)
results/         # ham sonuçlar (CSV)
figures/         # makale grafikleri
paper/           # makale (main.tex, sections/, refs.bib, figures/, main.pdf)
docs/            # formulasyon.md (spec), uygulama_notlari.md
```
