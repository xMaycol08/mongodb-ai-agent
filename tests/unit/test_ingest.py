from mongodb_ai_agent.corpus import CORPUS
from mongodb_ai_agent.ingest import MAX_CHUNKS_PER_PAGE, clean_markdown, page_title, split_page

RAW = """> This page location: /docs.md
> For the complete MongoDB documentation index, see llms.txt

<!--
Tab options on this page.
-->

# `mongodump` Guide

Read the [backup guide](https://www.mongodb.com/docs/manual/core/backups.md) before starting any backup in production.

![diagram](/images/a.png)

- An Atlas cluster running MongoDB.

* An Atlas cluster running MongoDB.

## Run it

Use the command below to create a backup of your deployment, and store it safely.

```sh
# this is a comment, not a heading
mongodump --out /backup
```
"""


def test_clean_markdown_removes_noise_and_keeps_code():
    text = clean_markdown(RAW)
    assert "Tab options" not in text
    assert "This page location" not in text
    assert "diagram" not in text
    assert "https://" not in text
    assert "backup guide" in text
    assert text.count("An Atlas cluster running MongoDB.") == 1
    assert "mongodump --out /backup" in text


def test_long_code_is_dropped_but_surrounding_text_stays():
    raw = "# T\n\nBefore the code.\n\n```js\n" + "x = 1;\n" * 400 + "```\n\nAfter the code."
    text = clean_markdown(raw)
    assert "x = 1;" not in text
    assert "Before the code." in text and "After the code." in text


def test_split_page_keeps_sections_and_ignores_comments_in_code():
    parts = split_page(clean_markdown(RAW))
    assert [p["section"] for p in parts] == ["mongodump Guide", "Run it"]
    assert "# this is a comment" in parts[1]["text"]


def test_split_page_is_bounded():
    raw = "# T\n\n" + "\n\n".join(f"Paragraph {i} " + "word " * 150 for i in range(100))
    assert len(split_page(raw)) == MAX_CHUNKS_PER_PAGE


def test_page_title():
    assert page_title(clean_markdown(RAW)) == "mongodump Guide"


def test_corpus_has_no_duplicates():
    paths = [path for group in CORPUS.values() for path in group]
    assert len(paths) == len(set(paths))


def test_link_sections_are_skipped():
    raw = "# T\n\n" + "Useful content. " * 10 + "\n\n## Learn More\n\n" + "- Another page about this.\n" * 5
    assert [p["section"] for p in split_page(raw)] == ["T"]


def test_each_defined_term_is_its_own_chunk():
    raw = (
        "# T\n\n## Key Concepts\n\nvector\n\nA vector is an array of numbers.\n\nIt has dimensions.\n\n"
        "embedding model\n\nEmbedding models are algorithms that create vectors."
    )
    assert split_page(raw) == [
        {"section": "Key Concepts: vector", "text": "A vector is an array of numbers.\n\nIt has dimensions."},
        {"section": "Key Concepts: embedding model", "text": "Embedding models are algorithms that create vectors."},
    ]


def test_code_is_never_split_and_travels_with_its_introduction():
    code = "```js\n" + "db.c.find({ a: 1 });\n\n" * 40 + "```"
    raw = "# T\n\n" + "Long explanation. " * 40 + "\n\nRun this query:\n\n" + code
    parts = split_page(clean_markdown(raw))
    assert all(p["text"].count("```") % 2 == 0 for p in parts)
    assert parts[-1]["text"].startswith("Run this query:")


def test_other_languages_and_repeated_rows_are_dropped():
    table = "| Field | Type |\n| --- | --- |\n| `path` | String |"
    raw = f"# T\n\nIntro.\n\n```java\nint a;\n```\n\n```python\na = 1\n```\n\n{table}\n\n{table}\n| `limit` | Int |"
    text = clean_markdown(raw)
    assert "int a" not in text and "a = 1" in text
    assert text.count("`path`") == 1 and "`limit`" in text


def test_link_lists_are_not_indexed():
    raw = "# T\n\n" + "Useful content. " * 10 + "\n\n## Options\n\nTo learn about query options, see:\n\n- One Page About It\n\n- Another Page"
    assert [p["section"] for p in split_page(raw)] == ["T"]
