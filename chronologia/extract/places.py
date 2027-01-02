"""The phrase of place or company between a clock and a part of the day."""


def _match_conn_at(tokens, i, surfaces):
    """Token length of the (possibly multi-word) connector at ``i``; 0 if none."""
    for words in surfaces:
        n = len(words)
        if i + n <= len(tokens) \
                and [t.text for t in tokens[i:i + n]] == words:
            return n
    return 0


def _is_place_phrase(tokens, start, end, spec):
    """Whether ``tokens[start:end]``, the words between a clock and a later part
    of the day, are one phrase of place or company: a lead, at most one article
    or possessive and one word, "in the cinema", "with anna"."""
    # the "on" of "on friday evening" and the "in the" of "in the evening"
    of = spec.connectors.get("of", frozenset())
    glue = {w for k in ("on", "at", "in", "of")
            for w in spec.connectors.get(k, ()) if w in spec.place_leads}
    glue |= spec.connectors.get("article", frozenset()) - of
    # es "en vez de la noche", pt "com exceção desta noite"
    if tokens[end].text in (of | spec.connectors.get(
            "rel_preposed", frozenset())) - spec.place_leads:
        return False
    if tokens[start - 1].text in spec.place_leads:
        start -= 1  # it "alle 7 al bar": the clock holds the "al"
    said = [t.spelled or t.text for t in tokens[start:end]]
    whole = max((len(p) for p in map(str.split, spec.place_phrases)
                 if said[:len(p)] == p), default=0)
    if whole:
        return all(t.text in glue for t in tokens[start + whole:end])
    leads = [w.split() for w in sorted(spec.place_leads, key=len, reverse=True)]
    size = _match_conn_at(tokens, start, leads)
    if not size:
        return False
    start += size
    if start < end - 1:
        start += (tokens[start].spelled or tokens[start].text) in spec.determiners
    return start < end and all(t.text in glue for t in tokens[start + 1:end])


def postposition_at(tokens, end, spec):
    """How many words the postposition at ``end`` has.  It takes the part of the
    day in front of it off the clock: tr "saat 9'da bu akşam hariç" (except), hu
    "9-kor ma este helyett" (instead of).
    """
    if end == len(tokens) or tokens[end].break_before:
        return 0
    # bn "নয়" is "not" and also the number nine
    return _match_conn_at(tokens, end, [w.split() for w in spec.postpositions]) \
        or int(tokens[end].spelled in spec.postpositions)
