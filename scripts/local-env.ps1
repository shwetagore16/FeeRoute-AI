# Development configuration for the dedicated loopback PostgreSQL cluster.
$env:DB_PASSWORD_FILE = (Resolve-Path .local-state/pg-password).Path
$env:DB_HOST = '127.0.0.1'
$env:DB_PORT = '55447'
$env:DB_NAME = 'postgres'
$env:PUBLIC_ORIGIN = 'http://127.0.0.1:8047'
$env:LOCAL_MAIL_DIR = Join-Path (Resolve-Path .local-state).Path 'mail'
$env:PYTHONUTF8 = '1'

