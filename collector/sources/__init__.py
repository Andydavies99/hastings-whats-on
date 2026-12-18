"""Each source is a function (Client, Window) -> list[Event]."""
from . import active_hastings, flyer, hip, jsonld, salt, visit1066

# name, fetcher, trusted_local (the source only covers this area)
SOURCES = [
    ("active-hastings", active_hastings.fetch, True),
    ("hip", hip.fetch, True),
    ("flyer", flyer.fetch, True),
    ("visit1066", visit1066.fetch, False),
    ("salt-guide", salt.fetch, False),
    ("eventbrite", jsonld.eventbrite, False),
    ("meetup", jsonld.meetup, True),
    ("skiddle", jsonld.skiddle, False),
    ("allevents", jsonld.allevents, False),
]
