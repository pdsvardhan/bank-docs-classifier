from docsort.validators import (verhoeff_check_digit, verhoeff_valid, aadhaar_valid, gstin_valid,
                                pan_shape, ifsc_shape, find_aadhaar, find_gstin, find_pan, find_ifsc)


def test_verhoeff_known_values():
    assert verhoeff_check_digit("236") == 3
    assert verhoeff_check_digit("12345") == 1
    assert verhoeff_check_digit("142857") == 0
    assert verhoeff_valid("2363") and not verhoeff_valid("2364")


def test_verhoeff_catches_single_digit_errors_and_swaps():
    good = "23456789012" + str(verhoeff_check_digit("23456789012"))
    for i in range(len(good)):
        changed = good[:i] + str((int(good[i]) + 1) % 10) + good[i + 1:]
        assert not verhoeff_valid(changed)
    swapped = good[:3] + good[4] + good[3] + good[5:]
    assert swapped == good or not verhoeff_valid(swapped)


def test_aadhaar():
    body = "23456789012"
    good = body + str(verhoeff_check_digit(body))
    assert aadhaar_valid(good) and aadhaar_valid(f"{good[:4]} {good[4:8]} {good[8:]}")
    assert not aadhaar_valid(good[:-1] + str((int(good[-1]) + 1) % 10))
    low = "1" + good[1:11]
    assert not aadhaar_valid(low + str(verhoeff_check_digit(low)))    # may not start with 0 or 1
    assert not aadhaar_valid(good[:11])


def test_gstin():
    assert gstin_valid("27AAPFU0939F1ZV")
    assert not gstin_valid("27AAPFU0939F1ZX")
    assert not gstin_valid("27AAPFU0939F1Z")


def test_pan_and_ifsc_shapes():
    assert pan_shape("AAPFU0939F") and pan_shape("ABCPK1234L")
    assert not pan_shape("AAPXU0939F") and not pan_shape("AAPFU0939")
    assert ifsc_shape("SAHY0001234") and not ifsc_shape("SAHY1001234")


def test_find_in_running_text():
    body = "23456789012"
    aadhaar = body + str(verhoeff_check_digit(body))
    text = (f"Aadhaar: {aadhaar[:4]} {aadhaar[4:8]} {aadhaar[8:]}  phone 9876 5432 1098\n"
            "GSTIN 27AAPFU0939F1ZV PAN: AAPFU0939F IFSC-SAHY0001234")
    assert find_aadhaar(text) == [aadhaar]
    assert find_gstin(text) == ["27AAPFU0939F1ZV"]
    assert find_pan(text) == ["AAPFU0939F"]
    assert find_ifsc(text) == ["SAHY0001234"]
