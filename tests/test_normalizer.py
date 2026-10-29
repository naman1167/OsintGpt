from app.normalizers.username import extract_username, generate_variants, normalize_general_input


def test_extract_username() -> None:
    assert extract_username("@Example_User") == "Example_User"
    assert extract_username("  @example_user  ") == "example_user"
    assert extract_username("https://instagram.com/example_user/") == "example_user"
    assert extract_username("instagram.com/example.user?igsh=123") == "example.user"
    assert extract_username("https://instagram.com/p/C_abc_xyz/") == "C_abc_xyz"


def test_normalize_general_input() -> None:
    assert normalize_general_input("email", "  TEST@example.com  ") == "test@example.com"
    assert normalize_general_input("phone", " +1 (555) 019-2834 ") == "+15550192834"
    assert normalize_general_input("upi", "  Test_User @ BANK  ") == "test_user@bank"


def test_generate_variants() -> None:
    variants = generate_variants("example_user")
    assert "example_user" in variants
    assert "example.user" in variants
    assert "example-user" in variants
    assert "exampleuser" in variants
    assert len(variants) <= 20

    # CamelCase split testing
    variants_camel = generate_variants("ExampleUser")
    assert "ExampleUser" in variants_camel
    assert "example.user" in [v.lower() for v in variants_camel]
