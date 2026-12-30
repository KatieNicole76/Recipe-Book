import ast
import io
import re
import tokenize


def no_comments(source):
    message = 'Do not leave comments or docstrings in code. Delete it, and use clear names instead.'
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type == tokenize.COMMENT and not token.string.startswith('#!'):
            yield token.start[0], message
    documented = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, documented) and ast.get_docstring(node, clean=False) is not None:
            yield node.body[0].lineno, message


def no_css_comments(source):
    for match in re.finditer(r'/\*', source):
        yield source.count('\n', 0, match.start()) + 1, 'Do not leave comments in CSS. Delete it.'


PYTHON_RULES = {
    'no-comments': no_comments,
}

CSS_RULES = {
    'no-comments': no_css_comments,
}
