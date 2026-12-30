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
          selector: "JSXAttribute[name.name='className'] :matches(Literal[value=/^(?=.*input-field)(?=.*(^| )(p|py|text-body|text-h)-[0-9])/], TemplateElement[value.raw=/^(?=.*input-field)(?=.*(^| )(p|py|text-body|text-h)-[0-9])/])",
          message: 'Do not override the padding or text size set by input-field or input-field-sm.',
        },
      ],
    },
  },
])
