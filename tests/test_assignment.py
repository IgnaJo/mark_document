from pathlib import Path

from mark_document.domain.models import FolderGroup, RepertorioRow
from mark_document.services.assignment import build_assignments
from mark_document.services.discovery import match_repertorio


def row(num_rep, ini, fin):
    return RepertorioRow(num_rep=num_rep, proto_ini=ini, proto_fin=fin)


def test_match_repertorio_by_digits_in_folder_name():
    rows = [row("87623", 57228, 57327), row("87624", 57328, 57427)]
    matched = match_repertorio("Nº Repertorio 87624 - Protocolizados 57328 - 57427", rows)
    assert matched is not None and matched.num_rep == "87624"


def test_match_repertorio_by_p_position():
    rows = [row("100128", 195472, 195571), row("100129", 195572, 195671)]
    assert match_repertorio("P1", rows).num_rep == "100128"
    assert match_repertorio("P2 - Protocolizados", rows).num_rep == "100129"
    assert match_repertorio("P3", rows) is None


def test_assignments_are_prefilled_in_order(tmp_path):
    pdfs = [tmp_path / f"{i}.pdf" for i in range(3)]
    group = FolderGroup(folder=tmp_path / "87623", pdfs=pdfs, row=row("87623", 100, 102))
    assignments, issues = build_assignments([group], [group.row])
    assert [a.proto for a in assignments] == [100, 101, 102]
    assert all(a.is_ready for a in assignments)
    assert issues == []


def test_extra_pdfs_become_errors(tmp_path):
    pdfs = [tmp_path / f"{i}.pdf" for i in range(4)]
    group = FolderGroup(folder=tmp_path / "87623", pdfs=pdfs, row=row("87623", 100, 102))
    assignments, issues = build_assignments([group], [group.row])
    assert sum(a.status == "error" for a in assignments) == 1
    assert any(i.level == "error" for i in issues)


def test_missing_pdfs_warn(tmp_path):
    pdfs = [tmp_path / "a.pdf"]
    group = FolderGroup(folder=tmp_path / "87623", pdfs=pdfs, row=row("87623", 100, 102))
    _, issues = build_assignments([group], [group.row])
    assert any(i.level == "warning" and "faltan" in i.message for i in issues)
