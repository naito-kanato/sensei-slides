"""原稿のページに、コメントの保存先の絶対パスを入れない（2026-12-01）。

前は README の「書き出しの保存先」を絶対パスでページに埋め、書き出した JSON の save_dir に入れていた。
ページを人に渡すと、ユーザー名やフォルダの場所が見える。今はページに保存先の名前だけを入れ、
comments_read が JSON の html（書き出したときのページの場所）の隣の README から保存先を決める。
"""
import comments_read as cr
import notes_html as nh


def course(tmp_path):
    c = tmp_path / "講座A"
    c.mkdir()
    (c / "00_README.md").write_text("- 書き出しの保存先: このフォルダ（講座A）\n- 講座ID: ZZ\n", encoding="utf-8")
    page = c / "01_題_原稿.html"
    page.write_text("<html></html>", encoding="utf-8")
    return c, page


def test_page_has_no_absolute_save_path(tmp_path):
    c, page = course(tmp_path)
    save = nh.save_setting(page)
    assert save[0] == "講座A"
    out = nh.build_html("第1回 題", [("t", "h", "b", "原稿")], ["AAAA"], save=save, cid="ZZ")
    assert 'data-save-name="講座A"' in out
    assert "data-save-path" not in out and "savePath" not in out
    assert str(tmp_path) not in out and str(tmp_path).replace("\\", "/") not in out


def test_reader_finds_save_dir_from_readme(tmp_path):
    c, page = course(tmp_path)
    data = {"html": "/" + str(page).replace("\\", "/"), "course_id": "ZZ"}   # ページの location.pathname の形
    assert cr.save_dir_of(data) == str(c)


def test_reader_finds_moved_page_by_name(tmp_path):
    c, page = course(tmp_path)
    data = {"html": "/C:/どこか/別の所/" + page.name, "course_id": "ZZ"}   # 写しを開いて書き出した
    assert cr.save_dir_of(data, roots=[tmp_path]) == str(c)
    assert cr.save_dir_of({"html": "/C:/x/無い_原稿.html"}, roots=[tmp_path]) == ""

