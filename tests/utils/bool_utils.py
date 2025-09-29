from utils.bool_utils import is_truthy

def test_is_truthy():
    print("Testing is_truthy function")
    assert is_truthy(True) is True
    assert is_truthy(False) is False
    assert is_truthy(1) is True
    assert is_truthy(0) is False
    assert is_truthy("yes") is True
    assert is_truthy("no") is False
    assert is_truthy("  TRUE  ") is True
    assert is_truthy("  false  ") is False
    assert is_truthy(None) is False

    try:
        is_truthy("maybe")
    except ValueError as e:
        assert str(e) == "invalid truth value 'maybe'"
        
    print("All tests passed.")

if __name__ == "__main__":
    test_is_truthy()    
