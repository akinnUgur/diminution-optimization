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

## Kurulumu doğrulama

```bash
python -m pytest
```

Bütün testler yeşil olmalı (Python sürümü, bağımlılıklar, SCIP çözücüsü ve music21 korpusu kontrol edilir).

## Repo yapısı

```
src/           # kaynak kod (data, tables, model, dp, ilp, baselines, metrics, render)
experiments/   # E0–E5 deney scriptleri
tests/         # pytest testleri
results/       # deneylerin ham sonuçları (CSV)
figures/       # makale grafikleri
paper/         # makale
docs/          # formülasyon / spec
```
