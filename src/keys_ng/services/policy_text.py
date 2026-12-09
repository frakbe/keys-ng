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


def describe_inbox_risk(kind: str) -> str:
    return {
        "command-action": _("Command action (runs a program)"),
        "ssh-options": _("Advanced SSH options (may run programs, e.g. ProxyCommand)"),
        "ssh-x11": _("SSH X11 forwarding (gives the server access to your display)"),
        "url-scheme": _("Non-web URL (may start a local program)"),
        "reference": _("Reference to another entry's username/password"),
    }.get(kind, kind)


def describe_inbox_item(item, status_text: str) -> str:
    """Full, frontend-neutral review text for one inspected Inbox item.

    Everything that importing would add to the vault and that can act on the
    computer (actions, options, references) is listed, so that approval is
    an informed decision rather than a click on a title.
    """
    entry = item.entry
    lines = [
        _("Title: {value}").format(value=entry.title if entry else item.path.name),
        _("Status: {value}").format(value=status_text),
        _("Signer: {value}").format(value=item.signer_fingerprint or _("none")),
    ]
    if entry is None:
        return "\n".join(lines)
    lines.append(_("Username: {value}").format(value=entry.usernames[0] if entry.usernames else "—"))
    lines.append(_("Password: {value}").format(value=_("present") if entry.password else "—"))
    for action in entry.actions:
        if action.type == "url":
            target = action.url or ""
        elif action.type in {"ssh", "rdp"}:
            target = f"{action.username + '@' if action.username else ''}{action.host}{':' + str(action.port) if action.port else ''}"
        else:
            target = " ".join(action.argv)
        lines.append(_("Action: {kind} {target}").format(kind=action.type.upper(), target=target))
        if action.type == "ssh" and action.ssh_options:
            lines.append(_("  SSH options: {value}").format(value=" ".join(action.ssh_options)))
        if action.type == "ssh" and action.ssh_x11_forwarding != "off":
            lines.append(_("  X11 forwarding: -{value}").format(value=action.ssh_x11_forwarding))
    if entry.totp:
        lines.append(_("TOTP: present"))
    if entry.notes.strip():
        lines.append(_("Notes: {count} characters").format(count=len(entry.notes)))
    risks = getattr(item, "risks", [])
    if risks:
        lines.append("")
        if item.status == "unsigned":
            lines.append(_("Because the sender is not authenticated, these parts will be disabled and kept only as text in Notes:"))
        else:
            lines.append(_("Content that can act on this computer:"))
        lines.extend(f"  ! {describe_inbox_risk(risk.kind)}: {risk.detail}" for risk in risks)
    return "\n".join(lines)
