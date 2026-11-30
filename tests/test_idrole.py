import pytest

from docsort.idrole import defaults_from_pilot, folder_of, name_hint, resolve_roles, side_hint
from docsort.taxonomy import DocType as T

ID, ADDRESS = T.PROOF_OF_IDENTITY, T.PROOF_OF_ADDRESS
FRONT = "Government of India  Rahul Verma  DOB: 12/04/1988  Male  XXXX XXXX 4821"
BACK = "Unique Identification Authority of India  Address: S/O Mohan Verma, 14 Lake Road, Indore 452001"
NOTHING = "Government of India XXXX XXXX 4821"               # too little was read to tell the side
DEFAULTS = {"aadhaar": ADDRESS, "passport": ID, "driving_licence": ADDRESS}


# ---- the hints, one at a time ----
@pytest.mark.parametrize("key,expected", [
    ("applications/A1/id_proof_aadhaar.jpg", ID), ("applications/A1/identity_proof.pdf", ID),
    ("uploads/2023/04/kyc_poi_0042.jpg", ID), ("applications/A1/ID Proof.pdf", ID),
    ("applications/A1/address_proof_aadhaar.jpg", ADDRESS), ("applications/A1/kyc_poa_0042.png", ADDRESS),
    ("uploads/2023/04/Address Proof (2).pdf", ADDRESS),
    ("applications/A1/aadhaar_0042.jpg", None), ("applications/A1/IMG_2131.jpg", None),
    ("applications/A1/paid_invoice.pdf", None),                     # "id" inside another word is not a hint
    ("applications/A1/id_and_address_proof.pdf", None),             # says both, so it says nothing
    ("applications/identity/scan.jpg", None),                       # the folder's name is not the file's
])
def test_words_in_the_file_name(key, expected):
    assert name_hint(key) is expected


def test_which_side_shows():
    assert side_hint(BACK, "aadhaar") is ADDRESS
    assert side_hint(FRONT, "aadhaar") is ID
    assert side_hint(FRONT + " " + BACK, "aadhaar") is ADDRESS          # both sides on one page: the address is there
    assert side_hint("भारत सरकार  जन्म तिथि: 12/04/1988  पुरुष", "aadhaar") is ID
    assert side_hint("पता: 14 लेक रोड, इंदौर", "aadhaar") is ADDRESS
    assert side_hint(NOTHING, "aadhaar") is None
    assert side_hint("REPUBLIC OF INDIA Passport No. Nationality INDIAN Date of Birth 12/04/1988", "passport") is ID
    assert side_hint("Name of Father  Name of Mother  Address  14 Lake Road Indore  File No.", "passport") is ADDRESS
    assert side_hint(BACK, "driving_licence") is None         # a licence shows its photo and address on one face


def test_a_scanner_batch_is_not_a_folder():
    assert folder_of("scans/2024-03-01/batch_07/SCN_0042.pdf") is None
    assert folder_of("applications/APP00021/IMG_1.jpg") == "applications/APP00021"
    assert folder_of("uploads/2023/04/aadhaar.jpg") is None and folder_of("aadhaar.jpg") is None


def test_the_default_is_the_more_common_role_in_the_pilot():
    pilot = [("aadhaar", ADDRESS)] * 7 + [("aadhaar", ID)] * 3 + [("passport", ID)]
    assert defaults_from_pilot(pilot) == {"aadhaar": ADDRESS, "passport": ID, "driving_licence": ADDRESS}
    assert defaults_from_pilot([]) == {"aadhaar": ADDRESS, "passport": ADDRESS, "driving_licence": ADDRESS}
    assert defaults_from_pilot([("passport", ID), ("passport", ADDRESS)])["passport"] is ADDRESS     # a tie: address


# ---- the order ----
def test_the_file_name_decides_first():
    out = resolve_roles({"applications/A1/address_proof_aadhaar.jpg": ("aadhaar", FRONT)},
                        {"applications/A1/pan_card.jpg": ADDRESS}, {"aadhaar": ID})
    assert out["applications/A1/address_proof_aadhaar.jpg"] == (ADDRESS, "name")


def test_a_pan_in_the_same_folder_makes_the_other_document_the_address_proof():
    out = resolve_roles({"applications/A1/IMG_1.jpg": ("aadhaar", FRONT)},
                        {"applications/A1/pan_card.jpg": ID, "applications/A2/voter.jpg": ADDRESS,
                         "applications/A1/statement.pdf": T.BANK_STATEMENT}, {"aadhaar": ID})
    assert out["applications/A1/IMG_1.jpg"] == (ADDRESS, "context")           # against its side and the default


def test_a_voter_id_in_the_same_folder_makes_the_other_document_the_identity_proof():
    out = resolve_roles({"applications/A1/IMG_1.jpg": ("passport", BACK)},
                        {"applications/A1/epic_card.jpg": ADDRESS}, DEFAULTS)
    assert out["applications/A1/IMG_1.jpg"] == (ID, "context")


