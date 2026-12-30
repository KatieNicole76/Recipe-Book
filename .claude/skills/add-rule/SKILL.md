---
name: add-rule
description: Turn the user's code review feedback into a permanent rule so future agents do not repeat the mistake. Use when the user runs /add-rule, or says things like "don't do this again", "never do X", "always do Y" or "add that to the rules" about code.
---

Turn the feedback into the strongest rule that fits, then prove it works.

## 1. Pick where it goes

Use the first option that can express the rule. If it applies to both languages, add it to both.

1. **Built-in ESLint rule** (JS/JSX): add it to `rules` in `frontend/eslint.config.js` as `error`.
2. **`no-restricted-syntax`** (JS/JSX pattern with no built-in rule): add a selector and a `message` that says what to do instead. Keep all selectors in one entry, because a second entry replaces the first.
3. **Custom ESLint rule**: add it to `frontend/eslint-rules.js` and turn it on in the config as `local/<name>`.
4. **Python or CSS rule**: add a function to `lint/python_rules.py` that yields `(line, message)`, and register it in `PYTHON_RULES` or `CSS_RULES`.
5. **Not checkable by a tool** (a matter of judgment): add one line under "Review rules" in `CLAUDE.md`. Tell the user it is guidance and is not enforced.

If the feedback could mean several different rules, ask which one before writing it. Do not install packages without asking.

## 2. Test it

1. Run `python lint/check.py` and look at what the new rule catches. Narrow it if it flags code the user would be fine with.
2. Put a violation in a temporary file in the right folder, confirm the check reports it, then delete the file.

## 3. Handle existing violations

Fix the code the user was reviewing. For the other old violations, run `python lint/check.py --accept <rule-name>`, using the name shown in brackets in the output. This records them in `lint/baseline.json` so only new ones fail.

Only use `--accept` for a rule being added now. Never use it to get past a violation in new code.

## 4. Report

Tell the user the rule in one sentence, whether it is enforced or guidance, and how many existing violations were left alone.
