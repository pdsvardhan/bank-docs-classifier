import random
from collections import Counter
from datetime import timedelta

from corpusgen.apps import ADDRESS_SHARES, IDENTITY_SHARES, PLACE_SHARES, make_applications, name_for, place_key
from docsort.taxonomy import DocType as T


def test_id_and_place_shares_follow_the_settings():
    apps = make_applications(2000, random.Random(1))
    for attribute, shares in (("identity_kind", IDENTITY_SHARES), ("address_kind", ADDRESS_SHARES),
                              ("place", PLACE_SHARES)):
        seen = Counter(getattr(a, attribute) for a in apps)
        for value, share in shares.items():
            assert abs(seen[value] / len(apps) - share) <= 0.03, (attribute, value)


def test_identity_and_address_differ_except_the_both_roles_case():
    apps = make_applications(2000, random.Random(2))
    same = [a for a in apps if a.identity_kind == a.address_kind]
    assert all(a.identity_kind == "aadhaar" and a.same_doc_both_roles for a in same)
    assert 0 < len(same) <= 0.03 * len(apps)


def test_keys_follow_where_the_application_landed():
    rng = random.Random(3)
    apps = make_applications(50, rng)
    keys = {a.place: place_key(a, "pan_card.jpg", ".jpg", rng) for a in apps}
    assert keys["folder"].startswith("applications/") and keys["folder"].endswith("/pan_card.jpg")
    assert keys["scanner"].startswith("scans/") and "/batch_" in keys["scanner"] and "/SCN_" in keys["scanner"]
    assert keys["flat"].startswith("uploads/")


def test_upload_times_of_one_application_fall_within_half_an_hour():
    rng = random.Random(4)
    app = make_applications(5, rng)[0]
    times = [app.upload_time(rng) for _ in range(20)]
    assert max(times) - min(times) <= timedelta(minutes=30)


def test_names_by_kind():
    rng = random.Random(5)
    assert name_for("informative", T.BANK_STATEMENT, "bank_statement", ".pdf", rng, role="")[0].endswith(".pdf")
    misleading = name_for("misleading", T.SALARY_SLIP, "salary_slip", ".pdf", rng, role="")[0]
    assert "salary" not in misleading.lower() and "pay" not in misleading.lower()
    role_name = {name_for("informative", T.PROOF_OF_ADDRESS, "aadhaar", ".jpg", random.Random(s), role="address")[0]
                 for s in range(30)}
    assert any("address" in n for n in role_name) and any("aadhaar" in n for n in role_name)


# ---- names: the kind actually used, type fallbacks, no endless clashes ----
from corpusgen.apps import place_named


def test_name_for_reports_the_kind_of_name_it_gave():
    rng = random.Random(6)
    name, actual = name_for("informative", T.LEGAL_CONTRACT, "nda", ".pdf", rng)        # a public-document kind
    assert actual == "informative" and any(w in name for w in ("agreement", "contract"))
    name, actual = name_for("informative", T.PROOF_OF_IDENTITY, "", ".jpg", rng)        # no table, no role
    assert actual == "uninformative"
    assert name_for("uninformative", T.ITR, "itr", ".pdf", rng)[1] == "uninformative"
    assert name_for("misleading", T.ITR, "itr", ".pdf", rng)[1] == "misleading"


def test_a_misleading_name_never_names_the_files_own_type():
    for seed in range(200):
        name, _ = name_for("misleading", T.BANK_STATEMENT, "bank_statement", ".pdf", random.Random(seed))
        assert not any(w in name.lower() for w in ("statement", "stmt", "passbook")) or "card" in name.lower() \
            or "cc_" in name.lower(), name
        name, _ = name_for("misleading", T.PROOF_OF_IDENTITY, "aadhaar", ".jpg", random.Random(seed), role="identity")
        assert not any(w in name.lower() for w in ("pan", "aadha", "passport", "driving", "dl_")), name


def test_clashing_fixed_names_get_a_numbered_suffix_and_never_loop():
    rng = random.Random(7)
    app = next(a for a in make_applications(40, rng) if a.place == "folder")
    used: set[str] = set()
    keys = [place_named(app, "informative", T.NONE, "ration_card", ".pdf", "", app.when, used, rng)[0]
            for _ in range(6)]
    assert len(set(keys)) == 6 and keys[0].endswith("/ration_card.pdf")
    assert any("(" in key for key in keys[1:])


def test_scanner_batches_always_give_uninformative_names():
    rng = random.Random(8)
    app = next(a for a in make_applications(40, rng) if a.place == "scanner")
    key, actual = place_named(app, "informative", T.ITR, "itr", ".pdf", "", app.when, set(), rng)
    assert actual == "uninformative" and "/SCN_" in key
