"""原稿のページに、コメントの保存先の絶対パスを入れない（2026-12-01）。講座ごとの ID も使わない（2026-12-18）。

前は README の「書き出しの保存先」を絶対パスでページに埋め、書き出した JSON の save_dir に入れていた。
ページを人に渡すと、ユーザー名やフォルダの場所が見える。今はページに保存先の名前だけを入れ、
comments_read が JSON の html（書き出したときのページの場所）の隣の README から保存先を決める。
ダウンロードにある別の講座のコメントとの見分けも、ファイル名の頭の講座ID ではなく、この保存先で決める
（講座ID を決めて README に書く手間が要らない。前の版の README の講座ID の行は残っていても使わない）。
"""
import json

import comments_read as cr
import notes_html as nh


def course(tmp_path, name="講座A"):
    c = tmp_path / name
    c.mkdir()
    (c / "00_README.md").write_text(f"- 書き出しの保存先: このフォルダ（{name}）\n- 講座ID: ZZ\n", encoding="utf-8")   # 前の版の行が残っていてもよい
    page = c / "01_題_原稿.html"
    page.write_text("<html></html>", encoding="utf-8")
    return c, page


def test_page_has_no_absolute_save_path(tmp_path):
    c, page = course(tmp_path)
    save = nh.save_setting(page)
    assert save[0] == "講座A"
    out = nh.build_html("第1回 題", [("t", "h", "b", "原稿")], ["AAAA"], save=save)
    assert 'data-save-name="講座A"' in out
    assert "data-save-path" not in out and "savePath" not in out
    assert str(tmp_path) not in out and str(tmp_path).replace("\\", "/") not in out
    assert "course-id" not in out and "ZZ" not in out


def test_reader_finds_save_dir_from_readme(tmp_path):
    c, page = course(tmp_path)
    data = {"html": "/" + str(page).replace("\\", "/")}   # ページの location.pathname の形
    assert cr.save_dir_of(data) == str(c)


def test_reader_finds_moved_page_by_name(tmp_path):
    c, page = course(tmp_path)
    data = {"html": "/C:/どこか/別の所/" + page.name}   # 写しを開いて書き出した
    assert cr.save_dir_of(data, roots=[tmp_path]) == str(c)
    assert cr.save_dir_of({"html": "/C:/x/無い_原稿.html"}, roots=[tmp_path]) == ""



def export(dl, page, name):
    q = dl / name
    q.write_text(json.dumps({"format": "zemi-comments", "html": "/" + str(page).replace("\\", "/"), "comments": []}), encoding="utf-8")
    return q


def test_moves_only_the_same_course(tmp_path, monkeypatch):
    """同じ名前の回（01_題）の書き出しが2つの講座から来ても、読んだほうの講座の分だけ、その講座へ移す"""
    dl = tmp_path / "dl"
    dl.mkdir()
    monkeypatch.setattr(cr, "DL", dl)
    a, pa = course(tmp_path, "講座A")
    b, pb = course(tmp_path, "講座B")
    qa, qa2 = export(dl, pa, "01_題_コメント.json"), export(dl, pa, "01_題_コメント (1).json")
    qb = export(dl, pb, "01_題_コメント (2).json")
    moved = cr.move_course_files(json.loads(qa.read_text(encoding="utf-8")), qa)
    assert moved.parent == a and (a / "01_題_コメント.json").exists()
    assert not qa.exists() and not qa2.exists()        # 同じ講座の分はまとめて
    assert qb.exists()                                  # 別の講座の分には触らない


def test_collect_by_folder(tmp_path, monkeypatch):
    dl = tmp_path / "dl"
    dl.mkdir()
    monkeypatch.setattr(cr, "DL", dl)
    a, pa = course(tmp_path, "講座A")
    b, pb = course(tmp_path, "講座B")
    qa, qb = export(dl, pa, "01_題_コメント.json"), export(dl, pb, "01_題_コメント (1).json")
    cr.collect(str(b))
    assert qa.exists() and not qb.exists() and (b / "01_題_コメント.json").exists()
