# Recipe App

Django backend in `recipeapp/` and `recipes/`, React frontend in `frontend/`.

## Linting

- Run `python lint/check.py` before finishing. It also runs automatically when you stop.
- Fix new violations in the code. Do not edit the rules or `lint/baseline.json` to get past them.
- When the user gives review feedback that should apply to future code, use the `add-rule` skill.

## Worktrees and pull requests

- New worktree sessions install their packages automatically. If `venv` or `frontend/node_modules` is missing, run `python scripts/setup_worktree.py` from the worktree.
- `.worktreeinclude` lists the ignored files copied into new worktrees. Never commit those files.
- In a worktree, work on its branch and open a pull request into `main`. Do not merge it.

## Review rules

Rules a linter cannot check. The `add-rule` skill adds to this list.

- When you change a function, class or block that has an old comment or docstring, delete the comment. Do not update it. The linter misses edits to old docstrings.
