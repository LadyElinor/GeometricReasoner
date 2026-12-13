"""Change one passage at a time in memory. Include meaning-preserving changes."""
from .extract import observations
from .reason import reason


def controls(pages):
    def edit(source, page, old, new):
        modified = list(pages[source])
        text = modified[page - 1]
        if text.count(old) != 1:
            raise ValueError(f"expected a unique edit in {source} p. {page}")
        modified[page - 1] = text.replace(old, new)
        return reason(observations({**pages, source: modified}))

    def dispositions(old, new):
        answers = edit("court", 2, old, new)["answers"]
        return [answers["times_result"], answers["post_result"]]

    return {
        "decision_one_day_earlier": edit("court", 1, "Decided June 30", "Decided June 29")["days"],
        "remove_second_reversal": dispositions("Second Circuit is reversed", "Second Circuit is affirmed"),
        "remove_dc_affirmance": dispositions("is therefore affirmed", "is therefore reversed"),
        "remove_agreement": dispositions("that burden. We agree.", "that burden. We disagree."),
        "paraphrase_agreement": dispositions("that burden. We agree.", "that burden. We concur."),
        "paraphrase_affirmance": dispositions("is therefore affirmed", "is accordingly affirmed"),
    }
