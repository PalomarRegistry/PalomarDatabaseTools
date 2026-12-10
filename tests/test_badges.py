import json
import xml.etree.ElementTree as ElementTree

import pytest

import build_badges as badges
import patch_surfaces

SVG = "{http://www.w3.org/2000/svg}"
ID_1 = "PALOMAR-2026-08-12-000001"
ID_2 = "PALOMAR-2026-08-12-000002"
ID_3 = "PALOMAR-2026-08-12-000003"


def result(identifier, repository="owner/repository"):
    return {
        "id": identifier,
        "identity": {
            "source_repository": repository,
            "project_path": None,
            "comparator_config_path": "Comparator/comparator.json",
        },
    }


def parse(path):
    return ElementTree.fromstring(path.read_bytes())


def title(path):
    return parse(path).find(f"{SVG}title").text


def test_a_badge_is_a_static_accessible_two_part_svg():
    document = badges.svg("registered v3", badges.REGISTERED_COLOR)
    root = ElementTree.fromstring(document)
    assert root.tag == f"{SVG}svg"
    assert root.get("role") == "img"
    assert root.get("aria-label") == "Palomar: registered v3"
    assert root.find(f"{SVG}title").text == "Palomar: registered v3"
    rectangles = root.findall(f"{SVG}g/{SVG}rect")
    label, message, _gloss = rectangles
    assert label.get("fill") == badges.LABEL_COLOR
    assert message.get("fill") == badges.REGISTERED_COLOR
    assert int(label.get("width")) + int(message.get("width")) == int(root.get("width"))
    assert message.get("x") == label.get("width")
    texts = [text.text for text in root.iter(f"{SVG}text")]
    assert texts == ["Palomar", "Palomar", "registered v3", "registered v3"]
    # Nothing that runs, styles, or fetches.
    for element in root.iter():
        assert element.tag.removeprefix(SVG) not in {"script", "style", "image", "foreignObject", "a"}
        for attribute in element.attrib:
            assert not attribute.startswith("on")
            assert "href" not in attribute


def test_badge_width_grows_with_its_message():
    short = ElementTree.fromstring(badges.svg("registered v1", badges.REGISTERED_COLOR))
    long = ElementTree.fromstring(badges.svg("registered v12", badges.REGISTERED_COLOR))
    assert int(long.get("width")) == int(short.get("width")) + 7


def test_a_badge_refuses_text_it_cannot_measure():
    with pytest.raises(ValueError, match="cannot draw"):
        badges.svg("<script>", badges.REGISTERED_COLOR)


def test_messages():
    assert badges.entry_message([1, 3, 2]) == ("registered v3", badges.REGISTERED_COLOR)
    assert badges.entry_message([]) == ("withdrawn", badges.WITHDRAWN_COLOR)
    assert badges.repository_message(1, [2]) == ("registered v2", badges.REGISTERED_COLOR)
    assert badges.repository_message(12) == ("12 entries", badges.REGISTERED_COLOR)
    assert badges.repository_message(0) == ("withdrawn", badges.WITHDRAWN_COLOR)
    with pytest.raises(ValueError):
        badges.repository_message(1)


@pytest.mark.parametrize("repository", ["Owner/repository", "owner/..", "../x", "owner"])
def test_repository_badge_paths_share_the_lookup_grammar(repository):
    with pytest.raises(ValueError):
        badges.repository_path(repository)


def test_badge_paths():
    assert badges.entry_path(ID_1) == f"badges/{ID_1}.svg"
    assert badges.repository_path("owner/my.repo") == "badges/repo/owner/my.repo.svg"
    with pytest.raises(ValueError):
        badges.entry_path(f"{ID_1}-v1")


def test_full_build_writes_entry_and_repository_badges(tmp_path):
    badges.build(
        tmp_path,
        [
            result(ID_1),
            result(ID_2),
            result(ID_3, "solo/one"),
            result("PALOMAR-2026-08-12-000004", "gone/away"),
        ],
        {ID_1: [1, 2], ID_2: [1], ID_3: [4], "PALOMAR-2026-08-12-000004": []},
    )
    assert title(tmp_path / f"badges/{ID_1}.svg") == "Palomar: registered v2"
    assert title(tmp_path / f"badges/{ID_3}.svg") == "Palomar: registered v4"
    assert title(tmp_path / "badges/PALOMAR-2026-08-12-000004.svg") == "Palomar: withdrawn"
    assert title(tmp_path / "badges/repo/owner/repository.svg") == "Palomar: 2 entries"
    # One entry: the repository badge is that entry's badge, byte for byte.
    assert (tmp_path / "badges/repo/solo/one.svg").read_bytes() == (
        tmp_path / f"badges/{ID_3}.svg"
    ).read_bytes()
    assert title(tmp_path / "badges/repo/gone/away.svg") == "Palomar: withdrawn"


def test_a_withdrawn_result_does_not_count_towards_its_repository(tmp_path):
    badges.build(tmp_path, [result(ID_1), result(ID_2)], {ID_1: [3], ID_2: []})
    assert (tmp_path / "badges/repo/owner/repository.svg").read_bytes() == (
        tmp_path / f"badges/{ID_1}.svg"
    ).read_bytes()


def write_lookup(root, repository, identifiers):
    path = root / f"repositories/{repository}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "schema_version": 2,
                "repository": repository,
                "registrations_total": len(identifiers),
                "truncated": False,
                "registrations": [
                    {
                        "id": identifier,
                        "project_path": None,
                        "comparator_config_path": "Comparator/comparator.json",
                    }
                    for identifier in sorted(identifiers, reverse=True)
                ],
            }
        )
    )


def test_patch_reads_the_patched_lookup_before_the_served_one(tmp_path):
    output = tmp_path / "output"
    prior = tmp_path / "prior"
    write_lookup(prior, "owner/repository", [ID_1])
    write_lookup(output, "owner/repository", [ID_1, ID_2])
    badges.patch(output, prior, [(ID_2, "owner/repository", [1])])
    assert title(output / f"badges/{ID_2}.svg") == "Palomar: registered v1"
    assert title(output / "badges/repo/owner/repository.svg") == "Palomar: 2 entries"
    assert not (output / f"badges/{ID_1}.svg").exists()


def test_patch_of_a_one_result_repository_uses_the_served_lookup(tmp_path):
    output = tmp_path / "output"
    prior = tmp_path / "prior"
    write_lookup(prior, "owner/repository", [ID_1])
    badges.patch(output, prior, [(ID_1, "owner/repository", [1, 2])])
    assert title(output / "badges/repo/owner/repository.svg") == "Palomar: registered v2"


def test_patch_refuses_a_lookup_naming_an_untouched_sole_result(tmp_path):
    output = tmp_path / "output"
    prior = tmp_path / "prior"
    write_lookup(prior, "owner/repository", [ID_1])
    with pytest.raises(patch_surfaces.Rebuild):
        badges.patch(output, prior, [(ID_2, "owner/repository", [1])])


def test_badges_publish_as_svg_at_stable_served_keys():
    import publish_snapshot

    for path in (f"badges/{ID_1}.svg", "badges/repo/owner/my.repo.svg"):
        assert publish_snapshot._content_type(path) == "image/svg+xml"
        assert publish_snapshot.classify(path) == "stable"
        assert publish_snapshot.SERVED_RE.fullmatch(path)
    assert not publish_snapshot.SERVED_RE.fullmatch("badges/repo/Owner/repo.svg")
