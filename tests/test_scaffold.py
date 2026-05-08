def test_package_is_importable() -> None:
    import generic_agent

    assert generic_agent.__all__ == []
