from mark_document.domain.models import RepertorioRow
from mark_document.domain.rules import validate_row


def make_row(**kwargs) -> RepertorioRow:
    base = dict(num_rep="87623", proto_ini=57228, proto_fin=57327)
    base.update(kwargs)
    return RepertorioRow(**base)


def test_valid_row_has_no_issues():
    assert validate_row(make_row(num_docs=100)) == []


def test_protocol_count_over_100_is_error():
    issues = validate_row(make_row(proto_ini=1, proto_fin=101))
    assert any(i.level == "error" for i in issues)


def test_num_docs_mismatch_is_warning_not_error():
    issues = validate_row(make_row(num_docs=57))
    assert [i.level for i in issues] == ["warning"]


def test_proto_fin_below_ini_is_error():
    issues = validate_row(make_row(proto_ini=100, proto_fin=99))
    assert issues and issues[0].level == "error"


def test_non_correlative_repertorios_are_allowed():
    # 87624 -> 87628 gap is valid: operators take repertorios concurrently.
    first = make_row(num_rep="87624", num_docs=100)
    second = make_row(num_rep="87628", num_docs=100)
    assert validate_row(first) == []
    assert validate_row(second) == []
