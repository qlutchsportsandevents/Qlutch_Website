"""Names that can't go on a public page.

Anyone can put a match or a team online, so the plainest abuse is refused here. It's a short
list matched word by word, so real names and places that merely contain such a word are fine.
The report link on every shared match is for the rest.
"""

from __future__ import annotations

import re
import unicodedata

MESSAGE = "That name has a word we don't allow on Qlutch. Please change it."

#: Whole words, in English, Tamil and Hindi as typed in English letters. Words that are also
#: people's names are left out.
_WORDS = frozenset(
    {
        "asshole",
        "bastard",
        "bastards",
        "bitch",
        "bitches",
        "bullshit",
        "cunt",
        "cunts",
        "faggot",
        "faggots",
        "nigga",
        "niggas",
        "nigger",
        "niggers",
        "rapist",
        "rapists",
        "shit",
        "slut",
        "sluts",
        "whore",
        "whores",
        "koothi",
        "pundai",
        "punda",
        "thevdiya",
        "thevidiya",
        "behenchod",
        "bhenchod",
        "bhosdike",
        "chutiya",
        "gandu",
        "madarchod",
    }
)
#: Also refused with anything added on the end.
_STARTS = ("fuck", "motherfuck")
_LOOKALIKES = str.maketrans("013457@$!", "oieastasi")


def is_rude(name: str) -> bool:
    plain = unicodedata.normalize("NFKD", name).casefold().translate(_LOOKALIKES)
    plain = "".join(c for c in plain if not unicodedata.combining(c))
    words = re.findall(r"[^\W\d_]+", plain)
    return any(w in _WORDS or w.startswith(_STARTS) for w in words)
