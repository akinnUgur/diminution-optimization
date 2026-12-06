"""Ortam kontrolü: bağımlılıklar, SCIP çözücüsü ve music21 korpusu hazır mı?"""

import sys


def test_python_version():
    assert sys.version_info >= (3, 11), "Python 3.11+ gerekli"


def test_imports():
    import matplotlib
    import music21  # noqa: F401
    import numpy  # noqa: F401
    import ortools  # noqa: F401

    matplotlib.use("Agg")
    import matplotlib.pyplot  # noqa: F401


def test_scip_solver_available():
    from ortools.linear_solver import pywraplp

    solver = pywraplp.Solver.CreateSolver("SCIP")
    assert solver is not None, "OR-Tools SCIP backend bulunamadı"


def test_music21_corpus_available():
    from music21 import corpus

    assert len(corpus.getComposer("essenFolksong")) > 0, "Essen koleksiyonu yok"
    assert len(corpus.getComposer("bach")) > 0, "Bach koralleri yok"


def test_src_package_importable():
    import src  # noqa: F401
