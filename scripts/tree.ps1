# Prints the project structure without noise (node_modules, .venv, caches, .git).
$root = Split-Path -Parent $PSScriptRoot
$skip = 'node_modules|[\\/]\.venv|__pycache__|[\\/]\.git[\\/]|[\\/]dist[\\/]|\.pytest_cache|\.ruff_cache'
Get-ChildItem -Path $root -Recurse -File -Force |
  Where-Object { $_.FullName -notmatch $skip } |
  ForEach-Object { $_.FullName.Substring($root.Length + 1) } |
  Sort-Object
