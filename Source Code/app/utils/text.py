"""Small text helpers shared by quiz creation and grading."""

# Characters ignored at the start and end of a typed answer: "Chlorophyll." and "(chlorophyll)" both match.
# Hyphen, plus and percent are NOT in this list on purpose, because "-5" and "5" are different answers.
EDGE_CHARACTERS = " \t\r\n.,;:!?\"'()[]{}“”‘’"


def normalise_blank_answer(text: str) -> str:
    """Make two typed answers comparable: ignore capital letters, extra spaces and punctuation at the ends.

    This is the ONLY leniency for fill-in-the-blank answers. There is no synonym or abbreviation
    matching (so "CO2" and "carbon dioxide" are different answers); the quiz prompt therefore asks
    for blanks with exactly one natural answer.
    """
    return " ".join(text.casefold().strip(EDGE_CHARACTERS).split())
