"""Localized, frontend-neutral descriptions of security decisions."""
from __future__ import annotations

from keys_ng.i18n import _
from keys_ng.storage.policy import PolicyChange


def describe_policy_change(change: PolicyChange) -> str:
    labels = {
        "signature-disabled": _("Signature verification has been disabled"),
        "trusted-signer-added": _("New trusted signer: {value}"),
        "recipient-added": _("New encryption recipient (will be able to read new entries): {value}"),
        "signer-changed": _("Vault signing key replaced by: {value}"),
    }
    template = labels.get(change.kind)
    if template is None:
        return change.describe()
    return template.format(value=change.value)
