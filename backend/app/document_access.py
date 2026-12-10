"""Authorization contract shared by the document repositories."""

from typing import Annotated, Literal

from pydantic import Field

from .query.models import QueryModel

TargetKind = Literal["user", "group"]
Target = Annotated[str, Field(min_length=1, max_length=200)]


class ShareGrant(QueryModel):
    kind: TargetKind
    target: Target
    role: Literal["viewer", "editor"]
    allow_export: bool = False


class DocumentAccess(QueryModel):
    role: Literal["owner", "viewer", "editor"] = "owner"
    can_edit: bool = True
    can_export: bool = True


class DocumentMissing(Exception):
    pass


class RevisionConflict(Exception):
    pass


class DocumentForbidden(Exception):
    pass


def access_for(actor, owner, shares):
    if actor.issuer != owner.issuer:
        raise DocumentMissing
    if actor == owner:
        return DocumentAccess()
    matches = [share for share in shares if
               (share.kind == "user" and share.target == actor.subject) or
               (share.kind == "group" and share.target in actor.groups)]
    if not matches:
        raise DocumentMissing
    editable = any(share.role == "editor" for share in matches)
    return DocumentAccess(role="editor" if editable else "viewer", can_edit=editable,
                          can_export=any(share.allow_export for share in matches))
