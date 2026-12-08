"""Ruoli in ordine con nomi e gruppi comprensibili (spec Selezione rapida §7.1)."""

from searchjob.ai import roles

GROUPS = ["Profilo e CV", "Annunci", "Candidature", "Assistente"]


def test_every_role_has_italian_label_and_group() -> None:
    ordered = roles.ordered_roles()
    names = [r.name for r in ordered]
    assert len(names) == 24 and "mappatore_campi" in names and "selezionatore" in names and "lettore_contratto" in names and "reputazione_soggetto" in names and "revisore_linkedin" in names and "consigliere" in names and "lettore_foto" in names and "rafforza_cv" in names and "esploratore" in names and "correttore" in names and "indagatore" in names
    for spec in ordered:
        assert spec.label and spec.label != spec.name and "_" not in spec.label
        assert spec.group in GROUPS
    groups = list(dict.fromkeys(r.group for r in ordered))
    assert groups == GROUPS
    assert names[:4] == ["analista_documenti", "lettore_foto", "revisore", "redattore_cv"]
    assert names[-1] == "assistente"


def test_role_without_label_falls_back_to_readable_name(tmp_path) -> None:  # type: ignore[no-untyped-def]
    base = tmp_path / "nuovo_ruolo"
    base.mkdir()
    (base / "role.yaml").write_text("name: nuovo_ruolo\nrequirements: {category: estrazione}\n", encoding="utf-8")
    (base / "system.md").write_text("x", encoding="utf-8")
    spec = roles.load_role("nuovo_ruolo", tmp_path)
    assert spec.label == "Nuovo ruolo" and spec.group == "Altri" and spec.output_schema == {}


def test_developer_mode_is_not_a_configurable_role() -> None:
    """La modalità sviluppatore usa l'SDK di Claude e non `model_chain`: una scelta di modello non avrebbe effetto."""
    assert "sviluppatore" not in roles.list_roles()
    assert (roles.ROLES_DIR / "sviluppatore" / "system.md").exists()  # il prompt resta, lo usa devmode
