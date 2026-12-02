"""The Firestore emulator the tests run against: reachable, and wiped between tests."""


def test_emulator_round_trip(fs):
    fs.collection("t").document("x").set({"a": 1})
    assert fs.collection("t").document("x").get().to_dict() == {"a": 1}


def test_each_test_starts_empty(fs):
    assert list(fs.collection("t").stream()) == []
