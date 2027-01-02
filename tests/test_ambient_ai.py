from axersa.ambient_ai import parse_ambient_event


def test_local_parser_classifies_meal_without_external_processing():
    result = parse_ambient_event(
        "I logged breakfast at 8 AM.",
        api_key="must-not-be-used",
        allow_external_processing=False,
    )
    assert result.category == "meal"
    assert result.parser == "local_rules"
    assert result.needs_review is False


def test_local_parser_marks_ambiguous_context_for_review():
    result = parse_ambient_event("Had a busy day and went for a walk.")
    assert result.category == "context"
    assert result.needs_review is True


def test_remote_processing_is_opt_in_and_missing_key_uses_local_parser():
    result = parse_ambient_event(
        "I completed a workout.",
        api_key=None,
        allow_external_processing=True,
    )
    assert result.category == "exercise"
    assert result.parser == "local_rules"


def test_blank_text_is_rejected():
    try:
        parse_ambient_event("   ")
    except ValueError as exc:
        assert "blank" in str(exc)
    else:
        raise AssertionError("blank text must be rejected")
