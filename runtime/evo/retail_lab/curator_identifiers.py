"""Opt-in command-header formatting. No changes to skill text or editing authority."""
import re

VERSION = "solver-context-curator-identifiers-v1"
WORDS = re.compile(r"[A-Za-z0-9]+(?:[-_ \t]+[A-Za-z0-9]+)*", re.ASCII)
CANON = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
INLINE = {"NEW_GENERAL": "DESCRIPTION", "UPDATE_GENERAL": "NEW_CONTENT", "MERGE": "NEW_CONTENT"}


def spelling(value):
    if not WORDS.fullmatch(value):
        return None
    return re.sub(r"[-_ \t]+", "-", value.lower())


def resolve(value, inventory, create=False):
    # Exact names, including native task keys with underscores, have precedence.
    if value in inventory:
        return value
    key = spelling(value)
    if key is None or (not CANON.fullmatch(value) and 'or' in key.split('-')):
        return None
    matches = [name for name in inventory if spelling(name) == key]
    if matches:
        return matches[0] if len(matches) == 1 else None
    return key if create else None


def header(command, arg, block, names, proposals, topic):
    """Return argument/body for the ordinary executor, audit details and any refusal."""
    original = arg
    first, newline, rest = block.strip().partition('\n')
    field = INLINE.get(command)
    suffix = re.search(r"[ \t]+with[ \t]+("+field+r"):$",arg,re.I|re.ASCII) if field else None
    if suffix:
        header_region = re.split(r"(?im)^CONTENT:", rest, maxsplit=1)[0] if field=="DESCRIPTION" else rest
        if not newline or not header_region.strip() or re.search(r"(?im)^"+field+r":", header_region):
            return original, block, None, "ambiguous or missing inline field"
        arg = arg[:suffix.start()]
    if topic:
        if command not in ("ACCEPT","MERGE","SKIP"):
            return original, block, None, "unknown topic command"
        parts = re.split(r"[ \t]+INTO[ \t]+", arg, flags=re.I|re.ASCII)
        if len(parts) != (2 if command == "MERGE" else 1):
            return original, block, None, "invalid proposal or destination"
        key = resolve(parts[0], proposals)
        if key is None:
            return original, block, None, "unknown or ambiguous proposal"
        arg = key
        if command=="MERGE":
            dest = resolve(parts[1], names)
            if dest is None:
                return original, block, None, "destination was not uniquely supplied"
            arg += " INTO " + dest
    elif command in ("NEW_GENERAL","UPDATE_GENERAL","DELETE_GENERAL"):
        arg = resolve(arg,names,create=command=="NEW_GENERAL")
        if arg is None:
            return original, block, None, "invalid or unauthorized destination"
    else:
        return original, block, None, "unknown command"
    if arg == original and not suffix:
        return arg, block, None, None
    replacement = command + ": " + arg
    if suffix:
        replacement += "\n" + field + ":"
    return arg, replacement+newline+rest, dict(original_header=first,
               normalized_header=replacement, policy=VERSION), None
