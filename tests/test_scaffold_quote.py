"""scaffold は設計メモの文を q() で Python の文字列に入れ、骨組みを fit_estimate で exec する。
メモの文が文字列を抜けてコードにならないことを確かめる（改善メモ 1：exec の経路）。"""
import ast


def test_memo_text_stays_inside_string():
    from scaffold import q
    tricky = ['"); import os; os.system("echo x") #', "a\\", 'x\\"); print(1) #', "1行目\n2行目", "改行\r\nあり", "{r:赤}・\"引用\""]
    for s in tricky:
        tree = ast.parse('X = "' + q(s) + '"')
        assert len(tree.body) == 1 and isinstance(tree.body[0], ast.Assign)
        assert ast.literal_eval('"' + q(s) + '"') == s.replace("\r", "")
