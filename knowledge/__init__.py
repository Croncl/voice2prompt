"""Base de conhecimento do voice2prompt: esquema SQLite, registros da Captura e fila de jobs.

Pacote compartilhado entre `app/` (Captura), o futuro `worker/` e o servidor MCP, para que todos usem
o mesmo esquema. Não depende de `app/`: quem chama passa o caminho do banco.
"""
