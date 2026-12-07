"""Kiểm tra lọc từ khóa tiếng Việt mà không khởi động bot."""
import ast
import unicodedata
from pathlib import Path

source = Path(__file__).with_name('bot.py').read_text(encoding='utf-8')
normalize = next(node for node in ast.parse(source).body
                 if isinstance(node, ast.FunctionDef) and node.name == 'remove_accents')
namespace = {'unicodedata': unicodedata}
exec(compile(ast.Module(body=[normalize], type_ignores=[]), 'bot.py', 'exec'), namespace)
remove_accents = namespace['remove_accents']
assert remove_accents('Đường Mỹ Thủy') == 'duong my thuy'
assert remove_accents('MỸ') in remove_accents('Phường My\u0303 Long')
assert remove_accents('Trụ sở, Lý Thường Kiệt 12') == 'tru so, ly thuong kiet 12'
