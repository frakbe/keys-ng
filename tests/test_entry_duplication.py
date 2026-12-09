from keys_ng.models import Action, Entry, TotpConfig
from keys_ng.services.entry_editor import duplicate_entry


def test_duplicate_entry_preserves_data_with_new_identity_and_independent_fields():
    original = Entry.create(
        "mail",
        kind="website",
        usernames=["person@example.org"],
        password="secret",
        totp=[TotpConfig(secret="JBSWY3DPEHPK3PXP", issuer="Example")],
        actions=[Action(type="url", url="https://example.org")],
        tags=["personal"],
        notes="private note",
        custom_fields={"recovery": "backup"},
        revision=4,
    )

    clone = duplicate_entry(original)

    assert clone.id != original.id
    assert clone.title == "mail_clone"
    assert clone.revision == 1
    assert clone.created_at == clone.updated_at
    assert clone.usernames == original.usernames
    assert clone.password == original.password
    assert clone.totp == original.totp
    assert clone.actions == original.actions
    assert clone.tags == original.tags
    assert clone.notes == original.notes
    assert clone.custom_fields == original.custom_fields

    clone.usernames.append("other@example.org")
    clone.totp[0].issuer = "Changed"
    clone.actions[0].url = "https://changed.example.org"
    clone.custom_fields["recovery"] = "changed"
    assert original.usernames == ["person@example.org"]
    assert original.totp[0].issuer == "Example"
    assert original.actions[0].url == "https://example.org"
    assert original.custom_fields["recovery"] == "backup"
