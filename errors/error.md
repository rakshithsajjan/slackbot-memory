rakshithsajjan@Rakshiths-MacBook-Air slackbot-memory % sqlite3 slack_memory.sqlite "UP
DATE observations SET metadata_json = NULL"

rakshithsajjan@Rakshiths-MacBook-Air slackbot-memory % python3 enrich_all.py slack_mem
ory.sqlite 2>&1 | head -50
Failed to enrich observation 50: 'NoneType' object has no attribute 'lower'
