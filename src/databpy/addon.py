import uuid
import warnings

import bpy
from bpy.app.handlers import persistent

from ._deprecation import REMOVAL_VERSION

# Persistent identifier for objects tracked by databpy. Stored as a plain custom
# property so it needs no registration and is saved with the .blend file. The leading
# underscore hides it from the Custom Properties panel.
UUID_KEY = "_databpy_uuid"

# databpy < 0.9 stored the uuid in a `uuid` property registered on `bpy.types.Object`.
# It isn't part of the static type information for `Object`, so it is accessed through
# `getattr` / `setattr` with this constant
UUID_PROP_NAME = "uuid"


# Changes on every file load and is unique per process, so `session_uid` values cached
# in a previous session (or a pickled wrapper) are never trusted in the current one.
_session_token = uuid.uuid4().hex


def session_token() -> str:
    """Return a token that changes on every file load, to invalidate cached `session_uid` values."""
    return _session_token


def find_by_session_uid(
    session_uid: int, name_hint: str = "", collection: str = "objects"
) -> bpy.types.Object | None:
    """Find an object by its `session_uid`, checking `name_hint` first as a fast path.

    `collection` names the `bpy.data` collection to search, such as `"meshes"` to find
    a mesh data-block instead of an object.
    """
    ids = getattr(bpy.data, collection)
    found = ids.get(name_hint)
    if found is not None and found.session_uid == session_uid:
        return found
    for found in ids:
        if found.session_uid == session_uid:
            return found
    return None


@persistent
def _databpy_load_post(*args) -> None:
    global _session_token
    _session_token = uuid.uuid4().hex


def _install_load_handler() -> None:
    handlers = bpy.app.handlers.load_post
    # replace a handler left over from a previous import of this module (add-on reload)
    for handler in list(handlers):
        if getattr(handler, "__name__", None) == _databpy_load_post.__name__:
            handlers.remove(handler)
    handlers.append(_databpy_load_post)


_install_load_handler()


def _ensure_legacy_property() -> None:
    # databpy < 0.9 stored the uuid in a registered `Object.uuid` property. It is kept
    # registered (and in sync) during the deprecation window so values in existing
    # .blend files can be migrated and downstream code reading `obj.uuid` keeps working
    if not hasattr(bpy.types.Object, UUID_PROP_NAME):
        setattr(
            bpy.types.Object,
            UUID_PROP_NAME,
            bpy.props.StringProperty(
                name="UUID",
                description="Unique identifier for the object",
                default="",
                options={"HIDDEN"},
            ),
        )


def get_uuid(obj: bpy.types.Object) -> str:
    """Return the persistent databpy uuid of an object, or "" if it has none."""
    value = obj.get(UUID_KEY)
    if isinstance(value, str):
        return value

    _ensure_legacy_property()
    value = getattr(obj, UUID_PROP_NAME, "")
    if not isinstance(value, str):
        return ""
    if value:
        try:
            obj[UUID_KEY] = value
        except (AttributeError, TypeError):
            # linked library data or a restricted context can't be written to, the
            # legacy value is still valid for this lookup
            pass
    return value


def set_uuid(obj: bpy.types.Object, value: str) -> None:
    """Set the persistent databpy uuid of an object."""
    obj[UUID_KEY] = value
    _ensure_legacy_property()
    setattr(obj, UUID_PROP_NAME, value)


def register() -> None:
    """
    Deprecated: databpy doesn't need registering.

    Objects are identified through a plain custom property, which requires no
    registration. This only registers the legacy `Object.uuid` property, which is
    also registered automatically when it is needed. It will be removed in databpy
    0.14.0.

    Warns
    -----
    FutureWarning
        Always, as the function is deprecated.
    """
    warnings.warn(
        "`databpy.register()` is no longer required and will be removed in databpy "
        f"{REMOVAL_VERSION}.",
        FutureWarning,
        stacklevel=2,
    )
    _ensure_legacy_property()


def unregister() -> None:
    """
    Deprecated: does nothing.

    databpy is shared between add-ons, so removing `Object.uuid` from one add-on would
    break every other add-on that uses databpy. It will be removed in databpy 0.14.0.

    Warns
    -----
    FutureWarning
        Always, as the function is deprecated.
    """
    warnings.warn(
        "`databpy.unregister()` no longer does anything and will be removed in databpy "
        f"{REMOVAL_VERSION}. It previously removed `Object.uuid`, which broke "
        "other add-ons using databpy.",
        FutureWarning,
        stacklevel=2,
    )
