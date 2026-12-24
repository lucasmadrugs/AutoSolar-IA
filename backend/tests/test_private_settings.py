from app.core.config import Settings


def test_private_settings_are_not_serialized():
    names = (
        "database_url", "jwt_secret_key", "resend_api_key", "supabase_jwt_secret",
        "lgpd_encryption_key", "supabase_service_role_key", "s3_access_key_id",
        "s3_secret_access_key", "openai_api_key", "gemini_api_key",
        "auth_captcha_secret",
    )
    marker = "private-test-value"
    config = Settings(_env_file=None, **dict.fromkeys(names, marker))
    assert all(getattr(config, name) == marker for name in names)
    assert not set(names).intersection(config.model_dump())
    for output in (str(config), repr(config), config.model_dump_json()):
        assert marker not in output