def test_a_folder_that_already_holds_both_proofs_says_nothing():
    out = resolve_roles({"applications/A1/IMG_1.jpg": ("aadhaar", BACK)},
                        {"applications/A1/pan.jpg": ID, "applications/A1/voter.jpg": ADDRESS}, {"aadhaar": ID})
    assert out["applications/A1/IMG_1.jpg"] == (ADDRESS, "side")


def test_the_address_side_means_address_and_the_photo_side_identity():
    out = resolve_roles({"scans/2024-03-01/batch_07/SCN_0001.pdf": ("aadhaar", BACK),
                         "scans/2024-03-01/batch_07/SCN_0002.pdf": ("aadhaar", FRONT)},
                        {"scans/2024-03-01/batch_07/SCN_0003.pdf": ID}, {"aadhaar": ADDRESS})
    assert out["scans/2024-03-01/batch_07/SCN_0001.pdf"] == (ADDRESS, "side")
    assert out["scans/2024-03-01/batch_07/SCN_0002.pdf"] == (ID, "side")      # a scanner batch is no context


def test_with_nothing_else_the_pilots_default_decides():
    out = resolve_roles({"uploads/2023/04/doc_00012.pdf": ("passport", NOTHING),
                         "uploads/2023/04/doc_00013.pdf": ("aadhaar", NOTHING)}, {}, DEFAULTS)
    assert out == {"uploads/2023/04/doc_00012.pdf": (ID, "default"), "uploads/2023/04/doc_00013.pdf": (ADDRESS, "default")}


def test_two_id_documents_in_one_folder_take_one_role_each():
    # Neither file name helps and no other proof is in the folder. The one whose side shows is
    # decided first; the other is then the proof the folder still lacks.
    out = resolve_roles({"applications/A1/IMG_1.jpg": ("aadhaar", NOTHING),
                         "applications/A1/IMG_2.jpg": ("passport", BACK)}, {}, DEFAULTS)
    assert out == {"applications/A1/IMG_2.jpg": (ADDRESS, "side"), "applications/A1/IMG_1.jpg": (ID, "context")}


def test_two_copies_of_one_aadhaar_are_each_decided_from_their_own_folder():
    out = resolve_roles({"applications/A1/aadhaar.jpg": ("aadhaar", BACK),
                         "applications/A2/aadhaar.jpg": ("aadhaar", BACK)},
                        {"applications/A1/pan.jpg": ID, "applications/A2/voter_id.jpg": ADDRESS}, DEFAULTS)
    assert out["applications/A1/aadhaar.jpg"] == (ADDRESS, "context")
    assert out["applications/A2/aadhaar.jpg"] == (ID, "context")


def test_the_same_aadhaar_given_as_both_proofs_in_one_folder_gets_both_roles():
    out = resolve_roles({"applications/A1/id_proof_aadhaar.jpg": ("aadhaar", BACK),
                         "applications/A1/IMG_7.jpg": ("aadhaar", BACK)}, {}, DEFAULTS)
    assert out == {"applications/A1/id_proof_aadhaar.jpg": (ID, "name"), "applications/A1/IMG_7.jpg": (ADDRESS, "context")}


def test_a_pan_is_always_identity_and_a_voter_id_always_address():
    out = resolve_roles({"applications/A1/address_proof.jpg": ("pan", NOTHING),
                         "uploads/2023/04/id_proof.jpg": ("voter_id", NOTHING)}, {}, DEFAULTS)
    assert out == {"applications/A1/address_proof.jpg": (ID, "kind"), "uploads/2023/04/id_proof.jpg": (ADDRESS, "kind")}


def test_every_pending_file_gets_a_role_and_how_it_was_decided():
    pending = {f"uploads/2023/04/doc_{i:05d}.pdf": (kind, text) for i, (kind, text) in enumerate(
        [("aadhaar", FRONT), ("aadhaar", BACK), ("passport", NOTHING), ("driving_licence", ""), ("mystery", "")])}
    out = resolve_roles(pending, {}, DEFAULTS)
    assert set(out) == set(pending)
    assert all(role in (ID, ADDRESS) and how in ("name", "context", "side", "default", "kind") for role, how in out.values())
    assert out["uploads/2023/04/doc_00004.pdf"] == (ADDRESS, "default")        # a kind the pilot never saw


def test_a_pending_files_own_earlier_label_is_not_its_context():
    # The pilot may have labelled this very file. That label is what is being decided, not evidence for it.
    out = resolve_roles({"applications/A1/IMG_1.jpg": ("aadhaar", BACK)},
                        {"applications/A1/IMG_1.jpg": ADDRESS}, {"aadhaar": ID})
    assert out["applications/A1/IMG_1.jpg"] == (ADDRESS, "side")           # not "context", which would say identity
