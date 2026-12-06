# Adattato da mrzmini 0.3.3 (PyPI, MIT, copiato il 2026-11-08; licenza e origine in third_party/mrzmini/LICENSE
# e SOURCE.md; il sorgente originale è nella storia di git) — porting di PassportEye
'''
mrzmini: a minimal-footprint reimplementation of PassportEye's MRZ
detection and reading pipeline.

Only depends on numpy + Pillow (plus the external ``tesseract`` binary for OCR).
The public interface mirrors PassportEye:

    from mrzmini import read_mrz
    mrz = read_mrz('passport.jpg')
    print(mrz.to_dict())

Original algorithm and code: Konstantin Tretyakov, PassportEye (MIT License).
'''
from .image import ROTATED_VIEWS, MRZPipeline, MRZResult, read_mrz, read_mrz_detailed
from .text import MRZ, looks_like_cni_fr

__all__ = ['read_mrz', 'read_mrz_detailed', 'MRZResult', 'ROTATED_VIEWS', 'MRZ', 'MRZPipeline', 'looks_like_cni_fr']
