import js from '@eslint/js'
import globals from 'globals'
import reactHooks from 'eslint-plugin-react-hooks'
import reactRefresh from 'eslint-plugin-react-refresh'
import { defineConfig, globalIgnores } from 'eslint/config'
import local from './eslint-rules.js'

export default defineConfig([
  globalIgnores(['dist']),
  {
    files: ['**/*.{js,jsx}'],
    extends: [
      js.configs.recommended,
      reactHooks.configs.flat.recommended,
      reactRefresh.configs.vite,
    ],
    languageOptions: {
      globals: globals.browser,
      parserOptions: { ecmaFeatures: { jsx: true } },
    },
    linterOptions: { noInlineConfig: true },
    plugins: { local },
    rules: {
      'local/no-comments': 'error',
      'no-restricted-syntax': [
        'error',
        {
          selector: "JSXOpeningElement[name.name=/^(input|textarea)$/]:not(:has(JSXAttribute[name.name='type'][value.value=/^(checkbox|radio|file|hidden|range|color)$/])):not(:has(JSXAttribute[name.name='className'] Literal[value=/input-field/])):not(:has(JSXAttribute[name.name='className'] TemplateElement[value.raw=/input-field/]))",
          message: 'Size text inputs with the input-field class, or input-field-sm for compact rows.',
        },
        {
          selector: "JSXAttribute[name.name='className'] :matches(Literal[value=/^(?=[\\s\\S]*input-field)(?=[\\s\\S]*(^|\\s)(p|py|text-body|text-h)-[0-9])/], TemplateElement[value.raw=/^(?=[\\s\\S]*input-field)(?=[\\s\\S]*(^|\\s)(p|py|text-body|text-h)-[0-9])/])",
          message: 'Do not override the padding or text size set by input-field or input-field-sm.',
        },
        {
          selector: "JSXOpeningElement[name.name=/^(button|a|Link)$/] > JSXAttribute[name.name='className'] :matches(Literal[value=/^(?![\\s\\S]*(^|\\s)(btn|btn-sm|btn-icon|btn-icon-lg)(\\s|$))(?![\\s\\S]*(^|\\s)text-left(\\s|$))(?=[\\s\\S]*(^|\\s)rounded-)(?=[\\s\\S]*(^|\\s)(bg-|border|rounded-full))/], TemplateElement[value.raw=/^(?![\\s\\S]*(^|\\s)(btn|btn-sm|btn-icon|btn-icon-lg)(\\s|$))(?![\\s\\S]*(^|\\s)text-left(\\s|$))(?=[\\s\\S]*(^|\\s)rounded-)(?=[\\s\\S]*(^|\\s)(bg-|border|rounded-full))/])",
          message: 'Size buttons with btn or btn-sm, and round icon buttons with btn-icon or btn-icon-lg.',
        },
        {
          selector: "JSXAttribute[name.name='className'] :matches(Literal[value=/^(?=[\\s\\S]*(^|\\s)btn(-sm|-icon|-icon-lg)?(\\s|$))(?=[\\s\\S]*(^|\\s)(p|px|py|h|min-h|text-body|text-h)-[\\[0-9])/], TemplateElement[value.raw=/^(?=[\\s\\S]*(^|\\s)btn(-sm|-icon|-icon-lg)?(\\s|$))(?=[\\s\\S]*(^|\\s)(p|px|py|h|min-h|text-body|text-h)-[\\[0-9])/])",
          message: 'Do not override the padding, height or text size set by the btn classes.',
        },
      ],
    },
  },
])
