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
python -m pytest --runslow                   # aynı kontrol, sıralı, daha uzun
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
  baselines.py   # ulaşılabilirlik tablosu, greedy, rastgele, Markov örnekleme
  metrics.py     # Melody benzerliği, müzikalite, eşleşme, kısıt/puan denetleyici
  render.py      # MIDI, eşlik, piano roll
experiments/     # deney scriptleri (verify_dp_ilp.py, e0_ablation.py, e1_lambda.py; E2–E5)
tests/           # pytest testleri
data/processed/  # işlenmiş veri (tablolar, test temaları)
results/         # ham sonuçlar (CSV)
figures/         # makale grafikleri
paper/           # makale
docs/            # formulasyon.md (spec), uygulama_notlari.md
```
