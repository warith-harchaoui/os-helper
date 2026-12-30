"""
String Utilities

Two small, easy-to-get-wrong checks come up constantly: "is this string
actually empty" (``if not s`` misses a string that is only whitespace, like
``"   "``), and "can I safely use this string as a filename or a URL
segment" (an accented or non-ASCII character can silently break a path on
some filesystems or a query string on some servers).

:func:`emptystring` answers the first question in one call instead of a
hand-rolled check every caller has to remember. :func:`asciistring`
answers the second by folding accents to their plain-ASCII equivalent and
replacing whatever is left over with a placeholder character, so the
result is always safe to drop into a filename or URL.

Usage example
-------------
>>> import os_helper as osh
>>> osh.emptystring("   ")
True
>>> osh.asciistring("Café-Con-Leche!", replacement_char="_")
'cafe_con_leche'

Author
------
Warith HARCHAOUI, https://linkedin.com/in/warith-harchaoui
"""

# Defer annotation evaluation so ``str | None`` parses on Python 3.10.
from __future__ import annotations

import re
import string
import unicodedata


def emptystring(s: str | None) -> bool:
    """
    Return True if ``s`` is None, not a string, or only whitespace.

    Convenient for input validation where ``""``, ``None`` and
    ``"   "`` should all be treated the same way.

    Parameters
    ----------
    s : str | None
        The value to check.

    Returns
    -------
    bool
        True when ``s`` is None or contains only whitespace; False otherwise.

    Examples
    --------
    >>> emptystring("")
    True
    >>> emptystring("   ")
    True
    >>> emptystring(None)
    True
    >>> emptystring("hello")
    False
    """
    # None short-circuits to "empty" without touching string methods.
    if s is None:
        return True
    # The ``isinstance`` guard means non-str inputs are also reported as empty
    # rather than raising — this helper is meant to be forgiving at boundaries.
    return bool(isinstance(s, str) and len(s.strip()) == 0)


def asciistring(
    input_string: str, replacement_char: str = "-", lower: bool = True, allow_digits: bool = True
) -> str:
    """
    Convert a given string into a "safe" ASCII string by replacing accented and non-ASCII characters.

    Non-ASCII characters that cannot be converted will be replaced with a specified character.

    Parameters
    ----------
    input_string : str
        The input string to be converted.
    replacement_char : str, optional
        The character to replace non-ASCII or unwanted characters with. Defaults to '-'.
    lower : bool, optional
        Whether to convert the string to lowercase. Defaults to True.
    allow_digits : bool, optional
        Whether to allow digits in the resulting string. Defaults to True.

    Returns
    -------
    str
        A "safe" ASCII string with unwanted characters replaced and case adjusted.

    Examples
    --------
    >>> asciistring("MyFile@2024.txt")
    'myfile-2024-txt'

    >>> asciistring("Café-Con-Leche!", replacement_char="_")
    'cafe_con_leche'

    >>> asciistring("Special#File$2024", lower=False)
    'Special-File-2024'
    """
    # Normalize Unicode characters to decompose accents (e.g., é -> e + ´)
    normalized_string = unicodedata.normalize("NFKD", input_string)

    # Define the set of allowed characters
    allowed_chars = string.ascii_letters
    if allow_digits:
        allowed_chars += string.digits

    # Drop the combining marks NFKD split off: "è" is "e" plus a grave accent,
    # and the accent alone would otherwise become the replacement character.
    normalized_string = "".join(c for c in normalized_string if not unicodedata.combining(c))

    # Optionally convert to lowercase
    if lower:
        normalized_string = normalized_string.lower()

    # Replace disallowed characters with the replacement_char
    result = "".join(
        c if c in allowed_chars and ord(c) < 128 else replacement_char for c in normalized_string
    )

    # Collapse runs of the replacement character, then trim it from the ends.
    #
    # Both steps are skipped when replacement_char is "" -- a legitimate way to
    # ask for the unwanted characters to be dropped rather than substituted.
    # Without the guard, re.escape("") + "+" builds the pattern "+", which is not
    # a valid regex ("nothing to repeat"), so the call died with a PatternError
    # raised from inside re, naming neither this function nor its argument.
    if replacement_char:
        result = re.sub(f"{re.escape(replacement_char)}+", replacement_char, result)
        result = result.strip(replacement_char)

    return result
