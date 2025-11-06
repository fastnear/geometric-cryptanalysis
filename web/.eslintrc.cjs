module.exports = {
  root: true,
  env: { browser: true, es2022: true },
  parserOptions: { ecmaVersion: 'latest', sourceType: 'module' },
  extends: [
    'standard',
    'plugin:security/recommended',
    'plugin:sonarjs/recommended',
    'plugin:unicorn/recommended'
  ],
  rules: {
    'no-console': 'off',
    'no-unused-vars': ['error', { argsIgnorePattern: '^_', varsIgnorePattern: '^_' }],
    'import/no-unresolved': 'off', // Static HTML imports in /web
    'unicorn/prefer-module': 'off',
    'unicorn/prefer-top-level-await': 'off',
    'unicorn/no-null': 'off'
  },
  ignorePatterns: [
    '**/pkg/**',
    'node_modules/**',
    '**/*.wasm',
    'nonce_reuse_dashboard/**/*.js',
    'vulnerability_dashboard/**/*.js',
    'sigviz/**/*.js',
  ],
};
