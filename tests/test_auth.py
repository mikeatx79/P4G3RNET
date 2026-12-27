from pagerbbs import auth


async def test_hash_and_verify():
    h, salt = await auth.hash_password("hunter2")
    assert h and salt
    assert await auth.verify_password("hunter2", h, salt) is True
    assert await auth.verify_password("wrong", h, salt) is False


def test_validate_handle():
    assert auth.validate_handle("neo") is None
    assert auth.validate_handle("a") is not None       # too short
    assert auth.validate_handle("sysop") is not None    # reserved
    assert auth.validate_handle("bad/name") is not None  # illegal char
