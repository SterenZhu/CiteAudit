from urllib.error import HTTPError

from cite_audit.models import Reference
from cite_audit.verifier import CitationVerifier


def crossref_item(doi, title, family="Wang", **fields):
    return {
        "DOI": doi,
        "title": [title],
        "author": [{"family": family, "given": "Jane"}],
        "published-print": {"date-parts": [[2024]]},
        "URL": f"https://doi.org/{doi}",
        **fields,
    }


def test_exact_doi_mismatch_retains_wrong_record_but_uses_correct_evidence():
    expected = crossref_item("10.1000/correct", "Efficient network routing", abstract="<p>Right abstract</p>")
    unrelated = crossref_item("10.1000/other", "Proteins in marine sediments", "Li", abstract="Wrong abstract")
    calls = []

    def transport(url):
        calls.append(url)
        if "query.bibliographic" in url:
            return {"message": {"items": [expected]}}
        if "api.crossref.org" in url:
            return {"message": unrelated}
        raise HTTPError(url, 404, "Not indexed", {}, None)

    verifier = CitationVerifier(transport)
    result = verifier.verify(Reference(
        index=1, title="Efficient network routing", authors="Wang, Jane", year="2024",
        doi="https://doi.org/10.1000/OTHER",
    ), fetch_abstract=True)

    assert "/works/10.1000%2Fother" in calls[0]
    assert result.status == "doi-mismatch"
    assert [item.severity for item in result.differences if item.field == "doi"] == ["critical"]
    assert result.metadata.doi == "10.1000/correct"
    assert result.metadata.abstract == "Right abstract"
    assert result.sources[0].doi == "10.1000/other"


def test_rechecks_field_differences_and_accepts_online_publication_year():
    primary = crossref_item(
        "10.1000/paper", "Efficient network routing",
        author=[{"family": "Wang", "given": "Jane"}, {"family": "Li", "given": "R. Y."}],
        **{"container-title": ["Network Journal"],
           "published-online": {"date-parts": [[2023]]}, "volume": "12", "page": "1123-1130"},
    )

    def transport(url):
        if "api.crossref.org" in url:
            return {"message": primary}
        return {
            "title": "Efficient network routing", "authors": [{"name": "Jane Wang"}, {"name": "R Y Li"}],
            "externalIds": {"DOI": "10.1000/paper"}, "year": 2024, "abstract": "Useful abstract.",
            "journal": {"name": "Network Journal", "volume": "12", "pages": "1123-1130"},
        }

    result = CitationVerifier(transport).verify(Reference(
        index=1, entry_type="article", title="Efficient network routing",
        authors="Li, R. Y. and Wang, J.", year="2023", doi="10.1000/paper", pages="1123--30",
    ))
    issues = {item.field: item for item in result.differences}
    assert issues["author"].reason == "Author order differs"
    assert issues["year"].severity == "info"
    assert "pages" not in issues
    assert result.suggestions["volume"] == "12"
    assert [record.source for record in result.sources] == ["Crossref", "Semantic Scholar"]


def test_network_gaps_are_unverifiable():
    def transport(url):
        raise HTTPError(url, 429 if "semanticscholar" in url else 404, "Unavailable", {}, None)

    result = CitationVerifier(transport).verify(Reference(
        index=1, title="Example Paper", authors="Wang, Jane", doi="10.1000/unknown",
    ))
    assert result.status == "unverifiable"
    assert {item.severity for item in result.differences} == {"warning"}
    assert result.attempts["Crossref DOI"] == "not indexed"
    assert result.attempts["Semantic Scholar DOI"] == "rate limited"


def test_preprint_record_is_not_used_to_fill_final_publication_fields():
    preprint = crossref_item(
        "10.1000/preprint", "Efficient network routing",
        type="posted-content", volume="preprint-only",
        relation={"is-preprint-of": [{"id-type": "doi", "id": "10.1000/final"}]},
    )

    def transport(url):
        if "api.crossref.org" in url:
            return {"message": preprint}
        raise HTTPError(url, 404, "Not indexed", {}, None)

    result = CitationVerifier(transport).verify(Reference(
        index=1, entry_type="article", venue="Network Journal", title="Efficient network routing",
        authors="Wang, Jane", year="2024", doi="10.1000/preprint",
    ))
    version = next(issue for issue in result.differences if issue.field == "version")
    assert "10.1000/final" in version.observed
    assert result.status == "review"
    assert "volume" not in result.suggestions
