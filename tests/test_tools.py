from issue2pr.tools import fileio, repo, search


def test_read_file_numbers_lines(tmp_repo):
    out = fileio.read_file(tmp_repo, "greet.go")
    assert "package greet" in out
    assert "greet.go" in tmp_repo.files_read


def test_edit_file_unique_replace(tmp_repo):
    res = fileio.edit_file(tmp_repo, "greet.go", '"hi " + name', '"hello " + name')
    assert res.startswith("OK")
    assert "hello " in (tmp_repo.repo_path / "greet.go").read_text()
    assert "greet.go" in tmp_repo.files_edited


def test_edit_file_preserves_lf(tmp_repo):
    fileio.edit_file(tmp_repo, "greet.go", '"hi " + name', '"hello " + name')
    raw = (tmp_repo.repo_path / "greet.go").read_bytes()
    assert b"\r\n" not in raw


def test_edit_file_whitespace_tolerant(tmp_repo):
    # model copied the line with an extra leading tab (line-number-prefix artifact)
    res = fileio.edit_file(tmp_repo, "greet.go", '\t\treturn "hi " + name', '\t\treturn "hey " + name')
    assert res.startswith("OK")
    raw = (tmp_repo.repo_path / "greet.go").read_text()
    assert '\treturn "hey " + name' in raw
    assert '\t\treturn "hey " + name' not in raw  # re-indented to the file's real one tab


def test_edit_file_missing_snippet(tmp_repo):
    res = fileio.edit_file(tmp_repo, "greet.go", "not present", "x")
    assert "not found" in res


def test_edit_file_ambiguous(tmp_repo):
    res = fileio.edit_file(tmp_repo, "greet.go", "name", "n")
    assert "matches" in res and "unique" in res


def test_edit_file_budget(tmp_repo):
    tmp_repo.budget.max_files_edited = 0
    res = fileio.edit_file(tmp_repo, "greet.go", '"hi " + name', "x")
    assert "budget" in res


def test_search_code_finds(tmp_repo):
    out = search.search_code(tmp_repo, "func Hello")
    assert "greet.go" in out


def test_repo_map_lists_symbols(tmp_repo):
    out = repo.repo_map(tmp_repo)
    assert "greet.go" in out
    assert "func Hello" in out


def test_apply_patch_openai_envelope(tmp_repo):
    patch = (
        "*** Begin Patch\n"
        "*** Update File: greet.go\n"
        "@@\n"
        '-\treturn "hi " + name\n'
        '+\treturn "hello " + name\n'
        "*** End Patch\n"
    )
    res = fileio.apply_patch(tmp_repo, patch)
    assert res.startswith("OK")
    assert "hello " in (tmp_repo.repo_path / "greet.go").read_text()


def test_read_file_accepts_line_aliases(tmp_repo):
    from issue2pr.tools.registry import Registry

    out = Registry(tmp_repo).dispatch("read_file", {"path": "greet.go", "line_start": 1, "line_end": 2})
    assert "package greet" in out


def test_registry_drops_unknown_args(tmp_repo):
    from issue2pr.tools.registry import Registry

    out = Registry(tmp_repo).dispatch("search_code", {"query": "func Hello", "max_results": 5, "bogus": 1})
    assert "greet.go" in out
    assert "ignored unknown args" in out


def test_path_escape_blocked(tmp_repo):
    from issue2pr.tools.registry import Registry

    out = Registry(tmp_repo).dispatch("read_file", {"path": "../../secret"})
    assert "escape" in out.lower()
