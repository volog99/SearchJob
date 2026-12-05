# Test instabili

Annotati da `scripts/unisci-tappa.sh` quando un solo controllo è rosso e il suo rilancio (uno solo) è verde.
Un test che compare la seconda volta va nel piano di stabilità. La causa si scrive a mano quando è nota.

| Test | Date | Controlli | Causa |
|---|---|---|---|
| tests/catalog/test_user_sites.py::test_page_and_reason_are_optional_and_saved_only_when_present | 05/12/2026 | Backend, tipi, lint e build (windows-latest) | non nota (PR #78, run 47502174105 tentativo 1) |
| tests/documents/test_ingest.py::test_image_without_tesseract_marks_da_verificare | 05/12/2026 | Backend, tipi, lint e build (windows-latest) | database dei test condiviso tra file; corretta in P4-bis (`errori-P4bis.md`, voce 4) |
