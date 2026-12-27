from .data_validator import key

class Normalizer:
    def __init__(self, vocabulary, aliases=()):
        self.vocabulary = {key(s): s for s in vocabulary}
        self.aliases = {}
        for row in aliases:
            source = key(row["source"])
            target = row["canonical"]
            if not source or target not in self.vocabulary.values() or not row["rationale"].strip():
                raise ValueError("Every synonym needs a source, canonical skill and rationale.")
            if source in self.vocabulary or source in self.aliases:
                raise ValueError(f"Alias conflicts with an existing term: {source}")
            self.aliases[source] = target

    def normalize(self, tag):
        lookup = key(tag)
        return self.vocabulary.get(lookup) or self.aliases.get(lookup)

    def prediction_key(self, tag):
        canonical = self.normalize(tag)
        return ("canonical", canonical) if canonical else ("unmapped", key(tag))

    def suggestions(self, tag):
        from rapidfuzz import process
        return [item[0] for item in process.extract(tag, list(self.vocabulary.values()), limit=5)]

