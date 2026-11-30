import pytest

from corpusgen.tags import TAG_GROUPS, check_tags, group_of


def test_known_tags_pass():
    check_tags(["poor", "lang:hi", "off:form16", "form:xlsx", "source:public"])


def test_unknown_tags_are_named():
    with pytest.raises(ValueError, match="Poor"):
        check_tags(["Poor", "poor"])


def test_every_plan_1_tag_is_in_the_vocabulary():
    plan_1 = ["form:typed_pdf", "form:scanned_pdf", "form:jpg", "form:tiff", "form:png", "poor", "turned",
              "wrong_extension", "locked", "damaged", "empty", "copy", "name:informative", "name:misleading",
              "name:uninformative", "source:readymade"]
    check_tags(plan_1)


def test_group_of():
    assert group_of("glare") == "hard_to_read" and group_of("several:loan_file") == "several"
    assert set(TAG_GROUPS) >= {"cannot_open", "text_traps", "lookalike", "id_role", "off_list", "size"}


def test_the_pipeline_side_rule_gives_every_tag_its_group():
    from docsort.truth import tag_group
    for group, tags in TAG_GROUPS.items():
        for tag in tags:
            assert tag_group(tag) == group, tag
    assert tag_group("something:else") == "" and tag_group("off:new_kind") == "off_list"


def test_language_tags_separate_indian_language_files_from_bilingual_ones():
    from corpusgen.tags import language_tags
    assert language_tags("hi") == ["lang:hi"] and language_tags("ta") == ["lang:ta"]
    assert language_tags("hi+en") == ["bilingual"] and language_tags("mr+en") == ["bilingual"]
    assert language_tags("en") == []
    assert language_tags("hi+en", kind="aadhaar") == []          # every such card is bilingual; the kind says it
