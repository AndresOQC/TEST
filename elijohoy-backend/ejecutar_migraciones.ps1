# Script para ejecutar todos los .sql de la carpeta migrations automáticamente
# Asegúrate de tener configurado el archivo pgpass.conf para no pedir contraseña

$env:Path += ";C:\Program Files\PostgreSQL\16\bin"
Get-ChildItem .\migrations\*.sql | ForEach-Object { psql -U elijohoy_user -d elijohoy_db -h localhost -p 5432 -f $_.FullName }
