"""Is this event in Hastings & St Leonards, and which part?"""
from __future__ import annotations

import re

from .models import Event

LOCAL_POSTCODE = re.compile(r"\bTN\s?3([4578])\s*\d?", re.I)
ANY_POSTCODE = re.compile(r"\b[A-Z]{1,2}\d{1,2}[A-Z]?\s+\d[A-Z]{2}\b", re.I)
LOCAL_NAME = re.compile(
    r"\bhastings\b|\bst\.?\s*leonards|saint leonards|\bore\b|silverhill|hollington|fairlight", re.I
)
# The wider listings cover these; the app does not.
ELSEWHERE = re.compile(
    r"\b(bexhill|battle(?! r(?:oa)?d)|rye(?! r(?:oa)?d)|eastbourne|heathfield|winchelsea|camber|crowhurst|"
    r"robertsbridge|hailsham|pevensey|ninfield|sedlescombe|northiam|burwash|"
    r"etchingham|tunbridge wells|brighton|lewes|catsfield|westfield|brede|"
    r"broad oak|icklesham|pett|guestling|herstmonceux|uckfield|ashford)\b",
    re.I,
)
# "Jam Night at The Town House, Bexhill"
TITLE_PLACE = re.compile(r",\s*(bexhill|battle|rye|eastbourne|winchelsea|pett)(?:[- ]on[- ]sea)?\s*(?:[-–].*)?$", re.I)
# The one out-of-town venue the brief asks for.
DLWP = re.compile(r"de la warr", re.I)


def place(event: Event, trusted_local: bool) -> bool:
    """Set event.area. False means the event is outside the patch.

    trusted_local: the source only lists this area, so an unknown place is fine.
    """
    where = f"{event.venue}, {event.address}"
    if TITLE_PLACE.search(event.title):
        return False
    if DLWP.search(where):
        event.area = "Bexhill"
        return True
    postcode = LOCAL_POSTCODE.search(where)
    if postcode:
        if not event.area:
            event.area = "St Leonards" if postcode[1] in "78" else "Hastings"
        return True
    if ANY_POSTCODE.search(where):
        return False
    if ELSEWHERE.search(where):
        return False
    if LOCAL_NAME.search(where) or trusted_local:
        if not event.area:
            stl = re.search(r"leonards", where, re.I)
            event.area = "St Leonards" if stl else "Hastings"
        return True
    return False
