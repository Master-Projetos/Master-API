import os

# Set before the app is imported: environment variables win over .env, so the
# tests never see the real database
os.environ.update({
    'DEBUG': 'false',
    'SECRET_KEY': 'test',
    'DATABASE_URL': 'sqlite+aiosqlite://',
    'B2B_SHEET_URL': 'http://localhost/b2b',
    'VIABILIDADE_SHEET_URL': 'http://localhost/viabilidade',
    'ATENDENTES_SHEET_URL': 'http://localhost/atendentes',
})
