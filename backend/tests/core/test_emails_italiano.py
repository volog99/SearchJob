"""Le 3 email di sistema (prova, recupero password, nuovo account) sono in italiano."""

import pytest

from searchjob.utils import (
    generate_new_account_email,
    generate_reset_password_email,
    generate_test_email,
)

ENGLISH = ("All rights reserved", "Hi,", "Reset your", "Welcome", "Test email", 'lang="en"')


@pytest.mark.parametrize(
    ("email", "subject_part", "body_part"),
    [
        (generate_test_email("a@example.com"), "Email di prova", "Email di prova"),
        (
            generate_reset_password_email("a@example.com", "a@example.com", "tok"),
            "Recupero password per a@example.com",
            "Reimposta la password",
        ),
        (
            generate_new_account_email("a@example.com", "a@example.com", "segreta"),
            "Nuovo account per a@example.com",
            "Benvenuto in",
        ),
    ],
)
def test_email_in_italiano(email, subject_part, body_part):
    assert subject_part in email.subject
    assert body_part in email.html_content
    assert 'lang="it"' in email.html_content
    for word in ENGLISH:
        assert word not in email.html_content
        assert word not in email.subject
